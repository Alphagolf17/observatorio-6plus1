"""Auditoría de disponibilidad registrada FRED: solo lectura, no publica valores."""
import argparse
import csv
import json
from datetime import date
from decimal import InvalidOperation
from pathlib import Path

from guardar_historico import VINTAGE_FIELDS, latest_versions, load_rows, observation_value, utc_instant


def audit_availability(path, cutoff, expected_dates=()):
    """Cobertura de fechas declaradas por el llamante, no calendario de FRED.

    Conoce el archivo retrospectivamente, pero selecciona versiones a corte.
    Primera captura no equivale a publicación; ausencia nunca equivale a cero.
    """
    as_of = utc_instant(cutoff)
    cols, rows = load_rows(path)
    if tuple(cols) != VINTAGE_FIELDS:
        raise ValueError("Archivo de versiones FRED ausente o esquema incoherente")
    seen = {}
    first = {}
    all_days = set()
    for row in rows:
        if set(row) != set(VINTAGE_FIELDS) or any(v is None for v in row.values()):
            raise ValueError("Fila FRED de esquema incoherente")
        day = date.fromisoformat(row["date"]).isoformat()
        known = utc_instant(row["known_at_utc"])
        value = observation_value(row["value"])
        if day != row["date"] or day > known.date().isoformat():
            raise ValueError("Fecha FRED de observación incoherente")
        key = (day, known)
        if key in seen:
            if value != seen[key]:
                raise ValueError("Versiones FRED en conflicto")
            raise ValueError("Versión FRED duplicada")
        seen[key] = value
        all_days.add(day)
        first[day] = min(first.get(day, known), known)
    selected = latest_versions(rows, as_of)
    dates = tuple(expected_dates)
    if (any(date.fromisoformat(d).isoformat() != d for d in dates)
            or len(set(dates)) != len(dates)):
        raise ValueError("Fechas solicitadas inválidas o duplicadas")
    coverage = {}
    for day in dates:
        if day in selected:
            status = "captured_as_of"
        elif day in all_days:
            status = "first_capture_after_cutoff"
        else:
            status = "not_captured_in_archive"
        coverage[day] = {
            "status": status,
            "first_capture_utc": first[day].isoformat() if day in first else None,
            "selected_known_at_utc": selected[day][0].isoformat() if day in selected else None,
        }
    visible = sum(when <= as_of for (_, when) in seen)
    return {
        "as_of_utc": as_of.isoformat(), "archive_versions": len(rows),
        "archive_observation_dates": len(all_days),
        "captured_dates_as_of": len(selected),
        "dates_first_captured_later": len(all_days) - len(selected),
        "versions_recorded_as_of": visible,
        "versions_recorded_after_cutoff": len(rows) - visible,
        "earliest_recorded_capture_utc": min(first.values()).isoformat() if first else None,
        "requested_dates": coverage,
        "requested_count": len(dates),
        "requested_captured_count": sum(r["status"] == "captured_as_of" for r in coverage.values()),
        "limitations": "Cobertura de archivo conocido retrospectivamente; no fecha de publicación ni calendario esperado.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--as-of", required=True, help="Instante con zona ISO 8601")
    parser.add_argument("--expect", action="append", default=[], help="Fecha de observación explícita")
    args = parser.parse_args()
    try:
        report = audit_availability(args.file, args.as_of, args.expect)
    except (OSError, ValueError, TypeError, KeyError, InvalidOperation, csv.Error) as exc:
        parser.exit(1, f"Auditoría FRED no disponible: {exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
