"""Prepara pesos y configuración local de Grounding DINO para el modo de clips."""
from argparse import ArgumentParser
from pathlib import Path

from huggingface_hub import snapshot_download

from factory_guardian.video import MODEL_ID, MODEL_REVISION


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=Path(".cache/models/grounding-dino-tiny"))
    args = parser.parse_args()
    directory = snapshot_download(
        repo_id=MODEL_ID,
        revision=MODEL_REVISION,
        local_dir=args.dest,
        allow_patterns=["*.json", "model.safetensors", "vocab.txt"],
    )
    print(f"Modelo de video preparado en {directory}")


if __name__ == "__main__":
    main()
