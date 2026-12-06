"""Contraste offline Kraken XBT/USD. No suministra precios al radar."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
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


def committed(payload, step, captured_at, as_of):
    if captured_at.utcoffset() is None or captured_at > as_of:
        raise ValueError("Captura sin zona o posterior al corte")
    bars = parse(payload, step)
    active_start = int(captured_at.timestamp()) // step * step
    if not bars or max(bars) != active_start:
        raise ValueError("Falta la vela provisional esperada en la captura")
    # Kraken devuelve el intervalo en curso en su última fila.
    bars.pop(active_start)
    return bars


def check(daily, hourly, as_of, days=5, *, daily_at, hourly_at):
    if as_of.utcoffset() is None or type(days) is not int or not 1 <= days <= 28:
        raise ValueError("Se necesita corte con zona y entre 1 y 28 días")
    cut = as_of.astimezone(timezone.utc)
    first = cut.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days)
    d = committed(daily, DAY, daily_at, cut)
    h = committed(hourly, HOUR, hourly_at, cut)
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
            "as_of_utc": cut.isoformat(), "eligible_for_radar": False,
            "daily_captured_at_utc": daily_at.astimezone(timezone.utc).isoformat(),
            "hourly_captured_at_utc": hourly_at.astimezone(timezone.utc).isoformat(),
            "passed": all(r["status"] == "accepted" for r in result),
            "checks": result}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("daily", type=Path)
    p.add_argument("hourly", type=Path)
    p.add_argument("--as-of", required=True, help="ISO 8601 con zona horaria")
    p.add_argument("--days", type=int, default=5)
    p.add_argument("--captura-diaria", required=True, help="Hora ISO 8601 verificada de la captura")
    p.add_argument("--captura-horaria", required=True, help="Hora ISO 8601 verificada de la captura")
    a = p.parse_args()
    try:
        daily_raw, hourly_raw = a.daily.read_bytes(), a.hourly.read_bytes()
        out = check(json.loads(daily_raw), json.loads(hourly_raw), datetime.fromisoformat(a.as_of),
                    a.days, daily_at=datetime.fromisoformat(a.captura_diaria),
                    hourly_at=datetime.fromisoformat(a.captura_horaria))
        out["input_sha256"] = {"daily": sha256(daily_raw).hexdigest(),
                               "hourly": sha256(hourly_raw).hexdigest()}
    except (ValueError, ArithmeticError, TypeError, OSError) as exc:
        p.exit(2, f"Contraste imposible: {exc}\n")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
