"""Datos sintéticos. Sin consultas externas."""
from datetime import datetime, timedelta, timezone
from subprocess import TimeoutExpired
from unittest import TestCase
from unittest.mock import patch

import preapertura as pulse


NOW = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)


def chart(symbol="ES=F", last=99.0, now=NOW):
    times = [int(now.timestamp()) - 300 * n for n in range(13, -1, -1)]
    # La última barra acaba de empezar y nunca debe contar.
    closes = [100.] * 12 + [last, 200.]
    return {"chart": {"result": [{"meta": {"symbol": symbol}, "timestamp": times,
                                   "indicators": {"quote": [{"close": closes}]}}]}}


class PulseTests(TestCase):
    def test_completed_bars_only_and_basis_points(self):
        end, value = pulse.movement(chart(), "ES=F", NOW)
        self.assertAlmostEqual(value, -1)
        self.assertEqual(end.hour, 11)
        data = chart("^TNX", 4.12)
        data["chart"]["result"][0]["indicators"]["quote"][0]["close"][0] = 4.00
        self.assertAlmostEqual(pulse.movement(data, "^TNX", NOW)[1], 12)

    def test_late_future_wrong_and_nonfinite(self):
        bad = [chart(now=NOW - timedelta(hours=1)), chart(now=NOW + timedelta(minutes=5)),
               chart("NQ=F"), chart(last=None), chart(last=float("nan")), chart(last=False)]
        for data in bad:
            with self.subTest(data=data):
                self.assertIsNone(pulse.movement(data, "ES=F", NOW))

    def test_missing_bar_and_duplicate(self):
        for offset in (300, -60):
            data = chart()
            data["chart"]["result"][0]["timestamp"][3] += offset
            self.assertIsNone(pulse.movement(data, "ES=F", NOW))

    def test_delayed_tick_cannot_complete_its_own_bar(self):
        data = chart(now=NOW - timedelta(minutes=10))
        row = data["chart"]["result"][0]
        row["timestamp"].append(row["timestamp"][-1] + 85)
        row["indicators"]["quote"][0]["close"].append(700)
        end, value = pulse.movement(data, "ES=F", NOW)
        self.assertAlmostEqual(value, -1)
        self.assertEqual(end, NOW - timedelta(minutes=10))

    def test_partial_coverage_and_no_signal(self):
        def load(symbol):
            if symbol == "ES=F":
                return chart()
            raise TimeoutError("detalle interno")

        output = "\n".join(pulse.render(NOW, load))
        self.assertIn("cobertura 1/8", output)
        self.assertIn("-1,00 %", output)
        self.assertEqual(output.count("Sin dato reciente"), 7)
        self.assertNotIn("detalle interno", output)
        self.assertNotIn("verde", output)

    def test_unavailable_and_timeout(self):
        self.assertIn("cobertura 0/8", pulse.render(NOW, lambda symbol: {})[0])
        with patch("preapertura.subprocess.run", side_effect=TimeoutExpired("test", 10)):
            self.assertEqual(pulse.context(), ["Sin consulta intradía verificable."])
