import unittest

from registro_analistas import informe, instante


class Registro(unittest.TestCase):
    def setUp(self):
        self.base = dict(analista="cava", url="https://youtu.be/example1234?t=10",
                         titulo="Metadato de prueba", publicado_en="2026-12-03T08:00:00+01:00",
                         capturado_en="2026-12-03T09:00:00Z", evidencia="solo_metadatos")
        self.before = instante("2026-12-03T10:00:00Z")
        self.after = instante("2026-12-03T12:00:00Z")

    def test_no_infiere_tesis(self):
        result = informe([self.base], self.before, 1)
        self.assertIsNone(result["publicaciones"][0]["tesis"])
        self.assertEqual(result["cobertura"]["cava"], "solo_metadatos")
        with self.assertRaises(ValueError):
            informe([dict(self.base, tesis="No se puede extraer del título")], self.before, 1)

    def test_dedup_y_no_anticipa_subtitulos(self):
        later = dict(self.base, url="https://www.youtube.com/watch?v=example1234&si=test",
                     capturado_en="2026-12-03T11:00:00Z", evidencia="subtitulos_revisados",
                     tesis="Paráfrasis de prueba", segundo=125)
        self.assertIsNone(informe([later, self.base], self.before, 3)["publicaciones"][0]["tesis"])
        result = informe([self.base, later], self.after, 3)
        self.assertEqual(len(result["publicaciones"]), 1)
        self.assertEqual(result["publicaciones"][0]["enlace_evidencia"],
                         "https://www.youtube.com/watch?v=example1234&t=125s")

    def test_fecha_desconocida_no_es_novedad(self):
        out = informe([dict(self.base, publicado_en=None)], self.after, 3)
        self.assertEqual(out["publicaciones"], [])
        self.assertEqual(len(out["fecha_no_verificada"]), 1)

    def test_publicacion_fuera_de_ventana_y_fecha_futura(self):
        old = dict(self.base, publicado_en="2026-11-28T19:00:00Z")
        self.assertEqual(informe([old], self.after, 2)["publicaciones"], [])
        with self.assertRaises(ValueError):
            informe([dict(self.base, publicado_en="2026-12-03T11:00:00Z")], self.after, 2)

    def test_solo_texto_del_autor_para_parafrasis_escrita(self):
        row = dict(self.base, analista="pizarra", evidencia="texto_autor_revisado",
                   url="https://news.lapizarradeandres.com/p/ejemplo?utm_source=prueba",
                   tesis="Paráfrasis sintética")
        self.assertEqual(informe([row], self.after, 3)["cobertura"]["pizarra"], "con_evidencia")
        with self.assertRaises(ValueError):
            informe([dict(row, url="https://example.com/p/ejemplo")], self.after, 3)

    def test_rechaza_conflictos_y_transcripcion(self):
        for other in (dict(self.base, titulo="Otro"), dict(self.base, transcripcion="contenido")):
            with self.assertRaises(ValueError):
                informe([self.base, other], self.after, 3)


if __name__ == "__main__":
    unittest.main()
