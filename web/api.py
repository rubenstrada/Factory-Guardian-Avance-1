"""API REST Flask de inferencia para Factory Guardian."""
import logging
import time
from uuid import uuid4

from flask import Flask, g, jsonify, request

from factory_guardian.agent import HybridAgent
from factory_guardian.vision import MAX_IMAGE_BYTES

IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def create_app(agent=None):
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_IMAGE_BYTES + 64 * 1024,
        MAX_FORM_MEMORY_SIZE=128 * 1024,
        MAX_FORM_PARTS=4,
    )
    app.logger.setLevel(logging.INFO)
    controller = agent if agent is not None else HybridAgent()

    @app.before_request
    def start_timer():
        g.started = time.perf_counter()
        g.request_id = uuid4().hex

    @app.after_request
    def record_request(response):
        duration = (time.perf_counter() - g.started) * 1000
        response.headers["X-Request-ID"] = g.request_id
        if request.endpoint in {"health", "analyze"}:
            app.logger.info("request=%s endpoint=%s http=%d ms=%.1f image=%s",
                            g.request_id, request.endpoint, response.status_code, duration,
                            g.get("image_status", "none"))
        return response

    @app.get("/health")
    def health():
        nlp = controller.nlp is not None
        vision = controller.vision is not None
        return jsonify(status="ok" if nlp and vision else "degraded", nlp_trained=nlp, vision_trained=vision)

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

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(error="La solicitud supera el tamaño permitido."), 413

    return app


if __name__ == "__main__":
    from waitress import serve

    serve(create_app(), host="127.0.0.1", port=5000, threads=2, max_request_body_size=MAX_IMAGE_BYTES + 64 * 1024)
