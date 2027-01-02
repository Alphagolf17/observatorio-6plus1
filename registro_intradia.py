"""Registro prospectivo en sombra. No usa cartera privada, secretos ni mensajería."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path

from contexto_intradia import screen
from radar_intradia import CRYPTO, UTC, STEP, RULES, collect, scan, instant, session

LEVELS = {"aislada": 0, "precio_y_volumen": 1, "solo_precios": 2, "corroborada": 3}


def utc(value):
    point = datetime.fromisoformat(value)
    if point.utcoffset() != timedelta(0):
        raise ValueError("Se requiere UTC explícito")
    return point


def group(previous, candidates, detected):
    """Agrupar ventanas solapadas del mismo contrato y sentido. La primera queda fija."""
    episodes = [dict(e) for e in previous if
                detected - utc(e["primera_utc"]) <= timedelta(minutes=150)]
    ordered = sorted(candidates, key=lambda x: (x["fin_utc"], LEVELS[x["evidencia"]], x["min"]),
                     reverse=True)
    for row in ordered:
        end = utc(row["fin_utc"])
        existing = next((e for e in reversed(episodes)
                         if e["inicial"]["contrato"] == row["contrato"]
                         and e["inicial"]["direccion"] == row["direccion"]
                         and abs(end - utc(e["ultimo_fin_utc"])) <= timedelta(minutes=30)
                         and detected - utc(e["primera_utc"]) <= timedelta(hours=2)), None)
        if existing is None:
            existing = dict(id=row["id"], inicial=row, primera_utc=detected.isoformat(),
                            ultimo_fin_utc=row["fin_utc"], mejor=row, aviso_utc=None,
                            corroborada_utc=None)
            episodes.append(existing)
        if LEVELS[row["evidencia"]] > LEVELS[existing["mejor"]["evidencia"]]:
            existing.update(mejor=row, mejora_utc=detected.isoformat())
        if row["otro_activo"] and not existing["corroborada_utc"]:
            existing["corroborada_utc"] = detected.isoformat()
        existing["ultimo_fin_utc"] = max(existing["ultimo_fin_utc"], row["fin_utc"])
    return episodes


def trajectory(series, symbol, contract, start):
    """Primera apertura de barra estrictamente posterior a detectar y 12 cierres."""
    data = series.get(symbol)
    if not data or data.contract != contract or data.last < start + 3600:
        return None
    if not session(symbol, instant(start)) or (
        symbol not in CRYPTO and session(symbol, instant(start)) != session(symbol, instant(start + 3599))
    ):
        return None
    try:
        price = data.bars[start][2]
        closes = [data.bars[t][0] for t in range(start, start + 3600, STEP)]
    except KeyError:
        return None
    if not price:
        return None
    if symbol == "^TNX":
        return [(p - price) * 100 for p in closes]
    return [(p / price - 1) * 100 for p in closes]


def follow(ep, series, now):
    first = utc(ep["primera_utc"])
    start = (int(first.timestamp()) // STEP + 1) * STEP
    if "posterior" in ep or now < instant(start + 3600):
        return
    row = ep["inicial"]
    symbol = row["simbolo"]
    move = trajectory(series, symbol, row["contrato"], start)
    if not move:
        if now >= instant(start + 5400):
            ep["posterior"] = {"estado": "sin_tramo_comparable"}
        return
    sign = 1 if row["direccion"] == "sube" else -1
    line = [0.] + [sign * x for x in move]
    drawdown = min(x - max(line[:i + 1]) for i, x in enumerate(line))
    ref = RULES[symbol][1]
    benchmark = trajectory(series, ref, row.get("contrato_ref"), start)
    ep["posterior"] = dict(estado="descriptivo", inicio_utc=instant(start).isoformat(),
                            minutos=60, unidad=row["unidad"], cambio=round(move[-1], 5),
                            a_favor=round(line[-1], 5), retroceso=round(drawdown, 5),
                            referencia=ref if benchmark else None,
                            cambio_ref=round(benchmark[-1], 5) if benchmark else None)


def advance(previous, reading, series, detected, lookup=screen):
    if previous.get("version") != 1 or detected < utc(reading["corte_utc"]):
        raise ValueError("Versión u hora no válida")
    if previous.get("deteccion_utc") and utc(previous["deteccion_utc"]) >= detected:
        raise ValueError("La detección debe ser posterior al último registro")
    episodes = group(previous["episodios"], reading["candidatas"], detected)
    # Primero se congela la detección. El contexto nunca retrocede el reloj del radar.
    due = [e for e in episodes if "contexto" not in e or (
        not e.get("revisado") and detected - utc(e["primera_utc"]) >= timedelta(hours=2))]
    context = lookup(due, detected) if due else {}
    for ep in episodes:
        if ep["id"] in context:
            field = "contexto" if "contexto" not in ep else "revisado"
            ep[field] = dict(context[ep["id"]], corte_utc=detected.isoformat())
        follow(ep, series, detected)
    return dict(version=1, modo="sombra", fuente=reading["fuente"], corte_utc=reading["corte_utc"],
                deteccion_utc=detected.isoformat(), cobertura=reading["cobertura"], episodios=episodes)


def encode(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"


def store(folder, previous, reading, state):
    """Añadir capturas incluidas las fallidas. El resumen puede reconstruirse en Git."""
    folder.mkdir(exist_ok=True, parents=True)
    old = {x["id"]: x for x in previous["episodios"]}
    changed = [e for e in state["episodios"] if e != old.get(e["id"])]
    record = {k: v for k, v in state.items() if k != "episodios"}
    record.update(candidatas=reading["candidatas"], cambios=changed)
    day = utc(state["deteccion_utc"]).date()
    # La rama de estado contiene diagnósticos derivados. No guardar precios ni titulares.
    line = encode(record)
    last = folder / "ultimo.json"
    temp = folder / "ultimo.tmp"
    temp.write_text(encode(state), encoding="utf-8")
    with (folder / f"{day}.jsonl").open("a", encoding="utf-8") as log:
        log.write(line)
    temp.replace(last)


def summary(state, reading):
    cov = state["cobertura"]
    active = [s for s, d in cov.items() if d["estado"] != "fuera_de_horario"]
    complete = [s for s in active if cov[s]["estado"] == "completa"]
    print("Radar intradía en sombra ·", state["deteccion_utc"])
    print(f"Cuatro ventanas con 20 sesiones comparables: {len(complete)}/{len(active)} "
          f"en horario. Fuera de horario: {len(cov)-len(active)}.")
    print("Candidatas (incluye ventanas solapadas):", len(reading["candidatas"]))
    print("Episodios recientes:", len(state["episodios"]), "· sin envío automático.")
    for sym in active:
        data = cov[sym]
        print(sym, data.get("contrato", ""), data["estado"], data.get("fin_utc", "—"),
              "ventanas con volumen:", data.get("con_volumen", "—"))
    if not complete:
        print("Cobertura insuficiente para valorar la ausencia de anomalías.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registro", type=Path, help="Directorio del piloto, fuera del ZIP")
    args = parser.parse_args()
    prior = {"version": 1, "episodios": []}
    if args.registro and (args.registro / "ultimo.json").exists():
        prior = json.loads((args.registro / "ultimo.json").read_text(encoding="utf-8"))
    series, errors = collect(datetime.now(UTC))
    reading = scan(series, errors, datetime.now(UTC))
    state = advance(prior, reading, series, datetime.now(UTC))
    state["fin_consulta_utc"] = datetime.now(UTC).isoformat()
    if args.registro:
        store(args.registro, prior, reading, state)
    summary(state, reading)


if __name__ == "__main__":
    main()
