"""Inferencia de escenas sintéticas mediante EfficientNet-B0."""
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
FORMATS = {"JPEG", "PNG", "WEBP"}
SPANISH_LABELS = {
    "forklift_violation": "Operación de montacargas fuera de norma",
    "improper_stacking": "Apilamiento inadecuado",
    "obstacle": "Obstáculo en el pasillo",
    "safe": "Sin anomalía de las categorías entrenadas",
    "spill": "Derrame",
}


class VisionUnavailable(RuntimeError):
    """Falta un clasificador visual disponible para inferencia."""


def decode_image(image_bytes):
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("La imagen supera 10 MiB.")
    try:
        with Image.open(BytesIO(image_bytes), formats=sorted(FORMATS)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("La imagen supera 20 megapíxeles.")
            rgb = ImageOps.exif_transpose(image).convert("RGB")
            if all(high - low <= 2 for low, high in rgb.resize((64, 64)).getextrema()):
                raise ValueError("Imagen no evaluable: la escena se ve uniforme.")
            return rgb
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Imagen inválida. Envía un JPEG, PNG o WebP válido.") from exc


def input_transform():
    from torchvision.transforms import Compose, Normalize, Resize, ToTensor

    return Compose([
        Resize((224, 224)), ToTensor(),
        Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])


class VisionClassifier:
    def __init__(self, checkpoint_path):
        import torch
        from torchvision.models import efficientnet_b0

        if not Path(checkpoint_path).is_file():
            raise VisionUnavailable("Clasificador visual pendiente de entrenamiento y validación.")
        self.torch = torch
        torch.set_num_threads(min(torch.get_num_threads(), 4))
        ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        self.classes = ckpt["classes"]
        if ckpt["architecture"] != "efficientnet_b0" or len(self.classes) < 2:
            raise VisionUnavailable("Checkpoint incompatible con EfficientNet-B0.")
        model = efficientnet_b0(weights=None)
        model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(self.classes))
        model.load_state_dict(ckpt["state_dict"])
        self.model = model.eval()
        self.transform = input_transform()

    def predict(self, image):
        tensor = self.transform(image).unsqueeze(0)
        with self.torch.inference_mode():
            scores = self.torch.softmax(self.model(tensor)[0], dim=0)
        confidence, index = scores.max(dim=0)
        label = self.classes[int(index)]
        return {
            "label": label,
            "label_es": SPANISH_LABELS.get(label, label),
            "probability_uncalibrated": round(float(confidence), 4),
            "warning": "Estimación de una categoría visual. Toda decisión operativa requiere revisión humana.",
        }
