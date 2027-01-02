
"""Observatorio 6+1 - Analisis de rotacion multiactivo.

Compara fotografias historicas reales.
No inventa observaciones ni genera ordenes.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

HISTORY = Path("historico_multiactivo")
OUT = Path("output")

MIN_COVERAGE = 15
EXPECTED_COVERAGE = 20
MIN_COMMON_PERCENT = 80
PERSISTENCE_DAYS = 3
LEADERS = 5
LAGGARDS = 5


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def load_snapshots(*, history=None, through=None, universe=None, price_basis=None,
                   include_capture=False):
    history = HISTORY if history is None else history
    snapshots = {}

    for path in sorted(
        history.glob("clasificacion_????-??-??.json")
    ):
        if through is not None and path.stem[-10:] > through:
            continue
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        day = data["reference_close_date"]

        if path.stem != f"clasificacion_{day}":
            raise ValueError(
                f"Fecha inconsistente: {path}"
            )

        if data.get("benchmark") != "SPY":
            raise ValueError(
                f"Referencia incorrecta: {path}"
            )

        assets = data.get("assets", [])

        coverage = data.get("coverage")
        if coverage is not None and (coverage.get("valid") != len(assets)
                                     or coverage.get("expected") != EXPECTED_COVERAGE):
            raise ValueError(f"Cobertura declarada incoherente: {day}")

        if len(assets) < MIN_COVERAGE:
            raise ValueError(
                f"Cobertura insuficiente: {day}"
            )

        symbols = [a["symbol"] for a in assets]

        if len(symbols) != len(set(symbols)):
            raise ValueError(
                f"Activos duplicados: {day}"
            )

        if any(a["date"] != day for a in assets):
            raise ValueError(
                f"Fechas desalineadas: {day}"
            )

        if universe is not None:
            import math
            from datetime import date
            if (date.fromisoformat(day).isoformat() != day
                    or data.get("price_basis") != price_basis or not price_basis
                    or not set(symbols) <= set(universe) or coverage is None
                    or any(type(a["relative_vs_spy_pp"][str(n)]) not in (int, float)
                           or not math.isfinite(a["relative_vs_spy_pp"][str(n)])
                           for a in assets for n in (5, 20, 60))):
                raise ValueError(f"Universo o relativos incoherentes: {day}")
        rows = {a["symbol"]: a for a in assets}
        if include_capture:
            from datetime import date
            from calendario_radar import session_end
            from validar_zip import check_asset_values
            stamp = datetime.fromisoformat(data["generated_at_utc"])
            end = session_end("SPY", date.fromisoformat(day))
            if stamp.utcoffset() != timezone.utc.utcoffset(stamp) or end is None or stamp < end:
                raise ValueError(f"Captura de sesión no verificable: {day}")
            check_asset_values(assets)
            snapshots[day] = {"assets": rows, "capture": stamp}
        else:
            snapshots[day] = rows

    return snapshots


def ranking(snapshot):
    ordered = sorted(
        snapshot.values(),
        key=lambda a: (
            -float(
                a["relative_vs_spy_pp"]["20"]
            ),
            a["symbol"],
        ),
    )

    return {
        a["symbol"]: i + 1
        for i, a in enumerate(ordered)
    }


def common_ranks(snapshot, symbols):
    """Empates de rendimiento comparten puesto; el siguiente conserva su ordinal."""
    ordered = sorted(
        ((float(snapshot[s]["relative_vs_spy_pp"]["20"]), s) for s in symbols),
        key=lambda pair: (-pair[0], pair[1]),
    )
    ranks = {}
    previous_score = None
    rank = None
    for ordinal, (score, symbol) in enumerate(ordered, 1):
        if score != previous_score:
            rank = ordinal
        ranks[symbol] = rank
        previous_score = score
    return ranks


def compare_snapshots(current, previous):
    current_symbols = set(current)
    previous_symbols = set(previous or {})
    comparable = current_symbols & previous_symbols
    union = current_symbols | previous_symbols
    enough = (len(comparable) >= MIN_COVERAGE
              and 100 * len(comparable) >= MIN_COMMON_PERCENT * len(union))
    status = ("insufficient_history" if previous is None else
              "available" if enough else "insufficient_common_coverage")
    return {
        "status": status,
        "common_count": len(comparable),
        "union_count": len(union),
        "minimum_common_count": MIN_COVERAGE,
        "minimum_common_percent_of_union": MIN_COMMON_PERCENT,
        "added_symbols": sorted(current_symbols - previous_symbols) if previous is not None else [],
        "missing_symbols": sorted(previous_symbols - current_symbols),
    }, (common_ranks(current, comparable) if enough else {}), (
        common_ranks(previous, comparable) if enough else {}
    )


def classify(asset):
    rel = asset["relative_vs_spy_pp"]

    r5 = float(rel["5"])
    r20 = float(rel["20"])
    r60 = float(rel["60"])

    if r5 > 0 and r20 > 0 and r60 > 0:
        return "fortaleza_multihorizonte"

    if r5 < 0 and r20 < 0 and r60 < 0:
        return "debilidad_multihorizonte"

    if r5 > 0 and r20 < 0:
        return "recuperacion_incipiente"

    if r5 < 0 and r20 > 0:
        return "perdida_impulso"

    return "mixto"


def build_report(snapshots):
    """Calcula el informe sin escribir ni consultar proveedores."""
    if not snapshots:
        raise ValueError(
            "No hay fotografias multiactivo"
        )

    dates = sorted(snapshots)
    latest_date = dates[-1]
    latest = snapshots[latest_date]
    current_ranks = ranking(latest)

    previous_date = next((day for day in reversed(dates[:-1])
                          if len(snapshots[day]) == EXPECTED_COVERAGE), None)
    skipped_partial = [day for day in dates[:-1]
                       if (previous_date is None or day > previous_date)
                       and len(snapshots[day]) != EXPECTED_COVERAGE]

    previous = (
        snapshots[previous_date]
        if previous_date else None
    )

    previous_ranks = (
        ranking(previous) if previous else {}
    )

    comparison, common_current, common_previous = compare_snapshots(latest, previous)
    results = []

    for symbol, asset in latest.items():
        current_rank = current_ranks[symbol]
        previous_rank = previous_ranks.get(symbol)

        common_rank = common_current.get(symbol)
        previous_common_rank = common_previous.get(symbol)
        rank_change = (
            previous_common_rank - common_rank
            if common_rank is not None
            else None
        )

        # Persistencia basada exclusivamente en
        # fotografias realmente almacenadas.
        streak = 0

        for day in reversed(dates):
            if len(snapshots[day]) != EXPECTED_COVERAGE:
                break
            observation = snapshots[day].get(symbol)

            if observation is None:
                break

            relative20 = float(
                observation[
                    "relative_vs_spy_pp"
                ]["20"]
            )

            if relative20 > 0:
                if streak < 0:
                    break
                streak += 1
            elif relative20 < 0:
                if streak > 0:
                    break
                streak -= 1
            else:
                break

        persistent = (
            len(dates) >= PERSISTENCE_DAYS
            and abs(streak) >= PERSISTENCE_DAYS
        )

        results.append({
            "symbol": symbol,
            "name": asset["name"],
            "rank_20": current_rank,
            "previous_rank_20": previous_rank,
            "rank_change": rank_change,
            "rank_20_common": common_rank,
            "previous_rank_20_common": previous_common_rank,
            "relative_5_pp":
                asset["relative_vs_spy_pp"]["5"],
            "relative_20_pp":
                asset["relative_vs_spy_pp"]["20"],
            "relative_60_pp":
                asset["relative_vs_spy_pp"]["60"],
            "classification": classify(asset),
            "consecutive_observations":
                abs(streak),
            "persistent_direction": (
                "liderazgo_relativo"
                if persistent and streak > 0
                else "debilidad_relativa"
                if persistent and streak < 0
                else None
            ),
        })

    results.sort(key=lambda a: a["rank_20"])

    enough_for_persistence = (
        len(dates) >= PERSISTENCE_DAYS
        and all(len(snapshots[d]) == EXPECTED_COVERAGE for d in dates[-PERSISTENCE_DAYS:])
    )

    report = {
        "schema_version": 1,
        "generated_at_utc":
            datetime.now(timezone.utc).isoformat(),
        "reference_close_date": latest_date,
        "previous_close_date": previous_date,
        "snapshots_available": len(dates),
        "excluded_partial_reference_dates": skipped_partial,
        "current_snapshot_status": (
            "complete" if len(latest) == EXPECTED_COVERAGE else "partial_diagnostic"
        ),
        "comparison_status": comparison["status"],
        "rank_comparison": comparison,
        "persistence_basis": "successive_complete_snapshots_not_exchange_sessions",
        "persistence_status": (
            "available"
            if enough_for_persistence
            else "insufficient_history"
        ),
        "leaders": results[:LEADERS],
        "laggards": results[-LAGGARDS:],
        "assets": results,
        "limitations": [
            "Los puestos absolutos describen cada foto; los cambios se calculan sobre activos comunes.",
            "Se exigen al menos 15 activos comunes y un 80% de la unión de ambas fotos.",
            "Los empates en el ranking comparable comparten puesto.",
            "La referencia anterior excluye fotos parciales, que se conservan para diagnóstico.",
            "La persistencia requiere al menos tres fotografías completas; un parcial rompe la racha.",
            "Las observaciones no necesariamente son consecutivas en calendario bursatil.",
            "Persistencia significa signo relativo repetido, no rentabilidad futura.",
            "Los periodos de 20 sesiones se solapan.",
            "No se infieren flujos institucionales.",
            "No genera senales de compra ni venta.",
        ],
    }

    return report


def markdown(report):
    latest_date = report["reference_close_date"]
    previous_date = report["previous_close_date"]
    skipped_partial = report["excluded_partial_reference_dates"]
    comparison = report["rank_comparison"]
    results = report["assets"]
    enough_for_changes = report["comparison_status"] == "available"
    enough_for_persistence = report["persistence_status"] == "available"
    lines = [
        "# Analisis de rotacion 6+1",
        "",
        f"Ultimo cierre: {latest_date}",
        f"Fotografias disponibles: {report['snapshots_available']}",
        f"Foto actual: {report['current_snapshot_status']}; referencia completa anterior: {previous_date or 'ninguna'}.",
        f"Parciales omitidas entre ambas: {', '.join(skipped_partial) or 'ninguna'}.",
        "",
        f"Comparación: {comparison['common_count']} de {comparison['union_count']} activos en común.",
        f"Altas en la foto: {', '.join(comparison['added_symbols']) or 'ninguna'}; "
        f"ausentes frente a la anterior: {', '.join(comparison['missing_symbols']) or 'ninguno'}.",
        "Persistencia: fotografías disponibles seguidas, no necesariamente sesiones bursátiles consecutivas.",
        "",
        "| Activo | Puesto del día | Cambio entre comunes | Relativo 20d | Estado |",
        "|---|---:|---:|---:|---|",
    ]

    for a in results:
        change = (
            f"{a['rank_change']:+d}"
            if a["rank_change"] is not None
            else "N/D"
        )

        lines.append(
            f"| {a['symbol']} | "
            f"{a['rank_20']} | "
            f"{change} | "
            f"{a['relative_20_pp']:+.2f} pp | "
            f"{a['classification']} |"
        )

    if not enough_for_changes:
        lines.extend([
            "",
            "Cambios de ranking: no hay dos fotografías comparables.",
        ])

    if not enough_for_persistence:
        lines.extend([
            "",
            "Persistencia: datos insuficientes.",
        ])

    return lines


def main():
    snapshots = load_snapshots()
    if not snapshots:
        raise SystemExit("No hay fotografias multiactivo")
    report = build_report(snapshots)
    save_json(OUT / "analisis_rotacion.json", report)
    lines = markdown(report)
    (OUT / "analisis_rotacion.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    print(
        f"Analisis de rotacion generado: "
        f"{len(report['assets'])} activos; "
        f"{report['snapshots_available']} fotografias"
    )


if __name__ == "__main__":
    main()
      
