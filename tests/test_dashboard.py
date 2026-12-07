from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from factory_guardian.bot import load_knowledge


def test_overview_uses_catalog_and_shortcuts_open_the_workspaces():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py")).run()
    knowledge = load_knowledge()
    events = knowledge["events"]
    assert not app.exception
    assert app.title[0].value == "Vista general"
    assert any("simulados" in item.value for item in app.sidebar.markdown)
    assert {metric.label: int(metric.value) for metric in app.metric} == {
        "Incidentes registrados": len(events),
        "En revisión": sum(event["status"] == "En revisión" for event in events),
        "Cerrados": sum(event["status"] == "Cerrado" for event in events),
        "Zonas registradas": len(knowledge["zones"]),
    }

    app.button(key="shortcut-visual").click().run()
    assert app.title[0].value == "Inspección visual"
    assert app.get("file_uploader")

    app.sidebar.button(key="nav-incidents").click().run()
    assert app.dataframe[0].value["ID"].tolist() == [event["id"] for event in events]
    assert all("ficticio" not in item for item in app.dataframe[0].value["Descripción"])
    app.selectbox(key="incident-region").select("Andén A").run()
    assert any("Sin incidentes" in message.value for message in app.info)

    app.sidebar.button(key="nav-guides").click().run()
    assert any(knowledge["guides"][0]["text"] in item.value for item in app.markdown)
    assert not app.exception


def test_image_error_keeps_the_instruction_from_the_api(monkeypatch):
    from web import streamlit_app

    monkeypatch.setattr(streamlit_app, "api_url", lambda: "http://localhost")
    response = Mock(ok=False, headers={"Content-Type": "application/json"})
    response.json.return_value = {
        "text": {"intent": "sin_texto", "reply": "Solicitud visual"},
        "image": {"status": "error", "message": "Adjunta una imagen con la zona visible."},
    }
    monkeypatch.setattr(streamlit_app.requests, "post", Mock(return_value=response))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py")).run()
    app.button(key="shortcut-visual").click().run()
    app.checkbox[0].check()
    next(button for button in app.button if button.label == "Analizar imagen").click().run()
    assert any(item.value == response.json.return_value["image"]["message"] for item in app.warning)
    assert not app.error
