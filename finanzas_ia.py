"""Contraste local de flujos y valoración. Solo formularios comparables en USD."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from datetime import date, datetime, timedelta, timezone
import json
from math import isfinite
import re
import time
from urllib.request import Request, urlopen

from calendario_radar import last_closed_day
from radar_empresas import FIRST, MORE, run as prices

CIK = {"GOOGL":1652044, "MSFT":789019, "NVDA":1045810, "AMZN":1018724, "META":1326801,
       "AVGO":1730168, "MU":723125, "AMD":2488, "ORCL":1341439, "ANET":1596532,
       "AMAT":6951, "MRVL":1835632, "ETN":1551182, "SNDK":2023554, "VRT":1674101,
       "COHR":820318, "CRWV":1769628}
SEC = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"
CFO = "NetCashProvidedByUsedInOperatingActivities"
PPE = "PaymentsToAcquirePropertyPlantAndEquipment"
ASSETS = "PaymentsToAcquireProductiveAssets"
EPS = "EarningsPerShareDiluted"
SHARES = "WeightedAverageNumberOfDilutedSharesOutstanding"
SPLIT = date(2026, 11, 20)
SPLIT_DOC = "https://investor.sandisk.com/static-files/adc41ac6-9db7-4e6a-a29f-f73c1a0123e4"


class Missing(ValueError):
    pass


def fetch(cik):
    req = Request(SEC.format(cik), headers={
        "User-Agent": "Observatorio6plus1/1.0 (github.com/Alphagolf17/observatorio-6plus1)",
        "Accept": "application/json"})
    with urlopen(req, timeout=12) as res:
        return json.loads(res.read(15_000_000))


def period(row):
    return date.fromisoformat(row["start"]), date.fromisoformat(row["end"])


def days(row):
    start, end = period(row)
    return (end-start).days+1


def duration_ok(row):
    limits = {"Q1":(76,105), "Q2":(166,198), "Q3":(256,290), "FY":(350,380)}
    lo, hi = limits.get(row.get("fp"), (0,0))
    return lo > 0 and lo <= days(row) <= hi


def dated(rows, ref):
    """No se conoce la hora de EDGAR en companyfacts. Excluir el propio día."""
    return [r for r in rows if r["form"] in {"10-K","10-Q","10-Q/A","10-K/A"}
            and date.fromisoformat(r["filed"]) < ref and date.fromisoformat(r["end"]) <= date.fromisoformat(r["filed"])]


def periods(facts, ref):
    rows = dated(facts[CFO]["units"]["USD"], ref)
    if not rows:
        raise Missing("falta flujo operativo")
    end = max(date.fromisoformat(r["end"]) for r in rows)
    if (ref-end).days > 145:
        raise Missing("cierre contable atrasado")
    def unique(matches):
        if not matches:
            raise Missing("sin período comparable")
        latest = max(r["filed"] for r in matches)
        candidates = [r for r in matches if r["filed"] == latest]
        if len({(period(r),r["accn"],r["val"]) for r in candidates}) != 1:
            raise Missing("período ambiguo")
        if candidates[0]["form"].endswith("/A"):
            raise Missing("enmienda pendiente de conciliación")
        return candidates[0]
    current = unique([r for r in rows if date.fromisoformat(r["end"]) == end and duration_ok(r)])
    if current["form"] == "10-K" and current["fp"] == "FY":
        return [(current,1)]
    if current["form"] != "10-Q" or current["fp"] not in {"Q1","Q2","Q3"}:
        raise Missing("período fiscal sin identificar")
    start = period(current)[0]
    annual = unique([r for r in rows if r["form"] in ("10-K","10-K/A") and r["fp"] == "FY"
                     and duration_ok(r) and period(r)[1]+timedelta(days=1) == start])
    prior = unique([r for r in rows if r["accn"] == current["accn"] and period(r)[0] == period(annual)[0]
                    and abs(days(r)-days(current)) <= 9 and 350 <= (end-period(r)[1]).days <= 380])
    return [(current,1), (annual,1), (prior,-1)]


def get(facts, name, row, unit="USD", instant=False):
    values = {r["val"] for r in facts.get(name,{}).get("units",{}).get(unit,[])
              if r["accn"] == row["accn"] and r["filed"] == row["filed"] and r["end"] == row["end"]
              and r.get("start") == (None if instant else row["start"])}
    if len(values) != 1:
        return None
    value, = values
    return value if type(value) in (float,int) and isfinite(value) else None


def combined(facts, name, parts, unit="USD", *, weighted=False):
    values = [(get(facts,name,row,unit), sign * (days(row) if weighted else 1)) for row,sign in parts]
    if any(v is None or (weighted and v <= 0) for v,_ in values):
        return None
    return sum(v*w for v,w in values) / (sum(w for _,w in values) if weighted else 1)


def stress(price, eps):
    if (type(price) not in (int,float) or not isfinite(price) or price <= 0
            or eps is None or not isfinite(eps) or eps <= 0):
        return None
    return {str(shock): price / (eps*(1-shock/100)) for shock in (0,30,50,70)}


def filing(cik, row):
    acc = row["accn"]
    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", acc):
        raise Missing("documento no identificado")
    return dict(form=row["form"], filed=row["filed"], start=row["start"], end=row["end"],
                source=f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{acc}-index.html")


def analyze(symbol, data, ref, market):
    cik = CIK[symbol]
    if int(data["cik"]) != cik:
        raise Missing("identidad SEC incorrecta")
    facts = data["facts"]["us-gaap"]
    parts = periods(facts,ref)
    latest = parts[0][0]
    cap_tag = ASSETS if symbol in {"AMZN","NVDA"} else PPE
    cfo, capex = [combined(facts,k,parts) for k in (CFO,cap_tag)]
    if cfo is None or capex is None:
        # Conservar el acumulado declarado sin mezclar etiquetas de inversión entre ejercicios.
        op, inv = get(facts,CFO,latest), get(facts,cap_tag,latest)
        if op is None or inv is None or inv < 0:
            raise Missing("inversión y flujo sin base común")
        return dict(reason="solo acumulado fiscal, sin base anual común", period_end=latest["end"],
                    inputs=[filing(cik,latest)], fiscal_ytd=dict(cfo=op,capex=inv,fcf=op-inv))
    if any(get(facts,cap_tag,r) < 0 for r,_ in parts) or capex < 0:
        raise Missing("inversión incoherente")
    fcf = cfo - capex
    shares = combined(facts, SHARES, parts, "shares", weighted=True)
    eps = combined(facts, EPS, parts, "USD/shares")
    # Ante una reexpresión no conciliada, conservar solo los agregados en USD.
    per_share_note = None
    split_dates = market.get("split_dates")
    if (symbol == "SNDK" and ref >= SPLIT and date.fromisoformat(latest["filed"]) < SPLIT
            and split_dates == [str(SPLIT)]):
        shares = shares*8 if shares else None
        eps = eps/8 if eps is not None else None
        per_share_note = "8:1 · " + SPLIT_DOC
    elif split_dates is None or split_dates or (symbol == "SNDK" and ref >= SPLIT and period(parts[-1][0])[1] < SPLIT):
        shares, eps = None, None
        per_share_note = "precio o desdoblamiento sin conciliar"
    revenue = next((v for tag in ("RevenueFromContractWithCustomerExcludingAssessedTax","Revenues")
                    if (v := combined(facts,tag,parts)) is not None and v>0), None)
    operating = combined(facts,"OperatingIncomeLoss",parts)
    def point(tag):
        return get(facts,tag,latest,instant=True)
    short, long = point("LongTermDebtCurrent"), point("LongTermDebtNoncurrent")
    return dict(period_end=latest["end"], days=sum(days(r)*sign for r,sign in parts),
                inputs=[{**filing(cik,r),"sign":sign, "cfo":get(facts,CFO,r),
                         "capex":get(facts,cap_tag,r)} for r,sign in parts],
                cfo=cfo, capex=capex, capex_tag=cap_tag, fcf=fcf, capex_to_cfo_pct=100*capex/cfo if cfo>0 else None,
                reported_cash=point("CashAndCashEquivalentsAtCarryingValue"), inventory=point("InventoryNet"),
                long_term_debt_incl_current=short+long if None not in (short,long) else None,
                operating_margin_pct=100*operating/revenue if operating is not None and revenue else None,
                eps_proxy=eps, fcf_per_share=fcf/shares if shares and shares > 0 else None,
                shares_note=per_share_note, pe=stress(market.get("raw_close"),eps))


def run(snapshot, loader=fetch):
    day = date.fromisoformat(snapshot["reference"])
    if snapshot["currency"] != "USD" or snapshot["group"] not in ("ia","ampliado"):
        raise ValueError("Se requiere una lectura de IA en USD")
    # Cuatro descargas simultáneas como máximo. Espaciar el inicio de las peticiones.
    lock = Lock()
    previous = 0.0

    def company(symbol):
        nonlocal previous
        if symbol not in CIK:
            return {"reason":"requiere 20-F/6-K y conciliación de divisa o ADR"}
        try:
            if loader is fetch:
                with lock:
                    time.sleep(max(0, .35 - (time.monotonic() - previous)))
                    previous = time.monotonic()
            market = dict(snapshot["rows"].get(symbol,{}))
            if not snapshot["latest"]:
                market.pop("raw_close",None)
            return analyze(symbol,loader(CIK[symbol]),day,market)
        except Missing as error:
            return {"reason":str(error)}
        except Exception as error:
            return {"reason":type(error).__name__}

    universe = FIRST if snapshot["group"] == "ia" else {**FIRST, **MORE}
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = dict(zip(universe, pool.map(company, universe), strict=True))
    return dict(reference=str(day), completed_utc=datetime.now(timezone.utc).isoformat(),
                rows=rows, currency="USD", disclosure_time=None, price_capture=snapshot["completed_utc"],
                publication_rule="filed anterior a sesión, reconstrucción con la versión consultada",
                coverage=sum("fcf" in row for row in rows.values()), expected=len(rows))


def markdown(report):
    def fmt(x, factor=1):
        return "—" if x is None else f"{x/factor:.2f}".replace(".",",")
    lines = ["## Caja y valoración de la cadena de IA", "",
             f"Cierre {report['reference']} · flujo libre disponible para {report['coverage']}/{report['expected']} "
             f"· [SEC](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · "
             f"consulta finalizada {report['completed_utc']}.",
             "", "| Valor | Fin del período | Presentación | CFO M USD | Inversión M USD | FCF M USD | FCF/acción USD | Margen op. % | PER aprox. / BPA −30 / −50 / −70 % |",
             "|---|---|---|---:|---:|---:|---:|---:|---|"]
    for s,r in report["rows"].items():
        if "fiscal_ytd" in r:
            source = r["inputs"][0]
            lines.append(f"| {s} | {r['period_end']} | [{source['filed']}]({source['source']}) | — | — | — | — | — | "
                         f"{r['reason']} · FCF acumulado {fmt(r['fiscal_ytd']['fcf'],1e6)} M USD |")
            continue
        if "reason" in r:
            lines.append(f"| {s} | — | — | — | — | — | — | — | {r['reason']} |")
            continue
        source = r["inputs"][0]
        multiples = " / ".join(fmt(x) for x in r["pe"].values()) if r["pe"] else "—"
        lines.append("| "+" | ".join([s,r["period_end"],f"[{source['filed']}]({source['source']})",
                                     *(fmt(r[k],1e6) for k in ("cfo","capex","fcf")),fmt(r["fcf_per_share"]),
                                     fmt(r["operating_margin_pct"]),multiples])+" |")
    lines += ["", "Últimos cuatro trimestres fiscales aproximados. FCF = caja operativa menos compras de inmovilizado "
              "(activos productivos para AMZN y NVDA). La inversión no se atribuye íntegramente a IA. "
              "Compras financiadas y compromisos futuros requieren revisión aparte.",
              "PER a precio constante, sin estimación cuando el BPA no es positivo o falta un dato. "
              "Los escenarios no son previsiones. Sin validar próximas cuentas, guía y riesgos no hay entrada."]
    lines += [f"- {s} · {r['shares_note']}" for s,r in report["rows"].items() if r.get("shares_note")]
    return lines


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=("ia","ampliado"), default="ia")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    result = run(prices(last_closed_day("GLD",now), now, args.group))
    print(json.dumps(result, indent=2, allow_nan=False, ensure_ascii=False) if args.json else "\n".join(markdown(result)))
