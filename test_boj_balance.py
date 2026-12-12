import unittest
from datetime import date, datetime, timezone

from boj_balance import DIRECTORY, ORIGIN, releases, statement

BALANCE = date(2026, 11, 30)
RELEASE = date(2026, 12, 2)
CAPTURE = datetime(2026, 12, 12, tzinfo=timezone.utc)
LINK = f"{DIRECTORY}/2026/ac261130.htm"
ENTRY = (BALANCE, RELEASE, ORIGIN + LINK)


def index(link=LINK):
    return f"""<table><caption>Table : Bank of Japan Accounts (Every Ten Days) 2026</caption>
    <tbody><tr><td>Dec.&nbsp;2,&nbsp;2026</td><td><a href="{link}">November 30, 2026</a>
    </td></tr></tbody></table>"""


def table(name, total, unit="thousand yen"):
    return f"""<table><caption>{name} ({unit})</caption>
    <tbody><tr><th>Total</th><td>{total}</td></tr></tbody></table>"""


def report(assets="10,000", liabilities="10,000", unit="thousand yen"):
    return ("<h1>Bank of Japan Accounts (November 30, 2026)</h1>"
            + table("Assets", assets, unit)
            + table("Liabilities and Net Assets", liabilities))


class BOJBalanceTest(unittest.TestCase):
    def test_release_dates_and_balance(self):
        self.assertEqual(releases(index(), 2026, CAPTURE.date()), [ENTRY])
        self.assertEqual(releases(index(), 2026, BALANCE), [])
        result = statement(report(), ENTRY, CAPTURE)
        self.assertEqual(result["total_assets"], 10000)
        self.assertEqual(result["published_date_jst"], "2026-12-02")
        self.assertIsNone(result["published_at"])

    def test_invalid_source_rejected(self):
        with self.assertRaises(ValueError):
            releases(index(LINK.replace("1130", "1120")), 2026, CAPTURE.date())

    def test_invalid_statement_rejected(self):
        for body in (report(unit="million yen"), report(liabilities="10,001"),
                     report(assets=""), report().replace("November 30", "November 20")):
            with self.subTest(body=body), self.assertRaises(ValueError):
                statement(body, ENTRY, CAPTURE)
