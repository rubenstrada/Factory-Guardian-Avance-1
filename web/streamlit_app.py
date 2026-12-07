"""Interfaz web de Factory Guardian."""
from base64 import b64decode
from contextlib import closing, nullcontext
from importlib.util import find_spec
import json
import os
from pathlib import Path
from threading import Thread
from uuid import uuid4

import requests
import streamlit as st

from factory_guardian.bot import load_knowledge
from web.dashboard import guides_page, incidents_page, navigation, overview
from web.inspection import (
    STREAM_TYPE, read_inspection, show_quality, show_review_log, show_visual_evidence, supervisor_review,
)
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
        st.subheader("Respuesta del asistente", anchor=False)
        st.write(text["reply"])
    if image is None:
        return
    st.subheader("Resultado de la inspección", anchor=False)
    if image["status"] != "ok":
        st.warning(image["message"])
        return
    if image.get("quality", {}).get("notices"):
        st.warning("La calidad de la toma limita la revisión. Consulta los avisos y considera solicitar otra imagen.")
    st.markdown(f"**{image['label_es']}**")
    if image["label"] == "safe":
        st.warning(image["warning"])
    else:
        st.caption(image["warning"])
    with st.expander("Detalles del análisis"):
        st.write(f"Puntuación del modelo sin calibrar · {image['probability_uncalibrated']:.1%}")


def image_workspace(visual_first=False):
    with st.form("analysis", width=720):
        if not visual_first:
            message = st.text_input("Tu consulta", placeholder="Estado NM-001", max_chars=2000)
        upload = st.file_uploader(
            "Imagen" if visual_first else "Imagen adjunta (opcional)",
            type=["jpg", "jpeg", "png", "webp"],
            help="Adjunta un archivo JPEG, PNG o WebP de hasta 10 MB.",
        )
        use_sample = st.checkbox("Usar imagen de referencia", disabled=not SAMPLE.is_file())
        if visual_first:
            message = st.text_input("Consulta (opcional)", placeholder="Estado NM-001", max_chars=2000)
        submitted = st.form_submit_button("Analizar imagen" if visual_first else "Enviar consulta", type="primary")
    if submitted:
        st.session_state.pop("active-inspection", None)
        if upload is not None and use_sample:
            st.warning("Para usar tu imagen, desmarca «Usar imagen de referencia».")
            return
        if not message.strip() and upload is None and not use_sample:
            st.warning("Para continuar, escribe una consulta o selecciona una imagen.")
            return

        files = None
        if upload is not None:
            if upload.size > 10 * 1024 * 1024:
                st.error("Adjunta una imagen de hasta 10 MB.")
                return
            files = {"image": (upload.name, upload.getvalue(), upload.type)}
        elif use_sample:
            files = {"image": (SAMPLE.name, SAMPLE.read_bytes(), "image/jpeg")}

        if data := analyze(message, files):
            st.session_state["active-inspection"] = (
                data, files["image"][1] if files else None, use_sample,
            )

    if active := st.session_state.get("active-inspection"):
        data, content, sample = active
        show_result(data)
        if image := data["image"]:
            if image["status"] == "ok" and content is not None:
                caption = "Imagen sintética de referencia · Jaskirat Singh Sohal · CC BY 4.0" if sample else "Imagen analizada"
                show_visual_evidence(image, content, caption)
            if quality := image.get("quality"):
                show_quality(quality)
            if image["status"] == "ok":
                supervisor_review(data["request_id"], image)
    show_review_log()


