"""Contrato del laboratorio para una ejecución simulada posterior a la señal."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite

from lab_macro_pit import aware


@dataclass(frozen=True)
class ExecutionPrice:
    event_at: datetime
    price_known_at: datetime
    reference_price: float


def simulated_fill(signal_at, execution, *, side, half_spread_bps=0):
    """Modela una orden al precio de un evento posterior ya fijado por protocolo.

    signal_at es cuando la señal puede emitirse (todos sus insumos disponibles),
    no la etiqueta de sesión. event_at es el instante de mercado; price_known_at
    acredita cuándo fue observable ese precio, no cuándo se descargó el archivo.
    No verifica por sí solo si era la primera apertura, si el precio es nominal,
    si existía liquidez ni si se habría ejecutado una orden real.
    """
    signal, event, known = map(aware, (signal_at, execution.event_at, execution.price_known_at))
    if event <= signal or known <= signal or known < event:
        raise ValueError("Se requiere evento y precio de ejecución posteriores a la señal")
    price = execution.reference_price
    if (type(price) not in (int, float) or not isfinite(price) or price <= 0
            or type(half_spread_bps) not in (int, float)
            or not isfinite(half_spread_bps) or not 0 <= half_spread_bps < 10000
            or side not in ("buy", "sell")):
        raise ValueError("Precio, lado o diferencial no válido")
    return price * (1 + (1 if side == "buy" else -1) * half_spread_bps / 10_000)
