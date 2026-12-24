"""Vista común de agendas oficiales, no confirma que se publicaran los datos."""
import argparse
from datetime import datetime, timedelta, timezone
import json

from calendario_bce import agenda_bce, descargar_bce
from calendario_bls import NY, agenda, descargar
from calendario_census import agenda_census, descargar_census
from calendario_fed_g17 import agenda_g17, descargar_g17


def _ics(fuente, desde, dias):
    result = agenda(descargar(fuente), desde, dias, fuente)
    return [{
        **result,
        "capturado_utc": datetime.now(timezone.utc).isoformat(),
    }]


def _fed(desde, dias):
    first = desde.astimezone(NY).date().replace(day=1)
    last = (desde + timedelta(days=dias, microseconds=-1)).astimezone(NY).date().replace(day=1)
    docs = []
    while first <= last:
        texto = descargar_g17(first)
        docs.append({
            **agenda_g17(texto, first, incluir_fomc=True, incluir_h41=True),
            "mes_calendario_nueva_york": first.strftime("%Y-%m"),
            "capturado_utc": datetime.now(timezone.utc).isoformat(),
        })
        first = (first + timedelta(days=32)).replace(day=1)
    return docs


def _bce(desde, dias):
    texto = descargar_bce()
    return [agenda_bce(texto, datetime.now(timezone.utc))]


def _census(desde, dias):
    texto = descargar_census()
    return [agenda_census(texto, datetime.now(timezone.utc))]


def agenda_macro(desde, dias, *, loaders=None):
    if desde.utcoffset() is None or type(dias) is not int or not 1 <= dias <= 14:
        raise ValueError("Se requiere una hora con zona y un plazo de 1 a 14 días")
    if loaders is None:
        loaders = {
            "bls": lambda a, d: _ics("bls", a, d),
            "bea": lambda a, d: _ics("bea", a, d),
            "fed_g17": _fed,
            "bce": _bce,
            "census_ventas": _census,
        }
    desde = desde.astimezone(timezone.utc)
    hasta = desde + timedelta(days=dias)
    fuentes, events = {}, []
    for source, loader in loaders.items():
        try:
            docs = loader(desde, dias)
            if not docs:
                raise ValueError("Sin documento verificable")
            selected = []
            for doc in docs:
                for event in doc["eventos"]:
                    stamp = datetime.fromisoformat(event["hora_programada_utc"])
                    if stamp.utcoffset() != timedelta(0):
                        raise ValueError("Hora UTC no explícita")
                    if desde <= stamp < hasta:
                        selected.append((stamp, {**event, "origen": source, "fuente": doc["fuente"]}))
        except (OSError, ValueError) as error:
            fuentes[source] = {"estado": "no_verificada", "motivo": str(error)}
            continue
        fuentes[source] = {
            "estado": "consultada",
            "documentos": [{key: value for key, value in doc.items() if key != "eventos"} for doc in docs],
        }
        events.extend(selected)
    n = sum(item["estado"] == "consultada" for item in fuentes.values())
    return {
        "estado": "sin_fuentes" if n == 0 else "parcial" if n < len(fuentes) else "fuentes_consultadas",
        "desde_utc": desde.isoformat(),
        "hasta_utc_exclusiva": hasta.isoformat(),
        "tipo_horas": "programadas_sujetas_a_cambios",
        "fuentes": fuentes,
        "eventos": [event for _, event in sorted(events, key=lambda x: (x[0], x[1]["origen"]))],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dias", type=int, default=7)
    args = parser.parse_args()
    if not 1 <= args.dias <= 14:
        parser.error("--dias debe estar entre 1 y 14")
    payload = agenda_macro(datetime.now(timezone.utc), args.dias)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return int(payload["estado"] == "sin_fuentes")


if __name__ == "__main__":
    raise SystemExit(main())
