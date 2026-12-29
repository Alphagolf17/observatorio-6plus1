"""Verifica un artefacto publicado a partir de metadatos de GitHub y un ZIP local."""
import argparse
import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from zipfile import ZipFile

from calendario_radar import last_closed_day, session_end
from pathlib import Path

from preparar_publicacion import expected_session
from registro_senales import EXPECTED, SYMBOLS
from validar_zip import InvalidBundle, need, utc, verify

REPO = "Alphagolf17/observatorio-6plus1"
WORKFLOW = ".github/workflows/observatorio.yml"
NAME = "observatorio-6plus1"
REPORT = "output/informe_diario.md"
SUPPLEMENTS = {
    "preapertura": "## Preapertura y riesgo intradía · aparte del cierre",
    "oficial": "## Consultas oficiales posteriores al cierre",
    "publicaciones": "## Comunicados, subastas y posiciones · información al consultar",
    "liquidez_eeuu": "### Curva de tipos y operaciones en EE. UU.",
    "opciones": "## Opciones del S&P 500 · contexto del cierre",
    "ciberseguridad": "## Riesgo cibernético · consultas complementarias",
}


def eligible(run, artifacts, as_of):
    """Una ejecución fallida no es elegible, aunque sus ZIP tengan el nombre correcto."""
    try:
        need(as_of.utcoffset() is not None, "Hora de revisión sin zona")
        need(run["repository"]["full_name"] == REPO,
             "Repositorio inesperado")
        need(run["path"] == WORKFLOW and run["head_branch"] == "main",
             "Workflow o rama no productivos")
        need(run["status"] == "completed" and run["conclusion"] == "success",
             "La ejecución no terminó correctamente")
        started, finished = utc(run["run_started_at"]), utc(run["updated_at"])
        need(started <= finished <= as_of, "Horas de ejecución inconsistentes")
        candidates = []
        for a in artifacts:
            if a.get("name") != NAME or a.get("expired") is not False:
                continue
            identity = a["workflow_run"]
            if ((identity["id"], identity["head_branch"], identity["head_sha"])
                    != (run["id"], "main", run["head_sha"])):
                continue
            created = utc(a["created_at"])
            if not (started <= created <= finished and as_of < utc(a["expires_at"])):
                continue
            need(re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or ""),
                 "Falta SHA-256 oficial")
            candidates.append(a)
        need(len(candidates) == 1, "No hay un único ZIP vigente de esta ejecución")
        return candidates[0], expected_session(started)
    except InvalidBundle:
        raise
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise InvalidBundle("Metadatos incompletos o incongruentes") from err


def verified(run, artifacts, as_of, path):
    artifact, session = eligible(run, artifacts, as_of)
    need(path.stat().st_size == artifact["size_in_bytes"], "Tamaño no coincide con GitHub")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    need(artifact["digest"] == "sha256:" + digest, "SHA-256 no coincide con GitHub")
    result = verify(path, session)
    return {**result, "run_id": run["id"], "artifact_id": artifact["id"],
            "event": run["event"], "sha256": digest}


def check_signal(radar, signal, summary):
    """Comprobar el vínculo entre el radar, la fotografía congelada y el resumen."""
    rows = signal.get("signals")
    need(signal.get("evaluation_version") == 2 and signal.get("schema_version") == 2
         and isinstance(rows, list) and len(rows) == EXPECTED
         and all(isinstance(s, dict) and isinstance(s.get("signal"), str) and s["signal"].strip()
                 and type(s.get("risk")) is bool for s in rows)
         and len({s["signal"] for s in rows}) == EXPECTED
         and rows == radar.get("signals"), "Las seis señales registradas no coinciden con el radar")
    need(signal.get("market_data") == {s: radar["market_data"][s] for s in SYMBOLS},
         "Las referencias del registro no coinciden con el radar")
    assessment = signal.get("risk_assessment")
    active = sum(row["risk"] for row in rows)
    need(isinstance(assessment, dict) and assessment == radar.get("risk_assessment")
         and assessment.get("expected_signals") == assessment.get("available_signals") == EXPECTED
         and assessment.get("active_signals") == active
         and assessment.get("risk_score_0_100") == summary.get("risk_score") == round(100 * active / EXPECTED)
         and assessment.get("traffic_light") == summary.get("traffic_light") in ("verde", "amarillo", "rojo"),
         "Semáforo o cobertura contradictorios")
    return {"count": EXPECTED, "active": active, "traffic_light": assessment["traffic_light"]}


