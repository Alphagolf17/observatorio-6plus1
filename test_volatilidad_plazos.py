from datetime import date
from io import StringIO
from unittest import TestCase

from volatilidad_plazos import comparar


DIA = date(2026, 1, 21)


def datos(*filas):
    return StringIO("DATE,OPEN,HIGH,LOW,CLOSE\n" + "".join(
        f"{fecha},0,0,0,{cierre}\n" for fecha, cierre in filas
    ))


class PlazosTest(TestCase):
    def test_signo_y_unidad(self):
        for largo, esperado, signo in (
            ("21.34", "0.64", "ascendente"),
            ("19.62", "-1.08", "invertida"),
            ("20.70", "0", "plana"),
        ):
            with self.subTest(largo=largo):
                resultado = comparar(
                    datos(("01/21/2026", "20.70")), datos(("01/21/2026", largo)), DIA,
                )
                self.assertEqual((resultado["vix3m_menos_vix"], resultado["pendiente"]), (esperado, signo))

    def test_rechaza_un_cierre_atrasado(self):
        with self.assertRaisesRegex(ValueError, "VIX3M.*único cierre"):
            comparar(datos(("01/21/2026", "20.70")), datos(("01/20/2026", "21.34")), DIA)

    def test_rechaza_cierre_ambiguo_o_no_valido(self):
        for filas in (
            [("01/21/2026", "20.70"), ("01/21/2026", "20.70")],
            [("01/21/2026", "NaN")],
            [("01/21/2026", "")],
        ):
            with self.subTest(filas=filas), self.assertRaises(ValueError):
                comparar(datos(*filas), datos(("01/21/2026", "21.34")), DIA)
