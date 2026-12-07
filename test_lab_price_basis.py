from datetime import date
from decimal import Decimal
import unittest

from lab_price_basis import (ADJUSTED, NOMINAL, CashDistribution,
                             distribution_cash_on, validate_price_series)


SPY_DEC_2022 = CashDistribution(date(2022, 12, 16), date(2023, 1, 31),
                                Decimal("1.781400"), "USD")


class PriceBasisTests(unittest.TestCase):
    def test_execution_rejects_adjusted_missing_or_mixed_basis(self):
        for bases in ([ADJUSTED], [NOMINAL, ADJUSTED], [], [""]):
            with self.subTest(bases=bases), self.assertRaises(ValueError):
                validate_price_series(bases, execution=True)
        self.assertEqual(validate_price_series([NOMINAL, NOMINAL], execution=True), NOMINAL)

    def test_adjusted_analytical_price_does_not_add_cash(self):
        self.assertEqual(validate_price_series([ADJUSTED]), ADJUSTED)
        with self.assertRaisesRegex(ValueError, "No se suman distribuciones"):
            distribution_cash_on(ADJUSTED, SPY_DEC_2022, day=SPY_DEC_2022.pay_date,
                                 entitled_shares=Decimal("1"), currency="USD")

    def test_nominal_distribution_is_not_cash_on_ex_date(self):
        for day in (SPY_DEC_2022.ex_date, date(2023, 1, 30), date(2023, 2, 1)):
            self.assertEqual(distribution_cash_on(NOMINAL, SPY_DEC_2022, day=day,
                             entitled_shares=Decimal("1"), currency="USD"), Decimal("0"))
        self.assertEqual(distribution_cash_on(NOMINAL, SPY_DEC_2022, day=SPY_DEC_2022.pay_date,
                         entitled_shares=Decimal("1"), currency="USD"), Decimal("1.781400"))

    def test_distribution_never_converts_currency_implicitly(self):
        with self.assertRaisesRegex(ValueError, "divisa"):
            distribution_cash_on(NOMINAL, SPY_DEC_2022, day=SPY_DEC_2022.pay_date,
                                 entitled_shares=Decimal("1"), currency="EUR")
