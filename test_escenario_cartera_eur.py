import unittest
from datetime import date
from decimal import Decimal
from concentracion_cartera_eur import PosicionEUR
from cobertura_cartera_eur import MarcaEUR
from grupos_cartera_eur import Clasificacion
from escenario_cartera_eur import escenario_activos, escenario_grupos

D = Decimal
DIA = date(2026, 1, 7)
ISINS = ["XX0000000001", "XX0000000002", "XX0000000003"]
UNIVERSO = {i: "XETR" for i in ISINS}
POS = [PosicionEUR(MarcaEUR(i, "XETR", "EUR", DIA, "cierre"), D(1), D(v))
       for i, v in zip(ISINS, [50, 30, 20])]
CLAS = {i: Clasificacion("accion_sector" if j < 2 else "fondo_mandato",
                        "tecnología", "fixture", DIA)
        for j, i in enumerate(ISINS)}


class TestEscenario(unittest.TestCase):
    def activos(self, shocks, pos=POS, **kw):
        return escenario_activos(UNIVERSO, pos, shocks, sesion=DIA, **kw)

    def test_denominadores_y_ganancias_offset(self):
        r = self.activos(dict(zip(ISINS, map(D, ["-.4", "-.1", ".1"]))), efectivo=D(100))
        self.assertEqual(r["perdida_eur"], D(21))
        self.assertEqual(r["perdida_pct_invertido"], D(21))
        self.assertEqual(r["perdida_pct_total"], D("10.5"))
        self.assertEqual(r["invertido_final_eur"], D(79))
        self.assertEqual(r["total_final_eur"], D(179))
        self.assertEqual(r["estado_efectivo"], "estimado")

    def test_ausencia_caja_y_perdida_total(self):
        r = self.activos(dict.fromkeys(ISINS, D(-1)))
        self.assertEqual(r["invertido_final_eur"], D(0))
        self.assertEqual(r["perdida_pct_invertido"], D(100))
        self.assertIsNone(r["perdida_pct_total"])
        self.assertIsNone(r["total_final_eur"])

    def test_abstenciones(self):
        shocks = dict.fromkeys(ISINS, D("-.1"))
        r = self.activos(shocks, pos=POS[:2], efectivo=D(100))
        self.assertEqual(r["motivo"], "marcas_incompletas")
        self.assertIsNone(r["perdida_eur"])
        r = self.activos({ISINS[0]: D("-.1")})
        self.assertEqual(r["motivo"], "shocks_incompletos")
        self.assertEqual(r["faltan_shocks"], ISINS[1:])
        self.assertIsNone(r["perdida_pct_invertido"])

    def test_contribuciones_firmadas_y_cero(self):
        r = self.activos(dict(zip(ISINS, map(D, ["-.4", "0", ".1"]))))
        por_clave = {f["clave"]: f["perdida_eur"] for f in r["contribuciones"]}
        self.assertEqual(por_clave, dict(zip(ISINS, map(D, ["20", "0", "-2"]))))
        self.assertEqual(sum(por_clave.values()), r["perdida_eur"])
        self.assertEqual([x["clave"] for x in r["mayores_perdidas"]], ISINS[:1])
        self.assertEqual([x["clave"] for x in r["mayores_compensaciones"]], ISINS[2:])
        cero = self.activos(dict.fromkeys(ISINS, D(0)))
        self.assertEqual(cero["perdida_eur"], D(0))
        self.assertEqual(cero["mayores_perdidas"], [])
        self.assertEqual(cero["mayores_compensaciones"], [])

    def test_contribuciones_abstencion(self):
        r = self.activos({ISINS[0]: D("-.1")})
        self.assertIsNone(r["contribuciones"])
        self.assertIsNone(r["mayores_perdidas"])
        self.assertIsNone(r["mayores_compensaciones"])
        r = self.activos(dict.fromkeys(ISINS, D(0)), pos=POS[:1])
        self.assertIsNone(r["contribuciones"])

    def test_perdida_total_pesos_periodicos(self):
        pos = [PosicionEUR(p.marca, D(1), D(1)) for p in POS]
        r = self.activos(dict.fromkeys(ISINS, D(-1)), pos=pos, efectivo=D(7))
        self.assertEqual(r["perdida_eur"], D(3))
        self.assertEqual(sum(f["perdida_eur"] for f in r["contribuciones"]), D(3))
        self.assertEqual(r["invertido_final_eur"], D(0))
        self.assertEqual(r["total_final_eur"], D(7))

    def test_invalidos(self):
        for s in [D("-1.01"), D("NaN"), D("Infinity"), -.2]:
            with self.assertRaises(ValueError):
                self.activos(dict.fromkeys(ISINS, s))
        with self.assertRaises(ValueError):
            self.activos({"XX0000000004": D(-1)})

    def test_grupos_exclusivos_y_equivalencia(self):
        shocks = {("accion_sector", "tecnología"): D("-.2"),
                  ("fondo_mandato", "tecnología"): D("-.1")}
        r = escenario_grupos(UNIVERSO, POS, CLAS, shocks, sesion=DIA,
                             efectivo=D(0), efectivo_confirmado=True)
        a = self.activos(dict(zip(ISINS, map(D, ["-.2", "-.2", "-.1"]))),
                         efectivo=D(0), efectivo_confirmado=True)
        self.assertEqual(r["perdida_eur"], D(18))
        self.assertEqual(r["perdida_eur"], a["perdida_eur"])
        self.assertEqual({f["clave"]: f["perdida_eur"] for f in r["contribuciones"]},
                         {("accion_sector", "tecnología"): D(16),
                          ("fondo_mandato", "tecnología"): D(2)})
        self.assertEqual(r["estado_efectivo"], "confirmado_por_llamante")
        mapa = dict(CLAS)
        del mapa[ISINS[1]]
        r = escenario_grupos(UNIVERSO, POS, mapa, shocks, sesion=DIA)
        self.assertEqual(r["motivo"], "clasificacion_incompleta")
        self.assertIsNone(r["perdida_eur"])


if __name__ == "__main__":
    unittest.main()
