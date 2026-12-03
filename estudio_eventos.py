"""Compara precios antes y después de un evento; no estima causalidad."""
import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit


def instante(text):
    t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if t.utcoffset() is None:
        raise ValueError("Se necesita fecha y hora con zona")
    return t.astimezone(timezone.utc)


def fuente(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("Fuente HTTPS sin credenciales necesaria")
    return url


def marca(row, reference):
    llave = (row["serie"], row["plaza"], row["moneda"], row["tipo"])
    if llave != reference:
        raise ValueError("No se comparan instrumentos, plazas, divisas o tipos de precio distintos")
    value = Decimal(str(row["valor"]))
    if not value.is_finite() or value <= 0:
        raise ValueError("Precio positivo finito necesario")
    fuente(row["fuente"])
    return instante(row["hora"]), value


def medir(evento, antes, despues, control_siguiente=None, anterior_ancla=None):
    if evento["clase"] not in {"declaracion", "anuncio_medida", "entrada_en_vigor", "tesis_publicada"}:
        raise ValueError("Clase de evento no reconocida")
    fuente(evento["fuente"])
    time = instante(evento["hora"])
    reference = tuple(antes[k] for k in ("serie", "plaza", "moneda", "tipo"))
    if reference[-1] not in {"cierre_diario", "intradia"}:
        raise ValueError("Tipo de precio no reconocido")
    a, pa = marca(antes, reference)
    b, pb = marca(despues, reference)
    if not a < time < b:
        raise ValueError("El evento debe estar entre los dos precios observados")
    if reference[-1] == "intradia" and max((time-a).total_seconds(), (b-time).total_seconds()) > 3600:
        raise ValueError("Las dos marcas de una ventana intradía deben quedar a una hora o menos")
    if reference[-1] == "cierre_diario" and (b-a).total_seconds() > 5 * 86400:
        raise ValueError("No se usa un cierre demasiado alejado como reacción inmediata")

    def pct(start, end):
        return float(((end/start - 1) * 100).quantize(Decimal("0.001")))

    result = {
        "clase_evento": evento["clase"], "hora_evento_utc": time.isoformat(),
        "serie": reference[0], "tipo": reference[-1], "reaccion_pct": pct(pa, pb),
        "tramo_previo_pct": None, "cambio_posterior_pct": None, "acumulado_pct": None,
        "interpretacion": "coincidencia_temporal_no_causalidad",
        "fuentes": {"evento": evento["fuente"], "antes": antes["fuente"], "despues": despues["fuente"]},
    }
    if anterior_ancla is not None:
        o, po = marca(anterior_ancla, reference)
        if o >= a:
            raise ValueError("El tramo previo empieza antes del ancla")
        result["tramo_previo_pct"] = pct(po, pa)
        result["fuentes"]["tramo_previo"] = anterior_ancla["fuente"]
    if control_siguiente is not None:
        c, pc = marca(control_siguiente, reference)
        if c <= b:
            raise ValueError("El control posterior debe ser posterior al primer precio de reacción")
        result["cambio_posterior_pct"] = pct(pb, pc)
        result["acumulado_pct"] = pct(pa, pc)
        result["fuentes"]["control_posterior"] = control_siguiente["fuente"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", type=Path, help="fichero JSON con evento y marcas comparables")
    args = parser.parse_args()
    try:
        row = json.loads(args.caso.read_text(encoding="utf-8"))
        out = medir(row["evento"], row["antes"], row["despues"],
                    row.get("control_siguiente"), row.get("anterior_ancla"))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, InvalidOperation) as exc:
        parser.exit(2, f"Caso rechazado: {exc}\n")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
