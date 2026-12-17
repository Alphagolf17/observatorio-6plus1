"""Observatorio 6+1: registro y evaluación prospectiva.

No genera órdenes de inversión.
No modifica las fotografías históricas ya registradas.
"""

import argparse
import csv
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from calendario_radar import FERIADOS, NY, session_end

RESULTS_V2 = "resultados_v2.json"
OUT = Path("output")
DEST = Path("registro_senales")
HORIZONS = (5, 10, 20)
SYMBOLS = ("SPY", "QQQ", "SMH")
EXPECTED = 6


def utc_now():
    return datetime.now(timezone.utc)


def parse_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("Hora de registro sin zona")
    return stamp.astimezone(timezone.utc)


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def read_prices(symbol):
    path = Path("historico") / f"market_{symbol}.csv"

    if not path.exists():
        raise ValueError(f"Falta {path}")

    result = {}

    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            day = date.fromisoformat(row["date"]).isoformat()
            close = float(row["close"])

            if day in result:
                raise ValueError(f"Sesión duplicada: {symbol} {day}")
            if not math.isfinite(close) or close <= 0:
                raise ValueError(
                    f"Precio inválido: {symbol} {day}"
                )

            result[day] = close

    return result


def closing_window(recorded_at, horizon, *, through=None):
    """Cierres de NY desde el primero estrictamente posterior, ambos extremos incluidos."""
    if recorded_at.utcoffset() is None or horizon not in HORIZONS:
        raise ValueError("Se requiere registro con zona y horizonte conocido")
    day = recorded_at.astimezone(NY).date()
    dates = []
    while len(dates) <= horizon:
        if through is not None and day > through:
            return None
        if day.year not in FERIADOS:
            raise ValueError(f"Calendario NY sin verificar para {day.year}")
        end = session_end("SPY", day)
        if end is not None and end > recorded_at:
            dates.append(day.isoformat())
        day += timedelta(days=1)
    return dates


def evaluate(archive, prices, through):
    """Mantiene los resultados ya congelados. Un hueco nunca desplaza la ventana."""
    path = archive / RESULTS_V2
    outcomes = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    pending, gaps = 0, []
    snapshots = sorted(archive.glob("senal_????-??-??.json"))
    for snapshot in snapshots:
        record = json.loads(snapshot.read_text(encoding="utf-8"))
        day, stamp = record["signal_date"], record["recorded_at_utc"]
        at = parse_time(stamp)
        if snapshot.stem != f"senal_{day}" or at.date() < date.fromisoformat(day):
            raise ValueError(f"Registro incoherente en {snapshot.name}")
        for h in HORIZONS:
            key = f"{day}_{h}"
            if key in outcomes:
                continue
            dates = closing_window(at, h, through=through)
            if dates is None:
                pending += 1
                continue
            if any(d not in prices[s] for s in SYMBOLS for d in dates):
                gaps.append(key)
                continue
            first, last = dates[0], dates[-1]
            returns = {s: round(100 * (prices[s][last] / prices[s][first] - 1), 4)
                       for s in SYMBOLS}
            outcomes[key] = {
                "evaluation_version": 2,
                "signal_date": day,
                "recorded_at_utc": stamp,
                "entry_date": first,
                "evaluation_date": last,
                "horizon_sessions": h,
                "returns_pct_unadjusted": returns,
                "qqq_minus_spy_pp": round(returns["QQQ"] - returns["SPY"], 4),
                "smh_minus_spy_pp": round(returns["SMH"] - returns["SPY"], 4),
                "method": "primer cierre NY posterior al instante de registro, luego h sesiones",
                "limitations": "Sin dividendos, costes ni ejecución. Ventanas potencialmente solapadas.",
            }

    # El archivo antiguo queda congelado. La comparación solo incluye claves comunes.
    old_path = archive / "resultados.json"
    old = json.loads(old_path.read_text(encoding="utf-8")) if old_path.exists() else {}
    shared = outcomes.keys() & old.keys()

    def sign(row):
        value = row["returns_pct_unadjusted"]["SPY"]
        return (value > 0) - (value < 0)

    return outcomes, {
        "evaluation_version": 2,
        "results_file": RESULTS_V2,
        "total_snapshots": len(snapshots),
        "matured_outcomes": len(outcomes),
        "pending": pending,
        "missing_price_windows": gaps,
        "by_horizon": {str(h): sum(row["horizon_sessions"] == h for row in outcomes.values())
                       for h in HORIZONS},
        "comparison_v1": {
            "legacy": len(old), "common": len(shared),
            "different_entry": sum(outcomes[k]["entry_date"] != old[k]["entry_date"] for k in shared),
            "different_spy_sign": sum(sign(outcomes[k]) != sign(old[k]) for k in shared),
        },
    }


