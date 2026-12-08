from datetime import date
from decimal import Decimal as D
import unittest

from benchmark_spyl_eur import Sesion, simular


class BenchmarkTests(unittest.TestCase):
    def run_case(self, rows, **changes):
        settings = dict(invertido_inicial=D(500), efectivo_inicial=D(500),
                        aportacion_a_spyl=D(".5"), comision=D(0), spread_medio_pb=D(0))
        settings.update(changes)
        return simular([Sesion(date(2026, 12, 1+i), D(p), D(f))
                        for i, (p, f) in enumerate(rows)], **settings)

    def test_aporte_externo_no_es_rentabilidad(self):
        r = self.run_case([(10, 0), (10, 500)])
        self.assertEqual(r["retorno_sin_flujos"], 0)
        self.assertEqual(r["serie"][-1]["valor"], 1500)
        self.assertEqual(r["serie"][-1]["caja"], 750)

    def test_sube_20_pct_spyl_y_cartera_solo_10_pct(self):
        r = self.run_case([(10, 0), (12, 500)])
        self.assertEqual(r["serie"][-1]["valor"], 1600)
        self.assertEqual(r["retorno_sin_flujos"], D(".10"))

    def test_comision_y_spread_no_se_ocultan(self):
        r = self.run_case([(10, 0), (10, 500)], comision=D(1), spread_medio_pb=D(20))
        self.assertAlmostEqual(r["costes_ejecucion_teoricos"], D("1.497005988"), places=8)
        self.assertAlmostEqual(r["retorno_sin_flujos"],
                               -r["costes_ejecucion_teoricos"]/D(1000), places=20)

    def test_retirada_desborda_caja_y_vende_con_coste(self):
        r = self.run_case([(10, 0), (10, -600)], comision=D(1))
        self.assertEqual(r["serie"][-1]["valor"], 399)
        self.assertEqual(r["retorno_sin_flujos"], D("-.001"))
        self.assertEqual(r["serie"][-1]["orden_teorica"], "venta")

    def test_retirar_primero_de_caja_no_es_mezcla_al_final(self):
        # Cierres e importes inventados; misma retirada en los tres escenarios.
        filas = [(100, 0), (150, -40), (120, 0)]
        mixto = self.run_case(filas, invertido_inicial=D(50), efectivo_inicial=D(50))
        todo_spyl = self.run_case(filas, invertido_inicial=D(100), efectivo_inicial=D(0))
        todo_caja = self.run_case(filas, invertido_inicial=D(0), efectivo_inicial=D(100))
        expost = (todo_spyl["serie"][-1]["valor"] + todo_caja["serie"][-1]["valor"]) / 2
        self.assertIsNone(mixto["serie"][1]["orden_teorica"])
        self.assertEqual(mixto["serie"][1]["unidades"], D(".5"))
        self.assertEqual(mixto["serie"][1]["caja"], D(10))
        self.assertEqual(mixto["serie"][-1]["valor"], D(70))
        self.assertEqual(expost, D(74))

    def test_drawdown_no_deformado_por_aportes(self):
        r = self.run_case([(10, 0), (12, 0), (10, 800)])
        self.assertAlmostEqual(r["caida_maxima"], D(1)/D(11))

    def test_sin_efectivo_negativo_ni_datos_invalidos(self):
        for rows in [[(10, 1)], [(10, 0), (10, -1001)], [(10, 0), (0, 0)], [("NaN", 0)]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.run_case(rows)

    def test_rechaza_dolares_y_antes_del_lanzamiento(self):
        settings = dict(invertido_inicial=D(500), efectivo_inicial=D(500),
                        aportacion_a_spyl=D(".5"), comision=D(0), spread_medio_pb=D(0))
        for s in [Sesion(date(2026,12,1), D(10), moneda="USD"),
                  Sesion(date(2023,10,31), D(10)),
                  Sesion(date(2026,12,1), D(10), mic="ARCX")]:
            with self.subTest(s=s), self.assertRaises(ValueError):
                simular([s], **settings)
