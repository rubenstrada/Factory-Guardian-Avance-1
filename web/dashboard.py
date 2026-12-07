"""Navegación y panel de supervisión de Factory Guardian."""
from collections import Counter
from html import escape
from pathlib import Path

import streamlit as st


PAGES = {
    "overview": ("Vista general", "Seguimiento de incidentes, inspección visual y procedimientos de seguridad.", "dashboard"),
    "assistant": ("Asistente", "Consulta el estado de un incidente, los antecedentes de una zona o una guía de seguridad.", "forum"),
    "visual": ("Inspección visual", "Adjunta una imagen del área que quieres revisar.", "photo_camera"),
    "incidents": ("Incidentes", "Filtra el registro por zona y estado.", "warning"),
    "guides": ("Procedimientos", "Busca una guía de seguridad por zona.", "description"),
}


def go_to(page):
    st.session_state["page"] = page


def navigation(can_analyze_video, data_notice):
    st.html(Path(__file__).with_name("dashboard.css"))
    pages = {
        **PAGES,
        "video": (
            "Revisión de video" if can_analyze_video else "Videos de referencia",
            "Revisa un tramo de YouTube o analiza un clip MP4." if can_analyze_video
            else "Selecciona el tramo de YouTube que quieres revisar.",
            "smart_display",
        ),
    }
    current = st.session_state.get("page", "overview")
    with st.sidebar:
        st.html(
            '<div class="fg-brand"><span class="fg-mark" aria-hidden="true">FG</span>'
            '<div><strong>Factory Guardian</strong><small>Seguridad industrial</small></div></div>'
        )
        for route, (label, _, icon) in pages.items():
            st.button(
                label, icon=f":material/{icon}:", key=f"nav-{route}", width="stretch",
                type="primary" if current == route else "secondary",
                on_click=go_to, args=(route,),
            )
        with st.popover("Datos de muestra", icon=":material/info:", width="stretch"):
            st.write(data_notice)
    title, subtitle, _ = pages[current]
    with st.container(key="page-heading", gap="xxsmall"):
        st.title(title, anchor=False)
        st.markdown(subtitle)
    return current


def incident_table(events):
    if not events:
        st.info("Sin incidentes para los filtros seleccionados. Cambia la zona o el estado para ampliar la búsqueda.")
        return
    st.dataframe(
        {
            "ID": [event["id"] for event in events],
            "Descripción": [event["description"] for event in events],
            "Zona": [event["zone"] for event in events],
            "Estado": [event["status"] for event in events],
        },
        column_config={"Descripción": st.column_config.TextColumn(width="stretch")},
        hide_index=True, width="stretch",
    )


def incident_preview(events):
    if not events:
        st.info("Sin incidentes en el registro.")
        return
    status_classes = {"Abierto": "open", "En revisión": "review", "Cerrado": "closed"}
    rows = []
    for event in events:
        status = event["status"]
        rows.append(
            f'<tr><th scope="row">{escape(event["id"])}</th>'
            f'<td>{escape(event["description"])}</td><td>{escape(event["zone"])}</td>'
            f'<td><span class="fg-status {status_classes.get(status, "")}">{escape(status)}</span></td></tr>'
        )
    st.html(
        '<div class="fg-table-wrap"><table class="fg-table" aria-label="Registro de incidentes">'
        '<thead><tr><th scope="col">ID</th><th scope="col">Descripción</th>'
        '<th scope="col">Zona</th><th scope="col">Estado</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def incidents_page(knowledge):
    events = knowledge["events"]
    zone_filter, status_filter = st.columns(2)
    zone = zone_filter.selectbox("Zona", [None, *knowledge["zones"]], key="incident-region",
                                format_func=lambda value: value or "Todas las zonas")
    statuses = sorted({event["status"] for event in events})
    status = status_filter.selectbox("Estado", [None, *statuses],
                                     format_func=lambda value: value or "Todos los estados")
    incident_table([event for event in events if (zone is None or event["zone"] == zone)
                    and (status is None or event["status"] == status)])


def guides_page(knowledge):
    zone = st.selectbox("Zona", [None, *knowledge["zones"]],
                        format_func=lambda value: value or "Todas las zonas")
    guides = [guide for guide in knowledge["guides"] if zone is None or guide["zone"] == zone]
    for guide in guides:
        with st.container(key=f"guide-{guide['id']}"):
            st.subheader(f"{guide['id']} · {guide['zone']}", anchor=False)
            st.write(guide["text"])
    if not guides:
        st.info("Sin guías registradas para esta zona. Selecciona otra zona para consultar el catálogo.")


def zone_chart(counts):
    scale = max(counts.values(), default=0) or 1
    rows = [
        f'<li><span>{escape(zone)}</span><strong>{count}</strong>'
        f'<div class="fg-track" aria-hidden="true"><span style="width:{count / scale:.1%}"></span></div></li>'
        for zone, count in counts.items()
    ]
    st.html(f'<ul class="fg-chart">{"".join(rows)}</ul>')


def overview(knowledge, analyze):
    events = knowledge["events"]
    by_status = Counter(event["status"] for event in events)
    by_zone = Counter(event["zone"] for event in events)
    counts = {
        "Incidentes registrados": len(events),
        "En revisión": by_status["En revisión"],
        "Cerrados": by_status["Cerrado"],
        "Zonas registradas": len(knowledge["zones"]),
    }
    with st.container(key="overview-metrics"):
        for index, (column, (label, value)) in enumerate(zip(st.columns(4), counts.items())):
            with column.container(key=f"metric-{index}"):
                st.metric(label, value)

    with st.container(key="overview-workspaces"):
        workspace, assistant = st.columns([2.55, 1])
        with workspace:
            st.subheader("Acciones rápidas", anchor=False)
            with st.container(key="shortcuts", horizontal=True):
                for route, label in (("assistant", "Consultar al asistente"),
                                     ("visual", "Analizar una imagen"),
                                     ("guides", "Buscar un procedimiento"),
                                     ("video", "Revisar video")):
                    icon = PAGES[route][2] if route in PAGES else "smart_display"
                    st.button(
                        label, icon=f":material/{icon}:", key=f"shortcut-{route}",
                        type="primary" if route == "assistant" else "secondary",
                        on_click=go_to, args=(route,),
                    )
            with st.container(key="overview-incidents"):
                table, chart = st.columns([1.8, 1])
                with table.container(key="incident-card"):
                    st.subheader("Registro de incidentes", anchor=False)
                    incident_preview(events[:4])
                    st.button("Ver todos los incidentes", icon=":material/arrow_forward:",
                              key="view-incidents", on_click=go_to, args=("incidents",))
                with chart.container(key="chart-card"):
                    st.subheader("Incidentes por zona", anchor=False)
                    zone_chart({zone: by_zone[zone] for zone in knowledge["zones"]})
        with assistant.container(key="quick-assistant", gap="small"):
            st.subheader(":material/smart_toy: Asistente de seguridad", anchor=False)
            st.write("Busca un incidente por ID o consulta una zona.")
            with st.form("quick-assistant-form", border=False):
                message = st.text_input("Tu consulta", placeholder="Estado NM-001", max_chars=2000)
                send = st.form_submit_button("Consultar", type="primary", width="stretch",
                                             icon=":material/send:")
            if send:
                if message.strip():
                    st.session_state["quick-assistant-result"] = analyze(message)
                else:
                    st.session_state.pop("quick-assistant-result", None)
                    st.warning("Escribe la consulta que quieres enviar al asistente.")
            if result := st.session_state.get("quick-assistant-result"):
                st.markdown(result["text"]["reply"])
