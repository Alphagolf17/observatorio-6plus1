"""Salida del cierre y entrega con proveedores, reloj y red simulados."""
import base64
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import entrega_diaria as envio
from collector import series_manifest
from calendario_h10 import SERIES as H10_SERIES, expected as h10_expected
from parte_diario import PARTE, REGLAS, construir, objetivo
from preparar_publicacion import stage
from test_seleccionar_zip import NOW, add_signal, records
from test_validar_zip import SESSION, STAMP, sample
from validar_zip import InvalidBundle, utc


def h10_fixture(files, observed, *, omit=None):
    report = files["output/report.json"]
    report["macro"][H10_SERIES]["last_date"] = observed
    path = f"output/fred_{H10_SERIES}.csv"
    dates, _, _ = h10_expected(utc(report["collected_at_utc"]))
    rows = sorted(({d for d in dates if d <= observed and d != omit} | {observed}))
    report["macro"][H10_SERIES].update(observations=len(rows),
        h10_week_observation_dates=sorted(set(rows) & set(dates)))
    files[path] = "date,value,series,source\n" + "".join(f"{d},7,{H10_SERIES},FRED\n" for d in rows)
    report["series_manifest"] = series_manifest(report)
    radar = files["output/radar_6plus1.json"]
    if "macro_latest" in radar:
        radar["macro_latest"][H10_SERIES]["date"] = observed


class Partes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "trabajo"
        self.files = sample()
        h10_fixture(self.files,"2026-11-27")
        self.multi = self.files["output/radar_multiactivo.json"]
        for fila in self.files["output/radar_6plus1.json"]["market_data"].values():
            fila["close"] = 100
        radar, signal, _ = add_signal(self.files, SESSION)
        for obj in (radar, signal):
            for fila, nombre in zip(obj["signals"], REGLAS):
                fila["signal"] = nombre
        radar.update(generated_at_utc=STAMP,
                     macro_latest={k: dict(value=7, date=v["last_date"])
                                   for k, v in self.files["output/report.json"]["macro"].items()})
        self.radar = radar

    def parte(self):
        for nombre, obj in self.files.items():
            path = self.root / nombre
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(obj if isinstance(obj, str) else json.dumps(obj))
        sesion, tipo, texto = construir(self.root / "output", utc(STAMP))
        self.assertEqual(sesion, SESSION)
        return tipo, texto

    def test_completo_sin_sintesis_y_bloqueo_de_fichero_privado(self):
        tipo, texto = self.parte()
        self.assertEqual(tipo, "completo")
        self.assertIn("20/20", texto)
        (self.root / "output" / PARTE).write_text(texto)
        stage(self.root, self.root.parent / "aprobado", utc(STAMP), diaria=True)
        for ruta in ("output/cartera.csv", "historico/tesis.md", "output/base.sqlite"):
            p = self.root / ruta
            p.write_text("privado")
            with self.assertRaisesRegex(InvalidBundle, "ajeno"):
                stage(self.root, self.root.parent / "bloqueado", utc(STAMP), diaria=True)
            p.unlink()

    def test_h10_end_of_year_integral_fixture_and_stale_block(self):
        # Shift the entire synthetic daily fixture to the 31/12 session.
        converted = {}
        for path, obj in self.files.items():
            body = obj if isinstance(obj, str) else json.dumps(obj)
            body = body.replace(STAMP,"2027-01-01T16:30:00+00:00")
            for before, after in (("2026-12-02","2026-12-30"),
                                  ("2026-12-03","2026-12-31"),
                                  ("2026-12-04","2027-01-01")):
                path, body = path.replace(before,after), body.replace(before,after)
            converted[path] = body if isinstance(obj,str) else json.loads(body)
        cutoff = utc("2027-01-01T16:30:00+00:00")
        current = "2026-12-31"
        # Fixture macro dates except H.10 are nearby and intentionally synthetic;
        # use 30/12 for all, H.10 observed date documented independently.
        def write(observed, omit=None):
            h10_fixture(converted, observed, omit=omit)
            for path, obj in converted.items():
                target = self.root / path
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text(obj if isinstance(obj,str) else json.dumps(obj))
            session,kind,text = construir(self.root/"output",cutoff)
            self.assertEqual(session,current)
            (self.root/"output"/PARTE).write_text(text)
            return kind,text
        kind,text = write("2026-12-24")
        self.assertEqual(kind,"completo")
        self.assertIn("20/20 referencias · 13/13 series",text)
        self.assertEqual(stage(self.root,self.root.parent/"h10-valid",cutoff,diaria=True)["session"],current)
        for day,omit in (("2026-12-23",None),("2026-12-31",None),("2027-01-02",None),
                         ("2026-12-24","2026-12-22")):
            kind,text = write(day,omit)
            self.assertEqual(kind,"parcial")
            self.assertIn("20/20 referencias · 12/13 series",text)
            self.assertIn("Semáforo verde",text)
            with self.assertRaises(InvalidBundle):
                stage(self.root,self.root.parent/"h10-block",cutoff,diaria=True)
            self.assertFalse((self.root.parent/"h10-block").exists())
        # A claimed full week cannot hide a missing CSV day at the ZIP gate.
        write("2026-12-24")
        p = self.root / f"output/fred_{H10_SERIES}.csv"
        p.write_text("".join(line for line in p.read_text().splitlines(keepends=True)
                             if not line.startswith("2026-12-22,")))
        with self.assertRaisesRegex(InvalidBundle,"Lote H.10 incompleto"):
            stage(self.root,self.root.parent/"h10-block",cutoff,diaria=True)

    def test_btc_y_cibr_no_tiran_el_color_ni_autorizan_zip_oficial(self):
        self.multi["assets"] = [f for f in self.multi["assets"] if f["symbol"] not in ("BTC-USD", "CIBR")]
        self.multi["coverage"]["valid"] = 18
        tipo, texto = self.parte()
        self.assertEqual(tipo, "parcial")
        for dato in ("PARCIAL", "BTC-USD, CIBR", "Semáforo verde", "18/20", "BTC (UTC) sin dato"):
            self.assertIn(dato, texto)
        with self.assertRaises(InvalidBundle):
            stage(self.root, self.root.parent / "oficial", utc(STAMP), diaria=True)

    def test_sin_spy_o_credito_no_hay_color_aunque_persista_el_resumen(self):
        for ticker, campo in (("SPY", "market_data"), ("BAMLH0A0HYM2", "macro_latest")):
            fila = self.radar[campo].pop(ticker)
            tipo, texto = self.parte()
            self.assertEqual(tipo, "parcial")
            self.assertIn("Semáforo bloqueado", texto)
            self.assertNotIn("verde", texto)
            self.radar[campo][ticker] = fila

    def test_falta_macro_secundaria_o_ranking_entero(self):
        self.radar["macro_latest"].pop("DGS10")
        self.assertIn("Semáforo verde", self.parte()[1])
        self.files.pop("output/radar_multiactivo.json")
        (self.root / "output/radar_multiactivo.json").unlink()
        tipo, texto = self.parte()
        self.assertEqual(tipo, "parcial")
        self.assertIn("0/20", texto)

    def test_no_reciclar_sesion_o_captura_antigua(self):
        self.multi["reference_close_date"] = "2026-12-02"
        with self.assertRaises(InvalidBundle):
            self.parte()
        with self.assertRaises(InvalidBundle):
            construir(self.root / "output", utc("2026-12-04T08:07:00Z"))

    def test_festivo_no_repite_y_apertura_respeta_el_horario_de_ny(self):
        self.assertIsNone(objetivo(utc("2027-01-02T08:07:00Z"), True))
        self.assertEqual(objetivo(utc("2027-01-05T10:37:00Z"), True), "2027-01-04")
        self.assertEqual(envio.proxima_apertura("2026-12-31"), utc("2027-01-04T14:30:00Z"))
        self.assertEqual(envio.proxima_apertura("2027-07-02"), utc("2027-07-06T13:30:00Z"))


