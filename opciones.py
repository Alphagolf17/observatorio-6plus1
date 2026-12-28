"""Contexto de opciones SPX. Solo lectura, sin votos en las señales del radar."""
import argparse
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from calendario_radar import FERIADOS, last_closed_day, session_end

TITLE = "## Opciones del S&P 500 · contexto del cierre"
MADRID = ZoneInfo("Europe/Madrid")
HISTORY = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
STATS = "https://www.cboe.com/markets/us/options/market-statistics/daily/?dt={}"
JPM = "https://am.jpmorgan.com/us/en/asset-management/adv/funds/hedged-equity-fund-series/"
SYMBOLS = ("SPX", "VIX", "VIX3M", "SKEW")
DAY = timedelta(days=1)


def calendar_lines(day):
    """Próximos vencimientos desde el cierre, sin extrapolar años desconocidos."""
    monthly, quarterly = [], []
    for offset in range(5):
        year, m = divmod(day.year * 12 + day.month - 1 + offset, 12)
        if year not in FERIADOS:
            break
        month = m + 1
        first = date(year, month, 1)
        friday = first + (14 + (4 - first.weekday()) % 7) * DAY
        for event, target in [(friday, monthly), (date(year, month, monthrange(year, month)[1]), quarterly)]:
            if target is quarterly and month % 3:
                continue
            while not session_end("GLD", event):
                event -= DAY
            if event > day:
                target.append(event)

    def label(event):
        count = sum(bool(session_end("GLD", day + i * DAY)) for i in range(1, (event - day).days + 1))
        return f"{event} ({count} {'sesión' if count == 1 else 'sesiones'})"

    return [
        "- [OPEX](https://optionsfacts.cboe.com/) mensual estándar · "
        + (", ".join(map(label, monthly[:2])) or "sin calendario verificado"),
        "- Fin de trimestre · " + (label(quarterly[0]) if quarterly else "sin calendario verificado")
        + ". Fechas orientativas desde el cierre. La última negociación de cada serie puede ser anterior.",
    ]


def fetch(url):
    req = Request(url, headers={"User-Agent": "Observatorio6plus1/1.0"})
    with urlopen(req, timeout=12) as res:
        data = res.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("Respuesta excesiva")
        return data.decode("utf-8-sig")


def number(x, positive=False):
    if isinstance(x, bool) or not math.isfinite(float(x)) or (positive and float(x) <= 0):
        raise ValueError("Valor inválido")
    return float(x)


def closes(body, symbol, day, prior):
    dates = {d.strftime("%m/%d/%Y"): d for d in (day, prior) if d}
    result = {}
    for row in csv.DictReader(body.splitlines()):
        if row["DATE"] in dates:
            d = dates[row["DATE"]]
            if d in result:
                raise ValueError("Fecha duplicada")
            result[d] = number(row.get("CLOSE", row.get(symbol)), positive=True)
    return result


def put_call(body, day):
    # La URL puede reflejar la consulta aunque Cboe haya devuelto otra sesión.
    # El estado de la página de Cboe puede estar dividido entre varios scripts.
    decoder = json.JSONDecoder()
    parts = []
    for fragment in body.split("self.__next_f.push(")[1:]:
        chunk, _ = decoder.raw_decode(fragment)
        if len(chunk) == 2 and chunk[0] == 1 and isinstance(chunk[1], str):
            parts.append(chunk[1])
    page = "".join(parts) if parts else body
    key = '"optionsData":'
    if page.count(key) != 1:
        raise ValueError("Bloque de estadísticas ambiguo")
    data, _ = json.JSONDecoder().raw_decode("{" + page[page.index(key):])
    if data["selectedDate"] != day.isoformat():
        raise ValueError("Sesión incorrecta")
    stats = data["optionsData"]
    values = []
    for category, label in [("SPX + SPXW + SPXO", "SPX + SPXW + SPXO"), ("SUM OF ALL PRODUCTS", "TOTAL")]:
        volume, = (r for r in stats[category] if r["name"] == "VOLUME")
        calls, puts, total = (volume[k] for k in ("call", "put", "total"))
        if any(type(n) is not int or n < 0 for n in (calls, puts, total)) or not calls or calls + puts != total:
            raise ValueError("Volumen inconsistente")
        published, = (r["value"] for r in stats["ratios"] if r["name"] == label + " PUT/CALL RATIO")
        if abs(puts / calls - number(published)) > 0.005001:
            raise ValueError("Ratio inconsistente")
        values.append(puts / calls)
    return tuple(values)


