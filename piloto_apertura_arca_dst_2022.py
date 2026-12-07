"""Piloto temporal Arca: cruces de horario de Nueva York en 2022."""
import argparse
import csv
from datetime import date, datetime, time, timezone
from math import isfinite
from zoneinfo import ZoneInfo

from lab_execution import ExecutionPrice, simulated_next_open


ET = ZoneInfo("America/New_York")
CASES = (
    (date(2022, 3, 11), date(2022, 3, 14), "2022-03-11T21:00:00+00:00", "2022-03-14T13:30:00+00:00"),
    (date(2022, 11, 4), date(2022, 11, 7), "2022-11-04T20:00:00+00:00", "2022-11-07T14:30:00+00:00"),
)
DATES = {day for close, opening, *_ in CASES for day in (close, opening)}


def read_bars(source):
    reader = csv.DictReader(source)
    if not {"date", "open", "close", "symbol", "price_basis"} <= set(reader.fieldnames or ()):
        raise ValueError("CSV sin columnas documentadas")
    bars = {}
    for row in reader:
        day = date.fromisoformat(row["date"])
        if day > max(DATES):
            break
        if day not in DATES:
            continue
        if day in bars or (bars and day <= next(reversed(bars))):
            raise ValueError("Sesiones piloto desordenadas o duplicadas")
        if row["symbol"] != "SPY" or row["price_basis"] != "dividend_and_split_adjusted":
            raise ValueError("Instrumento o base de precios no comparable")
        op, cl = (float(row[col]) for col in ("open", "close"))
        if any(not isfinite(price) or price <= 0 for price in (op, cl)):
            raise ValueError("Precio de barra no válido")
        bars[day] = op, cl
    return bars


def check(source, zone=ET):
    bars = read_bars(source)
    result = []
    for friday, monday, expected_c, expected_o in CASES:
        close = datetime.combine(friday, time(16), zone)
        opening = datetime.combine(monday, time(9, 30), zone)
        actual = tuple(stamp.astimezone(timezone.utc).isoformat() for stamp in (close, opening))
        if actual != (expected_c, expected_o):
            raise ValueError("La agenda no reproduce el cambio horario esperado")
        if friday not in bars:
            raise ValueError(f"No se acredita barra de cierre para {friday}")
        # El CSV no acredita un timestamp de publicación. Para comprobar solo
        # el contrato, se modela el precio observable al inicio de su sesión.
        quotes = [ExecutionPrice(opening, opening, bars[monday][0])] if monday in bars else []
        simulated_next_open(close, (opening,), quotes, side="buy")
        result.append((close, opening))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=argparse.FileType("r", encoding="utf-8-sig"))
    args = parser.parse_args()
    for close, opening in check(args.csv):
        utc_close, utc_open = (stamp.astimezone(timezone.utc) for stamp in (close, opening))
        print(f"{close.isoformat()} -> {opening.isoformat()} ({utc_close.isoformat()} -> {utc_open.isoformat()})")
    print("Cobertura solo de cuatro barras; no se acredita ejecución o publicación nominal.")


if __name__ == "__main__":
    main()
