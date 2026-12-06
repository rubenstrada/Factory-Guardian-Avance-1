"""Interfaz de consultas y clasificación de imágenes para Factory Guardian."""
import os
from pathlib import Path
from threading import Thread

import requests
import streamlit as st

SAMPLE = Path(__file__).resolve().parents[1] / "data/demo/escena_montacargas.jpg"


@st.cache_resource
def api_url():
    """Usa la API configurada o ejecuta Flask por HTTP en el mismo host."""
    configured = os.environ.get("FACTORY_GUARDIAN_API_URL")
    if configured:
        return configured.rstrip("/")

    from waitress import create_server

    from factory_guardian.vision import MAX_IMAGE_BYTES
    from web.api import create_app

    server = create_server(
        create_app(), host="127.0.0.1", port=0, threads=2,
        max_request_body_size=MAX_IMAGE_BYTES + 64 * 1024,
    )
    Thread(target=server.run, name="factory-guardian-flask", daemon=True).start()
    return f"http://127.0.0.1:{server.effective_port}"


def show_result(data):
    text, image = data["text"], data["image"]
    if text["intent"] != "sin_texto":
        st.subheader("Respuesta del asistente")
        st.write(text["reply"])
        method = {
            "reglas": "Consulta por reglas",
            "ml_con_validacion_de_entidad": "Clasificación de intención y zona validada",
            "fallback": "Solicitud de reformulación",
        }
        st.caption(method.get(text["source"], text["source"]))
    if image is None:
        return
    st.subheader("Clasificación de la imagen")
    if image["status"] != "ok":
        st.warning(image["message"])
        return
    st.write(image["label_es"])
    st.caption(f"Puntuación del modelo, sin calibrar: {image['probability_uncalibrated']:.1%}.")
    st.caption(image["warning"])


def main():
    st.set_page_config(page_title="Factory Guardian", page_icon="FG", layout="centered")
    st.title("Factory Guardian")
    st.caption("Consultas sobre registros de ejemplo y clasificación de escenas de almacén.")
    st.info("Prototipo académico. La base de registros es ficticia y el modelo se entrenó con escenas sintéticas.")
    with st.form("analysis"):
        message = st.text_input("Consulta", placeholder="Estado NM-001", max_chars=2000)
        upload = st.file_uploader("Imagen", type=["jpg", "jpeg", "png", "webp"])
        use_sample = st.checkbox("Usar escena de demostración", disabled=not SAMPLE.is_file())
        if SAMPLE.is_file():
            st.caption("Escena sintética de Jaskirat Singh Sohal, CC BY 4.0.")
        submitted = st.form_submit_button("Analizar", type="primary")
    if not submitted:
        return
    if upload is not None and use_sample:
        st.warning("Elige la imagen adjunta o la escena de demostración.")
        return
    if not message.strip() and upload is None and not use_sample:
        st.warning("Escribe una consulta o selecciona una imagen.")
        return

    files = None
    if upload is not None:
        if upload.size > 10 * 1024 * 1024:
            st.error("La imagen supera 10 MiB.")
            return
        files = {"image": (upload.name, upload.getvalue(), upload.type)}
    elif use_sample:
        files = {"image": (SAMPLE.name, SAMPLE.read_bytes(), "image/jpeg")}
    try:
        with st.spinner("Procesando la solicitud…"):
            response = requests.post(
                f"{api_url()}/api/v1/analyze", data={"message": message},
                files=files, timeout=(5, 30),
            )
            data = response.json()
        if "error" in data:
            st.error(data["error"])
        else:
            show_result(data)
    except requests.Timeout:
        st.error("El análisis tardó demasiado. Intenta otra vez.")
    except requests.RequestException:
        st.error("El servicio de análisis no está disponible. Intenta otra vez.")
    except (TypeError, KeyError, ValueError):
        st.error("El servicio devolvió una respuesta inesperada.")
