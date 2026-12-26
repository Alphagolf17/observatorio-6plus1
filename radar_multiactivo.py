
"""Observatorio 6+1: radar multiactivo sincronizado.

Usa exclusivamente cierres hasta la fecha del radar principal.
Conserva una fotografia diaria de la clasificacion.
No genera operaciones de inversion.
"""
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

from amplitud_etf import ASIA_INSTRUMENTS, build_asia, markdown_asia
from amplitud_etf import build as build_amplitud, markdown as markdown_amplitud

from calendario_radar import META, NY, independent_close, last_closed_day, session_end
from fotografia_radar import save_session_snapshot
from universo_radar import ASSETS, WINDOWS


OUT = Path("output")
HISTORY = Path("historico_multiactivo")


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


def get_reference_date():
    path = OUT / "radar_6plus1.json"
    radar = json.loads(path.read_text(encoding="utf-8"))

    market = radar["market_data"]
    required = ("SPY", "QQQ", "SMH")
    dates = [market[s]["date"] for s in required]

    if len(set(dates)) != 1:
        raise ValueError("Radar principal sin fechas alineadas")

    reference = date.fromisoformat(dates[0])
    today = datetime.now(timezone.utc).date()
    age = (today - reference).days

    if not 0 <= age <= 5:
        raise ValueError("Fecha del radar principal no vigente")

    return reference


def _close_column(data, ticker):
    """No infiere el símbolo de la primera columna de una respuesta multi."""
    columns = data.columns
    if isinstance(columns, pd.MultiIndex):
        if columns.nlevels != 2:
            raise ValueError("Columnas Close ambiguas")
        names = list(columns.names)
        if names.count("Price") == names.count("Ticker") == 1:
            price_level, ticker_level = names.index("Price"), names.index("Ticker")
        else:
            levels = [i for i in range(2) if "Close" in columns.get_level_values(i)]
            if len(levels) != 1:
                raise ValueError("No se puede identificar la columna Close")
            price_level = levels[0]
            ticker_level = 1 - price_level
        matches = [i for i, labels in enumerate(columns) if labels[price_level] == "Close"]
        if len(matches) != 1:
            raise ValueError("Columna Close ausente o ambigua")
        if columns[matches[0]][ticker_level] != ticker:
            raise ValueError(f"Columna Close de símbolo distinto de {ticker}")
    else:
        matches = [i for i, label in enumerate(columns) if label == "Close"]
        if len(matches) != 1:
            raise ValueError("Columna Close ausente o ambigua")
    return data.iloc[:, matches[0]].rename("Close")


class EmptyDownload(ValueError):
    """Respuesta sin filas útiles, potencialmente transitoria."""


def download_close(ticker, *, start=None, end=None):
    """Una serie ajustada de Yahoo por consulta. El final explícito es exclusivo."""
    if (start is None) != (end is None):
        raise ValueError("Ventana de descarga incompleta")
    window = {"period": "1y"} if start is None else {"start": start, "end": end}
    data = yf.download(
        ticker,
        **window,
        interval="1d",
        ignore_tz=ticker not in META,
        auto_adjust=True,
        progress=False,
        threads=False,
        timeout=20,
    )

    if data.empty:
        raise EmptyDownload("Descarga vacía")

    close = _close_column(data, ticker)
    index = pd.DatetimeIndex(close.index)
    if index.hasnans:
        raise ValueError("Fuente con fecha de sesión ausente")
    if ticker in META:
        if index.tz is None:
            raise ValueError("Fuente sin zona horaria en la serie diaria")
        index = index.tz_convert(NY if ticker == "GLD" else timezone.utc)
        if not (index == index.normalize()).all():
            raise ValueError("Fuente con un inicio de día incompatible con su calendario")
        index = index.tz_localize(None)

    sessions = index.normalize()
    if not sessions.is_unique:
        raise ValueError(f"Fuente con filas duplicadas por sesión para {ticker}")

    # Validar la agenda antes de descartar NaN o precios fuera del dominio:
    # incluso dos filas de las que quede una sola son una serie ambigua.
    close = pd.to_numeric(close.set_axis(sessions), errors="coerce").dropna()
    return close[close.map(lambda price: math.isfinite(price) and price > 0)].sort_index()


def transient(error):
    """Solo fallos de transporte, cuota temporal o descargas vacías."""
    status = getattr(getattr(error, "response", None), "status_code", None)
    if status is not None:
        return status in (408, 429, 500, 502, 503, 504)
    return (isinstance(error, (EmptyDownload, TimeoutError, ConnectionError))
            or type(error).__name__ in {"YFRateLimitError", "ReadTimeout", "ConnectTimeout"})


