"""Matriz descriptiva sobre cohorte explícita, sin entrenar ni generar señales."""
from datetime import date
from collections import Counter

from lab_walk_forward import audit_interval_overlap
from lab_price_basis import validate_price_series

ORDERS = {"recovery_then_adverse", "adverse_then_recovery", "recovery_only",
          "adverse_only", "neither"}
POSITIVE = {"recovery_then_adverse", "recovery_only"}
OBJECTIVES = {"recovery_before_adverse_at_closes": POSITIVE,
              "adverse_before_recovery_at_closes": {"adverse_then_recovery", "adverse_only"}}


def audit_detector(universe, cohort, signals, labels, *, horizon, recovery_pct,
                   adverse_pct, price_basis, holdout_start,
                   objective="recovery_before_adverse_at_closes"):
    """Objetivo explícito: recuperación o deterioro primero a cierres.

    Cohorte = fechas previstas, signal bool o None, labels de trajectory_label.
    Un ausente no equivale a false. Referencia nunca alerta y prevalencia
    condicionadas a la intersección válida, no a toda la cohorte.
    Solape de fechas de señal a maduración, NO disponibilidad/independencia.
    """
    from math import isfinite
    if objective not in OBJECTIVES:
        raise ValueError("Objetivo desconocido")
    basis = validate_price_series([price_basis])
    if (not isinstance(universe, str) or not universe.strip()
            or type(horizon) is not int or horizon <= 0
            or type(holdout_start) is not date
            or any(type(x) not in (int, float) or not isfinite(x) or x <= 0
                   for x in (recovery_pct, adverse_pct)) or adverse_pct >= 100):
        raise ValueError("Protocolo de auditoría inválido")
    days = tuple(cohort)
    if (any(type(day) is not date or day >= holdout_start for day in days)
            or len(set(days)) != len(days)
            or (set(signals) | set(labels)) - set(days)):
        raise ValueError("Cohorte incoherente o en reserva")
    matrix = Counter()
    missing = Counter()
    intervals = []
    for day in days:
        signal = signals.get(day)
        label = labels.get(day)
        if signal is not None and type(signal) is not bool:
            raise ValueError("La decisión debe ser bool o ausente")
        complete = False
        if label is not None:
            if (label["signal_day"] != day.isoformat()
                    or label["horizon_closes"] != horizon
                    or label["recovery_pct"] != recovery_pct
                    or label["adverse_pct"] != adverse_pct
                    or label["price_basis"] != basis):
                raise ValueError("Etiqueta de otro protocolo")
            if label["status"] == "complete_descriptive":
                end = date.fromisoformat(label["matures_on"])
                if not day < end < holdout_start or label["touch_order"] not in ORDERS:
                    raise ValueError("Etiqueta completa incoherente o en reserva")
                complete = True
            elif label["status"] != "unavailable":
                raise ValueError("Estado de etiqueta desconocido")
        if signal is None or not complete:
            missing["both" if signal is None and not complete else
                    "signal" if signal is None else "label"] += 1
            continue
        outcome = label["touch_order"] in OBJECTIVES[objective]
        matrix[("true" if signal == outcome else "false") +
               ("_positive" if signal else "_negative")] += 1
        intervals.append((day.toordinal(), end.toordinal()))
    tp, fp, tn, fn = (matrix[k] for k in ("true_positive", "false_positive",
                                          "true_negative", "false_negative"))
    valid = tp + fp + tn + fn
    overlap = audit_interval_overlap(intervals)
    return {
        "universe": universe, "horizon_closes": horizon, "price_basis": basis,
        "recovery_pct": recovery_pct, "adverse_pct": adverse_pct,
        "objective": objective,
        "cohort_count": len(days), "valid_count": valid,
        "excluded": {key: missing[key] for key in ("signal", "label", "both")},
        "matrix": {"true_positive": tp, "false_positive": fp,
                   "true_negative": tn, "false_negative": fn},
        "prevalence_pct": round(100 * (tp + fn) / valid, 4) if valid else None,
        "never_alert_reference": {"true_positive": 0, "false_positive": 0,
                                  "true_negative": tn + fp, "false_negative": fn + tp},
        "window_overlap": {"components": overlap.overlap_components,
                           "max_disjoint": overlap.max_disjoint_intervals},
    }
