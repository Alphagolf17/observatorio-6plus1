"""Pruebas offline de la evaluación por instante de registro."""
import json
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from auditar_registro_senales import auditar
import registro_senales as reg


class TestCierres(unittest.TestCase):
    def test_before_equal_after_early_close_dst_and_holiday(self):
        for stamp, first in (
            ("2026-11-06T07:07:33Z", "2026-11-06"),
            ("2026-11-06T21:00:00Z", "2026-11-09"),
            ("2026-11-06T23:15:00+01:00", "2026-11-09"),
            ("2026-11-26T14:00:00Z", "2026-11-27"),
            ("2026-11-27T17:59:59Z", "2026-11-27"),
            ("2026-11-27T18:00:00Z", "2026-11-30"),
            ("2026-07-01T20:00:00Z", "2026-07-02"),
            ("2026-12-24T18:00:00Z", "2026-12-28"),
        ):
            with self.subTest(stamp=stamp):
                self.assertEqual(reg.closing_window(reg.parse_time(stamp), 5)[0], first)
        with self.assertRaises(ValueError):
            reg.parse_time("2026-11-06T08:00:00")
        with self.assertRaises(ValueError):
            reg.closing_window(reg.parse_time("2029-01-03T08:00:00Z"), 5)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = "2026-11-05_5"
        self.stamp = "2026-11-06T07:07:33Z"
        self.photo = self.root / "senal_2026-11-05.json"
        reg.atomic_json(self.photo, {"recorded_at_utc": self.stamp, "signal_date": "2026-11-05"})
        self.legacy = self.root / "resultados.json"
        reg.atomic_json(self.legacy, {self.key: {
            "signal_date": "2026-11-05", "recorded_at_utc": self.stamp, "horizon_sessions": 5,
            "entry_date": "2026-11-09", "evaluation_date": "2026-11-16",
            "returns_pct_unadjusted": {"SPY": -2}}})
        self.prices = {s: {f"2026-11-{d:02}": 100 + i for i, d in enumerate((6, 9, 10, 11, 12, 13, 16))}
                       for s in reg.SYMBOLS}

    def test_missing_prices_and_not_yet_mature_are_distinct(self):
        del self.prices["QQQ"]["2026-11-10"]
        for day, expected in ((12, []), (16, [self.key])):
            rows, summary = reg.evaluate(self.root, self.prices, date(2026, 11, day))
            self.assertEqual(rows, {})
            self.assertEqual(summary["missing_price_windows"], expected)
            self.assertEqual(summary["pending"], 3 - len(expected))

    def test_legacy_and_v2_remain_immutable_and_auditor_rejects_shift(self):
        old = self.root / "old"
        old.mkdir()
        for src in (self.legacy, self.photo):
            (old / src.name).write_bytes(src.read_bytes())
        rows, summary = reg.evaluate(self.root, self.prices, date(2026, 11, 16))
        self.assertEqual(summary["comparison_v1"], {
            "legacy": 1, "common": 1, "different_entry": 1, "different_spy_sign": 1})
        self.assertEqual(rows[self.key]["entry_date"], "2026-11-06")
        self.assertEqual(rows[self.key]["evaluation_date"], "2026-11-13")
        self.assertEqual(rows[self.key]["returns_pct_unadjusted"]["SPY"], 5)
        path = self.root / reg.RESULTS_V2
        reg.atomic_json(path, rows)
        self.prices["SPY"]["2026-11-06"] = 200
        self.assertEqual(reg.evaluate(self.root, self.prices, date(2026, 11, 16))[0], rows)
        self.assertTrue(auditar(self.root, anterior=old)["ok"])
        self.assertTrue(auditar(self.root, version=1)["ok"])
        rows[self.key]["entry_date"] = "2026-11-09"
        reg.atomic_json(path, rows)
        self.assertFalse(auditar(self.root)["ok"])

    def test_daily_run_keeps_old_bytes_and_publishes_separate_summary(self):
        before = self.legacy.read_bytes(), self.photo.read_bytes()
        out = self.root / "output"
        stamp = "2026-11-17T08:00:00+00:00"
        reg.atomic_json(out / "radar_6plus1.json", {
            "generated_at_utc": stamp, "signals": [{}] * 6,
            "risk_assessment": {"available_signals": 6, "traffic_light": "verde", "risk_score_0_100": 0},
            "market_data": {s: {"date": "2026-11-16"} for s in reg.SYMBOLS},
        })
        with patch.multiple(reg, OUT=out, DEST=self.root, utc_now=lambda: datetime.fromisoformat(stamp),
                            read_prices=self.prices.__getitem__):
            reg.main()
            reg.main()
        self.assertEqual(before, (self.legacy.read_bytes(), self.photo.read_bytes()))
        summary = json.loads((out / "registro_senales_resumen.json").read_text())
        self.assertEqual((summary["matured_outcomes"], summary["evaluation_version"]), (1, 2))
        self.assertFalse(summary["new_snapshot_created"])
        self.assertTrue(auditar(self.root, horizonte=5)["ok"])
