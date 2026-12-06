"""Cobertura PIT de una ventana: el calendario esperado es un insumo independiente."""
from dataclasses import dataclass
from datetime import date, datetime

from lab_macro_pit import aware


@dataclass(frozen=True)
class ExpectedObservation:
    observation_day: date
    decision_at: datetime


@dataclass(frozen=True)
class Coverage:
    expected: int
    matched: int
    missing: tuple[ExpectedObservation, ...]

    @property
    def eligible(self):
        return self.expected > 0 and self.matched == self.expected


def require_pit_coverage(panel, series, manifest):
    """Audita todas las observaciones exigidas, sin sustituir por el último valor.

    manifest debe predeclararse desde el calendario oficial/frecuencia de la
    fuente y el reloj de las señales, nunca derivarse de los datos descargados.
    La política es estricta; una tolerancia exige un protocolo distinto.
    """
    required = tuple(manifest)
    if not required or not series.strip():
        raise ValueError("Se requiere serie y calendario esperado no vacío")
    previous = None
    missing = []
    for req in required:
        cutoff = aware(req.decision_at)
        if type(req.observation_day) is not date:
            raise ValueError("Fecha de observación inválida")
        if previous is not None and (cutoff <= previous[0] or req.observation_day < previous[1]):
            raise ValueError("El calendario esperado debe estar ordenado y sin cortes duplicados")
        previous = (cutoff, req.observation_day)
        if req.observation_day not in panel.snapshot(series, cutoff):
            missing.append(req)
    return Coverage(len(required), len(required) - len(missing), tuple(missing))
