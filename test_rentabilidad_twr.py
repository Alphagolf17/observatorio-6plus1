import unittest
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D

from rentabilidad_twr import Flujo, Valoracion, calcular_twr


def marca(hora, total):
    return Valoracion(datetime(2026, 1, 7, hora, tzinfo=timezone.utc),
                      D(total), "EUR", "totales-mismo-criterio", True)


class PruebasTWR(unittest.TestCase):
    def setUp(self):
        self.inicio, self.fin = marca(9, 100), marca(16, 110)
        self.antes, self.despues = marca(12, 110), marca(12, 160)
        self.flujo = Flujo(self.antes.instante, D(50), "EUR", self.antes, self.despues)

    def test_sin_flujos(self):
        self.assertEqual(calcular_twr(self.inicio, self.fin, (), libro_completo=True), D(".1"))

    def test_encadena_ingreso_y_retiro(self):
        a, b = marca(14, 176), marca(14, 132)
        f = Flujo(a.instante, D(-44), "EUR", a, b)
        self.assertEqual(calcular_twr(self.inicio, marca(16, "145.2"), [self.flujo, f],
                                      libro_completo=True), D(".331"))

    def test_reconciliacion_y_zona(self):
        equivalente = replace(self.despues, instante=self.despues.instante.astimezone(
            timezone(timedelta(hours=1))))
        self.assertEqual(calcular_twr(self.inicio, marca(16, 160),
                         [replace(self.flujo, despues=equivalente)], libro_completo=True), D(".1"))
        with self.assertRaisesRegex(ValueError, "concilia"):
            calcular_twr(self.inicio, self.fin, [replace(self.flujo, importe=D(49))], libro_completo=True)

    def test_flujos_incompletos_y_valoracion_indicativa(self):
        for args in [(self.inicio, self.fin, [], False),
                     (self.inicio, replace(self.fin, verificada=False), [], True),
                     (self.inicio, self.fin, [replace(self.flujo, antes=None)], True)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                calcular_twr(*args[:3], libro_completo=args[3])

    def test_flujo_no_se_mueve_al_cierre_ni_admite_duplicados(self):
        for flows in [[replace(self.flujo, despues=marca(16, 160))],
                      [self.flujo, self.flujo], [None],
                      [replace(self.flujo, instante=self.inicio.instante)]]:
            with self.subTest(flows=flows), self.assertRaises(ValueError):
                calcular_twr(self.inicio, self.fin, flows, libro_completo=True)

    def test_rechaza_divisa_criterio_y_fecha_sin_zona(self):
        for fin in [replace(self.fin, moneda="USD"), replace(self.fin, criterio="otro"),
                    replace(self.fin, instante=self.fin.instante.replace(tzinfo=None)),
                    self.inicio]:
            with self.subTest(fin=fin), self.assertRaises(ValueError):
                calcular_twr(self.inicio, fin, [], libro_completo=True)
