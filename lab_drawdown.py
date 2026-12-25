"""Métricas de caída de una curva de capital comparable, sin flujos externos."""
from math import isfinite


def drawdown_summary(equity, *, unrounded=False):
    """Una marca inicial positiva y cierres posteriores en orden.

    unrounded=True conserva precisión sin redondear porcentajes.

    Un episodio empieza por debajo del último máximo y termina al recuperarlo
    o superarlo (igualdad incluida). Duración bajo máximo: número de cierres
    observados consecutivos inferiores al máximo. Recuperación completada:
    intervalos desde el último máximo hasta el cierre que lo recupera.
    Una caída abierta se informa aparte; no se le imputa fecha de recuperación.
    No certifica continuidad de sesiones ni estima mínimos intradía. Para
    cuentas con flujos externos se necesita primero un índice sin flujos.
    """
    values = tuple(equity)
    if (not values or any(type(v) not in (int, float) or not isfinite(v) or v < 0
                          for v in values) or values[0] <= 0):
        raise ValueError("Curva no finita, negativa o sin capital inicial positivo")
    peak, peak_index, worst = values[0], 0, 0.0
    underwater = longest = completed = 0
    longest_recovery = None
    for i, value in enumerate(values[1:], 1):
        if value >= peak:
            if underwater:
                duration = i - peak_index
                longest_recovery = (duration if longest_recovery is None
                                    else max(longest_recovery, duration))
                completed += 1
            peak, peak_index, underwater = value, i, 0
        else:
            underwater += 1
            longest = max(longest, underwater)
            worst = min(worst, value / peak - 1)
    def pct(value):
        return value * 100 if unrounded else round(value * 100, 4)

    return {
        "max_drawdown_pct": pct(worst),
        "current_drawdown_pct": pct(values[-1] / peak - 1),
        "longest_underwater_observed_closes": longest,
        "current_underwater_observed_closes": underwater,
        "completed_drawdowns": completed,
        "longest_completed_recovery_intervals": longest_recovery,
    }
