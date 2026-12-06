"""Comprobación manual de NFCICREDIT como contexto semanal, no como HY OAS."""
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from urllib.parse import urlencode
from urllib.request import urlopen

from lab_alfred_csv import read_alfred_graph
from lab_macro_pit import MacroPointInTime, availability_after_vintage_day


SERIES = "NFCICREDIT"
ZONE = "America/Chicago"
SAMPLES = (
    (date(2016, 1, 8), date(2016, 1, 12), date(2016, 1, 13)),
    (date(2020, 3, 20), date(2020, 3, 24), date(2020, 3, 25)),
    (date(2022, 12, 23), date(2023, 1, 4), date(2023, 1, 5)),
)


def exact_observation(csv_file, *, day, vintage, retrieved, reference):
    """El gráfico puede ignorar el rango: filtrar siempre por observación exacta."""
    if type(day) is not date or day.weekday() != 4:
        raise ValueError("NFCICREDIT requiere una observación semanal de viernes")
    return [row for row in read_alfred_graph(
        csv_file, series=SERIES, vintage_day=vintage, retrieved_at=retrieved,
        source_reference=reference, source_timezone=ZONE) if row.observation_day == day]


def download(day, vintage):
    params = urlencode(dict(id=SERIES, cosd=day, coed=day, vintage_date=vintage))
    url = f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?{params}"
    with urlopen(url, timeout=15) as response:
        payload = response.read(500_001)
    if len(payload) > 500_000:
        raise ValueError("CSV ALFRED más grande de lo esperado")
    return exact_observation(StringIO(payload.decode("utf-8-sig"), newline=""),
                             day=day, vintage=vintage, retrieved=datetime.now(timezone.utc),
                             reference=url)


def confirm(sample, fetch=download):
    day, before, after = sample
    missing, present = fetch(day, before), fetch(day, after)
    if missing or len(present) != 1:
        raise ValueError(f"No se reproduce el par ausente/presente para {day}")
    panel = MacroPointInTime(present)
    boundary = availability_after_vintage_day(after, ZONE)
    if (day in panel.snapshot(SERIES, boundary - timedelta(microseconds=1)) or
            day not in panel.snapshot(SERIES, boundary)):
        raise ValueError(f"El límite de disponibilidad no se respeta para {day}")
    return day, before, after


if __name__ == "__main__":
    for sample in SAMPLES:
        day, before, after = confirm(sample)
        print(f"{day}: ausente en {before}, presente en {after}; corte PIT comprobado")
