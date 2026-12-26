from datetime import date, datetime, timezone
from unittest import TestCase

from auditar_historico_ajustado import comparar_calendario, end_2025


class Calendar2025Test(TestCase):
    def test_carter_and_early_close(self):
        self.assertIsNone(end_2025(date(2025, 1, 9)))
        self.assertEqual(end_2025(date(2025, 7, 3)).hour, 17)
        self.assertEqual(end_2025(date(2025, 11, 28)).hour, 18)
        self.assertEqual(end_2025(date(2025, 12, 24)).hour, 18)
        self.assertIsNone(end_2025(date(2025, 12, 25)))
        with self.assertRaises(ValueError):
            end_2025(date(2024, 1, 1))

    def test_common_hole_and_non_session(self):
        stamp = datetime(2025, 1, 10, 23, tzinfo=timezone.utc)
        seen = {date(2025, 1, day) for day in (2, 3, 6, 7, 9, 10)}
        r = comparar_calendario({"SPY": seen, "QQQ": seen}, [stamp], now=stamp, year=2025)
        self.assertEqual(r["faltan_en_todos"], ["2025-01-08"])
        self.assertEqual(r["no_esperadas_por_simbolo"], {"SPY": ["2025-01-09"], "QQQ": ["2025-01-09"]})
        self.assertFalse(r["coincide"])
