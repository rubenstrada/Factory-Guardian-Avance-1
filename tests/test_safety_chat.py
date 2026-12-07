from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from factory_guardian.agent import HybridAgent
from web.api import create_app


ROOT = Path(__file__).resolve().parents[1]


def test_chat_cites_guidance_and_keeps_follow_up_context(tmp_path):
    client = create_app(
        HybridAgent(tmp_path / "no-model", tmp_path / "no-vision"), video_analyzer=None,
    ).test_client()
    first = client.post("/api/v1/safety-chat", json={"message": "¿Qué protección personal necesito en el almacén?"})
    assert first.status_code == 200
    epp = first.json
    assert epp["context"] == "epp"
    assert "NOM-017-STPS-2024" in epp["source"]["title"]
    assert "riesgo" in epp["reply"].lower()
    assert epp["steps"]

    next_reply = client.post("/api/v1/safety-chat",
                             json={"message": "¿Y quién lo decide?", "context": epp["context"]}).json
    assert next_reply["context"] == "epp"
    assert "responsable" in next_reply["reply"].lower()
    assert next_reply["source"] == epp["source"]

    unrelated = client.post("/api/v1/safety-chat",
                            json={"message": "¿Cómo se forma una galaxia?", "context": epp["context"]}).json
    assert unrelated["context"] is None
    assert unrelated["source"] is None
    loose_match = client.post("/api/v1/safety-chat",
                              json={"message": "¿Cuál es la hora de salida del sol?"}).json
    assert loose_match["source"] is None

    crossings = client.post("/api/v1/safety-chat",
                            json={"message": "¿Cómo cruzo si circulan montacargas?"}).json
    assert crossings["context"] == "cruces"
    assert "paso peatonal" in crossings["reply"]
    authorization = client.post("/api/v1/safety-chat",
                                json={"message": "¿Quién está autorizado para operar montacargas?"}).json
    assert "personal capacitado y autorizado" in authorization["reply"]


def test_chat_keeps_catalog_queries_and_prioritizes_an_emergency(tmp_path):
    client = create_app(
        HybridAgent(tmp_path / "no-model", tmp_path / "no-vision"), video_analyzer=None,
    ).test_client()
    state = client.post("/api/v1/safety-chat", json={"message": "Estado NM-001"}).json
    assert "Abierto" in state["reply"]
    procedures = client.post("/api/v1/safety-chat", json={"message": "Guía de Cruce C"}).json
    assert "G-01" in procedures["reply"]
    next_zone = client.post("/api/v1/safety-chat",
                            json={"message": "¿Y en Pasillo B?", "context": procedures["context"]}).json
    assert "No hay guía registrada para Pasillo B" in next_zone["reply"]
    emergency = client.post("/api/v1/safety-chat",
                            json={"message": "Hay un peatón atrapado cerca del montacargas"}).json
    assert emergency["urgent"] is True
    assert "plan de emergencias" in emergency["reply"].lower()
    assert client.post("/api/v1/safety-chat", json={"message": ["EPP"]}).status_code == 400


def test_chat_page_keeps_the_conversation_and_removes_the_sidebar_notice(monkeypatch):
    from web import safety_chat

    reply = {"reply": "Revisa la ruta peatonal.", "steps": [], "context": "cruces",
             "source": None, "urgent": False}
    ask = Mock(return_value=reply)
    monkeypatch.setattr(safety_chat, "ask_safety", ask)
    app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run()
    assert not app.sidebar.get("popover")
    app.sidebar.button(key="nav-assistant").click().run()
    assert app.title[0].value == "Chat de seguridad"
    app.chat_input[0].set_value("¿Cómo cruzo un pasillo con montacargas?").run()
    assert any(button.label == "Nueva conversación" for button in app.button)
    app.chat_input[0].set_value("¿Y quién lo revisa?").run()
    assert len(app.chat_message) == 4
    assert ask.call_args.args[-1] == "cruces"
    next(button for button in app.button if button.label == "Nueva conversación").click().run()
    assert not app.chat_message
    assert not app.exception
