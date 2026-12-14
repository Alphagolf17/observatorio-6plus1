from datetime import date
from decimal import Decimal
import unittest

from benchmark_spyl_eur import Sesion
from cobertura_cartera_eur import MarcaEUR, cobertura

DAY = date(2026, 12, 11)
OTHER = date(2026, 12, 10)
A, B, C = "DE0000000011", "DE0000000029", "DE0000000037"


class TestCobertura(unittest.TestCase):
    def test_isin_exacto_y_fecha_antes_de_contar(self):
        rows = [MarcaEUR(A, "XETR", "EUR", DAY, "cierre"),
                MarcaEUR(B, "XETR", "EUR", OTHER, "cierre"),
                MarcaEUR("DE0000000045", "XETR", "EUR", DAY, "ultima_operacion")]
        result = cobertura({A: "XETR", B: "XETR", C: "XETR"}, rows, sesion=DAY,
                            referencia=Sesion(OTHER, Decimal("17")))
        self.assertEqual(result["marcas_presentes"], 1)
        self.assertEqual(result["estado_por_isin"], {A: "cierre", B: "otra_sesion", C: "sin_marca"})
        self.assertEqual(result["spyl_xetra"], "otra_sesion")

    def test_no_sustituye_ultimo_cruce_por_nav_ni_acepta_otra_plaza(self):
        rows = [MarcaEUR(A, "XETR", "EUR", DAY, "nav"),
                MarcaEUR(B, "XNAS", "USD", DAY, "ultima_operacion"),
                MarcaEUR(C, "XETR", "EUR", DAY, "ultima_operacion")]
        result = cobertura(dict.fromkeys((A, B, C), "XETR"), rows, sesion=DAY,
                            referencia=Sesion(DAY, Decimal("17")))
        self.assertEqual(result["marcas_presentes"], 1)
        self.assertEqual(result["estado_por_isin"],
                         {A: "tipo_no_observado", B: "otra_plaza_o_moneda", C: "ultima_operacion"})
        self.assertEqual(result["spyl_xetra"], "misma_sesion")

    def test_no_elige_entre_tipos_y_rechaza_benchmark_incorrecto(self):
        marks = [MarcaEUR(A, "XETR", "EUR", DAY, t) for t in ("cierre", "ultima_operacion")]
        result = cobertura({A: "XETR"}, marks, sesion=DAY, referencia=Sesion(DAY, Decimal("17"), mic="XNAS"))
        self.assertEqual(result["estado_por_isin"][A], "marca_no_seleccionada")
        self.assertEqual(result["spyl_xetra"], "referencia_no_valida")


if __name__ == "__main__":
    unittest.main()
