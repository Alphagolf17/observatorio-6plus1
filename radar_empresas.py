"""Rotación por empresa al cierre. Consulta de investigación sin órdenes ni alertas."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
import json
from math import isclose, isfinite
from statistics import median, mean
from urllib.request import Request, urlopen

from amplitud_etf import INDUSTRY_INSTRUMENTS, SECTOR_INSTRUMENTS, required_sessions
from calendario_radar import CIERRES_13H, NY, last_closed_day, session_end
from riesgo_ciber import COMPANIES

FIRST = {"SNDK": "SMH", "MU": "SMH", "GOOGL": "XLC", "MSFT": "XLK", "ASML": "SMH",
         "TSM": "SMH", "NVDA": "SMH", "AVGO": "SMH", "VRT": "XLI", "ORCL": "XLK"}
MORE = {"AMD": "SMH", "AMAT": "SMH", "ETN": "XLI", "ANET": "XLK", "MRVL": "SMH",
        "COHR": "XLK", "AMZN": "XLY", "META": "XLC", "CRWV": "XLK"}
SECTORS = {s: "SPY" for s in (*SECTOR_INSTRUMENTS, *INDUSTRY_INSTRUMENTS)}
GROUPS = {"ia": FIRST, "ampliado": {**FIRST, **MORE}, "ciber": dict.fromkeys(COMPANIES, "CIBR"),
          "sectores": SECTORS, "mineras": {"GDX": "GLD"}}
FUNDS = {"GLD", "GDX", "SPY", "CIBR", "SMH", "XLK", "XLI", *SECTORS}
WINDOWS = (5, 20, 60, 120)
PATTERN_VERSION = "ROTACION-IA-001.1"
URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?interval=1d&range=1y&events=div%2Csplits"


@dataclass(frozen=True)
class Bar:
    day: date
    high: float
    low: float
    close: float
    volume: int
    nominal: float
    split: bool = False
    raw_high: float | None = None
    raw_low: float | None = None
    dividend: bool = False


class Excluded(ValueError):
    pass


def fetch(symbol):
    request = Request(URL.format(symbol), headers={"User-Agent": "Mozilla/5.0 (compatible; Observatorio6plus1/1.0)"})
    with urlopen(request, timeout=9) as response:
        return json.loads(response.read(400_000))


def valid(n):
    return type(n) in (float, int) and isfinite(n) and n > 0


def parse(payload, symbol, expected):
    chart = payload["chart"]
    if chart.get("error"):
        raise Excluded("error del proveedor")
    series, = chart["result"]
    meta = series["meta"]
    if (meta["symbol"] != symbol or meta["currency"] != "USD" or meta["dataGranularity"] != "1d"
            or meta["exchangeTimezoneName"] != NY.key or meta["exchangeName"] not in {"NMS","NGM","NCM","NYQ","PCX","BTS"}
            or meta["instrumentType"] != ("ETF" if symbol in FUNDS else "EQUITY")):
        raise Excluded("identidad, mercado o divisa")
    def local_day(ts):
        if type(ts) is not int:
            raise Excluded("marca temporal")
        return datetime.fromtimestamp(ts, NY).date()
    if (local_day(meta["regularMarketTime"]) < expected[-1] or
            datetime.fromtimestamp(meta["regularMarketTime"], NY) < session_end("SPY", expected[-1])):
        raise Excluded("referencia atrasada")
    splits = {local_day(v["date"]) for v in series.get("events", {}).get("splits", {}).values()}
    dividends = {local_day(v["date"]) for v in series.get("events", {}).get("dividends", {}).values()}
    quote, = series["indicators"]["quote"]
    adjusted, = series["indicators"]["adjclose"]
    rows = []
    for ts, op, hi, lo, raw, volume, close in zip(
            series["timestamp"], quote["open"], quote["high"], quote["low"], quote["close"],
            quote["volume"], adjusted["adjclose"], strict=True):
        day = local_day(ts)
        if not expected[0] <= day <= expected[-1]:
            continue
        if not (all(valid(x) for x in (op, hi, lo, raw, close)) and lo <= min(op, raw)
                and max(op, raw) <= hi and type(volume) is int and volume > 0):
            raise Excluded(f"OHLCV inválido {day}")
        factor = close / raw
        if not valid(factor) or not valid(hi * factor) or not valid(lo * factor):
            raise Excluded("ajuste inválido")
        if rows and not .5 <= close / rows[-1].close <= 2:
            raise Excluded(f"salto a revisar {day}")
        rows.append(Bar(day, hi*factor, lo*factor, close, volume, raw, day in splits,
                        hi, lo, day in dividends))
    if [r.day for r in rows] != expected:
        raise Excluded("sesión ausente, extra, duplicada o desordenada")
    return rows


def pattern_inputs(bars):
    """Conservar empates nominales en cada tramo con el mismo ajuste.

    Usar solo la ventana ya cerrada. Dos cocientes ajustado/nominal pueden
    diferir por redondeo del proveedor. Anclar cada tramo a su última barra
    sin acumular tolerancias. No redondear precios ni rendimientos.
    """
    out = list(bars)
    anchor = None
    for i in range(len(bars)-1, -1, -1):
        bar = bars[i]
        if bar.raw_high is None or bar.raw_low is None:
            anchor = None
            continue
        factor = bar.close / bar.nominal
        # Cuatro veces el épsilon de precisión simple, solo para el factor.
        if anchor is None or not isclose(factor, anchor, rel_tol=4 * 2**-23):
            anchor = factor
        out[i] = replace(bar, high=bar.raw_high*anchor, low=bar.raw_low*anchor,
                         close=bar.nominal*anchor)
        if bar.dividend or bar.split:
            anchor = None
    return out


def relative_volume(bars, i):
    # Comparar sesiones normales únicamente y no atravesar un cambio de unidades.
    window = bars[:i+1]
    normal = [r for r in window if r.day not in CIERRES_13H][-21:]
    if bars[i].day in CIERRES_13H or len(normal) < 21 or any(r.split for r in window if r.day > normal[0].day):
        return None
    return bars[i].volume / median(r.volume for r in normal[:-1])


def pattern(bars):
    """La referencia y el primer obstáculo se forman antes del evento."""
    last = bars[-1]
    floor = min(r.low for r in bars[-21:-1])
    ceiling = max(r.high for r in bars[-21:-1])
    out = dict(state="vigilancia", pattern="sin confirmación", support=floor,
               resistance=ceiling, relative_volume=relative_volume(bars, len(bars)-1))
    if last.close < floor:
        return dict(out, state="invalidada", pattern="pérdida de soporte")
    # Recuperación del mínimo previo tras una corrección. Exigir un cierre más.
    prev = bars[-2]
    base = bars[-22:-2]
    support = min(r.low for r in base)
    if (prev.low < support < prev.close and last.low >= support and last.close > prev.high
            and prev.low <= .95 * max(r.high for r in base)):
        event, level, stop, name = len(bars)-2, support, prev.low, "recuperación confirmada"
    else:
        for i in range(len(bars)-2, len(bars)-7, -1):
            level = max(r.high for r in bars[i-20:i])
            if bars[i].close <= level or (relative_volume(bars, i) or 0) < 1.5:
                continue
            after = bars[i+1:]
            if min(r.low for r in after) < level:
                return dict(out, state="invalidada", pattern="ruptura fallida", level=level)
            if not (level <= last.low <= 1.01*level and last.close > level):
                return dict(out, pattern="sin retroceso confirmado", level=level)
            event, stop, name = i, level, "retroceso tras ruptura"
            break
        else:
            if last.high > ceiling and last.close < ceiling:
                return dict(out, pattern="ruptura fallida intradía")
            if last.close > ceiling:
                return dict(out, pattern="ruptura inicial")
            return out
    # Primer máximo local previo por encima del nivel. Si ya fue superado no se aleja el objetivo.
    peaks = [bars[i].high for i in range(2, event-2)
             if bars[i].high > level and all(bars[i].high > bars[j].high for j in (i-2,i-1,i+1,i+2))]
    target = min(peaks, default=None)
    limit = min(level*1.02, (target + 2*stop)/3) if target else None
    state = "vigilancia"
    if last.close > level*1.02:
        state = "extendida"
    elif limit and stop < last.close <= limit and last.day not in CIERRES_13H:
        state = "preparación"
    if target is not None and max(b.high for b in bars[event:]) >= target:
        state, limit = "extendida", None
    return dict(out, state=state, pattern=name, event=str(bars[event].day), level=level,
                invalidation=stop, target=target, max_price=limit if limit and limit > level else None)


def change(bars, n, lag=0):
    return 100 * (bars[-1-lag].close / bars[-1-lag-n].close - 1)


def strength(row):
    if row["sector_pp"][60] > 0 and row["spy_pp"][60] > 0 and row["returns"][5] < 0:
        return "líder en corrección"
    if row["sector_pp"][20] < 0 and row["sector_pp"][5] > 0 and row["returns"][5] > 0:
        return "recuperando"
    if row["sector_pp"][20] < 0 and row["spy_pp"][20] < 0:
        return "rezagada"
    if row["sector_pp"][20] > 0 and row["spy_pp"][20] > 0:
        return "liderazgo relativo"
    return "mixta"


def run(day, now, group="ia", loader=fetch):
    if day is None:
        raise ValueError("Calendario no disponible")
    expected = required_sessions(day, max(WINDOWS)+1, now)
    if len(expected) != max(WINDOWS)+1:
        raise ValueError("Cierre o calendario sin verificar")
    universe = GROUPS[group]
    symbols = list(dict.fromkeys(["SPY", *universe.values(), *universe]))
    histories, errors, rows = {}, {}, {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {s: pool.submit(loader, s) for s in symbols}
        for s, job in jobs.items():
            try:
                histories[s] = parse(job.result(), s, expected)
            except Excluded as exc:
                errors[s] = str(exc)
            except Exception as exc:
                errors[s] = type(exc).__name__
    for s, ref in universe.items():
        missing = [k for k in dict.fromkeys([s, "SPY", ref]) if k in errors]
        if missing:
            rows[s] = dict(state="descartada", reason=", ".join(k+" · "+errors[k] for k in missing))
            continue
        bars = histories[s]
        returns = {n: change(bars, n) for n in WINDOWS}
        def excess(other):
            return {n: returns[n] - change(histories[other], n) for n in WINDOWS}
        row = dict(pattern(pattern_inputs(bars)), sector=ref, returns=returns, spy_pp=excess("SPY"), sector_pp=excess(ref),
                   adjusted=bars[-1].close, raw_close=bars[-1].nominal,
                   drawdown60=100*(bars[-1].close/max(b.close for b in bars[-60:])-1),
                   split_dates=[str(b.day) for b in bars if b.split])
        if group == "mineras":
            ratio = [a.close / b.close for a, b in zip(bars, histories[ref], strict=True)]
            row["gdx_gld"] = dict(close=ratio[-1], sma20=mean(ratio[-20:]), sma60=mean(ratio[-60:]),
                                  drawdown120_pct=100*(ratio[-1]/max(ratio[-120:])-1),
                                  change_pct={n:100*(ratio[-1]/ratio[-n-1]-1) for n in WINDOWS})
        row["strength"] = strength(row)
        rows[s] = row
    common = [s for s in rows if "returns" in rows[s]]
    for lag, key in [(0, "rank"), (5, "old_rank")]:
        performance = {s: change(histories[s], 20, lag) for s in common}
        for s in common:
            rows[s][key] = 1 + sum(x > performance[s] for x in performance.values())
    return dict(reference=str(day), session_end=session_end("SPY", day).isoformat(), group=group, currency="USD",
                requested_utc=now.astimezone(timezone.utc).isoformat(), completed_utc=datetime.now(timezone.utc).isoformat(),
                publication_time=None, source=URL, calendar="America/New_York", benchmark="SPY",
                pattern_version=PATTERN_VERSION,
                coverage=len(common), expected=len(universe), rows=rows, errors=errors,
                latest=day == last_closed_day("GLD", now))


def fmt(n):
    return "—" if n is None else f"{n:+.2f}".replace(".", ",")


def markdown(result):
    rows = result["rows"]
    lines = ["## Radar complementario · " + result["group"], "",
             f"Cierre {result['reference']} · {'último' if result['latest'] else 'histórico'} · "
             f"cobertura {result['coverage']}/{result['expected']} · USD ajustado, Yahoo Finance. "
             f"Consulta terminada {result['completed_utc']}. Hora original de publicación desconocida.",
             "", "| Valor | Puesto hace 5 → cierre | 5 ses. (%) | 20 ses. (%) | 60 ses. (%) | 120 ses. (%) | 20 vs SPY (pp) | 20 vs sector (pp) | Vol. rel. | Lectura |",
             "|---|---:|---:|---:|---:|---:|---:|---|---:|---|"]
    for s, r in sorted(rows.items(), key=lambda p:p[1].get("rank", 999)):
        if "reason" in r:
            lines.append(f"| {s} | — | — | — | — | — | — | — | — | descartada · {r['reason']} |")
            continue
        volume = "—" if r["relative_volume"] is None else f"{r['relative_volume']:.2f}×"
        cells = [s, f"{r['old_rank']} → {r['rank']}", *(fmt(r["returns"][n]) for n in WINDOWS),
                 fmt(r["spy_pp"][20]), r["sector"]+" "+fmt(r["sector_pp"][20]), volume,
                 r["strength"]+" · "+r["pattern"]+" · "+r["state"]]
        lines.append("| " + " | ".join(cells) + " |")
    ratio = rows.get("GDX", {}).get("gdx_gld")
    if ratio:
        lines.extend(["", f"GDX/GLD ajustado · {ratio['close']:.4f} · media 20 {ratio['sma20']:.4f} "
                      f"· media 60 {ratio['sma60']:.4f} · desde máximo de 120 cierres "
                      f"{fmt(ratio['drawdown120_pct'])} %. GLD es un ETF, no una onza de oro."])
    return lines + ["", "Puestos por rentabilidad a 20 sesiones dentro de la muestra común. "
                    "Volumen frente a la mediana de 20 jornadas completas. Se omite en sesiones reducidas "
                    "o al atravesar un desdoblamiento. Las pautas son experimentales y no autorizan compras."]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=date.fromisoformat)
    parser.add_argument("--group", choices=GROUPS, default="ia")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--registro-local", metavar="DIRECTORIO",
                        help="guardar estados del último cierre fuera del proyecto")
    args = parser.parse_args()
    if args.registro_local and args.reference:
        parser.error("El registro no admite consultas históricas explícitas")
    now = datetime.now(timezone.utc)
    result = run(args.reference or last_closed_day("GLD", now), now, args.group)
    lines = markdown(result)
    if args.registro_local:
        import estados_empresas
        result["local"] = estados_empresas.record(result, args.registro_local)
        lines.extend(estados_empresas.markdown(result["local"]))
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) if args.json else "\n".join(lines))


if __name__ == "__main__":
    main()
