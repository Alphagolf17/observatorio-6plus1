"""Comprobación de aceptación manual de PAYEMS histórico, sin clave ni escritura."""
import io
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import urlopen

from lab_alfred_csv import read_alfred_graph
from lab_macro_pit import MacroPointInTime, availability_after_vintage_day


CASES = (
    (date(2024, 2, 1), None),  # Antes de la estimación inicial.
    (date(2024, 2, 2), 353),   # BLS Employment Situation, USDL-24-0148.
    (date(2024, 3, 8), 229),   # USDL-24-0451.
    (date(2024, 4, 5), 256),   # USDL-24-0629.
)
ZONE = "America/Chicago"
DEC, JAN = date(2023, 12, 1), date(2024, 1, 1)


def download(vintage):
    params = urlencode(dict(id="PAYEMS", cosd=DEC, coed=JAN, vintage_date=vintage))
    url = f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?{params}"
    with urlopen(url, timeout=15) as response:
        payload = response.read(10_001)
    if len(payload) > 10_000:
        raise ValueError("CSV ALFRED más grande de lo esperado")
    return read_alfred_graph(io.StringIO(payload.decode("utf-8-sig"), newline=""),
                            series="PAYEMS", vintage_day=vintage,
                            retrieved_at=datetime.now(timezone.utc), source_reference=url,
                            source_timezone=ZONE)


def check_editions(panel):
    previous = None
    for vintage, expected in CASES:
        cutoff = availability_after_vintage_day(vintage, ZONE)

        def change(as_of):
            snap = panel.snapshot("PAYEMS", as_of)
            return snap[JAN].value - snap[DEC].value if DEC in snap and JAN in snap else None

        if change(cutoff - timedelta(microseconds=1)) != previous or change(cutoff) != expected:
            raise ValueError(f"No concuerda el cambio mensual archivado en {vintage}")
        previous = expected
        print(f"{vintage}: disponibilidad y revisión comprobadas")


if __name__ == "__main__":
    check_editions(MacroPointInTime(row for vintage, _ in CASES for row in download(vintage)))
