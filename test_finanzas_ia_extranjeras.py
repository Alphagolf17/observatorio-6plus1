from datetime import date
import unittest
from finanzas_ia_extranjeras import analyze


def sample(symbol="TSM"):
    tsm = symbol == "TSM"
    cik, currency, basis = (1046179, "TWD", "Taiwan-IFRS") if tsm else (937966, "EUR", "US-GAAP")
    annual = f"https://www.sec.gov/Archives/edgar/data/{cik}/000000000026000001/annual.htm"
    interim = f"https://www.sec.gov/Archives/edgar/data/{cik}/000000000026000002/interim.htm"
    common = dict(currency=currency, accounting=basis, unit="millions",
                  capex_definition="cash_purchases_ppe_gross")
    return dict(symbol=symbol,
        annual=dict(common, start="2025-01-01", end="2025-12-31", filed="2026-02-26",
                    form="6-K" if tsm else "20-F", source=annual, cfo="100", capex="60"),
        current_ytd=dict(common, start="2026-01-01", end="2026-09-30", filed="2026-11-13",
                         form="6-K", source=interim, cfo="120000", capex="70000", unit="thousands"),
        prior_ytd=dict(common, start="2025-01-01", end="2025-09-30", filed="2026-11-13",
                       form="6-K", source=interim, cfo="70", capex="40"))
REF = date(2026, 12, 24)


class ForeignFinanceTest(unittest.TestCase):
    def test_exact_local_currency_and_scale(self):
        for sym, currency in [("TSM","TWD"),("ASML","EUR")]:
            r = analyze(sample(sym), REF)
            self.assertEqual(r["currency"], currency)
            self.assertEqual(r["fcf_proxy"], "60.000")
            self.assertNotIn("pe", r)
            self.assertNotIn("fcf_per_share", r)

    def test_mixed_accounting_and_currency_rejected(self):
        for key,val in [("accounting","IASB-IFRS"),("currency","USD"),("form","20-F")]:
            data = sample()
            data["annual"][key] = val
            with self.assertRaises(ValueError):
                analyze(data, REF)

    def test_same_day_and_stale_rejected(self):
        for ref in [date(2026,11,13),date(2027,3,1)]:
            with self.assertRaises(ValueError):
                analyze(sample(), ref)

    def test_wrong_comparable_or_net_capex_rejected(self):
        for key,val in [("end","2025-06-30"),("source","https://example.com/"),("capex_definition","net_ppe"),("capex",-1)]:
            data = sample()
            data["prior_ytd"][key] = val
            with self.assertRaises(ValueError):
                analyze(data, REF)
