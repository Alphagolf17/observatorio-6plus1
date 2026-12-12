"""Agenda oficial de publicaciones BLS. Las horas son programadas, no confirmadas."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
from urllib.request import urlopen
from zoneinfo import ZoneInfo

FUENTE = "https://www.bls.gov/schedule/news_release/bls.ics"
NY = ZoneInfo("America/New_York")
MADRID = ZoneInfo("Europe/Madrid")
LIMITE = 1_000_000


def eventos_ics(texto):
    """Subconjunto del formato iCal empleado por el calendario oficial."""
    lineas = re.sub(r"\r?\n[ \t]", "", texto).splitlines()
    lineas = [linea for linea in lineas if linea.strip()]
    if not lineas or (lineas[0], lineas[-1]) != ("BEGIN:VCALENDAR", "END:VCALENDAR"):
        raise ValueError("Calendario iCal incompleto")
    if "PRODID:-//Department of Labor//Bureau of Labor Statistics//EN" not in lineas:
        raise ValueError("No se reconoce el calendario BLS")
    eventos = {}
    actual = None
    for linea in lineas[1:-1]:
        if linea == "BEGIN:VEVENT":
            if actual is not None:
                raise ValueError("Evento anidado")
            actual = {}
        elif linea == "END:VEVENT":
            if actual is None:
                raise ValueError("Cierre de evento sin inicio")
            uid, titulo, hora = (actual.get(clave, "") for clave in ("UID", "SUMMARY", "DTSTART"))
            if not all((uid, titulo, hora)) or uid in eventos:
                raise ValueError("Evento incompleto o repetido")
            local = datetime.strptime(hora, "%Y%m%dT%H%M%S")
            ts = local.replace(tzinfo=NY)
            if ts.utcoffset() != ts.replace(fold=1).utcoffset():
                raise ValueError("Hora BLS ambigua o inexistente")
            eventos[uid] = (ts.astimezone(timezone.utc), titulo)
            actual = None
        elif actual is not None:
            campo, sep, valor = linea.partition(":")
            nombre, _, _ = campo.partition(";")
            if nombre in {"RRULE", "RDATE", "EXDATE", "RECURRENCE-ID", "STATUS", "BEGIN", "END"}:
                raise ValueError(f"Evento con campo no compatible: {nombre}")
            if nombre in {"UID", "SUMMARY", "DTSTART"}:
                esperado = "DTSTART;TZID=US-Eastern" if nombre == "DTSTART" else nombre
                if not sep or campo != esperado or nombre in actual:
                    raise ValueError(f"Campo BLS ambiguo: {nombre}")
                actual[nombre] = valor.strip()
    if not eventos or actual is not None:
        raise ValueError("No hay agenda BLS verificable")
    return eventos


def agenda(texto, desde, dias):
    if desde.utcoffset() is None or not 1 <= dias <= 31:
        raise ValueError("Se requiere una hora con zona y un plazo de 1 a 31 días")
    desde = desde.astimezone(timezone.utc)
    hasta = desde + timedelta(days=dias)
    eventos = eventos_ics(texto)
    orden = sorted(eventos.items(), key=lambda item: (item[1][0], item[0]))
    return {
        "fuente": FUENTE,
        "estado": "horas_programadas_sujetas_a_cambios",
        "desde_utc": desde.isoformat(),
        "hasta_utc_exclusiva": hasta.isoformat(),
        "primer_evento_del_feed_utc": orden[0][1][0].isoformat(),
        "ultimo_evento_del_feed_utc": orden[-1][1][0].isoformat(),
        "eventos": [
            {
                "uid": uid,
                "publicacion": titulo,
                "hora_programada_utc": ts.isoformat(),
                "hora_programada_madrid": ts.astimezone(MADRID).isoformat(),
            }
            for uid, (ts, titulo) in orden if desde <= ts < hasta
        ],
    }


def descargar():
    with urlopen(FUENTE, timeout=15) as respuesta:
        if respuesta.geturl() != FUENTE:
            raise ValueError("Redirección inesperada en la agenda oficial")
        datos = respuesta.read(LIMITE + 1)
    if len(datos) > LIMITE:
        raise ValueError("Agenda oficial demasiado grande")
    return datos.decode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dias", type=int, default=7)
    args = parser.parse_args()
    if not 1 <= args.dias <= 31:
        parser.error("--dias debe estar entre 1 y 31")
    try:
        texto = descargar()
        captura = datetime.now(timezone.utc)
        salida = agenda(texto, captura, args.dias)
    except (OSError, ValueError) as error:
        parser.exit(1, f"No se pudo verificar la agenda del BLS: {error}\n")
    salida["capturado_utc"] = captura.isoformat()
    print(json.dumps(salida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
