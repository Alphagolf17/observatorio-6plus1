"""Consulta los balances decenales publicados en la web del Banco de Japón."""
import argparse
import json
import re
from datetime import datetime, timezone
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from lxml import html

ORIGIN = "https://www.boj.or.jp"
DIRECTORY = "/en/statistics/boj/other/acmai/release"
TOKYO = ZoneInfo("Asia/Tokyo")


def _text(node):
    return " ".join(node.text_content().split())


def _date(value):
    month, rest = value.strip().split(maxsplit=1)
    if month == "Sept.":
        month = "Sep."
    fmt = "%b." if month.endswith(".") else "%B"
    return datetime.strptime(f"{month} {rest}", fmt + " %d, %Y").date()


def releases(document, year, as_of):
    """Selecciona enlaces únicamente de la tabla oficial y comprueba sus fechas."""
    tree = html.fromstring(document)
    caption = f"Table : Bank of Japan Accounts (Every Ten Days) {year}"
    tables = [t for t in tree.xpath("//table[caption]")
              if _text(t.find("caption")) == caption]
    if len(tables) != 1:
        raise ValueError("No hay un índice oficial de balances inequívoco")
    by_date = {}
    for row in tables[0].xpath("./tbody/tr"):
        cells = row.findall("td")
        if len(cells) != 2 or len(cells[1].xpath("./a[@href]")) != 1:
            raise ValueError("Fila inesperada en el índice del Banco de Japón")
        published, observed = map(_date, map(_text, cells))
        link = cells[1].find("a").get("href")
        expected = f"{DIRECTORY}/{year}/ac{observed:%y%m%d}.htm"
        if observed.year != year or link != expected or observed > published or observed in by_date:
            raise ValueError("Enlace o fechas del Banco de Japón incoherentes")
        by_date[observed] = (observed, published, ORIGIN + expected)
    return sorted((entry for entry in by_date.values() if entry[1] <= as_of), reverse=True)


def statement(document, entry, retrieved_at):
    observed, published, source = entry
    if retrieved_at.utcoffset() is None or published > retrieved_at.astimezone(TOKYO).date():
        raise ValueError("Captura no posterior a la fecha publicada")
    tree = html.fromstring(document)
    titles = tree.xpath("//h1")
    match = re.fullmatch(r"Bank of Japan Accounts \(([^()]+)\)", _text(titles[0])) if len(titles) == 1 else None
    if not match or _date(match.group(1)) != observed:
        raise ValueError("La fecha del balance no coincide con el índice")
    names = ("Assets (thousand yen)", "Liabilities and Net Assets (thousand yen)")
    totals = []
    for name in names:
        matching = [t for t in tree.xpath("//table[caption]") if _text(t.find("caption")) == name]
        if len(matching) != 1:
            raise ValueError("Tabla de balance o unidad inesperada")
        cells = [r.find("td") for r in matching[0].xpath("./tbody/tr[th]")
                 if _text(r.find("th")) == "Total"]
        if len(cells) != 1 or cells[0] is None:
            raise ValueError("Total de balance ausente o duplicado")
        value = _text(cells[0])
        if not re.fullmatch(r"[1-9][0-9]{0,2}(?:,[0-9]{3}){0,5}", value):
            raise ValueError("Total de balance no válido")
        totals.append(int(value.replace(",", "")))
    if totals[0] != totals[1]:
        raise ValueError("El activo no cuadra con el pasivo y el patrimonio")
    return {"source": source, "statement_date": observed.isoformat(),
            "published_date_jst": published.isoformat(), "published_at": None,
            "retrieved_at": retrieved_at.astimezone(timezone.utc).isoformat(),
            "total_assets": totals[0]}


def _download(url):
    with urlopen(url, timeout=15) as result:
        if result.geturl() != url:
            raise ValueError("La página oficial cambió de ubicación")
        document = result.read(1_048_577)
        if len(document) > 1_048_576:
            raise ValueError("Respuesta del Banco de Japón demasiado grande")
        return document, datetime.now(timezone.utc)


def latest():
    as_of = datetime.now(TOKYO).date()
    entries = []
    for year in (as_of.year, as_of.year - 1):
        content, _ = _download(f"{ORIGIN}{DIRECTORY}/{year}/index.htm")
        entries.extend(releases(content, year, as_of))
        if len(entries) >= 2:
            break
    if not entries:
        raise ValueError("No hay balances fechados disponibles")
    result = []
    for entry in entries[:2]:
        body, capture = _download(entry[2])
        result.append(statement(body, entry, capture))
    change = result[0]["total_assets"] - result[1]["total_assets"] if len(result) > 1 else None
    return {"provider": "Banco de Japón", "unit": "JPY thousands",
            "point_in_time_history": False, "latest": result[0],
            "previous": result[1] if len(result) > 1 else None,
            "change_since_previous_statement": change}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(latest(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
