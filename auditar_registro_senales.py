"""Verifica el vínculo prospectivo sin ejecutar ni reescribir el registro."""
import argparse
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from registro_senales import HORIZONS, RESULTS_V2, closing_window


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


def _read_directory(path, version, *, before_migration=False):
    photos, outcomes, errors = {}, {}, []
    for file in sorted(path.glob("senal_????-??-??.json")):
        try:
            raw = file.read_bytes()
            row = _object(raw)
            day = _date(row["signal_date"])
            recorded = _utc(row["recorded_at_utc"])
            if file.stem != f"senal_{day}" or recorded.date() < day:
                raise ValueError("fecha, nombre de archivo o registro incoherente")
            assessment = row.get("risk_assessment")
            color = assessment.get("traffic_light") if isinstance(assessment, dict) else None
            if color not in ("verde", "amarillo", "rojo", "sin_datos"):
                color = "no_clasificado"
            photos[str(day)] = (recorded, hashlib.sha256(raw).hexdigest(), color)
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
            errors.append(f"{file.name}: {exc}")
    if not photos:
        errors.append("no hay fotografías válidas")

    filename = RESULTS_V2 if version == 2 else "resultados.json"
    if before_migration and not (path / filename).exists():
        return photos, outcomes, errors
    try:
        outcomes = _object((path / filename).read_bytes())
    except (ValueError, OSError) as exc:
        errors.append(f"{filename}: {exc}")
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
            if version == 2:
                window = closing_window(recorded, horizon)
                if (row.get("evaluation_version") != 2 or row["entry_date"] != window[0]
                        or row["evaluation_date"] != window[-1]):
                    raise ValueError("ventana distinta del primer cierre NY y su horizonte")
            elif not recorded.date() < _date(row["entry_date"]) < _date(row["evaluation_date"]):
                raise ValueError("fechas de registro, entrada o evaluación incoherentes")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{key}: {exc}")
    return photos, outcomes, errors


def _cobertura(photos, outcomes, horizon):
    colors = {}
    windows = set()
    for day, (_, _, color) in photos.items():
        bucket = colors.setdefault(color, {"fotografias": 0, "con_resultado": 0, "sin_resultado": 0})
        bucket["fotografias"] += 1
        row = outcomes.get(f"{day}_{horizon}")
        if row is None:
            bucket["sin_resultado"] += 1
        else:
            bucket["con_resultado"] += 1
            windows.add((row["entry_date"], row["evaluation_date"]))

    # Extremos inclusivos: compartir un cierre basta para solapar.
    components = 0
    last = ""
    for entry, end in sorted(windows):
        if entry > last:
            components += 1
        last = max(last, end)
    with_outcome = sum(x["con_resultado"] for x in colors.values())
    return {
        "horizonte_sesiones": horizon,
        "por_color": colors,
        "ventanas_distintas": len(windows),
        "resultados_en_ventana_repetida_adicionales": with_outcome - len(windows),
        "grupos_de_ventanas_solapadas": components,
        "alcance": "Cobertura del registro; sin resultado no implica que haya vencido. "
                   "Los grupos no son observaciones independientes. No mide eficacia.",
    }


def _cobertura_sesiones(photos):
    """Fechas de fotografía, no fechas de captura ni cobertura de contenidos."""
    from calendario_radar import FERIADOS, NYSE, session_end
    first, last = _date(min(photos)), _date(max(photos))
    missing_years = [year for year in range(first.year, last.year + 1) if year not in FERIADOS]
    if missing_years:
        return {"estado": "calendario_no_verificado", "anios_sin_calendario": missing_years}
    dates = (first + timedelta(days=i) for i in range((last-first).days + 1))
    expected = {day.isoformat() for day in dates if session_end("SPY", day) is not None}
    registered = set(photos)
    return {
        "estado": "disponible", "desde": first.isoformat(), "hasta": last.isoformat(),
        "instrumento": "SPY", "plaza_mic": "ARCX", "fuente_calendario": NYSE,
        "sesiones_esperadas": len(expected), "sesiones_con_foto": len(expected & registered),
        "sesiones_ausentes_count": len(expected - registered),
        "sesiones_ausentes": sorted(expected - registered),
        "fotos_fuera_calendario_count": len(registered - expected),
        "fotos_fuera_calendario": sorted(registered - expected),
        "alcance": "Fecha de fotografía registrada; no acredita contenido completo, "
                   "puntualidad, publicación ni señal.",
    }


def auditar(path, *, anterior=None, horizonte=None, version=None, sesiones=False):
    """Contrasta fechas y pertenencia; opcionalmente compara una copia anterior fiable.

    Se permite añadir registros, no eliminar ni reescribir los ya observados.
    En v2 se comprueban las sesiones. No se recalculan precios ni retornos.
    """
    if horizonte is not None and (type(horizonte) is not int or horizonte not in HORIZONS):
        raise ValueError("Horizonte no registrado")
    path = Path(path)
    if version is None:
        v2 = (path / RESULTS_V2).exists() or (anterior and (Path(anterior) / RESULTS_V2).exists())
        version = 2 if v2 else 1
    if version not in (1, 2):
        raise ValueError("Versión de resultados desconocida")
    photos, outcomes, errors = _read_directory(path, version)
    old_photos, old_outcomes = {}, {}
    if anterior is not None:
        anterior = Path(anterior)
        old_photos, old_outcomes, old_errors = _read_directory(
            anterior, version, before_migration=version == 2 and (anterior / "resultados.json").is_file()
        )
        legacy = anterior / "resultados.json"
        if version == 2 and legacy.is_file():
            frozen = path / "resultados.json"
            if not frozen.is_file() or frozen.read_bytes() != legacy.read_bytes():
                errors.append("resultados.json: legado modificado o ausente")
        errors.extend(f"copia anterior: {e}" for e in old_errors)
        for day, photo in old_photos.items():
            current = photos.get(day)
            if current is None or current[1] != photo[1]:
                errors.append(f"{day}: fotografía anterior modificada o ausente")
        for key, row in old_outcomes.items():
            if key not in outcomes or json.dumps(outcomes[key], sort_keys=True) != json.dumps(row, sort_keys=True):
                errors.append(f"{key}: resultado anterior modificado o ausente")
    latest = max(photos) if photos else None
    return {
        "ok": not errors,
        "primera_fotografia": min(photos) if photos and not errors else None,
        "ultima_fotografia": ({"fecha": latest, "registro_utc": photos[latest][0].isoformat(),
                               "sha256": photos[latest][1]} if latest and not errors else None),
        "version": version,
        "fotografias": len(photos),
        "resultados": len(outcomes),
        "fotografias_anteriores": len(old_photos),
        "resultados_anteriores": len(old_outcomes),
        "errores": errors,
        **({"cobertura_sesiones": None if errors else _cobertura_sesiones(photos)} if sesiones else {}),
        **({"cobertura_semaforo": None if errors else _cobertura(photos, outcomes, horizonte)}
           if horizonte is not None else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registro", type=Path, default=Path("registro_senales"))
    parser.add_argument("--anterior", type=Path, help="registro extraído de un commit anterior fiable")
    parser.add_argument("--horizonte", type=int, choices=HORIZONS, help="audita cobertura sin medir retornos")
    parser.add_argument("--version", type=int, choices=(1, 2), help="por defecto v2 cuando existe")
    parser.add_argument("--sesiones", action="store_true", help="cobertura de fechas del calendario SPY verificado")
    args = parser.parse_args()
    result = auditar(args.registro, anterior=args.anterior, horizonte=args.horizonte, version=args.version, sesiones=args.sesiones)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
