"""Panel macro point-in-time del laboratorio; nunca usa la ingesta como publicación.

available_at es una fecha/hora probada o un límite superior conservador:
la fuente ya era pública para entonces. El motor no prueba por sí mismo
el contenido de una fuente ni remedia huecos en archivos de revisiones.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo


PROOFS = frozenset({"published_timestamp", "archive_vintage_date",
                    "contemporaneous_capture"})


def aware(stamp):
    if not isinstance(stamp, datetime) or stamp.utcoffset() is None:
        raise ValueError("Se necesita fecha y hora con zona")
    return stamp.astimezone(timezone.utc)


def availability_after_vintage_day(vintage_day, source_timezone):
    """No infiere la hora: usa medianoche siguiente en el reloj de la fuente.

    Solo es válido con evidencia de que la edición ya era pública en esa
    fecha local. No sirve para fechas de observación o descarga genéricas.
    """
    if type(vintage_day) is not date:
        raise ValueError("La fecha de vintage debe ser un día calendario")
    zone = ZoneInfo(source_timezone)
    next_day = vintage_day + timedelta(days=1)
    return datetime.combine(next_day, time(), zone).astimezone(timezone.utc)


@dataclass(frozen=True)
class Vintage:
    series: str
    observation_day: date
    value: float
    available_at: datetime
    retrieved_at: datetime
    evidence: str
    source_reference: str


class MacroPointInTime:
    """Reconstruye cada valor para una señal, manteniendo su procedencia."""

    def __init__(self, vintages):
        by_series = defaultdict(list)
        identities = set()
        for row in vintages:
            available, retrieved = aware(row.available_at), aware(row.retrieved_at)
            if (not row.series.strip() or type(row.observation_day) is not date
                or type(row.value) not in (int, float) or not isfinite(row.value)
                or row.evidence not in PROOFS or not row.source_reference.strip()
                or (available > retrieved and row.evidence != "archive_vintage_date")):
                raise ValueError("Vintage sin dato o evidencia de disponibilidad coherente")
            if row.evidence == "contemporaneous_capture" and available != retrieved:
                raise ValueError("Captura contemporánea no acredita una hora anterior")
            identity = (row.series, row.observation_day, available)
            if identity in identities:
                raise ValueError("Versiones ambiguas de la misma observación y hora")
            identities.add(identity)
            by_series[row.series].append((available, row))
        self._by_series = {k: tuple(sorted(v, key=lambda x: x[0]))
                           for k, v in by_series.items()}

    def snapshot(self, series, as_of):
        """Dict fecha observación → edición conocida; ausencias no se imputan."""
        cutoff = aware(as_of)
        found = {}
        for available, row in self._by_series.get(series, ()):
            if available > cutoff:
                break
            found[row.observation_day] = row
        return dict(sorted(found.items()))

    def latest(self, series, as_of):
        """Devuelve la observación más reciente, no la última revisión publicada."""
        snapshot = self.snapshot(series, as_of)
        return snapshot[max(snapshot)] if snapshot else None
