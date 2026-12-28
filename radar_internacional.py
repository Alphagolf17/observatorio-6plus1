"""Comparaciones locales de la cadena de IA. No mezclar husos, monedas ni rankings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
import json
from statistics import median
from zoneinfo import ZoneInfo

from radar_empresas import fetch, valid, WINDOWS, fmt, URL

# Las fechas de KRX de 2027 son provisionales. No prolongar sin revisar.
CLOSED = {
    "KSC": {
        2026: "01-01 02-16 02-17 02-18 03-02 05-01 05-05 05-25 06-03 07-17 08-17 09-24 09-25 10-05 10-09 12-25 12-31",
        2027: "01-01 02-08 02-09 03-01 05-03 05-05 05-13 07-19 08-16 09-14 09-15 09-16 10-04 10-11 12-27 12-31",
    },
    "PAR": {2026: "01-01 04-03 04-06 05-01 12-25", 2027: "01-01 03-26 03-29"},
}
MARKETS = {
    "KSC": ("Asia/Seoul","KRW","360750.KS","091160.KS",("005930.KS","000660.KS")),
    "PAR": ("Europe/Paris","EUR","500.PA","IND.PA",("SU.PA",)),
}
NAMES = {"005930.KS":"Samsung Electronics","000660.KS":"SK hynix","SU.PA":"Schneider Electric"}


def sessions(exchange, at, until=None):
    if at.utcoffset() is None:
        raise ValueError("Se necesita hora de consulta con zona")
    local = at.astimezone(ZoneInfo(MARKETS[exchange][0]))
    day = local.date()
    if day.year not in CLOSED[exchange] and not until:
        raise ValueError("Calendario local pendiente")
    if until and until > day:
        raise ValueError("Corte futuro")
    # Umbrales de prudencia del piloto, no horarios oficiales de cierre.
    if local.time() < time(17 if exchange == "KSC" else 18,30):
        day -= timedelta(days=1)
    if until:
        day = min(day, until)
    days = []
    while len(days) < max(WINDOWS)+1:
        if day.year not in CLOSED[exchange]:
            raise ValueError("Calendario local insuficiente")
        if day.weekday() < 5 and day.strftime("%m-%d") not in CLOSED[exchange][day.year].split():
            days.append(day)
        day -= timedelta(days=1)
    return list(reversed(days))


def prices(payload, symbol, exchange, days):
    zone, currency, broad, sector, _ = MARKETS[exchange]
    chart = payload["chart"]
    series, = chart["result"]
    m = series["meta"]
    expected = "ETF" if symbol in (broad,sector) else "EQUITY"
    if (chart.get("error") or m["symbol"] != symbol or m["currency"] != currency or
            m["exchangeTimezoneName"] != zone or m["exchangeName"] != exchange or
            m["instrumentType"] != expected or m["dataGranularity"] != "1d"):
        raise ValueError("Instrumento incorrecto")
    def local(stamp):
        if type(stamp) is not int:
            raise ValueError("Marca inválida")
        return datetime.fromtimestamp(stamp, ZoneInfo(zone))
    stamp = local(m["regularMarketTime"])
    cutoff = days[-1]
    normal = time(15,30) if exchange == "KSC" else time(17,30)
    if exchange == "PAR" and cutoff.strftime("%m-%d") in ("12-24","12-31"):
        normal = time(14)
    if (stamp.date(),stamp.time()) < (cutoff,normal):
        raise ValueError("Última marca de mercado atrasada")
    quote, = series["indicators"]["quote"]
    adjusted, = series["indicators"]["adjclose"]
    split = {local(r["date"]).date() for r in series.get("events",{}).get("splits",{}).values()}
    values = {}
    for ts, close, raw, volume in zip(series["timestamp"],adjusted["adjclose"],
                                       quote["close"],quote["volume"],strict=True):
        day = local(ts).date()
        if day < days[0] or day > cutoff:
            continue
        if day in values or day not in days or (values and day < max(values)):
            raise ValueError("Sesión duplicada, fuera de calendario o desordenada")
        values[day] = (close if valid(close) and valid(raw) else None,
                       volume if type(volume) is int and volume>0 else None)
    return values, split


def company(values, split, days, exchange, references):
    close = {d:v for d,(v,_) in values.items() if v}
    if days[-1] not in close:
        last = max(close,default=None)
        return dict(reason="cierre ajustado ausente", previous=str(last) if last else None)
    if len(close) != len(days):
        return dict(reason="historial de la acción incompleto")
    if any(not .5 <= close[d]/close[p] <= 2 for p,d in zip(days,days[1:])):
        return dict(reason="salto pendiente de revisión")
    def excluded(d):
        return (exchange == "PAR" and d.strftime("%m-%d") in ("12-24","12-31")) or (
            exchange == "KSC" and (d.month == 1 and d.day <= 4 or d.month == 11 and d.weekday() == 3))
    normal = [d for d in days if not excluded(d)][-21:]
    ratio = None
    if (len(normal)==21 and normal[-1]==days[-1] and all(values[d][1] for d in normal)
            and not any(normal[0] < s <= normal[-1] for s in split)):
        ratio = values[normal[-1]][1]/median(values[d][1] for d in normal[:-1])
    returns = {n:100*(close[days[-1]]/close[days[-1-n]]-1) for n in WINDOWS}
    comparisons = {}
    for symbol, observations in references.items():
        def price(d):
            return observations.get(d,(None,None))[0]
        last = price(days[-1])
        relative = {}
        for n in WINDOWS:
            start = price(days[-1-n])
            relative[n] = returns[n]-100*(last/start-1) if last and start else None
        comparisons[symbol] = {"excess_pp":relative,
                               "missing":[str(d) for d in days if not price(d)]}
    return dict(returns=returns, comparisons=comparisons, relative_volume=ratio,
                endpoints={n:str(days[-1-n]) for n in WINDOWS})


def run(at, until=None, loader=fetch):
    rows, errors, cutoffs = {}, {}, {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for ex,(zone,currency,broad,sector,symbols) in MARKETS.items():
            try:
                days = sessions(ex,at,until)
            except ValueError as exc:
                rows.update({s:dict(reason=str(exc)) for s in symbols})
                continue
            cutoffs[ex] = str(days[-1])
            jobs = {s: pool.submit(loader,s) for s in (broad,sector,*symbols)}
            series = {}
            for s, job in jobs.items():
                try:
                    series[s] = prices(job.result(),s,ex,days)
                except Exception as exc:
                    errors[s] = type(exc).__name__
            references = {s:series.get(s,({},set()))[0] for s in (broad,sector)}
            for s in symbols:
                if s in series:
                    row = company(*series[s],days,ex,references)
                else:
                    row = dict(reason="serie sin verificar")
                rows[s] = dict(row,reference=str(days[-1]),currency=currency,zone=zone,market=ex)
    return dict(requested=at.isoformat(),completed=datetime.now(timezone.utc).isoformat(),
                until=str(until) if until else None,source=URL,cutoffs=cutoffs,
                coverage=sum("returns" in r for r in rows.values()),expected=len(NAMES),
                rows=rows, errors=errors, original_publication=None)


def markdown(result):
    lines = ["## Cadena de IA en Seúl y París", "",
             f"Cierres ajustados de Yahoo Finance · {result['coverage']}/{result['expected']} acciones "
             f"con 121 sesiones · consulta {result['completed']}.",
             "", "| Empresa | Fecha local | 5 ses. (%) | 20 ses. (%) | 60 ses. (%) | 120 ses. (%) | 20 vs S&P 500 local (pp) | 20 vs sector (pp) | Volumen |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    notes = []
    for s,r in result["rows"].items():
        name = f"{NAMES[s]} ({s}, {r.get('currency','—')})"
        if "reason" in r:
            prev = " · último dato previo " + r["previous"] if r.get("previous") else ""
            notes.append(f"- {name} · {r.get('reference','—')} · {r['reason']}{prev}.")
            continue
        differences = []
        for ticker, data in r["comparisons"].items():
            differences.append(ticker+" "+fmt(data["excess_pp"][20]))
            if missing := data["missing"]:
                notes.append(f"- {ticker} · observaciones ausentes en 121 sesiones · {len(missing)}. Solo se comparan extremos observados.")
        ratio = r["relative_volume"]
        lines.append("| "+" | ".join([name, r["reference"], *(fmt(r["returns"][n]) for n in WINDOWS),
                                     *differences, "—" if ratio is None else f"{ratio:.2f}×"])+" |")
    return lines + ["", *dict.fromkeys(notes), "", "Ventanas en sesiones de cada bolsa. ETF locales en la misma "
                    "divisa para S&P 500 y sector. No se comparan directamente con SPY ni se mezclan "
                    "con la clasificación de Nueva York. Consulta descriptiva, sin señal de entrada."]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hasta",type=date.fromisoformat)
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    out = run(datetime.now(timezone.utc), args.hasta)
    print(json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2) if args.json else "\n".join(markdown(out)))
