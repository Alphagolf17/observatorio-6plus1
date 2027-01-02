"""Pruebas sin red ni credenciales del piloto de la tarea #117."""
from datetime import datetime, timedelta
from email.utils import format_datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from contexto_intradia import screen
from evaluar_intradia import review
import radar_intradia as radar
from registro_intradia import advance, follow, store

NOW = datetime(2026, 12, 30, 18, tzinfo=radar.UTC)
END = int(NOW.timestamp())
EMPTY = {"version": 1, "episodios": []}


def fixture(symbol, move=2, volume=400, days=50):
    times, closes, sizes = [], [], []
    for i in reversed(range(days)):
        for n in range(16, 0, -1):
            times.append(END - i * 86400 - n * 300)
            closes.append(100 + (move if not i else ((i % 7) - 3) / 50) if n == 1 else 100)
            sizes.append(volume if not i and n == 1 else 100)
    times.append(END)
    closes.append(200)
    sizes.append(10_000)
    return {"chart": {"result": [{"timestamp": times,
              "meta": {"symbol": symbol, "dataGranularity": "5m", "instrumentType": "ETF"},
              "indicators": {"quote": [{"close": closes, "volume": sizes, "open": [100] * len(times)}]}}]}}


def series(s, **kwargs):
    return radar.parse(fixture(s, **kwargs), s, s, NOW)


def reading():
    return radar.scan({"SPY": series("SPY"), "QQQ": series("QQQ", move=.8)}, {}, NOW)


def feed_at(dt):
    return ("<rss><channel><item><link>https://example.org/a?tracking=test</link>"
            f"<pubDate>{format_datetime(dt)}</pubDate></item></channel></rss>").encode()


def calendar(*args):
    return {"eventos": [], "estado": "fuentes_consultadas"}


def no_match(episodes, now):
    return screen(episodes, now, lambda _: feed_at(NOW - timedelta(hours=5)), calendar)


