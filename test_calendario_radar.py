import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from calendario_radar import independent_close, last_closed_day

# The integration fixture supplies Yahoo-shaped frames without a network call.
with patch.dict(sys.modules, {"yfinance": unittest.mock.Mock()}):
    import radar_multiactivo as radar


def dt(s):
    return datetime.fromisoformat(s)


class Calendario(unittest.TestCase):
    def test_feriado_finde_y_ventana_distinta(self):
        for stamp, dia_gld, dia_btc in (
            ("2026-11-26T23:00:00+00:00", "2026-11-25", "2026-11-25"),
            ("2026-11-29T15:00:00+00:00", "2026-11-27", "2026-11-28"),
            ("2026-12-03T22:00:00+00:00", "2026-12-03", "2026-12-02"),
        ):
            with self.subTest(stamp=stamp):
                self.assertEqual(last_closed_day("GLD", dt(stamp)).isoformat(), dia_gld)
                self.assertEqual(last_closed_day("BTC-USD", dt(stamp)).isoformat(), dia_btc)

    def test_media_sesion_y_dst(self):
        for stamp, day in (
            ("2026-11-27T17:59:59+00:00", "2026-11-25"),
            ("2026-11-27T18:00:00+00:00", "2026-11-27"),
            ("2026-07-01T20:00:00+00:00", "2026-07-01"),
            ("2026-12-24T18:00:00+00:00", "2026-12-24"),
        ):
            self.assertEqual(last_closed_day("GLD", dt(stamp)).isoformat(), day)

    def test_btc_descarta_vela_abierta_y_exige_dia_anterior(self):
        prices = {date(2026, 11, 28): 100, date(2026, 11, 29): 96, date(2026, 11, 30): 1}
        cut = dt("2026-11-30T15:00:00+00:00")
        row = independent_close("BTC-USD", prices, cut)
        self.assertEqual((row["observed_day"], row["close_usd"], row["daily_change_pct"]),
                         ("2026-11-29", 96, -4.0))
        del prices[date(2026, 11, 28)]
        self.assertIsNone(independent_close("BTC-USD", prices, cut)["daily_change_pct"])

    def test_sin_dato_antiguo_y_fuera_de_calendario(self):
        cut = dt("2026-11-29T15:00:00+00:00")
        self.assertEqual(independent_close("GLD", {}, cut)["status"], "missing")
        rows = {date(2026, 11, 25): 300, date(2026, 11, 26): 999}
        result = independent_close("GLD", rows, cut)
        self.assertEqual((result["status"], result["observed_day"], result["close_usd"]),
                         ("stale", "2026-11-25", 300))
        self.assertEqual(independent_close("GLD", rows, dt("2029-01-03T21:00:00+00:00"))["status"],
                         "calendar_unverified")

    def test_yahoo_zona_incompatible_rechazada(self):
        for idx in (pd.DatetimeIndex(["2026-12-02"]), pd.DatetimeIndex(["2026-12-02"], tz="America/New_York")):
            with patch.object(radar.yf, "download", return_value=pd.DataFrame({"Close": [500]}, index=idx)):
                with self.assertRaises(ValueError):
                    radar.download_close("BTC-USD")

    def test_ranking_no_toma_btc_sin_completar_y_conserva_cierre_independiente(self):
        frames = {}
        for symbol in radar.ASSETS:
            is_btc = symbol == "BTC-USD"
            zone = "UTC" if is_btc else "America/New_York" if symbol == "GLD" else None
            idx = pd.date_range("2026-08-01", "2026-12-03", freq="D" if is_btc else "B", tz=zone)
            frames[symbol] = pd.DataFrame({"Close": range(100, 100 + len(idx))}, index=idx)
        with tempfile.TemporaryDirectory() as where, \
             patch.object(radar, "OUT", Path(where) / "output"), \
             patch.object(radar, "HISTORY", Path(where) / "history"), \
             patch.object(radar, "get_reference_date", return_value=date(2026, 12, 3)), \
             patch.object(radar.yf, "download", side_effect=lambda ticker, **kwargs: frames[ticker]), \
             patch.object(radar, "datetime", wraps=datetime) as clock:
            clock.now.return_value = dt("2026-12-03T22:00:00+00:00")
            radar.main()
            out = json.loads((radar.OUT / "radar_multiactivo.json").read_text())
            self.assertEqual(out["coverage"]["valid"], 19)
            self.assertNotIn("BTC-USD", {row["symbol"] for row in out["assets"]})
            self.assertEqual(out["independent_daily_closes"]["BTC-USD"]["observed_day"], "2026-12-02")
            self.assertEqual(out["independent_daily_closes"]["GLD"]["observed_day"], "2026-12-03")
            self.assertIn("Día esperado", (radar.OUT / "radar_multiactivo.md").read_text())


if __name__ == "__main__":
    unittest.main()
