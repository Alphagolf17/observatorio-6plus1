"""Publicación de producción industrial G.17 prevista en la agenda mensual Fed."""
import argparse
from datetime import date, datetime, timezone
from html import unescape
import json
import re
from urllib.request import Request, urlopen

from calendario_bls import LIMITE, MADRID, NY

MESES = ("january february march april may june july august september october november december").split()
CAL = "https://www.federalreserve.gov/newsevents/{year}-{month}.htm"
RELEASE = "G.17 - Industrial Production and Capacity Utilization"
FOMC = ("FOMC Meeting", "FOMC Press Conference", "FOMC Minutes")
H41 = "H.4.1 - Factors Affecting Reserve Balances"
ROW = re.compile(
    r'<div\s+class="row">\s*<div\s+class="col-xs-2">((?:(?!</?div\b).)*)</div>\s*'
    r'<div\s+class="col-xs-7">((?:(?!</?div\b).)*)</div>\s*'
    r'<div\s+class="col-xs-3">((?:(?!</?div\b).)*)</div>',
    re.DOTALL,
)


def text(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def _evento(schedule, dia, nombre, periodo):
    hora = re.fullmatch(r"([1-9]|1[0-2]):([0-5][0-9]) ([ap])\.m\.", schedule)
    if hora is None or not re.fullmatch(r"[0-9]{1,2}", dia):
        raise ValueError(f"Hora o día {nombre} sin confirmar")
    event = datetime(periodo.year, periodo.month, int(dia),
                     int(hora[1]) % 12 + (12 if hora[3] == "p" else 0), int(hora[2]), tzinfo=NY)
    if event.weekday() > 4 or event.utcoffset() != event.replace(fold=1).utcoffset():
        raise ValueError(f"Fecha {nombre} incompatible con una hora inequívoca de publicación")
    return {
        "publicacion": nombre,
        "hora_programada_utc": event.astimezone(timezone.utc).isoformat(),
        "hora_programada_madrid": event.astimezone(MADRID).isoformat(),
    }


def _fomc(rows, periodo):
    """Etiqueta exacta en el primer párrafo; no confundir reunión y publicación de actas."""
    candidates = {name: [] for name in FOMC}
    for hour, title, day in rows:
        first = re.search(r"<p(?:\s[^>]*)?>(.*?)</p>", title, re.DOTALL | re.I)
        name = text(first[1]) if first else text(title)
        if name in candidates:
            candidates[name].append((text(hour), text(day)))
    events, coverage = [], {}
    for name, options in candidates.items():
        if not options:
            coverage[name] = "sin_fila_reconocida"
            continue
        if len(options) != 1:
            coverage[name] = "no_verificada"
            continue
        try:
            events.append(_evento(*options[0], name, periodo))
        except ValueError:
            coverage[name] = "no_verificada"
        else:
            coverage[name] = "verificada"
    return events, coverage


def _h41(rows, periodo):
    """Solo fechas explícitas de la Fed, no extrapolar jueves ni festivos."""
    options = [(text(hour), text(day)) for hour, title, day in rows if text(title) == H41]
    if not options:
        return [], "sin_fila_reconocida"
    if len(options) != 1:
        return [], "no_verificada"
    hour, days = options[0]
    if not re.fullmatch(r"[0-9]{1,2}(?:, [0-9]{1,2})*", days):
        return [], "no_verificada"
    values = days.split(", ")
    if len({int(day) for day in values}) != len(values):
        return [], "no_verificada"
    try:
        return [_evento(hour, day, H41, periodo) for day in values], "verificada"
    except ValueError:
        return [], "no_verificada"


def agenda_g17(html, periodo, *, incluir_fomc=False, incluir_h41=False):
    month = MESES[periodo.month - 1]
    expected = f"Federal Reserve Board - Calendar: {month.title()} {periodo.year}"
    titles = re.findall(r"<title>(.*?)</title>", html, re.DOTALL | re.I)
    if len(titles) != 1 or text(titles[0]) != expected:
        raise ValueError("Mes o fuente de calendario inesperados")
    candidates = [(text(hour), text(day)) for hour, title, day in ROW.findall(html) if text(title) == RELEASE]
    if len(candidates) != 1:
        raise ValueError("No hay una publicación mensual G.17 inequívoca")
    events = [_evento(*candidates[0], RELEASE, periodo)]
    result = {
        "fuente": CAL.format(year=periodo.year, month=month),
        "estado": "horas_programadas_sujetas_a_cambios",
        "eventos": events,
    }
    if incluir_fomc:
        extra, coverage = _fomc(ROW.findall(html), periodo)
        events.extend(extra)
        events.sort(key=lambda e: (e["hora_programada_utc"], e["publicacion"]))
        result["cobertura_fomc"] = coverage
    if incluir_h41:
        extra, coverage = _h41(ROW.findall(html), periodo)
        events.extend(extra)
        events.sort(key=lambda e: (e["hora_programada_utc"], e["publicacion"]))
        result["cobertura_h41"] = coverage
    return result


def descargar_g17(periodo):
    url = CAL.format(year=periodo.year, month=MESES[periodo.month - 1])
    solicitud = Request(url, headers={"User-Agent": "Observatorio-6plus1/1.0 calendar reader", "Accept": "text/html"})
    with urlopen(solicitud, timeout=15) as respuesta:
        if respuesta.geturl() != url:
            raise ValueError("Redirección inesperada en la agenda oficial")
        datos = respuesta.read(LIMITE + 1)
    if len(datos) > LIMITE:
        raise ValueError("Agenda oficial demasiado grande")
    return datos.decode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mes", default=datetime.now(NY).strftime("%Y-%m"))
    parser.add_argument("--fomc", action="store_true", help="Añadir reuniones, ruedas y actas verificables")
    parser.add_argument("--h41", action="store_true", help="Añadir fechas publicadas de H.4.1")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", args.mes):
        parser.error("--mes requiere AAAA-MM")
    try:
        periodo = date.fromisoformat(args.mes + "-01")
        datos = descargar_g17(periodo)
        captura = datetime.now(timezone.utc)
        salida = agenda_g17(datos, periodo, incluir_fomc=args.fomc, incluir_h41=args.h41)
    except (OSError, ValueError) as error:
        parser.exit(1, f"No se pudo verificar el calendario G.17: {error}\n")
    salida["capturado_utc"] = captura.isoformat()
    print(json.dumps(salida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
