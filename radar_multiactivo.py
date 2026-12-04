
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

from calendario_radar import META, NY, independent_close, session_end

ASSETS = {
    "SPY": "S&P 500",
    "QQQ": "Nasdaq 100",
    "IWM": "Small caps EEUU",
    "SMH": "Semiconductores",
    "XLK": "Tecnologia",
    "XLF": "Finanzas",
    "XLE": "Energia",
    "XLI": "Industriales",
    "XLV": "Salud",
    "XLP": "Consumo defensivo",
    "XLU": "Utilities",
    "CIBR": "Ciberseguridad",
    "COPX": "Mineras de cobre",
    "GLD": "ETF de oro (NYSE Arca)",
    "BTC-USD": "Bitcoin USD",
    "EWT": "Taiwan ETF",
    "EWY": "Corea del Sur ETF",
    "FXI": "China ETF",
    "VGK": "Europa ETF",
    "ASML": "ASML ADR",
}

WINDOWS = (5, 20, 60)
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


def download_close(ticker, reference=None):
    query = {"period": "1y"} if reference is None else {
        "start": (reference-timedelta(days=370)).isoformat(),
        "end": (reference+timedelta(days=1)).isoformat(),
    }
    data = yf.download(
        ticker,
        **query,
        interval="1d",
        ignore_tz=ticker not in META,
        auto_adjust=True,
        progress=False,
        threads=False,
        timeout=20,
    )

    if data.empty:
        raise ValueError("Descarga vacia")

    close = data["Close"]

    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]

    close = pd.to_numeric(
        close, errors="coerce"
    ).dropna()

    close = close[close.map(lambda price: math.isfinite(price) and price > 0)]
    index = pd.DatetimeIndex(close.index)
    if ticker in META:
        if index.tz is None:
            raise ValueError("Fuente sin zona horaria en la serie diaria")
        index = index.tz_convert(NY if ticker == "GLD" else timezone.utc)
        if not (index == index.normalize()).all():
            raise ValueError("Fuente con un inicio de día incompatible con su calendario")
        index = index.tz_localize(None)

    close.index = index.normalize()
    return close[~close.index.duplicated(keep="last")].sort_index()


def ranking_close(close, ticker, reference, now):
    if ticker in META:
        end = session_end(ticker, reference)
        if end is None or end > now:
            raise ValueError("El cierre de referencia aún no consta como completado en el calendario")

    # Eliminar todos los precios posteriores al cierre
    # utilizado por el radar principal.
    cutoff = pd.Timestamp(reference)
    close = close.loc[close.index <= cutoff]

    if close.empty:
        raise ValueError("No hay precios anteriores al corte")

    if close.index[-1].date() != reference:
        raise ValueError(
            "No existe cierre en fecha de referencia: "
            + str(close.index[-1].date())
        )

    if len(close) < 65:
        raise ValueError(
            f"Historico insuficiente: {len(close)} sesiones"
        )

    return close


def load_benchmark(reference, now):
    failures = []
    for delay, explicit in ((0, False), (3, True), (8, True)):
        if delay:
            time.sleep(delay)
        try:
            close = download_close("SPY", reference) if explicit else download_close("SPY")
            return ranking_close(close, "SPY", reference, now), failures
        except Exception as exc:
            # Keep diagnostics free of provider request URLs.
            failures.append({"query": "explicit_range" if explicit else "rolling_year",
                             "type": type(exc).__name__,
                             "reason": str(exc) if type(exc) is ValueError
                             and str(exc).startswith(("No existe cierre", "Descarga vacia", "Historico insuficiente"))
                             else "descarga_o_dato_invalido"})
    return None, failures


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    reference = get_reference_date()

    histories = {}
    warnings = []
    market_closes = {}

    benchmark, benchmark_failures = load_benchmark(reference, now)
    benchmark_status_file = OUT / "radar_multiactivo_status.json"
    save_json(benchmark_status_file, {
        "reference_close_date": reference.isoformat(),
        "provider": "Yahoo Finance via yfinance",
        "status": "available" if benchmark is not None else "benchmark_unavailable",
        "attempts": len(benchmark_failures) + int(benchmark is not None),
        "previous_failures": benchmark_failures,
    })
    if benchmark is None:
        raise SystemExit("SPY ajustado de Yahoo no disponible para la fecha de referencia tras tres intentos")
    histories["SPY"] = benchmark
    range_fallback = ["SPY"] if benchmark_failures else []
    for ticker in ASSETS:
        if ticker == "SPY":
            continue
        try:
            close = download_close(ticker)
            if ticker in META:
                prices = {stamp.date(): float(value) for stamp, value in close.items()}
                market_closes[ticker] = independent_close(ticker, prices, now)
            histories[ticker] = ranking_close(close, ticker, reference, now)
        except Exception:
            try:
                # The rolling response may not yet include a completed day.
                # Request an explicit interval from the same adjusted source;
                # use the complete interval, never stitch different vintages.
                close = download_close(ticker, reference)
                histories[ticker] = ranking_close(close, ticker, reference, now)
                range_fallback.append(ticker)
                if ticker in META:
                    prices = {stamp.date(): float(value) for stamp,value in close.items()}
                    alternate = independent_close(ticker, prices, now)
                    old = market_closes.get(ticker, {}).get("observed_day") or ""
                    if (alternate["observed_day"] or "") >= old:
                        market_closes[ticker] = alternate
                continue
            except Exception as exc:
                warnings.append(f"{ticker}: {type(exc).__name__} (periodo y rango comprobados)")
                continue


    for ticker in META:
        if ticker not in market_closes:
            market_closes[ticker] = independent_close(ticker, {}, now)
            if market_closes[ticker]["status"] == "missing":
                market_closes[ticker]["status"] = "unavailable"

    if "SPY" not in histories:
        raise SystemExit(
            "SPY no disponible para la fecha de referencia"
        )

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

    report = {
        "schema_version": 2,
        "generated_at_utc": now.isoformat(),
        "reference_close_date": reference.isoformat(),
        "benchmark": "SPY",
        "price_basis": "Yahoo Finance auto_adjust=True",
        "coverage": coverage,
        "independent_daily_closes": market_closes,
        "yahoo_explicit_range_used": range_fallback,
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

    # Primera fotografia valida de cada fecha.
    # Las ejecuciones posteriores no la sobrescriben.
    snapshot = (
        HISTORY
        / f"clasificacion_{reference.isoformat()}.json"
    )

    if not snapshot.exists():
        save_json(snapshot, report)
        print("Nueva fotografia historica creada")
    else:
        print("Fotografia existente conservada")

    print(
        f"Radar multiactivo sincronizado: "
        f"{len(results)}/{len(ASSETS)} activos, "
        f"cierre {reference.isoformat()}"
    )


if __name__ == "__main__":
    main()
