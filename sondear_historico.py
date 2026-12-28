"""Sondeo manual pre-2016 de SPY: solo metadatos, sin escribir OHLCV."""
import argparse
import json
from datetime import date, datetime, timezone

from historico_inicial import validate_ohlcv, yf

INCEPTION = date(1993, 1, 22)
END_LIMIT = date(2016, 1, 1)
FIELDS = ("Open", "High", "Low", "Close", "Volume")


def download_validated(symbol, start, end):
    """Barras diarias en memoria; llamante limita intervalo y símbolo."""
    frame = yf.download(
        symbol, start=start.isoformat(), end=end.isoformat(), interval="1d",
        auto_adjust=True, progress=False, threads=False, actions=False,
        ignore_tz=True, timeout=20,
    )
    captured = datetime.now(timezone.utc).isoformat()
    if frame is None or frame.empty:
        raise ValueError("Sin datos del proveedor")
    if frame.columns.nlevels != 2 or set(frame.columns.get_level_values(1)) != {symbol}:
        raise ValueError("Multindice de simbolo no verificable")
    frame = frame.droplevel(1, axis=1)
    if not frame.columns.is_unique or any(col not in frame.columns for col in FIELDS):
        raise ValueError("Columnas OHLCV ausentes o ambiguas")
    if frame.index.tz is not None or not frame.index.equals(frame.index.normalize()):
        raise ValueError("Se esperaban etiquetas de fecha diaria sin zona horaria")
    bars = {}
    for stamp, record in frame.iterrows():
        day = stamp.date()
        if not start <= day < end or day.weekday() >= 5:
            raise ValueError("Fecha fuera de ventana o fin de semana")
        values = tuple(float(record[col]) for col in FIELDS)
        validate_ohlcv(symbol, day, values)
        if day in bars or (bars and day <= next(reversed(bars))):
            raise ValueError("Fechas duplicadas o desordenadas")
        bars[day] = values
    return bars, captured


def audit(symbol, start, end):
    if symbol != "SPY" or not INCEPTION <= start < end <= END_LIMIT:
        raise ValueError("Solo SPY; intervalo [inicio, fin) entre 1993-01-22 y 2016-01-01")
    bars, captured = download_validated(symbol, start, end)
    days = list(bars)
    return {
        "symbol": symbol, "requested_start": start.isoformat(),
        "requested_end_exclusive": end.isoformat(),
        "first_date": days[0].isoformat(), "last_date": days[-1].isoformat(),
        "observed_rows": len(days),
        "captured_at_utc": captured, "source": "Yahoo Finance via yfinance",
        "provider_version": yf.__version__,
        "price_basis": "dividend_and_split_adjusted",
        "currency": "USD", "exchange": "NYSE Arca (ficha actual emisor)",
        "calendar_continuity_verified": False, "point_in_time_verified": False,
        "warning": "Fechas diarias observadas; no acredita festivos, huecos, "
                   "continuidad, licencia de redistribucion ni precio ejecutable historico.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", required=True, choices=["SPY"])
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    try:
        result = audit(args.symbol, args.start, args.end)
    except Exception as exc:
        # El validador OHLCV incluye valores en su excepcion; no exportarlos.
        print(json.dumps({"status": "unavailable", "reason": type(exc).__name__}))
        return 1
    print(json.dumps({"status": "observed", **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
