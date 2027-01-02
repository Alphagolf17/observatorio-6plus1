"""Cribado temporal posterior al cálculo. Una coincidencia requiere verificación."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from agenda_macro import agenda_macro
from radar_intradia import UTC

FEED = "https://feeds.finance.yahoo.com/rss/2.0/headline?s={}&region=US&lang=en-US"
ALTERNATE = {"ES=F": "SPY", "NQ=F": "QQQ", "^VIX": "SPY", "GC=F": "GLD",
             "CL=F": "USO", "BZ=F": "USO", "^TNX": "IEF", "DX-Y.NYB": "UUP"}


def feed(symbol):
    url = FEED.format(quote(symbol, safe=""))
    with urlopen(Request(url, headers={"User-Agent": "Observatorio6plus1/1.0"}), timeout=5) as r:
        return r.read(300_000)


def references(xml, start, end):
    """Guardar solo la URL pública y la fecha declarada. Nunca seguir los enlaces."""
    if b'<!DOCTYPE' in xml.upper():
        raise ValueError("RSS inválido")
    items = ET.fromstring(xml).findall("./channel/item")
    result = {}
    valid = False
    for item in items:
        try:
            link = urlsplit(item.findtext("link", ""))
            stamp = parsedate_to_datetime(item.findtext("pubDate", ""))
            if (stamp.utcoffset() is None or link.scheme != "https" or not link.hostname
                    or link.username or link.password or len(link.path) > 400):
                continue
            valid = True
            if start <= stamp <= end:
                url = link._replace(query="", fragment="").geturl()
                result[url] = min(result.get(url, end), stamp.astimezone(UTC))
        except (ValueError, TypeError, OverflowError):
            continue
    if not valid:
        raise ValueError("Fuente no verificable")
    return [{"url": k, "publicada_utc": v.isoformat()}
            for k, v in sorted(result.items(), key=lambda p: p[1])]


def screen(episodes, cutoff, feed_loader=feed, calendar=agenda_macro):
    if not episodes:
        return {}
    start = min(datetime.fromisoformat(e["primera_utc"]) for e in episodes) - timedelta(hours=2)
    symbols = {e["inicial"]["simbolo"] for e in episodes}
    channels = {ALTERNATE.get(s, s) for s in symbols}

    def lookup(channel):
        try:
            return references(feed_loader(channel), start, cutoff)
        except Exception:
            return None

    with ThreadPoolExecutor(4) as pool:
        news = dict(zip(channels, pool.map(lookup, channels)))
    try:
        # El calendario incluye horas previstas, aunque la publicación no se confirme.
        scheduled = calendar(start, 1)
        events = [(datetime.fromisoformat(e["hora_programada_utc"]), e["origen"])
                  for e in scheduled["eventos"]]
        source = scheduled["estado"]
    except Exception:
        events, source = [], "sin_fuentes"

    result = {}
    for ep in episodes:
        first = datetime.fromisoformat(ep["primera_utc"])
        window = datetime.fromisoformat(ep["inicial"]["fin_utc"]) - timedelta(
            minutes=ep["inicial"]["min"] + 30)
        symbol = ep["inicial"]["simbolo"]
        channel = ALTERNATE.get(symbol, symbol)
        links = news[channel]
        prior, later = [], []
        for row in links or ():
            stamp = datetime.fromisoformat(row["publicada_utc"])
            if window <= stamp <= first + timedelta(hours=2):
                (prior if stamp <= first else later).append(row)
        agenda = [{"hora_utc": t.isoformat(), "origen": category} for t, category in events
                  if window <= t <= first + timedelta(minutes=10)]
        if prior or agenda:
            status = "coincidencia_previa_o_agenda"
        elif links is None or source == "sin_fuentes":
            status = "cobertura_insuficiente"
        else:
            status = "sin_coincidencia_en_fuentes_consultadas"
        result[ep["id"]] = dict(estado=status, canal_rss=channel, rss_consultado=links is not None,
                                agenda=source, programadas=agenda, previas=prior[-3:],
                                posteriores=later[:3], causalidad="sin_verificar")
    return result
