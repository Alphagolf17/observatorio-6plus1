"""Compara fechas observadas y metadatos de los CSV ajustados, sin descargarlos."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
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


def comparar_calendario_2026(universes, stamps, *, now):
    # La sesión principal de Arca (contrato GLD) y la de Nasdaq coinciden
    # en festivos y cierres previstos para 2026; no extrapolar el cotejo.
    start, stop = date(2026, 1, 1), date(2026, 12, 31)
    cutoff = min(now, *stamps)
    scheduled = set()
    for i in range((stop - start).days + 1):
        day = start + timedelta(days=i)
        end = session_end("GLD", day)
        if end is not None and end <= cutoff:
            scheduled.add(day)
    limit = min(stop, cutoff.astimezone(NEW_YORK).date())
    observed = {symbol: {day for day in days if start <= day <= limit}
                for symbol, days in universes.items()}
    missing = {symbol: scheduled - days for symbol, days in observed.items()}
    extra = {symbol: days - scheduled for symbol, days in observed.items()}
    return {
        "fuentes": [NYSE, NASDAQ],
        "corte_utc": cutoff.isoformat(),
        "primera_sesion_esperada": min(scheduled).isoformat() if scheduled else None,
        "ultima_sesion_esperada": max(scheduled).isoformat() if scheduled else None,
        "sesiones_esperadas": len(scheduled),
        "faltan_en_todos": sorted(d.isoformat() for d in set.intersection(*missing.values())),
        "faltan_por_simbolo": {s: sorted(d.isoformat() for d in ds) for s, ds in missing.items()},
        "no_esperadas_por_simbolo": {s: sorted(d.isoformat() for d in ds) for s, ds in extra.items()},
        "coincide": bool(scheduled) and not any(missing.values()) and not any(extra.values()),
    }


def auditar(path, *, calendario_2026=False):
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
        **({"calendario_2026": None if errors else comparar_calendario_2026(
            universes, stamps, now=datetime.now(timezone.utc))}
           if calendario_2026 else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directorio", type=Path, default=Path("historico_inicial"))
    parser.add_argument("--calendario-2026", action="store_true", help="contrasta sesiones principales Arca/Nasdaq")
    args = parser.parse_args()
    result = auditar(args.directorio, calendario_2026=args.calendario_2026)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    calendar_ok = (result.get("calendario_2026") or {}).get("coincide", False)
    return int(not result["fechas_observadas_coinciden"] or (args.calendario_2026 and not calendar_ok))


if __name__ == "__main__":
    raise SystemExit(main())
