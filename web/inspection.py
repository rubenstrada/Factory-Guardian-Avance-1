"""Seguimiento de la inferencia visual y registro de la revisión en Streamlit."""
from base64 import b64decode
from datetime import datetime, timezone
from io import BytesIO
import json

from PIL import Image, ImageOps
import streamlit as st


STREAM_TYPE = "application/x-ndjson"
REVIEW_OPTIONS = ["Confirmar observación", "Descartar observación", "Solicitar otra toma"]


def read_inspection(response, progress):
    for line in response.iter_lines(chunk_size=None):
        if not line:
            continue
        event = json.loads(line)
        stage = event["stage"]
        if stage == "validating":
            progress.write("Archivo recibido. Revisando que la imagen se pueda abrir.")
        elif stage == "quality":
            width, height = event["quality"]["resolution_px"]
            progress.write(f"Toma de {width} × {height} px. Se midieron la iluminación y el detalle de bordes.")
        elif stage == "classifying":
            progress.update(label="Estimando la categoría…")
            progress.write("EfficientNet compara la escena con las categorías que aprendió.")
        elif stage == "explaining":
            progress.update(label="Calculando el mapa de influencia…")
            progress.write("Se calculan las zonas de la imagen que influyeron en la categoría elegida.")
        elif stage == "result":
            return event["result"]
        elif stage == "failed":
            return {"error": event["error"]}
    raise ValueError("El servicio cerró la conexión antes de enviar el resultado.")


def show_quality(quality):
    st.subheader("Calidad de la toma", anchor=False)
    width, height = quality["resolution_px"]
    resolution, shadows, highlights = st.columns(3)
    resolution.markdown(f"**Resolución**\n\n{width} × {height} px")
    shadows.markdown(f"**Sombras profundas**\n\n{quality['shadow_fraction']:.0%}")
    highlights.markdown(f"**Zonas muy claras**\n\n{quality['highlight_fraction']:.0%}")
    for notice in quality["notices"]:
        st.warning(notice)
    if quality["edge_detail"] is not None:
        st.caption(f"Detalle de bordes · {quality['edge_detail']:.1f} de 255. Medición orientativa.")
    st.caption("Para evaluar el ángulo, comprueba que la toma muestre el suelo, la ruta peatonal y el área de maniobra. "
               "Si hay puntos ciegos o el equipo queda cortado, solicita otra toma.")


def show_visual_evidence(image, content, caption):
    with Image.open(BytesIO(content)) as raw:
        oriented = ImageOps.exif_transpose(raw)
        oriented.thumbnail((900, 900), Image.Resampling.LANCZOS)
        preview = oriented.convert("RGB")
    focus_map = image.get("focus_map_jpeg")
    if focus_map:
        original, focus = st.columns(2)
        original.image(preview, caption=caption, width="stretch")
        focus.image(b64decode(focus_map), caption="Mapa de influencia de la categoría estimada", width="stretch")
        st.caption("El color naranja destaca las zonas que más influyeron en la predicción. "
                   "Compara el mapa con la escena y verifica si se distingue el hallazgo.")
    else:
        st.image(preview, caption=caption, width=480)
        st.caption("El mapa de influencia no está disponible para esta toma. Puedes revisar la imagen original.")


def supervisor_review(request_id, image):
    reviews = st.session_state.setdefault("visual-reviews", {})
    saved = reviews.get(request_id)
    with st.form(f"review-{request_id}"):
        st.subheader("Revisión del supervisor", anchor=False)
        initial_choice = REVIEW_OPTIONS.index(saved["decision"]) if saved else None
        decision = st.radio("Decisión", REVIEW_OPTIONS, index=initial_choice,
                            key=f"review-decision-{request_id}", horizontal=True)
        reason = st.text_area("Motivo", value=saved["reason"] if saved else "", max_chars=500,
                              key=f"review-reason-{request_id}",
                              placeholder="Por ejemplo, el área está oculta por la carga.")
        submitted = st.form_submit_button("Guardar revisión", type="primary")
    if submitted:
        if decision is None or not reason.strip():
            st.warning("Selecciona una decisión y escribe el motivo.")
            return
        reviews[request_id] = {
            "request_id": request_id,
            "reviewed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "prediction": image["label_es"],
            "score_uncalibrated": image["probability_uncalibrated"],
            "quality": image.get("quality"),
            "decision": decision,
            "reason": reason.strip(),
        }
    if request_id in reviews:
        st.success(f"Revisión guardada · {reviews[request_id]['decision']}")


def show_review_log():
    reviews = st.session_state.get("visual-reviews")
    if reviews:
        with st.expander("Registro de revisiones de la sesión"):
            st.dataframe(
                [{"ID": item["request_id"], "Predicción": item["prediction"],
                  "Decisión": item["decision"], "Motivo": item["reason"]} for item in reversed(list(reviews.values()))],
                hide_index=True, width="stretch",
            )
            st.caption("Descarga el registro para conservar tus decisiones al cerrar la sesión.")
            st.download_button("Descargar registro", json.dumps(list(reviews.values()), ensure_ascii=False, indent=2),
                               file_name="revisiones_factory_guardian.json", mime="application/json")