class RadarTest(unittest.TestCase):
    def test_move_without_news_then_confirm(self):
        record = reading()
        row = next(c for c in record["candidatas"] if c["simbolo"] == "SPY" and c["min"] == 5)
        self.assertEqual((row["cambio"], row["volumen_x"], row["evidencia"]), (2, 4, "corroborada"))
        state = advance(EMPTY, record, {}, NOW, no_match)
        self.assertEqual(len(state["episodios"]), 2)
        ep = state["episodios"][0]
        self.assertEqual(ep["contexto"]["estado"], "sin_coincidencia_en_fuentes_consultadas")
        self.assertIsNone(ep["aviso_utc"])

    def test_missing_volume_and_no_peer(self):
        data = series("SPY", move=-2, volume=None)
        result = radar.scan({"SPY": data}, {}, NOW)
        for w in result["candidatas"]:
            self.assertEqual(w["evidencia"], "aislada")
            self.assertEqual(w["direccion"], "baja")
            self.assertIsNone(w["volumen_x"])
        self.assertTrue(result["candidatas"])

    def test_solo_precios_and_reversed_sign(self):
        left = series("SPY", volume=None)
        with_peer = radar.scan({"SPY": left, "QQQ": series("QQQ")}, {}, NOW)
        self.assertEqual(with_peer["candidatas"][0]["evidencia"], "solo_precios")
        reversed_peer = radar.scan({"SPY": left, "QQQ": series("QQQ", move=-3)}, {}, NOW)
        self.assertFalse(any(c["otro_activo"] for c in reversed_peer["candidatas"]))

    def test_incomplete_and_tiny_history(self):
        result = radar.scan({"SPY": series("SPY", days=8)}, {}, NOW)
        self.assertEqual(result["cobertura"]["SPY"]["estado"], "muestra_insuficiente")
        self.assertFalse(result["candidatas"])
        d = series("SPY", move=0, volume=100)
        self.assertFalse(radar.scan({"SPY": d}, {}, NOW)["candidatas"])
        self.assertNotIn(END, d.bars)

    def test_invalid_contract_or_data(self):
        for contract in ["ESH26.CME", "ES=F", "NQH27.CME", "ESH27.NYM"]:
            with self.assertRaises(ValueError):
                radar.check_contract("ES=F", contract, NOW)
        radar.check_contract("ES=F", "ESH27.CME", NOW)
        for offset in (-300, 300):
            data = fixture("SPY")
            data["chart"]["result"][0]["timestamp"][-1] += offset
            with self.assertRaises(ValueError):
                radar.parse(data, "SPY", "SPY", NOW)
        with self.assertRaises(ValueError):
            radar.parse(fixture("QQQ"), "SPY", "SPY", NOW)

    def test_holes_stale_and_weekend(self):
        data = series("SPY")
        del data.bars[END-600]
        self.assertIsNone(radar.window(data, "SPY", END, 15))
        late = radar.scan({"SPY": data}, {}, NOW + timedelta(minutes=31))
        self.assertEqual(late["cobertura"]["SPY"]["estado"], "atrasado")
        self.assertFalse(late["candidatas"])
        self.assertIsNone(radar.session("SPY", NOW + timedelta(days=2)))
        self.assertIsNone(radar.session("ES=F", NOW + timedelta(days=3)))
        self.assertIsNone(radar.session("SPY", NOW - timedelta(days=6)))
        self.assertIsNone(radar.session("ES=F", NOW.replace(hour=22)))
        self.assertTrue(radar.session("BTC-USD", NOW + timedelta(days=3)))

    def test_yield_units_and_spot_index_volume(self):
        change, vol = radar.window(series("^TNX", move=.05), "^TNX", END, 5)
        self.assertAlmostEqual(change, 5)
        self.assertIsNone(vol)
        self.assertIsNone(radar.window(series("BTC-USD"), "BTC-USD", END, 5)[1])

    def test_isolate_failed_source(self):
        def loader(symbol, **kwargs):
            if symbol == "QQQ":
                raise TimeoutError("privado")
            return fixture(symbol)

        with patch.dict(radar.RULES, {s: radar.RULES[s] for s in ["SPY", "QQQ"]}, clear=True):
            raw, errors = radar.collect(NOW, loader, lambda s, _: s, lambda: NOW)
        self.assertEqual(set(raw), {"SPY"})
        self.assertEqual(errors, {"QQQ": "fuente_no_disponible"})

    def test_before_after_and_schedule(self):
        ep = advance(EMPTY, reading(), {}, NOW, no_match)["episodios"][0]
        ctx = screen([ep], NOW, lambda _: feed_at(NOW - timedelta(seconds=5)), calendar)[ep["id"]]
        self.assertEqual(ctx["estado"], "coincidencia_previa_o_agenda")
        self.assertEqual(ctx["previas"][0]["url"], "https://example.org/a")
        after = NOW + timedelta(minutes=20)
        later = screen([ep], after, lambda _: feed_at(after), calendar)[ep["id"]]
        self.assertFalse(later["previas"])
        self.assertTrue(later["posteriores"])
        future = screen([ep], NOW, lambda _: feed_at(after), calendar)[ep["id"]]
        self.assertFalse(future["posteriores"])
        missing = screen([ep], NOW, lambda _: b"", calendar)[ep["id"]]
        self.assertEqual(missing["estado"], "cobertura_insuficiente")
        agenda = lambda *_: dict(estado="parcial", eventos=[
            dict(hora_programada_utc=NOW.isoformat(), origen="fed_g17")])
        self.assertTrue(screen([ep], NOW, lambda _: b"", agenda)[ep["id"]]["programadas"])

    def test_first_detection_fixed_and_no_backdating(self):
        record = reading()
        state = advance(EMPTY, record, {}, NOW + timedelta(minutes=2), no_match)
        with self.assertRaises(ValueError):
            advance(state, record, {}, NOW, no_match)
        later = advance(state, record, {}, NOW + timedelta(minutes=5), no_match)
        self.assertEqual(later["episodios"], state["episodios"])
        self.assertEqual(later["episodios"][0]["primera_utc"], (NOW + timedelta(minutes=2)).isoformat())

    def test_delivery_late_false_alarm_and_costs(self):
        rec = reading()
        first = advance(EMPTY, rec, {}, NOW, no_match)
        a, b = first["episodios"]
        bars = {END + i*300: (99 if i < 10 else 101, 100, 100) for i in range(1, 13)}
        last = NOW + timedelta(hours=2)
        sample = radar.Series(a["inicial"]["contrato"], last, bars, END + 3900)
        follow(a, {sample.contract: sample}, last)
        follow(b, {}, last)
        self.assertEqual(a["posterior"]["retroceso"], -1)
        self.assertEqual(b["posterior"]["estado"], "sin_tramo_comparable")
        labels = {a["id"]: dict(revision_utc=last.isoformat(), fuentes=["https://example.org"],
                                resultado="vinculada", publicacion_utc=(NOW+timedelta(minutes=10)).isoformat(),
                                aviso_utc=(NOW+timedelta(minutes=15)).isoformat()),
                  b["id"]: dict(revision_utc=last.isoformat(), fuentes=["https://example.org"],
                                resultado="sin_noticia")}
        with TemporaryDirectory() as folder:
            root = Path(folder)
            store(root, EMPTY, rec, first)
            self.assertEqual(json.loads((root / "ultimo.json").read_text()), first)
            self.assertEqual(review(root, {}, 10)["sin_revisar"], 2)
            result = review(root, labels, 10)
            self.assertEqual(result["mediana_ventaja_deteccion_min"], 10)
            self.assertEqual(result["mediana_ventaja_aviso_min"], -5)
            self.assertEqual(result["mediana_direccional_neta_pct"], .9)
            self.assertEqual(result["sin_noticia_2h"], 1)
            labels[b["id"]]["revision_utc"] = NOW.isoformat()
            with self.assertRaises(ValueError):
                review(root, labels, 10)
