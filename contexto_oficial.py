"""Síntesis de consultas oficiales para el informe. Sin claves, históricos ni órdenes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo


COMMANDS = {
    "Tesoro de EE. UU.": ("tga_diario.py", "--latest"),
    "Eurosistema": ("bce_balance_semanal.py",),
    "Banco de Japón": ("boj_balance.py",),
    "Banco Popular de China": ("pboc_balance.py",),
    "Agenda": ("agenda_macro.py", "--dias", "7"),
}
MADRID = ZoneInfo("Europe/Madrid")


def capture(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("Captura sin zona horaria")
    return stamp.astimezone(MADRID).strftime("%d/%m/%Y %H:%M")


def direction(delta):
    if delta is None:
        return "sin comparación"
    number = Decimal(str(delta))
    if not number.is_finite():
        raise ValueError("Cambio no finito")
    return "aumenta" if number > 0 else "disminuye" if number < 0 else "sin cambio"


def balance(label, data):
    if label == "Tesoro de EE. UU.":
        rows = data["observations"]
        delta = rows[-1]["balance"] - rows[-2]["balance"] if len(rows) > 1 else None
        period, basis = rows[-1]["statement_date"], "saldo TGA en USD, frente al parte anterior"
        stamp = data["retrieved_at"]
    elif label == "Eurosistema":
        period, delta = data["latest"]["iso_week"], data["weekly_change"]
        basis, stamp = "activos en EUR, semanal", data["retrieved_at"]
    elif label == "Banco de Japón":
        period, delta = data["latest"]["statement_date"], data["change_since_previous_statement"]
        basis, stamp = "activos en JPY, frente al parte anterior", data["latest"]["retrieved_at"]
    else:
        period, delta = data["periodo"], data["variacion_mes_anterior"]
        basis, stamp = "activos en CNY, mensual", data["capturado_utc"]
    if not re.fullmatch(r"[0-9W-]{7,10}", period):
        raise ValueError("Periodo no reconocido")
    return f"| {label} | {period} | {direction(delta)} | {basis} | {capture(stamp)} |"


def agenda(data):
    names = {"bls": "BLS", "bea": "BEA", "fed_g17": "Fed G.17", "bce": "BCE",
             "census_ventas": "Census"}
    ok = [key for key, row in data["fuentes"].items() if row["estado"] == "consultada"]
    missing = []
    for key, name in names.items():
        if key in ok:
            continue
        reason = data["fuentes"].get(key, {}).get("motivo", "")
        http = re.search(r"HTTP Error ([45][0-9]{2})", reason)
        missing.append(f"{name} (HTTP {http[1]})" if http else name)
    lines = [f"Consulta desde el {capture(data['desde_utc'])} (Madrid). "
             f"Fuentes consultadas {len(ok)}/{len(names)}."]
    if missing:
        lines.append("Sin verificar · " + ", ".join(missing) + ".")
    lines.append("")
    for event in data["eventos"][:8]:
        # Los textos de los calendarios son datos externos, sin Markdown ni menciones.
        title = re.sub(r"[^\w .,À-ÿ()/%+–-]", " ", event["publicacion"])
        title = " ".join(title.split())[:130]
        when = capture(event["hora_programada_utc"])
        lines.append(f"- {when} · {names[event['origen']]} · {title}")
    if not data["eventos"]:
        lines.append("Sin eventos verificados en la ventana consultada.")
    return lines


def fetch(label):
    script, *args = COMMANDS[label]
    job = subprocess.run([sys.executable, str(Path(__file__).with_name(script)), *args],
                         check=True, capture_output=True, timeout=30)
    return json.loads(job.stdout)


def context(loader=fetch):
    """Cada consulta tiene un presupuesto propio y solo aporta información descriptiva."""
    def read(label):
        try:
            data = loader(label)
            return agenda(data) if label == "Agenda" else balance(label, data)
        except Exception as error:
            print(f"Consulta opcional no disponible en {label} ({type(error).__name__})", file=sys.stderr)
            if label == "Agenda":
                return ["Sin agenda verificada."]
            return f"| {label} | — | sin verificar | — | — |"

    with ThreadPoolExecutor(max_workers=len(COMMANDS)) as executor:
        *balances, events = executor.map(read, COMMANDS)
    return [
        "## Consultas oficiales posteriores al cierre", "",
        "| Fuente | Observación | Cambio | Referencia | Captura en Madrid |",
        "|---|---|---|---|---|", *balances, "",
        "Cada fila usa su propia moneda y frecuencia. No se suman los balances. "
        "La captura no acredita disponibilidad en la fecha del cierre.", "",
        "## Próximos eventos previstos en siete días", "",
        *events, "",
        "Hasta ocho eventos por orden de hora en Madrid. Las fechas pueden cambiar. "
        "La consulta no garantiza cobertura completa ni confirma la publicación.",
    ]
