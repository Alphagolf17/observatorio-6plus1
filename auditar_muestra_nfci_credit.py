"""Cobertura de seis veranos para NFCICREDIT; exactamente dos consultas por año."""
from collections import Counter
from datetime import date, timedelta
from enum import Enum
from urllib.error import HTTPError

from verificar_nfci_credit import download


YEARS = (2016, 2017, 2018, 2019, 2021, 2022)


class Result(Enum):
    PRESENT = "observacion_presente"
    ABSENT = "respuesta_valida_sin_observacion"
    INACCESSIBLE = "edicion_no_accesible_en_esta_ruta"


def first_friday_june(year):
    day = date(year, 6, 1)
    return day + timedelta(days=(4 - day.weekday()) % 7)


def probe(day, vintage, fetch=download):
    try:
        rows = fetch(day, vintage)
    except HTTPError as exc:
        if exc.code in (404, 410):
            return Result.INACCESSIBLE
        raise
    if len(rows) > 1:
        raise ValueError("Observación ambigua")
    return Result.PRESENT if rows else Result.ABSENT


def sample(fetch=download):
    for year in YEARS:
        day = first_friday_june(year)
        tuesday = day + timedelta(days=4)
        wednesday = day + timedelta(days=5)
        yield day, tuesday, wednesday, probe(day, tuesday, fetch), probe(day, wednesday, fetch)


def main():
    pairs = list(sample())
    counts = Counter((before, after) for _, _, _, before, after in pairs)
    for day, tuesday, wednesday, before, after in pairs:
        print(f"{day}: {tuesday} {before.value}; {wednesday} {after.value}")
    print(f"Ventanas documentadas en la muestra: {counts[Result.ABSENT, Result.PRESENT]}/{len(YEARS)}")
    print("No acredita toda la ventana ni la publicación intradía.")


if __name__ == "__main__":
    main()
