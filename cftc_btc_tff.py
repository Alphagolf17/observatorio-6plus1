"""Informe descriptivo CFTC para Bitcoin estándar CME, sin escritura."""
import argparse
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

CODE = "133741"
DATASET = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
DATE = "report_date_as_yyyy_mm_dd"
KEYS = ("open_interest_all", "lev_money_positions_long",
        "lev_money_positions_short", "lev_money_positions_spread")
URL = DATASET + "?" + urlencode({
    "cftc_contract_market_code": CODE, "$order": DATE + " DESC",
    "$limit": 2, "$select": ",".join((DATE, "cftc_contract_market_code", *KEYS)),
})


def report(rows, captured_at):
    if not isinstance(rows, list) or len(rows) != 2:
        raise ValueError("Se requieren dos observaciones")
    observations = []
    for row in rows:
        if row["cftc_contract_market_code"] != CODE:
            raise ValueError("Contrato CFTC inesperado")
        raw = row[DATE]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T00:00:00(?:\.0+)?)?", raw):
            raise ValueError("Fecha de posición no canónica")
        day = date.fromisoformat(raw[:10])
        if day > captured_at.date():
            raise ValueError("Fecha de posición futura")
        values = [row[k] for k in KEYS]
        if any(type(n) not in (str, int) or not re.fullmatch(r"[0-9]+", str(n)) for n in values):
            raise ValueError("Recuento de contratos inválido")
        oi, longs, shorts, spread = map(int, values)
        if oi == 0 or max(longs, shorts) + spread > oi:
            raise ValueError("Posiciones incompatibles con el interés abierto")
        net = longs - shorts
        observations.append({
            "position_date": day.isoformat(), "open_interest_contracts": oi,
            "leveraged_funds_long_contracts": longs, "leveraged_funds_short_contracts": shorts,
            "leveraged_funds_spread_contracts": spread, "net_contracts": net,
            "net_pct_open_interest": round(100 * net / oi, 4),
        })
    if observations[0]["position_date"] <= observations[1]["position_date"]:
        raise ValueError("Fechas duplicadas o desordenadas")
    return {"series": "CFTC TFF Futures Only / CME Bitcoin estándar / " + CODE,
            "source": URL, "captured_at_utc": captured_at.isoformat(),
            "publication_at_utc": None, "observations": observations,
            "interpretation": "Posiciones en futuros; no flujos ni señal."}


def fetch_report():
    """Una consulta pública, misma validación que CLI."""
    with urlopen(URL, timeout=15) as response:
        payload = json.load(response)
    return {**report(payload, datetime.now(timezone.utc)), "capture_mode": "live_api"}


def markdown(data):
    if data["capture_mode"] != "live_api" or not data["captured_at_utc"]:
        raise ValueError("Se requiere captura directa fechada")
    recent, prior = data["observations"]
    delta = recent["net_contracts"] - prior["net_contracts"]
    delta_pct = 100 * (recent["net_contracts"]/recent["open_interest_contracts"]
                       - prior["net_contracts"]/prior["open_interest_contracts"])
    lines = ["", "## Posicionamiento CFTC BTC · consulta aparte del cierre", "",
             f"TFF Futures Only · CME Bitcoin estándar {CODE} · captura UTC {data['captured_at_utc']}.",
             "", "| Fecha de posiciones | Interés abierto | Neto fondos apalancados | Neto / OI % |",
             "|---|---:|---:|---:|"]
    for row in (recent,prior):
        lines.append(f"| {row['position_date']} | {row['open_interest_contracts']} | "
                     f"{row['net_contracts']:+d} | {row['net_pct_open_interest']:+.4f} |")
    lines += ["", f"Cambio entre las dos observaciones: {delta:+d} contratos; {delta_pct:+.4f} pp de OI.",
              f"[Fuente CFTC]({DATASET}) · fecha/hora de publicación no acreditadas. "
              "Posiciones en futuros, no flujos de capital ni señal; no incluye microcontratos u opciones."]
    return lines


def context():
    try:
        return markdown(fetch_report())
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError):
        return ["", "## Posicionamiento CFTC BTC · consulta aparte del cierre", "",
                "Sin verificar: faltan dos observaciones inequívocas del contrato estándar."]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="JSON local CFTC para reproducción offline")
    args = parser.parse_args()
    try:
        if args.input:
            payload = json.loads(args.input.read_bytes())
        else:
            result = fetch_report()
        if args.input:
            result = report(payload, datetime.now(timezone.utc))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Datos CFTC no disponibles o inválidos: {exc}\n")
    result["capture_mode"] = "local_replay" if args.input else "live_api"
    if args.input:
        result["replayed_at_utc"] = result["captured_at_utc"]
        result["captured_at_utc"] = None
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
