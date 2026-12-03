"""Informe reproducible de fuentes de analistas desde un registro NDJSON privado."""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

FUENTES = {
    "cava": "https://www.youtube.com/@JoseLuisCavatv",
    "pizarra": "https://www.lapizarradeandres.com/mis-cosas",
}
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
ISO_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)\Z")
BASICOS = {"analista", "url", "titulo", "publicado_en", "capturado_en", "evidencia"}
EVIDENCIAS = {"solo_metadatos", "subtitulos_revisados", "texto_autor_revisado"}


def instante(value):
    if not isinstance(value, str) or not ISO_TIME.fullmatch(value):
        raise ValueError("fecha ISO 8601 con hora y zona, sin inferir horas")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def clave_fuente(url, analista):
    if not isinstance(url, str):
        raise ValueError("URL inválida")
    uri = urlsplit(url)
    if uri.scheme != "https" or uri.username or uri.password or uri.port or not uri.hostname:
        raise ValueError("se requiere un enlace HTTPS público y sin credenciales")
    dominio = uri.hostname
    if dominio in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        if dominio == "youtu.be":
            video = uri.path.strip("/")
        elif uri.path == "/watch":
            ids = parse_qs(uri.query).get("v", [])
            video = ids[0] if len(ids) == 1 else ""
        else:
            video = ""
        if VIDEO_ID.fullmatch(video):
            return f"https://www.youtube.com/watch?v={video}", "video"
    if (analista == "pizarra"
        and dominio == "news.lapizarradeandres.com"
        and re.fullmatch(r"/p/[a-zA-Z0-9_-]+/?", uri.path)):
        return f"https://{dominio}{uri.path.rstrip('/')}", "texto"
    raise ValueError("se necesita un enlace directo a vídeo o edición pública admitida")


def corta(text, maximo):
    if not isinstance(text, str) or not text.strip() or len(text.strip()) > maximo or "\n" in text or "\r" in text:
        raise ValueError("campo de texto vacío, multilínea o demasiado largo")
    return text.strip()


def registro(row):
    if not isinstance(row, dict) or not BASICOS <= row.keys() or set(row) - (BASICOS | {"tesis", "segundo"}):
        raise ValueError("campos del registro no admitidos; no guardar transcripciones")
    analyst = row["analista"]
    evidence = row["evidencia"]
    if not isinstance(analyst, str) or analyst not in FUENTES or not isinstance(evidence, str) or evidence not in EVIDENCIAS:
        raise ValueError("analista o clase de evidencia no admitidos")
    url, kind = clave_fuente(row["url"], analyst)
    published = instante(row["publicado_en"]) if row["publicado_en"] is not None else None
    captured = instante(row["capturado_en"])
    if published is not None and published > captured:
        raise ValueError("publicación posterior a la captura")
    thesis = row.get("tesis")
    seconds = row.get("segundo")
    if evidence == "solo_metadatos":
        if thesis is not None or seconds is not None:
            raise ValueError("un título no permite atribuir tesis")
    else:
        thesis = corta(thesis, 360)
        if evidence == "subtitulos_revisados":
            if kind != "video" or type(seconds) is not int or seconds < 0:
                raise ValueError("los subtítulos necesitan enlace al vídeo y segundo revisado")
        elif kind != "texto" or seconds is not None:
            raise ValueError("se requiere una edición del autor como respaldo del texto")
    return {
        "analista": analyst, "url": url, "titulo": corta(row["titulo"], 240),
        "publicado_en_utc": published.isoformat() if published else None,
        "capturado_en_utc": captured.isoformat(), "evidencia": evidence, "tesis": thesis,
        "enlace_evidencia": f"{url}&t={seconds}s" if seconds is not None else url,
    }


def informe(rows, now, days):
    if now.utcoffset() is None or not 1 <= days <= 90:
        raise ValueError("corte con zona y ventana de 1 a 90 días requeridos")
    now = now.astimezone(timezone.utc)
    latest = {}
    seen = {}
    for number, row in enumerate(rows, 1):
        try:
            item = registro(row)
            captured_at = instante(item["capturado_en_utc"])
            if captured_at > now:
                continue
            key = item["analista"], item["url"]
            record = key, captured_at
            if record in seen and seen[record] != item:
                raise ValueError("capturas incompatibles para la misma pieza y hora")
            seen[record] = item
            previous = latest.get(key)
            if previous is None or captured_at > instante(previous["capturado_en_utc"]):
                latest[key] = item
        except ValueError as exc:
            raise ValueError(f"registro {number}: {exc}") from exc

    boundary = now - timedelta(days=days)
    recent, undated = [], []
    for item in latest.values():
        published = item["publicado_en_utc"]
        if published is None:
            if instante(item["capturado_en_utc"]) >= boundary:
                # Si no se sabe cuándo salió, no atribuirlo al periodo.
                undated.append({**item, "tesis": None, "fecha_publicacion": "no_verificada"})
        elif instante(published) >= boundary:
            recent.append(item)
    recent.sort(key=lambda i: (i["publicado_en_utc"], i["analista"], i["url"]), reverse=True)
    undated.sort(key=lambda i: (i["capturado_en_utc"], i["analista"], i["url"]), reverse=True)
    coverage = {}
    for analyst in FUENTES:
        found = [i for i in recent if i["analista"] == analyst]
        coverage[analyst] = "con_evidencia" if any(i["tesis"] for i in found) else (
            "solo_metadatos" if found else "sin_publicacion_fechada_registrada"
        )
    return {"version": 1, "as_of_utc": now.isoformat(), "ventana_dias": days, "cobertura": coverage,
            "publicaciones": recent, "fecha_no_verificada": undated}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registro", type=Path)
    parser.add_argument("--as-of")
    parser.add_argument("--dias", type=int, default=3)
    args = parser.parse_args()
    try:
        now = instante(args.as_of) if args.as_of else datetime.now(timezone.utc)
        rows = [] if args.registro is None else [
            json.loads(line) for line in args.registro.read_text(encoding="utf-8").splitlines() if line.strip()
        ]
        result = informe(rows, now, args.dias)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Registro rechazado: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
