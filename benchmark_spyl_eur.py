"""Simulación de referencia SPYL Xetra en EUR y efectivo, con flujos de cierre."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D
from typing import Iterable

SPYL = "IE000XZSV718"
XETRA = "XETR"
PRIMERA_SESION = date(2023, 11, 1)


@dataclass(frozen=True)
class Sesion:
    dia: date
    cierre: D
    flujo_externo: D = D(0)  # Solo aportaciones o retiradas; positivo si entra.
    isin: str = SPYL
    mic: str = XETRA
    moneda: str = "EUR"


def _validos(*valores):
    if any(not isinstance(x, D) or not x.is_finite() for x in valores):
        raise ValueError("Magnitudes monetarias finitas en Decimal requeridas")


def simular(sesiones: Iterable[Sesion], *, invertido_inicial: D, efectivo_inicial: D,
            aportacion_a_spyl: D, comision: D, spread_medio_pb: D):
    """Cada flujo ya está asignado a una sesión válida sin anticipar su disponibilidad.

    Valoración inicial sintética sin transacción. Costes por ejecución posterior.
    El cierre es un proxy de ejecución, no un precio garantizado.
    """
    s = tuple(sesiones)
    if not s:
        raise ValueError("Se necesita al menos una sesión")
    _validos(invertido_inicial, efectivo_inicial, aportacion_a_spyl, comision, spread_medio_pb)
    if (min(invertido_inicial, efectivo_inicial, comision, spread_medio_pb) < 0
            or not D(0) <= aportacion_a_spyl <= 1 or spread_medio_pb >= 10000
            or invertido_inicial + efectivo_inicial <= 0):
        raise ValueError("Parámetros iniciales o costes inválidos")
    if s[0].flujo_externo != 0:
        raise ValueError("El capital inicial ya incorpora los flujos hasta su propia fecha")
    for i, fila in enumerate(s):
        _validos(fila.cierre, fila.flujo_externo)
        if (fila.isin, fila.mic, fila.moneda) != (SPYL, XETRA, "EUR") or fila.cierre <= 0:
            raise ValueError("Se requiere cierre de SPYL en Xetra, EUR")
        if fila.dia < PRIMERA_SESION or (i and fila.dia <= s[i-1].dia):
            raise ValueError("Fechas previas a cotización o no estrictamente ascendentes")
    medio = spread_medio_pb / D(10000)
    caja = efectivo_inicial
    unidades = invertido_inicial / s[0].cierre
    previo = invertido_inicial + efectivo_inicial
    indice = pico = D(1)
    max_caida = D(0)
    coste = D(0)
    serie = []
    for i, fila in enumerate(s):
        cierre, flujo = fila.cierre, fila.flujo_externo
        orden = None
        if flujo > 0:
            caja += flujo
            presupuesto = flujo * aportacion_a_spyl
            if presupuesto > comision:
                compra = (presupuesto - comision) / (cierre * (1 + medio))
                unidades += compra
                caja -= presupuesto
                coste += presupuesto - compra * cierre
                orden = "compra"
        elif flujo < 0:
            retirada = -flujo
            if retirada > caja:
                neto_necesario = retirada - caja
                venta = (neto_necesario + comision) / (cierre * (1 - medio))
                if venta > unidades:
                    raise ValueError("Retirada mayor que los fondos disponibles netos")
                unidades -= venta
                coste += venta * cierre - neto_necesario
                caja = D(0)
                orden = "venta"
            else:
                caja -= retirada
        valor = caja + unidades * cierre if i else previo
        if valor <= 0:
            raise ValueError("La cuenta se queda sin valor; termina la comparación antes")
        if i:
            indice *= (valor - flujo) / previo
            pico = max(pico, indice)
            max_caida = max(max_caida, 1 - indice / pico)
        previo = valor
        serie.append({"dia": fila.dia, "valor": valor, "caja": caja, "unidades": unidades,
                      "flujo_externo": flujo, "indice_sin_flujos": indice, "orden_teorica": orden})
    return {"serie": serie, "retorno_sin_flujos": indice - 1, "caida_maxima": max_caida,
            "costes_ejecucion_teoricos": coste}
