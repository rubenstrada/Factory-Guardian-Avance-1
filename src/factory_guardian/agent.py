"""Coordina reglas, intención aprendida e inferencia visual."""
import logging
from pathlib import Path

from .bot import FactoryGuardianBot, tokenize
from .image_quality import measure_quality
from .nlp_model import classify_intent, load_pipeline
from .vision import VisionClassifier, decode_image

ROOT = Path(__file__).resolve().parents[2]
logger = logging.getLogger(__name__)


class HybridAgent:
    def __init__(self, intent_path=None, vision_path=None):
        self.bot = FactoryGuardianBot()
        intent_path = Path(intent_path) if intent_path else ROOT / "models/intent_svm.joblib"
        vision_path = Path(vision_path) if vision_path else ROOT / "models/vision_efficientnet.pth"
        self.nlp = self._load(intent_path, load_pipeline, "nlp")
        self.vision = self._load(vision_path, VisionClassifier, "vision")

    @staticmethod
    def _load(path, loader, component):
        if not path.is_file():
            logger.warning("model_unavailable component=%s reason=missing", component)
            return None
        try:
            return loader(path)
        except Exception:
            logger.exception("model_unavailable component=%s reason=load_failure", component)
            return None

    def _answer_text(self, text):
        if not text.strip():
            return {"intent": "sin_texto", "reply": "Se recibió una solicitud visual.",
                    "source": "validacion", "ml_intent": None}
        reply = self.bot.respond(text)
        learned = classify_intent(self.nlp, text) if self.nlp is not None else None
        source = "reglas"
        prefixes = {"consultar_eventos": "Eventos en", "consultar_procedimiento": "Guía de"}
        intended = learned if reply.intent == "no_reconocida" else reply.intent
        zones = self.bot.matching_zones(tokenize(text)) if intended in prefixes else ()
        if len(zones) > 1:
            return {
                "intent": "zona_ambigua",
                "reply": f"La consulta menciona varias zonas ({', '.join(zones)}). Consulta una zona a la vez.",
                "source": "validacion",
                "ml_intent": learned,
            }
        if reply.intent == "no_reconocida":
            source = "fallback"
            if zones:
                reply = self.bot.respond(f"{prefixes[learned]} {zones[0]}")
                source = "ml_con_validacion_de_entidad"
        return {"intent": reply.intent, "reply": reply.text, "source": source, "ml_intent": learned}

    def analyze(self, text="", image_bytes=None):
        return next(event["result"] for event in self.inspect(text, image_bytes, explain=False) if "result" in event)

    def inspect(self, text, image_bytes, *, explain=True):
        if explain and image_bytes is not None:
            yield {"stage": "validating"}
        result = {
            "text": self._answer_text(text), "image": None,
            "agent": "hibrido_controlado",
            "safety": "La clasificación de escena requiere revisión humana.",
        }
        if image_bytes is None:
            yield {"stage": "result", "result": result}
            return
        try:
            image = decode_image(image_bytes)
        except ValueError as exc:
            result["image"] = {"status": "error", "message": str(exc)}
            yield {"stage": "result", "result": result}
            return

        quality = measure_quality(image) if explain else None
        if explain:
            yield {"stage": "quality", "quality": quality}
        if self.vision is None:
            result["image"] = {
                "status": "unavailable",
                "message": "La inspección visual no está disponible en este momento. Intenta de nuevo más tarde.",
            }
            if quality is not None:
                result["image"]["quality"] = quality
            yield {"stage": "result", "result": result}
            return

        if explain:
            yield {"stage": "classifying"}
        result["image"] = {"status": "ok", **self.vision.predict(image)}
        if result["image"]["label"] == "safe":
            result["image"]["warning"] = "Verifica las condiciones de seguridad en sitio antes de cerrar la inspección."
        category = result["image"]["label_es"]
        result["summary"] = f"Categoría visual estimada: {category}."
        if text.strip():
            result["summary"] = f"{result['text']['reply']} {result['summary']}"
        if explain:
            yield {"stage": "explaining"}
            result["image"]["quality"] = quality
            try:
                result["image"]["focus_map_jpeg"] = self.vision.focus_map(image, result["image"]["label"])
            except RuntimeError:
                logger.exception("focus_map_unavailable")
                result["image"]["focus_map_jpeg"] = None
        yield {"stage": "result", "result": result}
