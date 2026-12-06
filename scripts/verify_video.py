"""Comprueba un clip y conserva resultados y fotogramas reales de la API."""
import argparse
import base64
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import requests

ROOT = Path(__file__).resolve().parents[1]


def check(base, clip_path, output):
    output.mkdir(parents=True, exist_ok=True)
    clip = clip_path.read_bytes()
    started = perf_counter()
    response = requests.post(
        f"{base}/api/v1/analyze-video", files={"video": (clip_path.name, clip, "video/mp4")}, timeout=(5, 150),
    )
    duration = round(perf_counter() - started, 2)
    response.raise_for_status()
    result = response.json()
    kinds = Counter(item["kind"] for item in result["intervals"])
    assert result["sampled_frames"] >= 2
    assert result["people_frames"] > 0 and result["forklift_frames"] > 0
    for index, interval in enumerate(result["intervals"], 1):
        name = f"video_fotograma_{index:02}.jpg"
        frame = base64.b64decode(interval.pop("jpeg_base64"), validate=True)
        (output / name).write_bytes(frame)
        interval["evidence_file"] = name
    corrupted = requests.post(
        f"{base}/api/v1/analyze-video", files={"video": ("corrupto.mp4", b"datos invalidos", "video/mp4")}, timeout=15,
    )
    assert corrupted.status_code == 422, corrupted.text
    summary = {
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Comprobación funcional con un clip de capacitación. Sin etiquetas de proximidad física.",
        "model": result["model"], "revision": result["revision"],
        "request_id": response.headers["X-Request-ID"], "http_status": response.status_code,
        "http_seconds": duration, "clip": clip_path.name, "clip_sha256": hashlib.sha256(clip).hexdigest(),
        "malformed_http_status": corrupted.status_code,
        "intervals_by_kind": kinds, "result": result,
    }
    (output / "video_verification.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:5000")
    parser.add_argument("--clip", type=Path, default=ROOT / "data/demo/clip_montacargas.mp4")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "video")
    args = parser.parse_args()
    check(args.base.rstrip("/"), args.clip, args.output)
