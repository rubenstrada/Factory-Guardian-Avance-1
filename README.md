# Factory Guardian

Asistente en español para consultar antecedentes ficticios sobre interacciones entre peatones y montacargas y clasificar escenas sintéticas de almacén. Está dirigido a supervisores y personal de seguridad. El registro conserva cuatro eventos de ejemplo y una guía demostrativa.

El trabajo parte del [Avance 1](docs/reporte.md). El chatbot NLTK, la base JSON, el notebook, la terminal y sus pruebas siguen disponibles. El Avance 2 incorpora TF-IDF, SVM y EfficientNet-B0. La aplicación final coordina los módulos mediante un agente híbrido que se utiliza desde Streamlit y una API REST Flask.

[Abrir Factory Guardian desde Cloudflare](https://factory-guardian.ruben-estrada.workers.dev/) · [Abrir directamente en Streamlit Community Cloud](https://factory-guardian-rubenstrada.streamlit.app/).

La aplicación pública incluye el chat de seguridad, la inspección guiada de imágenes y la revisión de referencias de YouTube. El análisis de archivos MP4 aparece cuando su detector está disponible en el backend. El [manual de despliegue](docs/despliegue/cloudflare.md) explica dónde corre cada componente y cómo comprobar los enlaces.

## Entregas académicas

Cada etapa enlaza la revisión de código que se evaluó, sus pruebas y la evidencia correspondiente. El código se mantiene en un repositorio común.

| Etapa | Guía |
| --- | --- |
| [Avance 1](docs/entregas/avance-1.md) | Chatbot de reglas con NLTK, catálogo, notebook y conversaciones de prueba. |
| [Avance 2](docs/entregas/avance-2.md) | TF-IDF y SVM, EfficientNet-B0, evaluación e integración de texto e imagen. |
| [Proyecto Final](docs/entregas/proyecto-final.md) | Agente híbrido, API Flask, Streamlit, chat, inspección guiada y despliegue. |

[Mapa del repositorio y versiones de entrega](docs/entregas/README.md)

## Ejecutar

Usa Python 3.12 para reproducir el entorno de evaluación y despliegue.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

La **Vista general** reúne los conteos del catálogo, el registro por zona y una consulta rápida. En **Inspección visual**, adjunta un JPEG, PNG o WebP o marca **Usar imagen de referencia**. Las vistas de **Incidentes** y **Procedimientos** permiten filtrar el catálogo simulado documentado en el [reporte del Avance 1](docs/reporte.md). Las puntuaciones del modelo se consultan en **Detalles del análisis**.

La interfaz llama a Flask por HTTP. Si `FACTORY_GUARDIAN_API_URL` está definida, usa ese servicio. De lo contrario, inicia Flask en un puerto local del mismo host con Waitress.

La terminal del Avance 1 sigue disponible con `python -m factory_guardian.cli`. Para ejecutar Flask en `127.0.0.1:5000` de forma independiente usa `python -m web.api`. Flask publica `GET /health` y `POST /api/v1/analyze`. El segundo recibe JSON con `message` o formulario con `message` e `image`.

## Chat de seguridad

Escribe una pregunta sobre revisión de montacargas, cruces peatonales, EPP, estiba, derrames, señalización o reporte de incidentes. Por ejemplo, pregunta qué protección necesitas en el almacén y después quién la determina. Para el catálogo, prueba `Estado NM-001` o `Guía de Cruce C`.

La recuperación usa coincidencias de términos y similitud TF-IDF de caracteres con un [catálogo de orientación y referencias oficiales](src/factory_guardian/safety_knowledge.json). Las respuestas muestran la norma y el apartado consultable. El chat puede pedir precisión cuando falta contexto. Las consultas de zonas, guías e IDs usan el agente híbrido existente. El historial se conserva en la sesión de Streamlit.

`POST /api/v1/safety-chat` recibe JSON con `message` y un `context` opcional. Devuelve `reply`, `steps`, `source`, `urgent` y el `context` que el cliente puede reenviar en el siguiente turno.

## Inspección visual guiada

La inspección muestra las etapas que reporta Flask a medida que se ejecutan. Antes de estimar la categoría, mide el tamaño de la imagen, la proporción de zonas muy oscuras o muy claras y el detalle de bordes. Los umbrales son orientativos. La interfaz pide revisar por separado qué partes del área y del equipo aparecen en el encuadre.

La segunda imagen superpone un mapa [Grad-CAM](https://arxiv.org/abs/1610.02391) calculado con la categoría estimada y la última capa convolucional de EfficientNet. El mapa señala influencia sobre la predicción con una resolución espacial aproximada. La categoría y su puntuación se evalúan junto con la escena original y el contexto del supervisor.

Con una imagen adjunta, el cliente puede solicitar `Accept: application/x-ndjson` en `POST /api/v1/analyze`. Se emite un objeto por línea con la etapa iniciada o la medición obtenida. El último objeto contiene el resultado o un mensaje de error. Los clientes existentes pueden seguir recibiendo JSON en la misma ruta.

El supervisor puede confirmar o descartar la observación, o solicitar otra toma, con un motivo. El registro descargable incluye el identificador de solicitud, la predicción original y la decisión humana. Se conserva en la sesión y se exporta en JSON para guardar una copia.

## Revisión de video

En **Videos de referencia** puedes pegar el enlace de un video, elegir el inicio y un fin opcional con el formato `m:ss` y abrir el tramo. El enlace **Ver en YouTube desde el inicio indicado** abre el video en el momento elegido. En una instalación con el detector, este formulario aparece en **Revisión de video**, junto a la carga del clip autorizado.

Sube un MP4 de hasta 20 segundos o usa el clip de capacitación. La aplicación señala intervalos de proximidad aparente, con marcas de tiempo y fotogramas anotados. El seguimiento usa detección de personas y montacargas, y criterios geométricos en píxeles.

```powershell
python -m pip install -r requirements-video.txt
python scripts/prepare_video_model.py
python -m streamlit run streamlit_app.py
```

Para verificar el servicio por HTTP, ejecuta `python scripts/verify_video.py` con Flask activo. [Método, procedencia, verificación y límites](docs/revision_video.md).

## Repetir la evaluación

```powershell
python -m pip install -e ".[dev]"
python -m pip install pyarrow
python scripts/train_text.py
python scripts/prepare_images.py
python scripts/train_vision.py
python -m pytest -q
python scripts/run_conversations.py --output-dir .cache/conversaciones
python scripts/verify_application.py
```

La última comprobación usa un servidor Flask ya iniciado. La preparación visual descarga el dataset y verifica su integridad y la separación por fotograma. El entrenamiento requiere los pesos de ImageNet de Torchvision. Los archivos de escena se descargan localmente. La imagen de demostración es `forklift_0065.jpg`, de [Jaskirat Singh Sohal](https://huggingface.co/datasets/Jsohal174/warehouse-safety-hazard-dataset), CC BY 4.0, y se redistribuye sin modificación con un nombre descriptivo. Fue elegida porque permite mostrar una inferencia acertada. Las métricas se calculan sobre el conjunto completo de prueba.

| Recurso | Contenido |
| --- | --- |
| [Reporte del Avance 1](docs/reporte.md) y [guía](docs/guia_tecnica.md) | Alcance original, casos y ejecución del chatbot |
| [Decisiones](docs/decisiones_entregas.md) | Continuidad, metodología y criterios de aceptación |
| [Estado verificado](docs/ESTADO_VERIFICADO.md) | Evidencia y límites de las comprobaciones |
| [Artefactos](artifacts/) | Métricas, particiones, casos HTTP y transcripciones |
| [Modelos](models/) | Artefactos de inferencia producidos localmente |

El sistema se evaluó con registros ficticios y escenas sintéticas. Toda decisión de seguridad requiere revisión humana, procedimientos aprobados y datos representativos de la planta.
