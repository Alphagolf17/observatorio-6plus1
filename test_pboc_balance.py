from datetime import datetime, timezone
from unittest import TestCase

from pboc_balance import HOST, latest, observations, official_table_url


def row(*cells):
    return "<tr>" + "".join(f"<td>{value}</td>" for value in cells) + "</tr>"


def table(assets=("100.05", "101.25"), liabilities=None):
    if liabilities is None:
        liabilities = assets
    pad = lambda values: (*values, *([""] * (12 - len(values))))
    return "<table>" + "".join((
        row("Balance Sheet of Monetary Authority"),
        row("Unit: 100 Million Yuan"),
        row("项目 Item", *(f"2026.{m:02}" for m in range(1, 13))),
        row("总资产 Total Assets", *pad(assets)),
        row("总负债 Total Liabilities", *pad(liabilities)),
    )) + "</table>"


class PbocTests(TestCase):
    path = "/diaochatongjisi/attachDir/2026/03/20260303120010000.htm"

    def test_latest_month_and_local_unit(self):
        index = row("货币当局资产负债表<br>Balance Sheet of Monetary Authority", f'<a href="{self.path}">htm</a>')
        values = latest(2026, datetime(2026, 3, 5, tzinfo=timezone.utc),
                        lambda url: index if url.endswith("/index.html") else table())
        self.assertEqual(values["fuente"], HOST + self.path)
        self.assertEqual((values["periodo"], values["valor"], values["variacion_mes_anterior"]),
                         ("2026-02", "10125", "120"))
        self.assertIsNone(values["fecha_publicacion"])

    def test_rejects_source_on_other_host(self):
        index = row("Balance Sheet of Monetary Authority",
                    f'<a href="https://example.org{self.path}">htm</a>')
        with self.assertRaises(ValueError):
            official_table_url(index)

    def test_rejects_wrong_unit_or_unbalanced_values(self):
        sources = (table().replace("100 Million Yuan", "Billion Yuan"),
                   table(liabilities=("100.05", "101.24")),
                   table(liabilities=("100.05", "")))
        for source in sources:
            with self.subTest(source=source), self.assertRaises(ValueError):
                observations(source, 2026, "2026.03")

    def test_rejects_datapoint_in_current_month(self):
        with self.assertRaises(ValueError):
            observations(table(), 2026, "2026.02")