class Entregas(unittest.TestCase):
    def setUp(self):
        self.run_id, items = records()
        self.run_id["head_repository"] = self.run_id["repository"]
        self.item = items[0]
        self.datos = {"version": 1, "desde": SESSION, "sesiones": {}}
        self.revision = 0

        def api(ruta, datos=None):
            if datos is None:
                return json.dumps({"sha": str(self.revision),
                                   "content": base64.b64encode(json.dumps(self.datos).encode()).decode()}).encode()
            if datos["sha"] != str(self.revision):
                raise ValueError("conflicto")
            self.revision += 1
            self.datos = json.loads(base64.b64decode(datos["content"]))
            return json.dumps({"content": {"sha": str(self.revision)}}).encode()

        self.start("api", side_effect=api)
        self.start("ahora", return_value=NOW)
        self.telegram = self.start("enviar", return_value=22334455)
        self.control = self.start("vigilar", return_value=True)

    def start(self, nombre, **kw):
        parche = patch.object(envio, nombre, **kw)
        self.addCleanup(parche.stop)
        return parche.start()

    def mandar(self, tipo, registro=None):
        nombre = envio.NAME if tipo == "completo" else "parcial-" + SESSION
        with patch.object(envio, "localizar", return_value=(self.run_id, {"name": nombre})), \
                patch.object(envio, "descargar", return_value=(b"zip", "Observatorio")):
            envio.entregar(registro or envio.Registro(), SESSION, self.run_id, "123:simulado", "99887766", "")

    def test_parcial_una_actualizacion_y_sin_duplicados(self):
        for tipo in ("parcial", "parcial", "completo", "completo", "parcial"):
            self.mandar(tipo)
        self.assertEqual(self.telegram.call_count, 2)
        self.assertTrue(self.telegram.call_args_list[0].kwargs["parcial"])
        self.assertIn("ACTUALIZACIÓN", self.telegram.call_args.args[1])
        self.control.assert_called_once()
        for dato in ("99887766", "22334455", "simulado"):
            self.assertNotIn(dato, json.dumps(self.datos))

    def test_conflicto_antes_de_enviar(self):
        viejo = envio.Registro()
        self.mandar("completo")
        with self.assertRaisesRegex(ValueError, "conflicto"):
            self.mandar("completo", viejo)
        self.telegram.assert_called_once()

    def test_rechazo_admite_segundo_intento(self):
        self.telegram.side_effect = [envio.SinEnvio(), 111]
        with self.assertRaises(envio.SinEnvio):
            self.mandar("completo")
        self.control.assert_not_called()
        self.mandar("completo")
        self.assertEqual(self.telegram.call_count, 2)
        self.control.assert_called_once()

    def test_timeout_bloquea_reenvio_y_no_marca_exito(self):
        self.telegram.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.mandar("parcial")
        with self.assertRaisesRegex(InvalidBundle, "incierta"):
            self.mandar("completo")
        self.telegram.assert_called_once()
        self.control.assert_not_called()

    def test_fallo_del_control_no_repite_telegram(self):
        self.control.side_effect = [TimeoutError, True]
        with self.assertRaises(TimeoutError):
            self.mandar("completo")
        self.mandar("completo")
        self.telegram.assert_called_once()
        self.assertEqual(self.control.call_count, 2)

    def test_reutiliza_solo_zip_valido_del_mismo_dia(self):
        anterior = dict(self.run_id, id=1)
        with patch.object(envio, "consultar", side_effect=[
                dict(total_count=0, artifacts=[]), dict(workflow_runs=[anterior]),
                dict(total_count=1, artifacts=[self.item])]):
            self.assertEqual(envio.localizar(self.run_id, SESSION), (anterior, self.item))
        self.assertFalse(envio.origen(anterior, "2026-12-02"))
        self.assertFalse(envio.origen(dict(anterior, event="pull_request"), SESSION))

    def test_descarga_parcial_con_huella_origen_y_fecha(self):
        for extra in (False, True):
            raw = BytesIO()
            with ZipFile(raw, "w") as z:
                z.writestr(PARTE, f"Observatorio 6+1 · {SESSION} · PARCIAL\nSemáforo bloqueado\n\nDetalle")
                if extra:
                    z.writestr("privado.txt", "x")
            datos = raw.getvalue()
            self.item.update(name="parcial-" + SESSION, size_in_bytes=len(datos),
                             digest="sha256:" + sha256(datos).hexdigest())
            with patch.object(envio, "api", return_value=datos):
                if not extra:
                    self.assertEqual(envio.descargar(self.run_id, self.item, SESSION, "parcial")[0], datos)
                    for cambio in (dict(digest="sha256:0"), dict(name=envio.NAME), dict(expired=True)):
                        with self.assertRaises(InvalidBundle):
                            envio.descargar(self.run_id, dict(self.item, **cambio), SESSION, "parcial")
                else:
                    with self.assertRaises(InvalidBundle):
                        envio.descargar(self.run_id, self.item, SESSION, "parcial")

    def test_cuenta_silencios_y_no_premia_una_recuperacion_tardia(self):
        self.datos["desde"] = "2026-11-18"
        self.datos["sesiones"] = {SESSION: {"completo": {"estado": "confirmado", "utc": NOW.isoformat()}}}
        self.assertIn("0/10", envio.medir(self.datos, SESSION, NOW))
        self.datos["sesiones"][SESSION]["parcial"] = dict(estado="confirmado", utc="2026-12-04T13:00:00Z")
        self.assertIn("1/10 sesiones con entrega · 0 completas", envio.medir(self.datos, SESSION, NOW))