def market_lines(day, loader):
    prior = last_closed_day("GLD", session_end("GLD", day) - timedelta(seconds=1))
    urls = {s: HISTORY.format(s) for s in SYMBOLS}
    urls["PC"] = STATS.format(day)
    results = {}
    with ThreadPoolExecutor(max_workers=len(urls)) as pool:
        tasks = {s: pool.submit(loader, url) for s, url in urls.items()}
        for s, task in tasks.items():
            try:
                body = task.result()
                results[s] = put_call(body, day) if s == "PC" else closes(body, s, day, prior)
            except Exception:
                results[s] = None

    def value(s, d=day):
        return (results[s] or {}).get(d)

    def fmt(n, digits=2):
        return f"{n:.{digits}f}".replace(".", ",")

    lines = []
    for s in SYMBOLS:
        current, previous = value(s), value(s, prior)
        info = "sin verificar" if current is None else fmt(current)
        if current and previous:
            diff = (current / previous - 1) * 100 if s == "SPX" else current - previous
            unit = "%" if s == "SPX" else "ptos."
            info += f" ({diff:+.2f} {unit} frente a {prior})".replace(".", ",", 1)
        lines.append(f"- [{s}]({urls[s]}) · {info}")
    curve = "sin verificar"
    if value("VIX") and value("VIX3M"):
        ratio = value("VIX") / value("VIX3M")
        relation = "por encima de" if ratio > 1 else "por debajo de" if ratio < 1 else "igual a"
        curve = f"{fmt(ratio, 3)} · volatilidad implícita a 30 días {relation} la de 93 días"
    lines.append(f"- VIX/VIX3M · {curve}")
    pc = results["PC"]
    details = f"SPX + SPXW + SPXO {fmt(pc[0])} · total Cboe {fmt(pc[1])}" if pc else "sin verificar"
    lines.append(f"- [Put/call por volumen]({urls['PC']}) · {details}")
    if all(value(s, d) for s in ("SPX", "VIX") for d in (day, prior)):
        if value("SPX") > value("SPX", prior) and value("VIX") < value("VIX", prior):
            lines.append("- El SPX subió y el VIX bajó. La coincidencia no demuestra retirada de coberturas.")
    return lines


def source(record, day, now):
    stamp = datetime.fromisoformat(record["published_at"])
    url = urlsplit(record["source"])
    if (url.scheme != "https" or not url.hostname or url.username or
            record["as_of"] != day.isoformat() or stamp.tzinfo is None or
            not session_end("GLD", day) <= stamp <= now):
        raise ValueError("Origen o fecha inválidos")
    return url.hostname, stamp.astimezone(timezone.utc).isoformat()


def sensitivities(record, day, now):
    """Cambio estimado de delta en USD, sin inferir el lado de los dealers del interés abierto."""
    host, stamp = source(record, day, now)
    if record["underlying"] != "SPX" or record["basis"] != "signed_dealer_estimate":
        raise ValueError("Falta el signo de las posiciones")
    spot = number(record["spot"], positive=True)
    rows = record["contracts"]
    seen = set()
    gamma, charm, vanna = [], [], []
    for row in rows:
        expiry = date.fromisoformat(row["expiry"])
        key = (row["root"], expiry, row["type"], number(row["strike"], positive=True))
        qty = row["net_contracts"]
        if (key in seen or key[0] not in ("SPX", "SPXW") or key[2] not in ("P", "C")
                or expiry <= day + DAY or type(qty) is not int):
            raise ValueError("Contrato no admisible")
        seen.add(key)
        scale = qty * 100 * spot / 1e6
        g = number(row["gamma_per_point"])
        if g < 0:
            raise ValueError("Gamma por contrato largo inválida")
        gamma.append(scale * g * spot * .01)
        charm.append(scale * number(row["delta_change_1d"]))
        vanna.append(scale * number(row["delta_change_1vol_pt"]))
    if not seen:
        raise ValueError("Sin contratos")
    gex, ch, va = (number(math.fsum(col)) for col in (gamma, charm, vanna))
    return (f"- Estimación local para {len(seen)} series SPX · cambio de delta en millones de USD · "
            f"GEX (+1 % del índice) {gex:+.3f} · Charm (+1 día) {ch:+.3f} · Vanna (+1 punto de vol.) {va:+.3f}. "
            f"Fuente declarada {host} · {stamp}. Sin validación independiente ni inferencia de órdenes.")


