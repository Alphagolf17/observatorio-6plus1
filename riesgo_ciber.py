"""Observación complementaria. Sin credenciales, órdenes, puntuación ni escritura de históricos."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from universo_radar import WINDOWS


COMPANIES = ("CVLT", "RBRK", "NTAP", "FTNT", "CHKP", "ZS", "OKTA", "PANW", "CRWD", "NET", "FFIV", "S")
FOCUS = COMPANIES[:4]
PAIRS = (("HACK", "QQQ"), ("KRE", "SPY"), ("KBE", "SPY"))
ISSUERS = {"JPM": 19617, "BAC": 70858, "C": 831001, "WFC": 72971,
           "V": 1403161, "MA": 1141391, "MSFT": 789019, "AMZN": 1018724}
SERVICES = {"Starling Bank": "starlingbank.statuspage.io", "Wise": "status.wise.com",
            "Cloudflare": "www.cloudflarestatus.com"}
NY = ZoneInfo("America/New_York")


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def fmt(value):
    return f"{value:+.2f}".replace(".", ",") if number(value) else "—"


def difference(a, b):
    return a - b if number(a) and number(b) else None


def archived_lines(rows):
    lines = ["", "## Ciberseguridad, oro y bitcoin · cierre de referencia", "",
             "| Rentabilidad (%) y diferencia (pp) | 5 sesiones | 20 sesiones | 60 sesiones |",
             "|---|---:|---:|---:|"]
    for a, b in (("CIBR", "QQQ"), ("GLD", "BTC-USD")):
        for s in (a, b):
            returns = [fmt(rows[s]["return_pct"].get(str(n))) for n in WINDOWS]
            lines.append("| " + " | ".join([s + " (%)", *returns]) + " |")
        cells = [fmt(difference(*(rows[s]["return_pct"].get(str(n)) for s in (a, b)))) for n in WINDOWS]
        lines.append("| " + " | ".join([a + " menos " + b, *cells]) + " |")
    return lines + ["", "Un diferencial positivo también es posible si ambos caen. "
                    "BTC usa la misma fecha UTC con otra hora de cierre."]


def market_lines(frame, session, now):
    from amplitud_etf import checked_values, required_sessions
    dates = required_sessions(session, max(WINDOWS) + 1, now)
    if not dates or not frame.columns.is_unique or frame.columns.nlevels != 2:
        raise ValueError("Serie o calendario no verificable")

    def values(symbol, n):
        if len(dates) < n + 1:
            return None
        return checked_values(frame.get(("Close", symbol)), dates[-n-1:])

    def change(symbol, n):
        prices = values(symbol, n)
        return 100 * (prices[-1] / prices[0] - 1) if prices else None

    lines = [f"Precios ajustados en USD de Yahoo Finance al {session}.",
             "", "| Diferencia (pp) | 5 sesiones | 20 sesiones | 60 sesiones |", "|---|---:|---:|---:|"]
    for a, b in PAIRS:
        cells = [fmt(difference(change(a, n), change(b, n))) for n in WINDOWS]
        lines.append("| " + " | ".join([a + " menos " + b, *cells]) + " |")
    move = values("^MOVE", 5)
    lines += ["", (f"MOVE · {move[-1]:.2f} puntos · cambio en 5 sesiones de bolsa {fmt(move[-1]-move[0])}."
                   if move else "MOVE · sin ventana comparable."), ""]
    benchmark = change("CIBR", 20)
    absolute = {s: change(s, 20) for s in COMPANIES}
    valid = {s: r for s, r in absolute.items() if number(r)}
    better = sum(r > benchmark for r in valid.values()) if number(benchmark) else None
    lines.append(f"Empresas con 20 sesiones · {len(valid)}/{len(COMPANIES)}. " +
                 (f"Superan a CIBR · {better}/{len(valid)}." if valid and better is not None
                  else "Comparación con CIBR sin verificar."))
    lines += ["", "| Empresa | 20 sesiones (%) | Frente a CIBR (pp) |", "|---|---:|---:|"]
    order = sorted(valid, key=valid.get, reverse=True) + [s for s in COMPANIES if s not in valid]
    for s in order:
        lines.append(f"| {s} | {fmt(absolute[s])} | {fmt(difference(absolute[s], benchmark))} |")
    return lines


def market(session, now):
    import yfinance as yf
    symbols = ["HACK", "KRE", "KBE", "SPY", "QQQ", "CIBR", "^MOVE", *COMPANIES]
    frame = yf.download(symbols, period="6mo", interval="1d", auto_adjust=True,
                        threads=4, group_by="column", progress=False, ignore_tz=True, timeout=5)
    return market_lines(frame, session, now)


def earnings_line(symbol, frame):
    import pandas as pd
    if not frame.index.is_unique or not frame.columns.is_unique:
        raise ValueError("Consenso ambiguo")
    row = frame.loc["+1y"]
    current, old = (row[k] for k in ("current", "30daysAgo"))
    if not all(pd.api.types.is_number(n) and not pd.api.types.is_bool(n) and math.isfinite(n)
               for n in (current, old)):
        raise ValueError("Consenso incompleto")
    return f"- {symbol} · {old:.3f} → {current:.3f} USD · Δ {float(current)-float(old):+.3f}."


def earnings(session, now):
    import yfinance as yf

    def load(s):
        try:
            return earnings_line(s, yf.Ticker(s).get_eps_trend())
        except Exception:
            return f"- {s} · sin verificar."

    with ThreadPoolExecutor(max_workers=2) as pool:
        return ["Estimación de BPA del ejercicio siguiente en Yahoo Finance, hace 30 días y ahora. "
                "Comprobar el cambio de ejercicio antes de interpretar el movimiento.", "", *pool.map(load, FOCUS)]


def get_json(url, *, timeout=5):
    request = Request(url, headers={
        "User-Agent": "Observatorio6plus1/1.0 (+https://github.com/Alphagolf17/observatorio-6plus1)",
        "Accept": "application/json"})
    # Algunos índices SEC incluyen más de 25.000 presentaciones en un solo JSON.
    sec = url.startswith("https://data.sec.gov/submissions/")
    limit = 12_000_000 if sec else 4_000_000
    with urlopen(request, timeout=timeout) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Respuesta superior al límite")
    return json.loads(raw)


def rates(payload, kind, day):
    points = {}
    for item in payload["refRates"]:
        d = date.fromisoformat(item["effectiveDate"])
        v = item["percentRate"]
        if item["type"] != kind or d > day or d in points or not number(v):
            raise ValueError("Serie no comparable")
        points[d] = v
    return points


def funding(session, now):
    day = now.astimezone(NY).date()
    prefix = "https://markets.newyorkfed.org/api/rates/"
    sofr = rates(get_json(prefix + "secured/sofr/last/10.json"), "SOFR", day)
    effr = rates(get_json(prefix + "unsecured/effr/last/10.json"), "EFFR", day)
    dates = sorted(sofr.keys() & effr.keys())
    if not dates or (day - dates[-1]).days > 5:
        raise ValueError("Sin fecha común reciente")
    d = dates[-1]
    spread = 100 * (sofr[d] - effr[d])
    return [f"Fed de Nueva York · {d} · SOFR {sofr[d]:.2f} % · EFFR {effr[d]:.2f} % · "
            f"diferencia {spread:+.0f} puntos básicos."]


def service_state(name, data):
    page, events = data["page"], data["incidents"]
    if name.casefold() != page["name"].casefold().removesuffix(" status") or not isinstance(events, list):
        raise ValueError("Página desconocida")
    ids = set()
    severe = 0
    for event in events:
        if (not event["id"] or event["id"] in ids or event["status"] == "resolved" or
                event["impact"] not in ("none", "minor", "major", "critical", "maintenance")):
            raise ValueError("Incidencia inválida")
        ids.add(event["id"])
        severe += event["impact"] in ("major", "critical")
    return f"{len(ids)} abiertas, {severe} de impacto alto o crítico"


def services(session, now):
    def load(name):
        endpoint = "/api/v2/incidents/unresolved.json"
        try:
            return service_state(name, get_json("https://" + SERVICES[name] + endpoint))
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = dict(zip(SERVICES, pool.map(load, SERVICES)))
    return [f"Partes de servicio verificados · {sum(bool(v) for v in statuses.values())}/{len(SERVICES)}. "
            "Una interrupción no identifica la causa.", "",
            *(f"- {s} · {v or 'sin verificar'}." for s, v in statuses.items())]


def disclosures(payload, cik, today):
    """Presencia de 8-K originales por emisor. Dos semanas completas, hasta ayer en NY."""
    if int(payload["cik"]) != cik:
        raise ValueError("Emisor incorrecto")
    recent = payload["filings"]["recent"]
    fields = [recent[k] for k in ("filingDate", "form", "items")]
    if not all(isinstance(a, list) and a for a in fields):
        raise ValueError("Cobertura no verificable")
    periods = [False, False]
    oldest = today
    for raw, form, items in zip(*fields, strict=True):
        filed = date.fromisoformat(raw)
        oldest = min(oldest, filed)
        days = (today - filed).days
        if days < 0:
            raise ValueError("Fecha futura")
        if 1 <= days <= 14 and form == "8-K" and "1.05" in [s.strip() for s in items.split(",")]:
            periods[(days - 1) // 7] = True
    if oldest > today - timedelta(days=14):
        raise ValueError("Ventana incompleta")
    return periods


def incidents(session, now):
    today = now.astimezone(NY).date()

    # Reservar margen para normalizar y responder antes del límite externo de 16 s.
    deadline = time.monotonic() + 13

    def load(cik):
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            data = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
                            timeout=min(remaining, 9))
            return disclosures(data, cik, today)
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        for symbol, cik in ISSUERS.items():
            jobs[symbol] = pool.submit(load, cik)
            time.sleep(.28)
        covered = {s: task.result() for s, task in jobs.items() if task.result() is not None}
    lines = [f"SEC · emisores con 8-K, apartado 1.05 · cobertura {len(covered)}/{len(ISSUERS)}. "
             "Se cuenta cada emisor una vez por periodo según la fecha de publicación en Nueva York."]
    if covered:
        lines.append("")
        for i in (0, 1):
            end = today - timedelta(days=1 + i * 7)
            names = [s for s, periods in covered.items() if periods[i]]
            lines.append(f"- Del {end-timedelta(days=6)} al {end} · {len(names)}/{len(covered)}"
                         + (" · " + ", ".join(names) if names else "") + ".")
    missing = [s for s in ISSUERS if s not in covered]
    if missing:
        lines.append("Sin verificar · " + ", ".join(missing) + ".")
    return lines


GROUPS = {"Mercado": market, "Beneficios": earnings, "Financiación": funding,
          "Servicios": services, "Comunicaciones": incidents}


def query(label, session, timestamp):
    child = subprocess.run([sys.executable, str(Path(__file__).resolve()), label, session, timestamp],
                           timeout=16, capture_output=True, check=True)
    return json.loads(child.stdout)


def context(session, loader=query):
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def load(label):
        try:
            result = loader(label, session, stamp)
            if isinstance(result, list) and result and all(isinstance(x, str) for x in result):
                return result
        except Exception as error:
            print(f"Consulta opcional de {label} ({type(error).__name__})", file=sys.stderr)
        return ["Sin verificar."]
    lines = ["## Riesgo cibernético · consultas complementarias", "",
             f"Inicio de consulta · {stamp}. El mercado usa el cierre solicitado. "
             "El resto refleja la información consultada después. Una raya indica falta de datos."]
    with ThreadPoolExecutor(max_workers=len(GROUPS)) as pool:
        for name, result in zip(GROUPS, pool.map(load, GROUPS)):
            lines.extend(["", "### " + name, "", *result])
    return lines + ["", "Muestra parcial. La coincidencia temporal no prueba contagio, autoría, uso de IA "
                    "ni causalidad bursátil. Estas lecturas no cambian el semáforo."]


if __name__ == "__main__":
    _, group, session, stamp = sys.argv
    print(json.dumps(GROUPS[group](date.fromisoformat(session), datetime.fromisoformat(stamp))))
