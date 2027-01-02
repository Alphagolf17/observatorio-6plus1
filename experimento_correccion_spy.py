"""H-REG-001/v2: ensayo exploratorio congelado, SPY/QQQ 2017–2019."""
import argparse
import csv
import json
from datetime import date, timedelta
from math import isfinite, fsum
from pathlib import Path
from statistics import median

from lab_trajectory import trajectory_label
from lab_detector_audit import audit_detector
from lab_price_basis import ADJUSTED

START = date(2017, 1, 1)
WARMUP = date(2016, 1, 1)
HOLDOUT = date(2020, 1, 1)
# Calendario oficial NYSE Group y cierre extraordinario 5/12/2018.
HOLIDAYS = {
    2016: {"01-01", "01-18", "02-15", "03-25", "05-30", "07-04", "09-05", "11-24", "12-26"},
    2017: {"01-02", "01-16", "02-20", "04-14", "05-29", "07-04", "09-04", "11-23", "12-25"},
    2018: {"01-01", "01-15", "02-19", "03-30", "05-28", "07-04", "09-03", "11-22", "12-05", "12-25"},
    2019: {"01-01", "01-21", "02-18", "04-19", "05-27", "07-04", "09-02", "11-28", "12-25"},
}
PARAMS = dict(horizon=20, holdout_start=HOLDOUT,
              recovery_pct=5, adverse_pct=5, price_basis=ADJUSTED)


def calendar(*, warmup=False):
    start = WARMUP if warmup else START
    days = (start + timedelta(days=i) for i in range((HOLDOUT - start).days))
    return [d for d in days if d.weekday() < 5
            and d.strftime("%m-%d") not in HOLIDAYS[d.year]]


SYMBOLS = ("SPY", "QQQ")


def load_bars(path, symbol="SPY", *, warmup=False, volumes=None):
    if symbol not in SYMBOLS:
        raise ValueError("Símbolo no admitido")
    bars = {}
    last = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            d = date.fromisoformat(row["date"])
            if d >= HOLDOUT:
                break  # No parsear precios de reserva.
            if last is not None and d <= last:
                raise ValueError("Fechas no ordenadas o duplicadas")
            last = d
            if d < (WARMUP if warmup else START):
                continue
            if (row["symbol"] != symbol or row["price_basis"] != ADJUSTED
                    or row["source"] != "Yahoo Finance via yfinance"):
                raise ValueError(f"Se requiere {symbol} USD ajustado de la fuente declarada")
            try:
                bars[d] = (float(row["open"]), float(row["close"]))
            except (TypeError, ValueError):
                bars[d] = (None, None)
            if volumes is not None:
                try:
                    v = float(row["volume"])
                except (KeyError, TypeError, ValueError):
                    v = None
                volumes[d] = v if v is not None and isfinite(v) and v > 0 else None
    if set(bars) - set(calendar(warmup=warmup)):
        raise ValueError("Fechas de mercado fuera del calendario cotejado")
    return bars


def first_crossings(sessions, bars):
    """Primera transición a caída >=10% desde máximo de 63 cierres anteriores."""
    previous_state = None
    trailing = []
    signals = {}
    for d in sessions:
        close = bars.get(d, (None, None))[1]
        if close is None or not isfinite(close) or close <= 0:
            previous_state = None
            trailing.clear()
            signals[d] = None
            continue
        state = close <= .90 * max(trailing) if len(trailing) == 63 else None
        signals[d] = (not previous_state and state) if previous_state is not None and state is not None else None
        previous_state = state
        trailing.append(close)
        trailing = trailing[-63:]
    return signals


def recovery_confirmations(sessions, bars):
    """Una confirmación por episodio; cruces durante espera no reinician el reloj."""
    crossings = first_crossings(sessions, bars)
    trailing, signals, episodes = [], {}, []
    active = None
    for i, d in enumerate(sessions):
        close = bars.get(d, (None, None))[1]
        crossing = crossings[d]
        if crossing is None:
            if active is not None:
                active["status"] = "gap"
                active = None
            if close is None or not isfinite(close) or close <= 0:
                trailing.clear()
            else:
                trailing = (trailing + [close])[-5:]
            signals[d] = None
            continue
        signals[d] = False
        if active is not None:
            age = i - active["index"]
            if len(trailing) == 5 and close > max(trailing):
                signals[d] = True
                active.update(status="confirmed", confirmation=d.isoformat())
                active = None
            elif age == 20:
                active["status"] = "expired"
                active = None
            # Incluso en el último día, otro cruce no abre episodio nuevo.
        elif crossing:
            active = {"start": d.isoformat(), "index": i, "status": "incomplete",
                      "confirmation": None}
            episodes.append(active)
        trailing = (trailing + [close])[-5:]
    return signals, [{k:v for k,v in e.items() if k != "index"} for e in episodes]


