from datetime import datetime, timezone
import unittest

from agenda_macro import agenda_macro
from calendario_census import agenda_census

CAPTURA = datetime(2026, 12, 16, 9, tzinfo=timezone.utc)
HTML = """<h2><strong>Advance Monthly Retail Trade Report</strong></h2>
<table><tr><td>Data Month</td><td>Release Date at 8:30 am</td></tr>
<tr><td>November 2026</td><td>December 16, 2026</td></tr>
<tr><td>February 2027</td><td>March 16, 2027</td></tr>
<tr><td>March 2027</td><td>To be announced at a later date</td></tr></table>
<h2><strong>Monthly Retail Trade Report</strong></h2>
<table><tr><td>October 2026</td><td>December 16, 2026</td></tr></table>"""


class TestCensus(unittest.TestCase):
    def test_selects_advance_separates_reference_and_handles_dst(self):
        r = agenda_census(HTML, CAPTURA)
        self.assertEqual(r["periodos_sin_fecha_anunciada"], ["2027-03"])
        self.assertEqual([(e["periodo"], e["hora_programada_madrid"]) for e in r["eventos"]], [
            ("2026-11", "2026-12-16T14:30:00+01:00"),
            ("2027-02", "2027-03-16T13:30:00+01:00"),
        ])

    def test_unexpected_clock_and_expired_capture(self):
        with self.assertRaises(ValueError):
            agenda_census(HTML.replace("8:30", "9:30"), CAPTURA)
        with self.assertRaises(ValueError):
            agenda_census(HTML, CAPTURA.replace(year=2028))

    def test_agenda_keeps_other_sources_when_census_fails(self):
        r = agenda_macro(CAPTURA, 7, loaders={
            "census_ventas": lambda start, days: [agenda_census("", CAPTURA)],
            "bce": lambda start, days: [{"fuente": "oficial", "eventos": [
                {"hora_programada_utc": "2026-12-17T13:15:00+00:00"},
            ]}],
        })
        self.assertEqual(r["estado"], "parcial")
        self.assertEqual([e["origen"] for e in r["eventos"]], ["bce"])
