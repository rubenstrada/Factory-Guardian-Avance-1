"""Conversación de seguridad en Streamlit."""
import requests
import streamlit as st


SUGGESTIONS = {
    "Revisión de montacargas": "¿Qué reviso antes de operar un montacargas?",
    "Equipo de protección": "¿Qué protección personal necesito en el almacén?",
    "Cruces peatonales": "¿Cómo cruzo si circulan montacargas?",
}


def ask_safety(api_url, message, context):
    with requests.post(
        f"{api_url()}/api/v1/safety-chat",
        json={"message": message, "context": context},
        timeout=(5, 20),
    ) as response:
        response.raise_for_status()
        return response.json()


def clear_chat():
    st.session_state.pop("safety-history", None)
    st.session_state.pop("safety-context", None)


def show_answer(result):
    with st.chat_message("assistant", avatar=":material/shield:"):
        if result["urgent"]:
            st.warning(result["reply"], icon=":material/emergency:")
        else:
            st.write(result["reply"])
        if result["steps"]:
            st.markdown("\n".join(f"{index}. {step}" for index, step in enumerate(result["steps"], start=1)))
        if source := result["source"]:
            citation = source["title"]
            if url := source.get("url"):
                citation = f"[{citation} · {source['section']}]({url})"
            st.caption(f"Fuente · {citation}")


def chat_workspace(api_url):
    history = st.session_state.setdefault("safety-history", [])
    first_message = not history
    suggested = None
    with st.container(key="safety-chat", width=960):
        if history:
            st.button("Nueva conversación", icon=":material/add_comment:", on_click=clear_chat)
        else:
            with st.container(key="safety-prompts", horizontal=True):
                for label, prompt in SUGGESTIONS.items():
                    if st.button(label):
                        suggested = prompt

        conversation = st.container(height=420, key="safety-conversation", autoscroll=True)
        typed = st.chat_input("Escribe tu pregunta de seguridad…", max_chars=2000, key="safety-question")
        with conversation:
            if not history and not (typed or suggested):
                st.markdown("**¿En qué puedo ayudarte?**")
                st.caption("Empieza con una pregunta o consulta el registro con un ID, como Estado NM-001.")
            for message, result in history:
                with st.chat_message("user"):
                    st.text(message)
                show_answer(result)
            if message := (typed or suggested or "").strip():
                with st.chat_message("user"):
                    st.text(message)
                try:
                    with st.spinner("Consultando fuentes de seguridad…"):
                        result = ask_safety(api_url, message, st.session_state.get("safety-context"))
                    if not isinstance(result, dict) or not isinstance(result.get("reply"), str):
                        raise ValueError("Respuesta inválida del servicio")
                    st.session_state["safety-context"] = result["context"]
                    show_answer(result)
                except (requests.RequestException, KeyError, TypeError, ValueError):
                    result = {
                        "reply": "El chat no pudo completar la consulta. Vuelve a enviar tu pregunta.",
                        "steps": [], "source": None, "urgent": False,
                    }
                    show_answer(result)
                history.append((message, result))
                if first_message:
                    st.rerun()
