"""P/L no realizado indicativo frente a coste FIFO documental."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Mapping

from concentracion_cartera_eur import concentracion


@dataclass(frozen=True)
class CosteFIFO:
    resultado: Mapping  # Salida de FIFO reconstruir_fifo.
    fecha_corte: date   # Corte del libro de operaciones, no fecha de valoración.


def _decimal(x):
    return isinstance(x, Decimal) and x.is_finite()


def no_realizado(esperados, posiciones, costes, *, sesion, efectivo=None,
                 efectivo_confirmado=False):
    """Compara nominal EUR por ISIN con lote FIFO de unidades idénticas.

    El llamante suministra la salida FIFO documental, identidad exacta y fecha
    de corte del libro, así como una marca EUR comprobada del propio instrumento.
    No verifica si hubo operaciones no reportadas posteriores al libro.
    """
    posiciones = list(posiciones)
    base = concentracion(esperados, posiciones, sesion=sesion, efectivo=efectivo,
                         efectivo_confirmado=efectivo_confirmado)
    cobertura = base["cobertura"]
    por_isin = {p.marca.isin: p for p in posiciones}
    filas = []
    for i in sorted(esperados):
        m = cobertura["estado_por_isin"][i]
        c = costes.get(i)
        fila = dict(isin=i, marca=m, fecha_corte_coste=None, valor_eur=None,
                    coste_eur=None, no_realizado_eur=None)
        if m not in {"cierre", "ultima_operacion"}:
            fila["estado"] = "marca_no_valida"
        elif c is None:
            fila["estado"] = "sin_coste"
        elif (not isinstance(c, CosteFIFO) or type(c.fecha_corte) is not date
              or not isinstance(c.resultado, Mapping)):
            fila["estado"] = "coste_no_valido"
        elif c.fecha_corte > sesion:
            fila["estado"] = "coste_posterior"
        else:
            fila["fecha_corte_coste"] = c.fecha_corte.isoformat()
            q, coste = c.resultado.get("cantidad_restante"), c.resultado.get("coste_restante_eur")
            if c.resultado.get("instrumento") != i:
                fila["estado"] = "identidad_distinta"
            elif not _decimal(q) or not _decimal(coste) or q <= 0 or coste < 0:
                fila["estado"] = "coste_no_valido"
            elif q != por_isin[i].cantidad:
                fila["estado"] = "cantidad_distinta"
            else:
                valor = por_isin[i].cantidad * por_isin[i].precio
                fila.update(estado="comparable", valor_eur=valor, coste_eur=coste,
                            no_realizado_eur=valor - coste)
        filas.append(fila)

    comparables = [f for f in filas if f["estado"] == "comparable"]
    resumen = {k: sum((f[k] for f in comparables), Decimal(0))
               for k in ("valor_eur", "coste_eur", "no_realizado_eur")} if comparables else None
    completo = base["estado"] == "indicativo_completo" and len(comparables) == len(esperados)
    return {
        "estado": "indicativo_completo" if completo else "parcial",
        "cobertura_marcas": cobertura, "concentracion_base": base,
        "pares_comparables": len(comparables), "pares_esperados": len(esperados),
        "por_isin": filas, "subtotal_comparable": resumen,
        "total": resumen if completo else None,
        "alcance": "Valor de mercado nominal menos coste FIFO documental; no hay "
                   "simultaneidad ni verificación de operaciones posteriores al libro. "
                   "Igual cantidad no prueba vigencia del coste. No rentabilidad, "
                   "fiscalidad, dividendos ni saldo de caja.",
    }
