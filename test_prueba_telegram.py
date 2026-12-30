"""Todas las llamadas de red se sustituyen por dobles locales."""
from email.parser import BytesParser
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import prueba_telegram as piloto


class PruebaTelegram(unittest.TestCase):
    def setUp(self):
        sim = patch.object(piloto.http.client, "HTTPSConnection")
        self.addCleanup(sim.stop)
        self.https = sim.start()
        self.cliente = self.https.return_value
        self.respuesta = self.cliente.getresponse.return_value
        self.respuesta.status = 200
        self.ok = {"ok": True, "result": {"chat": {"type": "private", "id": 42},
                   "document": {"file_id": "simulado"}, "message_id": 88}}
        self.respuesta.read.return_value = json.dumps(self.ok).encode()
        self.args = (b"PK\x03\x04contenido\r\n", "Prueba de envío", "2026-12-24", "123:simulado", "42")

    def test_documento_privado(self):
        piloto.enviar(*self.args)
        self.cliente.request.assert_called_once()
        args, kw = self.cliente.request.call_args
        self.assertEqual(args[0], "POST")
        self.assertTrue(args[1].endswith("/sendDocument"))
        prefijo = ("Content-Type: " + kw["headers"]["Content-Type"] + "\r\n\r\n").encode()
        partes = BytesParser().parsebytes(prefijo + kw["body"]).get_payload()
        valores = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in partes}
        self.assertEqual(valores["document"], self.args[0])
        self.assertEqual(valores["chat_id"], b"42")
        self.assertEqual(valores["caption"].decode(), self.args[1])
        self.assertEqual(valores["protect_content"], b"true")

    def test_chat_no_privado(self):
        for chat in ["-3", "@canal", "", "0"]:
            with self.assertRaises(ValueError):
                piloto.enviar(*self.args[:-1], chat)
        self.https.assert_not_called()

    def test_chat_no_coincide(self):
        self.ok["result"]["chat"]["id"] = 43
        self.respuesta.read.return_value = json.dumps(self.ok).encode()
        with self.assertRaises(ValueError):
            piloto.enviar(*self.args)

    def test_respuesta_sin_confirmacion(self):
        self.respuesta.read.return_value = b'{"ok": false}'
        with self.assertRaises(ValueError):
            piloto.enviar(*self.args)

    def test_no_reintenta_en_timeout(self):
        self.cliente.getresponse.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            piloto.enviar(*self.args)
        self.cliente.request.assert_called_once()
        self.cliente.close.assert_called_once()

    def test_rechaza_redireccion(self):
        self.respuesta.status = 302
        with self.assertRaises(ValueError):
            piloto.enviar(*self.args)
        self.cliente.request.assert_called_once()

    def test_rechaza_exceso(self):
        with patch.object(piloto, "MAXIMO", 5), self.assertRaises(ValueError):
            piloto.enviar(*self.args)
        self.https.assert_not_called()

    def test_sin_entrada_valida_no_descarga(self):
        with patch.object(piloto, "github") as gh, self.assertRaises(ValueError):
            piloto.descargar(Path("."), "1/zip")
        gh.assert_not_called()

    def test_simulacion_y_bloqueo_fuera_de_actions(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/piloto.META).write_text("{}")
            with patch.object(piloto, "preparar", return_value=("Prueba", "2026-12-24")), \
                    patch.dict(os.environ, {}, clear=True), patch("builtins.print"):
                piloto.ejecutar("simular", root)
                with self.assertRaises(ValueError):
                    piloto.ejecutar("enviar", root)
        self.https.assert_not_called()


    def test_vinculo_privado_y_reciente(self):
        clave = "aBcd1234xYzAbCd9"
        def mensaje(i, fecha=1000):
            return dict(text="/vincular " + clave, date=fecha, chat=dict(type="private", id=i),
                        **{"from": dict(is_bot=False, id=i)})
        def consultar(*mensajes):
            self.respuesta.read.return_value = json.dumps({
                "ok": True, "result": [{"message": m} for m in mensajes]}).encode()
            return piloto.identificar(self.args[3], clave, 5000)
        correcto = mensaje(45, 4900)
        self.assertEqual(consultar(mensaje(78), correcto, correcto), "45")
        for grupo in [[], [mensaje(45)], [correcto, mensaje(34, 4999)],
                      [dict(correcto, text="/vincular no-coincide")],
                      [dict(correcto, forward_origin={"type": "user"})],
                      [dict(correcto, chat=dict(type="group", id=45))],
                      [dict(correcto, chat=dict(type="private", id=46))]]:
            with self.assertRaises(ValueError):
                consultar(*grupo)

    def test_no_consulta_sin_clave(self):
        with self.assertRaises(ValueError):
            piloto.identificar(self.args[3], "", 5000)
        self.https.assert_not_called()

    def test_diagnostico_privado_antes_y_despues_de_intentar_enviar(self):
        token, clave = self.args[3], "claveDePrueba12345"
        entorno = dict(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_RUN_ATTEMPT="1",
                       GITHUB_REPOSITORY=piloto.selector.REPO, GITHUB_REF="refs/heads/main",
                       TELEGRAM_BOT_TOKEN=token, TELEGRAM_VINCULO=clave)
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, entorno, clear=True), \
                patch("sys.argv", ["piloto", "enviar", d]), \
                patch.object(piloto, "preparar", return_value=("Prueba", self.args[2])):
            (Path(d)/piloto.META).write_text("{}")
            (Path(d)/piloto.ARCHIVO).write_bytes(self.args[0])
            self.respuesta.read.return_value = b'{"ok":true,"result":[]}'
            for estado, motivo in [(200, "/vincular"), (401, "no reconoce"), (409, "Conflicto"),
                                   (500, "consultar la vinculación")]:
                self.respuesta.status = estado
                self.cliente.request.reset_mock()
                with self.assertRaisesRegex(SystemExit, "No se envió nada.*" + motivo) as fallo:
                    piloto.main()
                self.cliente.request.assert_called_once()
                self.assertTrue(self.cliente.request.call_args.args[1].endswith("/getUpdates"))
                for dato in (token, clave):
                    self.assertNotIn(dato, str(fallo.exception))
            os.environ["TELEGRAM_CHAT_ID"] = "123456789"
            self.cliente.getresponse.side_effect = TimeoutError(token + clave)
            self.cliente.request.reset_mock()
            with self.assertRaisesRegex(SystemExit, "Envío sin confirmar") as fallo:
                piloto.main()
            self.cliente.request.assert_called_once()
            for dato in (token, clave, os.environ["TELEGRAM_CHAT_ID"]):
                self.assertNotIn(dato, str(fallo.exception))

    def test_ensayo_con_zip_de_prueba_sin_sintesis(self):
        from hashlib import sha256
        from zipfile import ZipFile
        from test_seleccionar_zip import records, NOW, add_signal
        from test_validar_zip import sample
        run, artifacts = records()
        files = sample()
        add_signal(files, "2026-12-03")
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / piloto.ARCHIVO
            with ZipFile(ruta, "w") as z:
                for k, v in files.items():
                    z.writestr(k, v if isinstance(v, str) else json.dumps(v))
            artifacts[0].update(size_in_bytes=ruta.stat().st_size,
                                digest="sha256:" + sha256(ruta.read_bytes()).hexdigest())
            meta = dict(run=run, artifacts=artifacts)
            texto, dia = piloto.preparar(meta, ruta, NOW)
            self.assertEqual(dia, "2026-12-03")
            self.assertIn("Síntesis ampliada ausente", texto)
            self.assertIn("1/6", texto)
            self.assertIn("PRUEBA", texto)
            run["conclusion"] = "failure"
            with self.assertRaises(ValueError):
                piloto.preparar(meta, ruta, NOW)
        self.https.assert_not_called()


if __name__ == "__main__":
    unittest.main()
