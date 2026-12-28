"""Comparaciones complementarias; no alteran el universo de rotación."""
from datetime import date, timedelta
from math import isfinite

import pandas as pd

from calendario_radar import FERIADOS, session_end

WINDOWS = (5, 20, 60)
ASIA_INSTRUMENTS = {
    "EWJ": {
        "mercado_expuesto": "Japón", "mic": "ARCX",
        "fuente": "https://www.ishares.com/us/products/239665/ishares-msci-japan-etf-ewj",
        "calendario": "https://www.nyse.com/trade/hours-calendars",
    },
    "INDA": {
        "mercado_expuesto": "India", "mic": "BATS",
        "fuente": "https://www.ishares.com/us/products/239659/ishares-msci-india-etf-inda",
        "calendario": "https://www.cboe.com/about/hours",
    },
}
ASIA_PAIRS = tuple((ticker, "SPY", "exposicion_renta_variable_" + meta["mercado_expuesto"])
                   for ticker, meta in ASIA_INSTRUMENTS.items())
ASIA_CONCEPT = "ETF en USD al cierre regular de EE. UU.; no son cierres locales ni flujos."
PAIRINGS = (
    ("RSP", "SPY", "participacion_equiponderada_proxy"),
    ("SOXX", "SPY", "fortaleza_relativa_semiconductores"),
    ("SOXX", "SMH", "divergencia_entre_etf_semiconductores"),
)
SECTOR_CONCEPT = "Fortaleza relativa de ETF sectoriales USD; no flujos de capital ni señal."
SECTOR_INSTRUMENTS = {
    "XLY": {"sector": "consumo discrecional", "slug": "consumer-discretionary"},
    "XLC": {"sector": "servicios de comunicación", "slug": "communication-services"},
    "XLB": {"sector": "materiales", "slug": "materials"},
    "XLRE": {"sector": "inmobiliario", "slug": "real-estate"},
}
for ticker, metadata in SECTOR_INSTRUMENTS.items():
    metadata.update(
        mic="ARCX", quote_currency="USD",
        fuente=f"https://www.ssga.com/us/en/intermediary/etfs/state-street-{metadata.pop('slug')}-select-sector-spdr-etf-{ticker.lower()}",
        calendario="https://www.nyse.com/trade/hours-calendars",
    )
SECTOR_PAIRS = tuple((ticker, "SPY", meta["sector"])
                     for ticker, meta in SECTOR_INSTRUMENTS.items())

INDUSTRY_CONCEPT = "Fortaleza relativa de ETF de industrias USD; no flujos de capital ni señal."
INDUSTRY_INSTRUMENTS = {
    "XSW": {"industria": "software y servicios", "slug": "software-services"},
    "XAR": {"industria": "aeroespacial y defensa", "slug": "aerospace-defense"},
    "KRE": {"industria": "banca regional", "slug": "regional-banking"},
    "XBI": {"industria": "biotecnología", "slug": "biotech"},
}
for ticker, metadata in INDUSTRY_INSTRUMENTS.items():
    metadata.update(
        mic="ARCX", quote_currency="USD",
        fuente=f"https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-{metadata.pop('slug')}-etf-{ticker.lower()}",
        calendario="https://www.nyse.com/trade/hours-calendars",
    )
INDUSTRY_PAIRS = tuple((ticker, "SPY", meta["industria"])
                       for ticker, meta in INDUSTRY_INSTRUMENTS.items())

SPLIT_SOXX = date(2026, 11, 5)
SOURCES = {
    "RSP": "https://www.invesco.com/us/en/financial-products/etfs/invesco-sp-500-equal-weight-etf.html",
    "SOXX": "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf-soxx",
    "SOXX_split": "https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm",
}


def required_sessions(reference, count, now, years=None):
    if now.utcoffset() is None:
        raise ValueError("Se necesita hora de corte con zona")
    expected = []
    day = reference
    while len(expected) < count:
        if day.year not in FERIADOS or (years is not None and day.year not in years):
            break
        end = session_end("SPY", day)
        if day == reference and (end is None or end > now):
            return []
        if end is not None:
            expected.append(day)
        day -= timedelta(days=1)
    return list(reversed(expected))


def checked_values(series, dates):
    if series is None or not series.index.is_unique:
        return None
    selected = pd.to_numeric(series.reindex(pd.DatetimeIndex(dates)), errors="coerce").to_numpy(dtype=float, na_value=float("nan"))
    if not all(isfinite(x) and x > 0 for x in selected):
        return None
    return selected.tolist()


