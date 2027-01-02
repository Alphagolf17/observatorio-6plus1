"""H-REL-EXT-001: extremos descriptivos de relativo a 5 sesiones sobre fotos previas."""
from datetime import datetime
from universo_radar import ASSETS
from analisis_rotacion import load_snapshots
from fotografia_radar import asset_symbols

WINDOW = 20
# Universo fijo: acciones/ETF en USD cotizados en EE. UU.; no SPY ni BTC UTC.
SYMBOLS = ("QQQ","IWM","SMH","XLK","XLF","XLE","XLI","XLV","XLP","XLU",
           "CIBR","COPX","GLD","EWT","EWY","FXI","VGK","ASML")
BASIS = "Yahoo Finance auto_adjust=True"


def evaluate(history, current):
    day = current["reference_close_date"]
    if current["price_basis"] != BASIS or asset_symbols(current, day, "SPY", BASIS, len(ASSETS)) != set(ASSETS):
        raise ValueError("Base de precios incompatible")
    photos = load_snapshots(history=history, through=day, universe=ASSETS,
                            price_basis=BASIS, include_capture=True)
    latest = photos[day]
    stamp = datetime.fromisoformat(current["generated_at_utc"])
    if (latest["assets"] != {a["symbol"]: a for a in current["assets"]}
            or set(latest["assets"]) != set(ASSETS) or latest["capture"] != stamp):
        raise ValueError("Foto actual no concordante")
    previous = {d:p for d,p in photos.items() if d < day}
    eligible = [d for d,p in previous.items() if p["capture"] < stamp
                and set(p["assets"]) == set(ASSETS)]
    selected = sorted(eligible)[-WINDOW:]
    result = {"session":day,"capture_utc":stamp.isoformat(),
              "eligible_count":len(eligible),"excluded_count":len(previous)-len(eligible),
              "reference_dates":selected,
              "rows":None}
    if len(selected) != WINDOW:
        return result
    rows = []
    for symbol in SYMBOLS:
        values = [photos[d]["assets"][symbol]["relative_vs_spy_pp"]["5"] for d in selected]
        low, high = min(values), max(values)
        value = latest["assets"][symbol]["relative_vs_spy_pp"]["5"]
        rows.append({"symbol":symbol, "value":value, "low":low, "high":high,
                     "status":"supera_maximo" if value > high else
                              "cae_bajo_minimo" if value < low else "dentro_rango"})
    result["rows"] = rows
    return result
