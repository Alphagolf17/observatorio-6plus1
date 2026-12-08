import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import analisis_rotacion as r


def asset(symbol, score, day):
    return {"symbol": symbol, "name": symbol, "date": day,
            "relative_vs_spy_pp": {"5": score, "20": score, "60": score}}


def universe(day, n=18):
    return {f"T{i:02}": asset(f"T{i:02}", 100 - i, day) for i in range(n)}


class Comparacion(unittest.TestCase):
    def setUp(self):
        self.prev = universe("2026-11-27")
        self.current = universe("2026-12-01")

    def test_altas_bajas_no_fingen_movimientos(self):
        del self.current["T00"]
        self.current["NEW"] = asset("NEW", 40, "2026-12-01")
        meta, current, previous = r.compare_snapshots(self.current, self.prev)
        self.assertEqual((meta["common_count"], meta["union_count"]), (17, 19))
        self.assertEqual((meta["added_symbols"], meta["missing_symbols"]), (["NEW"], ["T00"]))
        self.assertEqual(current, previous)
        self.assertNotEqual(r.ranking(self.current)["T01"], r.ranking(self.prev)["T01"])

    def test_cambio_real_y_empates_estables(self):
        self.current["T03"]["relative_vs_spy_pp"]["20"] = 100
        _, current, previous = r.compare_snapshots(self.current, self.prev)
        self.assertEqual((current["T00"], current["T03"], current["T01"]), (1, 1, 3))
        self.assertEqual(previous["T03"] - current["T03"], 3)

    def test_cobertura_insuficiente(self):
        for i in range(3):
            del self.current[f"T{i:02}"]
            self.current[f"NEW{i}"] = asset(f"NEW{i}", 50, "2026-12-01")
        meta, current, previous = r.compare_snapshots(self.current, self.prev)
        self.assertEqual(meta["status"], "insufficient_common_coverage")
        self.assertEqual((current, previous), ({}, {}))
        self.assertEqual(r.compare_snapshots(self.current, None)[0]["status"], "insufficient_history")

    def test_informe_conserva_rangos_absolutos_y_nulo_para_altas(self):
        del self.current["T00"]
        self.current["NEW"] = asset("NEW", 40, "2026-12-01")
        with tempfile.TemporaryDirectory() as where, \
             patch.object(r, "OUT", Path(where)), \
             patch.object(r, "EXPECTED_COVERAGE", 18), \
             patch.object(r, "load_snapshots", return_value={"2026-11-27": self.prev, "2026-12-01": self.current}):
            r.main()
            out = json.loads((r.OUT / "analisis_rotacion.json").read_text())
            assets = {x["symbol"]: x for x in out["assets"]}
            self.assertEqual((assets["T01"]["previous_rank_20"], assets["T01"]["rank_20"]), (2, 1))
            self.assertEqual(assets["T01"]["rank_change"], 0)
            self.assertIsNone(assets["NEW"]["rank_change"])
            self.assertEqual(out["comparison_status"], "available")
            self.assertEqual(out["persistence_basis"], "successive_complete_snapshots_not_exchange_sessions")

    def test_partial_snapshot_is_skipped_as_reference_but_breaks_streak(self):
        full = "2026-12-03"
        partial = "2026-12-04"
        later = "2026-12-07"
        photos = {full: universe(full, 20), partial: universe(partial, 19), later: universe(later, 20)}
        with tempfile.TemporaryDirectory() as where, patch.object(r, "OUT", Path(where)), \
             patch.object(r, "load_snapshots", return_value=photos):
            r.main()
            out = json.loads((r.OUT / "analisis_rotacion.json").read_text())
            self.assertEqual(out["previous_close_date"], full)
            self.assertEqual(out["excluded_partial_reference_dates"], [partial])
            self.assertEqual(out["rank_comparison"]["common_count"], 20)
            self.assertEqual(out["assets"][0]["consecutive_observations"], 1)
            photos.pop(later)
            r.main()
            out = json.loads((r.OUT / "analisis_rotacion.json").read_text())
            self.assertEqual(out["current_snapshot_status"], "partial_diagnostic")
            self.assertIsNone(out["assets"][0]["persistent_direction"])


if __name__ == "__main__":
    unittest.main()