class ControlExterno(unittest.TestCase):
    def test_nombre_literal_del_productor_en_el_filtro_de_github(self):
        workflows = Path(__file__).parent / ".github/workflows"
        origen = (workflows / "observatorio.yml").read_text().splitlines()[0].removeprefix("name: ")
        filtro = origen.replace("+", r"\+")
        self.assertIn(f"workflows: ['{filtro}']", (workflows / "entrega_diaria.yml").read_text())

    def test_solo_endpoint_privado_sin_redireccion_ni_datos(self):
        with patch.object(envio.http.client, "HTTPSConnection") as canal:
            self.assertFalse(envio.vigilar("", "entrega"))
            with self.assertRaises(InvalidBundle):
                envio.vigilar("https://example.org/privado", "entrega")
            canal.assert_not_called()
            res = canal.return_value.getresponse.return_value
            res.status, res.read.return_value = 200, b"OK"
            url = "https://hc-ping.com/00000000-0000-0000-0000-000000000000"
            self.assertTrue(envio.vigilar(url, "entrega"))
            canal.return_value.request.assert_called_once_with("POST", "/" + url.split("/")[-1], body=b"entrega")
            res.status = 302
            with self.assertRaises(InvalidBundle):
                envio.vigilar(url, "entrega")


if __name__ == "__main__":
    unittest.main()
