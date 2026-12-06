"""Entrena la cabeza de EfficientNet-B0 con un encoder ImageNet congelado."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from factory_guardian.vision import input_transform


def read_manifest(images, results):
    path = results / "vision_manifest.csv"
    raw = path.read_bytes()
    summary = json.loads((results / "vision_dataset.json").read_text(encoding="utf-8"))
    if hashlib.sha256(raw).hexdigest() != summary["manifest_sha256"]:
        raise ValueError("El manifiesto visual no coincide con el auditado.")
    records = {}
    for row in csv.DictReader(raw.decode().splitlines()):
        image = images / row["path"]
        if hashlib.sha256(image.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"El hash cambió para {image}.")
        records[image] = row
    return summary, records


def train(root: Path, output: Path, results: Path, epochs: int = 20, seed: int = 42):
    import torch
    import torchvision
    from sklearn.metrics import (
        accuracy_score, classification_report, confusion_matrix,
        f1_score, precision_score, recall_score,
    )
    from torch import nn
    from torch.utils.data import DataLoader, TensorDataset
    from torchvision.datasets import ImageFolder
    from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0

    if epochs < 1:
        raise ValueError("Se requiere al menos una época.")
    torch.manual_seed(seed)
    torch.set_num_threads(6)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    summary, records = read_manifest(root, results)
    transform = input_transform()
    splits = {split: ImageFolder(root / split, transform=transform) for split in ("train", "val", "test")}
    classes = splits["train"].classes
    observed = {Path(name) for ds in splits.values() for name, _ in ds.samples}
    if observed != set(records) or any(ds.classes != classes for ds in splits.values()):
        raise ValueError("Las imágenes o etiquetas no coinciden con el manifiesto.")
    if any(classes[label] != records[Path(name)]["label"] for ds in splits.values() for name, label in ds.samples):
        raise ValueError("La etiqueta del manifiesto no coincide con el directorio.")

    model = efficientnet_b0(weights=EfficientNet_B0_Weights.IMAGENET1K_V1)
    model.features.requires_grad_(False)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(classes))
    model.to(device).eval()
    print(f"EfficientNet-B0 ImageNet, dispositivo {device}, inicio de extracción", flush=True)

    def features(split):
        data = DataLoader(splits[split], batch_size=16)
        vectors, labels = [], []
        with torch.no_grad():
            for xb, yb in data:
                vector = model.avgpool(model.features(xb.to(device))).flatten(1)
                vectors.append(vector.cpu())
                labels.append(yb)
        print(f"{split}: {len(splits[split])} vectores extraídos", flush=True)
        return torch.cat(vectors), torch.cat(labels)

    train_x, train_y = features("train")
    val_x, val_y = features("val")
    train_loader = DataLoader(TensorDataset(train_x, train_y), batch_size=32, shuffle=True)
    optimizer = torch.optim.Adam(model.classifier.parameters(), lr=0.001)
    criterion = nn.CrossEntropyLoss()
    best_val_loss = float("inf")
    best_head, history = None, []

    for epoch in range(1, epochs + 1):
        model.classifier.train()
        total_loss = 0.0
        for xb, yb in train_loader:
            optimizer.zero_grad()
            loss = criterion(model.classifier(xb.to(device)), yb.to(device))
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(yb)

        model.classifier.eval()
        with torch.no_grad():
            val_loss = criterion(model.classifier(val_x.to(device)), val_y.to(device)).item()
        history.append({"epoch": epoch, "train": total_loss / len(train_y), "val": val_loss})
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_epoch = epoch
            best_head = {key: tensor.detach().cpu().clone() for key, tensor in model.classifier.state_dict().items()}
        print(f"Época {epoch}/{epochs}, train={history[-1]['train']:.4f}, val={val_loss:.4f}", flush=True)

    model.classifier.load_state_dict(best_head)
    model.eval()
    test_x, test_y = features("test")
    with torch.no_grad():
        predictions = model.classifier(test_x.to(device)).argmax(1).cpu().tolist()
    actual = test_y.tolist()
    labels = list(range(len(classes)))
    majority = Counter(train_y.tolist()).most_common(1)[0][0]
    baseline = [majority] * len(actual)

    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "architecture": "efficientnet_b0", "classes": classes,
        "state_dict": {name: value.cpu() for name, value in model.state_dict().items()},
    }, output)
    report = {
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "model": "EfficientNet-B0 ImageNet (encoder congelado en modo evaluación)",
        "device": str(device), "torch": torch.__version__, "torchvision": torchvision.__version__,
        "classes": classes, "seed": seed, "best_epoch": best_epoch,
        "n_train": len(train_y), "n_val": len(val_y), "n_test": len(actual),
        "dataset_manifest_sha256": summary["manifest_sha256"],
        "model_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "accuracy": accuracy_score(actual, predictions),
        "precision_macro": precision_score(actual, predictions, labels=labels, average="macro", zero_division=0),
        "recall_macro": recall_score(actual, predictions, labels=labels, average="macro", zero_division=0),
        "f1_macro": f1_score(actual, predictions, labels=labels, average="macro", zero_division=0),
        "confusion_matrix": confusion_matrix(actual, predictions, labels=labels).tolist(),
        "classification_report": classification_report(
            actual, predictions, labels=labels, target_names=classes, output_dict=True, zero_division=0,
        ),
        "baseline": {
            "class": classes[majority], "accuracy": accuracy_score(actual, baseline),
            "f1_macro": f1_score(actual, baseline, labels=labels, average="macro", zero_division=0),
        },
        "loss_history": history,
        "limitation": "Evaluación de escenas sintéticas agrupadas por fotograma, sin validación en una planta.",
    }
    (results / "vision_metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with (results / "vision_predictions.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["path", "source_frame", "expected", "predicted"])
        for (name, _), y, prediction in zip(splits["test"].samples, actual, predictions):
            row = records[Path(name)]
            writer.writerow([row["path"], row["source_frame"], classes[y], classes[prediction]])
    print(f"Evaluación test: accuracy={report['accuracy']:.4f}, F1 macro={report['f1_macro']:.4f}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=Path("data/images"))
    parser.add_argument("--output", type=Path, default=Path("models/vision_efficientnet.pth"))
    parser.add_argument("--results", type=Path, default=Path("artifacts"))
    parser.add_argument("--epochs", type=int, default=20)
    args = parser.parse_args()
    train(args.images, args.output, args.results, epochs=args.epochs)


if __name__ == "__main__":
    main()
