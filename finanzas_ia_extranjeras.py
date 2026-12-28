"""Adaptador manual de estados consolidados 20-F/6-K (FY + nueve meses), sin consultas ni valoración."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re

ISSUERS = {"ASML": (937966, "EUR", "US-GAAP", "ordinary shares"),
           "TSM": (1046179, "TWD", "Taiwan-IFRS", "5 ordinary shares per ADS")}
SCALES = {"millions": Decimal(1), "thousands": Decimal("0.001")}


def analyze(data, ref):
    symbol = data["symbol"]
    cik, currency, basis, shares = ISSUERS[symbol]
    annual, current, previous = (data[key] for key in ("annual", "current_ytd", "prior_ytd"))
    periods = []
    values = []
    annual_form = "20-F" if symbol == "ASML" else "6-K"  # estados anuales Taiwan-IFRS, no IASB
    for row, form in zip((annual, current, previous), (annual_form, "6-K", "6-K")):
        start, end, filed = (date.fromisoformat(row[k]) for k in ("start", "end", "filed"))
        if row["currency"] != currency or row["accounting"] != basis or row["form"] != form:
            raise ValueError("Moneda, base contable o formulario incompatible")
        prefix = f"https://www.sec.gov/Archives/edgar/data/{cik}/"
        if not re.fullmatch(re.escape(prefix)+r"\d{18}/[a-zA-Z0-9._-]+\.htm[l]?", row["source"]):
            raise ValueError("Documento SEC no identificado")
        if not start <= end <= filed < ref:
            raise ValueError("Documento no disponible antes de la referencia")
        if row["capex_definition"] != "cash_purchases_ppe_gross":
            raise ValueError("Se exige compra bruta de inmovilizado")
        scale = SCALES[row["unit"]]
        cfo, capex = [Decimal(str(row[k])) * scale for k in ("cfo", "capex")]
        if not cfo.is_finite() or not capex.is_finite() or capex < 0:
            raise ValueError("Flujo invalido; capex debe ser magnitud positiva")
        periods.append((start, end, filed))
        values.append((cfo, capex))
    a, c, p = periods
    count = lambda x: (x[1]-x[0]).days+1
    if not (350 <= count(a) <= 380 and 256 <= count(c) <= 290
            and abs(count(c)-count(p)) <= 9 and c[0] == a[1]+timedelta(days=1)
            and p[0] == a[0] and p[1] < a[1]
            and 350 <= (c[1]-p[1]).days <= 380
            and c[2] == p[2] and current["source"] == previous["source"]
            and a[2] <= c[2] and (ref-c[1]).days <= 145):
        raise ValueError("Periodos no comparables, o cierre atrasado")
    cfo, capex = (values[0][i]+values[1][i]-values[2][i] for i in range(2))
    if capex < 0:
        raise ValueError("Capex LTM incoherente")
    return {
        "symbol": symbol, "reference": ref.isoformat(), "period_end": c[1].isoformat(),
        "currency": currency, "unit": "millions", "accounting": basis,
        "cfo": str(cfo), "capex_gross_ppe": str(capex), "fcf_proxy": str(cfo-capex),
        "inputs": [{k: row[k] for k in ("form", "start", "end", "filed", "source", "unit", "accounting")}
                   for row in (annual,current,previous)],
        "instrument_note": shares,
        "status": "manual_transcription", "completed_utc": datetime.now(timezone.utc).isoformat(),
        "limitations": "Datos transcritos por usuario/analista; no consulta viva ni autentica valores. "
                       "Disponibilidad conservadora por fecha SEC anterior a referencia; no hora. "
                       "FCF proxy CFO menos PPE bruto, no intangibles, disposiciones, subvenciones ni leases; "
                       "no equiparar a FCF propia del emisor. Sin FX, múltiplos, ni FCF por acción."
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--reference", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    try:
        result = analyze(json.loads(args.input.read_text()), args.reference)
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError):
        print(json.dumps({"status": "unavailable", "reason": "input_or_period_incompatible"}))
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
