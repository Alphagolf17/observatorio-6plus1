"""Agenda oficial de publicaciones BLS y BEA. Las horas son programadas, no confirmadas."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

FUENTE = "https://www.bls.gov/schedule/news_release/bls.ics"
BEA = "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics"
FUENTES = {
    "bls": (FUENTE, "PRODID:-//Department of Labor//Bureau of Labor Statistics//EN", {"DTSTART;TZID=US-Eastern"}),
    "bea": (BEA, "PRODID://BEA-Release-Calendar-Subscription//", {"DTSTART", "DTSTART;VALUE=DATE-TIME"}),
}
NY = ZoneInfo("America/New_York")
MADRID = ZoneInfo("Europe/Madrid")
LIMITE = 1_000_000


def eventos_ics(texto, fuente="bls"):
    """Subconjunto del formato iCal empleado por las dos fuentes oficiales."""
    lineas = re.sub(r"\r?\n[ \t]", "", texto).splitlines()
    lineas = [linea for linea in lineas if linea.strip()]
    if not lineas or (lineas[0], lineas[-1]) != ("BEGIN:VCALENDAR", "END:VCALENDAR"):
        raise ValueError("Calendario iCal incompleto")
    _, productor, formatos_inicio = FUENTES[fuente]
    if productor not in lineas:
        raise ValueError(f"No se reconoce el calendario {fuente.upper()}")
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
            if fuente == "bea":
                ts = datetime.strptime(hora, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            else:
                ts = datetime.strptime(hora, "%Y%m%dT%H%M%S").replace(tzinfo=NY)
                if ts.utcoffset() != ts.replace(fold=1).utcoffset():
                    raise ValueError("Hora BLS ambigua o inexistente")
            titulo = re.sub(r"\\([nN,;\\])", lambda m: " " if m[1].lower() == "n" else m[1], titulo)
            eventos[uid] = (ts.astimezone(timezone.utc), titulo)
            actual = None
        elif actual is not None:
            campo, sep, valor = linea.partition(":")
            nombre, _, _ = campo.partition(";")
            if nombre in {"RRULE", "RDATE", "EXDATE", "RECURRENCE-ID", "STATUS", "BEGIN", "END"}:
                raise ValueError(f"Evento con campo no compatible: {nombre}")
            if nombre in {"UID", "SUMMARY", "DTSTART"}:
                esperados = formatos_inicio if nombre == "DTSTART" else {nombre}
                if not sep or campo not in esperados or nombre in actual:
                    raise ValueError(f"Campo ambiguo: {nombre}")
                actual[nombre] = valor.strip()
    if not eventos or actual is not None:
        raise ValueError("No hay agenda verificable")
    return eventos


def agenda(texto, desde, dias, fuente="bls"):
    if desde.utcoffset() is None or not 1 <= dias <= 31:
        raise ValueError("Se requiere una hora con zona y un plazo de 1 a 31 días")
    desde = desde.astimezone(timezone.utc)
    hasta = desde + timedelta(days=dias)
    eventos = eventos_ics(texto, fuente)
    orden = sorted(eventos.items(), key=lambda item: (item[1][0], item[0]))
    return {
        "fuente": FUENTES[fuente][0],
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


def descargar(fuente="bls"):
    url = FUENTES[fuente][0]
    # https://www.bls.gov/bls/blsterms.htm · Identificación pública de la consulta.
    request = Request(url, headers={
        "User-Agent": "Observatorio-6plus1/1.0 (+https://github.com/Alphagolf17/observatorio-6plus1/issues)",
        "Accept": "text/calendar, */*;q=0.1",
    }) if fuente == "bls" else url
    with urlopen(request, timeout=15) as respuesta:
        if respuesta.geturl() != url:
            raise ValueError("Redirección inesperada en la agenda oficial")
        datos = respuesta.read(LIMITE + 1)
    if len(datos) > LIMITE:
        raise ValueError("Agenda oficial demasiado grande")
    return datos.decode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fuente", choices=tuple(FUENTES), default="bls")
    parser.add_argument("--dias", type=int, default=7)
    args = parser.parse_args()
    if not 1 <= args.dias <= 31:
        parser.error("--dias debe estar entre 1 y 31")
    try:
        texto = descargar(args.fuente)
        captura = datetime.now(timezone.utc)
        salida = agenda(texto, captura, args.dias, args.fuente)
    except (OSError, ValueError) as error:
        parser.exit(1, f"No se pudo verificar la agenda: {error}\n")
    salida["capturado_utc"] = captura.isoformat()
    print(json.dumps(salida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
