"""Contratos de fecha para GLD y BTC-USD; no son marcas de publicación."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
NYSE = "https://www.nyse.com/trade/hours-calendars"
# Calendario oficial NYSE Arca Equities, sesión principal; no extrapolar.
FERIADOS = {
    2026: {"01-01", "01-19", "02-16", "04-03", "05-25", "06-19", "07-03", "09-07", "11-26", "12-25"},
    2027: {"01-01", "01-18", "02-15", "03-26", "05-31", "06-18", "07-05", "09-06", "11-25", "12-24"},
    2028: {"01-17", "02-21", "04-14", "05-29", "06-19", "07-04", "09-04", "11-23", "12-25"},
}
CIERRES_13H = {
    date(2026, 11, 27), date(2026, 12, 24),
    date(2027, 11, 26),
    date(2028, 7, 3), date(2028, 11, 24),
}

META = {
    "GLD": {
        "instrument_type": "gold_etf_not_spot", "quote_currency": "USD",
        "venue_mic": "ARCX", "day_timezone": NY.key, "calendar_url": NYSE,
        "instrument_url": "https://www.spdrgoldshares.com/usa/gld/",
    },
    "BTC-USD": {
        "instrument_type": "bitcoin_usd_daily_series", "quote_currency": "USD",
        "venue_mic": None, "day_timezone": "UTC", "calendar_url": None,
        "instrument_url": "https://finance.yahoo.com/quote/BTC-USD/history/",
    },
}


def session_end(symbol, day):
    if symbol == "BTC-USD":
        return datetime.combine(day + timedelta(days=1), time(), UTC)
    if day.year not in FERIADOS or day.weekday() >= 5:
        return None
    if day.strftime("%m-%d") in FERIADOS[day.year]:
        return None
    end = time(13 if day in CIERRES_13H else 16)
    return datetime.combine(day, end, NY).astimezone(UTC)


def last_closed_day(symbol, as_of):
    zone = UTC if symbol == "BTC-USD" else NY
    day = as_of.astimezone(zone).date()
    if symbol == "GLD" and day.year not in FERIADOS:
        return None
    for _ in range(10):
        end = session_end(symbol, day)
        if end is not None and end <= as_of:
            return day
        day -= timedelta(days=1)
    return None


def independent_close(symbol, dates_to_prices, as_of):
    if as_of.utcoffset() is None:
        raise ValueError("Se necesita una hora de corte con zona")
    expected = last_closed_day(symbol, as_of)
    row = {
        **META[symbol], "provider": "Yahoo Finance via yfinance",
        "expected_day": expected.isoformat() if expected else None,
        "observed_day": None, "scheduled_end_utc": None, "close_usd": None,
        "daily_change_pct": None, "status": "calendar_unverified" if expected is None else "missing",
    }
    if expected is None:
        return row
    ends = {day: session_end(symbol, day) for day in dates_to_prices if day <= expected}
    available = [day for day, end in ends.items() if end is not None and end <= as_of]
    if not available:
        return row
    latest = max(available)
    price = dates_to_prices[latest]
    row.update({
        "observed_day": latest.isoformat(), "scheduled_end_utc": ends[latest].isoformat(),
        "close_usd": round(price, 4), "status": "expected_day_present" if latest == expected else "stale",
    })
    # El cambio diario sólo compara sesiones consecutivas de este instrumento.
    previous = last_closed_day(symbol, ends[latest] - timedelta(microseconds=1))
    if latest == expected and previous in dates_to_prices:
        row["daily_change_pct"] = round((price / dates_to_prices[previous] - 1) * 100, 3)
    return row