def report_evidence(z, session, signals, assets):
    """El informe es opcional. Sus encabezados no certifican datos de proveedores."""
    if REPORT not in z.namelist():
        return {"status": "missing"}
    try:
        lines = z.read(REPORT).decode("utf-8-sig").strip().splitlines()
    except UnicodeDecodeError:
        return {"status": "unreadable"}
    if not lines:
        return {"status": "empty"}
    if lines[0] != f"# Observatorio 6+1 · Cierre de Nueva York del {session}":
        return {"status": "wrong_header"}
    expected = (f"Semáforo **{signals['traffic_light']}** · {signals['active']}/{signals['count']} "
                f"señales adversas · {assets}/{assets} referencias.")
    if [line for line in lines if line.startswith("Semáforo ")] != [expected]:
        return {"status": "inconsistent_summary"}
    core = ("## Fortaleza frente a SPY", "## Riesgo y liquidez observados", "## Seguimiento de señales")
    return {"status": "header_matches" if all(h in lines for h in core) else "missing_core_headings",
            "supplement_headings": {k: title in lines for k, title in SUPPLEMENTS.items()}}


def scheduled(record, path, as_of):
    """Prueba de puntualidad de una publicación programada, sin aceptar recuperaciones."""
    run, artifacts = record["run"], record["artifacts"]
    need(run["event"] == "schedule" and run["run_attempt"] == 1,
         "Se exige el primer intento de una ejecución programada")
    item, session = eligible(run, artifacts, as_of)
    check = verified(run, artifacts, as_of, path)
    with ZipFile(path) as z:
        multi = json.loads(z.read("output/radar_multiactivo.json"))
        summary = json.loads(z.read("output/registro_senales_resumen.json"))
        signal = json.loads(z.read(f"registro_senales/senal_{session}.json"))
        radar = json.loads(z.read("output/radar_6plus1.json"))
        signals = check_signal(radar, signal, summary)
        report = report_evidence(z, session, signals, check["covered_assets"])
    need(summary["new_snapshot_created"] is True and summary["evaluation_version"] == 2,
         "Falta una nueva señal v2")
    start = utc(run["run_started_at"])
    close = session_end("SPY", date.fromisoformat(session))
    captured, registered = utc(radar["generated_at_utc"]), utc(signal["recorded_at_utc"])
    generated, uploaded, end = utc(multi["generated_at_utc"]), utc(item["created_at"]), utc(run["updated_at"])
    # GitHub expresa los metadatos de artefactos en segundos enteros.
    need(utc(signal["radar_generated_at_utc"]) == captured and
         close <= start <= captured <= registered <= generated < uploaded + timedelta(seconds=1),
         "Cronología de la captura incoherente")
    return {**check, "status": "scheduled_verified", "signals": signals, "report": report,
            "run_number": run["run_number"], "run_url": f"https://github.com/{REPO}/actions/runs/{run['id']}",
            "started": start.isoformat(), "radar": captured.isoformat(), "registered": registered.isoformat(),
            "multi": generated.isoformat(), "uploaded": uploaded.isoformat(), "finished": end.isoformat(),
            "minutes_to_upload": round((uploaded-close).total_seconds()/60, 1),
            "minutes_after_close": round((end-close).total_seconds()/60, 1),
            "has_report": report["status"] != "missing", "report_header_ok": report["status"] == "header_matches"}


def consecutive(first, second):
    old = date.fromisoformat(first["session"])
    new = date.fromisoformat(second["session"])
    close = session_end("SPY", new)
    need(close and last_closed_day("SPY", close - timedelta(seconds=1)) == old,
         "Las sesiones son repetidas o no son contiguas")
    need(first["run_number"] + 1 == second["run_number"] and first["run_id"] != second["run_id"]
         and first["artifact_id"] != second["artifact_id"] and utc(first["finished"]) <= utc(second["started"]),
         "No se puede acreditar la continuidad de las ejecuciones")
    return {"status": "consecutive_verified", "publications": [first, second]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadatos", type=Path, help="JSON con run y artifacts obtenidos de GitHub")
    parser.add_argument("--zip", type=Path, help="ZIP descargado. Sin ZIP solo selecciona un candidato")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--programada", action="store_true", help="acreditar una publicación programada con su ZIP")
    mode.add_argument("--anterior", nargs=2, type=Path, metavar=("META", "ZIP"),
                      help="exigir dos ejecuciones programadas y sesiones consecutivas con ZIP íntegros")
    parser.add_argument("--revisado-en", default=datetime.now(timezone.utc).isoformat())
    args = parser.parse_args()
    try:
        record = json.loads(args.metadatos.read_text())
        as_of = utc(args.revisado_en)
        if args.programada:
            need(args.zip, "Se necesita el ZIP de la ejecución programada")
            result = scheduled(record, args.zip, as_of)
        elif args.anterior:
            need(args.zip, "Se necesitan los dos ZIP")
            earlier, archive = args.anterior
            result = consecutive(scheduled(json.loads(earlier.read_text()), archive, as_of),
                                 scheduled(record, args.zip, as_of))
        elif args.zip:
            result = verified(record["run"], record["artifacts"], as_of, args.zip)
        else:
            artifact, session = eligible(record["run"], record["artifacts"], as_of)
            result = {"status": "needs_download_and_validation", "run_id": record["run"]["id"],
                      "artifact_id": artifact["id"], "expected_session": session}
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, KeyError, InvalidBundle, ValueError) as err:
        parser.exit(2, f"ZIP NO ELEGIBLE: {err}\n")


if __name__ == "__main__":
    main()
