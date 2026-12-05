"""PILOTO-SPY-DIRECCION-001, comparación exploratoria, sin ajuste."""
import argparse
import csv
from datetime import date
import hashlib
import io
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

from lab_walk_forward import walk_forward


FIELDS = {"date", "open", "close", "symbol", "price_basis"}
START = date(2020, 1, 1)
RESERVE = date(2024, 1, 1)
PRICE_BASIS = "dividend_and_split_adjusted"
WINDOW = 20


def parse_pre_reserve(source):
    rows = []
    reader = csv.DictReader(source)
    if not FIELDS <= set(reader.fieldnames or ()):
        raise ValueError("CSV sin columnas documentadas")
    for row in reader:
        day = date.fromisoformat(row["date"])
        if day >= RESERVE:
            return rows  # No interpretar precios ni metadatos de la reserva.
        if rows and rows[-1][0] >= day:
            raise ValueError("Sesiones duplicadas o no cronológicas")
        if row["symbol"] != "SPY" or row["price_basis"] != PRICE_BASIS:
            raise ValueError("Instrumento o base de precios incompatible")
        op, cl = float(row["open"]), float(row["close"])
        if not (isfinite(op) and isfinite(cl) and min(op, cl) > 0):
            raise ValueError("Precio no positivo o no finito")
        rows.append((day, op, cl))
    raise ValueError("El CSV no acredita dónde comienza la reserva")


def rule_at(rows, index):
    if index < WINDOW - 1:
        raise ValueError("Falta calentamiento para la media de 20 cierres")
    closes = [row[2] for row in rows[index - WINDOW + 1:index + 1]]
    return closes[-1] >= fmean(closes)


def paired_metrics(pairs):
    n = len(pairs)
    if not n:
        raise ValueError("Validación sin casos puntuables")
    metrics = {"n": n, "both_correct": 0, "rule_only_correct": 0,
               "baseline_only_correct": 0, "neither_correct": 0}
    by_class = {"no_negativo": [0, 0, 0], "negativo": [0, 0, 0]}
    for truth, rule in pairs:
        rc, bc = (rule == truth), truth
        k = ("both_correct" if bc else "rule_only_correct") if rc else (
            "baseline_only_correct" if bc else "neither_correct")
        metrics[k] += 1
        counts = by_class["no_negativo" if truth else "negativo"]
        counts[0] += 1
        counts[1] += rc
        counts[2] += bc
    for name in ("rule", "baseline"):
        metrics[name + "_correct"] = metrics["both_correct"] + metrics[name + "_only_correct"]
        metrics[name + "_accuracy"] = metrics[name + "_correct"] / n
        i = 1 if name == "rule" else 2
        accuracy = [v[i] / v[0] if v[0] else None for v in by_class.values()]
        metrics[name + "_accuracy_by_class"] = dict(zip(by_class, accuracy))
        metrics[name + "_balanced_accuracy"] = fmean(accuracy) if None not in accuracy else None
    metrics["n_by_class"] = {k: v[0] for k, v in by_class.items()}
    metrics["accuracy_rule_minus_baseline"] = (metrics["rule_correct"] - metrics["baseline_correct"]) / n
    return metrics


def evaluate(source):
    rows = parse_pre_reserve(source)
    n = len(rows)
    first = next((i for i, row in enumerate(rows) if row[0] >= START), -1)
    # Índice n: primer día reservado. No se conserva su precio ni se añade
    # a rows. La etiqueta de la última señal no se leerá nunca.
    known = [i + 1 if i >= WINDOW - 1 else None for i in range(n)] + [None]
    folds = walk_forward(known, first_validation=first, validation_size=126,
                         holdout_start=n, embargo=5, min_train=250)
    pairs, audit = [], []
    for fold in folds:
        for i in fold.validation:
            _, op, close = rows[i + 1]
            pairs.append((close >= op, rule_at(rows, i)))
        if fold.validation:
            audit.append({"first_signal": rows[fold.validation[0]][0].isoformat(),
                          "last_signal": rows[fold.validation[-1]][0].isoformat(),
                          "n": len(fold.validation)})
    return {"protocol": "PILOTO-SPY-DIRECCION-001", "validation": paired_metrics(pairs),
            "folds": audit, "reserve_scored": False,
            "crossing_reserve_not_scored": sum(len(f.validation_crossing_holdout) for f in folds)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    data = args.csv.read_bytes()
    result = evaluate(io.StringIO(data.decode("utf-8-sig"), newline=""))
    result["input_sha256"] = hashlib.sha256(data).hexdigest()
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
