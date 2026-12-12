"""Balance mensual del PBoC; consulta descriptiva, sin datos PIT ni redistribución."""
import json
import re
from argparse import ArgumentParser
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen
from zoneinfo import ZoneInfo


HOST = "https://www.pbc.gov.cn"
INDEX = HOST + "/diaochatongjisi/116219/116319/{year}ntjsj/hbtjgl/index.html"
TITLE = "Balance Sheet of Monetary Authority"
UNIT = "Unit: 100 Million Yuan"
CAP = 2_000_000


def clean(text):
    return " ".join(text.split())


class Rows(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.rows = []
        self.row = self.cell = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = ([], [])
        elif tag in {"td", "th"} and self.row is not None:
            self.cell = []
        elif tag == "a" and self.row is not None:
            self.row[1].append(dict(attrs).get("href", ""))
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self.cell is not None:
            self.row[0].append(clean("".join(self.cell)))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = self.cell = None


def official_table_url(index_html):
    links = []
    for cells, hrefs in Rows(index_html).rows:
        if not any(cell.endswith(TITLE) for cell in cells):
            continue
        for href in hrefs:
            url = urljoin(HOST, href)
            path = urlsplit(url)
            if (path.scheme, path.netloc, path.query, path.fragment) == ("https", "www.pbc.gov.cn", "", "") and re.fullmatch(
                r"/diaochatongjisi/attachDir/\d{4}/\d{2}/\d+\.htm", path.path
            ):
                links.append(url)
    if len(links) != 1:
        raise ValueError("No hay un único HTML oficial para el balance del PBoC")
    return links[0]


def observations(html, year, cutoff):
    rows = [cells for cells, _ in Rows(html).rows]
    if sum(TITLE in row for row in rows) != 1 or sum(UNIT in row for row in rows) != 1:
        raise ValueError("Título o unidad inesperados")
    expected = [f"{year}.{m:02}" for m in range(1, 13)]
    head = [row for row in rows if row and row[0].endswith(" Item")]
    if len(head) != 1 or head[0][1:] not in (expected, expected + [""]):
        raise ValueError("Calendario mensual inesperado")

    def field(name):
        matches = [row[1:] for row in rows if row and row[0].endswith(" " + name)]
        if len(matches) != 1 or len(matches[0]) not in (12, 13) or any(matches[0][12:]):
            raise ValueError(f"Fila mensual inválida: {name}")
        return matches[0][:12]

    out = {}
    for period, assets, liabilities in zip(expected, field("Total Assets"), field("Total Liabilities")):
        if not assets and not liabilities:
            continue
        if period >= cutoff or not all(re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", v) for v in (assets, liabilities)):
            raise ValueError(f"Mes no cerrado o saldo incompleto: {period}")
        if Decimal(assets) <= 0 or Decimal(assets) != Decimal(liabilities):
            raise ValueError(f"El balance no cuadra: {period}")
        out[period.replace(".", "-")] = Decimal(assets) * 100
    return out


def download(url):
    with urlopen(url, timeout=15) as response:
        if response.geturl() != url:
            raise ValueError("Redirección inesperada en el sitio oficial")
        body = response.read(CAP + 1)
        if len(body) > CAP:
            raise ValueError("Respuesta demasiado grande")
        charset = response.headers.get_content_charset()
    if not charset:
        prefix = body[:4096].decode("ascii", "ignore")
        declared = re.search(r"charset\s*=\s*['\"]?([\w-]+)", prefix, re.I)
        charset = declared[1] if declared else "utf-8"
    return body.decode("gb18030" if charset.lower() in {"gb2312", "gbk"} else charset)


def latest(year, now, fetch=download):
    index = INDEX.format(year=year)
    source = official_table_url(fetch(index))
    values = observations(fetch(source), year, now.astimezone(ZoneInfo("Asia/Shanghai")).strftime("%Y.%m"))
    if not values:
        raise ValueError("No hay observaciones publicadas en el año seleccionado")
    period = max(values)
    observed_year, month = map(int, period.split("-"))
    prev_month = f"{observed_year - (month == 1)}-{month - 1 or 12:02}"
    value = values[period]
    prev = values.get(prev_month)
    return {
        "serie": "PBoC: activo total de la autoridad monetaria",
        "periodo": period,
        "frecuencia": "mensual",
        "unidad": "millones de CNY",
        "valor": format(value.normalize(), "f"),
        "variacion_mes_anterior": format((value - prev).normalize(), "f") if prev is not None else None,
        "fecha_publicacion": None,
        "fuente": source,
        "indice_fuente": index,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    parser.add_argument("--year", type=int, default=now.year)
    args = parser.parse_args()
    if not 2000 <= args.year <= now.year:
        parser.error("Año fuera de rango")
    try:
        record = latest(args.year, now)
    except (OSError, ValueError, LookupError) as error:
        parser.exit(1, f"No se pudo verificar el balance del PBoC: {error}\n")
    record["capturado_utc"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
