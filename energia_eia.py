"""Consulta manual de las dos últimas observaciones spot de petróleo EIA.

No futuros, cotización intradía, almacenamiento ni redistribución de tablas.
"""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from html.parser import HTMLParser
import json
import re
from urllib.request import Request, urlopen

BASE = "https://www.eia.gov/dnav/pet/hist/"
SERIES = {
    "RWTC": ("Cushing, OK WTI Spot Price FOB (Dollars per Barrel)", BASE + "RWTCD.htm"),
    "RBRTE": ("Europe Brent Spot Price FOB (Dollars per Barrel)", BASE + "RBRTED.htm"),
}
UNIT = "USD/barril"
LIMIT_BYTES = 2_000_000
HEADER = ["Week Of", "Mon", "Tue", "Wed", "Thu", "Fri"]
MONTHS = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), range(1,13)))
WEEK = re.compile(r"(\d{4}) ([A-Z][a-z]{2})-\s*(\d{1,2}) to ([A-Z][a-z]{2})-\s*(\d{1,2})\Z")
MISSING = {"", "-", "--", "NA", "W"}


def norm(value):
    return " ".join(value.split())


class DailyTable(HTMLParser):
    def __init__(self, title):
        super().__init__(convert_charrefs=True)
        self.expected = title
        self.title = []
        self.in_title = False
        self.match_count = 0
        self.active = False
        self.row = None
        self.cell = None
        self.rows = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "table":
            if self.active:
                raise ValueError("Tabla EIA anidada")
            if norm(dict(attrs).get("summary") or "") == self.expected:
                self.match_count += 1
                self.active = True
        if self.active and tag == "tr":
            self.row = []
        if self.active and tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        if self.active and self.cell is not None:
            self.cell.append(data)
        elif not self.active:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if self.active and tag in ("td", "th") and self.cell is not None:
            self.row.append(norm("".join(self.cell)))
            self.cell = None
        if self.active and tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        if self.active and tag == "table":
            self.active = False


def parse(html, series, captured):
    if captured.utcoffset() is None:
        raise ValueError("Captura sin zona")
    captured = captured.astimezone(timezone.utc)
    title, url = SERIES[series]
    reader = DailyTable(title)
    reader.feed(html)
    reader.close()
    if (reader.match_count != 1 or reader.active or norm("".join(reader.title)) != title
            or not reader.rows or reader.rows[0] != HEADER):
        raise ValueError("Identidad, unidad o frecuencia diaria EIA no verificable")
    page_text = norm(" ".join(reader.text))
    releases = re.findall(r"(?<!Next )Release Date:\s*(\d{1,2}/\d{1,2}/\d{4})\b", page_text)
    if len(releases) > 1:
        raise ValueError("Fecha de release ambigua")
    page_release = datetime.strptime(releases[0], "%m/%d/%Y").date() if releases else None
    if page_release and page_release > captured.date():
        raise ValueError("Release futuro")
    days, values = set(), {}
    for row in reader.rows[1:]:
        if not any(row):
            continue
        if len(row) != 6:
            raise ValueError("Fila diaria EIA incompleta")
        match = WEEK.fullmatch(row[0])
        if not match:
            raise ValueError("Semana EIA no reconocida")
        year, mon, first, end_mon, end_day = match.groups()
        start = date(int(year), MONTHS[mon], int(first))
        end = start + timedelta(days=4)
        if start.weekday() != 0 or (end.month,end.day) != (MONTHS[end_mon],int(end_day)):
            raise ValueError("Fechas de semana EIA incoherentes")
        for i, raw in enumerate(row[1:]):
            day = start + timedelta(days=i)
            if day in days:
                raise ValueError("Fecha EIA duplicada")
            days.add(day)
            if raw in MISSING:
                continue
            if (not re.fullmatch(r"-?\d+(?:\.\d+)?", raw)
                    or day > captured.date() or (page_release and day > page_release)):
                raise ValueError("Valor o fecha de observación EIA incompatible")
            values[day] = Decimal(raw)
    if len(values) < 2:
        raise ValueError("Menos de dos observaciones EIA")
    latest = sorted(values)[-2:]
    return {"series": series, "reference": title, "unit": UNIT, "source": url,
            "captured_at_utc": captured.isoformat(),
            "page_release_date": page_release.isoformat() if page_release else None,
            "published_at_utc": None,  # El sitio declara fecha del release, no hora ni vintage por observación.
            "observations": [{"date": d.isoformat(), "value": str(values[d])} for d in latest],
            "days_between_observations": (latest[-1]-latest[0]).days,
            "latest_age_calendar_days": (captured.date()-latest[-1]).days,
            "change_usd_per_barrel": str(values[latest[-1]]-values[latest[0]])}


def fetch(series):
    url = SERIES[series][1]
    req = Request(url, headers={"User-Agent":"Observatorio-6plus1","Accept":"text/html"})
    with urlopen(req, timeout=15) as response:
        if response.geturl() != url or response.headers.get_content_type() != "text/html":
            raise ValueError("Respuesta EIA de fuente o formato distinto")
        raw = response.read(LIMIT_BYTES + 1)
    if len(raw) > LIMIT_BYTES:
        raise ValueError("Respuesta EIA supera límite")
    return raw.decode("utf-8"), datetime.now(timezone.utc)


def run(*, loader=fetch):
    rows = {}
    for series in SERIES:
        try:
            html, captured = loader(series)
            rows[series] = {"status":"available", **parse(html,series,captured)}
        except (OSError, ValueError, TypeError, KeyError, ArithmeticError, AttributeError) as err:
            rows[series] = {"status":"unavailable","source":SERIES[series][1],
                            "reason":type(err).__name__}
    spread = None
    if all(r["status"]=="available" for r in rows.values()):
        w, b = [rows[k]["observations"][-1] for k in ("RWTC","RBRTE")]
        if w["date"] == b["date"]:
            spread = {"date":w["date"],"brent_minus_wti_usd_per_barrel":
                      str(Decimal(b["value"])-Decimal(w["value"]))}
    return {"coverage":sum(r["status"]=="available" for r in rows.values()),
            "expected":len(SERIES),"series":rows,"same_date_difference":spread,
            "limitations":"Spot FOB EIA, no futuros, cotización intradía ni ETF XLE. "
                          "Fechas de observación y release de página; no hora efectiva por dato. "
                          "Diferencia entre últimas observaciones, no necesariamente días consecutivos. "
                          "Comparación de misma fecha no certifica simultaneidad. Sin flujo, causalidad ni señal.",
            "reuse":"Consulta privada efímera; no redistribuir tablas. https://www.eia.gov/about/copyrights_reuse.php"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    result = run()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["coverage"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
