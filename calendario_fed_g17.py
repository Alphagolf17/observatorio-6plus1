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
ROW = re.compile(
    r'<div\s+class="row">\s*<div\s+class="col-xs-2">((?:(?!</?div\b).)*)</div>\s*'
    r'<div\s+class="col-xs-7">((?:(?!</?div\b).)*)</div>\s*'
    r'<div\s+class="col-xs-3">((?:(?!</?div\b).)*)</div>',
    re.DOTALL,
)


def text(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def agenda_g17(html, periodo):
    month = MESES[periodo.month - 1]
    expected = f"Federal Reserve Board - Calendar: {month.title()} {periodo.year}"
    titles = re.findall(r"<title>(.*?)</title>", html, re.DOTALL | re.I)
    if len(titles) != 1 or text(titles[0]) != expected:
        raise ValueError("Mes o fuente de calendario inesperados")
    candidates = [(text(hour), text(day)) for hour, title, day in ROW.findall(html) if text(title) == RELEASE]
    if len(candidates) != 1:
        raise ValueError("No hay una publicación mensual G.17 inequívoca")
    schedule, dia = candidates[0]
    hora = re.fullmatch(r"([1-9]|1[0-2]):([0-5][0-9]) ([ap])\.m\.", schedule)
    if hora is None or not re.fullmatch(r"[0-9]{1,2}", dia):
        raise ValueError("Hora o día G.17 sin confirmar")
    event = datetime(periodo.year, periodo.month, int(dia),
                     int(hora[1]) % 12 + (12 if hora[3] == "p" else 0), int(hora[2]), tzinfo=NY)
    if event.weekday() > 4 or event.utcoffset() != event.replace(fold=1).utcoffset():
        raise ValueError("Fecha G.17 incompatible con una hora inequívoca de publicación")
    return {
        "fuente": CAL.format(year=periodo.year, month=month),
        "estado": "horas_programadas_sujetas_a_cambios",
        "eventos": [{
            "publicacion": RELEASE,
            "hora_programada_utc": event.astimezone(timezone.utc).isoformat(),
            "hora_programada_madrid": event.astimezone(MADRID).isoformat(),
        }],
    }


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
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", args.mes):
        parser.error("--mes requiere AAAA-MM")
    try:
        periodo = date.fromisoformat(args.mes + "-01")
        datos = descargar_g17(periodo)
        captura = datetime.now(timezone.utc)
        salida = agenda_g17(datos, periodo)
    except (OSError, ValueError) as error:
        parser.exit(1, f"No se pudo verificar el calendario G.17: {error}\n")
    salida["capturado_utc"] = captura.isoformat()
    print(json.dumps(salida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
