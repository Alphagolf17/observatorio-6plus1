"""Observaciones prospectivas de cinco minutos. No consulta noticias ni envía avisos."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from math import isfinite, sqrt
import re
from statistics import median
from urllib.parse import quote
from urllib.request import Request, urlopen

from calendario_radar import NY, session_end
from preapertura import closed_bars, fetch

UTC = timezone.utc
DAYS, N = 56, 20
STEP = 300
WINDOWS = (5, 15, 30, 60)
FUTURES = {"ES=F": "CME", "NQ=F": "CME", "CL=F": "NYM", "BZ=F": "NYM", "GC=F": "CMX"}
CRYPTO = {"BTC-USD", "ETH-USD"}
INDICES = {"^TNX", "^VIX", "DX-Y.NYB"}
# Mínimo de 15 min en % (pb para ^TNX), referencia y signo para corroborar.
# Son hipótesis de partida. La comparación relativa se estima aparte.
RULES = {
    "ES=F": (.35, "NQ=F", 1), "NQ=F": (.50, "ES=F", 1),
    "CL=F": (.85, "BZ=F", 1), "BZ=F": (.85, "CL=F", 1),
    "GC=F": (.40, "DX-Y.NYB", -1), "DX-Y.NYB": (.18, "GC=F", -1),
    "^TNX": (4, "DX-Y.NYB", 1), "^VIX": (4, "SPY", -1),
    "BTC-USD": (.95, "ETH-USD", 1), "ETH-USD": (1.2, "BTC-USD", 1),
    "SPY": (.35, "QQQ", 1), "QQQ": (.50, "SPY", 1),
    "SMH": (.70, "QQQ", 1), "SOXX": (.70, "QQQ", 1), "GLD": (.40, "GC=F", 1),
    "NVDA": (1, "SMH", 1), "MU": (1.2, "SMH", 1), "AVGO": (1, "SMH", 1),
    "TSM": (1, "SMH", 1), "ASML": (1, "SMH", 1), "SNDK": (1.5, "SMH", 1),
    "GOOGL": (.8, "QQQ", 1), "MSFT": (.8, "QQQ", 1), "ORCL": (1, "QQQ", 1),
    "VRT": (1.25, "QQQ", 1),
}


def instant(stamp):
    return datetime.fromtimestamp(stamp, UTC)


def session(symbol, moment):
    """Filtro conservador ET. Las sesiones acortadas se excluyen al completo."""
    if symbol in CRYPTO:
        return moment.astimezone(UTC).date()
    local = moment.astimezone(NY)
    day, clock = local.date(), local.time()
    if symbol in FUTURES or symbol == "DX-Y.NYB":
        if time(17) <= clock < time(18):
            return None
        if clock >= time(18):
            day += timedelta(days=1)
    elif not time(9, 30) <= clock < time(16):
        return None
    end = session_end("GLD", day)
    return day if end and end.astimezone(NY).hour == 16 else None


def resolve(symbol, now):
    """Comprobar el subyacente del continuo antes de pedir la serie del contrato."""
    if symbol not in FUTURES:
        return symbol
    url = "https://finance.yahoo.com/quote/" + quote(symbol, safe="") + "/"
    with urlopen(Request(url, headers={"User-Agent": "Observatorio6plus1/1.0"}), timeout=6) as page:
        html = page.read(2_000_000).decode("utf-8").replace('\\"', '"')
    found = set(re.findall(r'"symbol":"' + re.escape(symbol) + r'","underlyingSymbol":"([^"]+)"', html))
    contract, = found
    check_contract(symbol, contract, now)
    return contract


def check_contract(symbol, contract, now):
    if symbol not in FUTURES:
        if symbol != contract:
            raise ValueError("Símbolo inesperado")
        return
    months = "FGHJKMNQUVXZ"
    match = re.fullmatch(symbol[:-2] + r"([FGHJKMNQUVXZ])(\d{2})\." + FUTURES[symbol], contract)
    if not match:
        raise ValueError("Vencimiento sin identificar")
    distance = (2000 + int(match[2]) - now.year) * 12 + months.index(match[1]) + 1 - now.month
    if not 0 <= distance <= 6:
        raise ValueError("Vencimiento fuera de rango")


def numeric(x):
    return type(x) in (float, int) and isfinite(x)


@dataclass(frozen=True)
class Series:
    contract: str
    fetched: datetime
    bars: dict  # comienzo UTC -> (cierre, volumen o None, apertura)
    last: int   # fin exclusivo de barra completada


def parse(data, symbol, contract, now):
    check_contract(symbol, contract, now)
    confirmed = closed_bars(data, contract, now)
    if not confirmed:
        raise ValueError("Sin cierres confirmados")
    series, = data["chart"]["result"]
    meta = series["meta"]
    if meta.get("dataGranularity") != "5m" or (
            symbol in FUTURES and meta.get("instrumentType") != "FUTURE"):
        raise ValueError("Granularidad o tipo incoherente")
    values, = series["indicators"]["quote"]
    volume, opens = values.get("volume") or [], values.get("open") or []
    use_volume = (symbol not in INDICES | CRYPTO and len(volume) == len(series["timestamp"]))
    bars = {}
    for i, (stamp, close) in enumerate(confirmed):
        if stamp % STEP or not numeric(close) or close <= 0:
            continue
        v = volume[i] if use_volume else None
        op = opens[i] if len(opens) == len(series["timestamp"]) else None
        bars[stamp] = (close, v if numeric(v) and v >= 0 else None,
                       op if numeric(op) and op > 0 else None)
    if not bars:
        raise ValueError("Sin barras válidas")
    return Series(contract, now, bars, max(bars) + STEP)


def collect(now, loader=fetch, resolver=resolve, clock=lambda: datetime.now(UTC)):
    def one(symbol):
        if not session(symbol, now):
            return None, "fuera_de_horario"
        try:
            contract = resolver(symbol, now)
        except Exception:
            return None, "contrato_no_verificado"
        try:
            data = loader(contract, since=now - timedelta(days=DAYS))
            return parse(data, symbol, contract, clock()), None
        except Exception as error:
            reason = "fuente_no_disponible" if isinstance(error, OSError) else "serie_invalida"
            return None, reason

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = dict(zip(RULES, pool.map(one, RULES)))
    return ({k: s for k, (s, _) in results.items() if s},
            {k: reason for k, (_, reason) in results.items() if reason})


def window(series, symbol, end, minutes):
    """Cierre a cierre. En la primera ventana de sesión usar la apertura."""
    start = end - minutes * 60
    day = session(symbol, instant(start))
    if day is None or (symbol not in CRYPTO and day != session(symbol, instant(end - 1))):
        return None
    try:
        bars = [series.bars[stamp] for stamp in range(start, end, STEP)]
        if symbol not in CRYPTO and day != session(symbol, instant(start - STEP)):
            first = bars[0][2]
        else:
            first = series.bars[start - STEP][0]
    except KeyError:
        return None
    if not first:
        return None
    last = bars[-1][0]
    delta = (last - first) * 100 if symbol == "^TNX" else (last / first - 1) * 100
    if not isfinite(delta):
        return None
    vol = sum(b[1] for b in bars) if all(b[1] is not None for b in bars) else None
    return delta, vol


def sample(series, symbol, end, minutes):
    zone = UTC if symbol in CRYPTO else NY
    point = instant(end).astimezone(zone)
    history = {}
    for days in range(1, DAYS + 1):
        previous = int((point - timedelta(days=days)).timestamp())
        pair = window(series, symbol, previous, minutes)
        if pair:
            history[previous] = pair
    return history


def score(value, past):
    center = median(past)
    scale = 1.4826 * median(abs(x - center) for x in past)
    return center, (value - center) / scale if scale else None


def rnd(value):
    return round(value, 5) if value is not None else None


def describe(series, symbol, end, minutes):
    current = window(series, symbol, end, minutes)
    if current is None:
        return None
    change, volume = current
    past = sample(series, symbol, end, minutes)
    history = list(past.values())[:N]
    obs = dict(fin_utc=instant(end).isoformat(), min=minutes, cambio=rnd(change),
               unidad="pb" if symbol == "^TNX" else "%", n=len(history))
    if len(history) == N:
        center, z = score(change, [x[0] for x in history])
        volumes = [v for _, v in history if v is not None and v > 0]
        # Un vencimiento que acaba de ganar liquidez puede inflar el múltiplo.
        base = max(median(volumes), median(volumes[:5])) if len(volumes) == N else None
        multiple = volume / base if base and volume is not None else None
        obs.update(mediana=rnd(center), z=rnd(z), volumen_x=rnd(multiple), n_vol=len(volumes))
    return obs, past


def evaluate(symbol, obs, history, peer):
    """Contrastar en el mismo instante, sin buscar un desfase que maximice el ajuste."""
    floor, ref, sign = RULES[symbol]
    threshold = floor * sqrt(obs["min"] / 15)
    change, z = obs["cambio"], obs["z"] or 0
    unusual = abs(change) >= threshold and abs(z) >= 3 and change * z > 0
    relative, corroboration = False, False
    if peer:
        other, past = peer
        z_peer = other.get("z") or 0
        corroboration = (change * other["cambio"] * sign > 0 and abs(z_peer) >= 2
                         and other["cambio"] * z_peer > 0
                         and abs(other["cambio"]) >= RULES[ref][0] * sqrt(obs["min"] / 15) / 2)
        obs.update(referencia=ref, cambio_ref=other["cambio"], z_ref=other["z"])
        common = [k for k in history if k in past][:N]
        if len(common) == N and sign == 1 and symbol != "^TNX":
            spread = change - other["cambio"]
            _, z_spread = score(spread, [history[k][0] - past[k][0] for k in common])
            obs.update(diferencial_pp=rnd(spread), z_dif=rnd(z_spread))
            relative = (abs(spread) >= threshold and abs(z_spread or 0) >= 3
                        and change * spread > 0 and change * (z_spread or 0) > 0
                        and abs(change) >= threshold / 2)
    if not (unusual or relative):
        return False
    high_vol = (obs["volumen_x"] or 0) >= 3
    obs.update(direccion="sube" if change > 0 else "baja", atipico=unusual,
               divergencia=relative, volumen_alto=high_vol, otro_activo=corroboration,
               evidencia="corroborada" if corroboration and high_vol else
               "solo_precios" if corroboration else "precio_y_volumen" if high_vol else "aislada")
    return True


def scan(series, errors, cutoff):
    """Una captura observa el tramo reciente sin atribuirse detecciones previas."""
    if cutoff.utcoffset() is None:
        raise ValueError("Falta zona de captura")
    cutoff = cutoff.astimezone(UTC)
    rows, ready, candidates = {}, {}, []
    coverage = {sym: {"estado": error} for sym, error in errors.items()}
    for sym, data in series.items():
        check_contract(sym, data.contract, cutoff)
        latest = data.last
        age = int(cutoff.timestamp() - latest)
        observation = dict(contrato=data.contract, captura_utc=data.fetched.isoformat(),
                           fin_utc=instant(latest).isoformat(), retraso_s=age)
        coverage[sym] = observation
        if data.fetched > cutoff or latest > data.fetched.timestamp():
            raise ValueError("El corte debe ser posterior a las barras y la captura")
        if not session(sym, cutoff):
            observation["estado"] = "fuera_de_horario"
            continue
        if age > 1800:
            observation["estado"] = "atrasado"
            continue
        here = []
        # Revisar cierres intermedios entre dos lecturas del piloto de 15 minutos.
        for end in range(latest, latest - 3 * STEP, -STEP):
            if cutoff.timestamp() - end > 1800:
                break
            for minutes in WINDOWS:
                pair = describe(data, sym, end, minutes)
                if pair:
                    rows[sym, end, minutes] = pair
                    obs = pair[0]
                    if end == latest:
                        here.append(obs)
                    if obs["n"] == N:
                        ready[sym, end, minutes] = pair
        count = sum(x.get("z") is not None for x in here)
        observation.update(estado="completa" if count == 4 else "parcial" if count else
                           "muestra_insuficiente" if here else "hueco", ventanas=count,
                           n_min=min((x["n"] for x in here), default=0),
                           con_volumen=sum(x.get("volumen_x") is not None for x in here))
    for (sym, end, minutes), (obs, past) in ready.items():
        ref = RULES[sym][1]
        if evaluate(sym, obs, past, ready.get((ref, end, minutes))):
            contract = series[sym].contract
            candidates.append(dict(obs, simbolo=sym, contrato=contract,
                                   contrato_ref=series[ref].contract if "referencia" in obs else None,
                                   retraso_s=int(cutoff.timestamp() - end),
                                   id=f"{contract}/{end}/{minutes}"))
    return dict(version=1, corte_utc=cutoff.isoformat(), fuente="Yahoo Finance 5m",
                cobertura=coverage, candidatas=candidates,
                lecturas={s: [rows[s, d.last, w][0] for w in WINDOWS if (s, d.last, w) in rows]
                          for s, d in series.items()})
