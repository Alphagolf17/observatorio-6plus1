"""Fecha prevista de ventas minoristas adelantadas en el calendario del Census."""
from datetime import date, datetime, time, timezone
from html import unescape
import re
from urllib.request import Request, urlopen

from calendario_bls import LIMITE, MADRID, NY

FUENTE = "https://www.census.gov/retail/release_schedule.html"
TITULO = "Advance Monthly Retail Trade Report"
MESES = "January February March April May June July August September October November December".split()


def _texto(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def agenda_census(html, captura):
    if captura.utcoffset() is None:
        raise ValueError("Captura sin zona horaria")
    patron = r"<h2\b[^>]*>\s*<strong>\s*" + TITULO + r"\s*</strong>\s*</h2>\s*<table\b[^>]*>(.*?)</table>"
    tablas = re.findall(patron, html, re.S)
    if len(tablas) != 1:
        raise ValueError("Tabla de ventas adelantadas de Census no reconocida")
    filas = [tuple(map(_texto, re.findall(r"<td\b[^>]*>(.*?)</td>", f, re.S)))
             for f in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tablas[0], re.S)]
    if not filas or filas[0] != ("Data Month", "Release Date at 8:30 am"):
        raise ValueError("Cabecera u hora de Census inesperada")
    publicados = {}
    sin_fecha = []
    periodos = set()
    for fila in filas[1:]:
        if len(fila) != 2:
            raise ValueError("Fila de Census incompleta")
        periodo, fecha = fila
        match = re.fullmatch(r"([A-Za-z]+) (\d{4})", periodo)
        if not match:
            raise ValueError("Periodo de Census inesperado")
        mes = date(int(match[2]), MESES.index(match[1]) + 1, 1)
        if mes in periodos:
            raise ValueError("Periodo de Census repetido")
        periodos.add(mes)
        if fecha == "To be announced at a later date":
            sin_fecha.append(mes.strftime("%Y-%m"))
            continue
        match = re.fullmatch(r"([A-Za-z]+) (\d{1,2}), (\d{4})", fecha)
        if not match:
            raise ValueError("Fecha de Census inesperada")
        dia = date(int(match[3]), MESES.index(match[1]) + 1, int(match[2]))
        if dia <= mes:
            raise ValueError("Fecha de Census no posterior al inicio del periodo")
        publicados[mes] = datetime.combine(dia, time(8, 30), tzinfo=NY)
    if not publicados or max(publicados.values()).date() < captura.astimezone(NY).date():
        raise ValueError("Calendario de Census sin fechas vigentes")
    return {
        "fuente": FUENTE,
        "estado": "horas_programadas_sujetas_a_cambios",
        "capturado_utc": captura.astimezone(timezone.utc).isoformat(),
        "primera_fecha_anunciada": min(publicados.values()).date().isoformat(),
        "ultima_fecha_anunciada": max(publicados.values()).date().isoformat(),
        "periodos_sin_fecha_anunciada": sorted(sin_fecha),
        "eventos": [{
            "publicacion": TITULO,
            "periodo": mes.strftime("%Y-%m"),
            "hora_programada_utc": local.astimezone(timezone.utc).isoformat(),
            "hora_programada_madrid": local.astimezone(MADRID).isoformat(),
        } for mes, local in sorted(publicados.items())],
    }


def descargar_census():
    req = Request(FUENTE, headers={"User-Agent": "Observatorio-6plus1/1.0 calendar reader", "Accept": "text/html"})
    with urlopen(req, timeout=7) as respuesta:
        if respuesta.geturl() != FUENTE:
            raise ValueError("Redirección inesperada en la agenda de Census")
        datos = respuesta.read(LIMITE + 1)
    if len(datos) > LIMITE:
        raise ValueError("Agenda de Census demasiado grande")
    return datos.decode("utf-8-sig")
