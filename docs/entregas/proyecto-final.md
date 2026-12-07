# Proyecto Final

Factory Guardian integra las consultas de seguridad, el clasificador visual y el agente híbrido en una aplicación con Streamlit y Flask. Una inspección puede recuperar antecedentes de una zona y evaluar una escena en la misma solicitud. El supervisor revisa el resultado, la calidad de la toma y la región que influyó en la predicción.

[Código evaluado en `entrega-proyecto-final`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/entrega-proyecto-final) · [Enlace fijo desde Cloudflare](https://factory-guardian.ruben-estrada.workers.dev/) · [Aplicación en Streamlit](https://factory-guardian-rubenstrada.streamlit.app/)

## Implementación y pruebas

| Componente | Implementación y evidencia |
| --- | --- |
| Agente y servicio multimodal | [Agente híbrido](../../src/factory_guardian/agent.py) · [API REST Flask](../../web/api.py) · [Integración y errores](../../tests/test_entregas.py) |
| Frontend y revisión visual | [Entrada Streamlit](../../streamlit_app.py) · [Panel](../../web/dashboard.py) · [Diagnóstico y revisión](../../web/inspection.py) · [Pruebas visuales](../../tests/test_visual_inspection.py) |
| Chat de seguridad | [Recuperación y contexto](../../src/factory_guardian/safety_chat.py) · [Fichas de seguridad](../../src/factory_guardian/safety_knowledge.json) · [Pruebas del chat](../../tests/test_safety_chat.py) |
| Revisión de clips | [Método y requisitos](../revision_video.md) · [Regresiones](../../tests/test_revision.py) · [Ejecución en el entorno con detector](../../artifacts/video/video_verification.json) |
| Despliegue | [Manual de Cloudflare y Streamlit](../despliegue/cloudflare.md) · [Verificación de accesos](../../artifacts/proyecto_final/cloudflare_2026-12-06.json) |
| Evidencias de evaluación | [JUnit con 66 pruebas](../../artifacts/proyecto_final/pruebas_5d8060f.xml) · [Conversaciones](../../artifacts/conversations.md) · [Métricas y predicciones del Avance 2](avance-2.md) |

## Reproducción local

```powershell
python -m pip install -r requirements.txt
python -m pip install -e ".[dev]"
python -m pytest -q --junitxml=.cache/verificacion-final.xml
python -m streamlit run streamlit_app.py
```

Para verificar Flask como servicio independiente, inicia `python -m web.api` en una terminal. En otra, ejecuta `python scripts/verify_application.py --output .cache/pruebas-http.json`. El script comprueba disponibilidad, consulta, imagen, solicitud conjunta y manejo de errores.

La inferencia visual se evaluó sobre escenas sintéticas. El seguimiento de una revisión queda en la sesión y admite descarga en JSON. El despliegue público base permite consultas e imágenes; la carga de MP4 requiere que esa instalación tenga el detector configurado.

## Decisiones y uso de herramientas

Cuando el supervisor recibe una categoría visual, necesita saber qué se alcanza a ver en la toma. Por eso incorporé el diagnóstico de calidad, el mapa de influencia y la opción de pedir otra imagen. En la prueba de Cruce C, la misma solicitud devolvió cuatro registros del catálogo y una categoría estimada para la imagen. [Verificación de la ejecución pública](../../artifacts/proyecto_final/cloudflare_2026-12-06.json)

Utilicé herramientas de IA para comparar alternativas, apoyar cambios de código y revisar las pruebas. Definí el alcance a partir de las tareas del supervisor y de los resultados que podía comprobar. Un caso de prueba fue consultar una zona y adjuntar una imagen ilegible. El servicio conservó la respuesta textual y avisó del problema con el archivo. [Pruebas de la API](../../artifacts/application_verification.json)

La entrega académica reúne el informe PDF de 15–20 cuartillas, el enlace de GitHub, el video de 5–10 minutos, la URL pública, el diagrama, las evidencias, las métricas y el plan de mejoras.

Fuente académica `09_DESARROLLO_APLICACIONES_IA.md`, sección Proyecto Final. FUENTE `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`. [Consigna](https://cursos.tecmilenio.mx/courses/254558/assignments/4618661)
