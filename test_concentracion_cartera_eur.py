import unittest
from datetime import date
from decimal import Decimal
from concentracion_cartera_eur import PosicionEUR, concentracion
from cobertura_cartera_eur import MarcaEUR

D = Decimal
DIA = date(2026, 1, 7)
ISINS = ["XX0000000001", "XX0000000002", "XX0000000003"]
UNIVERSO = {isin: "XETR" for isin in ISINS}


def posicion(i, precio, *, dia=DIA, mic="XETR", moneda="EUR", tipo="cierre"):
    return PosicionEUR(MarcaEUR(ISINS[i], mic, moneda, dia, tipo), D(1), D(precio))


class TestConcentracion(unittest.TestCase):
    def setUp(self):
        self.pos = [posicion(0, "50"), posicion(1, "30"), posicion(2, "20")]

    def prueba(self, pos, **kw):
        return concentracion(UNIVERSO, pos, sesion=DIA, **kw)

    def test_denominadores(self):
        r = self.prueba(self.pos, efectivo=D(100))
        self.assertEqual(r["estado"], "indicativo_completo")
        self.assertEqual(r["estado_efectivo"], "estimado")
        self.assertEqual(r["concentracion_invertido"],
                         dict(top1=D(".5"), top3=D(1), top5=D(1), hhi_activos=D(".38")))
        self.assertEqual(r["concentracion_total"]["top1"], D(".25"))
        self.assertEqual(r["concentracion_total"]["top3"], D(".5"))
        self.assertEqual(r["concentracion_total"]["hhi_activos"], D(".095"))
        self.assertEqual(r["hhi_total_incluido_efectivo"], D(".345"))
        self.assertEqual(r["peso_efectivo"], D(".5"))

    def test_no_inventar_caja(self):
        r = self.prueba(self.pos)
        self.assertEqual(r["estado_efectivo"], "ausente")
        self.assertIsNone(r["concentracion_total"])
        self.assertEqual(r["invertido_eur"], D(100))
        r = self.prueba(self.pos, efectivo=D(0), efectivo_confirmado=True)
        self.assertEqual(r["concentracion_total"], r["concentracion_invertido"])

    def test_incompleto(self):
        for p in [[], [self.pos[0]], self.pos[:2] + [posicion(2, 20, tipo="indicativo")],
                  self.pos[:2] + [posicion(2, 20, dia=date(2026, 1, 6))],
                  self.pos[:2] + [posicion(2, 20, mic="XNAS")],
                  self.pos[:2] + [posicion(2, 20, moneda="USD")]]:
            r = self.prueba(p, efectivo=D(100))
            self.assertEqual(r["estado"], "parcial")
            self.assertIsNone(r["concentracion_invertido"])
            self.assertIsNone(r["concentracion_total"])
            self.assertIsNone(r["total_eur"])

    def test_duplicado_y_valores_invalidos(self):
        for p in [self.pos + [self.pos[0]], [posicion(0, "-1")],
                  [posicion(0, "NaN")], [posicion(0, "0")]]:
            with self.assertRaises(ValueError):
                self.prueba(p)
        with self.assertRaises(ValueError):
            self.prueba(self.pos, efectivo=D(-1))

    def test_unico_instrumento_y_ultima_operacion(self):
        p = posicion(0, 25, tipo="ultima_operacion")
        r = concentracion({ISINS[0]: "XETR"}, [p], sesion=DIA, efectivo=D(75))
        self.assertEqual(r["concentracion_invertido"]["hhi_activos"], D(1))
        self.assertEqual(r["concentracion_total"]["hhi_activos"], D(".0625"))
        self.assertEqual(r["hhi_total_incluido_efectivo"], D(".625"))


if __name__ == "__main__":
    unittest.main()
