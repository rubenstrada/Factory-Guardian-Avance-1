"""Consultas deterministas con NLTK y una base de conocimiento ficticia.

Cada mensaje es independiente. No se registran eventos ni se envían alertas.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata

from nltk.tokenize import wordpunct_tokenize


@dataclass(frozen=True)
class Reply:
    """Intención identificada y respuesta que puede mostrar cualquier interfaz."""
    intent: str
    text: str


def normalize(text: str) -> str:
    """Ignora mayúsculas y acentos sin descargar modelos de lenguaje."""
    return "".join(
        char for char in unicodedata.normalize("NFD", text.casefold())
        if unicodedata.category(char) != "Mn"
    )


def tokenize(text: str) -> tuple[str, ...]:
    """La tokenización NLTK produce las unidades usadas por las reglas."""
    return tuple(token for token in wordpunct_tokenize(normalize(text)) if token.isalnum())


def load_knowledge(path=None) -> dict:
    """Carga JSON local; la ausencia de una fuente no se disimula con datos inventados."""
    source = Path(path) if path is not None else Path(__file__).with_name("knowledge.json")
    return json.loads(source.read_text(encoding="utf-8"))


class FactoryGuardianBot:
    """Chatbot de solo consultas con ocho intenciones y reglas ordenadas."""

    def __init__(self, knowledge_path=None):
        self.knowledge = load_knowledge(knowledge_path)

    def matching_zones(self, tokens):
        words = " " + " ".join(tokens) + " "
        return tuple(zone for zone in self.knowledge["zones"]
                     if " " + " ".join(tokenize(zone)) + " " in words)

    def _zone(self, tokens):
        return next(iter(self.matching_zones(tokens)), None)

    def _ask_zone(self):
        zones = ", ".join(self.knowledge["zones"])
        return f"Vuelve a enviar la consulta completa con una zona del catálogo ({zones})."

    def respond(self, text: str) -> Reply:
        """Resuelve primero las consultas útiles; después ayuda, cierre y saludo."""
        tokens = tokenize(text)
        words = set(tokens)
        zone = self._zone(tokens)
        identifier = re.search(r"\bnm\s*-?\s*(\d{3})\b", normalize(text))

        if words & {"alcance", "camara", "camaras", "llm", "alerta", "alertas",
                    "registrar", "guardar", "detectar"}:
            return Reply("alcance", "Puedes consultar incidentes por zona, verificar su estado y buscar procedimientos. "
                         "Las cámaras en vivo, las alertas automáticas y el registro de incidentes "
                         "no están disponibles desde el asistente.")

        if identifier or words & {"estado", "estatus"}:
            if identifier is None:
                return Reply("consultar_estado", "Incluye el ID completo del incidente. Por ejemplo, «Estado NM-001».")
            event_id = "NM-" + identifier.group(1)
            event = next((item for item in self.knowledge["events"] if item["id"] == event_id), None)
            if event is None:
                return Reply("consultar_estado", f"El incidente {event_id} no aparece en el registro. Revisa el ID.")
            return Reply("consultar_estado", f"El incidente {event_id} figura como «{event['status']}» en {event['zone']}.")

        if words & {"procedimiento", "procedimientos", "guia", "guias"}:
            if zone is None:
                return Reply("consultar_procedimiento", self._ask_zone())
            guide = next((item for item in self.knowledge["guides"] if item["zone"] == zone), None)
            if guide is None:
                return Reply("consultar_procedimiento", f"No hay guía registrada para {zone}. "
                             "Solicita el procedimiento vigente al responsable de seguridad.")
            return Reply("consultar_procedimiento", f"{guide['id']} · {zone}. {guide['text']}")

        if words & {"evento", "eventos", "incidente", "incidentes", "near", "miss", "cuantos", "cuantas"}:
            if zone is None:
                return Reply("consultar_eventos", self._ask_zone())
            count = sum(item["zone"] == zone for item in self.knowledge["events"])
            noun = "registro" if count == 1 else "registros"
            return Reply("consultar_eventos", f"{zone} tiene {count} {noun} de incidentes.")

        if words & {"ayuda", "opciones", "consultas"}:
            return Reply("ayuda", "Consulta incidentes por zona, verifica su estado o busca una guía. "
                         "Prueba «Incidentes en Cruce C», «Estado NM-001» o «Guía de Cruce C».")
        if words & {"adios", "hasta", "salir", "chau"}:
            return Reply("despedida", "Hasta luego.")
        if words & {"hola", "buenos", "buenas", "saludos"}:
            return Reply("saludo", "Soy el asistente de Factory Guardian. Puedo ayudarte a consultar incidentes y procedimientos. "
                         "Prueba con «Estado NM-001» o «Incidentes en Cruce C».")
        return Reply("no_reconocida", "No reconozco esa consulta. Incluye una zona o el ID del incidente. "
                     "Escribe «ayuda» para ver ejemplos.")
