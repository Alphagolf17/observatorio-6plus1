"""Audita solape SPY ajustado 2016, sin escribir precios ni empalmar series."""
import argparse
import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from historico_inicial import validate_ohlcv
from sondear_historico import download_validated
from lab_price_basis import ADJUSTED

START = date(2016, 1, 1)
END = date(2017, 1, 1)
SOURCE = "Yahoo Finance via yfinance"
TOLERANCE = 0.001  # 10 pb de desviación relativa, predeclarado
MIN_DATES = 20
CANDIDATE_START = date(2002, 1, 1)
ENDPOINT_MARGIN = timedelta(days=7)


def load_archive(path):
    bars = {}
    stamp = None
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            day = date.fromisoformat(row["date"])
            if day >= END:
                break  # No parsear precios posteriores a 2016.
            if day < START:
                continue
            if (row["symbol"] != "SPY" or row["source"] != SOURCE
                    or row["price_basis"] != ADJUSTED
                    or ("currency" in row and row["currency"] != "USD")):
                raise ValueError("Procedencia, base o moneda incoherentes")
            captured = datetime.fromisoformat(row["retrieved_at_utc"])
            if (captured.utcoffset() != timedelta(0) or captured.date() < day
                    or (stamp is not None and captured != stamp)):
                raise ValueError("Captura incoherente")
            if day in bars or (bars and day <= next(reversed(bars))) or day.weekday() >= 5:
                raise ValueError("Fecha incoherente")
            values = tuple(float(row[k]) for k in ("open", "high", "low", "close", "volume"))
            validate_ohlcv("SPY", day, values)
            bars[day] = values
            stamp = captured
    return bars, stamp


def compare(archive, recent):
    dates = sorted(set(archive) & set(recent))
    result = {"observed_archive": len(archive), "observed_recent": len(recent),
              "matched_dates": len(dates), "missing_recent": len(set(archive)-set(recent)),
              "missing_archive": len(set(recent)-set(archive)),
              "tolerance_relative_pct": TOLERANCE * 100}
    if set(archive) != set(recent) or len(dates) < MIN_DATES:
        return {**result, "status": "unavailable", "reason": "coverage_mismatch_or_short"}
    anchor = recent[dates[0]][3] / archive[dates[0]][3]
    scale_errors = []
    return_errors = []
    for i, d in enumerate(dates):
        # OHLC, no volumen: el factor de precio ajustado puede cambiar por vintage.
        scale_errors.append(max(abs((n / a) / anchor - 1)
                                for a, n in zip(archive[d][:4], recent[d][:4])))
        if i:
            prev = dates[i-1]
            return_errors.append(abs((recent[d][3] / recent[prev][3])
                                     / (archive[d][3] / archive[prev][3]) - 1))
    material = max(*scale_errors, *return_errors) > TOLERANCE
    return {**result, "status": "material_difference" if material else "compatible_observed_overlap",
            "first_date": dates[0].isoformat(), "last_date": dates[-1].isoformat(),
            "max_normalized_ohlc_deviation_pct": max(scale_errors)*100,
            "max_relative_daily_return_deviation_pct": max(return_errors)*100,
            "dates_with_material_ohlc_deviation": sum(x > TOLERANCE for x in scale_errors),
            "intervals_with_material_return_deviation": sum(x > TOLERANCE for x in return_errors)}


def compare_candidate(archive, batch):
    """Un único lote validado, separado en candidato y solape, sin persistir."""
    anterior = sorted(d for d in batch if CANDIDATE_START <= d < START)
    overlap = {d: v for d, v in batch.items() if START <= d < END}
    result = compare(archive, overlap)
    endpoints = bool(anterior and anterior[0] - CANDIDATE_START <= ENDPOINT_MARGIN
                     and START - anterior[-1] <= ENDPOINT_MARGIN)
    result["candidate"] = {
        "requested_start": CANDIDATE_START.isoformat(),
        "requested_end_exclusive": START.isoformat(),
        "first_date": anterior[0].isoformat() if anterior else None,
        "last_date": anterior[-1].isoformat() if anterior else None,
        "observed_rows": len(anterior),
        "endpoint_guard_passed": endpoints,
        "calendar_continuity_verified": False,
        "same_batch_as_overlap": True,
    }
    if not endpoints and result["status"] == "compatible_observed_overlap":
        result.update(status="unavailable", reason="candidate_empty_or_truncated")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--candidate", action="store_true",
                        help="Lote único 2002–2016, sin escribir precios")
    args = parser.parse_args()
    try:
        archived, stamp = load_archive(args.archive)
        recent, captured = download_validated("SPY", CANDIDATE_START if args.candidate else START, END)
        result = compare_candidate(archived, recent) if args.candidate else compare(archived, recent)
        result.update(symbol="SPY", source=SOURCE, price_basis=ADJUSTED,
                      currency="USD (símbolo/emisor; CSV original sin campo moneda)",
                      archive_capture_utc=stamp.isoformat() if stamp else None,
                      recapture_utc=captured,
                      warning="Coincidencia relativa; calendario, huecos comunes, PIT, licencia y empalme no acreditados.")
    except Exception as exc:
        # No exponer valores del validador OHLCV.
        result = {"status": "unavailable", "reason": type(exc).__name__}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result["status"] != "compatible_observed_overlap")


if __name__ == "__main__":
    raise SystemExit(main())
