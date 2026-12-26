import unittest
from datetime import date
from decimal import Decimal
from concentracion_cartera_eur import PosicionEUR
from cobertura_cartera_eur import MarcaEUR
from grupos_cartera_eur import Clasificacion, exposicion_directa

D = Decimal
DIA = date(2026, 1, 7)
ISINS = [f"XX{i:010d}" for i in range(6)]
UNIVERSO = {isin: "XETR" for isin in ISINS}
POS = [PosicionEUR(MarcaEUR(i, "XETR", "EUR", DIA, "cierre"), D(1), D(v))
       for i, v in zip(ISINS, [20, 10, 30, 20, 10, 10])]


def clasificacion(tipo, grupo, nota="", disponible=DIA):
    return Clasificacion(tipo, grupo, "fixture sintético", disponible, nota)


CLAS = {
    ISINS[0]: clasificacion("accion_sector", "tecnología", "tesorería BTC indirecta"),
    ISINS[1]: clasificacion("accion_sector", "tecnología"),
    ISINS[2]: clasificacion("fondo_mandato", "tecnología"),
    ISINS[3]: clasificacion("etc_mandato", "oro"),
    ISINS[4]: clasificacion("derivado", "warrant oro"),
}


class TestGrupos(unittest.TestCase):
    def calcular(self, posiciones=POS, mapa=CLAS, **kw):
        return exposicion_directa(UNIVERSO, posiciones, mapa, sesion=DIA, **kw)

    def test_exclusivo_y_denominadores(self):
        r = self.calcular(efectivo=D(100))
        filas = {(x["tipo"], x["grupo"]): x for x in r["grupos"]}
        self.assertEqual(len(filas), 5)
        for k, peso in [(("accion_sector", "tecnología"), D(".3")),
                        (("fondo_mandato", "tecnología"), D(".3")),
                        (("etc_mandato", "oro"), D(".2")),
                        (("derivado", "warrant oro"), D(".1")),
                        (("desconocido", "no_clasificado"), D(".1"))]:
            self.assertEqual(filas[k]["peso_invertido"], peso)
            self.assertEqual(filas[k]["peso_total"], peso/2)
        self.assertEqual(sum(f["peso_invertido"] for f in filas.values()), D(1))
        self.assertEqual(sum(f["peso_total"] for f in filas.values()) + r["peso_efectivo"], D(1))
        self.assertEqual(r["clasificados"], 5)
        self.assertEqual(r["peso_clasificado_invertido"], D(".9"))
        self.assertEqual(r["peso_clasificado_total"], D(".45"))
        self.assertEqual(r["estado_efectivo"], "estimado")

    def test_sin_efectivo(self):
        r = self.calcular()
        self.assertIsNone(r["peso_efectivo"])
        self.assertIsNone(r["peso_clasificado_total"])
        self.assertTrue(all(f["peso_total"] is None for f in r["grupos"]))

    def test_cobertura_parcial(self):
        r = self.calcular(POS[:-1], efectivo=D(100))
        self.assertEqual(r["estado"], "parcial")
        self.assertIsNone(r["grupos"])
        self.assertIsNone(r["peso_clasificado_invertido"])
        self.assertIsNone(r["peso_efectivo"])

    def test_futuro_desconocido(self):
        mapa = dict(CLAS)
        mapa[ISINS[0]] = clasificacion("accion_sector", "tecnología", disponible=date(2026, 1, 8))
        r = self.calcular(mapa=mapa)
        self.assertEqual(r["clasificacion_por_isin"][ISINS[0]]["estado"], "posterior_al_corte")
        self.assertEqual(r["peso_clasificado_invertido"], D(".7"))

    def test_mapa_invalido(self):
        for c in [clasificacion("BTC_directo", "tecnología"),
                  Clasificacion("accion_sector", "tecnología", "", DIA)]:
            mapa = dict(CLAS)
            mapa[ISINS[0]] = c
            with self.assertRaises(ValueError):
                self.calcular(mapa=mapa)


if __name__ == "__main__":
    unittest.main()
