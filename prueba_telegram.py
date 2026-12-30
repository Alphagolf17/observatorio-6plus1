"""Prueba manual de entrega del ZIP oficial. No ejecuta el radar ni modifica históricos."""
import argparse
import http.client
import json
import os
import re
import secrets
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import seleccionar_zip as selector

MAXIMO = 49_000_000  # margen respecto al límite de Telegram
META = "metadatos.json"
ARCHIVO = "observatorio.zip"


def exigir(condicion):
    if not condicion:
        raise ValueError("No se cumple la condición de entrega")


def github(ruta):
    return subprocess.run(
        ["gh", "api", f"repos/{selector.REPO}/{ruta}"],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60
    ).stdout


def descargar(destino, run_id):
    exigir(re.fullmatch(r"[1-9][0-9]{0,18}", run_id or ""))
    ruta = f"actions/runs/{run_id}"
    run = json.loads(github(ruta))
    exigir(run["id"] == int(run_id))
    datos = json.loads(github(ruta + "/artifacts?per_page=100"))
    exigir(datos["total_count"] == len(datos["artifacts"]))
    item, _ = selector.eligible(run, datos["artifacts"], datetime.now(timezone.utc))
    exigir(0 < item["size_in_bytes"] <= MAXIMO and type(item["id"]) is int)
    raw = github(f"actions/artifacts/{item['id']}/zip")
    exigir(len(raw) == item["size_in_bytes"])
    destino.mkdir(mode=0o700, exist_ok=False)
    (destino / META).write_text(json.dumps({"run": run, "artifacts": datos["artifacts"]}), encoding="utf-8")
    (destino / ARCHIVO).write_bytes(raw)


def preparar(meta, archivo, ahora):
    exigir(0 < archivo.stat().st_size <= MAXIMO)
    comprobado = selector.verified(meta["run"], meta["artifacts"], ahora, archivo)
    dia = comprobado["session"]
    with ZipFile(archivo) as z:
        def leer(nombre):
            return json.loads(z.read(nombre))
        senales = selector.check_signal(leer("output/radar_6plus1.json"),
              leer(f"registro_senales/senal_{dia}.json"), leer("output/registro_senales_resumen.json"))
        informe = selector.report_evidence(z, dia, senales, comprobado["covered_assets"])
        exigir(informe["status"] in ("header_matches", "missing"))
    texto = (f"PRUEBA · Observatorio 6+1 · Cierre {dia}\n"
             f"Semáforo del cierre: {senales['traffic_light']}. "
             f"{senales['active']}/{senales['count']} señales adversas. "
             f"{comprobado['covered_assets']} referencias y {comprobado['series']} series.\n"
             "Prueba de transporte con datos de archivo. Sin señal nueva.")
    if informe["status"] == "missing":
        texto += "\nSíntesis ampliada ausente."
    return texto, dia


class SinEnvio(ValueError):
    """Solo admite mensajes fijos, sin datos de la API ni de los secretos."""


class EnvioIncierto(Exception):
    """Es posible que el documento ya esté en el chat."""


def identificar(token, clave, ahora):
    """Solo para la primera prueba con un bot nuevo. Nunca elegir el último chat por defecto."""
    if not re.fullmatch(r"[1-9][0-9]*:[A-Za-z0-9_-]+", token):
        raise SinEnvio("Revisar el formato de TELEGRAM_BOT_TOKEN.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", clave):
        raise SinEnvio("Revisar el formato de TELEGRAM_VINCULO.")
    cliente = http.client.HTTPSConnection("api.telegram.org", timeout=15)
    try:
        # Sin offset, para no consumir actualizaciones de otro proceso.
        cliente.request("POST", f"/bot{token}/getUpdates", body=b"timeout=0&limit=100",
                        headers={"Content-Type": "application/x-www-form-urlencoded"})
        respuesta = cliente.getresponse()
        if respuesta.status in (401, 404):
            raise SinEnvio("Telegram no reconoce el bot. Revisar TELEGRAM_BOT_TOKEN.")
        if respuesta.status == 409:
            raise SinEnvio("Conflicto al consultar mensajes. Revisar webhook u otro lector del bot.")
        exigir(respuesta.status == 200)
        data = json.loads(respuesta.read(2_000_000))
        exigir(data["ok"] is True and isinstance(data["result"], list) and len(data["result"]) < 100)
    finally:
        cliente.close()
    candidatos = set()
    for item in data["result"]:
        m = item.get("message", {})
        chat = m.get("chat", {})
        autor = m.get("from", {})
        if (chat.get("type") == "private" and type(chat.get("id")) is int
                and chat["id"] > 0 and autor.get("id") == chat["id"] and autor.get("is_bot") is False
                and not ({"forward_origin", "forward_date", "via_bot", "sender_chat", "business_connection_id"} & m.keys())
                and type(m.get("date")) is int and 0 <= ahora - m["date"] <= 3600
                and secrets.compare_digest(m.get("text", "").encode(), ("/vincular " + clave).encode())):
            candidatos.add(str(chat["id"]))
    if not candidatos:
        raise SinEnvio("No hay /vincular válido en la última hora. Repetirlo en privado con la clave exacta.")
    if len(candidatos) != 1:
        raise SinEnvio("Varios chats coinciden. Cambiar TELEGRAM_VINCULO y vincular en privado.")
    return candidatos.pop()


