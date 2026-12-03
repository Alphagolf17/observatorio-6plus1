"""Verifica una ficha fechada y sus condiciones de revisión; no genera órdenes."""
import argparse
import hashlib
import json
from pathlib import Path
from estudio_eventos import fuente, instante

REGLAS = {"tesis", "contraargumento", "confirmacion", "invalidacion", "factor_concentracion"}
CLAVES = REGLAS | {"id", "carril", "instrumento", "redactada_en", "vence_en"}
EVIDENCIA = {"fuente", "conocida_en", "observacion"}
SITUACIONES = {"fuente", "revisada_en", "confirmada", "invalidada", "concentracion",
               "calidad_precio", "motivo"}


def texto(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Se necesita una descripción concreta")
    return value.strip()


def ficha_id(ficha):
    contenido = json.dumps(ficha, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()


def validar(ficha, pruebas, revision, ahora):
    if set(ficha) != CLAVES or ficha["carril"] not in {"estructural", "tactico"}:
        raise ValueError("Campos de ficha inválidos")
    for nombre in REGLAS | {"instrumento", "id"}:
        texto(ficha[nombre])
    if texto(ficha["confirmacion"]) == texto(ficha["invalidacion"]):
        raise ValueError("Confirmación e invalidación no pueden ser iguales")
    escrita, vence = instante(ficha["redactada_en"]), instante(ficha["vence_en"])
    if escrita > ahora or escrita >= vence:
        raise ValueError("Fechas de la ficha inconsistentes con el corte")
    for elemento in pruebas:
        if set(elemento) != EVIDENCIA:
            raise ValueError("Campos de evidencia inválidos")
        fuente(elemento["fuente"]); texto(elemento["observacion"])
        if instante(elemento["conocida_en"]) > escrita:
            raise ValueError("Evidencia conocida después de redactar: registrar otra versión")
    status = "datos_insuficientes"
    if revision is not None:
        if set(revision) != SITUACIONES:
            raise ValueError("Campos de revisión inválidos")
        fecha_revision = instante(revision["revisada_en"])
        if not escrita <= fecha_revision <= ahora:
            raise ValueError("Hora de revisión fuera de intervalo")
        fuente(revision["fuente"]); texto(revision["motivo"])
        if (revision["confirmada"] not in {"si", "no", "desconocida"}
            or revision["invalidada"] not in {"si", "no", "desconocida"}
            or revision["concentracion"] not in {"admisible", "elevada", "desconocida"}
            or revision["calidad_precio"] not in {"comparable", "no_comparable", "no_disponible"}):
            raise ValueError("Estado de revisión no reconocido")
        if revision["invalidada"] == "si":
            status = "tesis_invalidada"
        elif ahora >= vence:
            status = "plazo_vencido"
        elif revision["concentracion"] == "elevada":
            status = "revisar_concentracion"
        elif (pruebas and revision["invalidada"] == "no" and revision["concentracion"] == "admisible"
              and revision["calidad_precio"] == "comparable" and revision["confirmada"] != "desconocida"):
            status = "contraste_favorable" if revision["confirmada"] == "si" else "sin_confirmar"
    elif ahora >= vence:
        status = "plazo_vencido"
    return {"id": ficha["id"], "version_sha256": ficha_id(ficha), "estado": status,
            "interpretable_como_orden": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--as-of", required=True, help="corte ISO 8601 con zona, explícito")
    args = parser.parse_args()
    try:
        data = json.loads(args.archivo.read_text(encoding="utf-8"))
        if set(data) != {"ficha", "pruebas", "revision"} or not isinstance(data["pruebas"], list):
            raise ValueError("Entrada no válida")
        out = validar(**data, ahora=instante(args.as_of))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        parser.exit(2, f"Ficha rechazada: {error}\n")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