def download_core(ticker, reference, now, retries):
    """Reconsulta la serie entera sin empalmar precios, mover el corte o cambiar fuente."""
    expected = last_closed_day(ticker, now) if ticker in META else reference
    end = session_end(ticker, reference)
    if end is None or end > now or expected is None:
        # La sesión abierta no se recupera con reintentos. El ranking la rechazará.
        return download_close(ticker)
    # Durante festivos o fines de semana, BTC puede necesitar dos fechas distintas.
    # Cambiar la petición de periodo relativo por límites de calendario evita
    # repetir literalmente la consulta pendiente. Ninguna ventana autoriza un NaN.
    until = (max(reference, expected) + timedelta(days=1)).isoformat()
    required = {pd.Timestamp(reference), pd.Timestamp(expected)}
    window = {}
    for attempt, delay in enumerate((5, 20, None), 1):
        try:
            close = download_close(ticker, **window)
        except Exception as error:
            if delay is None or sum(retries.values()) >= 6 or not transient(error):
                raise
            cause = type(error).__name__
        else:
            missing = sorted(day for day in required if day not in close.index)
            if not missing:
                if window:
                    print(f"{ticker} recuperado con fechas explícitas hasta {until} (excluido)")
                return close
            cause = "sin cierre " + ", ".join(str(day.date()) for day in missing)
            if delay is None or sum(retries.values()) >= 6:
                print(f"{ticker}: {cause} tras agotar los reintentos")
                return close  # La validación normal identifica el cierre ausente.
        # Ambas consultas cubren holgadamente las ventanas de 5, 20 y 60 sesiones.
        span = 365 if attempt == 1 else 180
        window = {"start": (reference - timedelta(days=span)).isoformat(), "end": until}
        retries[ticker] += 1
        print(f"Reintento {attempt}/2 de {ticker} en {delay}s ({cause}, {span} días)", flush=True)
        time.sleep(delay)


def ranking_close(close, ticker, reference, now):
    if ticker in META:
        end = session_end(ticker, reference)
        if end is None:
            raise ValueError(f"No hay cierre de calendario para la sesión {reference}")
        if end > now:
            raise ValueError(
                f"Sesión {reference} aún abierta; cierre previsto {end.isoformat()}"
            )

    # Eliminar todos los precios posteriores al cierre
    # utilizado por el radar principal.
    cutoff = pd.Timestamp(reference)
    close = close.loc[close.index <= cutoff]

    if close.empty:
        raise ValueError(f"No hay precios en la sesión {reference} ni antes")

    if close.index[-1].date() != reference:
        raise ValueError(
            f"No existe cierre para la sesión {reference}; "
            f"último disponible al corte: {close.index[-1].date()}"
        )

    if len(close) < 65:
        raise ValueError(
            f"Historico insuficiente: {len(close)} sesiones"
        )

    return close


