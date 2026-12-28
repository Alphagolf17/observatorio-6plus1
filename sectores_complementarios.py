"""ETF sectoriales o de industrias complementarios, consulta manual de solo lectura."""
import argparse
import json
from datetime import date, datetime, timedelta, timezone

from amplitud_etf import (SECTOR_INSTRUMENTS, INDUSTRY_INSTRUMENTS, WINDOWS,
                          build_sectors, build_industries, required_sessions)


def run(reference, now, download, *, group="sectors"):
    instruments, builder = {
        "sectors": (SECTOR_INSTRUMENTS, build_sectors),
        "industries": (INDUSTRY_INSTRUMENTS, build_industries),
    }[group]
    expected = required_sessions(reference, max(WINDOWS) + 1, now)
    histories, errors = {}, {}
    if expected:
        # Una consulta acotada por símbolo, sin reintentos, ni escritura de precios.
        start, end = expected[0].isoformat(), (reference + timedelta(days=1)).isoformat()
        for symbol in ("SPY", *instruments):
            try:
                histories[symbol] = download(symbol, start=start, end=end)
            except Exception as exc:
                errors[symbol] = type(exc).__name__
    report = builder(histories, reference, now)
    report["requested_at_utc"] = now.astimezone(timezone.utc).isoformat()
    report["source"] = "Yahoo Finance via yfinance"
    report["download_errors"] = errors
    report["limitations"] = "Fecha explícita y precios ajustados; no acredita publicación histórica, ni flujos ni señal."
    if group == "industries":
        report["limitations"] += " Solo consulta personal manual; licencia de redistribución no acreditada."
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=date.fromisoformat, required=True)
    parser.add_argument("--group", choices=("sectors", "industries"), default="sectors")
    args = parser.parse_args()
    from radar_multiactivo import download_close
    result = run(args.reference, datetime.now(timezone.utc), download_close, group=args.group)
    result["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
