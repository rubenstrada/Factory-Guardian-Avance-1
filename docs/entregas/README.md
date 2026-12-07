# Entregas de Factory Guardian

Este repositorio conserva la implementación de Factory Guardian desde el chatbot inicial hasta la aplicación desplegada. Las etiquetas de Git permiten recuperar la revisión de cada entrega. Las guías reúnen los archivos que se pueden revisar o ejecutar en cada etapa.

| Etapa | Código evaluado | Guía |
| --- | --- | --- |
| Avance 1 | [`entrega-avance-1`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/entrega-avance-1) | [Alcance, código y pruebas](avance-1.md) |
| Avance 2 | [`entrega-avance-2`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/entrega-avance-2) | [Datos, entrenamiento e integración](avance-2.md) |
| Proyecto Final | [`entrega-proyecto-final`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/entrega-proyecto-final) | [Agente, aplicación, pruebas y despliegue](proyecto-final.md) |

## Organización del código

| Directorio | Responsabilidad |
| --- | --- |
| [`src/factory_guardian/`](../../src/factory_guardian/) | Reglas, procesamiento de texto, clasificación visual y coordinación del agente. |
| [`web/`](../../web/) | API Flask, interfaz Streamlit y visualización de resultados. |
| [`data/`](../../data/) y [`models/`](../../models/) | Entradas de entrenamiento, archivos de referencia y pesos de los clasificadores. |
| [`scripts/`](../../scripts/) | Preparación, entrenamiento, ejecución del notebook y verificación de la API. |
| [`tests/`](../../tests/) | Casos automatizados de los módulos y recorridos de integración. |
| [`artifacts/`](../../artifacts/) | Métricas, predicciones, manifiestos, conversaciones y resultados de comprobaciones. |
| [`deploy/cloudflare/`](../../deploy/cloudflare/) | Código del enlace de Cloudflare que lleva a la aplicación alojada. |

La rama [`factory-guardian-entregas`](https://github.com/rubenstrada/Factory-Guardian-Avance-1/tree/factory-guardian-entregas) reúne la documentación operativa y la aplicación publicada. Cada etiqueta apunta a la revisión evaluada de su etapa.

Los informes académicos remiten a estos recursos. En cada guía se identifica qué pide la consigna y qué archivos aportan la evidencia reproducible.

Fuente académica `09_DESARROLLO_APLICACIONES_IA.md`. FUENTE `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`.
