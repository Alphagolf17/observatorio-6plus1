import unittest
from datetime import date
from decimal import Decimal as D
from dataclasses import replace
from fifo_cartera_eur import Operacion, OperacionNeta, reconstruir_fifo

DIA = date(2026, 1, 7)
ID = "instrumento-sintetico"


def op(i, lado, q, bruto, fee="1"):
    return Operacion(f"op{i}", ID, DIA, i, lado, D(q), D(bruto), D(fee), "EUR", True)


class TestFIFO(unittest.TestCase):
    def calcular(self, ops, **kw):
        flags = dict(saldo_apertura_cero=True, libro_completo=True, sin_eventos_no_modelados=True)
        flags.update(kw)
        return reconstruir_fifo(ID, ops, **flags)

    def test_fracciones_varios_lotes(self):
        r = self.calcular([op(1,"compra","1.5","149"), op(2,"compra","1","119"),
                           op(3,"venta","2","259")])
        self.assertEqual(r["coste_compras_eur"], D(270))
        self.assertEqual(r["coste_vendido_eur"], D(210))
        self.assertEqual(r["neto_ventas_eur"], D(258))
        self.assertEqual(r["realizado_eur"], D(48))
        self.assertEqual(r["cantidad_restante"], D(".5"))
        self.assertEqual(r["coste_restante_eur"], D(60))
        self.assertEqual([x["cantidad"] for x in r["ventas"][0]["tramos_fifo"]],
                         [D("1.5"),D(".5")])

    def test_redondeo_conserva_coste(self):
        r = self.calcular([op(1,"compra","3","10","0"),
                           op(2,"venta","1","5","0"),op(3,"venta","1","5","0"),
                           op(4,"venta","1","5","0")])
        self.assertEqual(r["coste_vendido_eur"], D(10))
        self.assertEqual(r["coste_restante_eur"], D(0))
        self.assertEqual(r["realizado_eur"], D(5))
        self.assertEqual(sum(v["coste_eur"] for v in r["ventas"]),D(10))

    def test_perdida_y_comision_superior(self):
        r = self.calcular([op(1,"compra","1","4","1"),op(2,"venta","1","0.20","1")])
        self.assertEqual(r["neto_ventas_eur"], D("-.8"))
        self.assertEqual(r["realizado_eur"], D("-5.8"))

    def test_integridad_y_orden(self):
        a,b = op(1,"compra","1","10"),op(2,"venta","1","20")
        for kwargs in [dict(saldo_apertura_cero=False),dict(libro_completo=False),
                       dict(sin_eventos_no_modelados=False)]:
            with self.assertRaises(ValueError): self.calcular([a,b], **kwargs)
        for ops in [[b],[a,replace(b,secuencia=1)],[a,a],[a,replace(b,cantidad=D(2))],
                    [a,replace(b,fecha=None)],[a,replace(b,instrumento="otro")],
                    [a,replace(b,moneda="USD")],[a,replace(b,conciliada=False)],
                    [a,replace(b,comision_eur=D(".001"))]]:
            with self.assertRaises(ValueError): self.calcular(ops)

    def test_cantidad_exacta_fuera_precision_decimal_contexto(self):
        q = "0."+str(5**100).zfill(100)
        r = self.calcular([op(1,"compra",q,"10")])
        self.assertEqual(r["cantidad_restante"], D(q))
        self.assertEqual(r["lotes_restantes"][0]["cantidad"], D(q))

    def test_neto_documental_y_fuentes_mixtas(self):
        def neto(i,lado,q,flujo):
            return OperacionNeta(f"op{i}",ID,DIA,i,lado,D(q),D(flujo),"EUR",True)
        r = self.calcular([neto(1,"compra","1.5","-150"),
                           op(2,"compra","1","119"), neto(3,"venta","2","258")])
        self.assertEqual(r["realizado_eur"], D(48))
        self.assertEqual(r["coste_restante_eur"], D(60))
        self.assertEqual(r["fuentes_importe"],dict(bruto_comision_documental=1,
                                                  flujo_neto_documental=2))
        v = r["ventas"][0]
        self.assertEqual(v["fuente_importe"],"flujo_neto_documental")
        self.assertEqual([x["fuente_importe"] for x in v["tramos_fifo"]],
                         ["flujo_neto_documental","bruto_comision_documental"])

    def test_neto_ambiguo(self):
        for lado,flujo in [("compra","5"),("venta","-5"),("compra","0"),
                           ("venta","NaN"),("compra","-1.001")]:
            p = OperacionNeta("op2",ID,DIA,2,lado,D(1),D(flujo),"EUR",True)
            with self.assertRaises(ValueError):
                self.calcular([op(1,"compra","1","10"),p])

    def test_sin_ventas(self):
        r = self.calcular([op(1,"compra",".01","10")])
        self.assertEqual(r["realizado_eur"],D(0))
        self.assertEqual(r["coste_restante_eur"],D(11))


if __name__ == "__main__":
    unittest.main()
