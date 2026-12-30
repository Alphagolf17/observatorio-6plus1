"""Entrega a un único chat de un artefacto ya publicado por el flujo de main."""
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import subprocess
from datetime import datetime, time, timedelta, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from calendario_radar import NY, session_end
from parte_diario import PARTE, objetivo
from preparar_publicacion import expected_session, publica
from prueba_telegram import MAXIMO, SinEnvio, enviar
from seleccionar_zip import NAME, REPO, WORKFLOW
from validar_zip import day, members, need, unique_keys, utc

RAMA = "estado-telebro"
FICHERO = "contents/entregas.json"
UTC = timezone.utc


def ahora():
    return datetime.now(UTC)


def api(ruta, datos=None):
    cmd = ["gh", "api", f"repos/{REPO}/{ruta}"]
    if datos is not None:
        cmd.extend(["--method", "PUT", "--input", "-"])
    # La CLI de GitHub no recibe credenciales de Telegram ni de supervisión.
    env = {k: os.environ[k] for k in ("PATH", "HOME", "GH_TOKEN")}
    return subprocess.run(cmd, check=True, capture_output=True, timeout=60, env=env,
                          input=json.dumps(datos).encode() if datos is not None else None).stdout


def consultar(ruta):
    return json.loads(api(ruta))


class Registro:
    """La revisión del fichero actúa de reserva atómica. Sin lectura no se envía."""
    def __init__(self):
        fila = consultar(f"{FICHERO}?ref={RAMA}")
        self.sha = fila["sha"]
        self.datos = json.loads(base64.b64decode(fila["content"]), object_pairs_hook=unique_keys)
        need(self.datos["version"] == 1 and isinstance(self.datos["sesiones"], dict),
             "Estado de entrega ilegible")

    def guardar(self, sesion, entrada):
        self.datos["sesiones"][sesion] = entrada
        raw = (json.dumps(self.datos, indent=2, sort_keys=True) + "\n").encode()
        cambio = dict(branch=RAMA, sha=self.sha, message=f"Entrega del cierre {sesion}",
                      content=base64.b64encode(raw).decode("ascii"))
        self.sha = json.loads(api(FICHERO, cambio))["content"]["sha"]


def origen(run, sesion):
    return (run["repository"]["full_name"] == REPO and run["head_repository"]["full_name"] == REPO
            and run["path"] == WORKFLOW and run["head_branch"] == "main"
            and run["event"] in ("schedule", "workflow_dispatch")
            and run["status"] == "completed" and run["conclusion"] == "success"
            and expected_session(utc(run["run_started_at"])) == sesion)


def localizar(run, sesion):
    """Al omitir una captura ya archivada, buscar su ZIP oficial, nunca el de otro día."""
    def lista(r):
        datos = consultar(f"actions/runs/{r['id']}/artifacts?per_page=100")
        need(datos["total_count"] == len(datos["artifacts"]) <= 1, "Selección ambigua")
        return datos["artifacts"]

    items = lista(run)
    if items:
        return run, items[0]
    previas = consultar("actions/workflows/observatorio.yml/runs?branch=main&status=success&per_page=20")
    for anterior in previas["workflow_runs"]:
        if anterior["id"] != run["id"] and origen(anterior, sesion):
            items = lista(anterior)
            if items and items[0]["name"] == NAME:
                return anterior, items[0]
    raise ValueError("No hay publicación oficial recuperable de esa sesión")


def descargar(run, item, sesion, tipo):
    identidad = item["workflow_run"]
    need(origen(run, sesion) and identidad["id"] == run["id"]
         and identidad["head_branch"] == "main" and identidad["head_sha"] == run["head_sha"]
         and item["name"] == (NAME if tipo == "completo" else f"parcial-{sesion}")
         and item["expired"] is False and 0 < item["size_in_bytes"] <= MAXIMO
         and utc(run["run_started_at"]) <= utc(item["created_at"]) <= utc(run["updated_at"])
         and ahora() < utc(item["expires_at"]) and type(item["id"]) is int,
         "Origen o vigencia del ZIP incorrectos")
    raw = api(f"actions/artifacts/{item['id']}/zip")
    need(len(raw) == item["size_in_bytes"] and "sha256:" + hashlib.sha256(raw).hexdigest() == item["digest"],
         "El ZIP no coincide con la publicación de GitHub")
    with ZipFile(BytesIO(raw)) as z:
        nombres = members(z)
        if tipo == "completo":
            ruta = "output/" + PARTE
            need(all(publica(n) for n in nombres) and
                 {ruta, "output/report.json", f"registro_senales/senal_{sesion}.json",
                  f"historico_multiactivo/clasificacion_{sesion}.json"} <= nombres, "Inventario incorrecto")
        else:
            ruta = PARTE
            need(nombres == {ruta}, "Parcial con ficheros adicionales")
        texto = z.read(ruta).decode().split("\n\n", 1)[0]
        need(texto.startswith(f"Observatorio 6+1 · {sesion} · {tipo.upper()}\nSemáforo ")
             and len(texto) <= 930, "Parte de otra sesión o tipo")
    return raw, texto


def vigilar(url, etiqueta):
    if not url:
        print("::warning::Sin HEALTHCHECKS_URL. No hay supervisión externa.")
        return False
    print("Avisando al control externo.")
    need(re.fullmatch(r"https://hc-ping\.com/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", url),
         "URL de control incorrecta")
    conexion = http.client.HTTPSConnection("hc-ping.com", timeout=10)
    try:
        conexion.request("POST", "/" + url.rsplit("/", 1)[1], body=etiqueta.encode("ascii"))
        respuesta = conexion.getresponse()
        need(respuesta.status == 200 and respuesta.read(128).strip() == b"OK", "Control no confirmado")
    finally:
        conexion.close()
    return True


