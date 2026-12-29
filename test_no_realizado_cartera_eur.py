import unittest
from datetime import date
from decimal import Decimal as D
from cobertura_cartera_eur import MarcaEUR
from concentracion_cartera_eur import PosicionEUR
from fifo_cartera_eur import OperacionNeta, reconstruir_fifo
from no_realizado_cartera_eur import CosteFIFO, no_realizado

DIA = date(2026, 1, 7)
CORTE = date(2026, 1, 6)
ISINS = ["XX0000000001", "XX0000000002", "XX0000000003"]
UNIVERSO = {k: "XETR" for k in ISINS}


def p(i, precio, cantidad="2", mic="XETR", moneda="EUR", tipo="ultima_operacion", dia=DIA):
    return PosicionEUR(MarcaEUR(ISINS[i], mic, moneda, dia, tipo), D(cantidad), D(precio))


def coste(i, importe, cantidad="2", corte=CORTE):
    isin = ISINS[i]
    op = OperacionNeta("op", isin, CORTE, 1, "compra", D(cantidad), -D(importe), "EUR", True)
    r = reconstruir_fifo(isin, [op], saldo_apertura_cero=True, libro_completo=True,
                         sin_eventos_no_modelados=True)
    return CosteFIFO(r, corte)


class TestNoRealizado(unittest.TestCase):
    def setUp(self):
        self.pos = [p(j, q) for j, q in enumerate(["10", "20", "30"])]
        self.costes = {ISINS[i]: coste(i, q) for i, q in enumerate(["19", "42", "60"])}

    def calcular(self, pos=None, costes=None):
        return no_realizado(UNIVERSO, self.pos if pos is None else pos,
                            self.costes if costes is None else costes, sesion=DIA)

    def test_completo_y_signos(self):
        r = self.calcular()
        self.assertEqual(r["estado"], "indicativo_completo")
        self.assertEqual(r["total"], dict(valor_eur=D(120), coste_eur=D(121), no_realizado_eur=D(-1)))
        self.assertEqual([x["no_realizado_eur"] for x in r["por_isin"]], [D(1), D(-2), D(0)])

    def test_coste_faltante_cantidad_y_corte(self):
        for c, estado in [(None, "sin_coste"), (coste(2,"60","3"), "cantidad_distinta"),
                          (coste(2,"60",corte=date(2026,1,8)), "coste_posterior"),
                          (coste(1,"60"), "identidad_distinta")]:
            mapa = dict(self.costes)
            mapa[ISINS[2]] = c
            r = self.calcular(costes=mapa)
            self.assertEqual(r["estado"],"parcial")
            self.assertEqual(r["pares_comparables"],2)
            self.assertEqual(r["por_isin"][-1]["estado"],estado)
            self.assertIsNone(r["por_isin"][-1]["no_realizado_eur"])
            self.assertIsNone(r["total"])
            self.assertEqual(r["subtotal_comparable"]["no_realizado_eur"],D(-1))

    def test_marca_incompatible_o_ausente(self):
        for pos in [self.pos[:2],self.pos[:2]+[p(2,"30",mic="XNAS")],
                    self.pos[:2]+[p(2,"30",moneda="USD")],
                    self.pos[:2]+[p(2,"30",tipo="indicativo")],
                    self.pos[:2]+[p(2,"30",dia=CORTE)]]:
            r=self.calcular(pos=pos)
            self.assertIsNone(r["total"])
            self.assertEqual(r["por_isin"][-1]["estado"], "marca_no_valida")
        self.assertIsNone(self.calcular(pos=[])["subtotal_comparable"])

    def test_coste_invalido(self):
        mapa=dict(self.costes)
        mapa[ISINS[2]]=CosteFIFO(dict(instrumento=ISINS[2], cantidad_restante=D(2),
                                     coste_restante_eur=D("NaN")),CORTE)
        r=self.calcular(costes=mapa)
        self.assertIsNone(r["total"])
        self.assertEqual(r["por_isin"][-1]["estado"],"coste_no_valido")


if __name__ == "__main__":
    unittest.main()
