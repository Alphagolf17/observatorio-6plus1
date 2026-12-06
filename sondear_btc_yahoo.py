"""Observa la llegada de un cierre BTC de Yahoo sin producir datos del radar."""
import argparse
import json
from datetime import date, datetime, time, timedelta, timezone
from math import isfinite


def probe(session, clock, fetch):
    utc = timezone.utc
    start = clock().astimezone(utc)
    end = datetime.combine(session + timedelta(days=1), time(), utc)
    out = {
        "scope": "experimental_provider_freshness_only",
        "eligible_for_radar": False, "provider": "Yahoo Finance via yfinance",
        "symbol": "BTC-USD", "requested_session_utc": session.isoformat(),
        "session_end_utc": end.isoformat(), "started_at_utc": start.isoformat(),
    }
    if start < end:
        out.update(status="session_still_open", finished_at_utc=start.isoformat())
        return out
    try:
        version, rows = fetch()
        out["yfinance_version"] = version
        closed = {}
        for stamp, value in rows:
            if stamp.utcoffset() is None:
                raise ValueError("Serie sin zona")
            stamp = stamp.astimezone(utc)
            if stamp.time() != time():
                raise ValueError("Fecha sin inicio UTC")
            # Una fila del día en curso no acredita un cierre terminado.
            if stamp + timedelta(days=1) > start:
                continue
            if stamp.date() in closed:
                raise ValueError("Fila duplicada")
            closed[stamp.date()] = value
        if not closed:
            out["status"] = "no_completed_bars"
        else:
            out["latest_calendar_closed_date_in_response"] = max(closed).isoformat()
            out["closed_rows_in_response"] = len(closed)
            if session not in closed:
                out["status"] = "requested_close_missing"
            elif not isfinite(float(closed[session])) or float(closed[session]) <= 0:
                out["status"] = "requested_close_invalid"
            else:
                out["status"] = "requested_close_observed"
    except Exception as exc:
        # No registrar textos del proveedor, credenciales ni datos de mercado.
        out.update(status="download_or_schema_error", error_type=type(exc).__name__)
    finished = clock().astimezone(utc)
    if finished < start:
        raise ValueError("Reloj no monotónico")
    out.update(finished_at_utc=finished.isoformat(),
               seconds_since_session_end_at_observation=int((finished - end).total_seconds()))
    return out


def fetch_yahoo():
    import yfinance as yf
    frame = yf.download("BTC-USD", period="1y", interval="1d", ignore_tz=False,
                        auto_adjust=True, progress=False, threads=False, timeout=15)
    if frame.empty:
        return yf.__version__, []
    series = frame["Close"]
    if series.ndim != 1:
        series = series["BTC-USD"]
    return yf.__version__, list(series.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sesion", required=True, type=date.fromisoformat,
                        help="Fecha UTC de la vela a comprobar")
    args = parser.parse_args()
    print(json.dumps(probe(args.sesion, lambda: datetime.now(timezone.utc), fetch_yahoo),
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
