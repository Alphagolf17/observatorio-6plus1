"""Adaptador CSV ALFRED; sin consultas, credenciales ni señales."""
import csv
from datetime import date

from lab_macro_pit import Vintage, availability_after_vintage_day


def read_alfred_graph(source, *, series, vintage_day, retrieved_at,
                      source_reference, source_timezone="America/Chicago"):
    """Valida edición explícita en cabecera, no fecha pedida sin confirmar.

    La API gráfica identifica por día y puede devolver una edición previa
    al día solicitado; no se atribuye al dato una hora intradía. Si la
    fuente devuelve la edición efectiva bajo otra cabecera se rechaza.
    Únicamente para series con derechos y procedencia verificados aparte.
    """
    if type(vintage_day) is not date:
        raise ValueError("Se requiere fecha explícita de edición")
    available = availability_after_vintage_day(vintage_day, source_timezone)
    column = f"{series}_{vintage_day:%Y%m%d}"
    reader = csv.DictReader(source)
    if reader.fieldnames != ["observation_date", column]:
        raise ValueError("CSV no acredita el vintage ALFRED solicitado")
    records, seen = [], set()
    for row in reader:
        if None in row or not isinstance(row[column], str):
            raise ValueError("Fila CSV ALFRED inválida")
        observed = date.fromisoformat(row["observation_date"])
        if observed in seen:
            raise ValueError("Fecha de observación duplicada")
        seen.add(observed)
        value = row[column].strip()
        if value in ("", "."):
            continue
        records.append(Vintage(series, observed, float(value), available,
                               retrieved_at, "archive_vintage_date",
                               source_reference))
    return records
