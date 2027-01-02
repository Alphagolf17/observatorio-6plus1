from datetime import datetime
import unittest
from unittest.mock import patch
from energia_eia import parse, run, SERIES

CAPTURE=datetime.fromisoformat("2027-01-02T14:00:00Z")


def page(code,weeks,release="12/30/2026", title=None):
    title=title or SERIES[code][0]
    rows = ["<tr>"+"".join(f"<th>{x}</th>" for x in
                          ("Week Of","Mon","Tue","Wed","Thu","Fri"))+"</tr>"]
    rows += ["<tr>"+"".join(f"<td>{x}</td>" for x in row)+"</tr>" for row in weeks]
    return (f"<html><title>{title}</title><table summary='{title}'>"+ "".join(rows)
            +"</table>"+(f"<p>Release Date: {release}</p>" if release else "")
            +"<p>Next Release Date: 1/6/2027</p></html>")


WTI=[["2026 Dec-21 to Dec-25","100","101","102","103",""],
     ["2026 Dec-28 to Jan- 1","99","98","","",""]]
BRENT=[["2026 Dec-21 to Dec-25","110","111","112","113",""],
       ["2026 Dec-28 to Jan- 1","","109","","",""]]


class EnergyTests(unittest.TestCase):
    def test_exact_week_dates_missing_not_imputed_and_release_not_publication(self):
        r=parse(page("RBRTE",BRENT),"RBRTE",CAPTURE)
        self.assertEqual(r["observations"],[{"date":"2026-12-24","value":"113"},
                                             {"date":"2026-12-29","value":"109"}])
        self.assertEqual(r["days_between_observations"],5)
        self.assertEqual(r["page_release_date"],"2026-12-30")
        self.assertIsNone(r["published_at_utc"])
        self.assertEqual(r["unit"],"USD/barril")
        r=parse(page("RWTC",[["2026 Dec-28 to Jan- 1","-1","1","","",""]],release=None),"RWTC",CAPTURE)
        self.assertEqual(r["observations"][0]["value"],"-1")
        self.assertIsNone(r["page_release_date"])

    def test_bad_identity_duplicate_and_future_abstention(self):
        for html in (page("RWTC",WTI,title="Other unit"),
                     page("RWTC",WTI+WTI),
                     page("RWTC",[["2026 Dec-28 to Jan- 2","1","2","","",""]]),
                     page("RWTC",[["2027 Jan- 4 to Jan- 8","1","2","","",""]]),
                     page("RWTC",[["2026 Dec-28 to Jan- 1","1","","","",""]]),
                     page("RWTC",WTI,release="01/06/2027")):
            with self.subTest(html=html[:100]),self.assertRaises(ValueError):
                parse(html,"RWTC",CAPTURE)

    def test_partial_coverage_and_no_asynchronous_spread(self):
        def loader(code):
            if code=="RWTC":
                return page(code,WTI),CAPTURE
            return page(code,BRENT),CAPTURE
        r=run(loader=loader)
        self.assertEqual(r["coverage"],2)
        self.assertEqual(r["same_date_difference"],{"date":"2026-12-29",
                                                   "brent_minus_wti_usd_per_barrel":"11"})
        r=run(loader=lambda code:(page(code,WTI if code=="RWTC" else BRENT[:1]),CAPTURE))
        self.assertEqual(r["coverage"],2)
        self.assertIsNone(r["same_date_difference"])
        def partial(code):
            if code=="RBRTE": raise OSError("private")
            return page(code,WTI),CAPTURE
        r=run(loader=partial)
        self.assertEqual(r["coverage"],1)
        self.assertEqual(r["series"]["RBRTE"]["status"],"unavailable")
        self.assertNotIn("private",str(r))
        self.assertIsNone(r["same_date_difference"])
