"""Decisión de tipos y rueda del BCE, según su agenda semanal oficial."""
import argparse
from datetime import date, datetime, timezone
from html import unescape
import json
import re
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from calendario_bls import LIMITE, MADRID

FUENTE = "https://www.ecb.europa.eu/press/calendars/weekly/html/index.en.html"
FRANKFURT = ZoneInfo("Europe/Berlin")
TITLE = "Weekly schedule of public speaking engagements and other activities"
MES = "January February March April May June July August September October November December".split()
DIA = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
FECHA = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), \d{1,2} [A-Z][a-z]+ \d{4}"
EVENTOS = {
    "Publication of monetary policy decisions": "decision",
    "Press conference following the Governing Council meeting of the ECB in Frankfurt": "rueda_de_prensa",
}
FILA = re.compile(r"<dt>\s*([^<>]+?)\s*</dt>\s*<dd>((?:(?!</?dd\b).)*)</dd>", re.S)


def texto(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def fecha(raw):
    weekday, rest = raw.split(", ")
    day, month, year = rest.split()
    value = date(int(year), MES.index(month) + 1, int(day))
    if weekday != DIA[value.weekday()]:
        raise ValueError("Día de la semana incoherente")
    return value


def agenda_bce(html, captura):
    if captura.utcoffset() is None:
        raise ValueError("Captura sin zona horaria")
    patron = (rf"<h1>\s*{TITLE}\s*</h1>\s*</div>\s*"
              rf'<div class="definition-list">\s*<div class="header">\s*'
              rf'<div class="title">\s*({FECHA})\s+-\s+({FECHA})\s*</div>\s*</div>\s*<dl>(.*?)</dl>')
    match = re.search(patron, html, re.S)
    if not match:
        raise ValueError("No se reconoce la agenda semanal del BCE")
    inicio, fin = map(fecha, match.group(1, 2))
    if not inicio <= captura.astimezone(FRANKFURT).date() <= fin or (fin - inicio).days > 16:
        raise ValueError("Cobertura semanal desactualizada o inesperada")
    filas = FILA.findall(match[3])
    if not filas or FILA.sub("", match[3]).strip():
        raise ValueError("Lista de eventos incompleta o con formato inesperado")
    eventos = {}
    dia_dos = set()
    for raw, body in filas:
        event = re.match(r"\s*<strong>Event:</strong>(.*?)(?:<br\s*/?>|$)", body, re.S)
        if not event:
            continue
        name = texto(event[1])
        if "monetary policy meeting" in name and "(Day 2)" in name and "followed by press conference" in name:
            dia_dos.add(fecha(raw))
        kind = EVENTOS.get(name)
        if kind is None:
            continue
        day = fecha(raw)
        times = re.findall(r"<strong>Time:</strong>\s*(\d{2}):(\d{2})\s+(CET|CEST)(?=\s*<br\s*/?>)", body)
        key = (day, kind)
        if not inicio <= day <= fin or len(times) != 1 or key in eventos:
            raise ValueError("Evento BCE sin hora inequívoca o repetido")
        hour, minute, zone = times[0]
        local = datetime(day.year, day.month, day.day, int(hour), int(minute), tzinfo=FRANKFURT)
        if local.tzname() != zone or local.utcoffset() != local.replace(fold=1).utcoffset():
            raise ValueError("Zona u hora de Fráncfort incoherente")
        eventos[key] = local
    for day in dia_dos | {key[0] for key in eventos}:
        decision, rueda = (eventos.get((day, kind)) for kind in ("decision", "rueda_de_prensa"))
        if decision is None or rueda is None or decision >= rueda:
            raise ValueError("Falta la decisión o la rueda, o las horas son incoherentes")
    titles = {kind: name for name, kind in EVENTOS.items()}
    return {
        "fuente": FUENTE,
        "estado": "horas_programadas_sujetas_a_cambios",
        "capturado_utc": captura.astimezone(timezone.utc).isoformat(),
        "cobertura_desde_fecha_frankfurt": inicio.isoformat(),
        "cobertura_hasta_fecha_frankfurt_incluida": fin.isoformat(),
        "eventos": [{
            "tipo": kind, "publicacion": titles[kind],
            "hora_programada_utc": local.astimezone(timezone.utc).isoformat(),
            "hora_programada_madrid": local.astimezone(MADRID).isoformat(),
        } for (_, kind), local in sorted(eventos.items(), key=lambda item: item[1])],
    }


def descargar_bce():
    req = Request(FUENTE, headers={"User-Agent": "Observatorio-6plus1/1.0 calendar reader", "Accept": "text/html"})
    with urlopen(req, timeout=15) as respuesta:
        if respuesta.geturl() != FUENTE:
            raise ValueError("Redirección inesperada en la agenda oficial")
        datos = respuesta.read(LIMITE + 1)
    if len(datos) > LIMITE:
        raise ValueError("Agenda oficial demasiado grande")
    return datos.decode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        datos = descargar_bce()
        salida = agenda_bce(datos, datetime.now(timezone.utc))
    except (OSError, ValueError) as error:
        parser.exit(1, f"No se pudo verificar la agenda BCE: {error}\n")
    print(json.dumps(salida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
