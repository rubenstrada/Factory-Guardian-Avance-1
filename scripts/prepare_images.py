"""Materializa imágenes CC BY 4.0 con particiones por fotograma base."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
import pyarrow.parquet as pq
from sklearn.model_selection import StratifiedGroupKFold

DATASET = "Jsohal174/warehouse-safety-hazard-dataset"
REVISION = "b23808ec287ad4aa377f661f9cbda840e76865e1"
PARQUET_REVISION = "8841219b9ce77e24ba5ebd8c364ce2738dd8ee85"
FILES = {
    "train": "3ebab5ec39f37a7b47fa7e04ef515c46a928f3dc4ea30a4d85c9ebb3bbb38588",
    "test": "b714c08652e6e93ec2fabb994b64b7d21edb4bcbc4afb383e287eff83c39eefd",
}
CLASSES = {"forklift_violation", "improper_stacking", "obstacle", "safe", "spill"}


def read_rows(cache):
    cache.mkdir(parents=True, exist_ok=True)
    images = {}
    source = {}
    conflicts = set()
    for original_split, expected_hash in FILES.items():
        path = cache / f"{original_split}.parquet"
        if not path.exists():
            url = (
                f"https://huggingface.co/datasets/{DATASET}/resolve/{PARQUET_REVISION}"
                f"/default/{original_split}/0000.parquet"
            )
            temporary = path.with_suffix(".part")
            urlretrieve(url, temporary)
            temporary.replace(path)
        with path.open("rb") as file:
            digest = hashlib.sha256(file.read()).hexdigest()
        if digest != expected_hash:
            raise ValueError(f"Checksum incorrecto: {path}")
        table = pq.read_table(path, columns=["image", "category", "source_frame"])
        counts = Counter()
        frames = set()
        for row in table.to_pylist():
            image, label, frame = row["image"], row["category"], row["source_frame"]
            if label not in CLASSES or not isinstance(frame, int) or not image["bytes"]:
                raise ValueError("Registro sin imagen, fotograma o clase válida")
            frames.add(frame)
            counts[label] += 1
            image_hash = hashlib.sha256(image["bytes"]).hexdigest()
            entry = (label, frame, original_split, Path(image["path"]).name, image["bytes"])
            previous = images.setdefault(image_hash, entry)
            if previous[:2] != entry[:2]:
                conflicts.add(image_hash)
        source[original_split] = {"classes": dict(counts), "frames": frames}
    return {digest: row for digest, row in images.items() if digest not in conflicts}, source, sorted(conflicts)


def partition(labels, frames, seed):
    """Dos folds estratificados por grupo, sin evaluar el desempeño al dividir."""
    if len(labels) != len(frames):
        raise ValueError("Cada imagen requiere una clase y un fotograma")
    records = np.arange(len(labels))
    outer = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    development, test = next(outer.split(records, labels, frames))
    inner = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed + 1)
    train, val = next(inner.split(development, labels[development], frames[development]))
    return {"train": development[train], "val": development[val], "test": test}


def prepare(cache, output, results, seed=42):
    images, source, conflicts = read_rows(cache)
    keys = sorted(images)
    rows = [images[key] for key in keys]
    labels = np.array([row[0] for row in rows])
    frames = np.array([row[1] for row in rows])
    assignments = partition(labels, frames, seed)
    groups = {split: set(frames[idx].tolist()) for split, idx in assignments.items()}
    if any(groups[a] & groups[b] for a, b in (("train", "val"), ("train", "test"), ("val", "test"))):
        raise ValueError("Fotogramas compartidos entre particiones")
    for split, positions in assignments.items():
        if set(labels[positions]) != CLASSES:
            raise ValueError(f"Faltan clases en {split}")
    results.mkdir(parents=True, exist_ok=True)
    intended = set()
    split_summary = {}
    manifest = results / "vision_manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["split", "label", "source_frame", "author_split", "file_name", "sha256", "path"])
        for split, positions in assignments.items():
            for n in positions:
                label, frame, origin, name, content = rows[n]
                relative = Path(split) / label / f"{keys[n][:12]}_{name}"
                target = output / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                intended.add(target)
                writer.writerow([split, label, frame, origin, name, keys[n], relative.as_posix()])
            split_summary[split] = {
                "images": len(positions), "frames": len(groups[split]),
                "classes": dict(Counter(labels[positions].tolist())),
            }
    existing = {path for path in output.glob("*/*/*") if path.is_file()}
    if existing != intended:
        raise ValueError("La carpeta de destino contiene archivos ajenos a esta partición. Utiliza una carpeta vacía.")
    summary = {
        "dataset": DATASET, "author": "Jaskirat Singh Sohal", "license": "CC BY 4.0",
        "synthetic": True, "dataset_revision": REVISION, "parquet_revision": PARQUET_REVISION,
        "parquet_sha256": FILES, "source_counts": {name: entry["classes"] for name, entry in source.items()},
        "source_overlap_frames": len(source["train"]["frames"] & source["test"]["frames"]),
        "exact_duplicate_images_removed": sum(sum(x["classes"].values()) for x in source.values()) - len(rows),
        "ambiguous_hashes_excluded": conflicts,
        "split_method": "StratifiedGroupKFold, primer fold exterior y primer fold interior; source_frame como grupo",
        "seed": seed, "splits": split_summary,
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
    }
    (results / "vision_dataset.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".cache/vision"))
    parser.add_argument("--output", type=Path, default=Path("data/images"))
    parser.add_argument("--results", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    prepare(args.cache, args.output, args.results)


if __name__ == "__main__":
    main()