def sma_crossings(sessions, bars):
    """SMA50/200 inclusive cierre de señal; no mirar precios posteriores."""
    trailing, previous_state, signals = [], None, {}
    for d in sessions:
        close = bars.get(d, (None, None))[1]
        if close is None or not isfinite(close) or close <= 0:
            previous_state = None
            trailing.clear()
            signals[d] = None
            continue
        trailing.append(close)
        trailing = trailing[-200:]
        state = (fsum(trailing[-50:])/50 < fsum(trailing)/200
                 if len(trailing) == 200 else None)
        signals[d] = (not previous_state and state) if previous_state is not None and state is not None else None
        previous_state = state
    return signals


def relative_crossings(sessions, spy, qqq):
    """20 intervalos de cierres alineados; transición de diferencia >=0 a <0."""
    trailing, previous_state, signals = [], None, {}
    for d in sessions:
        a = spy.get(d, (None, None))[1]
        b = qqq.get(d, (None, None))[1]
        if any(v is None or not isfinite(v) or v <= 0 for v in (a,b)):
            previous_state = None
            trailing.clear()
            signals[d] = None
            continue
        trailing.append((a,b))
        trailing = trailing[-21:]
        state = (b/trailing[0][1] < a/trailing[0][0] if len(trailing)==21 else None)
        signals[d] = (not previous_state and state) if previous_state is not None and state is not None else None
        previous_state = state
    return signals


def volume_comparison(sessions, bars, volumes):
    """Cohorte común: 20 volúmenes previos consecutivos y el actual, cierre previo."""
    trailing, previous, baseline, candidate = [], None, {}, {}
    for d in sessions:
        close = bars.get(d, (None, None))[1]
        volume = volumes.get(d)
        valid_close = close is not None and isfinite(close) and close > 0
        valid_volume = volume is not None and isfinite(volume) and volume > 0
        eligible = valid_close and valid_volume and previous is not None and len(trailing) == 20
        baseline[d] = close <= .99 * previous if eligible else None
        candidate[d] = (baseline[d] and volume >= 1.5 * median(trailing)) if eligible else None
        previous = close if valid_close else None
        trailing = (trailing + [volume])[-20:] if valid_volume and valid_close else []
    return baseline, candidate