def proxima_apertura(sesion):
    for n in range(1, 11):
        fecha = day(sesion) + timedelta(days=n)
        if session_end("SPY", fecha):
            return datetime.combine(fecha, time(9, 30), NY).astimezone(UTC)
    raise ValueError("No hay calendario para la próxima apertura")


def medir(datos, hasta, instante):
    """Contar sesiones del calendario, incluidos los días sin un solo intento."""
    cursor = day(hasta)
    muestra = []
    while cursor >= day(datos["desde"]) and len(muestra) < 10:
        if session_end("SPY", cursor):
            sesion = cursor.isoformat()
            ficha = datos["sesiones"].get(sesion, {})
            limite = proxima_apertura(sesion)
            recibidas = [k for k in ("parcial", "completo") if ficha.get(k, {}).get("estado") == "confirmado"
                         and utc(ficha[k]["utc"]) < limite]
            if recibidas or instante >= limite:
                muestra.append((bool(recibidas), "completo" in recibidas))
        cursor -= timedelta(days=1)
    return (f"Antes de la apertura · {sum(x for x, _ in muestra)}/{len(muestra)} sesiones con entrega"
            f" · {sum(x for _, x in muestra)} completas. Objetivo de servicio 9/10.")


def entregar(registro, sesion, run, token, chat, url):
    ficha = registro.datos["sesiones"].get(sesion, {})
    need(set(ficha) <= {"parcial", "completo", "control"}, "Entrada de registro desconocida")
    for tipo in ("parcial", "completo"):
        if tipo in ficha:
            need(ficha[tipo]["estado"] in ("confirmado", "rechazado"),
                 "Entrega incierta. Comprobar el chat antes de intervenir.")
    completo = ficha.get("completo", {}).get("estado") == "confirmado"
    parcial = ficha.get("parcial", {}).get("estado") == "confirmado"
    if not completo:
        fuente, item = localizar(run, sesion)
        tipo = "completo" if item["name"] == NAME else "parcial"
        if tipo == "completo" or not parcial:
            print(f"Comprobando ZIP {tipo} de {sesion}.")
            raw, texto = descargar(fuente, item, sesion, tipo)
            if parcial:
                texto = "ACTUALIZACIÓN · Sustituye el parte parcial\n" + texto
            if not (re.fullmatch(r"[1-9][0-9]*:[A-Za-z0-9_-]+", token)
                    and re.fullmatch(r"[1-9][0-9]{0,15}", chat)):
                raise SystemExit("Revisar TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID. Sin envío.")
            # Una caída después de reservar no autoriza repetir un envío incierto.
            ficha[tipo] = dict(estado="reservado", run=fuente["id"], utc=ahora().isoformat())
            registro.guardar(sesion, ficha)
            print("Entrega reservada. Se solicita el envío a Telegram.")
            try:
                mensaje = enviar(raw, texto, sesion, token, chat, parcial=tipo == "parcial")
            except SinEnvio:
                ficha[tipo]["estado"] = "rechazado"
                registro.guardar(sesion, ficha)
                raise
            # Conservar una referencia verificable sin publicar IDs de Telegram.
            ref = hmac.digest(token.encode(), f"{chat}:{mensaje}".encode(), "sha256").hex()[:24]
            ficha[tipo].update(estado="confirmado", utc=ahora().isoformat(), referencia=ref)
            registro.guardar(sesion, ficha)
            print(f"Telegram aceptó el parte {tipo} de {sesion}.")
        else:
            print("Parcial ya entregado. Se omite la repetición.")
    else:
        print("Cierre completo ya entregado. Se omite el envío.")
    if "control" not in ficha and vigilar(url, "entrega"):
        ficha["control"] = ahora().isoformat()
        registro.guardar(sesion, ficha)


def main():
    need(os.environ["GITHUB_EVENT_NAME"] == "workflow_run" and os.environ["GITHUB_REPOSITORY"] == REPO
         and os.environ["GITHUB_REF"] == "refs/heads/main", "Contexto de entrega incorrecto")
    run = consultar(f"actions/runs/{int(os.environ['ORIGEN_ID'])}")
    inicio = utc(run["run_started_at"])
    sesion = objetivo(inicio, run["event"] == "schedule")
    need(origen(run, expected_session(inicio)) and inicio.date() == ahora().date(),
         "La ejecución no corresponde a esta entrega")
    url = os.getenv("HEALTHCHECKS_URL", "")
    if not sesion:
        print("Día sin sesión bursátil. Sin envío ni anotación de entrega.")
        vigilar(url, "festivo-sin-sesion")
        return
    print(f"Consultando entregas del cierre {sesion}.")
    registro = Registro()
    entregar(registro, sesion, run, os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"], url)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as salida:
        print(medir(registro.datos, sesion, ahora()), file=salida)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Nunca imprimir respuestas, argumentos, URL, trazas ni identificadores.
        if isinstance(error, SinEnvio):
            raise SystemExit("Telegram rechazó el envío o la conexión no se estableció. Admite reintento.") from None
        raise SystemExit("Entrega o control sin acreditar. Revisar estado-telebro y el chat antes de repetir.") from None
