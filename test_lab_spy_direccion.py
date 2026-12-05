from datetime import date, timedelta
from io import StringIO
import unittest

from lab_spy_direccion import evaluate, paired_metrics, parse_pre_reserve, rule_at


HEADER = "date,open,close,symbol,price_basis\n"


class PilotTests(unittest.TestCase):
    def test_rule_uses_no_future_price(self):
        rows = [(None, 1, i + 1) for i in range(20)] + [(None, 1, 5000)]
        self.assertTrue(rule_at(rows, 19))
        rows[20] = (None, 1, -99999)
        self.assertTrue(rule_at(rows, 19))

    def test_reserve_prices_are_never_interpreted(self):
        lines = [HEADER]
        start = date(2018, 1, 1)
        for i in range(6 * 365 + 1):
            d = start + timedelta(days=i)
            if d >= date(2024, 1, 1):
                break
            lines.append(f"{d},10,{8 + i % 5},SPY,dividend_and_split_adjusted\n")
        result = evaluate(StringIO("".join(lines) + "2024-01-02,NO-LEER\n"))
        self.assertFalse(result["reserve_scored"])
        self.assertEqual(result["crossing_reserve_not_scored"], 1)
        self.assertLess(result["folds"][-1]["last_signal"], "2023-12-31")

    def test_paired_metrics_compare_same_cases(self):
        m = paired_metrics([(True, True), (False, False), (True, False), (False, True)])
        self.assertEqual((m["both_correct"], m["rule_only_correct"], m["baseline_only_correct"],
                          m["neither_correct"]), (1, 1, 1, 1))
        self.assertEqual(m["rule_balanced_accuracy"], 0.5)
        self.assertEqual(m["accuracy_rule_minus_baseline"], 0.0)

    def test_unsuitable_input_stops(self):
        for row in ["2019-01-01,10,11,QQQ,dividend_and_split_adjusted\n",
                    "2019-01-01,10,nan,SPY,dividend_and_split_adjusted\n"]:
            with self.assertRaises(ValueError):
                parse_pre_reserve(StringIO(HEADER + row + "2024-01-02,ignored\n"))

    def test_requires_reserve_boundary(self):
        with self.assertRaisesRegex(ValueError, "comienza la reserva"):
            parse_pre_reserve(StringIO(HEADER + "2019-01-01,10,11,SPY,dividend_and_split_adjusted\n"))
