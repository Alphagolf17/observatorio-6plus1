import unittest
from datetime import date
from decimal import Decimal
from cambio_valoracion_eur import atribuir_cambio
from concentracion_cartera_eur import PosicionEUR
from cobertura_cartera_eur import MarcaEUR

D = Decimal
INICIO = date(2026, 1, 7)
FIN = date(2026, 1, 8)
ISINS = ["XX0000000001", "XX0000000002", "XX0000000003"]
UNIVERSO = {k: "XETR" for k in ISINS}


def p(i, dia, precio, cantidad="2", mic="XETR", moneda="EUR", tipo="ultima_operacion"):
    return PosicionEUR(MarcaEUR(ISINS[i], mic, moneda, dia, tipo), D(cantidad), D(precio))


class TestCambio(unittest.TestCase):
    def setUp(self):
        self.a = [p(j, INICIO, q) for j, q in enumerate(["10", "20", "30"])]
        self.b = [p(j, FIN, q) for j, q in enumerate(["11", "19", "30"])]

    def calcular(self, b, a=None):
        return atribuir_cambio(UNIVERSO, self.a if a is None else a, b,
                               sesion_inicio=INICIO, sesion_fin=FIN)

    def test_completo_y_signos(self):
        r = self.calcular(self.b)
        self.assertEqual(r["estado"], "indicativo_completo")
        self.assertEqual(r["pares_comparables"], 3)
        self.assertEqual([x["cambio_eur"] for x in r["contribuciones"]], [D(2), D(-2), D(0)])
        self.assertEqual(r["cambio_total_invertido_eur"], D(0))
        self.assertEqual(r["cambio_total_invertido_eur"], r["cambio_subconjunto_comparable_eur"])

    def test_falta_o_marca_incompatible(self):
        for b in [self.b[:2], self.b[:2] + [p(2, INICIO, "30")],
                  self.b[:2] + [p(2, FIN, "30", mic="XNAS")],
                  self.b[:2] + [p(2, FIN, "30", moneda="USD")],
                  self.b[:2] + [p(2, FIN, "30", tipo="indicativo")]]:
            r = self.calcular(b)
            self.assertEqual(r["estado"], "parcial")
            self.assertEqual(r["pares_comparables"], 2)
            self.assertEqual(r["contribuciones"][-1]["estado"], "marcas_no_comparables")
            self.assertIsNone(r["cambio_total_invertido_eur"])
        self.assertIsNone(self.calcular([])["cambio_subconjunto_comparable_eur"])

    def test_cantidad_y_tipo_distintos(self):
        r = self.calcular([self.b[0], p(1, FIN, "19", "3"), p(2, FIN, "30", tipo="cierre")])
        self.assertEqual([f["estado"] for f in r["contribuciones"]],
                         ["comparable", "cantidad_distinta", "tipo_distinto"])
        self.assertEqual(r["cambio_subconjunto_comparable_eur"], D(2))
        self.assertIsNone(r["cambio_total_invertido_eur"])

    def test_duplicados_y_sesiones(self):
        with self.assertRaises(ValueError):
            self.calcular(self.b + [self.b[0]])
        with self.assertRaises(ValueError):
            atribuir_cambio(UNIVERSO, self.b, self.a, sesion_inicio=FIN, sesion_fin=INICIO)

    def test_cierre_homogeneo(self):
        a = [p(j, INICIO, "1.25", "0.37", tipo="cierre") for j in range(3)]
        b = [p(j, FIN, "1.36", "0.37", tipo="cierre") for j in range(3)]
        r = self.calcular(b, a)
        self.assertEqual(r["cambio_total_invertido_eur"], D(".1221"))


if __name__ == "__main__":
    unittest.main()
