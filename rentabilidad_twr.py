"""Rentabilidad de una cuenta real, sin imputar movimientos a cierres."""
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable


@dataclass(frozen=True)
class Valoracion:
    instante: datetime
    total: Decimal  # Valor total de la cuenta, incluida caja.
    moneda: str
    criterio: str  # Identificador de política de valoración y corte.
    verificada: bool  # Declaración del llamante, no certificación del módulo.


@dataclass(frozen=True)
class Flujo:
    instante: datetime
    importe: Decimal  # Positivo si entra, negativo si sale.
    moneda: str
    antes: Valoracion | None
    despues: Valoracion | None


def _dinero(x):
    return isinstance(x, Decimal) and x.is_finite()


def _instante(x):
    return isinstance(x, datetime) and x.utcoffset() is not None


def calcular_twr(inicio: Valoracion, fin: Valoracion, flujos: Iterable[Flujo],
                 *, libro_completo: bool) -> Decimal:
    """Encadena tramos sin flujo. El intervalo abierto exige un libro completo.

    El llamante suministra totales verificados bajo un criterio común, con todos
    los flujos externos identificados y sin ambigüedad en los límites. Los
    movimientos simultáneos se concilian fuera del módulo como un único flujo.
    """
    if libro_completo is not True:
        raise ValueError("No hay constancia de libro de flujos completo")
    if not isinstance(inicio, Valoracion):
        raise ValueError("Falta valoración inicial de la cuenta")

    def total(marca):
        if (not isinstance(marca, Valoracion) or marca.verificada is not True
                or not _instante(marca.instante) or not _dinero(marca.total)
                or marca.total <= 0):
            raise ValueError("Falta valoración total positiva, verificada y con zona")
        if (not isinstance(marca.moneda, str) or len(marca.moneda) != 3
                or not marca.moneda.isascii() or not marca.moneda.isalpha()
                or not marca.moneda.isupper() or marca.moneda != inicio.moneda
                or not isinstance(marca.criterio, str) or not marca.criterio.strip()
                or marca.criterio != inicio.criterio):
            raise ValueError("Divisa o criterio de valoración no comparable")
        return marca.total

    previo = total(inicio)
    ultimo = total(fin)
    if inicio.instante.astimezone(timezone.utc) >= fin.instante.astimezone(timezone.utc):
        raise ValueError("Límites del período no ascendentes")
    desde = inicio.instante.astimezone(timezone.utc)
    factor = Decimal(1)
    for flujo in flujos:
        if (not isinstance(flujo, Flujo) or not _instante(flujo.instante)
                or not _dinero(flujo.importe)
                or flujo.importe == 0 or flujo.moneda != inicio.moneda):
            raise ValueError("Flujo externo sin hora, importe o divisa válidos")
        instante = flujo.instante.astimezone(timezone.utc)
        if not desde < instante < fin.instante.astimezone(timezone.utc):
            raise ValueError("Flujo duplicado, desordenado o fuera del intervalo abierto")
        antes, despues = total(flujo.antes), total(flujo.despues)
        if (flujo.antes.instante.astimezone(timezone.utc) != instante
                or flujo.despues.instante.astimezone(timezone.utc) != instante):
            raise ValueError("Las dos valoraciones deben coincidir con la hora del flujo")
        if despues - antes != flujo.importe:
            raise ValueError("El salto de valoración no concilia con el flujo externo")
        factor *= antes / previo
        previo, desde = despues, instante
    return factor * (ultimo / previo) - 1
