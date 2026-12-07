"""API REST Flask de inferencia para Factory Guardian."""
import json
import logging
import time
from threading import BoundedSemaphore
from uuid import uuid4

from flask import Flask, Response, g, jsonify, request

from factory_guardian.agent import HybridAgent
from factory_guardian.safety_chat import SafetyChat
from factory_guardian.video import MAX_VIDEO_BYTES, ClipAnalyzer, GroundingDetector, video_model_path
from factory_guardian.vision import MAX_IMAGE_BYTES

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
VIDEO_TYPES = {"video/mp4", "application/mp4"}
DEFAULT_VIDEO = object()
INSPECTION_STREAM = "application/x-ndjson"


def load_video(app):
    weights = video_model_path()
    if not (weights / "model.safetensors").is_file():
        return None
    try:
        import av  # Required before advertising availability.
        return ClipAnalyzer(GroundingDetector(weights.resolve()))
    except Exception:
        app.logger.exception("model_unavailable component=video")
        return None


def create_app(agent=None, video_analyzer=DEFAULT_VIDEO):
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_IMAGE_BYTES + 64 * 1024,
        MAX_FORM_MEMORY_SIZE=128 * 1024,
        MAX_FORM_PARTS=4,
    )
    app.logger.setLevel(logging.INFO)
    controller = agent if agent is not None else HybridAgent()
    safety = SafetyChat(controller)
    if video_analyzer is DEFAULT_VIDEO:
        video_analyzer = load_video(app)
    video_slot = BoundedSemaphore(1)

    def inspection_stream(text, content, request_id, started):
        image_status = "interrumpida"
        try:
            for event in controller.inspect(text, content):
                if event["stage"] == "result":
                    event["result"]["request_id"] = request_id
                    image_status = event["result"]["image"]["status"]
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except Exception:
            image_status = "error"
            app.logger.exception("Inference failure request=%s", request_id)
            yield json.dumps({"stage": "failed", "error": "No se pudo completar la inspección. Intenta de nuevo."},
                             ensure_ascii=False) + "\n"
        finally:
            app.logger.info("request=%s endpoint=analyze http=200 ms=%.1f image=%s",
                            request_id, (time.perf_counter() - started) * 1000, image_status)

    @app.before_request
    def start_timer():
        g.started = time.perf_counter()
        g.request_id = uuid4().hex

    @app.after_request
    def record_request(response):
        duration = (time.perf_counter() - g.started) * 1000
        response.headers["X-Request-ID"] = g.request_id
        if response.mimetype != INSPECTION_STREAM and request.endpoint in {
            "health", "analyze", "analyze_video", "safety_chat",
        }:
            app.logger.info("request=%s endpoint=%s http=%d ms=%.1f image=%s",
                            g.request_id, request.endpoint, response.status_code, duration,
                            g.get("image_status", "none"))
        return response

    @app.get("/health")
    def health():
        nlp = controller.nlp is not None
        vision = controller.vision is not None
        return jsonify(status="ok" if nlp and vision else "degraded", nlp_trained=nlp,
                       vision_trained=vision, video_available=video_analyzer is not None)

    @app.post("/api/v1/analyze")
    def analyze():
        if request.is_json:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict) or not isinstance(payload.get("message", ""), str):
                return jsonify(error="El JSON debe contener un campo message de texto."), 400
            text, content = payload.get("message", ""), None
        else:
            text = request.form.get("message", "")
            upload = request.files.get("image")
            if upload is not None and upload.mimetype not in IMAGE_TYPES:
                return jsonify(error="Solo se admiten JPEG, PNG o WebP."), 415
            content = upload.read(MAX_IMAGE_BYTES + 1) if upload is not None else None
            if content is not None and len(content) > MAX_IMAGE_BYTES:
                return jsonify(error="La imagen supera 10 MiB."), 413

        if len(text) > 2000:
            return jsonify(error="Escribe una consulta de hasta 2,000 caracteres."), 400
        if not text.strip() and content is None:
            return jsonify(error="Escribe una consulta o adjunta una imagen."), 400
        if content is not None and request.accept_mimetypes.best_match(
            ["application/json", INSPECTION_STREAM]
        ) == INSPECTION_STREAM:
            return Response(inspection_stream(text, content, g.request_id, g.started), mimetype=INSPECTION_STREAM,
                            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
        try:
            result = controller.analyze(text, image_bytes=content)
        except Exception:
            app.logger.exception("Inference failure request=%s", g.request_id)
            return jsonify(error="No se pudo completar la inferencia."), 500

        if result["image"] is not None:
            g.image_status = result["image"]["status"]
            if not text.strip() and g.image_status in {"error", "unavailable"}:
                return jsonify(result), 422 if g.image_status == "error" else 503
        return jsonify(result)

    @app.post("/api/v1/safety-chat")
    def safety_chat():
        payload = request.get_json(silent=True)
        message = payload.get("message") if isinstance(payload, dict) else None
        if not isinstance(message, str) or not message.strip() or len(message) > 2000:
            return jsonify(error="Escribe una pregunta de hasta 2,000 caracteres."), 400
        context = payload.get("context")
        if context is not None and (not isinstance(context, str) or len(context) > 64):
            return jsonify(error="El tema de la conversación es inválido."), 400
        return jsonify(safety.reply(message, context))

    @app.post("/api/v1/analyze-video")
    def analyze_video():
        upload = request.files.get("video")
        if upload is None:
            return jsonify(error="Adjunta un clip MP4."), 400
        if upload.mimetype not in VIDEO_TYPES:
            return jsonify(error="El archivo debe ser un clip MP4."), 415
        content = upload.read(MAX_VIDEO_BYTES + 1)
        if len(content) > MAX_VIDEO_BYTES:
            return jsonify(error="El clip supera 10 MiB."), 413
        if video_analyzer is None:
            return jsonify(error="El análisis de video no está disponible en esta instancia."), 503
        if not video_slot.acquire(blocking=False):
            return jsonify(error="Ya se está analizando un clip. Intenta nuevamente en unos segundos."), 429
        try:
            return jsonify(video_analyzer.analyze(content))
        except ValueError as exc:
            return jsonify(error=str(exc)), 422
        except Exception:
            app.logger.exception("Video inference failure request=%s", g.request_id)
            return jsonify(error="No se pudo completar el análisis del clip."), 500
        finally:
            video_slot.release()

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(error="La solicitud supera el tamaño permitido."), 413

    return app


if __name__ == "__main__":
    from waitress import serve

    serve(create_app(), host="127.0.0.1", port=5000, threads=2, max_request_body_size=MAX_IMAGE_BYTES + 64 * 1024)
