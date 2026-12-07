import base64
from io import BytesIO
import json
from pathlib import Path
from unittest.mock import Mock

from PIL import Image, ImageEnhance
from streamlit.testing.v1 import AppTest

from web.api import create_app
from factory_guardian.image_quality import measure_quality


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "data/demo/escena_montacargas.jpg"
NDJSON = "application/x-ndjson"


def test_stream_reports_real_steps_and_returns_a_focus_map():
    client = create_app(video_analyzer=None).test_client()
    response = client.post(
        "/api/v1/analyze",
        data={"message": "Eventos en Cruce C", "image": (BytesIO(REFERENCE.read_bytes()), "referencia.jpg")},
        headers={"Accept": NDJSON},
    )
    assert response.mimetype == NDJSON
    events = [json.loads(line) for line in response.data.splitlines()]
    assert [event["stage"] for event in events] == [
        "validating", "quality", "classifying", "explaining", "result",
    ]

    result = events[-1]["result"]
    assert "4 registros" in result["text"]["reply"]
    picture = result["image"]
    with Image.open(REFERENCE) as original:
        assert picture["quality"]["resolution_px"] == list(original.size)
        with Image.open(BytesIO(base64.b64decode(picture["focus_map_jpeg"]))) as overlay:
            assert overlay.format == "JPEG"
            assert overlay.size != (1, 1)
            assert overlay.width <= 900 and overlay.height <= 900
    assert result["request_id"] == response.headers["X-Request-ID"]


def test_stream_rejected_picture_preserves_text_without_inventing_steps():
    client = create_app(video_analyzer=None).test_client()
    response = client.post(
        "/api/v1/analyze",
        data={"image": (BytesIO(b"invalid"), "no.jpg"), "message": "Estado NM-001"},
        headers={"Accept": NDJSON},
    )
    assert response.mimetype == NDJSON
    events = [json.loads(line) for line in response.data.splitlines()]
    assert [event["stage"] for event in events] == ["validating", "result"]
    assert events[-1]["result"]["image"]["status"] == "error"
    assert "NM-001" in events[-1]["result"]["text"]["reply"]


def test_dark_reference_has_a_recovery_instruction():
    with Image.open(REFERENCE) as original:
        dark = ImageEnhance.Brightness(original.convert("RGB")).enhance(.18)
    quality = measure_quality(dark)
    assert quality["shadow_fraction"] >= .45
    assert any("Aumenta la luz" in notice for notice in quality["notices"])


def test_review_requires_a_reason_and_is_separate_from_the_prediction(monkeypatch):
    from web import streamlit_app

    report = {"text": {"intent": "sin_texto", "reply": ""}, "request_id": "revision-1", "image": {
        "status": "ok", "label": "spill", "label_es": "Posible derrame",
        "probability_uncalibrated": .54, "warning": "Confirma el hallazgo en sitio.",
    }}
    monkeypatch.setattr(streamlit_app, "analyze", Mock(return_value=report))
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run()
    app.button(key="shortcut-visual").click().run()
    app.checkbox[0].check()
    next(button for button in app.button if button.label == "Analizar imagen").click().run()
    assert not app.exception
    app.radio(key="review-decision-revision-1").set_value("Descartar observación")
    next(button for button in app.button if button.label == "Guardar revisión").click().run()
    assert app.warning
    assert not app.session_state["visual-reviews"]

    app.text_area(key="review-reason-revision-1").set_value("El área visible es un reflejo.")
    next(button for button in app.button if button.label == "Guardar revisión").click().run()
    entry = app.session_state["visual-reviews"]["revision-1"]
    assert entry["prediction"] == "Posible derrame"
    assert entry["decision"] == "Descartar observación"
    assert entry["reason"] == "El área visible es un reflejo."
    assert "focus_map_jpeg" not in entry
    assert app.get("download_button")
