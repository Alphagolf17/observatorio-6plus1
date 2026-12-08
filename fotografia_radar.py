"""Conserva la primera foto completa sin perder un registro parcial anterior."""
import json
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path


def asset_symbols(report, session, benchmark, basis, expected):
    cov = report["coverage"]
    rows = report["assets"]
    symbols = {row["symbol"] for row in rows}
    if not (report["reference_close_date"] == session
            and report["benchmark"] == benchmark and report["price_basis"] == basis
            and len(rows) == len(symbols) == cov["valid"] <= cov["expected"] == expected
            and all(row["date"] == session for row in rows)):
        raise ValueError(f"Fotografía histórica incoherente: {session}")
    return symbols


def save_session_snapshot(root, report, expected):
    session = report["reference_close_date"]
    if date.fromisoformat(session).isoformat() != session:
        raise ValueError("Fecha de fotografía no canónica")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"clasificacion_{session}.json"
    bench, basis = report["benchmark"], report["price_basis"]
    incoming = asset_symbols(report, session, bench, basis, expected)
    reason = "creada"
    if target.exists():
        raw = target.read_bytes()
        previous = json.loads(raw)
        existing = asset_symbols(previous, session, bench, basis, expected)
        if len(existing) == expected or len(incoming) != expected:
            return "conservada"
        if not existing < incoming:
            raise ValueError("La foto completa no contiene el universo parcial anterior")
        if datetime.fromisoformat(report["generated_at_utc"]) <= datetime.fromisoformat(
            previous["generated_at_utc"]
        ):
            raise ValueError("La foto completa no es posterior a la parcial")
        # No entra en el glob de las fotografías canónicas de rotación.
        archive = root / "parciales" / f"clasificacion_{session}_{sha256(raw).hexdigest()}.json"
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            tmp = archive.with_suffix(".tmp")
            tmp.write_bytes(raw)
            tmp.replace(archive)
        if archive.read_bytes() != raw:
            raise ValueError("La copia histórica parcial no coincide")
        reason = "completada; versión parcial conservada"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(target)
    return reason
