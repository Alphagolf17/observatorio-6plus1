"""Comparación descriptiva de una regla fija vs. comprar y mantener (SPY o QQQ, USD)."""

import argparse
from bisect import bisect_right
import csv
from dataclasses import dataclass
from datetime import date, timedelta
import json
from math import isfinite
from pathlib import Path

from lab_drawdown import drawdown_summary

SUPPORTED = ('SPY', 'QQQ')
DEFAULT_SPY_OUTPUT = Path('output/comparativa_spy_365d.json')

RULE = {"entry_below": .03, "arm_above": .25, "trailing_points": .05}


@dataclass(frozen=True)
class Bar:
    day: date
    opening: float
    closing: float


def read_prices(path, symbol="SPY"):
    if symbol not in SUPPORTED:
        raise ValueError("Instrumento no admitido.")
    # Los CSV archivados no traen currency: el símbolo exacto SPY/QQQ de
    # la cotización estadounidense identifica USD. Si se declara moneda, exigir USD.
    prices = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if (row["symbol"] != symbol
                    or row["price_basis"] != "dividend_and_split_adjusted"
                    or row.get("currency", "USD") != "USD"
                    or (symbol == "QQQ" and row.get("source") != "Yahoo Finance via yfinance")):
                raise ValueError(f"Se requiere OHLC ajustado de {symbol} en USD.")
            b = Bar(date.fromisoformat(row["date"]), float(row["open"]), float(row["close"]))
            if not all(isfinite(x) and x > 0 for x in (b.opening, b.closing)):
                raise ValueError(f"OHLC ajustado no válido: {b.day}")
            if prices and b.day <= prices[-1].day:
                raise ValueError(f"Fechas duplicadas o desordenadas: {b.day}")
            prices.append(b)
    return prices


def annual_returns(prices):
    days = [b.day for b in prices]
    for i, b in enumerate(prices):
        reference = b.day - timedelta(days=365)
        j = bisect_right(days, reference, 0, i) - 1
        # Fines de semana/festivos: usar la última sesión anterior al corte.
        # Una interrupción mayor de siete días queda como dato no disponible.
        yield (b.closing / prices[j].closing - 1
               if j >= 0 and (reference - days[j]).days <= 7 else None)


def risk_summary(close_marks):
    """Frecuencia convencional; no certifica que las marcas sean consecutivas."""
    from math import sqrt
    from statistics import fmean, stdev

    close_marks = tuple(close_marks)
    if any(not isfinite(v) or v <= 0 for v in close_marks):
        raise ValueError("Se requieren marcas finitas y positivas para medir el riesgo.")
    returns = [b / a - 1 for a, b in zip(close_marks, close_marks[1:])]
    result = {
        "observed_intervals": len(returns),
        "intervals_per_year": 252,
        "reference_annual_pct": 0.0,
        "annualized_volatility_pct": None,
        "annualized_sharpe": None,
        "annualized_sortino": None,
    }
    if len(returns) < 2:
        return result
    mean = fmean(returns)
    sd = stdev(returns)
    downside = sqrt(fmean(min(r, 0.0) ** 2 for r in returns))
    scale = sqrt(252)
    result["annualized_volatility_pct"] = round(100 * scale * sd, 4)
    if sd:
        result["annualized_sharpe"] = round(scale * mean / sd, 4)
    if downside:
        result["annualized_sortino"] = round(scale * mean / downside, 4)
    return result


def closed_trade_summary(cash_pairs):
    """Pares ejecutados completos; P/L del ciclo entero neto de costes del modelo."""
    from statistics import fmean

    pairs = tuple(cash_pairs)
    gains, losses, returns = [], [], []
    for before_buy, after_sell in pairs:
        if not (isfinite(before_buy) and before_buy > 0
                and isfinite(after_sell) and after_sell >= 0):
            raise ValueError("Caja no válida en una operación cerrada.")
        pnl = after_sell - before_buy
        returns.append(100 * pnl / before_buy)
        if pnl > 0:
            gains.append(pnl)
        elif pnl < 0:
            losses.append(pnl)
    mean_gain = fmean(gains) if gains else None
    mean_loss = fmean(losses) if losses else None
    n = len(pairs)
    return {
        "closed_count": n,
        "positive_count": len(gains),
        "negative_count": len(losses),
        "flat_count": n - len(gains) - len(losses),
        "positive_pct": round(100 * len(gains) / n, 4) if n else None,
        "mean_net_return_pct": round(fmean(returns), 4) if n else None,
        "mean_net_gain_usd": round(mean_gain, 4) if mean_gain is not None else None,
        "mean_net_loss_usd": round(mean_loss, 4) if mean_loss is not None else None,
        "mean_gain_to_abs_mean_loss_ratio": (
            round(mean_gain / abs(mean_loss), 4)
            if mean_gain is not None and mean_loss is not None else None
        ),
    }


