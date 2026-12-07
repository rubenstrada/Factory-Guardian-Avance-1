"""Pruebas de integración local, sin afirmar que hay visión entrenada."""
import csv
from io import BytesIO

from PIL import Image
from pathlib import Path
import pytest

from factory_guardian.bot import FactoryGuardianBot
from factory_guardian.nlp_model import preprocess_tokens, build_pipeline
from factory_guardian.agent import HybridAgent

ROOT = Path(__file__).resolve().parents[1]


def test_preprocessing_four_steps():
    a = preprocess_tokens("¿CUÁNTOS Eventos hay en CRUCE C?")
    b = preprocess_tokens("cuantos eventos en cruce c")
    assert a == b
    assert "en" not in a  # stopword eliminado
    assert "event" in a  # stemming Snowball español de 'eventos'


def test_original_bot_still_reads_json():
    bot = FactoryGuardianBot()
    assert bot.respond("Estado NM-001").intent == "consultar_estado"
    assert "Abierto" in bot.respond("Estado NM-001").text
    assert "4 registros" in bot.respond("Eventos en Cruce C").text


def test_dataset_and_pipeline():
    with (ROOT / "data/text/intent_examples.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 100
    assert len({r["intent"] for r in rows}) == 7
    pipeline = build_pipeline()
    pipeline.fit(["ayuda opciones", "consulta eventos cruce c", "estado nm 001", "saludos hola"],
                 ["ayuda", "consultar_eventos", "consultar_estado", "saludo"])
    assert pipeline.predict(["hola"])[0] in {"saludo", "ayuda", "consultar_eventos", "consultar_estado"}


def test_agent_fallback_without_vision_model():
    agent = HybridAgent(intent_path=ROOT / "models/nonexistent.joblib",
                        vision_path=ROOT / "models/nonexistent.pth")
    sample = BytesIO()
    image = Image.new("RGB", (8, 8))
    image.putpixel((3, 3), (255, 200, 0))
    image.save(sample, format="PNG")
    output = agent.analyze("Estado NM-001", image_bytes=sample.getvalue())
    assert output["text"]["intent"] == "consultar_estado"
    assert output["image"]["status"] == "unavailable"
    assert "Intenta de nuevo más tarde" in output["image"]["message"]


def test_agent_with_fitted_text_model():
    model = ROOT / "models/intent_svm.joblib"
    if not model.exists():
        pytest.skip("Se requiere ejecutar scripts/train_text.py")
    agent = HybridAgent(intent_path=model,
                        vision_path=ROOT / "models/nonexistent.pth")
    response = agent.analyze("Guía de Cruce C")
    assert response["text"]["intent"] == "consultar_procedimiento"
    assert response["text"]["ml_intent"] is not None


def test_api_if_flask_installed():
    pytest.importorskip("flask")
    from web.api import create_app
    agent = HybridAgent(intent_path=ROOT / "models/nonexistent.joblib",
                        vision_path=ROOT / "models/nonexistent.pth")
    client = create_app(agent).test_client()
    assert client.get("/health").status_code == 200
    response = client.post("/api/v1/analyze", data={"message": "Eventos en Cruce C"})
    assert response.status_code == 200
    assert response.json["text"]["intent"] == "consultar_eventos"
    assert client.post("/api/v1/analyze", data={}).status_code == 400
