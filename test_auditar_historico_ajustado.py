import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from auditar_historico_ajustado import ADJUSTED, EXPECTED_SOURCE, SYMBOLS, auditar

DAYS = ("2026-12-09", "2026-12-10", "2026-12-11")
STAMP = "2026-12-13T01:06:34+00:00"


def write(folder, symbol, days=DAYS, **detail):
    path = folder / f"market_{symbol}_adjusted.csv"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=("date", "symbol", "source", "price_basis", "retrieved_at_utc"))
        writer.writeheader()
        for day in days:
            row = dict(date=day, symbol=symbol, source=EXPECTED_SOURCE,
                       price_basis=ADJUSTED, retrieved_at_utc=STAMP)
            writer.writerow(row | detail)


class TestHistoricoAjustado(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        for symbol in SYMBOLS:
            write(self.folder, symbol)

    def test_coincidencia_usa_fechas_no_solo_totales(self):
        result = auditar(self.folder)
        self.assertTrue(result["fechas_observadas_coinciden"])
        write(self.folder, "QQQ", ("2026-12-08", DAYS[0], DAYS[2]))
        result = auditar(self.folder)
        self.assertFalse(result["fechas_observadas_coinciden"])
        self.assertTrue(result["procedencia_coherente"])
        self.assertEqual(result["simbolos"]["QQQ"]["filas"], 3)
        self.assertEqual(result["simbolos"]["QQQ"]["fechas_spy_ausentes"], [DAYS[1]])
        self.assertEqual(result["simbolos"]["QQQ"]["fechas_no_presentes_en_spy"], ["2026-12-08"])

    def test_rechaza_base_nominal_y_sello_no_utc(self):
        write(self.folder, "SMH", price_basis="nominal_unadjusted")
        write(self.folder, "QQQ", retrieved_at_utc="2026-12-12T20:06:34")
        result = auditar(self.folder)
        self.assertEqual(set(result["errores"]), {"SMH", "QQQ"})
        self.assertIsNone(result["fechas_observadas_coinciden"])

    def test_rechaza_fila_repetida_fecha_futura_y_archivo_ausente(self):
        write(self.folder, "ASML", (DAYS[0], DAYS[0]))
        write(self.folder, "AVGO", ("2026-12-13",))
        (self.folder / "market_SPY_adjusted.csv").unlink()
        result = auditar(self.folder)
        self.assertEqual(set(result["errores"]), {"SPY", "ASML", "AVGO"})
        self.assertNotIn("fechas_spy_ausentes", result["simbolos"]["QQQ"])


if __name__ == "__main__":
    unittest.main()
