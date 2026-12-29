import unittest
from datetime import datetime, timezone
from calendario_resultados_ia import run, parse_tsm, parse_asml, TSM, ASML

NOW = datetime(2026,12,29,5,tzinfo=timezone.utc)
# Ejemplos mínimos sintéticos, no copia de la página completa.
TSM_HTML = "<p>TSMC Fourth Quarter 2026 Earnings Conference will be held on Thursday, January 14, 2027, at 14:00 Taiwan time/ 1:00 Eastern Time</p>"
ASML_HTML = "<h2>Q4 2026</h2><p>Jan 27, 2027</p><p>Quarterly and full-year results</p>"


class EarningsCalendarTest(unittest.TestCase):
    def test_timezone_and_type(self):
        r = parse_tsm(TSM_HTML)
        self.assertEqual(r["scheduled_utc"], "2027-01-14T06:00:00+00:00")
        self.assertEqual(r["scheduled_madrid"], "2027-01-14T07:00:00+01:00")
        self.assertIsNone(r["actual_publication_utc"])
        self.assertEqual(r["event_type"], "earnings_conference")
        with self.assertRaises(ValueError):
            parse_tsm(TSM_HTML.replace("1:00 Eastern","2:00 Eastern"))

    def test_asml_date_only(self):
        r = parse_asml(ASML_HTML)
        self.assertEqual(r["date_announced"],"2027-01-27")
        self.assertIsNone(r["scheduled_utc"])
        self.assertIsNone(r["timezone_source"])

    def test_partial_and_manual_staleness(self):
        def loader(url):
            if url == ASML:
                raise OSError("403")
            return TSM_HTML
        self.assertEqual(run(NOW,loader)["status"],"partial")
        evidence = {"source":ASML,"period":"Q4 2026",
                    "event_type":"quarterly_and_full_year_results_date",
                    "date_announced":"2027-01-27","captured_utc":NOW.isoformat()}
        result = run(NOW,loader,evidence)
        self.assertEqual(result["coverage"],2)
        self.assertEqual(result["sources"]["ASML"]["status"],"manual_ir_evidence")
        self.assertEqual(result["events"][1]["scheduled_utc"],None)
        evidence["captured_utc"]="2026-12-20T05:00:00+00:00"
        self.assertEqual(run(NOW,loader,evidence)["coverage"],1)

    def test_past_and_ambiguity(self):
        result = run(datetime(2027,2,1,tzinfo=timezone.utc),
                     lambda url: TSM_HTML if url == TSM else ASML_HTML)
        self.assertEqual(result["coverage"],0)
        with self.assertRaises(ValueError):
            parse_asml(ASML_HTML+ASML_HTML.replace("Jan 27","Jan 28"))
