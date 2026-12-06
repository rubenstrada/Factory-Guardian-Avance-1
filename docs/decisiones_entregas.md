# Decisiones de continuidad y verificación

Se partió de `f008819`, coincidente con GitHub al iniciar la auditoría. La suite original arrojó 26 pruebas aprobadas. El ZIP de 27 archivos tiene SHA-256 `409bda6ecf02379f36caaebde75e20334dea9565bbfa4646313222e87a0dcdf0`. Su JSON de conocimiento coincide con el del repositorio. Su copia de `bot.py` reescribe algunos detalles internos y textos. Conservamos el chatbot, CLI, notebook, documentación y pruebas de Git como base. Incorporamos los módulos y datos adicionales del ZIP de forma selectiva. El modelo textual se vuelve a entrenar localmente a partir del CSV.

| Hito | Decisión | Comprobación |
| --- | --- | --- |
| NLP | Conservar el corpus y el split del ZIP. Medir baseline y revisar colisiones tras preprocesar. | Comparar hash del CSV, 35 predicciones y matriz con el ZIP. |
| Visión | Usar escenas aéreas sintéticas CC BY 4.0. Agrupar por fotograma base y conservar la clase de origen. Transferir EfficientNet-B0 con pesos ImageNet. | Manifiesto con hashes, grupos disjuntos, registro de entrenamiento, evaluación de test y predicciones por imagen. |
| Agente | Mantener reglas de consulta, reutilizar las entidades y usar NLP para reformulaciones. Comunicar por separado la consulta y la clase visual dentro de una respuesta común. | Probar reglas, transcripción, reformulación, entrada visual y multimodal, errores y disponibilidad. |
| Web | Formulario Streamlit que llama a la API REST Flask. Registrar latencia, códigos y disponibilidad sin almacenar el contenido ingresado. | Casos funcionales por HTTP y con navegador, incluyendo degradación. |
| Despliegue | Publicar rama de entrega y probar Community Cloud y Cloudflare Tunnel conforme a la consigna. | Conservar URL observada, resultados HTTP y capturas. Documentar la vida útil del túnel si es temporal. |
| Entregas | PDF del Avance 2 y PDF de 15–20 cuartillas para el Proyecto final. | Contrastar cada rúbrica. Incorporar evidencias, diagrama y guion para video de 5–10 minutos. |

Fuente académica `09_DESARROLLO_APLICACIONES_IA.md`, secciones [Avance de proyecto 2](https://cursos.tecmilenio.mx/courses/254558/assignments/4618659) y [Proyecto Final](https://cursos.tecmilenio.mx/courses/254558/assignments/4618661). FUENTE `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`.