def _build(histories, reference, now, pairings, sources, concept, years=None):
    expected = required_sessions(reference, max(WINDOWS)+1, now, years)
    out = {
        "reference_close_date": reference.isoformat(),
        "quote_currency": "USD",
        "price_basis": "Yahoo Finance via yfinance auto_adjust=True",
        "sources_instruments": sources,
        "concept": concept,
        "pairs": {},
    }
    for a, b, label in pairings:
        pair = {"meaning": label, "windows": {}}
        out["pairs"][a+"/"+b] = pair
        for n in WINDOWS:
            w = {"status": "calendar_or_close_unverified"}
            pair["windows"][str(n)] = w
            if len(expected) < n+1:
                continue
            dates = expected[-n-1:]
            w["start_date"], w["end_date"] = dates[0].isoformat(), dates[-1].isoformat()
            # SPY is also the consistency check on every pair's expected dates.
            tickers = (a,b) if b == "SPY" else (a,b,"SPY")
            values = {s: checked_values(histories.get(s), dates) for s in tickers}
            missing = [s for s,p in values.items() if p is None]
            if missing:
                w.update(status="missing_or_invalid_prices", missing_symbols=missing)
                continue
            if a == "SOXX" and dates[0] < SPLIT_SOXX <= dates[-1]:
                i = dates.index(SPLIT_SOXX)
                split_ratio = values[a][i]/values[a][i-1]
                # Detect mechanical breaks around this documented 3:1 split.
                # Not a test for all corporate actions or a correction of raw data.
                if not .55 <= split_ratio <= 1.8:
                    w["status"] = "soxx_split_review"
                    continue
            ra, rb = (100 * (values[s][-1]/values[s][0]-1) for s in (a,b))
            w.update(status="available", first_return_pct=round(ra,3),
                     second_return_pct=round(rb,3), difference_pp=round(ra-rb,3))
    return out


def build(histories, reference, now):
    return _build(histories, reference, now, PAIRINGS, SOURCES,
                  "rendimientos relativos; no amplitud por acción ni flujos de fondos")


def build_asia(histories, reference, now):
    # Calendarios de renta variable de NYSE Arca y Cboe BZX cotejados
    # para 2026–2027; no extrapolar el calendario de Cboe a otros años.
    out = _build(histories, reference, now, ASIA_PAIRS,
                 {s: m["fuente"] for s, m in ASIA_INSTRUMENTS.items()}, ASIA_CONCEPT, {2026, 2027})
    out["instruments"] = ASIA_INSTRUMENTS
    out["closing_timezone"] = "America/New_York"
    return out


def build_sectors(histories, reference, now):
    out = _build(histories, reference, now, SECTOR_PAIRS,
                 {s: m["fuente"] for s, m in SECTOR_INSTRUMENTS.items()}, SECTOR_CONCEPT)
    out["instruments"] = SECTOR_INSTRUMENTS
    out["closing_timezone"] = "America/New_York"
    return out


def build_industries(histories, reference, now):
    out = _build(histories, reference, now, INDUSTRY_PAIRS,
                 {s: m["fuente"] for s, m in INDUSTRY_INSTRUMENTS.items()}, INDUSTRY_CONCEPT)
    out["instruments"] = INDUSTRY_INSTRUMENTS
    out["closing_timezone"] = "America/New_York"
    return out


def _markdown(data, heading, note):
    lines = ["", "## " + heading, "",
             "| Comparación | 5 sesiones (pp) | 20 sesiones (pp) | 60 sesiones (pp) |",
             "|---|---:|---:|---:|"]
    for name,pair in data["pairs"].items():
        cells = [f"{w['difference_pp']:+.2f}" if w["status"] == "available" else "sin dato"
                 for w in pair["windows"].values()]
        lines.append("| " + " | ".join([name]+cells) + " |")
    lines.append(note)
    return lines


def markdown(data):
    return _markdown(data, "Participación y semiconductores (referencias complementarias)",
                     "RSP/SPY aproxima participación; no cuenta cuántas acciones suben. Ninguna comparación mide flujos.")


def markdown_asia(data):
    return _markdown(data, "Japón e India (referencias complementarias)", ASIA_CONCEPT)