def core_download_order():
    """Prioriza el benchmark y los cierres independientes sin ampliar el presupuesto."""
    priority = ("SPY", "BTC-USD", "GLD")
    return (*priority, *(symbol for symbol in ASSETS if symbol not in priority))


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    reference = get_reference_date()

    histories = {}
    warnings = []
    market_closes = {}

    retries = dict.fromkeys(ASSETS, 0)
    for ticker in core_download_order():
        try:
            close = download_core(ticker, reference, now, retries)
            if ticker in META:
                prices = {stamp.date(): float(value) for stamp, value in close.items()}
                market_closes[ticker] = independent_close(ticker, prices, now)
            histories[ticker] = ranking_close(close, ticker, reference, now)
        except Exception as exc:
            warnings.append(
                f"{ticker}: {type(exc).__name__}: {exc}"
            )

    for ticker in META:
        if ticker not in market_closes:
            market_closes[ticker] = independent_close(ticker, {}, now)
            if market_closes[ticker]["status"] == "missing":
                market_closes[ticker]["status"] = "unavailable"

    # Incluso cuando falta SPY el resumen de Actions puede explicar el fallo.
    status = {
        "reference_close_date": reference.isoformat(),
        "expected": len(ASSETS),
        "missing": sorted(ASSETS.keys() - histories.keys()),
        "retries": {s: n for s, n in retries.items() if n},
        "independent_closes": {s: {"status": p["status"], "observed_day": p["observed_day"],
                                    "expected_day": p["expected_day"]}
                               for s, p in market_closes.items()},
    }
    save_json(OUT / "estado_descargas.json", status)
    if "SPY" not in histories:
        raise SystemExit("SPY no disponible para la fecha de referencia tras validar la descarga")

    benchmark = histories["SPY"]
    results = []

    for ticker, close in histories.items():
        aligned = pd.concat(
            [
                close.rename("asset"),
                benchmark.rename("spy"),
            ],
            axis=1,
        ).dropna().sort_index()

        if len(aligned) < 65:
            warnings.append(
                f"{ticker}: menos de 65 sesiones comunes"
            )
            continue

        if aligned.index[-1].date() != reference:
            warnings.append(
                f"{ticker}: fecha final no sincronizada"
            )
            continue

        returns = {}
        relative = {}

        for n in WINDOWS:
            asset_return = (
                aligned["asset"].iloc[-1]
                / aligned["asset"].iloc[-1 - n]
                - 1
            ) * 100

            spy_return = (
                aligned["spy"].iloc[-1]
                / aligned["spy"].iloc[-1 - n]
                - 1
            ) * 100

            returns[str(n)] = round(
                float(asset_return), 3
            )
            relative[str(n)] = round(
                float(asset_return - spy_return), 3
            )

        results.append({
            "symbol": ticker,
            "name": ASSETS[ticker],
            "date": reference.isoformat(),
            "close_usd_or_native": round(
                float(aligned["asset"].iloc[-1]), 4
            ),
            "sessions": len(aligned),
            "return_pct": returns,
            "relative_vs_spy_pp": relative,
        })

    results.sort(
        key=lambda x: x["relative_vs_spy_pp"]["20"],
        reverse=True,
    )

    coverage = {
        "expected": len(ASSETS),
        "valid": len(results),
    }

    supplemental = {ticker: histories[ticker] for ticker in ("SPY", "SMH") if ticker in histories}
    for ticker in ("RSP", "SOXX"):
        try:
            supplemental[ticker] = download_close(ticker)
        except Exception:
            # La falta se marca por ventana; no cambia la validez del radar núcleo.
            supplemental[ticker] = None
    amplitud = build_amplitud(supplemental, reference, now)

    asia_histories = {"SPY": benchmark}
    for ticker in ASIA_INSTRUMENTS:
        try:
            asia_histories[ticker] = download_close(ticker)
        except Exception:
            # Una fuente faltante solo invalida su comparación.
            asia_histories[ticker] = None
    asia = build_asia(asia_histories, reference, now)

    report = {
        "schema_version": 2,
        "generated_at_utc": now.isoformat(),
        "reference_close_date": reference.isoformat(),
        "benchmark": "SPY",
        "price_basis": "Yahoo Finance auto_adjust=True",
        "coverage": coverage,
        "independent_daily_closes": market_closes,
        "supplemental_etf_breadth": amplitud,
        "supplemental_etf_asia": asia,
        "assets": results,
        "warnings": warnings,
        "limitations": [
            "Solo se utilizan precios hasta la fecha de referencia.",
            "La fecha de referencia procede del radar principal.",
            "No se mezclan sesiones bursatiles abiertas.",
            "El ranking alinea BTC y SPY por etiqueta de fecha, no por hora de cierre.",
            "El dato BTC del ranking no habría estado disponible al cierre de SPY ese día.",
            "Los cierres independientes no son intradía ni informan la hora de publicación.",
            "GLD representa un ETF estadounidense, no oro spot ni un precio en EUR.",
            "Los retornos usan precios ajustados de Yahoo Finance.",
            "Los ajustes historicos pueden revisarse posteriormente.",
            "Fortaleza relativa no demuestra flujos institucionales.",
            "Los resultados no son senales de compra o venta.",
        ],
    }

    save_json(OUT / "radar_multiactivo.json", report)

    lines = [
        "# Radar multiactivo 6+1",
        "",
        f"Fecha de cierre: {reference.isoformat()}",
        f"Cobertura: {len(results)}/{len(ASSETS)}",
        "",
        "| Activo | 20 sesiones | Relativo SPY (pp) |",
        "|---|---:|---:|",
    ]

    for asset in results:
        lines.append(
            f"| {asset['symbol']} | "
            f"{asset['return_pct']['20']:+.2f}% | "
            f"{asset['relative_vs_spy_pp']['20']:+.2f} |"
        )

    lines.extend(["", "## Cierres en su propio calendario",
                  "", "| Serie | Día observado | Día esperado | Cierre USD | Cambio diario | Estado |",
                  "|---|---|---|---:|---:|---|"])
    for ticker, point in market_closes.items():
        close = point["close_usd"]
        change = point["daily_change_pct"]
        close_label = "—" if close is None else f"{close:,.2f}"
        change_label = "—" if change is None else f"{change:+.2f}%"
        lines.append(f"| {ticker} | {point['observed_day'] or '—'} | "
                     f"{point['expected_day'] or '—'} | {close_label} | "
                     f"{change_label} | {point['status']} |")
    lines.append("GLD es un ETF en USD; BTC usa días UTC completos. No son precios en directo.")

    lines.extend(markdown_amplitud(amplitud))
    lines.extend(markdown_asia(asia))

    if warnings:
        lines.extend(["", "## Advertencias"])
        lines.extend(f"- {w}" for w in warnings)

    (OUT / "radar_multiactivo.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    if len(results) < 15:
        raise SystemExit(
            f"Cobertura insuficiente: {len(results)}/20"
        )

    state = save_session_snapshot(HISTORY, report, len(ASSETS))
    print(f"Fotografía histórica: {state}")

    print(
        f"Radar multiactivo sincronizado: "
        f"{len(results)}/{len(ASSETS)} activos, "
        f"cierre {reference.isoformat()}"
    )


if __name__ == "__main__":
    main()
