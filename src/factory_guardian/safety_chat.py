"""Recupera orientación de seguridad y conserva el tema entre mensajes."""
import json
from pathlib import Path
import re

from sklearn.feature_extraction.text import TfidfVectorizer

from .bot import normalize, tokenize


GUIDE_WORDS = {"guia", "guias", "procedimiento", "procedimientos"}
EVENT_WORDS = {"evento", "eventos", "incidente", "incidentes", "antecedentes", "cuantos", "cuantas"}
INCIDENT_ID = re.compile(r"\bnm\s*-?\s*\d{3}\b")
URGENT = re.compile(r"\b(?:atrapad[oa]s?|atropellad[oa]s?|inconsciente[s]?|incendio|"
                    r"herid[oa]s?|lesion grave|no respira)\b")
NEGATED_HARM = re.compile(r"\b(?:sin|no hubo|no hay) (?:personas )?(?:herid[oa]s?|atrapad[oa]s?)\b")
WHO = re.compile(r"^(?:y )?quien(?:es)?\b")
WHO_FOLLOW_UP = re.compile(
    WHO.pattern + r" (?:(?:lo|la|eso|se) )?"
    r"(?:decide|determina|atiende|autoriza|revisa|hace|confirma|reporta|investiga|recibe|encarga)"
    r"(?: de eso)?$"
)
STEP_FOLLOW_UP = {"que pasos sigo", "cuales son los pasos", "que hago primero", "como procedo",
                  "y que pasos sigo", "y que hago primero", "que hago despues"}
HELP = (
    "Puedes preguntarme sobre montacargas, cruces peatonales, equipo de protección, estiba, "
    "derrames, señalización o reportes de incidentes. Para consultar el catálogo, "
    "escribe una zona o un ID. Por ejemplo, «Guía de Cruce C» o «Estado NM-001»."
)


def answer(reply, *, steps=(), context=None, source=None, urgent=False):
    return {"reply": reply, "steps": list(steps), "context": context, "source": source, "urgent": urgent}


class SafetyChat:
    def __init__(self, agent):
        self.agent = agent
        catalog = json.loads(Path(__file__).with_name("safety_knowledge.json").read_text(encoding="utf-8"))
        self.sources = catalog["sources"]
        self.topics = {topic["id"]: topic for topic in catalog["topics"]}
        self.terms = {
            key: tuple(" " + " ".join(tokenize(term)) + " " for term in topic["terms"])
            for key, topic in self.topics.items()
        }
        examples = [(key, text) for key, topic in self.topics.items()
                    for text in topic["questions"] + topic["terms"]]
        self.example_topics, prompts = zip(*examples)
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), preprocessor=normalize)
        self.index = self.vectorizer.fit_transform(prompts)

    def _topic_answer(self, key, *, responsible=False):
        topic = self.topics[key]
        source = {**self.sources[topic["source"]], "section": topic["section"]}
        if responsible:
            return answer(topic["responsible"], context=key, source=source)
        return answer(topic["reply"], steps=topic["steps"], context=key, source=source)

    def _catalog_answer(self, message, context=None):
        result = self.agent.analyze(message)["text"]
        if result["intent"] == "no_reconocida":
            return answer("Indica una zona o el ID del incidente. " + HELP)
        source = {"title": "Catálogo de Factory Guardian"}
        return answer(result["reply"], context=context, source=source)

    def _retrieve(self, text, phrase):
        exact = {key for key, terms in self.terms.items() if any(term in phrase for term in terms)}
        vector = self.vectorizer.transform([text])
        similarities = (self.index @ vector.T).toarray().ravel()
        scores = dict.fromkeys(exact or self.topics, 0.0)
        for key, score in zip(self.example_topics, similarities):
            if key in scores:
                scores[key] = max(scores[key], score)
        ranked = sorted(scores, key=scores.get, reverse=True)
        best = ranked[0]
        if not exact and scores[best] < 0.47:
            return answer("Necesito un poco más de contexto para orientar tu consulta. " + HELP)
        if len(ranked) > 1 and scores[best] - scores[ranked[1]] < 0.06:
            other = ranked[1]
            return answer(f"¿Quieres consultar sobre {self.topics[best]['title'].lower()} "
                          f"o sobre {self.topics[other]['title'].lower()}?")
        return self._topic_answer(best, responsible=bool(WHO.match(phrase.strip())))

    def reply(self, message, context=None):
        text = normalize(message)
        tokens = tokenize(message)
        words = set(tokens)
        phrase = " ".join(tokens)
        if URGENT.search(NEGATED_HARM.sub("", phrase)):
            return answer(
                "Si hay peligro inmediato, mantente a distancia y activa el plan de emergencias de la planta. "
                "Avisa al personal responsable por el canal interno.",
                source={**self.sources["materials"], "section": "apartado 7.2"},
                urgent=True,
            )
        if INCIDENT_ID.search(text) or phrase in {"estado", "estatus", "estado de un incidente"}:
            return self._catalog_answer(message)
        zones = self.agent.bot.matching_zones(tokens)
        if zones and words & GUIDE_WORDS:
            return self._catalog_answer(message, "catalog_guide")
        report_words = {"reportar", "reporto", "reporte", "avisar", "aviso"}
        if zones and words & EVENT_WORDS and not words & report_words:
            query = message if "antecedentes" not in words else f"Eventos en {', '.join(zones)}"
            return self._catalog_answer(query, "catalog_events")
        if zones and context in {"catalog_guide", "catalog_events"}:
            zone_words = set(tokenize(" ".join(zones)))
            if words <= zone_words | {"y", "en", "el", "la", "de"}:
                prefix = "Guía de" if context == "catalog_guide" else "Eventos en"
                return self._catalog_answer(f"{prefix} {', '.join(zones)}", context)
        if context in self.topics and WHO_FOLLOW_UP.fullmatch(phrase):
            return self._topic_answer(context, responsible=True)
        if context in self.topics and phrase in STEP_FOLLOW_UP:
            return self._topic_answer(context)
        if phrase in {"gracias", "muchas gracias"}:
            return answer("Con gusto. Puedes hacer otra consulta cuando lo necesites.", context=context)
        if phrase in {"hola", "buenas", "buenos dias", "buenas tardes", "ayuda", "que puedes hacer"}:
            return answer(HELP)
        return self._retrieve(text, f" {phrase} ")
