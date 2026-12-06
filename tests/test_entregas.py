"""Controles de continuidad y casos funcionales de las nuevas entregas."""
from io import BytesIO

import pytest
from PIL import Image

from factory_guardian.agent import HybridAgent
from factory_guardian.nlp_model import classify_intent
from factory_guardian.vision import decode_image
from web.api import create_app


def test_text_without_learned_vocabulary_abstains():
    from factory_guardian.nlp_model import build_pipeline

    model = build_pipeline().fit(["hola saludos", "ayuda opciones"], ["saludo", "ayuda"])
    assert classify_intent(model, "hola") == "saludo"
    assert classify_intent(model, "xyzkwv!!!") is None


def test_image_decoding_requires_supported_content():
    sample = BytesIO()
    Image.new("RGB", (8, 8)).save(sample, format="GIF")
    with pytest.raises(ValueError, match="JPEG, PNG o WebP"):
        decode_image(sample.getvalue())


def test_json_text_and_health_with_missing_models(tmp_path):
    agent = HybridAgent(intent_path=tmp_path / "missing.joblib", vision_path=tmp_path / "missing.pth")
    client = create_app(agent).test_client()
    response = client.post("/api/v1/analyze", json={"message": "Estado NM-001"})
    assert response.status_code == 200
    assert response.json["text"]["intent"] == "consultar_estado"
    assert client.post("/api/v1/analyze", json={"message": ["hola"]}).status_code == 400
    assert client.get("/health").json["status"] == "degraded"


def test_failed_image_keeps_successful_text(tmp_path):
    agent = HybridAgent(intent_path=tmp_path / "missing.joblib", vision_path=tmp_path / "missing.pth")
    client = create_app(agent).test_client()
    response = client.post(
        "/api/v1/analyze", data={"message": "Estado NM-001", "image": (BytesIO(b"invalid"), "image.png")}
    )
    assert response.status_code == 200
    assert response.json["text"]["intent"] == "consultar_estado"
    assert response.json["image"]["status"] == "error"
    assert client.post(
        "/api/v1/analyze", data={"image": (BytesIO(b"invalid"), "image.png")}
    ).status_code == 422
