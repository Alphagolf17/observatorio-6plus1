"""Descubre publicaciones de canales verificados; nunca extrae tesis ni subtítulos."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.request import HTTPRedirectHandler, Request, build_opener
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET

from registro_analistas import VIDEO_ID, instante, registro

CANALES = {
    "cava": "UCvCCLJkQpRg0NdT3zNcI08A",
    "pizarra": "UCEXbEm8RUvRkKUEo2RjKd9w",
}
BASE = "https://www.youtube.com/feeds/videos.xml?channel_id="
NS = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
MAX_BYTES = 512 * 1024


class SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def descargar(url):
    request = Request(url, headers={"Accept": "application/atom+xml, application/xml, text/xml"})
    with build_opener(SinRedirecciones()).open(request, timeout=8) as response:
        return response.read(MAX_BYTES + 1)


def leer(datos, analista, captura, ventana_dias):
    if len(datos) > MAX_BYTES:
        raise ValueError("El feed excede el límite")
    xml = datos.decode("utf-8-sig")
    if "\x00" in xml or re.search(r"<!\s*(DOCTYPE|ENTITY)\b", xml, re.IGNORECASE):
        raise ValueError("Solo se admite Atom UTF-8 sin DTD")
    root = ET.fromstring(xml)
    if root.tag != f"{{{NS['atom']}}}feed":
        raise ValueError("La fuente no es Atom")
    expected = CANALES[analista]
    declared = root.findtext("yt:channelId", namespaces=NS)
    entries = root.findall("atom:entry", NS)
    if (declared is not None and declared != expected) or (declared is None and not entries):
        raise ValueError("Canal de origen incompatible o no verificable")
    by_url = {}
    for entry in entries:
        found = entry.findtext("yt:channelId", namespaces=NS)
        video = entry.findtext("yt:videoId", "", namespaces=NS)
        published = entry.findtext("atom:published", namespaces=NS)
        title = entry.findtext("atom:title", "", namespaces=NS)
        if found != expected or not VIDEO_ID.fullmatch(video):
            raise ValueError("Una publicación no corresponde al canal")
        # No usar 'updated' (ediciones del título no son vídeos nuevos).
        publication = instante(published)
        if publication > captura or publication < captura - timedelta(days=ventana_dias):
            continue
        row = dict(analista=analista, url=f"https://www.youtube.com/watch?v={video}",
                   titulo=" ".join(title.split()), publicado_en=publication.isoformat(),
                   capturado_en=captura.isoformat(), evidencia="solo_metadatos")
        registro(row)
        if row["url"] in by_url and by_url[row["url"]] != row:
            raise ValueError("El mismo vídeo aparece con metadatos incompatibles")
        by_url[row["url"]] = row
    return sorted(by_url.values(), key=lambda row: (row["publicado_en"], row["url"]), reverse=True)


def consulta(analista, ahora, dias, fetch):
    url = BASE + CANALES[analista]
    try:
        datos = fetch(url)
        rows = leer(datos, analista, ahora, dias)
    except (OSError, ValueError, ET.ParseError) as error:
        return {"fuente": url, "estado": "feed_no_verificado",
                "detalle": type(error).__name__, "publicaciones": []}
    return {"fuente": url, "estado": "metadatos" if rows else "sin_novedad_en_feed",
            "publicaciones": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dias", type=int, default=3)
    parser.add_argument("--ndjson", action="store_true", help="solo entradas aptas para registro_analistas")
    cfg = parser.parse_args()
    if not 1 <= cfg.dias <= 30:
        parser.error("--dias debe estar entre 1 y 30")
    now = datetime.now(timezone.utc)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = dict(zip(CANALES, pool.map(lambda key: consulta(key, now, cfg.dias, descargar), CANALES)))
    if cfg.ndjson:
        for author, data in results.items():
            print(f"{author}: {data['estado']}", file=sys.stderr)
            for row in data["publicaciones"]:
                print(json.dumps(row, ensure_ascii=False))
    else:
        print(json.dumps({"as_of_utc": now.isoformat(), "canales": results}, indent=2, ensure_ascii=False))
    return 2 if all(v["estado"] == "feed_no_verificado" for v in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
