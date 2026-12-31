"""Agenda independiente de emisiones del Tesoro EE. UU.; no mide liquidez."""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/"
SCHEDULE = "upcoming_auctions_v2"
ANNOUNCED = "treasury_securities_auctions_v2"
LIMIT = 200
FIELDS = "cusip,security_type,announcemt_date,comp_auction_close_date,issue_date"
EXTRA = {SCHEDULE: ",record_date,security_term",
         ANNOUNCED: ",security_desc,comp_auction_close_time,pdf_filenm_announcemt"}


def fetch(endpoint, today):
    filter_ = (f"record_date:gte:{today-timedelta(days=14)},record_date:lte:{today}"
               if endpoint == SCHEDULE else f"issue_date:gte:{today},announcemt_date:lte:{today}")
    url = BASE + endpoint + "?" + urlencode({
        "filter": filter_, "fields": FIELDS + EXTRA[endpoint], "page[size]": LIMIT,
    })
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "Observatorio-6plus1"})
    with urlopen(request, timeout=15) as response:
        payload = json.load(response)
    rows = payload["data"]
    if not isinstance(rows, list) or len(rows) != int(payload["meta"]["total-count"]) or len(rows) > LIMIT:
        raise ValueError("Cobertura paginada o incoherente")
    return rows


def parse(rows, endpoint, today):
    result = {}
    captures = []
    if endpoint == SCHEDULE:
        captures = [date.fromisoformat(r["record_date"]) for r in rows]
        if (not captures or max(captures) > today or (today - max(captures)).days > 8):
            raise ValueError("Calendario semanal ausente, futuro o desactualizado")
        latest = max(captures)
        rows = [r for r in rows if date.fromisoformat(r["record_date"]) == latest]
    for row in rows:
        a, b, c = (date.fromisoformat(row[k]) for k in
                   ("announcemt_date", "comp_auction_close_date", "issue_date"))
        cusip = row["cusip"]
        if not (re.fullmatch(r"[A-Z0-9]{9}", cusip) and a <= b <= c):
            raise ValueError("CUSIP o fechas de evento incoherentes")
        key = (cusip, b)
        term = row["security_term"] if endpoint == SCHEDULE else row["security_desc"]
        if not isinstance(term, str) or not term.strip() or term == "null":
            raise ValueError("Tipo de valor ausente")
        item = {"cusip": cusip, "security": term, "dates": (a, b, c), "clock": None}
        if endpoint == SCHEDULE:
            record = date.fromisoformat(row["record_date"])
            if record > today:
                raise ValueError("Calendario con fecha de registro futura")
            item["record_date"] = record
            if key in result and result[key]["record_date"] > record:
                continue
        else:
            filename = row["pdf_filenm_announcemt"]
            if a > today or not re.fullmatch(r"A_\d{8}_\d+\.pdf", filename or ""):
                raise ValueError("Anuncio oficial no acreditado")
            item["announcement_url"] = f"https://www.treasurydirect.gov/instit/annceresult/press/preanre/{a.year}/{filename}"
            clock = row["comp_auction_close_time"]
            if isinstance(clock, str):
                clock = clock.strip().removesuffix(" ET")
            if isinstance(clock, str) and re.fullmatch(r"(?:0[1-9]|1[0-2]):[0-5]\d [AP]M", clock):
                local = datetime.strptime(clock, "%I:%M %p").time()
                item["clock"] = datetime.combine(b, local, NY).astimezone(timezone.utc)
        if key in result and (endpoint == ANNOUNCED or result[key]["record_date"] == item["record_date"]):
            if item != result[key]:
                raise ValueError("Filas contradictorias para una subasta")
        result[key] = item
    return result