def evaluate(bars, symbol="SPY", *, detector="correction", qqq=None, volumes=None):
    if symbol not in SYMBOLS:
        raise ValueError("Símbolo no admitido")
    sessions = calendar()
    if detector == "sma50-200":
        if symbol != "SPY":
            raise ValueError("Ensayo SMA predeclarado solo SPY")
        signals = sma_crossings(calendar(warmup=True), bars)
        signals = {d: signals[d] for d in sessions}
        objective = "adverse_before_recovery_at_closes"
    elif detector == "relative20":
        if symbol != "SPY" or qqq is None:
            raise ValueError("Ensayo relativo requiere SPY objetivo y QQQ separado")
        signals = relative_crossings(calendar(warmup=True), bars, qqq)
        signals = {d: signals[d] for d in sessions}
        objective = "adverse_before_recovery_at_closes"
    elif detector == "recovery5":
        if symbol != "SPY":
            raise ValueError("Ensayo de confirmación predeclarado solo SPY")
        warm_sessions = calendar(warmup=True)
        confirmed, episodes = recovery_confirmations(warm_sessions, bars)
        signals = {d: confirmed[d] for d in sessions}
        baseline = first_crossings(warm_sessions, bars)
        baseline = {d: baseline[d] for d in sessions}
        objective = "recovery_before_adverse_at_closes"
    elif detector == "volume20":
        if symbol != "SPY" or volumes is None:
            raise ValueError("Ensayo volumen requiere SPY y volumen del mismo archivo")
        base_signals, signals = volume_comparison(calendar(warmup=True), bars, volumes)
        baseline = {d: base_signals[d] for d in sessions}
        signals = {d: signals[d] for d in sessions}
        objective = "adverse_before_recovery_at_closes"
    elif detector == "correction":
        signals = first_crossings(sessions, bars)
        objective = "recovery_before_adverse_at_closes"
    else:
        raise ValueError("Detector desconocido")
    labels = {d: trajectory_label(d, sessions, bars, **PARAMS) for d in sessions}
    result = audit_detector(symbol, sessions, signals, labels, objective=objective, **PARAMS)
    if detector in ("sma50-200","relative20","recovery5","volume20"):
        result["detector"] = detector
        result["warmup_observed_sessions"] = len(set(bars) & (set(calendar(warmup=True))-set(sessions)))
    if detector == "relative20":
        result["qqq_observed_sessions"] = len(set(qqq) & set(sessions))
        result["qqq_warmup_observed_sessions"] = len(set(qqq) & (set(calendar(warmup=True))-set(sessions)))
        result["paired_observed_sessions"] = len(set(qqq) & set(bars) & set(sessions))
    if detector == "recovery5":
        base_result = audit_detector(symbol, sessions, baseline, labels, objective=objective, **PARAMS)
        if base_result["valid_count"] != result["valid_count"]:
            raise ValueError("Cohortes de comparación no equivalentes")
        base_result["alerts"] = [{"day": d.isoformat(), "label_status": labels[d]["status"],
                                  "touch_order": labels[d].get("touch_order")}
                                 for d in sessions if baseline[d] is True]
        result["baseline_correction"] = base_result
        result["episodes"] = [e for e in episodes if e["start"] >= START.isoformat()
                              or (e["confirmation"] or "") >= START.isoformat()]
    if detector == "volume20":
        base_result = audit_detector(symbol, sessions, baseline, labels, objective=objective, **PARAMS)
        if base_result["valid_count"] != result["valid_count"]:
            raise ValueError("Cohortes de comparación no equivalentes")
        b, c = base_result["matrix"], result["matrix"]
        fp = (b["false_positive"] - c["false_positive"]) / b["false_positive"] if b["false_positive"] else None
        tp = c["true_positive"] / b["true_positive"] if b["true_positive"] else None
        result["baseline_price_only"] = base_result
        result["incremental_criterion"] = {
            "fp_reduction_pct": None if fp is None else 100 * fp,
            "tp_retention_pct": None if tp is None else 100 * tp,
            "met": None if fp is None or tp is None else fp >= .25 and tp >= .75,
        }
        result["volume_valid_sessions"] = sum(d in volumes and volumes[d] is not None
                                               and isfinite(volumes[d]) and volumes[d] > 0 for d in sessions)
        result["volume_basis"] = "Volumen tal como figura en archivo Yahoo ajustado; ajuste de volumen no acreditado, no flujo."
    result["observed_sessions"] = len(set(bars) & set(sessions))
    result["alert_episode_starts"] = [d.isoformat() for d in sessions if signals[d] is True]
    result["alerts"] = [{"day": d.isoformat(), "label_status": labels[d]["status"],
                         "touch_order": labels[d].get("touch_order")}
                        for d in sessions if signals[d] is True]
    m = result["matrix"]
    alerted = m["true_positive"] + m["false_positive"]
    result["alert_positive_fraction_pct"] = (
        round(100 * m["true_positive"] / alerted, 4) if alerted else None)
    if detector in ("recovery5", "volume20"):
        baseline_key = "baseline_correction" if detector == "recovery5" else "baseline_price_only"
        for report in (result, result[baseline_key]):
            matrix = report["matrix"]
            positive = matrix["true_positive"] + matrix["false_negative"]
            alerted = matrix["true_positive"] + matrix["false_positive"]
            report["omitted_positive_fraction_pct"] = (
                round(100 * matrix["false_negative"] / positive, 4) if positive else None)
            report["alert_positive_fraction_pct"] = (
                round(100 * matrix["true_positive"] / alerted, 4) if alerted else None)
    result["limitations"] = "Proxy descriptivo; disponibilidad histórica no acreditada, ventanas solapadas; no genera órdenes."
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, required=True)
    parser.add_argument("--symbol", choices=SYMBOLS, default="SPY")
    parser.add_argument("--detector", choices=("correction","sma50-200","relative20","recovery5","volume20"), default="correction")
    parser.add_argument("--qqq-prices", type=Path, help="CSV QQQ para el detector relativo")
    args = parser.parse_args()
    if args.detector in ("sma50-200","relative20","recovery5","volume20") and args.symbol != "SPY":
        parser.error("Ensayo predeclarado con SPY como objetivo")
    if (args.detector == "relative20") != (args.qqq_prices is not None):
        parser.error("--qqq-prices se requiere exclusivamente con --detector relative20")
    qqq = load_bars(args.qqq_prices, "QQQ", warmup=True) if args.qqq_prices else None
    volumes = {} if args.detector == "volume20" else None
    bars = load_bars(args.prices, args.symbol, warmup=args.detector!="correction", volumes=volumes)
    print(json.dumps(evaluate(bars, args.symbol, detector=args.detector, qqq=qqq, volumes=volumes), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
