"""Verifica el vínculo prospectivo sin ejecutar ni reescribir el registro."""
import argparse
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

from registro_senales import HORIZONS


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"clave JSON duplicada: {key}")
        result[key] = value
    return result


def _object(raw):
    value = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(value, dict):
        raise ValueError("se esperaba un objeto JSON")
    return value


def _date(value):
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("fecha no canónica")
    return day


def _utc(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.utcoffset() != timezone.utc.utcoffset(stamp):
        raise ValueError("sello sin hora UTC explícita")
    return stamp


def _read_directory(path):
    photos, outcomes, errors = {}, {}, []
    for file in sorted(path.glob("senal_????-??-??.json")):
        try:
            raw = file.read_bytes()
            row = _object(raw)
            day = _date(row["signal_date"])
            recorded = _utc(row["recorded_at_utc"])
            if file.stem != f"senal_{day}" or recorded.date() < day:
                raise ValueError("fecha, nombre de archivo o registro incoherente")
            photos[str(day)] = (recorded, hashlib.sha256(raw).hexdigest())
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
            errors.append(f"{file.name}: {exc}")
    if not photos:
        errors.append("no hay fotografías válidas")

    try:
        outcomes = _object((path / "resultados.json").read_bytes())
    except (ValueError, OSError) as exc:
        errors.append(f"resultados.json: {exc}")
    for key, row in outcomes.items():
        try:
            day = _date(row["signal_date"])
            horizon = row["horizon_sessions"]
            if type(horizon) is not int or horizon not in HORIZONS or key != f"{day}_{horizon}":
                raise ValueError("clave y horizonte incoherentes")
            if str(day) not in photos:
                raise ValueError("resultado sin fotografía original")
            recorded = _utc(row["recorded_at_utc"])
            if recorded != photos[str(day)][0]:
                raise ValueError("sello distinto al de la fotografía")
            if not recorded.date() < _date(row["entry_date"]) < _date(row["evaluation_date"]):
                raise ValueError("fechas de registro, entrada o evaluación incoherentes")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{key}: {exc}")
    return photos, outcomes, errors


def auditar(path, *, anterior=None):
    """Contrasta fechas y pertenencia; opcionalmente compara una copia anterior fiable.

    Se permite añadir registros, no eliminar ni reescribir los ya observados.
    La comparación no recalcula retornos, sesiones ni autenticidad de la copia.
    """
    photos, outcomes, errors = _read_directory(Path(path))
    old_photos, old_outcomes = {}, {}
    if anterior is not None:
        old_photos, old_outcomes, old_errors = _read_directory(Path(anterior))
        errors.extend(f"copia anterior: {e}" for e in old_errors)
        for day, photo in old_photos.items():
            current = photos.get(day)
            if current is None or current[1] != photo[1]:
                errors.append(f"{day}: fotografía anterior modificada o ausente")
        for key, row in old_outcomes.items():
            if key not in outcomes or json.dumps(outcomes[key], sort_keys=True) != json.dumps(row, sort_keys=True):
                errors.append(f"{key}: resultado anterior modificado o ausente")
    return {
        "ok": not errors,
        "fotografias": len(photos),
        "resultados": len(outcomes),
        "fotografias_anteriores": len(old_photos),
        "resultados_anteriores": len(old_outcomes),
        "errores": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registro", type=Path, default=Path("registro_senales"))
    parser.add_argument("--anterior", type=Path, help="registro extraído de un commit anterior fiable")
    args = parser.parse_args()
    result = auditar(args.registro, anterior=args.anterior)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
