import unittest
from datetime import datetime, timezone

import actividad_oficial as a
from calendario_tesoro import agenda_tesoro, ANNOUNCED
from test_calendario_tesoro import ANN, NOW


class OfficialTests(unittest.TestCase):
    def test_latest_per_kind_by_publication_not_meeting(self):
        def item(title, day, domain="www.federalreserve.gov"):
            return (f"<item><title>{title}</title><link>https://{domain}/newsevents/pressreleases/"
                    f"monetary202612{day}a.htm</link><pubDate>{day} Dec 2026 19:00:00 GMT</pubDate></item>")
        statement = "Federal Reserve issues FOMC statement"
        body = ("<rss><channel>" + item(statement, "09") + item(statement, "02")
                + item(statement, "31") + item(statement, "16", "example.org")
                + item("Minutes of the Board's discount rate meetings", "22")
                + item("Minutes of the Federal Open Market Committee, November", "03")
                + item("Economic projections from FOMC meeting", "09") + "</channel></rss>")
        data = a.releases(body, NOW)
        self.assertEqual(len(data["items"]), 3)
        text = str(a.fed(data))
        self.assertIn("09/12/2026 20:00", text)
        self.assertIn("03/12/2026 20:00", text)
        for day in ("02", "16", "22", "31"):
            self.assertNotIn("monetary202612" + day, text)

    def test_eastern_suffix_and_partial_window(self):
        def loader(table, day):
            if table == ANNOUNCED:
                return [dict(ANN, comp_auction_close_time="01:00 PM ET")]
            raise TimeoutError
        data = agenda_tesoro(NOW, 7, loader=loader)
        data["capturado_utc"] = NOW.isoformat()
        text = str(a.treasury(data))
        self.assertIn("parcial", text)
        self.assertIn("30/12/2026 19:00", text)
        data["capturado_utc"] = datetime(2026, 12, 30, 18, 30, tzinfo=timezone.utc).isoformat()
        self.assertNotIn(ANN["cusip"], str(a.treasury(data)))

    def test_cftc_stale_and_independent_failures(self):
        def loader(key):
            if key != "CFTC":
                raise TimeoutError("privado")
            return dict(captured_at_utc=NOW.isoformat(), source="https://example.org",
                        observations=[dict(position_date="2026-12-21", net_contracts=-5, open_interest_contracts=50),
                                      dict(position_date="2026-12-14", net_contracts=6)])
        lines = str(a.context(loader))
        self.assertIn("-11 desde", lines)
        self.assertEqual(lines.count("sin verificar"), 3)
        self.assertIn("Liquidez · sin verificar", lines)
        self.assertNotIn("privado", lines)
        stale = loader("CFTC")
        stale["captured_at_utc"] = "2027-01-21T23:00:00Z"
        self.assertIn("fuera de ventana", str(a.cftc(stale)))
