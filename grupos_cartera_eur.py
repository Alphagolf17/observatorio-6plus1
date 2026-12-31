"""Agrupación directa de cartera: no estima exposición económica indirecta."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Mapping

from concentracion_cartera_eur import concentracion


TIPOS = frozenset({"accion_sector", "fondo_mandato", "etc_mandato",
                   "derivado", "otro_instrumento"})


@dataclass(frozen=True)
class Clasificacion:
    tipo: str
    grupo: str
    fuente: str
    disponible_desde: date  # Fecha acreditada de disponibilidad de la clasificación.
    nota_indirecta: str = ""  # Solo información cualitativa acreditada en la fuente.


def exposicion_directa(esperados, posiciones, clasificaciones: Mapping[str, Clasificacion],
                      *, sesion, efectivo=None, efectivo_confirmado=False):
    """Agrupa los pesos ya calculados por concentración, asignación exclusiva.

    La clasificación es del instrumento, no de sus tenencias/subyacentes.
    El llamante acredita fuente y fecha; una clasificación ausente o posterior
    al corte queda desconocida. No infiere sector ni convierte notas en pesos.
    """
    base = concentracion(esperados, posiciones, sesion=sesion, efectivo=efectivo,
                         efectivo_confirmado=efectivo_confirmado)
    return agrupar_concentracion(base, clasificaciones, sesion=sesion)


def agrupar_concentracion(base, clasificaciones: Mapping[str, Clasificacion], *, sesion):
    """Agrupa la salida ya validada de concentracion; no admite marcas sin validar."""
    if type(sesion) is not date or base["cobertura"]["sesion_objetivo"] != sesion.isoformat():
        raise ValueError("Sesión de concentración incompatible")
    esperados = base["cobertura"]["estado_por_isin"]
    etiquetas = {}
    detalle = {}
    for isin in esperados:
        c = clasificaciones.get(isin)
        if c is None:
            motivo = "sin_clasificacion"
        elif (not isinstance(c, Clasificacion) or type(c.disponible_desde) is not date
              or c.tipo not in TIPOS or not isinstance(c.grupo, str) or not c.grupo.strip()
              or not isinstance(c.fuente, str) or not c.fuente.strip()
              or not isinstance(c.nota_indirecta, str)):
            raise ValueError("Clasificación sin tipo, grupo, fuente o fecha válidos")
        elif c.disponible_desde > sesion:
            motivo = "posterior_al_corte"
        else:
            etiquetas[isin] = (c.tipo, c.grupo.strip())
            detalle[isin] = dict(estado="clasificado", tipo=c.tipo, grupo=c.grupo.strip(),
                                 fuente=c.fuente, disponible_desde=c.disponible_desde.isoformat(),
                                 nota_indirecta=c.nota_indirecta)
            continue
        etiquetas[isin] = ("desconocido", "no_clasificado")
        detalle[isin] = dict(estado=motivo)

    resultado = {
        "estado": base["estado"], "cobertura_marcas": base["cobertura"],
        "estado_efectivo": base["estado_efectivo"],
        "subtotal_observado_eur": base["subtotal_observado_eur"],
        "invertido_eur": base["invertido_eur"], "total_eur": base["total_eur"],
        "clasificados": sum(x["estado"] == "clasificado" for x in detalle.values()),
        "esperados": len(esperados), "clasificacion_por_isin": detalle,
        "grupos": None, "peso_clasificado_invertido": None,
        "peso_clasificado_total": None, "peso_efectivo": base["peso_efectivo"],
        "alcance": "Valor de mercado directo por grupo exclusivo. No hay look-through, "
                   "notional, sensibilidad, sector económico del fondo ni suma de notas. "
                   "Fuentes y disponibilidad declaradas por el llamante; marcas no simultáneas.",
    }
    if base["estado"] == "parcial":
        return resultado
    filas = {}
    cero = Decimal(0)
    for isin, clave in etiquetas.items():
        fila = filas.setdefault(clave, dict(tipo=clave[0], grupo=clave[1], posiciones=0,
                                           peso_invertido=cero,
                                           peso_total=None if base["pesos_total"] is None else cero))
        fila["posiciones"] += 1
        fila["peso_invertido"] += base["pesos_invertido"][isin]
        if fila["peso_total"] is not None:
            fila["peso_total"] += base["pesos_total"][isin]
    resultado["grupos"] = [filas[k] for k in sorted(filas)]
    conocidos = [x for x in filas.values() if x["tipo"] != "desconocido"]
    resultado["peso_clasificado_invertido"] = sum((x["peso_invertido"] for x in conocidos), cero)
    if base["pesos_total"] is not None:
        resultado["peso_clasificado_total"] = sum((x["peso_total"] for x in conocidos), cero)
    return resultado
