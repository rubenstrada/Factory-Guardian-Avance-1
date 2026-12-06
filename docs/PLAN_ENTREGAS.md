# Plan de entregas, matriz de evidencia y dependencias

## Prioridad de ejecución

| Prioridad | Componente | Evidencia necesaria | Entrega |
|---|---|---|---|
| Crítica | NLP de 4 pasos + TF-IDF + SVM | dataset, script, evaluación y errores | Avance 2 |
| Crítica | Dataset visual confiable | fuente/licencia, clases, train/val/test, prevención de fuga | Avance 2 |
| Crítica | EfficientNet por transferencia | pesos, métricas y matriz de confusión sobre test | Avance 2 |
| Crítica | Integración texto/imagen | texto procesado, imagen clasificada, respuesta explicada | Ambas |
| Alta | Agente híbrido | flujo de decisión documentado con casos de prueba | Final |
| Alta | API Flask + Streamlit | respuestas, errores y UI probados | Final |
| Alta | Despliegue público | GitHub, Streamlit Community Cloud, Cloudflare Tunnel, capturas y URL | Final |
| Final | Documentación + video | PDF Avance 2, PDF final 15-20 páginas, video 5-10 min | Ambas |

## Estado constatado de esta entrega de trabajo

1. **Hecho y evaluado localmente:** dataset textual sintético etiquetado (7 intenciones), 4 técnicas NLP,
   TF-IDF y SVM. Se guardaron métricas y predicciones para inspección.
2. **Código preparado, no entrenado:** EfficientNet-B0, evaluación visual y guardado de pesos.
   Falta el dataset de imágenes con etiquetas y procedencia.
3. **Código de integración creado:** agente híbrido, interfaz Streamlit y API Flask.
   Pendiente prueba con instalaciones de Flask y Streamlit y con un modelo visual real.
4. **Pendiente:** servidor permanente, Cloudflare Tunnel estable, URL de Streamlit publicada,
   pruebas end-to-end, captura de despliegue, video final y PDFs terminados.

## Principios de evaluación

- Datos ficticios o generados no se deben reportar como conversaciones de usuarios reales.
- Las métricas de entrenamiento/prueba de datos sintéticos no se extrapolan a una planta.
- La probabilidad softmax de EfficientNet NO es una probabilidad calibrada de seguridad.
- Un chatbot que recupera registros no verifica por sí mismo que los eventos sean seguros.
- El test final no debe utilizarse repetidamente para escoger hiperparámetros.
- Registrar error desconocido y no devolver predicciones inventadas es parte de la calidad.

## Arquitectura objetivo

```mermaid
flowchart TD
U[Usuario] --> UI[Streamlit]
UI --> API[Flask REST]
API --> A[Agente híbrido]
A --> R[Chatbot de reglas]
A --> C[TF-IDF + SVM]
A --> V[EfficientNet-B0]
R --> K[JSON ficticio]
C --> A
V --> A
A --> API
API --> UI
```

## Orden de documentación para Avance 2

Introducción, dataset textual, cuatro técnicas NLP, TF-IDF y SVM, dataset visual,
arquitectura EfficientNet, resultados y cinco métricas visuales, integración,
limitaciones sustentadas y referencias. El análisis de resultados debe partir de
los archivos producidos por la ejecución, no de estimaciones.

## Orden de documentación para Proyecto final

Documento PDF 15-20 cuartillas: introducción, problema, arquitectura,
NLP, visión, agente, Streamlit, Flask, nube, resultados, ética, conclusiones,
referencias. Adjuntar enlace a código GitHub, video 5-10 minutos, URL pública,
diagrama, pruebas, capturas, métricas NLP/chatbot/visión y plan de mejoras.

## FUENTE

`09_DESARROLLO_APLICACIONES_IA.md` → `curso_original/raw/api/assignments_page_0001_3c45ff1c4f8c.json`.
Proyecto final: descripción completa compartida por el alumno, idéntica a la página recuperada.
