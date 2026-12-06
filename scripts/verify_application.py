"""Ejecuta comprobaciones por HTTP con el modelo entrenado y evidencia reproducible."""
import argparse
import json
import time
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "data/demo/escena_montacargas.jpg"


def verify(base, output):
    results = []
    sample = EXAMPLE.read_bytes()

    def check(name, code, expected, *, path="/api/v1/analyze", **kwargs):
        started = time.perf_counter()
        if kwargs:
            response = requests.post(base + path, timeout=30, **kwargs)
        else:
            response = requests.get(base + path, timeout=30)
        ms = round((time.perf_counter() - started) * 1000, 1)
        data = response.json()
        assert response.status_code == code, (name, response.status_code, data)
        assert expected(data), (name, data)
        results.append({
            "case": name, "status": code, "latency_ms": ms,
            "request_id": response.headers["X-Request-ID"], "response": data,
        })
        return data

    check("Modelos disponibles", 200, lambda r: r["nlp_trained"] and r["vision_trained"], path="/health")
    check("Texto con consulta de estado", 200, lambda r: "Abierto" in r["text"]["reply"],
          json={"message": "Estado NM-001"})
    check("Imagen sintética etiquetada", 200, lambda r: r["image"]["label"] == "forklift_violation",
          files={"image": (EXAMPLE.name, sample, "image/jpeg")})
    check("Texto e imagen en la misma solicitud", 200,
          lambda r: r["text"]["intent"] == "consultar_eventos" and "montacargas" in r["summary"],
          data={"message": "Eventos en Cruce C"}, files={"image": (EXAMPLE.name, sample, "image/jpeg")})
    check("Solicitud vacía", 400, lambda r: "error" in r, json={})
    check("Consulta superior al límite", 400, lambda r: "error" in r, json={"message": "x" * 2001})
    check("Archivo con tipo no permitido", 415, lambda r: "JPEG" in r["error"],
          files={"image": ("incidente.txt", b"x", "text/plain")})
    check("Archivo con bytes inválidos", 422, lambda r: r["image"]["status"] == "error",
          files={"image": ("corrupta.jpg", b"x", "image/jpeg")})
    check("Respuesta textual preservada con imagen inválida", 200,
          lambda r: r["image"]["status"] == "error" and "Abierto" in r["text"]["reply"],
          data={"message": "Estado NM-001"}, files={"image": ("corrupta.jpg", b"x", "image/jpeg")})
    check("Consulta incompleta", 200, lambda r: "zona" in r["text"]["reply"],
          json={"message": "Eventos"})
    check("Consulta fuera de vocabulario", 200, lambda r: r["text"]["ml_intent"] is None,
          json={"message": "qzzvttpq"})
    check("Reformulación con SVM y zona validada", 200,
          lambda r: r["text"]["source"] == "ml_con_validacion_de_entidad",
          json={"message": "Muéstrame los reportes de Cruce C"})
    totals = {"cases": len(results), "passed": len(results), "failed": 0}
    times = [r["latency_ms"] for r in results if r["status"] == 200]
    summary = {
        "base_url": base, "environment": "local" if urlsplit(base).hostname in {"localhost", "127.0.0.1"} else "remote",
        "totals": totals, "median_success_ms": median(times), "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(totals, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:5000")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/application_verification.json")
    args = parser.parse_args()
    verify(args.base.rstrip("/"), args.output)


if __name__ == "__main__":
    main()
