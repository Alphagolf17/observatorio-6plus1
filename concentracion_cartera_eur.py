"""Concentración directa de posiciones EUR por instrumento, no look-through."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

from cobertura_cartera_eur import MarcaEUR, cobertura


@dataclass(frozen=True)
class PosicionEUR:
    marca: MarcaEUR
    cantidad: Decimal
    precio: Decimal  # Nominal EUR del propio instrumento, no del subyacente.


def _positivo(x):
    return isinstance(x, Decimal) and x.is_finite() and x > 0


def _metricas(valores, denominador):
    pesos = sorted((v / denominador for v in valores), reverse=True)
    return {
        "top1": sum(pesos[:1], Decimal(0)),
        "top3": sum(pesos[:3], Decimal(0)),
        "top5": sum(pesos[:5], Decimal(0)),
        "hhi_activos": sum((p*p for p in pesos), Decimal(0)),
    }


def concentracion(esperados, posiciones: Iterable[PosicionEUR], *, sesion,
                  efectivo=None, efectivo_confirmado=False):
    """Calcula únicamente sobre universo íntegro long-only.

    El llamante verifica identidad, cantidades, sesión, plaza y precios
    nominales de cada instrumento. No presume una valoración simultánea,
    ni certifica que el universo o el efectivo correspondan al bróker.
    Efectivo opcional, de la misma sesión contable, sin sumar riesgo indirecto.
    """
    posiciones = list(posiciones)
    por_isin = {}
    for p in posiciones:
        if (not isinstance(p, PosicionEUR) or not isinstance(p.marca, MarcaEUR)
                or p.marca.isin not in esperados or p.marca.isin in por_isin):
            raise ValueError("Instrumento desconocido, duplicado o sin identificación")
        if not _positivo(p.cantidad) or not _positivo(p.precio):
            raise ValueError("Solo posiciones largas con cantidad y precio positivos")
        por_isin[p.marca.isin] = p

    control = cobertura(esperados, (p.marca for p in posiciones), sesion=sesion)
    if efectivo is not None and (not isinstance(efectivo, Decimal)
                                or not efectivo.is_finite() or efectivo < 0):
        raise ValueError("Efectivo EUR no válido")
    if efectivo is None and efectivo_confirmado:
        raise ValueError("Efectivo confirmado ausente")

    valores = {isin: por_isin[isin].cantidad * por_isin[isin].precio
               for isin, estado in control["estado_por_isin"].items()
               if estado in {"cierre", "ultima_operacion"}}
    subtotal = sum(valores.values(), Decimal(0))
    resultado = {
        "cobertura": control, "subtotal_observado_eur": subtotal,
        "estado": "parcial" if len(valores) != len(esperados) else "indicativo_completo",
        "invertido_eur": None, "total_eur": None, "pesos_invertido": None,
        "pesos_total": None, "concentracion_invertido": None,
        "concentracion_total": None, "peso_efectivo": None,
        "hhi_total_incluido_efectivo": None,
        "estado_efectivo": ("ausente" if efectivo is None else
                            "confirmado_por_llamante" if efectivo_confirmado is True
                            else "estimado"),
        "alcance": "Valor de mercado directo; fecha común no implica simultaneidad. "
                   "No mide exposición económica, apalancamiento ni look-through.",
    }
    if resultado["estado"] == "parcial":
        return resultado
    resultado.update(invertido_eur=subtotal,
                     pesos_invertido={i: v/subtotal for i, v in valores.items()},
                     concentracion_invertido=_metricas(valores.values(), subtotal))
    if efectivo is not None:
        total = subtotal + efectivo
        peso_caja = efectivo / total
        metricas_total = _metricas(valores.values(), total)
        resultado.update(total_eur=total,
                         pesos_total={i: v/total for i, v in valores.items()},
                         concentracion_total=metricas_total,
                         peso_efectivo=peso_caja,
                         hhi_total_incluido_efectivo=metricas_total["hhi_activos"] + peso_caja**2)
    return resultado
