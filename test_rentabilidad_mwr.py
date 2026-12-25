import unittest
from datetime import date
from decimal import Decimal
from rentabilidad_mwr import Saldo, FlujoExterno, calcular_mwr


def saldo(dia, importe, moneda="EUR", verificado=True):
    return Saldo(date.fromisoformat(dia), Decimal(importe), moneda, verificado)


def flujo(dia, importe, moneda="EUR", conciliado=True):
    return FlujoExterno(date.fromisoformat(dia), Decimal(importe), moneda, conciliado)


class TestMWR(unittest.TestCase):
    def calcular(self, inicio, fin, flujos=(), completo=True):
        return calcular_mwr(inicio, fin, flujos, libro_completo=completo)

    def test_sin_flujos(self):
        for terminal, esperado in [("110", .1), ("80", -.2), ("100", 0)]:
            self.assertAlmostEqual(self.calcular(saldo("2025-01-01", "100"),
                saldo("2026-01-01", terminal)), esperado, places=10)

    def test_calendario_bisiesto(self):
        self.assertAlmostEqual(self.calcular(saldo("2024-01-01", "100"),
            saldo("2025-01-01", "110")), 1.1**(365/366)-1, places=10)

    def test_agrupa_y_acepta_inicio_cero(self):
        flujos = [flujo("2025-01-01", "40"), flujo("2025-01-01", "60"),
                  flujo("2026-01-01", "20")]
        self.assertAlmostEqual(self.calcular(saldo("2025-01-01", "0"),
            saldo("2026-01-01", "130"), flujos), .1, places=10)

    def test_retirada_unicidad_por_prefijos(self):
        flujos = [flujo("2026-01-01", "-20"), flujo("2026-01-01", "-10"),
                  flujo("2027-01-01", "60")]
        # -100, +30, -60, +201.6: XIRR exactamente 20%,
        # valor terminal calculado 100*1.2**3 -30*1.2**2 +60*1.2 =201.6.
        self.assertAlmostEqual(self.calcular(saldo("2025-01-01", "100"),
            saldo("2028-01-01", "201.60"), flujos), .2, places=10)

    def test_raices_multiples(self):
        # -100 +350x^365 -350x^730 +100x^1095 tiene tres raíces
        # positivas (x^365 = 1/2, 1, 2), equivalentes a r=100%, 0%, -50%.
        with self.assertRaisesRegex(ValueError, "Unicidad"):
            self.calcular(saldo("2025-01-01", "100"), saldo("2028-01-01", "100"),
                [flujo("2026-01-01", "-350"), flujo("2027-01-01", "350")])
        # Patrón más general (-100,+230,-200,+100) con prefijo positivo.
        with self.assertRaisesRegex(ValueError, "Unicidad"):
            self.calcular(saldo("2025-01-01", "100"), saldo("2028-01-01", "100"),
                [flujo("2026-01-01", "-230"), flujo("2027-01-01", "200")])

    def test_libro_y_moneda(self):
        a,b = saldo("2025-01-01","100"), saldo("2026-01-01","110")
        with self.assertRaises(ValueError): self.calcular(a,b,completo=False)
        for f in [flujo("2025-06-01","10","USD"), flujo("2025-06-01","10",conciliado=False),
                  flujo("2024-06-01","10"), flujo("2025-06-01","0.001")]:
            with self.assertRaises(ValueError): self.calcular(a,b,[f])
        with self.assertRaises(ValueError): self.calcular(a,saldo("2026-01-01","110",verificado=False))

    def test_raiz_no_acotada(self):
        with self.assertRaisesRegex(ValueError, "acotada"):
            self.calcular(saldo("2025-01-01","1"), saldo("2025-01-02","2"))

if __name__ == "__main__":
    unittest.main()
