import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from capitulacion_spy import calendario, cargar, evaluar, ultimo_cierre


class DetectorTests(unittest.TestCase):
    def setUp(self):
        ini = date(2026, 1, 2)
        self.d = [(ini + timedelta(i)).isoformat() for i in range(90)]
        self.p = {d: (100, 1000) for d in self.d}
        self.p[self.d[63]] = (90, 1500)

    def evaluate(self, n):
        days = self.d[:n]
        return evaluar(days, {k: self.p[k] for k in days if k in self.p})

    def test_strict_warmup_and_boundary(self):
        self.assertEqual(self.evaluate(63)["estado"], "calentamiento")
        first = self.evaluate(64)
        self.assertEqual(first["estado"], "candidato_abierto")
        self.assertEqual(first["eventos"][0]["volumen_relativo"], 1.5)

    def test_prefix_equal_and_confirmation_later(self):
        previous = self.evaluate(64)
        full = self.evaluate(90)
        self.assertEqual(full["eventos"][:1], previous["eventos"])
        self.assertEqual(full["eventos"][1]["tipo"], "rebote_tecnico")
        self.assertEqual(full["eventos"][1]["fecha"], self.d[64])

    def test_below_candidate_close_invalidates(self):
        self.p[self.d[64]] = (89.99, 2000)
        self.assertEqual([x["tipo"] for x in self.evaluate(65)["eventos"]],
                         ["estres_candidato", "invalidado"])

    def test_tenth_session_inclusive_and_expiry(self):
        for day in self.d[64:74]:
            self.p[day] = (90, 1000)
        self.assertEqual(self.evaluate(73)["estado"], "candidato_abierto")
        self.assertEqual(self.evaluate(74)["eventos"][-1]["tipo"], "expirado")
        self.p[self.d[73]] = (92, 1000)
        self.assertEqual(self.evaluate(74)["eventos"][-1]["tipo"], "rebote_tecnico")

    def test_bad_row_resets_and_never_uses_an_old_close_as_current(self):
        self.p[self.d[64]] = (float("nan"), 1000)
        result = self.evaluate(65)
        self.assertEqual(result["estado"], "dato_actual_ausente")
        self.assertEqual(result["eventos"][-1]["tipo"], "interrumpido_por_dato")
        self.assertIsNone(self.evaluate(66)["candidato_abierto"])
        self.assertEqual(self.evaluate(66)["estado"], "calentamiento")

    def test_requires_volume_and_daily_change(self):
        self.p[self.d[63]] = (90, 1499)
        self.assertFalse(self.evaluate(64)["eventos"])
        self.p[self.d[63]] = (90, 1500)
        self.p[self.d[62]] = (91, 1000)
        self.assertFalse(self.evaluate(64)["eventos"])

    def test_calendar_holiday_and_early_close(self):
        self.assertEqual(calendario(date(2026, 11, 25), date(2026, 11, 29)),
                         ["2026-11-25", "2026-11-27"])
        with self.assertRaises(ValueError):
            calendario(date(2025, 12, 31), date(2026, 1, 3))

    def test_time_cut_rejects_provisional_close(self):
        before = datetime.fromisoformat("2026-11-27T17:59:59+00:00")
        after = datetime.fromisoformat("2026-11-27T18:00:00+00:00")
        self.assertEqual(ultimo_cierre(before), date(2026, 11, 25))
        self.assertEqual(ultimo_cierre(after), date(2026, 11, 27))
        with self.assertRaises(ValueError):
            ultimo_cierre(before.replace(tzinfo=None))

    def test_calendar_rejects_extras(self):
        with self.assertRaises(ValueError):
            evaluar(self.d[:64], self.p)

    def test_csv_refuses_unadjusted_and_mixed_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "in.csv"
            header = "date,close,volume,symbol,source,price_basis\n"
            unadjusted = "2026-01-02,80,900,SPY,X,raw\n"
            adjusted = "2026-01-02,80,900,SPY,X,dividend_and_split_adjusted\n"
            file.write_text(header + unadjusted)
            with self.assertRaisesRegex(ValueError, "ajustado"):
                cargar(file, "2026-01-02", "2026-01-03")
            file.write_text(header + adjusted + "2026-01-03,81,901,SPY,Y,dividend_and_split_adjusted\n")
            with self.assertRaisesRegex(ValueError, "única fuente"):
                cargar(file, "2026-01-02", "2026-01-03")
            file.write_text(header + adjusted)
            self.assertEqual(cargar(file, "2026-01-02", "2026-01-03"),
                             ({"2026-01-02": (80, 900)}, "X"))


if __name__ == "__main__":
    unittest.main()
