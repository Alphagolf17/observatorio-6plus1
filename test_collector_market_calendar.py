from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

import collector


def payload(last, *, omit=()):
    # Serie sintética; días auténticos verificados independientemente del precio.
    # Incluye fin de semana y festivo para comprobar que se descartan.
    first = date(2026, 11, 16)
    return {"Time Series (Daily)": {
        (first + timedelta(days=i)).isoformat(): {
            "1. open": "100", "2. high": "101", "3. low": "99",
            "4. close": "100", "5. volume": "10",
        } for i in range((last-first).days+1)
        if first + timedelta(days=i) not in omit
    }}


class CollectorCalendarTest(TestCase):
    def collect(self, stamp, series, symbol):
        with patch.object(collector, "STAMP", stamp), \
                patch.object(collector, "SUMMARY", {"markets": {}}), \
                patch.object(collector, "ERRORS", []), \
                patch.object(collector, "fetch", return_value=series), \
                patch.object(collector, "save_csv") as save, \
                patch("builtins.print"):
            collector.market(symbol, "mock")
            return save.call_args.args[1], collector.SUMMARY["markets"][symbol], collector.ERRORS

    def test_christmas_fixture_all_markets(self):
        for symbol in collector.SYMBOLS:
            with self.subTest(symbol=symbol):
                rows, summary, warnings = self.collect("2026-12-26T14:52:17+00:00",
                    payload(date(2026, 12, 25)), symbol)
                self.assertEqual(summary["last_date"], "2026-12-24")
                self.assertIn(("2026-12-25", "día no negociable"),
                              {(r["date"], r["warning"]) for r in warnings})
                self.assertNotIn("2026-12-25", [r["date"] for r in rows])
                self.assertEqual(len(rows), 28)

    def test_before_early_close_and_future(self):
        rows, summary, warnings = self.collect("2026-12-24T17:59:59+00:00",
            payload(date(2026, 12, 25)), "SPY")
        self.assertEqual(summary["last_date"], "2026-12-23")
        self.assertIn(("2026-12-24", "sesión regular aún abierta o no iniciada"),
                      {(r["date"], r["warning"]) for r in warnings})
        self.assertIn(("2026-12-25", "fecha futura"),
                      {(r["date"], r["warning"]) for r in warnings})

    def test_latest_missing_or_unverified_fails_without_saving(self):
        for stamp, series in [
            ("2026-12-26T14:52:17+00:00", payload(date(2026, 12, 25), omit=(date(2026, 12, 24),))),
            ("2028-01-03T22:00:00+00:00", payload(date(2026, 12, 25))),
            ("2026-12-26T14:52:17", payload(date(2026, 12, 25))),
        ]:
            with patch.object(collector, "STAMP", stamp), patch.object(collector, "ERRORS", []), \
                    patch.object(collector, "SUMMARY", {"markets": {}}), \
                    patch.object(collector, "fetch", return_value=series), \
                    patch.object(collector, "save_csv") as save, patch("builtins.print"):
                with self.assertRaises(ValueError):
                    collector.market("SPY", "mock")
                save.assert_not_called()
                self.assertEqual(collector.SUMMARY["markets"], {})

    def test_exact_early_close_and_unknown_older_row(self):
        series = payload(date(2026, 12, 24))
        series["Time Series (Daily)"]["2025-12-24"] = series["Time Series (Daily)"]["2026-12-24"]
        rows, summary, warnings = self.collect("2026-12-24T18:00:00+00:00", series, "QQQ")
        self.assertEqual(summary["last_date"], "2026-12-24")
        self.assertIn(("2025-12-24", "calendario no verificado"),
                      {(r["date"], r["warning"]) for r in warnings})
        self.assertNotIn("2025-12-24", [r["date"] for r in rows])
