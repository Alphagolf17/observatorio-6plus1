"""Piloto NYSE Arca, noviembre de 2022; no es backtest ni calendario general."""
import argparse
import csv
from datetime import date, datetime, time
from math import isfinite
import sys
from zoneinfo import ZoneInfo

from lab_execution import ExecutionPrice, simulated_next_open


NY = ZoneInfo("America/New_York")
WED = date(2022, 11, 23)
FRI = date(2022, 11, 25)
MON = date(2022, 11, 28)
OPEN = {day: datetime.combine(day, time(9, 30), NY) for day in (FRI, MON)}
CLOSE = {WED: datetime.combine(WED, time(16), NY),
         FRI: datetime.combine(FRI, time(13), NY)}


def read_openings(source):
    """Solo acepta las barras SPY ajustadas de la ventana piloto."""
    reader = csv.DictReader(source)
    if not {"date", "symbol", "price_basis", "open"} <= set(reader.fieldnames or ()):
        raise ValueError("CSV sin base de precio y apertura identificadas")
    prices, previous = {}, None
    for row in reader:
        day = date.fromisoformat(row["date"])
        if day > MON:
            break
        if day < WED:
            continue
        if previous is not None and day <= previous:
            raise ValueError("Fechas de barra desordenadas o duplicadas")
        previous = day
        if day not in (WED, FRI, MON):
            raise ValueError("Barra fuera de las sesiones oficiales de esta muestra")
        if row["symbol"] != "SPY" or row["price_basis"] != "dividend_and_split_adjusted":
            raise ValueError("Instrumento o base de precios no comparable")
        if day in OPEN:
            price = float(row["open"])
            if not (isfinite(price) and price > 0):
                raise ValueError("Apertura no válida")
            prices[day] = price
    return prices


def check(source):
    prices = read_openings(source)
    # El CSV diario no acredita el instante real de publicación ni ejecución.
    # En este fixture, el precio de apertura se vuelve observable en el evento.
    events = [ExecutionPrice(OPEN[d], OPEN[d], price) for d, price in prices.items()]
    checks = []
    for signal, expected in ((WED, FRI), (FRI, MON)):
        fill = simulated_next_open(CLOSE[signal], OPEN.values(), events, side="buy")
        if fill != prices[expected]:
            raise ValueError(f"No se tomó la primera apertura esperada para {signal}")
        checks.append((CLOSE[signal], OPEN[expected]))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=argparse.FileType("r", encoding="utf-8-sig"))
    args = parser.parse_args()
    for signal, opening in check(args.csv):
        print(f"{signal.isoformat()} -> {opening.isoformat()}")
    print("Solo orden temporal; sin rentabilidad ni precio de ejecución verificado.")


if __name__ == "__main__":
    main()
