"""Escenarios contables sin red. Ejercicios de 52/53 semanas y calendarios fiscales."""
from datetime import date
import unittest

import finanzas_ia as f

DAY = date(2026,12,24)
PRICE = {"split_dates":[], "raw_close":99}


def sample(symbol="MU"):
    facts = {}
    for i, (start,end,filed,form,cfo,capex,eps) in enumerate((
        ("2025-01-01","2025-12-31","2026-02-01","10-K",120,55,9),
        ("2025-01-01","2025-09-30","2026-10-25","10-Q",65,35,6),
        ("2026-01-01","2026-09-30","2026-10-25","10-Q",95,65,8),
        ("2026-07-01","2026-09-30","2026-10-25","10-Q",20,15,2),
        ("2026-01-01","2026-12-23","2026-12-24","10-K",6000,300,150),
    )):
        for tag, value, unit in [(f.CFO,cfo,"USD"),(f.PPE,capex,"USD"),(f.EPS,eps,"USD/shares"),(f.SHARES,10,"shares")]:
            rows = facts.setdefault(tag,{"units":{unit:[]}})["units"][unit]
            rows.append(dict(start=start,end=end,filed=filed,form=form,val=value,
                             accn="0000000000-26-00000"+str(1 if i in (1,2,3) else i),
                             fp="FY" if form=="10-K" else "Q3"))
    return {"cik":f.CIK[symbol],"facts":{"us-gaap":facts}}


class FinancialTests(unittest.TestCase):
    def test_ttm_not_quarter_plus_cumulative_and_exclude_same_day(self):
        r=f.analyze("MU",sample(),DAY,PRICE)
        self.assertEqual((r["days"],r["cfo"],r["capex"],r["fcf"]),(365,150,85,65))
        self.assertEqual(r["fcf_per_share"],6.5)
        self.assertEqual(r["pe"]["0"],9)
        self.assertAlmostEqual(r["pe"]["70"],30)
        self.assertIsNone(r["long_term_debt_incl_current"])
        self.assertIsNone(r["operating_margin_pct"])
        self.assertIsNone(f.stress(20,-1))
        self.assertIsNone(f.stress(20,0))

    def test_missing_annual_tag_only_ytd_and_conflict_withdrawn(self):
        data=sample()
        tag=data["facts"]["us-gaap"][f.PPE]["units"]["USD"]
        tag.pop(0)
        result=f.analyze("MU",data,DAY,PRICE)
        self.assertEqual(result["fiscal_ytd"]["fcf"],30)
        self.assertNotIn("pe",result)
        tag.append(dict(tag[1],val=900))
        with self.assertRaises(f.Missing):
            f.analyze("MU",data,DAY,PRICE)

    def test_signed_negative_fcf_and_identity(self):
        data=sample()
        data["facts"]["us-gaap"][f.PPE]["units"]["USD"][2]["val"]=300
        self.assertLess(f.analyze("MU",data,DAY,PRICE)["fcf"],0)
        with self.assertRaises(f.Missing):
            f.analyze("ORCL",data,DAY,PRICE)
        with self.assertRaises(f.Missing):
            f.analyze("MU",data,date(2027,9,1),PRICE)

    def test_split_adjusts_per_share_only_and_no_unverified_multiple(self):
        data=sample("SNDK")
        r=f.analyze("SNDK",data,DAY,{**PRICE,"split_dates":["2026-11-20"]})
        self.assertEqual(r["fcf_per_share"],6.5/8)
        self.assertEqual(r["eps_proxy"],11/8)
        self.assertEqual(r["fcf"],65)
        self.assertIsNone(f.analyze("SNDK",data,DAY,PRICE)["pe"])
        self.assertIsNone(f.analyze("MU",sample(),DAY,{**PRICE,"split_dates":["2026-11-06"]})["pe"])

    def test_annual_and_partial_coverage(self):
        public={"group":"ia","currency":"USD","latest":False,"rows":{"MU":PRICE},
                "completed_utc":"2026-12-24T22:00:00Z","reference":"2026-12-24"}
        def loader(cik):
            if cik != f.CIK["MU"]:
                raise TimeoutError
            return sample()
        r=f.run(public,loader)
        self.assertEqual(r["coverage"],1)
        self.assertIsNone(r["rows"]["MU"]["pe"])
        self.assertIn("20-F",r["rows"]["TSM"]["reason"])
        self.assertIn("1/10",str(f.markdown(r)))
        self.assertEqual(f.analyze("MU",sample(),date(2026,3,1),PRICE)["fcf"],65)
