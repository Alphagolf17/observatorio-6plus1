"""Pulso intradía informativo. Sin escrituras, credenciales ni señales del cierre."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
SYMBOLS = {
    "ES=F": "Futuro S&P 500", "NQ=F": "Futuro Nasdaq 100",
    "^VIX": "VIX al contado", "CL=F": "WTI", "GC=F": "Oro",
    "DX-Y.NYB": "Índice dólar", "^TNX": "Rendimiento EE. UU. 10 años", "BTC-USD": "Bitcoin",
}


def fetch(symbol, *, since=None):
    period = "range=5d" if since is None else (
        f"period1={int(since.timestamp())}&period2={int(datetime.now(timezone.utc).timestamp())}")
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol, safe="")
           + "?interval=5m&" + period + "&includePrePost=true")
    req = Request(url, headers={"User-Agent": "Observatorio6plus1/1.0"})
    with urlopen(req, timeout=4 if since is None else 9) as response:
        return json.loads(response.read(1_000_000 if since is None else 2_500_000))


def closed_bars(data, symbol, now):
    """Prefijo con cierre acreditado por una marca posterior del proveedor."""
    chart = data["chart"]
    if chart.get("error"):
        return None
    series, = chart["result"]
    if series["meta"]["symbol"] != symbol:
        return None
    timestamps = series["timestamp"]
    prices = series["indicators"]["quote"][0]["close"]
    cutoff = now.timestamp()
    # La última muestra puede ser un tick dentro de una barra retrasada.
    # El reloj local por sí solo no demuestra que esa barra haya terminado.
    if not timestamps or type(timestamps[-1]) is not int:
        return None
    provider_cutoff = timestamps[-1]
    bars = []
    previous = None
    for stamp, value in zip(timestamps, prices, strict=True):
        if (type(stamp) is not int or stamp > cutoff or
                (previous is not None and stamp <= previous)):
            return None
        previous = stamp
        if stamp + 300 <= provider_cutoff:
            bars.append((stamp, value))
    return bars


def movement(data, symbol, now):
    """Exigir barras completas y contiguas. Nunca saltar una pausa de negociación."""
    bars = closed_bars(data, symbol, now)
    if not bars:
        return None
    cutoff = now.timestamp()
    bars = bars[-13:]
    if len(bars) != 13 or cutoff - bars[-1][0] > 1800:
        return None
    for i, (stamp, price) in enumerate(bars):
        if (stamp != bars[0][0] + i * 300 or stamp % 300 or
                type(price) not in (int, float) or not math.isfinite(price) or price <= 0):
            return None
    end, last = bars[-1]
    first = bars[0][1]
    change = (last - first) * 100 if symbol == "^TNX" else (last / first - 1) * 100
    if not math.isfinite(change):
        return None
    return datetime.fromtimestamp(end + 300, MADRID), change


def render(now=None, loader=fetch):
    def load(symbol):
        try:
            return loader(symbol)
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=len(SYMBOLS)) as pool:
        raw = dict(zip(SYMBOLS, pool.map(load, SYMBOLS)))
    now = now or datetime.now(timezone.utc)
    points = {}
    for symbol, data in raw.items():
        try:
            points[symbol] = movement(data, symbol, now)
        except (KeyError, TypeError, IndexError, ValueError, OverflowError):
            points[symbol] = None
    count = sum(p is not None for p in points.values())
    lines = [f"Consulta en Madrid · {now.astimezone(MADRID):%d/%m/%Y %H:%M %Z} · "
             f"cobertura {count}/{len(points)}.",
             "Variación en 60 minutos hasta la última barra completa disponible. "
             "Yahoo Finance puede llevar retraso. Cada fila tiene su propia hora de fin.",
             "", "| Referencia | Fin en Madrid | Cambio en 1 h |", "|---|---|---|"]
    for symbol, point in points.items():
        link = f"[{SYMBOLS[symbol]}](https://finance.yahoo.com/quote/{quote(symbol, safe='')}/)"
        if point is None:
            lines.append(f"| {link} | — | Sin dato reciente |")
            continue
        end, change = point
        unit = "pb" if symbol == "^TNX" else "%"
        value = f"{change:+.2f}".replace(".", ",")
        lines.append(f"| {link} | {end:%d/%m %H:%M %Z} | {value} {unit} |")
    lines += ["", "Las barras recientes no acreditan que el mercado siga abierto. "
              "Comprobar el calendario, el contrato y su liquidación anterior antes de interpretar una apertura. "
              "Los movimientos por sí solos no confirman noticias ni sus causas."]
    return lines


def context():
    # Aislar red y DNS del presupuesto del informe, incluso ante bloqueos de un proveedor.
    try:
        job = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                             timeout=10, capture_output=True, text=True, check=True)
        return job.stdout.splitlines() or ["Sin consulta intradía verificable."]
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ["Sin consulta intradía verificable."]


if __name__ == "__main__":
    print("\n".join(render()))
