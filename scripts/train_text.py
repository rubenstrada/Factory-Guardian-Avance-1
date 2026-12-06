"""Entrena y evalúa un clasificador textual reproducible sobre datos etiquetados.

No interpreta las métricas del dataset sintético como desempeño industrial real.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from factory_guardian.nlp_model import build_pipeline, preprocess_tokens

ROOT = Path(__file__).resolve().parents[1]


def train(input_path: Path, model_path: Path, results_dir: Path):
    raw = input_path.read_bytes()
    with input_path.open(encoding="utf-8", newline="") as f:
        data = list(csv.DictReader(f))
    data = [r for r in data if r.get("text") and r.get("intent")]
    if len(set(r["intent"] for r in data)) < 2:
        raise ValueError("Se requieren al menos dos intenciones.")
    counts = Counter(r["intent"] for r in data)
    if min(counts.values()) < 4:
        raise ValueError("Se requieren al menos cuatro ejemplos por intención para esta división.")
    texts = [r["text"] for r in data]
    labels = [r["intent"] for r in data]
    x_train, x_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.25, random_state=42, stratify=labels)
    model = build_pipeline().fit(x_train, y_train)
    predictions = model.predict(x_test)
    label_names = sorted(counts)
    train_signatures = {tuple(preprocess_tokens(text)) for text in x_train}
    test_signatures = [tuple(preprocess_tokens(text)) for text in x_test]
    baseline = DummyClassifier(strategy="most_frequent").fit(x_train, y_train).predict(x_test)
    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_sha256": hashlib.sha256(raw).hexdigest(),
        "dataset_source_values": sorted(set(r.get("source", "desconocido") for r in data)),
        "dataset_size": len(data),
        "scikit_learn": sklearn.__version__,
        "exact_text_overlap": len(set(x_train) & set(x_test)),
        "test_signatures_in_train": sum(signature in train_signatures for signature in test_signatures),
        "baseline": {
            "accuracy": float(accuracy_score(y_test, baseline)),
            "f1_macro": float(f1_score(y_test, baseline, labels=label_names, average="macro", zero_division=0)),
        },
        "train_size": len(x_train), "test_size": len(x_test),
        "split": "estratificado aleatorio, random_state=42; sin conjunto externo",
        "labels": label_names,
        "class_counts": counts,
        "accuracy": float(accuracy_score(y_test, predictions)),
        "f1_macro": float(f1_score(y_test, predictions, average="macro", zero_division=0)),
        "classification_report": classification_report(
            y_test, predictions, labels=label_names, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=label_names).tolist(),
        "limitation": "Dataset de autoría sintética y partición de frases similares: resultados no generalizables a usuarios reales.",
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    (results_dir / "nlp_metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with (results_dir / "nlp_predictions.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "expected", "predicted", "correct"])
        writer.writerows((x, y, p, int(y == p)) for x, y, p in zip(x_test, y_test, predictions))
    print(f"NLP evaluado: {len(x_train)} entrenamiento; {len(x_test)} prueba; accuracy={report['accuracy']:.3f}; F1 macro={report['f1_macro']:.3f}")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT / "data/text/intent_examples.csv")
    parser.add_argument("--model", type=Path, default=ROOT / "models/intent_svm.joblib")
    parser.add_argument("--results", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    train(args.data, args.model, args.results)


if __name__ == "__main__":
    main()
