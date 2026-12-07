# Avance 1

Factory Guardian comenzó como un chatbot de consultas sobre peatones y montacargas. El asistente recupera eventos por zona, estados por identificador y una guía del catálogo. NLTK normaliza y tokeniza el mensaje para que las reglas puedan responder o pedir los datos faltantes.

[Revisión `entrega-avance-1`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/entrega-avance-1) · [Reporte metodológico](../reporte.md) · [Guía técnica](../guia_tecnica.md) · [Uso de herramientas](../uso_de_ia.md)

| Recurso | Archivo |
| --- | --- |
| Chatbot y catálogo | [`bot.py`](../../src/factory_guardian/bot.py) · [`knowledge.json`](../../src/factory_guardian/knowledge.json) |
| Formas de ejecución | [Terminal](../../src/factory_guardian/cli.py) · [Notebook](../../notebooks/Factory_Guardian_Avance_1.ipynb) |
| Casos | [Pruebas del chatbot](../../tests/test_bot.py) · [Conversaciones esperadas](../../tests/conversations.json) · [Pruebas del notebook](../../tests/test_notebook.py) |
| Resultados | [Transcripciones](../../artifacts/conversations.md) · [Pruebas JUnit](../../artifacts/test_results.xml) · [Ejecución en Colab](../../artifacts/colab/ejecucion_colab.jpg) |

## Reproducir

Usa el código de la etiqueta histórica, en un checkout dedicado a la revisión.

```powershell
git switch --detach entrega-avance-1
python -m pip install -e ".[dev]"
python -m factory_guardian.cli
python -m pytest -q tests/test_bot.py tests/test_notebook.py
python scripts/run_conversations.py --output-dir .cache/avance1
```

La ejecución original registró 26 pruebas y diez conversaciones con 20 turnos aprobados. Los casos comprueban las reglas sobre un catálogo simulado. [Resumen original](../../artifacts/verification_summary.json)

Fuente académica `09_DESARROLLO_APLICACIONES_IA.md`, sección Avance de proyecto 1. FUENTE `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`.