def analyze(message, files=None):
    progress = st.status("Enviando la imagen…", expanded=True) if files else None
    result = None
    try:
        with nullcontext() if progress is not None else st.spinner("Preparando el resultado…"):
            response = requests.post(
                f"{api_url()}/api/v1/analyze", data={"message": message},
                files=files, timeout=(5, 30),
                headers={"Accept": STREAM_TYPE if files else "application/json"}, stream=bool(files),
            )
            with closing(response):
                uses_stream = progress is not None and response.headers.get("Content-Type", "").startswith(STREAM_TYPE)
                data = read_inspection(response, progress) if uses_stream else response.json()
        if not isinstance(data, dict):
            raise ValueError
        if "error" in data or (not response.ok and not data.get("image")):
            st.error(data.get("error", "No se pudo completar el análisis. Intenta de nuevo."))
        elif not isinstance(data["text"]["reply"], str):
            raise ValueError
        else:
            if files:
                data["request_id"] = data.get("request_id") or response.headers.get("X-Request-ID") or uuid4().hex
            result = data
    except requests.Timeout:
        st.error("El análisis superó el tiempo de espera. Intenta de nuevo.")
    except requests.RequestException:
        st.error("No se pudo conectar con el servicio de análisis. Intenta de nuevo.")
    except (TypeError, KeyError, ValueError):
        st.error("No se pudo mostrar el resultado. Intenta de nuevo.")
    if progress is not None:
        if result and (result.get("image") or {}).get("status") == "ok":
            progress.update(label="Inspección lista para revisión", state="complete", expanded=False)
        else:
            progress.update(label="La inspección requiere atención", state="error")
    return result


def show_clip(clip, result):
    st.video(clip, format="video/mp4")
    frames, people, forklifts, intervals = st.columns(4)
    frames.metric("Fotogramas revisados", result["sampled_frames"])
    people.metric("Con personas", result["people_frames"])
    forklifts.metric("Con montacargas", result["forklift_frames"])
    intervals.metric("Tramos sugeridos", result["interval_count"])
    st.caption(result["warning"])

    if not result["intervals"]:
        st.info("Sin tramos sugeridos. Reproduce el clip completo para revisar lo ocurrido.")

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
            st.caption(f"{interval['samples']} fotogramas consecutivos · {interval['pair_runs']} coincidencias en el tramo")
        report["intervals"].append({k: v for k, v in interval.items() if k != "jpeg_base64"})
    st.download_button(
        "Descargar informe", json.dumps(report, ensure_ascii=False, indent=2),
        file_name="revision_factory_guardian.json", mime="application/json",
    )


def youtube_workspace():
    with st.form("youtube_reference"):
        url = st.text_input("Enlace de YouTube", placeholder="https://youtu.be/…", max_chars=2048)
        first, last = st.columns(2)
        start = first.text_input("Inicio (m:ss)", value="0:00", max_chars=8)
        end = last.text_input("Fin (opcional, m:ss)", placeholder="0:20", max_chars=8)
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
        st.link_button("Ver en YouTube desde el inicio indicado", reference.watch_url)


def clip_workspace():
    from factory_guardian.video import MAX_SECONDS, MAX_VIDEO_BYTES

    st.caption("Localiza tramos con posibles acercamientos entre peatones y montacargas.")
    with st.form("clip"):
        clip = st.file_uploader("Archivo MP4", type=["mp4"], help=f"Hasta {MAX_SECONDS} segundos y 10 MB.")
        example = st.checkbox("Usar clip de capacitación", disabled=not SAMPLE_CLIP.is_file())
        submitted = st.form_submit_button("Analizar clip", type="primary")
    if submitted:
        st.session_state.pop("video_review", None)
        if clip is not None and example:
            st.warning("Para revisar tu archivo, desmarca «Usar clip de capacitación».")
            return
        if clip is None and not example:
            st.warning("Adjunta un archivo MP4 o selecciona el clip de capacitación.")
            return
        content = SAMPLE_CLIP.read_bytes() if example else clip.getvalue()
        if len(content) > MAX_VIDEO_BYTES:
            st.error("Adjunta un clip de hasta 10 MB.")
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
            st.caption("Clip de capacitación · Sgt. David Greeson, U.S. Army")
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
    knowledge = load_knowledge()
    workspace = navigation(can_analyze_video, knowledge["notice"])
    if workspace == "overview":
        overview(knowledge, analyze)
    elif workspace in {"visual", "assistant"}:
        image_workspace(visual_first=workspace == "visual")
    elif workspace == "incidents":
        incidents_page(knowledge)
    elif workspace == "guides":
        guides_page(knowledge)
    elif workspace == "video":
        if can_analyze_video:
            st.subheader("Referencia de YouTube")
        youtube_workspace()
        if can_analyze_video:
            st.divider()
            st.subheader("Analizar un clip MP4")
            clip_workspace()
