import csv
import io
import unittest
from datetime import datetime, timezone

from bce_balance_semanal import METADATA, normalize

CAPTURE = datetime(2026, 12, 11, 23, tzinfo=timezone.utc)


def payload(*observations, **metadata):
    output = io.StringIO()
    defaults = METADATA | metadata
    writer = csv.DictWriter(output, [*METADATA, "TIME_PERIOD", "OBS_VALUE"])
    writer.writeheader()
    for period, value in observations:
        writer.writerow(defaults | {"TIME_PERIOD": period, "OBS_VALUE": value})
    return output.getvalue()


class BCEBalanceTest(unittest.TestCase):
    def test_consecutive_normal_observations(self):
        result = normalize(payload(("2026-W49", "5891000"), ("2026-W48", "5917000")), CAPTURE)
        self.assertEqual(result["latest"]["total_assets"], 5891000)
        self.assertEqual(result["weekly_change"], -26000)
        self.assertEqual(result["unit"], "EUR millions")
        self.assertIsNone(result["latest"]["published_at"])
        self.assertFalse(result["point_in_time_history"])

    def test_skipped_week_is_not_weekly_change(self):
        result = normalize(payload(("2026-W49", "5891000"), ("2026-W47", "5923000")), CAPTURE)
        self.assertIsNone(result["weekly_change"])

    def test_invalid_values_rejected(self):
        for rows, meta in [
            ((("2026-W49", "5891000"), ("2026-W49", "5891000")), {}),
            ((("2026-W51", "5891000"),), {}),
            ((("2026-W49", "5891000"),), {"UNIT_MULT": "9"}),
            ((("2026-W49", "5891000"),), {"KEY": "other"}),
            ((("2026-W49", "5891000"),), {"OBS_STATUS": "M"}),
            ((("2026-W49", ""),), {}),
        ]:
            with self.subTest(rows=rows, meta=meta), self.assertRaises(ValueError):
                normalize(payload(*rows, **meta), CAPTURE)

    def test_summary_retains_full_query_as_default(self):
        from unittest.mock import patch
        import bce_balance_semanal as b
        from contexto_oficial import COMMANDS
        self.assertIn("--resumen", COMMANDS["Eurosistema"])
        for short, count in [(False, 4), (True, 2)]:
            data = payload(("2020-W48", "100"), ("2020-W49", "120"))
            with patch.object(b, "urlopen", return_value=io.BytesIO(data.encode())) as request:
                out = b.latest(summary=short)
            self.assertEqual(out["weekly_change"], 20)
            self.assertTrue(request.call_args.args[0].full_url.endswith("lastNObservations=" + str(count)))
