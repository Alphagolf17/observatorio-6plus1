"""Intervalo exploratorio para una diferencia media pareada por sesión."""
from dataclasses import dataclass
from math import floor, fsum, isfinite
from random import Random


@dataclass(frozen=True)
class PairedInterval:
    estimate: float
    lower: float
    upper: float
    n: int
    block_size: int
    confidence: float
    repetitions: int
    seed: int


def paired_mean_interval(rows, *, block_size, confidence=0.95,
                         repetitions=2000, seed=0):
    """Bootstrap móvil no circular, con reemplazo, de candidato menos referencia.

    Cada fila contiene (índice de sesión en calendario común, valor candidato,
    valor de referencia). Exige sesiones consecutivas ya emparejadas y una
    métrica aditiva. El signo favorable depende de la métrica. No cruza huecos
    ni certifica una hipótesis; no usar para Sharpe ni retornos compuestos.
    """
    if type(block_size) is not int or block_size < 2:
        raise ValueError("block_size debe ser un entero >= 2")
    if type(repetitions) is not int or repetitions < 200:
        raise ValueError("repetitions debe ser un entero >= 200")
    if type(seed) is not int:
        raise ValueError("seed debe ser un entero")
    if type(confidence) not in (int, float) or not 0 < confidence < 1:
        raise ValueError("confidence debe estar entre 0 y 1")

    deltas = []
    previous = None
    for session, candidate, reference in rows:
        if (type(session) is not int or session < 0
                or previous is not None and session != previous + 1):
            raise ValueError("se requieren índices de sesión consecutivos y únicos")
        if any(type(x) not in (int, float) or not isfinite(x)
               for x in (candidate, reference)):
            raise ValueError("se requieren valores pareados y finitos")
        difference = candidate - reference
        if not isfinite(difference):
            raise ValueError("diferencia pareada no finita")
        deltas.append(difference)
        previous = session

    n = len(deltas)
    if n < 4 * block_size:
        raise ValueError("se requieren al menos cuatro longitudes de bloque")

    rng = Random(seed)
    full_blocks, remainder = divmod(n, block_size)
    # Sumar antes de remuestrear evita reconstruir toda la serie por réplica.
    starts = n - block_size + 1
    full = [fsum(deltas[i:i + block_size]) for i in range(starts)]
    part = [fsum(deltas[i:i + remainder]) for i in range(starts)] if remainder else ()
    draws = []
    for _ in range(repetitions):
        sampled = [full[rng.randrange(starts)] for _ in range(full_blocks)]
        if remainder:
            sampled.append(part[rng.randrange(starts)])
        draws.append(fsum(sampled) / n)
    draws.sort()

    def quantile(p):
        index = p * (repetitions - 1)
        low = floor(index)
        fraction = index - low
        return draws[low] if not fraction else (
            (1 - fraction) * draws[low] + fraction * draws[low + 1]
        )

    tail = (1 - confidence) / 2
    return PairedInterval(fsum(deltas) / n, quantile(tail), quantile(1 - tail),
                          n, block_size, confidence, repetitions, seed)
