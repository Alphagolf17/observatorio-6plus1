"""XIRR de una cuenta en euros: ACT/365, sin adivinar raíces múltiples."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from math import exp, expm1, fsum, isfinite
from typing import Iterable


@dataclass(frozen=True)
class Saldo:
    fecha: date
    total: Decimal  # Patrimonio total, incluida caja.
    moneda: str
    verificado: bool


@dataclass(frozen=True)
class FlujoExterno:
    fecha: date
    importe: Decimal  # Convención cuenta: positivo entra, negativo sale.
    moneda: str
    conciliado: bool


def _centimos(importe):
    if not isinstance(importe, Decimal) or not importe.is_finite():
        raise ValueError("Importe no decimal finito")
    numerador, denominador = importe.as_integer_ratio()
    entero, resto = divmod(numerador * 100, denominador)
    if resto:
        raise ValueError("Importe no conciliado a céntimos")
    return entero


def calcular_mwr(inicio: Saldo, fin: Saldo, flujos: Iterable[FlujoExterno], *,
                 libro_completo: bool) -> float:
    """Devuelve tasa anualizada (fracción), o rechaza un caso no certificado.

    Las fechas son del calendario contable, sin horas. El saldo inicial precede
    a los flujos de su día y el terminal es posterior a los de su día.
    El llamante certifica esta convención, la integridad del libro y que solo
    contiene transferencias externas. No se incluyen operaciones, gastos,
    dividendos ni intereses como flujos externos.
    """
    if libro_completo is not True:
        raise ValueError("Libro externo incompleto")
    for saldo in (inicio, fin):
        if (not isinstance(saldo, Saldo) or type(saldo.fecha) is not date
                or saldo.moneda != "EUR" or saldo.verificado is not True):
            raise ValueError("Saldo documental EUR con fecha contable requerido")
    inicial, terminal = _centimos(inicio.total), _centimos(fin.total)
    if inicial < 0 or terminal <= 0 or inicio.fecha >= fin.fecha:
        raise ValueError("Saldos o límites incompatibles")
    # Signos del inversor, no de la cuenta.
    agrupados = {inicio.fecha: -inicial, fin.fecha: terminal}
    for flujo in flujos:
        if (not isinstance(flujo, FlujoExterno) or type(flujo.fecha) is not date
                or flujo.moneda != "EUR" or flujo.conciliado is not True
                or not inicio.fecha <= flujo.fecha <= fin.fecha):
            raise ValueError("Flujo EUR no conciliado o fuera del período")
        importe = _centimos(flujo.importe)
        if not importe:
            raise ValueError("Flujo externo nulo")
        agrupados[flujo.fecha] = agrupados.get(flujo.fecha, 0) - importe
    puntos = [((fecha - inicio.fecha).days, c)
              for fecha, c in sorted(agrupados.items()) if c]
    if not puntos or puntos[0][1] >= 0 or puntos[-1][1] <= 0:
        raise ValueError("Sin inversión inicial neta y cobro final neto")
    alternancias = sum((a[1] > 0) != (b[1] > 0)
                       for a, b in zip(puntos, puntos[1:]))
    suma = sum(c for _, c in puntos)
    if alternancias != 1:
        # P(x)=(1-x)sum(S_i*x^i)+S_n*x^n, x=(1+r)^(-1/365).
        # Con todos los prefijos S_i<=0 y S_n>0, no hay raíz en x>=1.
        # P(x)/x^n crece estrictamente en (0,1) desde -infinito a S_n.
        acumulado = 0
        for _, c in puntos[:-1]:
            acumulado += c
            if acumulado > 0:
                raise ValueError("Unicidad de la raíz no certificada")
        if suma <= 0:
            raise ValueError("Unicidad de la raíz no certificada")
    if suma == 0:
        return 0.0

    # Bisección en log(1+r). Escalar todos los términos por el mayor
    # exponente y por el mayor importe evita desbordamientos intermedios.
    escala = max(abs(c) for _, c in puntos)
    terminos = [(dias / 365, c / escala) for dias, c in puntos]
    if any(c == 0 for _, c in terminos):
        raise ValueError("Rango monetario no resoluble")
    def valor(t):
        mayor = max(-a*t for a, _ in terminos)
        v = [c * exp(-a*t - mayor) for a, c in terminos]
        return fsum(v), fsum(abs(z) for z in v)

    # Acotar explícitamente. Rechazar una raíz fuera de un rango numérico
    # conservador en vez de comunicar una anualización no representable.
    lo, hi = -30.0, 30.0
    f_lo, norma_lo = valor(lo)
    f_hi, norma_hi = valor(hi)
    if not (f_lo > 1e-14 * norma_lo and f_hi < -1e-14 * norma_hi):
        raise ValueError("Raíz no acotada con signos numéricamente fiables")

    for _ in range(100):
        mid = (lo + hi) / 2
        f, norma = valor(mid)
        if f > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-13:
            break
    tasa = expm1((lo + hi) / 2)
    if not isfinite(tasa) or tasa <= -1:
        raise ValueError("Tasa no representable")
    # Validar la tasa retornada, incluso cerca de la pérdida total.
    from math import log1p
    residual, norma = valor(log1p(tasa))
    if abs(residual) > 1e-11 * norma:
        raise ValueError("Residual XIRR excesivo")
    return tasa
