"""Interfaz web de Factory Guardian."""
from base64 import b64decode
from importlib.util import find_spec
import json
import os
from pathlib import Path
from threading import Thread

import requests
import streamlit as st

from factory_guardian.bot import load_knowledge
from web.dashboard import guides_page, incidents_page, navigation, overview
from web.youtube import youtube_reference

DEMO = Path(__file__).resolve().parents[1] / "data/demo"
SAMPLE = DEMO / "escena_montacargas.jpg"
SAMPLE_CLIP = DEMO / "clip_montacargas.mp4"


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
            "validacion": "Consulta por confirmar",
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
    if image["label"] == "safe":
        st.warning(image["warning"])
    else:
        st.caption(image["warning"])


def image_workspace(visual_first=False):
    with st.form("analysis", width=720):
        if not visual_first:
            message = st.text_input("Consulta", placeholder="Estado NM-001", max_chars=2000)
        upload = st.file_uploader("Imagen", type=["jpg", "jpeg", "png", "webp"])
        use_sample = st.checkbox("Usar escena de demostración", disabled=not SAMPLE.is_file())
        if SAMPLE.is_file():
            st.caption("Escena sintética de Jaskirat Singh Sohal, CC BY 4.0.")
        if visual_first:
            message = st.text_input("Consulta (opcional)", placeholder="Estado NM-001", max_chars=2000)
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

    data = analyze(message, files)
    if data is not None:
        show_result(data)
        if files and data["image"] and data["image"]["status"] == "ok":
            st.image(files["image"][1], caption="Imagen analizada", width=480)


def analyze(message, files=None):
    try:
        with st.spinner("Procesando la solicitud…"):
            response = requests.post(
                f"{api_url()}/api/v1/analyze", data={"message": message},
                files=files, timeout=(5, 30),
            )
            data = response.json()
        if not isinstance(data, dict):
            raise ValueError
        if not response.ok:
            st.error(data.get("error", "El servicio no pudo completar el análisis."))
            return None
        if not isinstance(data["text"]["reply"], str):
            raise ValueError
        return data
    except requests.Timeout:
        st.error("El análisis tardó demasiado. Intenta otra vez.")
    except requests.RequestException:
        st.error("El servicio de análisis no está disponible. Intenta otra vez.")
    except (TypeError, KeyError, ValueError):
        st.error("El servicio devolvió una respuesta inesperada.")
    return None


def show_clip(clip, result):
    st.video(clip, format="video/mp4")
    frames, people, forklifts, intervals = st.columns(4)
    frames.metric("Fotogramas", result["sampled_frames"])
    people.metric("Con personas", result["people_frames"])
    forklifts.metric("Con montacargas", result["forklift_frames"])
    intervals.metric("Tramos sugeridos", result["interval_count"])
    st.caption(result["warning"])

    if not result["intervals"]:
        st.info("El análisis no marcó tramos en los fotogramas muestreados. Puedes revisar el clip completo.")

    labels = {"approach_in_image": "Acercamiento aparente", "close_in_image": "Proximidad aparente"}
    report = {**result, "intervals": []}
    for interval in result["intervals"]:
        evidence = interval["evidence_time_s"]
        title = f"{interval['start_s']:.2f}–{interval['last_seen_s']:.2f} s · {labels[interval['kind']]}"
        with st.expander(title, expanded=len(result["intervals"]) == 1):
            st.image(
                b64decode(interval["jpeg_base64"]),
                caption=f"Fotograma de referencia en {evidence:.2f} s", width="stretch",
            )
            st.caption(
                f"Evidencia de referencia: {interval['samples']} fotogramas consecutivos. "
                f"Coincidencias agrupadas en el tramo: {interval['pair_runs']}."
            )
        report["intervals"].append({k: v for k, v in interval.items() if k != "jpeg_base64"})
    st.download_button(
        "Descargar resultados", json.dumps(report, ensure_ascii=False, indent=2),
        file_name="revision_factory_guardian.json", mime="application/json",
    )


