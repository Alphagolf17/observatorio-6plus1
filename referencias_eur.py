"""Normaliza referencias Xetra en EUR a partir de un CSV autorizado local."""
import argparse
import csv
import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

LISTADOS = {
    ("IE000XZSV718", "XETR"): (
        "SPYL", "https://live.deutsche-boerse.com/en/etf/state-street-spdr-s-p-500-ucits-etf-acc?mic=XETR",
    ),
    ("IE00B5BMR087", "XETR"): (
        "SXR8", "https://live.deutsche-boerse.com/en/etf/ishares-core-s-p-500-ucits-etf-usd-acc?mic=XETR",
    ),
}
COLUMNAS = (
    "isin", "mic", "moneda", "tipo", "precio", "observado_en", "recibido_en",
    "retraso_nominal_min", "fuente_url",
)
FORMATO_FECHA = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})\Z"
)


def utc(valor):
    if not FORMATO_FECHA.fullmatch(valor):
        raise ValueError("fecha ISO 8601 con hora, segundos y zona explícita requerida")
    return datetime.fromisoformat(valor.replace("Z", "+00:00")).astimezone(timezone.utc)


def iso(fecha):
    return fecha.isoformat().replace("+00:00", "Z")


def normalizar(filas, ahora, max_antiguedad_min):
    if ahora.utcoffset() is None or max_antiguedad_min <= 0:
        raise ValueError("fecha de referencia con zona y antigüedad máxima positiva requeridas")
    ultimos = {}
    vistos = {}
    for linea, fila in enumerate(filas, 2):
        try:
            if set(fila) != set(COLUMNAS) or any(v is None or not isinstance(v, str) for v in fila.values()):
                raise ValueError("columnas incompletas o adicionales")
            clave = (fila["isin"], fila["mic"])
            if clave not in LISTADOS or fila["moneda"] != "EUR":
                raise ValueError("ISIN, plaza o moneda no admitidos en el piloto")
            if fila["tipo"] not in {"ultima_operacion", "cierre"}:
                raise ValueError("no se admite NAV, bid/ask ni precios convertidos")
            valor = fila["precio"]
            if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,12})?", valor) or Decimal(valor) <= 0:
                raise ValueError("precio positivo en base decimal requerido")
            observado = utc(fila["observado_en"])
            recibido = utc(fila["recibido_en"])
            if not observado <= recibido <= ahora:
                raise ValueError("se requiere observado_en <= recibido_en <= as_of")
            demora = fila["retraso_nominal_min"]
            if demora and not re.fullmatch(r"[0-9]{1,5}", demora):
                raise ValueError("retraso nominal no válido")
            fuente = urlsplit(fila["fuente_url"])
            if fuente.scheme != "https" or not fuente.hostname or fuente.username or fuente.password or fuente.query or fuente.fragment:
                raise ValueError("fuente HTTPS requerida, sin credenciales ni parámetros")
            punto = {
                "tipo": fila["tipo"],
                "precio": format(Decimal(valor).normalize(), "f"),
                "observado_en_utc": iso(observado),
                "recibido_en_utc": iso(recibido),
                "retraso_nominal_min": int(demora) if demora else None,
                "fuente_url": fila["fuente_url"],
            }
            anterior = vistos.get((clave, observado))
            if anterior is not None:
                if any(anterior[k] != punto[k] for k in ("precio", "tipo", "fuente_url", "retraso_nominal_min")):
                    raise ValueError("valores incompatibles para el mismo instrumento y hora")
                if utc(anterior["recibido_en_utc"]) <= recibido:
                    continue
            vistos[clave, observado] = punto
            if clave not in ultimos or observado >= ultimos[clave][0]:
                ultimos[clave] = observado, punto
        except ValueError as exc:
            raise ValueError(f"fila {linea}: {exc}") from exc

    referencias = []
    for (isin, mic), (ticker, ficha) in LISTADOS.items():
        registro = ultimos.get((isin, mic))
        estado = "sin_dato"
        punto = None
        edad = None
        if registro:
            observado, punto = registro
            tiempo = ahora - observado
            edad = int(tiempo.total_seconds())
            estado = "antigua" if tiempo > timedelta(minutes=max_antiguedad_min) else "disponible"
        referencias.append({
            "isin": isin, "mic": mic, "ticker": ticker, "moneda": "EUR",
            "ficha_mercado": ficha, "uso": "referencia_no_ejecucion",
            "estado": estado, "antiguedad_segundos": edad, "cotizacion": punto,
        })
    return {
        "version": 1, "as_of_utc": iso(ahora.astimezone(timezone.utc)),
        "max_antiguedad_min": max_antiguedad_min,
        "referencias": referencias,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="fichero local con derecho de uso")
    parser.add_argument("--as-of", help="hora de corte ISO 8601, por defecto UTC actual")
    parser.add_argument("--max-antiguedad-min", type=int, default=60)
    args = parser.parse_args()
    try:
        ahora = utc(args.as_of) if args.as_of else datetime.now(timezone.utc)
        if args.csv is None:
            resultado = normalizar([], ahora, args.max_antiguedad_min)
        else:
            with args.csv.open(encoding="utf-8-sig", newline="") as fichero:
                lector = csv.DictReader(fichero, strict=True)
                if tuple(lector.fieldnames or ()) != COLUMNAS:
                    raise ValueError("cabecera CSV no válida")
                resultado = normalizar(lector, ahora, args.max_antiguedad_min)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"Importación rechazada: {exc}\n")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
