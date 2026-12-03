import unittest
from publicaciones_youtube import CANALES, MAX_BYTES, consulta, leer
from registro_analistas import instante, informe

NOW = instante("2026-12-03T16:00:00Z")
CAVA = CANALES["cava"]


def atom(*rows, declared=CAVA):
    head = (f'<feed xmlns="http://www.w3.org/2005/Atom" '
            f'xmlns:yt="http://www.youtube.com/xml/schemas/2015"><yt:channelId>{declared}</yt:channelId>')
    return (head + "".join(rows) + "</feed>").encode()


def entry(video="z123456789_", who=CAVA, published="2026-12-03T08:00:00Z"):
    return (f'<entry><yt:channelId>{who}</yt:channelId><yt:videoId>{video}</yt:videoId>'
            f'<title>¿Qué está cambiando?</title><published>{published}</published>'
            '<updated>2026-12-03T15:00:00Z</updated></entry>')


class Feed(unittest.TestCase):
    def test_dedup_y_no_hay_tesis(self):
        rows = leer(atom(entry(), entry()), "cava", NOW, 3)
        self.assertEqual(len(rows), 1)
        self.assertEqual(informe(rows, NOW, 3)["cobertura"]["cava"], "solo_metadatos")

    def test_fecha_original_y_futuros(self):
        old = entry(published="2026-11-20T08:00:00Z")
        future = entry(published="2026-12-03T18:00:00Z")
        self.assertEqual(leer(atom(old, future), "cava", NOW, 3), [])

    def test_sin_novedad_distinto_de_fuente_caida(self):
        self.assertEqual(consulta("cava", NOW, 3, lambda _: atom())["estado"], "sin_novedad_en_feed")

        def timeout(_):
            raise TimeoutError()

        self.assertEqual(consulta("cava", NOW, 3, timeout)["estado"], "feed_no_verificado")

    def test_canal_parecido_no_es_oficial(self):
        other = "UCZCNBE6gZBEJq-SQfLyW9RA"
        for raw in (atom(entry(who=other)), atom(declared=other)):
            self.assertEqual(consulta("cava", NOW, 3, lambda _: raw)["estado"], "feed_no_verificado")

    def test_rechaza_xml_no_esperado(self):
        for raw in (b"<html></html>", b"<!DOCTYPE feed><feed/>", b"x" * (MAX_BYTES + 1)):
            self.assertEqual(consulta("cava", NOW, 3, lambda _: raw)["estado"], "feed_no_verificado")


if __name__ == "__main__":
    unittest.main()
