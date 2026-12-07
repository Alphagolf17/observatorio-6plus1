"""Contrato de base de precios y efectivo del laboratorio, sin ajuste de estrategia."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


NOMINAL = "nominal_unadjusted"
ADJUSTED = "dividend_and_split_adjusted"


def validate_price_series(bases, *, execution=False, separate_distributions=False):
    """Exige la misma base declarada; no infiere nominalidad de una etiqueta vacía.

    Para ejecución se requiere cotización nominal sin ajustar. La serie ajustada
    puede usarse como proxy analítico, nunca sumando distribuciones aparte.
    El origen, calendario, disponibilidad y negociación se validan por separado.
    """
    distinct = set(bases)
    if len(distinct) != 1 or not distinct <= {NOMINAL, ADJUSTED}:
        raise ValueError("Base de precios desconocida, vacía o mezclada")
    basis = next(iter(distinct))
    if execution and basis != NOMINAL:
        raise ValueError("La ejecución exige precios nominales no ajustados")
    if separate_distributions and basis == ADJUSTED:
        raise ValueError("No se suman distribuciones a una serie ya ajustada")
    return basis


@dataclass(frozen=True)
class CashDistribution:
    ex_date: date
    pay_date: date
    amount_per_share: Decimal
    currency: str


def distribution_cash_on(basis, distribution, *, day, entitled_shares, currency):
    """Caja por un evento ya identificado, no un motor de posiciones o fiscalidad.

    entitled_shares se acredita externamente según derecho en la ex-date y
    reglas de liquidación; descargar una serie no acredita ese derecho.
    La distribución es una cuenta por cobrar antes del pago, no efectivo.
    """
    validate_price_series([basis], separate_distributions=True)
    amount = distribution.amount_per_share
    if (type(day) is not date or type(distribution.ex_date) is not date
            or type(distribution.pay_date) is not date or distribution.pay_date < distribution.ex_date
            or not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0
            or not isinstance(entitled_shares, Decimal) or not entitled_shares.is_finite()
            or entitled_shares < 0 or not currency.strip() or distribution.currency != currency):
        raise ValueError("Distribución, cantidades o divisa no válidas")
    return amount * entitled_shares if day == distribution.pay_date else Decimal("0")
