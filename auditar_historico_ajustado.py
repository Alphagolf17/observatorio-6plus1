"""Compara fechas observadas y metadatos de los CSV ajustados, sin descargarlos."""
import argparse
import csv
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from calendario_radar import NYSE, session_end
from lab_price_basis import ADJUSTED

SYMBOLS = ("SPY", "QQQ", "SMH", "ASML", "AVGO")
NEW_YORK = ZoneInfo("America/New_York")
FIELDS = {"date", "symbol", "source", "price_basis", "retrieved_at_utc"}
EXPECTED_SOURCE = "Yahoo Finance via yfinance"


def leer_fechas(path, symbol):
    days = []
    stamp = None
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        headers = reader.fieldnames or ()
        if not FIELDS <= set(headers) or len(headers) != len(set(headers)):
            raise ValueError(f"{symbol}: cabecera de procedencia incompleta o duplicada")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{symbol}: fila incompleta o con columnas adicionales")
            if (row["symbol"] != symbol or row["source"] != EXPECTED_SOURCE
                    or row["price_basis"] != ADJUSTED):
                raise ValueError(f"{symbol}: símbolo, origen o base incoherentes, línea {reader.line_num}")
            day = date.fromisoformat(row["date"])
            captured = datetime.fromisoformat(row["retrieved_at_utc"])
            if (day.isoformat() != row["date"] or captured.utcoffset() != timedelta(0)
                    or day > captured.astimezone(NEW_YORK).date()
                    or (stamp is not None and stamp != captured)):
                raise ValueError(f"{symbol}: fecha o captura incoherente, línea {reader.line_num}")
            if days and day <= days[-1]:
                raise ValueError(f"{symbol}: fecha repetida o desordenada, línea {reader.line_num}")
            days.append(day)
            stamp = captured
    if not days:
        raise ValueError(f"{symbol}: histórico vacío")
    return days, stamp


NASDAQ = "https://www.nasdaq.com/market-activity/stock-market-holiday-schedule"


# Calendario común 2025 solo para auditoría retrospectiva. No ampliar
# calendario productivo ni extrapolar. Carter fue cierre extraordinario.
SOURCES_2025 = [
    "https://ir.theice.com/press/news-details/2024/NYSE-Group-Announces-2025-2026-and-2027-Holiday-and-Early-Closings-Calendar/default.aspx",
    "https://www.nasdaq.com/docs/2025/01/06/2025holidayandtradinghours.pdf",
    "https://ir.theice.com/press/news-details/2024/The-New-York-Stock-Exchange-Will-Close-Markets-on-January-9-to-Honor-the-Passing-of-Former-President-Jimmy-Carter-on-National-Day-of-Mourning/default.aspx",
    "https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2025-1",
]
HOLIDAYS_2025 = {"01-01", "01-09", "01-20", "02-17", "04-18", "05-26",
                 "06-19", "07-04", "09-01", "11-27", "12-25"}
EARLY_2025 = {"07-03", "11-28", "12-24"}


def end_2025(day):
    if day.year != 2025:
        raise ValueError("Calendario retrospectivo 2025 fuera de alcance")
    key = day.strftime("%m-%d")
    if day.weekday() >= 5 or key in HOLIDAYS_2025:
        return None
    return datetime.combine(day, time(13 if key in EARLY_2025 else 16),
                            NEW_YORK).astimezone(timezone.utc)


def comparar_calendario(universes, stamps, *, now, year):
    if year not in (2025, 2026):
        raise ValueError("Año no cotejado con fuentes oficiales")
    start, stop = date(year, 1, 1), date(year, 12, 31)
    cutoff = min(now, *stamps)
    scheduled = set()
    for i in range((stop - start).days + 1):
        day = start + timedelta(days=i)
        end = end_2025(day) if year == 2025 else session_end("GLD", day)
        if end is not None and end <= cutoff:
            scheduled.add(day)
    limit = min(stop, cutoff.astimezone(NEW_YORK).date())
    observed = {symbol: {day for day in days if start <= day <= limit}
                for symbol, days in universes.items()}
    missing = {symbol: scheduled - days for symbol, days in observed.items()}
    extra = {symbol: days - scheduled for symbol, days in observed.items()}
    return {
        "fuentes": SOURCES_2025 if year == 2025 else [NYSE, NASDAQ],
        "corte_utc": cutoff.isoformat(),
        "primera_sesion_esperada": min(scheduled).isoformat() if scheduled else None,
        "ultima_sesion_esperada": max(scheduled).isoformat() if scheduled else None,
        "sesiones_esperadas": len(scheduled),
        "faltan_en_todos": sorted(d.isoformat() for d in set.intersection(*missing.values())),
        "faltan_por_simbolo": {s: sorted(d.isoformat() for d in ds) for s, ds in missing.items()},
        "no_esperadas_por_simbolo": {s: sorted(d.isoformat() for d in ds) for s, ds in extra.items()},
        "coincide": bool(scheduled) and not any(missing.values()) and not any(extra.values()),
    }


def comparar_calendario_2026(universes, stamps, *, now):
    return comparar_calendario(universes, stamps, now=now, year=2026)


def auditar(path, *, calendario_2025=False, calendario_2026=False):
    universes = {}
    report = {}
    errors = {}
    stamps = []
    for symbol in SYMBOLS:
        try:
            days, stamp = leer_fechas(Path(path) / f"market_{symbol}_adjusted.csv", symbol)
        except (OSError, ValueError, csv.Error) as error:
            errors[symbol] = str(error)
            continue
        universes[symbol] = set(days)
        stamps.append(stamp)
        report[symbol] = {
            "filas": len(days),
            "desde": days[0].isoformat(),
            "hasta": days[-1].isoformat(),
            "capturado_utc": stamp.isoformat(),
            "fuente_declarada": EXPECTED_SOURCE,
            "base_declarada": ADJUSTED,
        }

    if "SPY" in universes:
        for symbol, days in universes.items():
            report[symbol]["fechas_spy_ausentes"] = sorted(d.isoformat() for d in universes["SPY"] - days)
            report[symbol]["fechas_no_presentes_en_spy"] = sorted(d.isoformat() for d in days - universes["SPY"])
    return {
        "procedencia_coherente": not errors,
        "fechas_observadas_coinciden": (
            all(days == universes["SPY"] for days in universes.values()) if not errors else None
        ),
        "alcance": "Coincidencia relativa a SPY; no valida festivos ni detecta un hueco común. "
                   "Captura no acredita disponibilidad histórica ni valida precios.",
        "simbolos": report,
        "errores": errors,
        **{f"calendario_{year}": None if errors else comparar_calendario(
            universes, stamps, now=datetime.now(timezone.utc), year=year)
           for year, enabled in ((2025, calendario_2025), (2026, calendario_2026))
           if enabled},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directorio", type=Path, default=Path("historico_inicial"))
    parser.add_argument("--calendario-2025", action="store_true", help="contrasta sesiones principales Arca/Nasdaq 2025")
    parser.add_argument("--calendario-2026", action="store_true", help="contrasta sesiones principales Arca/Nasdaq")
    args = parser.parse_args()
    result = auditar(args.directorio, calendario_2025=args.calendario_2025,
                     calendario_2026=args.calendario_2026)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    calendar_ok = all((result.get(f"calendario_{year}") or {}).get("coincide", False)
                      for year, enabled in ((2025, args.calendario_2025), (2026, args.calendario_2026))
                      if enabled)
    return int(not result["fechas_observadas_coinciden"] or not calendar_ok)


if __name__ == "__main__":
    raise SystemExit(main())