def collar(record, day, now):
    host, stamp = source(record, day, now)
    low, high, call = (number(record[k], positive=True) for k in ("short_put", "long_put", "short_call"))
    if (host not in {"am.jpmorgan.com", "www.sec.gov", "www.jpmorgan.com"} or
            record["fund"] != "JHEQX" or record["underlying"] != "SPX" or
            not low < high < call or date.fromisoformat(record["expiry"]) <= day):
        raise ValueError("Cartera no identificada o vencida")
    return (f"- Collar JPMorgan JHEQX · dato local al cierre · put comprada {high:g}, put vendida {low:g}, "
            f"call vendida {call:g} · vence {record['expiry']}. Fuente declarada {host} · {stamp}. "
            "Requiere contraste con la cartera publicada.")


def supplemental_lines(data, day, now):
    lines = []
    for name, calc, missing in [
        ("dealers", sensitivities, "GEX, Charm y Vanna · sin estimación validada de posiciones por contrato."),
        ("collar", collar, f"[Collar JPMorgan JHEQX]({JPM}) · niveles sin verificar. El calendario no acredita la renovación."),
    ]:
        try:
            lines.append(calc(data[name], day, now))
        except (ValueError, KeyError, TypeError, OverflowError, AttributeError):
            lines.append("- " + missing)
    return lines


def panel(day, now, loader=fetch, extra=None):
    if not session_end("GLD", day) or session_end("GLD", day) > now:
        return [TITLE, "", "Sin cierre estadounidense verificable para la fecha solicitada."]
    status = "último cierre de referencia" if last_closed_day("GLD", now) == day else "cierre histórico"
    lines = [TITLE, "", f"Cboe · {day} ({status}) · consulta {now.astimezone(MADRID):%Y-%m-%d %H:%M} Madrid.",
             "", *calendar_lines(day), *market_lines(day, loader), *supplemental_lines(extra or {}, day, now),
             "", "El volumen no identifica al comprador. Este panel no activa operaciones ni cambia el semáforo."]
    return lines


def context(session):
    # Límite independiente incluso ante DNS bloqueado. Conservar la agenda si falla la red.
    try:
        day = date.fromisoformat(session)
    except (TypeError, ValueError):
        return [TITLE, "", "Fecha de cierre sin verificar."]
    try:
        run = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--cierre", day.isoformat()],
                             capture_output=True, check=True, timeout=20, encoding="utf-8")
        return run.stdout.splitlines()
    except (OSError, ValueError, subprocess.SubprocessError):
        lines = [TITLE, "", "Consulta de opciones sin verificar."]
        if session_end("GLD", day) and session_end("GLD", day) <= datetime.now(timezone.utc):
            lines.extend(calendar_lines(day))
        return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cierre", type=date.fromisoformat)
    parser.add_argument("--suplemento", type=Path, help="JSON privado opcional, solo para análisis local")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    day = args.cierre or last_closed_day("GLD", now)
    if not day:
        raise SystemExit("Calendario no disponible")
    extra = json.loads(args.suplemento.read_text(encoding="utf-8")) if args.suplemento else {}
    print("\n".join(panel(day, now, extra=extra)))


if __name__ == "__main__":
    main()
