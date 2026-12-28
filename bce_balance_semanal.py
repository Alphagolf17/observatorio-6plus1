"""Consulta descriptiva del activo total semanal del Eurosistema (BCE, ILM)."""
import argparse
import csv
import io
import json
import re
from datetime import date, datetime, timedelta, timezone
from urllib.request import Request, urlopen

SERIES = "ILM.W.U2.C.T000000.Z5.Z01"
SOURCE = f"https://data.ecb.europa.eu/data/datasets/ILM/{SERIES}"
API = ("https://data-api.ecb.europa.eu/service/data/ILM/W.U2.C.T000000.Z5.Z01"
       "?format=csvdata&lastNObservations=4")
METADATA = {"KEY": SERIES, "FREQ": "W", "UNIT": "EUR", "UNIT_MULT": "6",
            "OBS_STATUS": "A", "COLLECTION": "E"}


def normalize(payload, retrieved_at):
    """Normaliza observaciones del BCE sin inferir su fecha real de publicación."""
    if retrieved_at.utcoffset() is None:
        raise ValueError("La captura necesita zona horaria")
    capture = retrieved_at.astimezone(timezone.utc)
    rows = csv.DictReader(io.StringIO(payload))
    required = METADATA.keys() | {"TIME_PERIOD", "OBS_VALUE"}
    fields = rows.fieldnames or []
    if not required <= set(fields) or len(set(fields)) != len(fields):
        raise ValueError("Cabecera del BCE incompleta o duplicada")
    observations = {}
    for row in rows:
        if None in row or any(row.get(k) != v for k, v in METADATA.items()):
            raise ValueError("Serie, unidad o estado no admitido")
        period = row.get("TIME_PERIOD") or ""
        match = re.fullmatch(r"([0-9]{4})-W([0-9]{2})", period)
        if not match:
            raise ValueError("Semana ISO no válida")
        monday = date.fromisocalendar(*map(int, match.groups()), 1)
        if monday > capture.date() or monday in observations:
            raise ValueError("Semana futura o duplicada")
        value = row.get("OBS_VALUE") or ""
        if not re.fullmatch(r"[0-9]{1,14}", value) or int(value) <= 0:
            raise ValueError("Saldo no válido")
        observations[monday] = {"iso_week": period, "total_assets": int(value),
                                "published_at": None}
    if not observations:
        raise ValueError("El BCE no devolvió observaciones")
    last_week = max(observations)
    latest = observations[last_week]
    prior = observations.get(last_week - timedelta(days=7))
    return {"provider": "Banco Central Europeo", "source": SOURCE, "series": SERIES,
            "unit": "EUR millions", "retrieved_at": capture.isoformat(),
            "point_in_time_history": False, "latest": latest,
            "weekly_change": latest["total_assets"] - prior["total_assets"] if prior else None,
            "observations": [observations[week] for week in sorted(observations)]}


def latest(*, summary=False):
    # La síntesis solo consume dos semanas. Mantener cuatro en la consulta completa.
    url = API.replace("lastNObservations=4", "lastNObservations=2") if summary else API
    request = Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; Observatorio6plus1/1.0)"})
    with urlopen(request, timeout=15) as result:
        raw = result.read(131073)
        if len(raw) > 131072:
            raise ValueError("Respuesta del BCE demasiado grande")
        payload = raw.decode("utf-8-sig")
        retrieved_at = datetime.now(timezone.utc)
    return normalize(payload, retrieved_at)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resumen", action="store_true", help="consultar dos semanas para el informe")
    args = parser.parse_args()
    print(json.dumps(latest(summary=args.resumen), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
