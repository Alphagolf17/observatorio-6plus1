"""Cobertura de marcas de cartera EUR por sesión; no calcula una rentabilidad."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re

from benchmark_spyl_eur import PRIMERA_SESION, SPYL, XETRA, Sesion


@dataclass(frozen=True)
class MarcaEUR:
    isin: str
    mic: str
    moneda: str
    sesion: date
    tipo: str


def cobertura(esperados, marcas, *, sesion, referencia=None):
    """Clasifica una marca ya verificada por ISIN/plaza; no selecciona precios.

    esperados: mapa ISIN a MIC esperado; marcas sin precios y sin cantidades.
    El llamador asigna la sesión efectiva y elige una marca por instrumento.
    Igual fecha no significa igual hora, mismo flujo ni comparabilidad de TWR.
    """
    if type(sesion) is not date or not esperados or any(
        not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin)
        or not re.fullmatch(r"[A-Z0-9]{4}", mic) for isin, mic in esperados.items()
    ):
        raise ValueError("Se requiere una sesión y un universo ISIN/MIC no vacío")

    by_isin = {isin: [] for isin in esperados}
    for mark in marcas:
        if not isinstance(mark, MarcaEUR) or type(mark.sesion) is not date:
            raise ValueError("Marca sin sesión válida")
        if mark.isin in by_isin:
            by_isin[mark.isin].append(mark)

    detail = {}
    for isin, options in by_isin.items():
        local = [m for m in options if (m.mic, m.moneda) == (esperados[isin], "EUR")]
        day = [m for m in local if m.sesion == sesion]
        eligible = {m for m in day if m.tipo in {"cierre", "ultima_operacion"}}
        if len(eligible) == 1:
            state = next(iter(eligible)).tipo
        elif len(eligible) > 1:
            state = "marca_no_seleccionada"
        elif day:
            state = "tipo_no_observado"
        elif local:
            state = "otra_sesion"
        elif options:
            state = "otra_plaza_o_moneda"
        else:
            state = "sin_marca"
        detail[isin] = state

    if referencia is None:
        benchmark = "sin_referencia"
    elif (not isinstance(referencia, Sesion) or type(referencia.dia) is not date
          or referencia.dia < PRIMERA_SESION
          or (referencia.isin, referencia.mic, referencia.moneda) != (SPYL, XETRA, "EUR")
          or not isinstance(referencia.cierre, Decimal)
          or not referencia.cierre.is_finite() or referencia.cierre <= 0):
        benchmark = "referencia_no_valida"
    elif referencia.dia != sesion:
        benchmark = "otra_sesion"
    else:
        benchmark = "misma_sesion"
    return {
        "sesion_objetivo": sesion.isoformat(),
        "marcas_presentes": sum(s in {"cierre", "ultima_operacion"} for s in detail.values()),
        "marcas_esperadas": len(detail),
        "estado_por_isin": detail,
        "spyl_xetra": benchmark,
        "alcance": "Cobertura por fecha; no verifica sincronía, flujos, efectivo ni rentabilidad.",
    }
