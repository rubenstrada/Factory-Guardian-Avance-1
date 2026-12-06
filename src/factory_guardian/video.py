"""Revisión temporal de clips para localizar posibles acercamientos en la imagen."""
from base64 import b64encode
from dataclasses import dataclass
from hashlib import file_digest
from io import BytesIO
from math import hypot, isfinite
import os
from pathlib import Path

from PIL import Image, ImageDraw

MAX_VIDEO_BYTES = 10 * 1024 * 1024
MAX_SECONDS = 20
SAMPLE_PERIOD = 0.5
MAX_PIXELS = 1920 * 1080
MAX_DECODED = 1200
MAX_INTERVALS = 10
NEAR_WIDTHS = 0.9
APPROACH_WIDTHS = 0.15
MODEL_ID = "IDEA-Research/grounding-dino-tiny"
MODEL_REVISION = "a2bb814dd30d776dcf7e30523b00659f4f141c71"
MODEL_SHA256 = "1a2412ef99bd74bcd3c2a246fa1e48581f8889a1300c9051974741314fc042f3"

def video_model_path() -> Path:
    root = Path(__file__).resolve().parents[2]
    return Path(os.environ.get("FACTORY_GUARDIAN_VIDEO_MODEL", root / ".cache/models/grounding-dino-tiny"))


Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Detection:
    label: str
    box: Box
    score: float


@dataclass(frozen=True)
class FrameReview:
    index: int
    time_s: float
    detections: tuple[Detection, ...]


class VideoUnavailable(RuntimeError):
    """El detector de video o sus dependencias no están disponibles."""


def _iou(a: Box, b: Box) -> float:
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = w * h
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return intersection / max(1, area_a + area_b - intersection)


def _assign(previous, current, next_id):
    """Asigna identidades por IoU dentro de la misma clase entre muestras consecutivas."""
    scores = [
        (_iou(previous_box.box, detection.box), track_id, index)
        for track_id, previous_box in previous.items()
        for index, detection in enumerate(current)
        if previous_box.label == detection.label
    ]
    used_tracks, used_indices, assigned = set(), set(), {}
    for overlap, track_id, index in sorted(scores, reverse=True):
        if overlap < .15:
            break
        if track_id not in used_tracks and index not in used_indices:
            assigned[track_id] = current[index]
            used_tracks.add(track_id)
            used_indices.add(index)
    for index, detection in enumerate(current):
        if index not in used_indices:
            assigned[next_id] = detection
            next_id += 1
    return assigned, next_id


def _apparent_distance(forklift, person):
    fx1, fy1, fx2, fy2 = forklift.box
    px1, _, px2, py2 = person.box
    foot_x = (px1 + px2) / 2
    if fx1 <= foot_x <= fx2 and fy1 <= py2 <= fy2:
        return float("inf")
    return hypot(foot_x - (fx1 + fx2) / 2, py2 - fy2) / max(1, fx2 - fx1)


def review_intervals(reviews):
    """Encuentra coincidencias repetidas de peatón y montacargas en escala de imagen."""
    tracks, next_id = {}, 0
    history = {}
    for frame in reviews:
        tracks, next_id = _assign(tracks, frame.detections, next_id)
        forklifts = [(key, obj) for key, obj in tracks.items() if obj.label == "forklift"]
        people = [(key, obj) for key, obj in tracks.items() if obj.label == "person"]
        for forklift_id, forklift in forklifts:
            for person_id, person in people:
                distance = _apparent_distance(forklift, person)
                if distance <= NEAR_WIDTHS:
                    history.setdefault((forklift_id, person_id), []).append((frame.index, frame.time_s, distance))

    result = []
    for samples in history.values():
        run = []
        for sample in [*samples, None]:
            if run and (sample is None or (sample[0] != run[-1][0] + 1 or sample[1] - run[-1][1] > .8)):
                if len(run) >= 2:
                    closest = min(run, key=lambda item: item[2])
                    approach = run[0][2] - closest[2] >= APPROACH_WIDTHS
                    result.append({
                        "start_s": round(run[0][1], 2), "last_seen_s": round(run[-1][1], 2),
                        "frame_index": closest[0], "evidence_time_s": round(closest[1], 2),
                        "kind": "approach_in_image" if approach else "close_in_image",
                        "samples": len(run), "pair_runs": 1,
                        "apparent_gap_widths": round(closest[2], 3),
                    })
                run = []
            if sample is not None:
                run.append(sample)
    grouped = []
    for candidate in sorted(result, key=lambda row: (row["start_s"], row["last_seen_s"])):
        if not grouped or candidate["start_s"] > grouped[-1]["last_seen_s"]:
            grouped.append(candidate)
            continue
        previous = grouped[-1]
        rank = lambda row: (row["kind"] != "approach_in_image", row["apparent_gap_widths"])
        evidence = min((previous, candidate), key=rank)
        grouped[-1] = {
            **evidence, "start_s": previous["start_s"],
            "last_seen_s": max(previous["last_seen_s"], candidate["last_seen_s"]),
            "pair_runs": previous["pair_runs"] + 1,
        }
    return grouped