def preview():
    """Reproduce la transición sobre el histórico persistido sin escribir archivos."""
    prices = {s: read_prices(s) for s in SYMBOLS}
    last = max(set.intersection(*(set(p) for p in prices.values())))
    _, report = evaluate(DEST, prices, date.fromisoformat(last))
    print(json.dumps({"through": last, **report}, ensure_ascii=False))


def main():
    now = utc_now()

    radar = json.loads(
        (OUT / "radar_6plus1.json").read_text(
            encoding="utf-8"
        )
    )

    assessment = radar["risk_assessment"]
    markets = radar["market_data"]
    signals = radar["signals"]

    # Validar cobertura sin bloquear por advertencias
    # informativas o por el color del semáforo.
    if (
        assessment["available_signals"] != EXPECTED
        or len(signals) != EXPECTED
        or assessment.get("traffic_light") == "sin_datos"
    ):
        raise SystemExit(
            "Radar incompleto: señales insuficientes"
        )

    if any(s not in markets for s in SYMBOLS):
        raise SystemExit("Faltan activos de referencia")

    signal_date = markets["SPY"]["date"]

    if any(
        markets[s]["date"] != signal_date
        for s in SYMBOLS
    ):
        raise SystemExit("Fechas no alineadas")

    age = (
        now.date() - date.fromisoformat(signal_date)
    ).days

    if not 0 <= age <= 5:
        raise SystemExit(
            "Cierre demasiado antiguo o futuro"
        )

    generated = parse_time(
        radar["generated_at_utc"]
    )

    if generated > now:
        raise SystemExit("Fecha de generación futura")

    if (now - generated).total_seconds() > 3600:
        raise SystemExit(
            "Radar generado hace más de una hora"
        )

    prices = {
        s: read_prices(s)
        for s in SYMBOLS
    }

    common_dates = sorted(
        set.intersection(
            *(set(p) for p in prices.values())
        )
    )

    if signal_date not in common_dates:
        raise SystemExit(
            "Fecha ausente del histórico"
        )

    # No registrar un cierre si existen precios posteriores.
    if common_dates[-1] != signal_date:
        raise SystemExit(
            "El histórico contiene sesiones posteriores al radar"
        )

    DEST.mkdir(parents=True, exist_ok=True)

    snapshot = DEST / f"senal_{signal_date}.json"
    created = False

    # Crear fotografía histórica solo si no existe.
    if not snapshot.exists():
        frozen = {
            "schema_version": 2,
            "signal_date": signal_date,
            "recorded_at_utc": now.isoformat(),
            "radar_generated_at_utc":
                radar["generated_at_utc"],
            "type": "observacion_no_operativa",
            "evaluation_version": 2,
            "evaluation_method": "primer_cierre_ny_posterior_al_instante_de_registro",
            "risk_assessment": assessment,
            "signals": signals,
            "market_data": {
                s: markets[s]
                for s in SYMBOLS
            },
            "relative_return_20_sessions_vs_spy_percentage_points":
                radar.get(
                    "relative_return_20_sessions_vs_spy_percentage_points"
                ),
            "liquidity_proxy":
                radar.get("liquidity_proxy"),
            "macro_latest":
                radar.get("macro_latest"),
            "price_basis":
                "cierres no ajustados de Alpha Vantage",
            "limitations":
                "Sin costes, dividendos ni ejecución real. "
                "Datos macro no reconstruidos por publicación.",
        }

        atomic_json(snapshot, frozen)
        created = True

    outcomes, summary = evaluate(DEST, prices, date.fromisoformat(signal_date))
    atomic_json(DEST / RESULTS_V2, outcomes)

    report = {
        **summary,
        "latest_signal_date": signal_date,
        "new_snapshot_created": created,
        "risk_score":
            assessment["risk_score_0_100"],
        "traffic_light":
            assessment["traffic_light"],
        "evaluation_method":
            "primer cierre NY posterior al instante de registro",
        "limitations":
            "Evaluación descriptiva. "
            "No demuestra ventaja predictiva.",
    }

    atomic_json(
        OUT / "registro_senales_resumen.json",
        report,
    )

    print(
        json.dumps(
            report,
            ensure_ascii=False
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparar", action="store_true", help=preview.__doc__)
    if parser.parse_args().comparar:
        preview()
    else:
        main()
