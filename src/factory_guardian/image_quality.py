"""Indicadores orientativos de una toma, calculados antes de la inferencia."""
from PIL import Image, ImageFilter, ImageOps, ImageStat


def measure_quality(image):
    """Describe la luz y el detalle visible en una copia de tamaño acotado."""
    gray = ImageOps.contain(image, (256, 256), Image.Resampling.LANCZOS).convert("L")
    histogram = gray.histogram()
    pixels = gray.width * gray.height
    shadows = sum(histogram[:32]) / pixels
    highlights = sum(histogram[224:]) / pixels

    detail = None
    if min(gray.size) > 2:
        edges = gray.filter(ImageFilter.FIND_EDGES)
        interior = edges.crop((1, 1, edges.width - 1, edges.height - 1))
        detail = round(ImageStat.Stat(interior).mean[0], 1)

    notices = []
    if min(image.size) < 224:
        notices.append("La dimensión menor es inferior a 224 píxeles. Usa una toma con mayor resolución.")
    if shadows >= .45:
        notices.append("Una parte amplia de la toma está en sombra profunda. Aumenta la luz sobre el área de maniobra.")
    if highlights >= .45:
        notices.append("Una parte amplia de la toma tiene luz intensa. Reduce reflejos o ajusta la exposición.")
    if detail is not None and detail < 4:
        notices.append("La toma tiene poco detalle de borde. Revisa el enfoque y que el área se distinga.")
    return {
        "resolution_px": list(image.size),
        "shadow_fraction": round(shadows, 3),
        "highlight_fraction": round(highlights, 3),
        "edge_detail": detail,
        "notices": notices,
    }