class GroundingDetector:
    """Usa los pesos Safetensors fijados y el procesador local de Grounding DINO."""

    def __init__(self, weights: Path):
        from threading import Lock

        import torch
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        with (weights / "model.safetensors").open("rb") as checkpoint:
            if file_digest(checkpoint, "sha256").hexdigest() != MODEL_SHA256:
                raise ValueError("Los pesos de Grounding DINO no coinciden con la revisión verificada.")
        self.torch = torch
        self.lock = Lock()
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if self.device.type == "cpu":
            torch.set_num_threads(min(torch.get_num_threads(), 4))
        self.processor = AutoProcessor.from_pretrained(
            weights, local_files_only=True, size={"shortest_edge": 480, "longest_edge": 800},
        )
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            weights, local_files_only=True, use_safetensors=True,
        ).to(self.device).eval()

    def detect(self, image):
        from torchvision.ops import nms

        torch = self.torch
        with self.lock, torch.inference_mode():
            inputs = self.processor(images=image, text=[["person", "forklift"]], return_tensors="pt").to(self.device)
            outputs = self.model(**inputs)
            processed = self.processor.post_process_grounded_object_detection(
                outputs, inputs.input_ids, threshold=.25, text_threshold=.2,
                target_sizes=[(image.height, image.width)],
            )[0]
            detections = []
            for category in ("person", "forklift"):
                ids = [i for i, label in enumerate(processed["text_labels"]) if label.lower().strip() == category]
                if not ids:
                    continue
                boxes = processed["boxes"][ids].cpu()
                scores = processed["scores"][ids].cpu()
                boxes[:, 0::2].clamp_(0, image.width)
                boxes[:, 1::2].clamp_(0, image.height)
                for index in nms(boxes, scores, .45)[:12].tolist():
                    box = tuple(boxes[index].tolist())
                    if box[2] > box[0] and box[3] > box[1]:
                        detections.append(Detection(category, box, round(float(scores[index]), 3)))
        return tuple(detections)


def _review_image(image, detections) -> str:
    result = image.copy()
    pen = ImageDraw.Draw(result)
    width = max(2, image.width // 220)
    for item in detections:
        forklift = item.label == "forklift"
        color = "#E59520" if forklift else "#126DDB"
        name = "Montacargas" if forklift else "Persona"
        pen.rectangle(item.box, outline=color, width=width)
        x, y = item.box[:2]
        pen.text((x + 3, max(0, y - 16)), name, fill="white", stroke_width=2, stroke_fill="#182626")
    result.thumbnail((720, 405), Image.Resampling.LANCZOS)
    output = BytesIO()
    result.save(output, format="JPEG", quality=78, optimize=True)
    return b64encode(output.getvalue()).decode("ascii")


class ClipAnalyzer:
    def __init__(self, detector):
        self.detector = detector

    def analyze(self, content):
        import av

        if not content or len(content) > MAX_VIDEO_BYTES:
            raise ValueError("Adjunta un MP4 de hasta 10 MiB.")
        reviews, evidence, final_time = [], {}, 0.0
        try:
            with av.open(BytesIO(content), format="mov") as container:
                brand = container.metadata.get("major_brand", "").strip().lower()
                if not brand or brand == "qt" or brand.startswith("3g") or not container.streams.video:
                    raise ValueError("El archivo debe contener video MP4.")
                stream = container.streams.video[0]
                if stream.metadata.get("rotate") not in (None, "0"):
                    raise ValueError("Exporta el clip con la orientación aplicada.")
                if stream.width * stream.height > MAX_PIXELS:
                    raise ValueError("Usa un clip de hasta 1920 × 1080 píxeles.")
                duration = float(stream.duration * stream.time_base) if stream.duration else (
                    container.duration / av.time_base if container.duration else None
                )
                if duration is not None and duration > MAX_SECONDS + .05:
                    raise ValueError(f"El clip debe durar como máximo {MAX_SECONDS} segundos.")

                samples = []
                first_time, next_sample = None, 0.0
                for frame_number, frame in enumerate(container.decode(stream)):
                    if frame_number >= MAX_DECODED:
                        raise ValueError("Usa un clip de hasta 20 segundos y 60 cuadros por segundo.")
                    if frame.width * frame.height > MAX_PIXELS:
                        raise ValueError("Usa un clip de hasta 1920 × 1080 píxeles.")
                    if frame.time is None or not isfinite(frame.time):
                        continue
                    if first_time is None:
                        first_time = frame.time
                    final_time = frame.time - first_time
                    if final_time > MAX_SECONDS + .05:
                        raise ValueError(f"El clip debe durar como máximo {MAX_SECONDS} segundos.")
                    if final_time + 1e-7 >= next_sample:
                        image = frame.to_image()
                        image.thumbnail((800, 800), Image.Resampling.LANCZOS)
                        samples.append((final_time, image))
                        next_sample = (int((final_time + 1e-7) / SAMPLE_PERIOD) + 1) * SAMPLE_PERIOD
        except av.FFmpegError as exc:
            raise ValueError("No se pudo leer el MP4. Exporta el clip nuevamente.") from exc
        if len(samples) < 2:
            raise ValueError("El clip necesita al menos dos fotogramas separados por medio segundo.")

        for index, (time_s, image) in enumerate(samples):
            detections = self.detector.detect(image)
            reviews.append(FrameReview(index, time_s, detections))

        intervals = review_intervals(reviews)
        for interval in intervals[:MAX_INTERVALS]:
            index = interval["frame_index"]
            if index not in evidence:
                evidence[index] = _review_image(samples[index][1], reviews[index].detections)
            interval["jpeg_base64"] = evidence[index]

        return {
            "model": MODEL_ID, "revision": MODEL_REVISION, "duration_s": round(duration or final_time, 2),
            "sample_interval_s": SAMPLE_PERIOD, "sampled_frames": len(reviews),
            "people_frames": sum(any(d.label == "person" for d in f.detections) for f in reviews),
            "forklift_frames": sum(any(d.label == "forklift" for d in f.detections) for f in reviews),
            "interval_count": len(intervals), "intervals": intervals[:MAX_INTERVALS],
            "warning": "Proximidad aparente en imagen. Revisa el clip y el contexto antes de tomar decisiones.",
        }
