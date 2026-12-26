"""Planificador walk-forward expansivo; no ajusta modelos ni consume precios.

Cada índice representa una sesión ordenada del mismo calendario, no un día
natural. Los intervalos de etiqueta son inclusivos y terminan cuando el
resultado es observable (incluido cualquier retraso de publicación).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Fold:
    train: tuple[int, ...]
    validation: tuple[int, ...]
    embargoed: tuple[int, ...]
    purged: tuple[int, ...]
    validation_crossing_holdout: tuple[int, ...]


def walk_forward(label_known_at, *, first_validation, validation_size,
                 holdout_start, embargo=0, min_train=1):
    """Genera bloques de evaluación disjuntos antes de una reserva final.

    label_known_at[i]: primera sesión de disponibilidad del resultado de la
    señal en i; None para etiquetas sin observar. El entreno exige que el
    resultado sea observable *estrictamente antes* de la primera sesión de
    validación. El embargo prevalidación excluye las últimas N sesiones de
    señales de entrenamiento; no se usa un embargo posterior porque nunca
    se entrena con señales posteriores al bloque validado. Los resultados
    de validación tampoco pueden usar la reserva. Se admiten etiquetas de
    validación que maduran más tarde que su bloque: sus errores pueden estar
    correlacionados con los bloques siguientes. No se devuelven sus valores.
    """
    ends = tuple(label_known_at)
    controls = (first_validation, validation_size, holdout_start, embargo, min_train)
    if any(type(x) is not int for x in controls):
        raise ValueError("Los parámetros deben ser enteros de sesiones")
    if not (0 < first_validation < holdout_start < len(ends) and
            validation_size > 0 and embargo >= 0 and min_train > 0):
        raise ValueError("Bloques, reserva o embargo inválidos")
    if any(e is not None and (type(e) is not int or not i <= e < len(ends))
           for i, e in enumerate(ends)):
        raise ValueError("Disponibilidad de la etiqueta fuera del calendario")
    folds = []
    for start in range(first_validation, holdout_start, validation_size):
        cutoff = max(0, start - embargo)
        train = tuple(i for i in range(cutoff)
                      if ends[i] is not None and ends[i] < start)
        purged = tuple(i for i in range(cutoff)
                       if ends[i] is None or ends[i] >= start)
        block = range(start, min(start + validation_size, holdout_start))
        validation = tuple(i for i in block
                           if ends[i] is not None and ends[i] < holdout_start)
        crossing = tuple(i for i in block
                         if ends[i] is None or ends[i] >= holdout_start)
        if len(train) < min_train:
            raise ValueError(f"Entrenamiento insuficiente tras purga: bloque {start}")
        # Se conserva la cola vacía para no ocultar la reducción del muestreo.
        folds.append(Fold(train, validation, tuple(range(cutoff, start)),
                          purged, crossing))
    if not any(f.validation for f in folds):
        raise ValueError("No hay validación utilizable antes de la reserva")
    return tuple(folds)


@dataclass(frozen=True)
class OverlapAudit:
    labels: int
    overlap_components: int
    sessions_covered: int
    max_disjoint_intervals: int


def audit_validation_overlap(folds, label_known_at):
    """Audita todos los folds juntos sin leer precios o resultados.

    Una ventana inclusiva empieza en la señal y termina cuando es observable
    su etiqueta. Se cuentan componentes de solapamiento transitivo y el máximo
    número de ventanas disjuntas (avanzando por el final más temprano).
    Ningún conteo estima independencia estadística, tamaño muestral efectivo
    ni sustituye una evaluación con incertidumbre dependiente del tiempo.
    """
    ends = tuple(label_known_at)
    intervals = []
    used = set()
    for fold in folds:
        for i in fold.validation:
            if type(i) is not int or not 0 <= i < len(ends) or i in used:
                raise ValueError("Índice de validación inválido o duplicado")
            end = ends[i]
            if type(end) is not int or not i <= end < len(ends):
                raise ValueError("Intervalo de validación inválido")
            used.add(i)
            intervals.append((i, end))

    return audit_interval_overlap(intervals)


def audit_interval_overlap(intervals):
    """Solape estructural de intervalos inclusivos en una misma escala entera."""
    intervals = tuple(intervals)
    if any(type(start) is not int or type(end) is not int or start > end
           for start, end in intervals):
        raise ValueError("Intervalo inválido")
    components = covered = 0
    last = min((start for start, _ in intervals), default=0) - 1
    for start, end in sorted(intervals):
        if start > last:
            components += 1
            covered += end - start + 1
            last = end
        elif end > last:
            covered += end - last
            last = end

    count = 0
    last = min((start for start, _ in intervals), default=0) - 1
    for start, end in sorted(intervals, key=lambda span: (span[1], span[0])):
        if start > last:
            count += 1
            last = end
    return OverlapAudit(len(intervals), components, covered, count)
