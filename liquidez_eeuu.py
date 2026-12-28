"""Curva y operaciones de liquidez de EE. UU. Contexto de consulta, ajeno a las señales."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal
from html import unescape
import json
import re
import sys
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from calendario_radar import NY
from contexto_oficial import capture, amount

CURVE = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
         "?data=daily_treasury_yield_curve&field_tdr_date_value_month=")
PLAN = ("https://www.newyorkfed.org/markets/domestic-market-operations/"
        "monetary-policy-implementation/treasury-securities/treasury-securities-operational-details")
BILLS = "https://markets.newyorkfed.org/api/tsy/all/results/details/last/20.json"
REPO = "https://markets.newyorkfed.org/api/rp/repo/all/results/last/10.json"


def fetch(url):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; Observatorio6plus1/1.0)"})
    with urlopen(request, timeout=9) as res:
        data = res.read(700001)
    if not data or len(data) > 700000:
        raise ValueError("Tamaño inesperado")
    return data


def curve(raw, now):
    root = ElementTree.fromstring(raw)
    if root.findtext("{*}title") != "DailyTreasuryYieldCurveRateData":
        raise ValueError("Curva desconocida")
    today = now.astimezone(NY).date()
    points = {}
    for entry in root.findall(".//{*}properties"):
        key = datetime.fromisoformat(entry.findtext("{*}NEW_DATE")).date()
        if key in points or key > today or key.weekday() > 4:
            raise ValueError("Fecha inválida")
        values = [Decimal(entry.findtext("{*}BC_" + str(n) + "YEAR")) for n in (2, 5, 10)]
        if not all(v.is_finite() and -10 <= v <= 50 and v*100 == int(v*100) for v in values):
            raise ValueError("Tipo inválido")
        points[key] = values
    last = max(points)
    if (today-last).days > 5:
        raise ValueError("Curva atrasada")
    two, five, ten = points[last]
    return {"date": str(last), "rates_pct": [str(v) for v in points[last]],
            "10y_5y_bp": int((ten-five)*100), "10y_2y_bp": int((ten-two)*100)}


def purchases(raw, now):
    # Leer solo el período cuya frase completa y unidades resulten reconocibles.
    today = now.astimezone(NY).date()
    periods = []
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", raw.decode("utf-8"), flags=re.I|re.S):
        cells = [" ".join(unescape(re.sub(r"<[^>]*>", " ", s)).split())
                 for s in re.findall(r"<td\b[^>]*>(.*?)</td>", row, flags=re.I|re.S)]
        if len(cells) < 2:
            continue
        dates = re.fullmatch(r"(\d+/\d+/\d{4})\s*-\s*(\d+/\d+/\d{4})", cells[0])
        if not dates:
            continue
        start, end = [datetime.strptime(s, "%m/%d/%Y").date() for s in dates.groups()]
        if not start <= today <= end:
            continue
        values = re.fullmatch(
            r"The Desk plans to conduct approximately \$(\d+(?:\.\d+)?) billion in reinvestment purchases "
            r"and (?:an additional approximately \$(\d+(?:\.\d+)?) billion in|no) "
            r"reserve management purchases over the noted monthly period\.", cells[1])
        if values is None or not 19 <= (end-start).days <= 42:
            raise ValueError("Programa no conciliado")
        periods.append({"start": str(start), "end": str(end),
                        "reinvest_usd_m": str(Decimal(values[1])*1000),
                        "reserves_usd_m": str(Decimal(values[2] or "0")*1000)})
    active, = periods
    return active


def dollars(x):
    if type(x) is int and x >= 0:
        return x
    if isinstance(x,str) and re.fullmatch(r"[0-9]{1,16}", x):
        return int(x)
    raise ValueError("Importe sin verificar")


def results(raw, now, repo):
    """Una fila por adjudicación. Nunca sumar el detalle una segunda vez."""
    data = json.loads(raw)
    rows = data["repo"]["operations"] if repo else data["treasury"]["auctions"]
    seen = set()
    output = []
    for row in rows:
        if repo:
            if row["operationType"] != "Repo" or row["term"] != "Overnight":
                continue
        elif row["operationType"] != "Outright Bill Purchase" or row["operationDirection"] != "P":
            continue
        if row["auctionStatus"] != "Results":
            continue
        key = row["operationId"]
        if not key or key in seen:
            raise ValueError("Operación ausente o repetida")
        seen.add(key)
        day, settlement = (date.fromisoformat(row[k]) for k in ("operationDate","settlementDate"))
        updated = datetime.strptime(row["lastUpdated"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
        end = datetime.fromisoformat(str(day)+"T"+row["closeTime"]).replace(tzinfo=NY)
        if not day <= settlement or not end <= updated <= now:
            raise ValueError("Fecha de resultado inválida")
        detail = row["details"]
        if repo:
            if not (settlement == day < date.fromisoformat(row["maturityDate"])):
                raise ValueError("Vencimiento de repo")
            accepted = dollars(row["totalAmtAccepted"])
            submitted = dollars(row["totalAmtSubmitted"])
            parts = {r["securityType"]: dollars(r["amtAccepted"]) for r in detail}
        else:
            accepted = dollars(row["totalParAmtAccepted"])
            submitted = dollars(row["totalParAmtSubmitted"])
            detail = [r for r in detail if r["inclusionIndicator"] == "I"]
            parts = {r["cusip"]: dollars(r["parAmountAccepted"]) for r in detail}
        if not parts or len(parts) != len(detail) or sum(parts.values()) != accepted or accepted > submitted:
            raise ValueError("Adjudicación sin conciliar")
        output.append(dict(id=key, date=str(day), settlement=str(settlement), close_ny=row["closeTime"],
                           updated=updated.isoformat(), accepted_usd=accepted,
                           maturity=row["maturityDate"] if repo else None))
    output.sort(key=lambda r:(r["date"], r["close_ny"]), reverse=True)
    if not output:
        raise ValueError("No hay resultados válidos")
    age = (now.astimezone(NY).date()-date.fromisoformat(output[0]["date"])).days
    if age > (5 if repo else 21):
        raise ValueError("Sin operación reciente")
    return [r for r in output if r["date"] == output[0]["date"]] if repo else output


def run(now, loader=fetch):
    if now.utcoffset() is None:
        raise ValueError("Consulta sin zona")
    day = now.astimezone(NY).date()
    def load(job):
        url, parser = job
        try:
            return dict(source=url, data=parser(loader(url), now),
                        captured=datetime.now(timezone.utc).isoformat())
        except Exception as error:
            return dict(source=url, error=type(error).__name__)
    jobs = {"curve": (CURVE + day.strftime("%Y%m"), curve), "plan": (PLAN, purchases),
            "repo": (REPO, lambda raw, at: results(raw, at, True)),
            "bills": (BILLS, lambda raw, at: results(raw, at, False))}
    if day.day <= 5:
        last_month = day.replace(day=1) - timedelta(days=1)
        jobs["prior"] = (CURVE + last_month.strftime("%Y%m"), curve)
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        out = dict(zip(jobs, pool.map(load, jobs.values()), strict=True))
    return dict(as_of=now.isoformat(), **out)


def markdown(report):
    def header(name, row):
        return f"- [{name}]({row['source']}) · consulta {capture(row['captured'])} Madrid · "
    def millions(v):
        return amount(Decimal(v)/1000000)
    lines = ["### Curva de tipos y operaciones en EE. UU.", ""]
    row = report["curve"]
    prefix = ""
    if not row.get("data") and report.get("prior",{}).get("data"):
        row = report["prior"]
        prefix = "mes corriente sin verificar, referencia anterior · "
    if c := row.get("data"):
        rates = " / ".join(amount(v,signed=True) for v in c["rates_pct"])
        lines.append(header("Tesoro",row) + prefix + f"{c['date']} · 2/5/10 años {rates} % · "
                     f"10 menos 5 años {c['10y_5y_bp']:+d} pb · 10 menos 2 años {c['10y_2y_bp']:+d} pb.")
    else:
        lines.append("- Curva del Tesoro · sin verificar.")
    repo = report["repo"]
    if windows := repo.get("data"):
        detail = " · ".join(f"{r['close_ny']} NY, {millions(r['accepted_usd'])} M USD "
                            f"(vence {r['maturity']})" for r in windows)
        lines.append(header("Repos a un día",repo) + f"{windows[0]['date']} · ventanas publicadas · "
                     f"{detail}. Puede incluir ejercicios técnicos.")
    else:
        lines.append("- Repos a un día · sin verificar.")
    plan = report["plan"]
    p = plan.get("data")
    if p:
        lines.append(header("Plan de la Fed de Nueva York",plan) + f"{p['start']} a {p['end']} · aprox. "
                     f"{amount(p['reinvest_usd_m'])} M USD de reinversión y "
                     f"{amount(p['reserves_usd_m'])} M USD para gestionar reservas.")
    else:
        lines.append("- Programa de compras · sin verificar.")
    bills = report["bills"]
    if ops := bills.get("data"):
        latest = ops[0]
        msg = (header("Compras de letras",bills) + f"última adjudicación observada {latest['date']} · "
               f"{millions(latest['accepted_usd'])} M USD nominales · fecha de liquidación {latest['settlement']}.")
        if p:
            relevant = [r for r in ops if p["start"] <= r["date"] <= p["end"]]
            if relevant:
                total = sum(r["accepted_usd"] for r in relevant)
                msg += (f" En el período del plan, {len(relevant)} adjudicaciones observadas "
                        f"por {millions(total)} M USD, incluida la última. Sin desglose por finalidad.")
        lines.append(msg)
    else:
        lines.append("- Compras de letras · sin verificar.")
    return lines + ["", "Fechas de operación en Nueva York. Ventana limitada, sin garantía de cobertura diaria. "
                    "Los repos son temporales. Las compras brutas no cuantifican la inyección neta ni demuestran QE. "
                    "La pendiente de la curva aislada no confirma recesión. SOFR y EFFR se muestran en Financiación."]


if __name__ == "__main__":
    report = run(datetime.now(timezone.utc))
    print(json.dumps(report, ensure_ascii=False) if sys.argv[1:] == ["--json"] else "\n".join(markdown(report)))