def youtube_workspace():
    with st.form("youtube_reference"):
        url = st.text_input("Enlace de YouTube", placeholder="https://youtu.be/…", max_chars=2048)
        first, last = st.columns(2)
        start = first.text_input("Desde (m:ss)", value="0:00", max_chars=8)
        end = last.text_input("Hasta (m:ss, opcional)", placeholder="0:20", max_chars=8)
        submitted = st.form_submit_button("Abrir tramo", type="primary")

    if submitted:
        st.session_state.pop("youtube_preview", None)
        try:
            st.session_state["youtube_preview"] = youtube_reference(url, start, end)
        except ValueError as exc:
            st.error(str(exc))
            return
    if "youtube_preview" in st.session_state:
        reference = st.session_state["youtube_preview"]
        # Only the validated video ID and integer timestamps reach the embedded player.
        st.iframe(reference.embed_url, height=390, alt="Reproductor de YouTube")
        st.link_button("Abrir en YouTube desde el inicio elegido", reference.watch_url)


def clip_workspace():
    from factory_guardian.video import MAX_SECONDS, MAX_VIDEO_BYTES

    st.caption("Revisa acercamientos aparentes entre personas y montacargas en un clip grabado.")
    with st.form("clip"):
        clip = st.file_uploader("Clip MP4", type=["mp4"], help=f"Hasta {MAX_SECONDS} segundos y 10 MiB.")
        example = st.checkbox("Usar clip de capacitación", disabled=not SAMPLE_CLIP.is_file())
        submitted = st.form_submit_button("Analizar clip", type="primary")
    if submitted:
        st.session_state.pop("video_review", None)
        if (clip is not None) == example:
            st.warning("Selecciona un archivo o el clip de capacitación.")
            return
        content = SAMPLE_CLIP.read_bytes() if example else clip.getvalue()
        if len(content) > MAX_VIDEO_BYTES:
            st.error("El clip supera 10 MiB.")
            return
        try:
            with st.spinner("Examinando el clip…"):
                response = requests.post(
                    f"{api_url()}/api/v1/analyze-video",
                    files={"video": ("clip.mp4", content, "video/mp4")}, timeout=(5, 150),
                )
                result = response.json()
        except requests.Timeout:
            st.error("El análisis excedió el tiempo disponible. Prueba con un clip más corto.")
            return
        except (requests.RequestException, ValueError):
            st.error("El servicio de análisis de video no está disponible.")
            return
        if not response.ok:
            st.error(result.get("error", "El servicio no pudo analizar el clip."))
            return
        st.session_state["video_review"] = (content, result, example)

    if "video_review" in st.session_state:
        content, result, example = st.session_state["video_review"]
        if example:
            st.caption("Escena de capacitación del Sgt. David Greeson, U.S. Army. Recorte para demostración.")
        show_clip(content, result)


@st.cache_data(ttl=30, show_spinner=False)
def remote_video_available(backend):
    try:
        response = requests.get(f"{backend.rstrip('/')}/health", timeout=5)
        response.raise_for_status()
        return response.json().get("video_available") is True
    except (requests.RequestException, ValueError):
        return False


def video_available():
    backend = os.environ.get("FACTORY_GUARDIAN_API_URL")
    if backend:
        return remote_video_available(backend)

    from factory_guardian.video import video_model_path

    return (
        (video_model_path() / "model.safetensors").is_file()
        and find_spec("av") is not None
        and find_spec("transformers") is not None
    )


def main():
    st.set_page_config(page_title="Factory Guardian", page_icon="🛡️", layout="wide",
                       initial_sidebar_state="auto")
    can_analyze_video = video_available()
    workspace = navigation(can_analyze_video)
    if workspace in {"overview", "assistant", "incidents", "guides"}:
        st.caption("Registros y guías de demostración.")
    if workspace == "overview":
        overview(load_knowledge(), analyze)
    elif workspace in {"visual", "assistant"}:
        image_workspace(visual_first=workspace == "visual")
    elif workspace == "incidents":
        incidents_page(load_knowledge())
    elif workspace == "guides":
        guides_page(load_knowledge())
    elif workspace == "video":
        if can_analyze_video:
            st.subheader("Referencia de YouTube")
        youtube_workspace()
        if can_analyze_video:
            st.divider()
            st.subheader("Analizar un clip MP4")
            clip_workspace()
        else:
            st.caption("Para analizar un MP4 autorizado, usa la instalación de Factory Guardian con el detector de video.")
