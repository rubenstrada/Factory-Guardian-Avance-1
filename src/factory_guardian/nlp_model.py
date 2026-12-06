"""Representación TF-IDF y clasificación SVM de consultas en español."""
from pathlib import Path

import joblib
from nltk.stem.snowball import SnowballStemmer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from .bot import tokenize

# Conserva negaciones y verbos que pueden cambiar la intención.
SPANISH_STOPWORDS = frozenset({
    "a", "al", "con", "de", "del", "el", "en", "es", "esto", "esta", "este",
    "la", "las", "lo", "los", "me", "mi", "para", "por", "que", "se", "su",
    "te", "un", "una", "unas", "unos", "y", "hay", "porfavor", "favor",
})
_STEMMER = SnowballStemmer("spanish")


def preprocess_tokens(text: str) -> list[str]:
    """Normalización y tokenización del bot, stopwords y stemming Snowball."""
    return [_STEMMER.stem(word) for word in tokenize(text) if word not in SPANISH_STOPWORDS]


def build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer=preprocess_tokens, lowercase=False)),
        ("classifier", LinearSVC(C=1.0, random_state=42)),
    ])


def classify_intent(model: Pipeline, text: str) -> str | None:
    features = model.named_steps["tfidf"].transform([text])
    if features.nnz == 0:
        return None
    return str(model.named_steps["classifier"].predict(features)[0])


def load_pipeline(path: str | Path):
    """Carga un artefacto producido y distribuido por el repositorio."""
    return joblib.load(path)
