"""ROTACION-IA-LAB-001. Comprobación retrospectiva sin órdenes ni alertas."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date, timezone
from hashlib import sha256
import json
from statistics import mean
from urllib.request import Request, urlopen

from lab_drawdown import drawdown_summary
from radar_empresas import Excluded, NY, parse, pattern, required_sessions, valid

START = date(2026, 1, 2)
FIRST = date(2026, 6, 30)
LAST = date(2026, 11, 30)
END = date(2026, 12, 24)
HORIZON = 10
COSTS = (10, 25)
# Cohorte fija de #73, incluso si se amplía luego la lista del radar.
GROUP = {symbol: sector for sector, members in (
    ("SMH", "SNDK MU ASML TSM NVDA AVGO AMD AMAT MRVL"),
    ("XLK", "MSFT ORCL ANET COHR CRWV"),
    ("XLC", "GOOGL META"), ("XLI", "VRT ETN"), ("XLY", "AMZN")
) for symbol in members.split()}
SOURCE = ("https://query1.finance.yahoo.com/v8/finance/chart/{}?interval=1d"
          "&period1=1767225600&period2=1798156800&events=div%2Csplits")


def fetch(symbol):
    req = Request(SOURCE.format(symbol), headers={"User-Agent": "Mozilla/5.0 (compatible; Observatorio6plus1/1.0)"})
    with urlopen(req, timeout=12) as res:
        data = res.read(500_001)
        if len(data) > 500_000:
            raise Excluded("respuesta demasiado grande")
        return json.loads(data)


def adjusted(payload, symbol, days):
    """El lector compartido exige sesiones exactas, OHLCV, símbolo, divisa y ajustes."""
    bars = parse(payload, symbol, days)
    item, = payload["chart"]["result"]
    q, = item["indicators"]["quote"]
    opens = {datetime.fromtimestamp(t, NY).date(): v
             for t, v in zip(item["timestamp"], q["open"], strict=True)}
    values = [opens[b.day] * (b.close / b.nominal) for b in bars]
    if not all(valid(op) for op in values):
        raise Excluded("apertura ajustada inválida")
    return bars, values


def fingerprint(bars, opens):
    # Identifica la ventana utilizada, fuera de los metadatos variables del proveedor.
    rows = [[str(b.day), op, b.high, b.low, b.close, b.volume, b.nominal, b.split]
            for b, op in zip(bars, opens, strict=True)]
    return sha256(json.dumps(rows, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def net(start, end, bp):
    cost = bp / 10_000
    return 100 * ((end / start) * (1 - cost) / (1 + cost) - 1)


def drawdown(price, bars, bp):
    curve = [1.0] + [1 + net(price, b.close, bp) / 100 for b in bars]
    return drawdown_summary(curve, unrounded=True)["max_drawdown_pct"]


def barriers(bars, opens, stop, target):
    """Escenario secundario. En caso de ambigüedad intradía se imputa la pérdida."""
    for i, (b, op) in enumerate(zip(bars, opens, strict=True), 1):
        if op >= target:
            return "objetivo", target, i
        if b.low <= stop:
            return "invalidación", min(op, stop), i
        if b.high >= target:
            return "objetivo", target, i
    return "plazo", bars[-1].close, len(bars)


def evaluate(symbol, sector, series, detector=pattern):
    bars, opens = series[symbol]
    seen, events, excluded = set(), [], []
    counts, states = Counter(), Counter()
    busy = -1
    for i in range(120, len(bars)):
        if not FIRST <= bars[i].day <= LAST:
            continue
        row = detector(bars[i-120:i+1])
        states[row["state"]] += 1
        counts["cuts"] += 1
        if row["state"] != "preparación":
            continue
        counts["setups"] += 1
        key = (row["event"], row["pattern"])
        detail = dict(symbol=symbol, sector=sector, pattern=row["pattern"], event=row["event"],
                      observed=str(bars[i].day), level=row["level"], max_price=row["max_price"],
                      stop=row["invalidation"], target=row["target"])
        j, k = i + 1, i + HORIZON
        # Un evento rechazado no se vuelve a intentar con una apertura más favorable.
        if key in seen:
            reason = "repeats"
        elif j <= busy:
            reason = "overlap"
        elif k >= len(bars):
            reason = "incomplete"
        else:
            detail.update(entry=str(bars[j].day), adjusted_open=opens[j])
            reason = None
            if opens[j] <= row["level"]:
                reason = "below"
            elif opens[j] > row["max_price"]:
                reason = "above"
        seen.add(key)
        if reason:
            counts[reason] += 1
            excluded.append(dict(detail, reason=reason))
            continue
        # La salida alternativa nunca acorta la ventana de la medida principal.
        busy = k
        path, entry = bars[j:k+1], opens[j]
        hit, price, elapsed = barriers(path, opens[j:k+1], row["invalidation"], row["target"])
        costs = {}
        for bp in COSTS:
            fixed = net(entry, bars[k].close, bp)
            spy = net(series["SPY"][1][j], series["SPY"][0][k].close, bp)
            fund = net(series[sector][1][j], series[sector][0][k].close, bp)
            costs[bp] = dict(net=fixed, vs_spy=fixed-spy, vs_sector=fixed-fund,
                             drawdown=drawdown(entry, path, bp), managed=net(entry, price, bp))
        events.append(dict(detail, end=str(bars[k].day), outcome=hit, sessions=elapsed, costs=costs))
    return events, excluded, counts, states


def summary(events, bp):
    dates = sorted({x["entry"] for x in events})
    if not events:
        return {"cases": 0, "dates": 0, "means": None, "worst_dd": None, "leave_date_out": None}
    samples = [e["costs"][bp] for e in events]

    def leave_out(k):
        # Agrupar por fecha para no tratar como independientes empresas del mismo día.
        values = [mean(e["costs"][bp][k] for e in events if e["entry"] != day) for day in dates]
        return [min(values), max(values)]

    return dict(cases=len(events), dates=len(dates),
                means={k: mean(s[k] for s in samples) for k in ("net", "vs_spy", "vs_sector", "managed")},
                beats_both=sum(min(s["vs_spy"], s["vs_sector"]) > 0 for s in samples),
                losses=sum(s["net"] < 0 for s in samples),
                worst_dd=min(s["drawdown"] for s in samples),
                leave_date_out={k: leave_out(k) for k in ("vs_spy", "vs_sector")} if len(dates) > 1 else None,
                outcomes=dict(Counter(e["outcome"] for e in events)))


def run(now, loader=fetch):
    days = required_sessions(END, 260, now, years={2026})
    if (len(days) != 247 or days[0] != START or days[-1] != END or FIRST not in days[120:]
            or LAST not in days[:-HORIZON] or days.index(LAST)-days.index(FIRST) != 106):
        raise ValueError("Ventana insuficiente o calendario revisado")
    universe = sorted(set(GROUP) | set(GROUP.values()) | {"SPY"})
    series, problems = {}, {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {s: pool.submit(loader, s) for s in universe}
        for s, job in tasks.items():
            try:
                series[s] = adjusted(job.result(), s, days)
            except Excluded as exc:
                problems[s] = str(exc)
            except Exception as exc:
                problems[s] = type(exc).__name__
    rows, skipped, missing = [], [], {}
    counts, states = Counter(), Counter()
    for symbol, sector in GROUP.items():
        bad = [s for s in (symbol, sector, "SPY") if s not in series]
        if bad:
            missing[symbol] = bad
            continue
        cases, rejected, stat, distribution = evaluate(symbol, sector, series)
        rows.extend(cases)
        skipped.extend(rejected)
        counts.update(stat)
        states.update(distribution)
    status = "missing" if not states else "cases" if rows else "no_cases"
    return dict(experiment="ROTACION-IA-LAB-001", reference="ROTACION-IA-001 (#73)", status=status,
                start=str(START), end=str(END), first=str(FIRST), last=str(LAST), horizon=HORIZON,
                days=len(days), coverage=len(GROUP)-len(missing), expected=len(GROUP),
                problems=problems, missing=missing, series_sha256={s: fingerprint(*v) for s, v in series.items()},
                source=SOURCE, currency="USD", basis="adjusted", prospective=False,
                requested_utc=now.astimezone(timezone.utc).isoformat(), as_of=datetime.now(timezone.utc).isoformat(),
                counts=dict(counts), states=dict(states), events=rows, excluded=skipped,
                summary={bp: summary(rows, bp) for bp in COSTS})


def markdown(r):
    def f(num):
        return f"{num:+.2f}".replace(".", ",")

    c = Counter(r["counts"])
    lines = ["## ROTACION-IA-LAB-001 · comprobación histórica", "",
             f"Series ajustadas en USD de Yahoo Finance del {START} al {END}. Cálculo {r['as_of']}. "
             f"Cierres evaluados del {FIRST} al {LAST}. Cobertura {r['coverage']}/{r['expected']} "
             f"· {r['days']} sesiones exigidas por serie · {c['cuts']} observaciones de empresa y día.",
             "", f"Preparaciones {c['setups']} · repeticiones {c['repeats']} · solapamientos {c['overlap']} · "
             f"ventanas incompletas {c['incomplete']} · aperturas en el nivel o por debajo {c['below']} · "
             f"por encima del tope {c['above']} · casos {len(r['events'])}."]
    if r["missing"]:
        lines += ["Exclusiones por serie requerida · " + " · ".join(
            f"{s} ({', '.join(bad)})" for s, bad in r["missing"].items())]
    for e in r["excluded"]:
        if e["reason"] in ("below", "above"):
            lines.append(f"- {e['symbol']} · preparación {e['observed']} · apertura del {e['entry']} "
                         f"fuera del intervalo ({e['level']:.4f}, {e['max_price']:.4f}] · "
                         f"observada {e['adjusted_open']:.4f} USD ajustados.")
    if not r["coverage"]:
        lines += ["", "Sin empresas evaluables por falta de datos."]
    elif not r["events"]:
        lines += ["", "Sin casos admisibles en la muestra cubierta. Rentabilidad y riesgo no estimables."]
    for bp, stats in r["summary"].items():
        if not stats["cases"]:
            continue
        vals = stats["means"]
        lines += ["", f"**Coste supuesto de {bp} pb por lado**", "",
                  f"- A diez sesiones, media {f(vals['net'])} % · frente a SPY {f(vals['vs_spy'])} pp "
                  f"· frente al sector {f(vals['vs_sector'])} pp.",
                  f"- Superan a ambos {stats['beats_both']}/{stats['cases']} · pérdidas {stats['losses']} "
                  f"· peor caída individual a cierres {f(stats['worst_dd'])} %.",
                  f"- Con salidas por barrera o plazo, media {f(vals['managed'])} %."]
        for key, interval in (stats["leave_date_out"] or {}).items():
            label = "SPY" if key == "vs_spy" else "sector"
            lines.append(f"- Al omitir una fecha de apertura cada vez, diferencia frente a {label} "
                         f"entre {f(interval[0])} y {f(interval[1])} pp.")
    if r["events"]:
        results = Counter(x["outcome"] for x in r["events"])
        dates = len({e["entry"] for e in r["events"]})
        lines += ["", f"Fechas de apertura distintas {dates} · invalidaciones primero "
                  f"{results['invalidación']} · objetivos primero {results['objetivo']} · plazos {results['plazo']}."]
        if dates == 1:
            lines += ["Una única fecha impide evaluar la sensibilidad al retirarla."]
    return lines + ["", "Ensayo retrospectivo con datos revisables. Disponibilidad al cierre supuesta, "
                    "universo actual, sin evidencia fuera de muestra. No mide la rentabilidad de una cartera."]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = run(datetime.now(timezone.utc))
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) if args.json
          else "\n".join(markdown(result)))
