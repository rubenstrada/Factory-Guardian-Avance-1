"""Genera ejemplos sintéticos y explícitamente no provenientes de usuarios reales.

El dataset es solo un punto de arranque académico: no permite afirmar desempeño real.
"""
from pathlib import Path
import csv

SAMPLES = {
    "saludo": [
        "Hola", "Buenas tardes", "Buenos días", "Buenas noches", "Saludos", "Hola buen día",
        "Qué tal", "Buenas", "Hola asistente", "Un saludo", "Hola qué tal", "Buenos dias equipo",
        "Buenas tardes chatbot", "Hola de nuevo", "Hey hola", "Saludos a todos", "Muy buenas",
        "Buen día", "Qué tal asistente", "Hola necesito orientación",
    ],
    "ayuda": [
        "Ayuda", "Necesito ayuda", "Qué puedes hacer", "Muéstrame las opciones", "Dime tus funciones",
        "Qué consultas aceptas", "Explícame cómo utilizar el asistente", "Cuáles son las opciones",
        "Necesito orientación para usar esto", "Qué información me das", "Lista de consultas disponibles",
        "Cómo funciona el bot", "En qué me puedes apoyar", "Quiero conocer las funciones",
        "No sé qué preguntar", "Enséñame las opciones", "Qué servicios tienes",
        "Dime qué puedo consultar", "Necesito ejemplos de consultas", "Muéstrame los comandos",
    ],
    "consultar_eventos": [
        "Eventos en Cruce C", "Cuántos registros hay en Cruce C", "Quiero consultar incidentes en Andén A",
        "Dime el número de eventos de Pasillo B", "Revisa el conteo en Cruce C",
        "Hay near miss en Andén A", "Consulta los eventos de Cruce C",
        "Muéstrame cuántos casos hay en Pasillo B", "Número de incidentes del cruce C",
        "Cuántos reportes tiene Andén A", "Quisiera ver eventos por zona Cruce C",
        "Verificar cantidad de registros en Pasillo B", "En el andén A qué casos hay",
        "Necesito un conteo de eventos", "Busco incidentes de la zona Cruce C",
        "Reporte de eventos en Andén A", "Qué registros existen en Pasillo B",
        "Tienes incidentes en Cruce C", "Dime cuántos eventos se registraron", "Consulta near-miss en Cruce C",
    ],
    "consultar_estado": [
        "Estado NM-001", "Cuál es el estado de NM-002", "Consulta el estatus NM-003",
        "Necesito saber si NM-004 está cerrado", "Verifica el caso NM-001",
        "Qué pasó con el registro NM-002", "Revisa el estado del incidente NM-003",
        "Dime cómo sigue NM-004", "Estatus del registro NM-001",
        "En qué situación está NM-002", "Consulto el caso NM-003",
        "Necesito revisar el expediente NM-004", "Cuál es la situación del caso NM-001",
        "Ver estado del identificador NM-002", "Por favor busca NM-003",
        "El caso NM-004 está abierto", "Seguimiento del registro NM-001",
        "Confirma estatus de NM-002", "Deseo revisar el avance NM-003", "Busco el identificador NM-004",
    ],
    "consultar_procedimiento": [
        "Guía de Cruce C", "Cuál es el procedimiento de Cruce C", "Busca la guía de Andén A",
        "Consultar procedimiento en Pasillo B", "Necesito las instrucciones del Cruce C",
        "Muéstrame guía para Andén A", "Existe una orientación para Pasillo B",
        "Dónde está la guía de Cruce C", "Quiero consultar el procedimiento de Andén A",
        "Revisar recomendaciones del Pasillo B", "Hay guía disponible para Cruce C",
        "Ver la guía para el andén A", "Dime el procedimiento en Cruce C",
        "Orientación documentada para Pasillo B", "Qué guía aplica en Cruce C",
        "Indicaciones para el andén A", "Necesito el procedimiento del pasillo B",
        "Busca el instructivo para Cruce C", "Tienen una guía del Cruce C",
        "Consultar instrucciones de zona Andén A",
    ],
    "despedida": [
        "Adiós", "Hasta luego", "Nos vemos", "Terminar conversación", "Quiero salir",
        "Hasta pronto", "Gracias adiós", "Me despido", "Chao", "Hasta mañana",
        "Eso es todo gracias", "Ya terminé", "Cerrar consulta", "Finalizar sesión",
        "Muchas gracias hasta luego", "Nos vemos después", "Me retiro", "Adios asistente",
        "Hasta la próxima", "Quiero finalizar",
    ],
    "alcance": [
        "Puedes enviar alertas", "Conectas cámaras", "Se puede registrar un evento",
        "Tienes un modelo LLM", "Puedes detectar un peligro", "Guarda nuevos registros",
        "Puedes activar alarmas", "Haces seguimiento con cámaras", "Puedes automatizar reportes",
        "Se pueden agregar incidentes", "Funcionas con alertas en tiempo real",
        "Evalúas riesgos reales", "Qué cosas no puedes hacer", "Tienes visión artificial activa",
        "Puedes registrar una observación", "Monitoreas toda la planta",
        "Puedes clasificar imágenes", "Generas notificaciones de incidentes",
        "Puedes conectar sensores", "Me ayudas a emitir una alerta",
    ],
}


def main():
    dest = Path(__file__).resolve().parents[1] / "data" / "text" / "intent_examples.csv"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["text", "intent", "source"])
        writer.writeheader()
        for label, examples in SAMPLES.items():
            for message in examples:
                writer.writerow({"text": message, "intent": label, "source": "sintetico_manual"})
    print(f"Dataset creado: {dest} ({sum(map(len, SAMPLES.values()))} ejemplos, {len(SAMPLES)} intenciones)")


if __name__ == "__main__":
    main()