def enviar(raw, texto, dia, token, chat, *, parcial=False):
    """Una petición, sin reenvíos ni redirecciones. No registrar URL o respuesta."""
    exigir(re.fullmatch(r"[1-9][0-9]*:[A-Za-z0-9_-]+", token))
    exigir(re.fullmatch(r"[1-9][0-9]{0,15}", chat))
    exigir(0 < len(raw) <= MAXIMO and len(texto) <= 1024)
    separador = secrets.token_hex(24)
    prefijo = "parcial" if parcial else "observatorio"
    campos = dict(chat_id=chat, caption=texto, protect_content="true")
    cuerpo = bytearray()
    for nombre, contenido in campos.items():
        cuerpo.extend((f'--{separador}\r\nContent-Disposition: form-data; name="{nombre}"'
                       f'\r\n\r\n{contenido}\r\n').encode("utf-8"))
    cuerpo.extend((f'--{separador}\r\nContent-Disposition: form-data; name="document"; '
                   f'filename="{prefijo}-{dia}.zip"\r\nContent-Type: application/zip\r\n\r\n').encode())
    cuerpo.extend(raw)
    cuerpo.extend(f"\r\n--{separador}--\r\n".encode())
    cliente = http.client.HTTPSConnection("api.telegram.org", timeout=30)
    try:
        try:
            cliente.connect()
        except OSError:
            raise SinEnvio("No se pudo conectar a Telegram.") from None
        cliente.request("POST", f"/bot{token}/sendDocument", body=bytes(cuerpo),
                        headers={"Content-Type": "multipart/form-data; boundary=" + separador})
        respuesta = cliente.getresponse()
        if respuesta.status in (400, 401, 403, 404, 429):
            raise SinEnvio("Telegram rechazó el envío.")
        exigir(respuesta.status == 200)
        data = json.loads(respuesta.read(262144))
        exigir(data["ok"] is True)
        msg = data["result"]
        exigir(msg["chat"]["type"] == "private" and str(msg["chat"]["id"]) == chat)
        exigir(type(msg["message_id"]) is int and msg["message_id"] > 0 and msg["document"]["file_id"])
        return msg["message_id"]
    finally:
        cliente.close()


def ejecutar(modo, carpeta, run_id=None):
    if modo == "descargar":
        descargar(carpeta, run_id)
        return
    exigir(modo in ("simular", "enviar"))
    path = carpeta / ARCHIVO
    meta = json.loads((carpeta / META).read_text(encoding="utf-8"))
    texto, dia = preparar(meta, path, datetime.now(timezone.utc))
    if modo == "simular":
        print(texto)
        print("Simulación completada sin contactar con Telegram.")
        return
    exigir(os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
           and os.environ.get("GITHUB_REPOSITORY") == selector.REPO
           and os.environ.get("GITHUB_REF") == "refs/heads/main"
           and os.environ.get("GITHUB_RUN_ATTEMPT") == "1")
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not chat:
        try:
            chat = identificar(token, os.environ.get("TELEGRAM_VINCULO", ""), datetime.now(timezone.utc).timestamp())
        except SinEnvio:
            raise
        except Exception:
            raise SinEnvio("No se pudo consultar la vinculación con Telegram.") from None
        texto += f"\nTu TELEGRAM_CHAT_ID es {chat}. Guárdalo en GitHub como secreto y elimina TELEGRAM_VINCULO."
    raw = path.read_bytes()
    try:
        enviar(raw, texto, dia, token, chat)
    except SinEnvio:
        raise
    except Exception:
        raise EnvioIncierto from None
    print("Telegram aceptó el documento en el chat privado configurado. Lectura sin confirmar.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modo", choices=("descargar", "simular", "enviar"))
    parser.add_argument("carpeta", type=Path)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    try:
        ejecutar(args.modo, args.carpeta, args.run_id)
    except SinEnvio as motivo:
        raise SystemExit(f"No se envió nada. {motivo}") from None
    except EnvioIncierto:
        raise SystemExit("Envío sin confirmar. Revisar el chat antes de repetir.") from None
    except Exception:
        raise SystemExit("No se ha podido obtener o validar la publicación. No se envió nada.") from None


if __name__ == "__main__":
    main()
