"""Contraste offline Kraken XBT/USD. No suministra precios al radar."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

DAY = 86400
HOUR = 3600


def parse(payload, step):
    if payload.get("error") != []:
        raise ValueError("Kraken devolvió errores")
    raw = payload.get("result", {}).get("XXBTZUSD")
    if not isinstance(raw, list):
        raise ValueError("No figura el par Kraken XBT/USD")
    bars = {}
    for bar in raw:
        if not isinstance(bar, list) or len(bar) != 8:
            raise ValueError("Fila OHLC de Kraken no reconocida")
        ts = bar[0]
        if type(ts) is not int or ts < 0 or ts % step or ts in bars:
            raise ValueError("Fecha de vela desalineada o duplicada")
        close = Decimal(str(bar[4]))
        if not close.is_finite() or close <= 0:
            raise ValueError("Cierre no positivo o finito")
        bars[ts] = close
    return bars


def check(daily, hourly, as_of, days=5):
    if as_of.utcoffset() is None or type(days) is not int or not 1 <= days <= 28:
        raise ValueError("Se necesita corte con zona y entre 1 y 28 días")
    cut = as_of.astimezone(timezone.utc)
    first = cut.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days)
    d = parse(daily, DAY)
    h = parse(hourly, HOUR)
    result = []
    for i in range(days):
        current = first + timedelta(days=i)
        start = int(current.timestamp())
        price = d.get(start)
        slots = [h.get(start + j * HOUR) for j in range(24)]
        value = slots[-1]
        reason = "accepted"
        if price is None or any(x is None for x in slots):
            reason = "missing_daily_or_hourly"
        elif price != value:
            reason = "daily_hourly_mismatch"
        result.append({"date_utc": current.date().isoformat(), "daily": str(price) if price is not None else None,
                       "hour_23_close": str(value) if value is not None else None, "status": reason})
    return {"scope": "experimental_independent_observation_only", "venue": "Kraken", "pair": "XBT/USD",
            "as_of_utc": cut.isoformat(), "passed": all(r["status"] == "accepted" for r in result),
            "checks": result}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("daily", type=Path)
    p.add_argument("hourly", type=Path)
    p.add_argument("--as-of", required=True, help="ISO 8601 con zona horaria")
    p.add_argument("--days", type=int, default=5)
    a = p.parse_args()
    try:
        out = check(json.loads(a.daily.read_text()), json.loads(a.hourly.read_text()),
                    datetime.fromisoformat(a.as_of), a.days)
    except (ValueError, ArithmeticError, TypeError, OSError) as exc:
        p.exit(2, f"Contraste imposible: {exc}\n")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
