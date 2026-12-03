import json
import unittest
from pathlib import Path
from estudio_eventos import instante
from ficha_tesis import validar


class Ficha(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("ejemplo_ficha_tesis.json").read_text())
        self.ahora = instante("2026-10-05T12:00:00Z")
        self.r = dict(fuente="https://example.test/revision", revisada_en="2026-10-04T12:00:00Z",
                      confirmada="si", invalidada="no", concentracion="admisible",
                      calidad_precio="comparable", motivo="Ejemplo de contraste.")

    def eval(self, **kw):
        return validar(**dict(self.data, **kw), ahora=self.ahora)

    def test_sin_precio_o_exposicion_no_confirma(self):
        for r in (None, dict(self.r, calidad_precio="no_comparable"),
                  dict(self.r, concentracion="desconocida")):
            self.assertEqual(self.eval(revision=r)["estado"], "datos_insuficientes")

    def test_prioriza_invalidacion_y_senala_concentracion(self):
        self.assertEqual(self.eval(revision=dict(self.r, invalidada="si"))["estado"], "tesis_invalidada")
        self.assertEqual(self.eval(revision=dict(self.r, concentracion="elevada"))["estado"], "revisar_concentracion")

    def test_no_es_orden_y_version_identifica_cambio(self):
        d = self.eval(revision=self.r)
        self.assertEqual(d["estado"], "contraste_favorable")
        self.assertFalse(d["interpretable_como_orden"])
        f = dict(self.data["ficha"], tesis="Otra tesis")
        self.assertNotEqual(d["version_sha256"], self.eval(revision=self.r, ficha=f)["version_sha256"])

    def test_rechaza_mirar_el_futuro(self):
        late = dict(self.data["pruebas"][0], conocida_en="2026-10-02T12:00:00Z")
        with self.assertRaises(ValueError):
            self.eval(pruebas=[late])
        with self.assertRaises(ValueError):
            self.eval(revision=dict(self.r, revisada_en="2026-10-06T12:00:00Z"))

    def test_vence_sin_confirmacion(self):
        d = validar(**self.data, ahora=instante("2026-10-08T17:30:00+02:00"))
        self.assertEqual(d["estado"], "plazo_vencido")


if __name__ == "__main__":
    unittest.main()
