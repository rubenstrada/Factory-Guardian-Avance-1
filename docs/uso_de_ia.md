# Decisiones del Avance 1 y uso de herramientas

Factory Guardian surgió de una idea de hackathon sobre la interacción entre peatones y montacargas. En el primer avance elegí atender las preguntas que el supervisor necesita resolver antes de revisar una situación. El asistente permite saber qué se registró en una zona, cuál es el estado de un incidente y qué guía está disponible.

## Alcance y arquitectura

La experiencia con un backend de ERP, donde había concentrado demasiada lógica en `app.py`, influyó en cómo organicé el proyecto. Separé las reglas, el catálogo, las formas de ejecutar el chatbot y las pruebas. Así la terminal y el notebook pueden consultar los mismos datos mediante la misma lógica.

## Pruebas y resultados

Un caso que orientó las pruebas fue la diferencia entre una consulta sin zona y una consulta por una zona sin registros. En la primera, el asistente pide completar la pregunta. En la segunda, puede devolver un conteo de cero. Comparé ambos resultados con el catálogo para comprobar que el asistente respondía según la información disponible. [Transcripciones](../artifacts/conversations.md)

Los casos se ejecutaron sobre registros simulados. Los conteos y estados describen lo que contiene el catálogo. Para evaluar su utilidad en una planta habría que probar consultas de usuarios y trabajar con información autorizada.

## Uso de herramientas

Utilicé herramientas de IA para comparar alternativas, apoyar la implementación y preparar el notebook y las pruebas. Definí el alcance a partir de las consultas del supervisor y utilicé los resultados de ejecución para revisar cómo se resolvía cada caso. [Informe metodológico](reporte.md) · [Guía técnica](guia_tecnica.md)
