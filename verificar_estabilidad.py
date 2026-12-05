"""Cuenta cierres programados consecutivos ya validados por seleccionar_zip."""
import argparse
import json
import re
from datetime import timedelta
from pathlib import Path

from calendario_radar import FERIADOS, session_end
from preparar_publicacion import expected_session
from seleccionar_zip import REPO, WORKFLOW
from validar_zip import InvalidBundle, day, need, utc


def next_session(previous):
    for delay in range(1, 11):
        candidate = day(previous) + timedelta(days=delay)
        need(candidate.year in FERIADOS, "Calendario no verificado")
        if session_end("SPY", candidate):
            return candidate.isoformat()
    raise InvalidBundle("No se pudo determinar la siguiente sesión")


def production(run):
    return (run.get("head_branch") == "main" and run.get("path") == WORKFLOW
            and run.get("repository", {}).get("full_name") == REPO)


def qualified(run, result, expected):
    return (run.get("status") == "completed" and run.get("conclusion") == "success"
            and result.get("status") == "verified_candidate"
            and result.get("event") == run["event"]
            and result.get("run_id") == run["id"] and result.get("session") == expected
            and isinstance(result.get("artifact_id"), int)
            and re.fullmatch(r"[a-f0-9]{64}", result.get("sha256") or ""))


def summarize(records, baseline_id):
    runs = [r for r in records if production(r["run"])]
    runs.sort(key=lambda r: (utc(r["run"]["run_started_at"]), r["run"]["id"]))
    ids = [r["run"]["id"] for r in runs]
    need(len(ids) == len(set(ids)) and baseline_id in ids,
         "Falta el run inicial o hay registros duplicados")
    anchor = None
    last = None
    confirmations = []
    audit = []
    for row in runs[ids.index(baseline_id):]:
        r, result = row["run"], row.get("verification") or {}
        rid = r["id"]
        if rid != baseline_id and r["event"] != "schedule":
            continue
        if r["status"] != "completed":
            need(rid != baseline_id, "El run inicial no está verificado")
            audit.append({"run_id": rid, "state": "pending"})
            break
        session = expected_session(utc(r["run_started_at"]))
        if not qualified(r, result, session):
            need(rid != baseline_id, "El run inicial no está verificado")
            anchor = last = None
            confirmations.clear()
            state = "failed_or_unverified"
        elif not last:
            anchor, last = rid, session
            confirmations.clear()
            state = "anchor"
        elif session == last:
            state = "duplicate_session"
        elif session != next_session(last):
            anchor, last = rid, session
            confirmations.clear()
            state = "gap_new_anchor"
        else:
            confirmations.append(rid)
            last = session
            state = "confirmed"
        audit.append({"run_id": rid, "session": session, "state": state})
    return {"stable": len(confirmations) >= 2,
            "anchor_run_id": anchor, "last_session_in_streak": last,
            "confirmations": confirmations, "audit": audit}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registro", type=Path, help="JSON: lista cronológica de run y verification")
    parser.add_argument("--inicio", type=int, required=True, help="Run inicial aceptado")
    opts = parser.parse_args()
    try:
        rows = json.loads(opts.registro.read_text())
        print(json.dumps(summarize(rows, opts.inicio), ensure_ascii=False))
    except (OSError, KeyError, TypeError, ValueError) as err:
        parser.exit(2, f"Estabilidad no verificable: {err}\n")


if __name__ == "__main__":
    main()
