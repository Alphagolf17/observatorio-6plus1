"""Limita la recuperación tras una reparación al último cierre todavía pendiente."""
from datetime import datetime
import json
import os
from pathlib import Path
import re

from calendario_radar import session_end
from preparar_publicacion import expected_session
from validar_zip import day, need


def check_recovery(root, event, cutoff):
    head = event["head_commit"]
    need(event["ref"] == "refs/heads/main" and head["id"] == event["after"],
         "La reparación debe ser la versión integrada en main")
    match = re.match(r"^\[recuperar-radar (\d{4}-\d{2}-\d{2})\](?:\s|$)", head["message"])
    need(match is not None, "Falta la solicitud de recuperación fechada")
    session = expected_session(cutoff)
    need(match[1] == session, f"Solo se puede recuperar el último cierre NY, {session}")
    need(session_end("BTC-USD", day(session)) <= cutoff, "La sesión BTC aún está abierta")
    for folder, prefix in (("historico_multiactivo", "clasificacion"), ("registro_senales", "senal")):
        archive = root / folder
        need(archive.is_dir(), f"Falta el archivo de {folder}")
        need(not any(p.stem[-10:] >= session for p in archive.glob(f"{prefix}_????-??-??.json")),
             f"Ya hay un registro de {session} o posterior en {folder}")
    return session


if __name__ == "__main__":
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    session = check_recovery(Path.cwd(), event, datetime.fromisoformat(os.environ["CORTE_UTC"]))
    print(f"Recuperación solicitada para el cierre pendiente {session}")
