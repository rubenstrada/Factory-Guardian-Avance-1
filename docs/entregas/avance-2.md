# Avance 2

El avance amplía el chatbot con clasificación de intenciones y agrega el análisis de escenas de almacén. El flujo combina texto e imagen en una misma solicitud y devuelve la respuesta del catálogo junto con la categoría visual estimada.

[Revisión `entrega-avance-2`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/entrega-avance-2) · [Decisiones técnicas](../decisiones_entregas.md)

| Requisito | Código, datos y evidencia |
| --- | --- |
| Datos y preprocesamiento textual | [140 consultas etiquetadas](../../data/text/intent_examples.csv) · [Normalización, tokenización, stopwords, stemming y TF-IDF](../../src/factory_guardian/nlp_model.py) |
| Clasificador de intenciones | [Entrenamiento SVM](../../scripts/train_text.py) · [Métricas y matriz](../../artifacts/nlp_metrics.json) · [35 predicciones](../../artifacts/nlp_predictions.csv) |
| Conjunto de imágenes | [Origen, licencia y particiones](../../artifacts/vision_dataset.json) · [Manifiesto](../../artifacts/vision_manifest.csv) · [Preparación por fotograma base](../../scripts/prepare_images.py) |
| Clasificador visual | [Transferencia con EfficientNet-B0](../../scripts/train_vision.py) · [Métricas y matriz](../../artifacts/vision_metrics.json) · [184 predicciones](../../artifacts/vision_predictions.csv) |
| Integración texto e imagen | [Agente](../../src/factory_guardian/agent.py) · [Pruebas del avance](../../tests/test_phase2.py) · [Pruebas de integración](../../tests/test_entregas.py) · [Caso conjunto y manejo de errores por HTTP](../../artifacts/application_verification.json) |

## Reproducir

En un checkout de `entrega-avance-2`, con Python 3.12, instala los requisitos de esa versión antes de correr las pruebas.

```powershell
git switch --detach entrega-avance-2
python -m pip install -r requirements.txt
python -m pip install -e ".[dev]"
python -m pip install pyarrow
python -m pytest -q tests/test_phase2.py tests/test_entregas.py
python scripts/train_text.py --results .cache/avance2/texto --model .cache/avance2/intent_svm.joblib
python scripts/prepare_images.py --output .cache/avance2/imagenes --results .cache/avance2/vision
python scripts/train_vision.py --images .cache/avance2/imagenes --results .cache/avance2/vision --output .cache/avance2/vision_efficientnet.pth
```

La evaluación obtuvo 74,29 % de exactitud y 74,52 % de F1 macro en texto. En imagen obtuvo 65,76 % de exactitud, 66,32 % de precisión macro, 62,36 % de recall macro y 63,08 % de F1 macro. Las consultas son sintéticas y las escenas se agruparon por fotograma para separar entrenamiento, validación y prueba.

## Decisiones y uso de herramientas

Usé herramientas de IA para ordenar la preparación, apoyar la implementación y revisar las pruebas. Me apoyé en las predicciones guardadas para decidir qué mejorar. Los errores de ayuda me llevaron a plantear más ejemplos de esa intención y las omisiones de apilamiento reforzaron la necesidad de conservar la revisión humana. [Evaluación textual](../../artifacts/nlp_metrics.json) · [Evaluación visual](../../artifacts/vision_metrics.json)

La consigna pide el informe en PDF. Sus figuras y el análisis de errores se apoyan en el manifiesto, las predicciones y la prueba conjunta enlazados aquí.

Fuente académica `09_DESARROLLO_APLICACIONES_IA.md`, sección Avance de proyecto 2. FUENTE `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`. [Consigna](https://cursos.tecmilenio.mx/courses/254558/assignments/4618659)