def simulate(prices, yearly, start, end, capital, commission, half_spread_bps, buy_hold=False):
    if not (all(isfinite(x) for x in (capital, commission, half_spread_bps))
            and capital > commission >= 0 and 0 <= half_spread_bps < 10000):
        raise ValueError("Capital o costes no válidos.")
    if not (0 <= start < end < len(prices)) or len(yearly) != len(prices):
        raise ValueError("Ventana insuficiente o entradas desalineadas.")
    cash, units, peak = capital, 0.0, None
    curve, trades = [capital], []
    cash_pairs, entry_cash = [], None
    pending = None
    spread = half_spread_bps / 10000
    total_cost = spent_days = missing = 0

    for i in range(start, end + 1):
        b, annual = prices[i], yearly[i]
        # El cierre de hoy solo puede decidir para la apertura siguiente.
        if pending:
            side, signal, reason = pending
            price = b.opening * (1 + spread if side == "buy" else 1 - spread)
            if side == "buy" and cash > commission:
                entry_cash = cash
                units = (cash - commission) / price
                cash = 0.0
                traded_units = units
            elif side == "sell" and units * price > commission:
                traded_units = units
                cash = units * price - commission
                cash_pairs.append((entry_cash, cash))
                entry_cash = None
                units, peak = 0.0, None
            else:
                raise ValueError("El coste impide ejecutar al siguiente precio disponible.")
            cost = commission + abs(price - b.opening) * traded_units
            total_cost += cost
            trades.append({
                "side": side, "reason": reason, "signal_close_date": signal.isoformat(),
                "execution_open_date": b.day.isoformat(), "adjusted_open": b.opening,
                "modeled_fill": price, "cost_usd": round(cost, 6),
            })
            pending = None

        curve.append(cash + units * b.closing)
        if i > start:
            spent_days += bool(units)
        missing += annual is None
        if buy_hold:
            if i == start:
                pending = ("buy", b.day, "benchmark_start")
            continue
        if annual is None:
            continue
        if not units:
            if annual < RULE["entry_below"] - 1e-12:
                pending = ("buy", b.day, "return_365d_below_3pct")
        else:
            if annual > RULE["arm_above"] + 1e-12 or peak is not None:
                peak = annual if peak is None else max(peak, annual)
            if peak is not None and annual <= peak - RULE["trailing_points"] + 1e-12:
                pending = ("sell", b.day, "return_365d_5pp_below_armed_peak")

    drawdown = drawdown_summary(curve, unrounded=True)
    final = curve[-1]
    elapsed = (prices[end].day - prices[start].day).days
    annualized = ((final / capital) ** (365 / elapsed) - 1) * 100
    magnitude = -drawdown.pop("max_drawdown_pct")
    calmar = annualized / magnitude if magnitude > 0 else None
    if calmar is not None and not isfinite(calmar):
        calmar = None
    drawdown["current_drawdown_pct"] = round(drawdown["current_drawdown_pct"], 4)
    return {
        "start_signal_date": prices[start].day.isoformat(),
        "end_mark_date": prices[end].day.isoformat(),
        "final_usd": round(final, 2), "total_return_pct": round((final / capital - 1) * 100, 4),
        "annualized_return_pct": round(annualized, 4),
        "max_drawdown_pct": round(-magnitude, 4),
        "calmar": round(calmar, 4) if calmar is not None else None,
        "drawdown_duration": drawdown,
        # curve[0] es capital antes del primer cierre, no otro intervalo observado.
        "risk_metrics": risk_summary(curve[1:]),
        "exposure_pct": round(100 * spent_days / (end - start), 2),
        "operations": len(trades),
        "closed_trades": closed_trade_summary(cash_pairs), "estimated_cost_usd": round(total_cost, 2),
        "position_open_at_end": bool(units), "missing_signal_days": missing,
        "unfilled_last_signal": pending[0] if pending else None,
        "trades": trades,
    }


