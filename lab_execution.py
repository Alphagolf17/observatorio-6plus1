"""Contrato del laboratorio para una ejecución simulada posterior a la señal."""
from dataclasses import dataclass
from datetime import datetime, timezone
from math import isfinite

from lab_price_basis import validate_price_series


def _utc(stamp):
    if not isinstance(stamp, datetime) or stamp.utcoffset() is None:
        raise ValueError("Se necesita fecha y hora con zona")
    return stamp.astimezone(timezone.utc)


@dataclass(frozen=True)
class ExecutionPrice:
    event_at: datetime
    price_known_at: datetime
    reference_price: float
    price_basis: str


def simulated_fill(signal_at, execution, *, side, half_spread_bps=0):
    """Modela una orden al precio de un evento posterior ya fijado por protocolo.

    signal_at es cuando la señal puede emitirse (todos sus insumos disponibles),
    no la etiqueta de sesión. event_at es el instante de mercado; price_known_at
    acredita cuándo fue observable ese precio, no cuándo se descargó el archivo.
    Exige una base nominal explícita; la etiqueta no acredita por sí sola el
    proveedor, la primera apertura, la liquidez ni una orden real.
    """
    validate_price_series([execution.price_basis], execution=True)
    signal, event, known = map(_utc, (signal_at, execution.event_at, execution.price_known_at))
    if event <= signal or known <= signal or known < event:
        raise ValueError("Se requiere evento y precio de ejecución posteriores a la señal")
    price = execution.reference_price
    if (type(price) not in (int, float) or not isfinite(price) or price <= 0
            or type(half_spread_bps) not in (int, float)
            or not isfinite(half_spread_bps) or not 0 <= half_spread_bps < 10000
            or side not in ("buy", "sell")):
        raise ValueError("Precio, lado o diferencial no válido")
    return price * (1 + (1 if side == "buy" else -1) * half_spread_bps / 10_000)


def _strict_utc_order(stamps, description):
    normalized = tuple(map(_utc, stamps))
    if any(a >= b for a, b in zip(normalized, normalized[1:])):
        raise ValueError(f"{description}: fechas desordenadas o duplicadas")
    return normalized


def simulated_next_open(signal_at, verified_openings, prices, *, side,
                        half_spread_bps=0):
    """No salta sesiones: exige precio de la primera apertura en el calendario.

    verified_openings es el calendario de aperturas ya comprobado para el
    instrumento y la ventana; no se deduce de los precios. Debe cubrir desde
    la señal hasta la primera apertura elegible. El contrato no certifica
    por sí mismo el mercado, los festivos ni la completitud de ese calendario.
    """
    signal = _utc(signal_at)
    openings = _strict_utc_order(verified_openings, "Calendario de aperturas")
    target = next((stamp for stamp in openings if stamp > signal), None)
    if target is None:
        raise ValueError("No hay una apertura posterior en el calendario comprobado")
    prices = tuple(prices)
    price_events = _strict_utc_order((row.event_at for row in prices), "Precios de apertura")
    if target not in price_events:
        raise ValueError(f"Falta el precio de la primera apertura: {target.isoformat()}")
    execution = prices[price_events.index(target)]
    return simulated_fill(signal, execution, side=side, half_spread_bps=half_spread_bps)
