"""Etiquetas descriptivas posteriores a una señal al cierre; no genera señales."""
from datetime import date
from math import isfinite

from lab_price_basis import validate_price_series


def trajectory_label(signal_day, verified_sessions, bars, *, horizon, holdout_start,
                     recovery_pct, adverse_pct, price_basis):
    """Calendario independiente, completo en la ventana, acreditado por llamante.

    bars: mapping día -> (open, close) de un único instrumento/base declarados.
    Entrada teórica al open siguiente; H cierres incluyendo día de entrada.
    Excursiones contra entrada, incluyendo cero; no usa extremos intradía.
    Maduración = último cierre requerido, no acredita publicación o disponibilidad.
    No es una ejecución nominal validada ni una señal de entrada.
    """
    basis = validate_price_series([price_basis])
    if (type(signal_day) is not date or type(holdout_start) is not date
            or type(horizon) is not int or horizon < 1
            or any(type(x) not in (int, float) or not isfinite(x) or x <= 0
                   for x in (recovery_pct, adverse_pct)) or adverse_pct >= 100):
        raise ValueError("Protocolo de etiqueta inválido")
    out = {"signal_day": signal_day.isoformat(), "horizon_closes": horizon,
           "price_basis": basis, "recovery_pct": recovery_pct, "adverse_pct": adverse_pct,
           "status": "unavailable", "available_at": None}
    def absent(reason):
        return {**out, "reason": reason}
    if verified_sessions is None:
        return absent("calendar_unverified")
    sessions = tuple(verified_sessions)
    if (any(type(d) is not date for d in sessions)
            or any(a >= b for a, b in zip(sessions, sessions[1:]))):
        raise ValueError("Calendario desordenado o duplicado")
    if signal_day >= holdout_start:
        return absent("holdout")
    if signal_day not in sessions:
        return absent("signal_session_unverified")
    idx = sessions.index(signal_day)
    window = sessions[idx + 1:idx + 1 + horizon]
    if any(d >= holdout_start for d in window):
        return absent("holdout")
    if len(window) != horizon:
        return absent("calendar_window_incomplete")
    # La reserva se comprueba antes de consultar cualquier precio.
    if any(d not in bars for d in window):
        return absent("price_window_incomplete")
    try:
        entry = bars[window[0]][0]
        closes = [bars[d][1] for d in window]
    except (IndexError, TypeError, KeyError):
        return absent("invalid_price")
    if any(type(x) not in (int, float) or not isfinite(x) or x <= 0
           for x in (entry, *closes)):
        return absent("invalid_price")
    ratios = [p / entry for p in closes]
    up = next((d for d, r in zip(window, ratios) if r >= 1 + recovery_pct / 100), None)
    down = next((d for d, r in zip(window, ratios) if r <= 1 - adverse_pct / 100), None)
    if up is not None and down is not None:
        order = "recovery_then_adverse" if up < down else "adverse_then_recovery"
    elif up is not None:
        order = "recovery_only"
    elif down is not None:
        order = "adverse_only"
    else:
        order = "neither"
    returns = [(r - 1) * 100 for r in ratios]
    return {**out, "status": "complete_descriptive",
            "entry_day": window[0].isoformat(), "matures_on": window[-1].isoformat(),
            "final_return_pct": round(returns[-1], 6),
            "adverse_excursion_pct": round(min(0, *returns), 6),
            "favorable_excursion_pct": round(max(0, *returns), 6),
            "first_recovery_close": up.isoformat() if up else None,
            "first_adverse_close": down.isoformat() if down else None,
            "touch_order": order}
