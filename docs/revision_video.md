# Factory Guardian con revisión de clips

La clasificación de escenas con EfficientNet-B0 sigue resolviendo el requisito académico del Avance 2. El modo de video responde otra pregunta del supervisor: qué tramo de un clip conviene revisar cuando una persona y un montacargas aparecen cerca en la imagen. Los dos resultados tienen finalidades y métricas distintas.

## Mejoras aplicadas a consulta e imagen

- El agente devuelve una aclaración cuando una pregunta de eventos o guías menciona más de una zona.
- Se muestra la imagen analizada junto a la salida. Una escena de color prácticamente uniforme se devuelve como «Imagen no evaluable». La comprobación es un filtro concreto de calidad de imagen.
- La salida asociada a la clase `safe` exige revisión de la escena. En la evaluación de 184 imágenes, el clasificador asignó esa clase a 31 de las 134 escenas etiquetadas con alguna de las cuatro anomalías. [Matriz y métricas de EfficientNet](../artifacts/vision_metrics.json)

## Recorrido de video

En **Videos de referencia**, pega un enlace a un video individual y elige las marcas de inicio y fin. El reproductor oficial abre el tramo en el navegador. Para pedir inferencia, carga el fragmento de tu archivo original autorizado en la sección MP4. El detector procesa ese archivo y muestra sus resultados desde el segundo cero del recorte. [Parámetros del reproductor de YouTube](https://developers.google.com/youtube/player_parameters)

1. Streamlit acepta un MP4 de hasta 20 segundos, 10 MiB y 1920 × 1080 píxeles. El usuario puede cargar un clip propio o elegir el clip de capacitación. Flask valida la solicitud.
2. PyAV decodifica el clip en memoria y se muestrea un fotograma cada 0,5 segundos. Grounding DINO Tiny devuelve cajas de personas y montacargas mediante las etiquetas `person` y `forklift`. Se usa un checkpoint publicado por IDEA-Research y fijado por revisión, sin ajuste con los clips de capacitación.
3. El seguimiento asocia detecciones de la misma clase en fotogramas consecutivos por su intersección geométrica. La separación se calcula en la imagen entre puntos inferiores centrales y se divide por el ancho en píxeles de la caja del montacargas. Se excluyen puntos de persona dentro de la caja del vehículo para reducir casos que podrían corresponder al operador.
4. Una pareja debe estar dentro del umbral de 0,9 anchos en al menos dos muestras consecutivas. Si su separación aparente disminuye al menos 0,15 anchos, el tramo puede aparecer como acercamiento aparente. Los tramos superpuestos se reúnen y se conserva un fotograma anotado de referencia.
5. La interfaz muestra el video, el intervalo en segundos, los fotogramas analizados, las etiquetas y la evidencia visual. Ofrece descargar resultados en JSON. La API admite un análisis de clip simultáneo por proceso. Los cuerpos de las solicitudes y las detecciones del usuario se manejan en memoria.

Los umbrales geométricos son heurísticas de revisión. El movimiento de cámara, la perspectiva, las oclusiones y los errores de detección pueden modificar las cajas y la separación aparente. La exclusión de personas superpuestas al montacargas también puede perder a un peatón ocluido. Para usar una medida física se requiere calibración de cámara y referencia al plano del piso.

## Verificación ejecutada

La API procesó un clip de capacitación de 4,97 segundos y obtuvo diez fotogramas de análisis. El modelo detectó personas y montacargas en los diez y agrupó tres coincidencias en **un tramo entre 0,00 y 2,00 s**. La evidencia anotada se extrajo en **0,50 s**. En esa ejecución se observaron **19,1 s** por HTTP local con CPU. El control con un archivo corrupto devolvió HTTP 422.

Este recorte demuestra la ejecución de la ruta, el seguimiento geométrico y la presentación del resultado. El caso carece de anotaciones independientes de distancia o de incidente. El tiempo de una corrida no estima la capacidad bajo carga. [Registro HTTP](../artifacts/video/video_verification.json) · [Fotograma de referencia](../artifacts/video/video_fotograma_01.jpg)

## Activar video en un entorno

```powershell
python -m pip install -r requirements-video.txt
python scripts/prepare_video_model.py
python -m streamlit run streamlit_app.py
```

El modelo se guarda en `.cache/models/grounding-dino-tiny`. Otra ubicación de los mismos pesos se puede configurar en el proceso Flask con `FACTORY_GUARDIAN_VIDEO_MODEL`. `GET /health` informa disponibilidad del modo de video. La instalación base mantiene el recorrido de texto e imagen. La instalación de video incorpora un checkpoint de aproximadamente 689 MB y requiere comprobar memoria, arranque y latencia en el host de despliegue.

## Datos y siguientes comprobaciones

- Checkpoint `IDEA-Research/grounding-dino-tiny`, revisión `a2bb814dd30d776dcf7e30523b00659f4f141c71`, licencia Apache 2.0. [Ficha y pesos](https://huggingface.co/IDEA-Research/grounding-dino-tiny)
- Clip de demostración creado a partir de un recorte de 50 a 55 s del material de capacitación de **Sgt. David Greeson, U.S. Army**. Commons lo identifica como dominio público en Estados Unidos. Se recortó y se exportó sin audio a MP4 de 640 × 360. [Video y procedencia](https://commons.wikimedia.org/wiki/File:JFC-UA_Service_Members_Train_NGOs,_Liberians_on_Forklift_150110-A-YW926-001.webm)

Para un piloto en un cruce, usar clips autorizados de una cámara fija con positivos y negativos anotados en días, condiciones de iluminación y turnos distintos. Medir sensibilidad por evento, falsas alertas por hora y latencia de la alerta. Pasar a cámara en vivo cuando la evaluación establezca un desempeño aceptado por el responsable del sitio y se haya comprobado el comportamiento ante pérdida de señal.

Fuente académica `09_DESARROLLO_APLICACIONES_IA.md`, secciones Avance de proyecto 2 y Proyecto Final. FUENTE `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`.
