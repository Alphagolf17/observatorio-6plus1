"""Registro local voluntario de observaciones técnicas. No produce avisos."""
from contextlib import closing
from datetime import datetime, date, time, timedelta, timezone
import json
from pathlib import Path
import sqlite3

from calendario_radar import NY, last_closed_day, session_end
from registro_senales import parse_time

FILE = "observatorio_empresas_v1.sqlite3"
ORIGINAL_PATTERN = "ROTACION-IA-001"
STATES = {"vigilancia", "preparación", "extendida", "invalidada"}


def next_open(stamp):
    """Primera apertura ordinaria de Nueva York estrictamente posterior al registro."""
    day = stamp.astimezone(NY).date()
    for _ in range(10):
        opening = datetime.combine(day, time(9,30), NY).astimezone(timezone.utc)
        if session_end("SPY",day) and opening > stamp:
            return opening.isoformat()
        day += timedelta(days=1)
    return None


def record(snapshot, directory, clock=lambda:datetime.now(timezone.utc)):
    from radar_empresas import GROUPS, URL

    day = date.fromisoformat(snapshot["reference"])
    closed = session_end("SPY",day)
    group = snapshot["group"]
    version = snapshot.get("pattern_version", ORIGINAL_PATTERN)
    universe = GROUPS[group]
    start, finish = (parse_time(snapshot[k]) for k in ("requested_utc","completed_utc"))
    if (closed is None or not closed <= start <= finish or snapshot["latest"] is not True
            or snapshot["currency"] != "USD" or snapshot["source"] != URL
            or snapshot["calendar"] != NY.key or parse_time(snapshot["session_end"]) != closed
            or set(snapshot["rows"]) != set(universe)):
        raise ValueError("Solo se admite el último cierre completo del piloto")
    directory = Path(directory).expanduser().resolve()
    if directory.is_relative_to(Path(__file__).resolve().parent):
        raise ValueError("Usar un directorio fuera del proyecto")
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    path = directory/FILE
    if path.is_symlink():
        raise ValueError("No seguir enlaces en el registro")
    stats = dict(initial=0, unchanged=0, repeated=0, missing=0, revisions=[], changes=[], new_version=[])
    with closing(sqlite3.connect(path,timeout=4)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS observation (
            symbol TEXT NOT NULL, session_day TEXT NOT NULL, recorded_at TEXT NOT NULL,
            capture TEXT NOT NULL, next_open TEXT, state TEXT NOT NULL, previous TEXT,
            changed INTEGER NOT NULL, pilot TEXT NOT NULL, observation_json TEXT NOT NULL,
            PRIMARY KEY(symbol,session_day))""")
        stamp = clock()
        if stamp.utcoffset() is None or stamp < finish or last_closed_day("GLD",stamp) != day:
            raise ValueError("El corte ha cambiado o el reloj no es válido")
        opening = next_open(stamp)
        registered = stamp.astimezone(timezone.utc).isoformat()
        for symbol,row in snapshot["rows"].items():
            state = row["state"]
            if state == "descartada" and row.get("reason"):
                stats["missing"] += 1
                continue
            if state not in STATES or row["sector"] != universe[symbol]:
                raise ValueError("Estado o comparador inesperado")
            previous = db.execute("""SELECT session_day, state, recorded_at, observation_json
                FROM observation WHERE symbol=? ORDER BY session_day DESC LIMIT 1""",(symbol,)).fetchone()
            payload = {key:row.get(key) for key in ("pattern","level","invalidation","max_price",
                       "event","target","sector","adjusted","raw_close","relative_volume")}
            payload["pattern_version"] = version
            raw = json.dumps(payload,ensure_ascii=False,allow_nan=False,sort_keys=True)
            new_version = False
            if previous:
                prior_day, old, when, details = previous
                if prior_day > str(day) or parse_time(when) > stamp:
                    raise ValueError("No se admiten retrocesos de fecha")
                prior = json.loads(details)
                # El registro original no guardaba la versión de la pauta.
                new_version = prior.setdefault("pattern_version", ORIGINAL_PATTERN) != version
                if new_version:
                    stats["new_version"].append(symbol)
                if prior_day == str(day):
                    stats["repeated"] += 1
                    if not new_version and (old != state or prior != payload):
                        stats["revisions"].append(symbol)
                    continue
            else:
                old = None
            changed = old is not None and not new_version and old != state
            if changed:
                stats["changes"].append({"symbol":symbol, "from":old, "to":state, "since":prior_day})
            elif not new_version:
                stats["initial" if old is None else "unchanged"] += 1
            db.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (symbol,str(day),registered,finish.isoformat(),opening,state,old,int(changed),group,raw))
    return dict(stats, reference=str(day), recorded_at=registered, next_open=opening)


def markdown(stats):
    lines = ["", "## Registro técnico local", "",
             f"Primeras observaciones {stats['initial']} · estados estables {stats['unchanged']} · "
             f"ya registradas {stats['repeated']} · sin lectura {stats['missing']} · cambios {len(stats['changes'])}."]
    lines += [f"- {r['symbol']} · {r['from']} → {r['to']} frente a {r['since']}." for r in stats["changes"]]
    if stats["revisions"]:
        lines.append("Revisiones sin sobrescribir · " + ", ".join(stats["revisions"]) + ".")
    if stats["new_version"]:
        lines.append("Nueva versión de la pauta, sin comparar estados · " + ", ".join(stats["new_version"]) + ".")
    return lines + ["Registro de investigación. No genera avisos ni órdenes."]