def agenda_tesoro(now, days, *, loader=fetch):
    if now.utcoffset() is None or type(days) is not int or not 1 <= days <= 14:
        raise ValueError("Corte con zona y horizonte de 1 a 14 días")
    today = now.astimezone(NY).date()
    end = today + timedelta(days=days)
    data, sources = {}, {}
    for endpoint in (SCHEDULE, ANNOUNCED):
        try:
            rows = loader(endpoint, today)
            data[endpoint] = parse(rows, endpoint, today)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            sources[endpoint] = {"estado": "no_verificada", "motivo": type(exc).__name__}
        else:
            sources[endpoint] = {"estado": "consultada", "filas": len(rows),
                                 "fuente": BASE + endpoint}
    # El anuncio oficial sustituye previsión de la misma subasta.
    combined = {**data.get(SCHEDULE, {}), **data.get(ANNOUNCED, {})}
    events = []
    for key, row in combined.items():
        announced = key in data.get(ANNOUNCED, {})
        for kind, day in zip(("anuncio", "cierre_subasta_competitiva", "emision_liquidacion"), row["dates"]):
            if not today <= day < end:
                continue
            clock = row["clock"] if kind == "cierre_subasta_competitiva" else None
            if clock is not None and clock < now:
                continue
            event = {"fecha_nueva_york": day.isoformat(), "tipo": kind, "cusip": row["cusip"],
                     "valor": row["security"], "moneda": "USD",
                     "estado": "anunciado" if announced else "programado_no_confirmado",
                     "hora_programada_utc": clock.isoformat() if clock else None}
            if announced:
                event["anuncio_oficial"] = row["announcement_url"]
            else:
                event["fecha_registro_calendario"] = row["record_date"].isoformat()
            events.append(event)
    return {
        "estado": "sin_fuentes" if not data else "parcial" if len(data) < 2 else "fuentes_consultadas",
        "desde_fecha_nueva_york": today.isoformat(), "hasta_fecha_exclusiva": end.isoformat(),
        "fuentes": sources,
        "eventos": sorted(events, key=lambda e: (e["fecha_nueva_york"], e["tipo"], e["cusip"])),
        "limitacion": "Previsión: última fotografía semanal, no calendario completo. Fechas ET incl. hoy; sin hora si no consta. Anuncios no prueban ejecución. No importes, flujos ni compras Fed.",
    }


def capture_agenda(days=7):
    result = agenda_tesoro(datetime.now(timezone.utc), days)
    result["capturado_utc"] = datetime.now(timezone.utc).isoformat()
    return result


def markdown(data):
    coverage = sum(s["estado"] == "consultada" for s in data["fuentes"].values())
    lines = ["", "## Subastas del Tesoro EE. UU. · consulta aparte de TGA", "",
             f"{coverage}/2 fuentes · captura UTC {data['capturado_utc']} · "
             f"fechas Nueva York (ET) {data['desde_fecha_nueva_york']} a "
             f"{data['hasta_fecha_exclusiva']} (exclusiva)."]
    if not coverage:
        return lines + ["Sin verificar: ambas fuentes no disponibles."]
    if coverage < 2:
        lines.append("Cobertura parcial; una ausencia no prueba que no exista un evento.")
    labels = {"anuncio":"Anuncio", "cierre_subasta_competitiva":"Cierre competitivo",
              "emision_liquidacion":"Emisión/liquidación"}
    if data["eventos"]:
        lines += ["", "| Fecha ET | Evento | Valor USD / CUSIP | Estado | Hora UTC / Madrid | Fuente |",
                  "|---|---|---|---|---|---|"]
    for row in data["eventos"]:
        hour = "—"
        if row["hora_programada_utc"] is not None:
            stamp = datetime.fromisoformat(row["hora_programada_utc"])
            if stamp.utcoffset() != timedelta(0) or row["tipo"] != "cierre_subasta_competitiva":
                raise ValueError("Hora incoherente")
            hour = stamp.strftime("%H:%M") + " / " + stamp.astimezone(
                ZoneInfo("Europe/Madrid")).strftime("%d/%m %H:%M")
        if row["estado"] == "anunciado":
            state, source = "Anunciado", f"[PDF oficial]({row['anuncio_oficial']})"
        elif row["estado"] == "programado_no_confirmado":
            state, source = "Tentativo", f"[Calendario {row['fecha_registro_calendario']}]({BASE+SCHEDULE})"
        else:
            raise ValueError("Estado no reconocido")
        # No insertar HTML o enlaces desde el texto libre del valor.
        value = re.sub(r"[^\w .()/+-]", " ", row["valor"]).strip()
        lines.append(f"| {row['fecha_nueva_york']} | {labels[row['tipo']]} | "
                     f"{value} / {row['cusip']} | {state} | {hour} | {source} |")
    if not data["eventos"]:
        lines.append("Sin eventos reconocidos en esta consulta; no acredita calendario completo.")
    lines += ["", "Fechas previstas o anunciadas, no ejecución confirmada. — = hora no acreditada. "
              "Liquidaciones no son flujos netos, importes de emisión ni compras de la Fed."]
    return lines


def context():
    try:
        return markdown(capture_agenda())
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError):
        return ["", "## Subastas del Tesoro EE. UU. · consulta aparte de TGA", "",
                "Sin verificar: agenda no disponible o incoherente."]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dias", type=int, default=7)
    args = parser.parse_args()
    if not 1 <= args.dias <= 14:
        parser.error("--dias debe estar entre 1 y 14")
    result = capture_agenda(args.dias)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result["estado"] == "sin_fuentes")


if __name__ == "__main__":
    raise SystemExit(main())
