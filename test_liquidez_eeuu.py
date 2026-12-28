"""Pruebas de las consultas descriptivas, sin usar la red."""
from datetime import datetime, timezone
import json
import unittest

import liquidez_eeuu as mod

NOW = datetime(2026, 12, 28, 19, tzinfo=timezone.utc)
PLAN = b"""<table><tr><td>12/14/2026 -<br>1/14/2027</td>
<td>The Desk plans to conduct approximately $1.4 billion in reinvestment purchases and an additional
approximately $2 billion in reserve management purchases over the noted monthly period.</td>
</tr></table>"""
XML = b"""<feed><title>DailyTreasuryYieldCurveRateData</title>
<entry><content><properties><NEW_DATE>2026-12-24T00:00:00</NEW_DATE>
<BC_2YEAR>5.09</BC_2YEAR><BC_5YEAR>4.99</BC_5YEAR><BC_10YEAR>5.03</BC_10YEAR>
</properties></content></entry></feed>"""
ROW = dict(operationId="test", auctionStatus="Results", operationDate="2026-12-28",
           settlementDate="2026-12-28", maturityDate="2026-12-29", closeTime="09:00",
           lastUpdated="2026-12-28 09:00:45", operationType="Repo", term="Overnight",
           totalAmtSubmitted=5000000, totalAmtAccepted=2000000,
           details=[dict(securityType="Treasury", amtAccepted=2000000)])
BILL = dict(ROW, operationType="Outright Bill Purchase", operationDirection="P",
            totalParAmtSubmitted="10000000", totalParAmtAccepted="3000000",
            details=[dict(inclusionIndicator="I", cusip="ABC", parAmountAccepted="3000000"),
                     dict(inclusionIndicator="E", cusip="DEF")])


def repo(*rows):
    return json.dumps({"repo":{"operations":rows}})


def bills(*rows):
    return json.dumps({"treasury":{"auctions":rows}})


class LiquidityTests(unittest.TestCase):
    def test_curve_signs_same_observation_only(self):
        data = mod.curve(XML,NOW)
        self.assertEqual((data["10y_5y_bp"], data["10y_2y_bp"]), (4, -6))
        for bad in (b"2026-12-29", b"2026-12-15", b"2026-12-26"):
            with self.assertRaises(ValueError):
                mod.curve(XML.replace(b"2026-12-24",bad),NOW)
        with self.assertRaises(ValueError):
            mod.curve(XML.replace(b"4.99",b"NaN"),NOW)

    def test_plan_requires_separate_components_and_active_window(self):
        self.assertEqual(mod.purchases(PLAN,NOW)["reserves_usd_m"],"2000")
        zero = PLAN.replace(b"an additional\napproximately $2 billion in", b"no")
        self.assertEqual(mod.purchases(zero,NOW)["reserves_usd_m"],"0")
        for bad in (PLAN.replace(b"billion",b"million"), PLAN*2, PLAN.replace(b"1/14/2027",b"12/20/2026")):
            with self.assertRaises(ValueError):
                mod.purchases(bad,NOW)

    def test_repo_windows_direction_and_zero(self):
        new = dict(ROW,operationId="other",closeTime="13:45",lastUpdated="2026-12-28 13:46:05",
                   totalAmtAccepted=0,details=[dict(securityType="Treasury",amtAccepted=0)])
        data = mod.results(repo(ROW,new,dict(ROW,operationType="Reverse Repo")),NOW,True)
        self.assertEqual([x["accepted_usd"] for x in data],[0,2000000])
        for bad in (repo(ROW,ROW),repo(dict(ROW,totalAmtAccepted=500)),
                    repo(dict(ROW,lastUpdated="2026-12-28 17:00:00")),repo(dict(ROW,totalAmtSubmitted=-1))):
            with self.assertRaises(ValueError):
                mod.results(bad,NOW,True)

    def test_bills_net_of_neither_sales_nor_repos(self):
        data = mod.results(bills(BILL,dict(BILL,operationDirection="S")),NOW,False)
        self.assertEqual(len(data),1)
        self.assertEqual(data[0]["accepted_usd"],3000000)
        with self.assertRaises(ValueError):
            mod.results(bills(dict(BILL,totalParAmtAccepted="5000000")),NOW,False)

    def test_report_independent_failure_no_guessed_split(self):
        def loader(url):
            if url == mod.REPO:
                raise TimeoutError("privado")
            return {mod.PLAN:PLAN,mod.BILLS:bills(BILL),mod.CURVE+"202612":XML}[url]
        output = "\n".join(mod.markdown(mod.run(NOW,loader)))
        self.assertIn("1.400 M USD de reinversión",output)
        self.assertIn("2.000 M USD para gestionar reservas",output)
        self.assertIn("3 M USD nominales",output)
        self.assertIn("Repos a un día · sin verificar",output)
        self.assertNotIn("privado",output)

    def test_new_year_without_current_month(self):
        def loader(url):
            if url == mod.CURVE+"202612":
                return XML.replace(b"2026-12-24", b"2026-12-31")
            raise TimeoutError
        output = "\n".join(mod.markdown(mod.run(NOW.replace(year=2027,month=1,day=1),loader)))
        self.assertIn("referencia anterior · 2026-12-31",output)
        self.assertNotIn("0 M USD",output)
