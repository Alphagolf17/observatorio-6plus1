import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone

from cftc_btc_tff import CODE, DATE, KEYS, report, context, markdown
from unittest.mock import patch

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
# Valores contrastados con los dos informes HTML de CFTC.
ROWS = [{DATE: d, "cftc_contract_market_code": CODE, **dict(zip(KEYS, values))}
        for d, values in (("2026-12-16T00:00:00.000", (20669, 6465, 9407, 2117)),
                          ("2026-12-14T00:00:00.000", (18931, 5583, 8272, 2122)))]

class TestCFTC(unittest.TestCase):
    def test_cli_frozen_html_values(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "rows.json"
            path.write_text(json.dumps(ROWS))
            result = json.loads(subprocess.check_output(
                [sys.executable, str(Path(__file__).with_name("cftc_btc_tff.py")), "--input", str(path)]
            ))
        self.assertIsNone(result["publication_at_utc"])
        self.assertIsNone(result["captured_at_utc"])
        self.assertIsNotNone(result["replayed_at_utc"])
        self.assertEqual(result["capture_mode"], "local_replay")
        self.assertEqual([o["net_contracts"] for o in result["observations"]], [-2942, -2689])
        self.assertEqual([o["net_pct_open_interest"] for o in result["observations"]], [-14.2339, -14.2042])

    def test_reject_contracts_dates_and_counts(self):
        for key, value in (("cftc_contract_market_code", "133742"),
                           (DATE, ROWS[1][DATE]), (DATE, "2026-12-20"),
                           (KEYS[0], 0), (KEYS[3], 20000), (KEYS[2], "4.5")):
            with self.subTest(key=key, value=value):
                data = copy.deepcopy(ROWS)
                data[0][key] = value
                with self.assertRaises(ValueError):
                    report(data, NOW)

    def test_context_two_observations_and_absence(self):
        data = {**report(ROWS,NOW),"capture_mode":"live_api"}
        with patch("cftc_btc_tff.fetch_report",return_value=data) as fetch:
            text = "\n".join(context())
        fetch.assert_called_once_with()
        for fragment in ("2026-12-16", "2026-12-14", "-2942", "-2689", "-14.2339",
                         "-253 contratos", "no flujos", "publicación no acreditadas"):
            self.assertIn(fragment,text)
        with patch("cftc_btc_tff.fetch_report",side_effect=ValueError("detalle interno")):
            text = "\n".join(context())
            self.assertIn("Sin verificar",text)
            self.assertNotIn("detalle interno",text)
        with self.assertRaises(ValueError):
            markdown({**data,"capture_mode":"local_replay"})


if __name__ == "__main__":
    unittest.main()
