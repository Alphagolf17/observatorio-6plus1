import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from referencias_eur import COLUMNAS, normalizar, utc


class Referencias(unittest.TestCase):
    def setUp(self):
        self.ahora = utc("2026-12-03T10:00:00+01:00")
        self.base = dict(zip(COLUMNAS, (
            "IE000XZSV718", "XETR", "EUR", "ultima_operacion", "21.42",
            "2026-12-03T09:30:00+01:00", "2026-12-03T08:47:00Z", "15",
            "https://example.test/solo-fixture",
        )))

    def test_sin_entrada(self):
        refs = normalizar([], self.ahora, 60)["referencias"]
        self.assertEqual([r["estado"] for r in refs], ["sin_dato", "sin_dato"])
        self.assertTrue(all(r["cotizacion"] is None for r in refs))

    def test_referencia_eur_y_horas_distintas(self):
        dato = normalizar([self.base], self.ahora, 60)["referencias"][0]
        self.assertEqual((dato["estado"], dato["antiguedad_segundos"]), ("disponible", 1800))
        self.assertEqual(dato["uso"], "referencia_no_ejecucion")
        self.assertEqual(dato["cotizacion"]["observado_en_utc"], "2026-12-03T08:30:00Z")
        self.assertEqual(dato["cotizacion"]["recibido_en_utc"], "2026-12-03T08:47:00Z")
        self.assertEqual(dato["cotizacion"]["retraso_nominal_min"], 15)

    def test_antigua_y_retraso_desconocido(self):
        fila = dict(self.base, retraso_nominal_min="", tipo="cierre")
        dato = normalizar([fila], self.ahora, 29)["referencias"][0]
        self.assertEqual(dato["estado"], "antigua")
        self.assertIsNone(dato["cotizacion"]["retraso_nominal_min"])

    def test_rechazos(self):
        for cambios in (
            {"mic": "XLST"}, {"moneda": "USD"}, {"isin": "SPYL"},
            {"tipo": "inav"}, {"observado_en": "2026-12-03T08:30:00"},
            {"recibido_en": "2026-12-03T09:00:01Z"},
            {"recibido_en": "2026-12-03T08:29:00Z"},
            {"precio": "NaN"}, {"precio": "0"}, {"retraso_nominal_min": "-1"},
        ):
            with self.subTest(cambios=cambios), self.assertRaises(ValueError):
                normalizar([dict(self.base, **cambios)], self.ahora, 60)

    def test_incompatibilidades_incluida_observacion_anterior(self):
        nuevo = dict(self.base, observado_en="2026-12-03T08:35:00Z")
        repetida = dict(self.base, precio="22.43")
        with self.assertRaises(ValueError):
            normalizar([nuevo, self.base, repetida], self.ahora, 60)

    def test_mismo_punto_y_primera_captura(self):
        anterior = dict(self.base, precio="21.4200", recibido_en="2026-12-03T08:45:00Z")
        for filas in ([self.base, anterior], [anterior, self.base]):
            cot = normalizar(filas, self.ahora, 60)["referencias"][0]["cotizacion"]
            self.assertEqual(cot["recibido_en_utc"], "2026-12-03T08:45:00Z")

    def test_cli_segundo_instrumento_y_fallo_archivo(self):
        script = Path(__file__).with_name("referencias_eur.py")
        with tempfile.TemporaryDirectory() as directorio:
            archivo = Path(directorio) / "fixture.csv"
            with archivo.open("w", newline="") as fichero:
                escritor = csv.DictWriter(fichero, fieldnames=COLUMNAS)
                escritor.writeheader()
                escritor.writerow(dict(self.base, isin="IE00B5BMR087", precio="105.32"))
            cmd = [sys.executable, str(script), "--csv", str(archivo), "--as-of", "2026-12-03T09:00:00Z"]
            ok = subprocess.run(cmd, check=True, capture_output=True, text=True)
            refs = json.loads(ok.stdout)["referencias"]
            self.assertEqual((refs[0]["estado"], refs[1]["ticker"], refs[1]["estado"]),
                             ("sin_dato", "SXR8", "disponible"))
            archivo.write_text("mal formada\n", encoding="utf-8")
            error = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(error.returncode, 2)
            self.assertFalse(error.stdout)


if __name__ == "__main__":
    unittest.main()
