import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from comparativa_spy_365d import main, read_prices

HEADER = "date,open,close,symbol,price_basis,source,currency\n"
CSV = HEADER + "".join(
    f"{day},100,100,QQQ,dividend_and_split_adjusted,Yahoo Finance via yfinance,USD\n"
    for day in ("2016-01-03", "2017-01-02", "2017-01-03", "2017-01-04")
)


class QQQTest(unittest.TestCase):
    def test_metadata(self):
        for bad in (CSV.replace("QQQ", "SPY"), CSV.replace("USD", "EUR"),
                    CSV.replace("Yahoo Finance via yfinance", "other"),
                    CSV.replace("dividend_and_split_adjusted", "nominal")):
            with patch.object(Path, "open", return_value=io.StringIO(bad)):
                with self.assertRaises(ValueError):
                    read_prices(Path("fixture"), "QQQ")
        with patch.object(Path, "open", return_value=io.StringIO(CSV)):
            self.assertEqual(len(read_prices(Path("fixture"), "QQQ")), 4)

    def test_qqq_cli_separate_output(self):
        with patch.object(sys, "argv", ["comparativa_spy_365d", "--symbol", "QQQ", "--prices", "cut.csv"]), \
                patch.object(Path, "open", return_value=io.StringIO(CSV)), \
                patch.object(Path, "mkdir"), patch.object(Path, "write_text", autospec=True) as write:
            main()
        self.assertEqual(write.call_args.args[0], Path("output/comparativa_qqq_365d.json"))
        self.assertEqual(json.loads(write.call_args.args[1])["instrument"], "QQQ")
        for args in (["--symbol", "QQQ"], ["--symbol", "QQQ", "--prices", "cut.csv",
                         "--output", "output/comparativa_spy_365d.json"]):
            with patch.object(sys, "argv", ["comparativa_spy_365d", *args]), \
                    patch("sys.stderr", new=io.StringIO()), self.assertRaises(SystemExit):
                main()

    def test_default_spy_unchanged(self):
        with patch.object(sys, "argv", ["comparativa_spy_365d"]), \
                patch.object(Path, "open", return_value=io.StringIO(CSV.replace("QQQ", "SPY")), autospec=True) as read, \
                patch.object(Path, "mkdir"), patch.object(Path, "write_text", autospec=True) as write:
            main()
        self.assertEqual(read.call_args.args[0], Path("historico_inicial/market_SPY_adjusted.csv"))
        self.assertEqual(write.call_args.args[0], Path("output/comparativa_spy_365d.json"))
        self.assertEqual(json.loads(write.call_args.args[1])["instrument"], "SPY")
