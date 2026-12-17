"""Cuenta cierres programados consecutivos ya validados por seleccionar_zip."""
import argparse
import json
import re
import subprocess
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


DATA_OUTPUT = re.compile(
    rb"(?:historico/(?:market|fred)_[A-Za-z0-9_]+[.]csv"
    rb"|historico/fred_vintages/fred_[A-Za-z0-9_]+[.]csv"
    rb"|historico_inicial/market_[A-Za-z0-9_]+_adjusted[.]csv"
    rb"|historico_multiactivo/(?:parciales/)?clasificacion_[0-9a-f_-]+[.]json"
    rb"|registro_senales/(?:resultados(?:_v2)?|senal_[0-9-]+)[.]json)"
)


def reviewed_code(repo, reviewed_sha, run_sha):
    """Solo acepta el commit revisado o descendientes con diferencias de datos."""
    if not all(isinstance(s, str) and re.fullmatch(r"[a-f0-9]{40}", s)
               for s in (reviewed_sha, run_sha)):
        return False

    def git(*args):
        return subprocess.run(("git", "--no-replace-objects", "-C", str(repo), *args),
                              capture_output=True, timeout=15)

    if git("merge-base", "--is-ancestor", reviewed_sha, run_sha).returncode:
        return False
    diff = git("diff", "--no-ext-diff", "--no-renames", "--raw", "-z",
               reviewed_sha, run_sha, "--")
    if diff.returncode != 0:
        return False
    entries = diff.stdout.rstrip(b"\0").split(b"\0") if diff.stdout else []
    if len(entries) % 2:
        return False
    for meta, path in zip(entries[::2], entries[1::2]):
        if not DATA_OUTPUT.fullmatch(path):
            return False
        fields = meta.split()
        if (len(fields) != 5 or fields[0] not in (b":000000", b":100644")
                or fields[1] != b"100644" or fields[4] not in (b"A", b"M")):
            return False  # No confundir borrados, enlaces o cambios de modo con actualización de datos.
    return True


def summarize(records, baseline_id, code_matches=None):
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
        if code_matches is not None and not code_matches(r.get("head_sha")):
            need(rid != baseline_id, "La versión del run inicial no coincide o no es verificable")
            anchor = last = None
            confirmations.clear()
            audit.append({"run_id": rid, "state": "version_not_verified"})
            break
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
    parser.add_argument("--version-verificada", help="SHA del código revisado; sin ella solo se auditan ZIP")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Git local con commits de los runs")
    opts = parser.parse_args()
    try:
        rows = json.loads(opts.registro.read_text())
        code_matches = None
        if opts.version_verificada:
            code_matches = lambda sha: reviewed_code(opts.repo, opts.version_verificada, sha)
        result = summarize(rows, opts.inicio, code_matches)
        result["scope"] = "reviewed_code_and_zip" if code_matches is not None else "zip_only"
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, KeyError, TypeError, ValueError, subprocess.TimeoutExpired) as err:
        parser.exit(2, f"Estabilidad no verificable: {err}\n")


if __name__ == "__main__":
    main()
