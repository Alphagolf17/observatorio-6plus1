"""Datos sintéticos en memoria. Nunca usa red, ficheros privados ni el registro."""
from datetime import date, datetime, timezone
import json
import subprocess
import unittest
from unittest.mock import Mock, patch

import opciones as o

DAY = date(2026, 12, 24)
NOW = datetime(2026, 12, 28, 17, tzinfo=timezone.utc)
META = dict(as_of=str(DAY), published_at="2026-12-24T21:30:00Z", underlying="SPX")


def stats(day=DAY, total=300, ratio="0.50"):
    volume = [dict(name="VOLUME", call=200, put=100, total=total)]
    name = "SPX + SPXW + SPXO"
    ratios = [dict(name=k + " PUT/CALL RATIO", value=ratio) for k in (name, "TOTAL")]
    payload = json.dumps({"optionsData": {name: volume, "SUM OF ALL PRODUCTS": volume, "ratios": ratios},
                          "selectedDate": str(day)})
    return "".join("<script>self.__next_f.push(" + json.dumps([1, chunk]) + ")</script>"
                   for chunk in (payload[:120], payload[120:]))


def data(url):
    if url == o.STATS.format(DAY):
        return stats()
    for symbol, first, last in [("VIX", 23, 18), ("VIX3M", 21, 20), ("SPX", 100, 103), ("SKEW", 135, 136)]:
        if url == o.HISTORY.format(symbol):
            column = "CLOSE" if symbol.startswith("VIX") else symbol
            return f"DATE,{column}\n12/23/2026,{first}\n12/24/2026,{last}\n12/28/2026,99999"
    raise AssertionError("URL desconocida")


class OptionsTests(unittest.TestCase):
    def test_calendar_holiday_and_rollover(self):
        dates = " ".join(o.calendar_lines(DAY))
        for d in ("2027-01-15", "2027-02-19", "2026-12-31 (4 sesiones)"):
            self.assertIn(d, dates)
        self.assertIn("2026-06-18", o.calendar_lines(date(2026, 6, 15))[0])
        self.assertIn("2027-06-17", o.calendar_lines(date(2027, 6, 15))[0])
        self.assertNotIn("2029", str(o.calendar_lines(date(2028, 12, 29))))

    def test_same_close_and_volume(self):
        text = "\n".join(o.panel(DAY, NOW, data))
        for item in ("0,900", "0,50", "136,00", "SPX subió", "sin estimación", "niveles sin verificar"):
            self.assertIn(item, text)
        self.assertNotIn("99999", text)

    def test_missing_stale_or_invalid_component(self):
        for bad in ("12/23/2026,20", "12/24/2026,NaN", "12/24/2026,0", "12/24/2026,1\n12/24/2026,2"):
            def loader(url):
                if "VIX3M" in url:
                    return "DATE,CLOSE\n" + bad
                if "SKEW" in url:
                    raise TimeoutError
                return data(url)
            text = "\n".join(o.panel(DAY, NOW, loader))
            self.assertIn("VIX/VIX3M · sin verificar", text)
            self.assertIn("total Cboe 0,50", text)

    def test_put_call_checks_selected_day_and_volume(self):
        for bad in (stats(day=DAY-o.DAY), stats(total=320), stats(ratio="0.53"), "<html></html>"):
            with self.assertRaises(ValueError):
                o.put_call(bad, DAY)

    def test_early_close_future_and_holiday(self):
        loader = Mock()
        for d in (DAY, DAY + o.DAY, date(2026, 12, 28)):
            o.panel(d, datetime(2026, 12, 24, 17, 59, tzinfo=timezone.utc), loader)
        loader.assert_not_called()
        self.assertIn("cierre histórico", str(o.panel(DAY, NOW + o.DAY, data)))

    def test_timeout_keeps_calendar(self):
        with patch("opciones.subprocess.run", side_effect=subprocess.TimeoutExpired("opciones", 20)):
            self.assertIn("sin verificar", str(o.context("sin fecha")))
            with patch("opciones.datetime", wraps=datetime) as clock:
                clock.now.return_value = NOW
                self.assertIn("2027-01-15", str(o.context(str(DAY))))

    def test_signed_delta_estimates_reject_unsigned_or_expiring_data(self):
        row = dict(expiry="2027-01-15", root="SPX", type="P", strike=4900, net_contracts=-100,
                   gamma_per_point=.001, delta_change_1d=.01, delta_change_1vol_pt=-.02)
        record = dict(META, basis="signed_dealer_estimate", spot=5000, source="https://example.org",
                      contracts=[row])
        line = o.sensitivities(record, DAY, NOW)
        for expected in ("-2.500", "-0.500", "+1.000"):
            self.assertIn(expected, line)
        for bad in (dict(basis="open_interest"), dict(contracts=[row, row]),
                    dict(contracts=[dict(row, expiry="2026-12-25")]), dict(contracts=[]),
                    dict(published_at="2026-12-30T12:00:00Z")):
            with self.assertRaises(ValueError):
                o.sensitivities({**record, **bad}, DAY, NOW)

    def test_collar_requires_current_report_and_ordered_strikes(self):
        record = dict(META, source=o.JPM, fund="JHEQX", short_put=4100, long_put=4800,
                      short_call=5200, expiry="2026-12-31")
        self.assertIn("4800", o.collar(record, DAY, NOW))
        for bad in (dict(expiry=str(DAY)), dict(short_call=4700), dict(as_of="2026-12-23"),
                    dict(source="https://am.jpmorgan.com.example.org"), dict(fund="OTHER")):
            text = o.supplemental_lines({"collar": {**record, **bad}}, DAY, NOW)
            self.assertIn("niveles sin verificar", str(text))
