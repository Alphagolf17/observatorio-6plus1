"""Publicaciones y posicionamiento al consultar. No forman parte de la señal de cierre."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from contexto_oficial import capture
from calendario_radar import NY

FEED = "https://www.federalreserve.gov/feeds/press_monetary.xml"
RELEASE = r"https://www\.federalreserve\.gov/newsevents/pressreleases/monetary(\d{8})[a-z]\.htm"
SOURCES = {
    "Fed": ("actividad_oficial.py", "--fed"),
    "Tesoro": ("calendario_tesoro.py", "--dias", "7"),
    "CFTC": ("cftc_btc_tff.py",),
    "Liquidez": ("liquidez_eeuu.py", "--json"),
}


def releases(xml, now):
    """Última publicación por categoría. Excluye actas sobre la tasa de descuento."""
    latest = {}
    for item in ET.fromstring(xml).findall("./channel/item"):
        title = (item.findtext("title") or "").lower()
        if "issues fomc statement" in title:
            label = "Comunicado FOMC"
        elif "minutes of the federal open market committee" in title:
            label = "Actas FOMC"
        elif "economic projections" in title and "fomc" in title:
            label = "Proyecciones"
        else:
            continue
        url = item.findtext("link") or ""
        matched = re.fullmatch(RELEASE, url)
        if not matched:
            continue
        stamp = parsedate_to_datetime(item.findtext("pubDate"))
        if (stamp.utcoffset() is None or not now - timedelta(days=120) <= stamp <= now
                or stamp.astimezone(NY).strftime("%Y%m%d") != matched[1]):
            continue
        if label not in latest or stamp > latest[label][0]:
            latest[label] = stamp, url
    if not latest:
        raise ValueError("Sin publicaciones recientes")
    return {"captured": now.isoformat(), "items": [
        {"category": key, "published": stamp.isoformat(), "link": url}
        for key, (stamp, url) in sorted(latest.items(), key=lambda p: p[1][0], reverse=True)
    ]}


def fed(data):
    items = [f"[{r['category']}]({r['link']}) · {capture(r['published'])}" for r in data["items"]]
    return ["- Fed · " + " · ".join(items) + f". Consulta {capture(data['captured'])}.",
            "  Horas de publicación en Madrid. El calendario futuro figura en la agenda."]


def cftc(data):
    first, prev = data["observations"]
    stamp = datetime.fromisoformat(data["captured_at_utc"])
    age = (stamp.date() - date.fromisoformat(first["position_date"])).days
    if not 0 <= age <= 14:
        return [f"- CFTC · dato fuera de ventana ({first['position_date']})."]
    change = first["net_contracts"] - prev["net_contracts"]
    return [f"- [CFTC]({data['source']}) · futuros estándar de BTC en CME al {first['position_date']}. "
            f"Fondos apalancados · posición neta {first['net_contracts']:+d} contratos "
            f"({change:+d} desde {prev['position_date']}). Interés abierto {first['open_interest_contracts']}. "
            f"Consulta {capture(data['captured_at_utc'])} Madrid. Publicación sin hora confirmada. "
            "No mide compras al contado ni identifica a los compradores."]


def treasury(data):
    now = datetime.fromisoformat(data["capturado_utc"])
    auctions = [r for r in data["eventos"] if r["tipo"] == "cierre_subasta_competitiva"
                and r["fecha_nueva_york"] >= now.astimezone(NY).date().isoformat()
                and (not r["hora_programada_utc"] or datetime.fromisoformat(r["hora_programada_utc"]) >= now)]
    auctions.sort(key=lambda r: (r["fecha_nueva_york"], r["hora_programada_utc"] or "~", r["cusip"]))
    status = "parcial" if data["estado"] != "fuentes_consultadas" else "ambas fuentes consultadas"
    lines = [f"- Tesoro de EE. UU. · subastas en siete días desde {data['desde_fecha_nueva_york']} (Nueva York). "
             f"Consulta {capture(data['capturado_utc'])} Madrid · {status}. "
             f"Con fecha en la ventana · {len(auctions)}. Se muestran hasta cinco."]
    for row in auctions[:5]:
        when = (capture(row["hora_programada_utc"]) + " Madrid" if row["hora_programada_utc"] else
                row["fecha_nueva_york"] + " Nueva York, sin hora confirmada")
        name = re.sub(r"[^a-zA-Z0-9 ./%-]", "", row["valor"])[:60]
        tag = ("[anunciada](" + row["anuncio_oficial"] + ")" if row["estado"] == "anunciado"
               else "tentativa")
        lines.append(f"  - {when} · {name} · {row['cusip']} · {tag}")
    return lines + ["", "Una subasta prevista no acredita colocación de deuda ni inyección de liquidez."]


def query(label):
    script, *args = SOURCES[label]
    job = subprocess.run([sys.executable, str(Path(__file__).with_name(script)), *args],
                         check=True, timeout=22, capture_output=True)
    return json.loads(job.stdout)


def context(loader=query):
    def load(label):
        try:
            if label == "Liquidez":
                from liquidez_eeuu import markdown
                return ["", *markdown(loader(label))]
            return {"Fed": fed, "Tesoro": treasury, "CFTC": cftc}[label](loader(label))
        except Exception:
            return [f"- {label} · sin verificar."]

    lines = ["## Comunicados, subastas y posiciones · información al consultar", ""]
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        for group in pool.map(load, ("Fed", "CFTC", "Tesoro", "Liquidez")):
            lines.extend(group)
    return lines


if __name__ == "__main__":
    if sys.argv[1:] == ["--fed"]:
        with urlopen(Request(FEED, headers={"User-Agent": "Mozilla/5.0 (compatible; Observatorio6plus1/1.0)"}), timeout=12) as res:
            xml = res.read(250_000)
        print(json.dumps(releases(xml, datetime.now(timezone.utc))))
    else:
        print("\n".join(context()))