def compare(prices, capital, commission, spread, start_on=None, end_on=None):
    returns = list(annual_returns(prices))
    indices = [i for i, b in enumerate(prices)
               if (start_on is None or b.day >= start_on)
               and (end_on is None or b.day <= end_on)]
    eligible = [i for i in indices if returns[i] is not None]
    if not eligible or eligible[0] >= indices[-1]:
        raise ValueError("No hay ventana comparable con 365 días de calentamiento.")
    args = (prices, returns, eligible[0], indices[-1], capital, commission, spread)
    return {"rule_365d": simulate(*args), "buy_and_hold": simulate(*args, buy_hold=True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", choices=SUPPORTED, default="SPY")
    parser.add_argument("--prices", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--capital", type=float, default=5000)
    parser.add_argument("--commission", type=float, default=1)
    parser.add_argument("--half-spread-bps", type=float, default=5)
    opts = parser.parse_args()
    if opts.symbol == "QQQ" and opts.prices is None:
        parser.error("QQQ requiere --prices explícito (seleccione la ventana autorizada).")
    if opts.prices is None:
        opts.prices = Path("historico_inicial/market_SPY_adjusted.csv")
    if opts.output is None:
        opts.output = (DEFAULT_SPY_OUTPUT if opts.symbol == "SPY"
                       else Path("output/comparativa_qqq_365d.json"))
    if opts.symbol == "QQQ" and opts.output.resolve() == DEFAULT_SPY_OUTPUT.resolve():
        parser.error("QQQ no puede sobrescribir la salida normal de SPY.")
    prices = read_prices(opts.prices, opts.symbol)
    args = (prices, opts.capital, opts.commission, opts.half_spread_bps)
    result = {
        "schema_version": 1, "instrument": opts.symbol, "currency": "USD",
        "data": {"from": prices[0].day.isoformat(), "to": prices[-1].day.isoformat(),
                 "rows": len(prices), "source": "historical adjusted OHLC from repository"},
        "rule": RULE,
        "assumptions": {
            "initial_usd": opts.capital, "commission_usd_per_order": opts.commission,
            "half_spread_bps_per_order": opts.half_spread_bps,
            "fill": "next available session open after signal close",
            "terminal": "mark both portfolios at final close; no forced liquidation",
            "cash_yield_pct": 0, "tax_modeled": False, "fractional_units": True,
        },
        "caveats": [
            ("Proxy SPY/USD, no equivale a SPYL/EUR ni a sus costes de ejecución."
             if opts.symbol == "SPY" else
             "QQQ/USD, ensayo exploratorio independiente; referencia comprar y mantener QQQ."),
            "OHLC ajustado incluye dividendos y splits; no son precios nominales del bróker.",
            "Sin aportaciones, remuneración de efectivo ni impuestos.",
            "Resultado retrospectivo; los cortes no son una muestra virgen.",
            "Los subperiodos reinician posiciones y capital, y no deben encadenarse.",
            "Riesgo descriptivo: 252 intervalos observados/año y referencia 0%; sin intervalo ficticio de capital a primer cierre.",
            "Operaciones cerradas: pares compra/venta ejecutados; P/L neto de costes simulados en USD, sin impuestos.",
            "Calmar usa CAGR ACT/365 y magnitud de máxima caída entre marcas, sin redondeo previo.",
            "Duraciones en marcas de cierre observadas, no calendario de sesiones certificado; no se imputan recuperaciones pendientes.",
        ],
        "full": compare(*args),
        "subperiods": {},
    }
    for label, lo, hi in [("2017_2021", date(2017, 1, 1), date(2021, 12, 31)),
                          ("2022_onward", date(2022, 1, 1), None)]:
        try:
            result["subperiods"][label] = compare(*args, start_on=lo, end_on=hi)
        except ValueError as exc:
            result["subperiods"][label] = {"unavailable": str(exc)}
    opts.output.parent.mkdir(parents=True, exist_ok=True)
    opts.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
