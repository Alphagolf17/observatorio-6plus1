"""Comparaciones complementarias; no alteran el universo de rotación."""
from datetime import date, timedelta
from math import isfinite

import pandas as pd

from calendario_radar import FERIADOS, session_end

WINDOWS = (5, 20, 60)
PAIRINGS = (
    ("RSP", "SPY", "participacion_equiponderada_proxy"),
    ("SOXX", "SPY", "fortaleza_relativa_semiconductores"),
    ("SOXX", "SMH", "divergencia_entre_etf_semiconductores"),
)
SPLIT_SOXX = date(2026, 11, 5)
SOURCES = {
    "RSP": "https://www.invesco.com/us/en/financial-products/etfs/invesco-sp-500-equal-weight-etf.html",
    "SOXX": "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf-soxx",
    "SOXX_split": "https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm",
}


def required_sessions(reference, count, now):
    if now.utcoffset() is None:
        raise ValueError("Se necesita hora de corte con zona")
    expected = []
    day = reference
    while len(expected) < count:
        if day.year not in FERIADOS:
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


def build(histories, reference, now):
    expected = required_sessions(reference, max(WINDOWS)+1, now)
    out = {
        "reference_close_date": reference.isoformat(),
        "quote_currency": "USD",
        "price_basis": "Yahoo Finance via yfinance auto_adjust=True",
        "sources_instruments": SOURCES,
        "concept": "rendimientos relativos; no amplitud por acción ni flujos de fondos",
        "pairs": {},
    }
    for a, b, label in PAIRINGS:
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


def markdown(data):
    lines = ["", "## Participación y semiconductores (referencias complementarias)", "",
             "| Comparación | 5 sesiones (pp) | 20 sesiones (pp) | 60 sesiones (pp) |",
             "|---|---:|---:|---:|"]
    for name,pair in data["pairs"].items():
        cells = [f"{w['difference_pp']:+.2f}" if w["status"] == "available" else "sin dato"
                 for w in pair["windows"].values()]
        lines.append("| " + " | ".join([name]+cells) + " |")
    lines.append("RSP/SPY aproxima participación; no cuenta cuántas acciones suben. Ninguna comparación mide flujos.")
    return lines
