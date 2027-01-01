"""Puerta de integridad para un ZIP candidato del Observatorio; solo lectura."""
import argparse
import csv
import json
from datetime import date, datetime
from math import isclose, isfinite
from pathlib import PurePosixPath
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo
from zlib import error as ZlibError

from calendario_radar import META, last_closed_day, session_end
from calendario_h10 import SERIES as H10_SERIES, metadata as h10_metadata
from fotografia_radar import asset_symbols
from universo_radar import ASSETS, WINDOWS
from registro_senales import RESULTS_V2, closing_window

MARKETS = ("SPY", "QQQ", "SMH", "ASML", "AVGO")
MACRO = ("WALCL", "WTREGEN", "RRPONTSYD", "DGS10", "DFII10",
         "BAMLH0A0HYM2", "VIXCLS", "DTWEXBGS")
BASIS = "Yahoo Finance auto_adjust=True"
LIMIT_BYTES = 100_000_000


class InvalidBundle(ValueError):
    """El ZIP no es candidato a producción."""


def need(value, message):
    if not value:
        raise InvalidBundle(message)


def day(value):
    parsed = date.fromisoformat(value)
    need(parsed.isoformat() == value, f"Fecha no canónica: {value}")
    return parsed


def utc(value):
    parsed = datetime.fromisoformat(value)
    need(parsed.utcoffset() is not None, "Marca temporal sin zona")
    return parsed


def number(value):
    need(not isinstance(value, bool), "Valor numérico booleano")
    n = float(value)
    need(isfinite(n), "Valor numérico no finito")
    return n


def verify_independent_closes(multi, collected_at):
    """Valida las últimas sesiones completas, no las del ranking por fecha."""
    generated = utc(multi["generated_at_utc"])
    need(generated >= utc(collected_at), "Radar generado antes de la recogida")
    closes = multi.get("independent_daily_closes")
    need(isinstance(closes, dict) and set(closes) == set(META),
         "Falta el bloque independiente de GLD y Bitcoin")
    for ticker, meta in META.items():
        row = closes[ticker]
        expected = last_closed_day(ticker, generated)
        need(expected is not None, f"Calendario independiente no verificado: {ticker}")
        need(all(key in row and row[key] == meta[key] for key in
                 ("instrument_type", "quote_currency", "venue_mic", "day_timezone"))
             and row.get("provider") == "Yahoo Finance via yfinance",
             f"Referencia o fuente independiente inesperada: {ticker}")
        need(row.get("status") == "expected_day_present"
             and row.get("expected_day") == row.get("observed_day") == expected.isoformat(),
             f"Cierre independiente ausente o atrasado: {ticker}")
        end = utc(row["scheduled_end_utc"])
        need(end == session_end(ticker, expected) and end <= generated,
             f"Hora de cierre independiente incorrecta: {ticker}")
        need(number(row["close_usd"]) > 0, f"Precio de cierre independiente inválido: {ticker}")
        change = row.get("daily_change_pct")
        need(change is None or number(change) >= -100,
             f"Variación diaria independiente inválida: {ticker}")


def check_independent_ranking_prices(multi):
    """El mismo instrumento, fuente y sesión deben dar el mismo cierre."""
    closes = multi["independent_daily_closes"]
    for row in multi["assets"]:
        ticker = row["symbol"]
        if ticker in closes and closes[ticker]["observed_day"] == row["date"]:
            # El radar ya serializa los dos valores a cuatro decimales.
            need(round(number(closes[ticker]["close_usd"]), 4) ==
                 round(number(row["close_usd_or_native"]), 4),
                 f"Cierre independiente no coincide con el ranking: {ticker}")


def check_asset_values(rows):
    windows = {str(n) for n in WINDOWS}
    for row in rows:
        ticker = row["symbol"]
        need(number(row["close_usd_or_native"]) > 0, f"Precio multiactivo inválido: {ticker}")
        need(type(row["sessions"]) is int and row["sessions"] > max(WINDOWS),
             f"Histórico multiactivo insuficiente: {ticker}")
        absolute, relative = row["return_pct"], row["relative_vs_spy_pp"]
        need(set(absolute) == set(relative) == windows, f"Horizontes incorrectos: {ticker}")
        need(all(number(absolute[n]) >= -100 for n in windows),
             f"Rentabilidad multiactivo imposible: {ticker}")
        values = [number(relative[n]) for n in windows]
        need(ticker != "SPY" or not any(values), "SPY no puede diferir de sí mismo")


def check_rotation_values(rotation, canonical):
    by_asset = {row["symbol"]: row for row in canonical}
    for row in rotation:
        ticker = row["symbol"]
        for n in WINDOWS:
            recorded = by_asset[ticker]["relative_vs_spy_pp"][str(n)]
            need(number(row[f"relative_{n}_pp"]) == number(recorded),
                 f"Rotación contradice la fotografía canónica: {ticker}, {n} sesiones")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"Clave JSON duplicada: {key}")
        result[key] = value
    return result


def document(z, name):
    return json.loads(z.read(name), object_pairs_hook=unique_keys, parse_constant=number)


def members(z):
    infos = z.infolist()
    names = {i.filename for i in infos}
    need(len(names) == len(infos), "Rutas ZIP duplicadas")
    need(sum(i.file_size for i in infos) <= LIMIT_BYTES, "ZIP supera límite descomprimido")
    for n in names:
        p = PurePosixPath(n)
        need(not p.is_absolute() and ".." not in p.parts and "\\" not in n, "Ruta ZIP no segura")
    need(z.testzip() is None, "CRC ZIP incorrecto")
    return names


def csv_rows(z, name, ident, is_market, *, h10_dates=None):
    rows = list(csv.DictReader(z.read(name).decode("utf-8").splitlines()))
    need(rows, f"CSV vacío: {name}")
    last = None
    for row in rows:
        current = day(row["date"])
        need(last is None or current > last, f"Fechas duplicadas o desordenadas: {name}")
        need(row["symbol" if is_market else "series"] == ident, f"Serie incorrecta: {name}")
        need(row["source"] == ("Alpha Vantage" if is_market else "FRED"), f"Fuente inesperada: {name}")
        if is_market:
            o, h, low, c, volume = (number(row[k]) for k in ("open","high","low","close","volume"))
            need(0 < low <= min(o, c) <= max(o, c) <= h and volume >= 0, f"OHLCV inválido: {name}")
        else:
            number(row["value"])
        last = current
    if h10_dates is not None:
        need(h10_dates <= {r["date"] for r in rows}, "Lote H.10 incompleto")
    return len(rows), rows[-1]


def verify(zippath, expected_day, expected_assets=len(ASSETS)):
    """Requiere fecha esperada verificable por calendario; falla de forma cerrada."""
    need(expected_assets == len(ASSETS), "Cobertura exigida distinta del universo de producción")
    date_expected = day(expected_day)
    try:
        with ZipFile(zippath) as z:
            names = members(z)
            root = "output/"
            report = document(z, f"{root}report.json")
            need(report.get("complete") is True, "Colector incompleto")
            for symbol in MARKETS:
                need(report["markets"][symbol]["last_date"] == expected_day,
                     f"Cierre no coincide con sesión esperada: {symbol}")
            summaries = ("radar_6plus1", "radar_multiactivo",
                         "analisis_rotacion", "diagnostico_mercado", "registro_senales_resumen")
            required = {f"{root}{name}.json" for name in summaries}
            required |= {f"{root}market_{s}.csv" for s in MARKETS}
            required |= {f"{root}fred_{s}.csv" for s in MACRO}
            required |= {f"historico/market_{s}.csv" for s in MARKETS}
            required |= {f"registro_senales/senal_{expected_day}.json"}
            need(required <= names, "Miembros ausentes: " + ", ".join(sorted(required - names)))
            radar, multi, rotation, diagnosis, signals = (
                document(z, f"{root}{name}.json") for name in summaries
            )
            collected = utc(report["collected_at_utc"])
            manifest = report["series_manifest"]
            need(manifest["schema_version"] in (1, 2), "Esquema de manifiesto no reconocido")
            ref = day(manifest["reference_date"])
            need(manifest["reference_timezone"] == "America/New_York", "Zona del manifiesto inesperada")
            need(ref == collected.astimezone(ZoneInfo("America/New_York")).date()
                 and ref >= date_expected, "Fecha del manifiesto incompatible con captura")
            series = {row["id"]: row for row in manifest["series"]}
            need(len(manifest["series"]) == len(series) == 13 and set(series) == set(MARKETS + MACRO),
                 "Manifiesto: series faltantes o duplicadas")
            for grp, ids in (("markets", MARKETS), ("macro", MACRO)):
                market = grp == "markets"
                need(set(report[grp]) == set(ids), f"Conjunto incorrecto de series: {grp}")
                for ident in ids:
                    value, entry = report[grp][ident], series[ident]
                    dt = day(value["last_date"])
                    need(entry["group"] == grp and entry["last_observation_date"] == value["last_date"]
                         and utc(entry["collected_at_utc"]) == collected
                         and entry["source"] == ("Alpha Vantage" if market else "FRED")
                         and entry["observations"] == value["observations"],
                         f"Manifiesto no concuerda con resumen: {ident}")
                    age = (ref - dt).days
                    need(entry["observation_age_calendar_days"] == age and age >= 0,
                         f"Antigüedad anómala: {ident}")
                    if manifest["schema_version"] == 2 and ident == H10_SERIES:
                        h10, status = h10_metadata(dt.isoformat(), collected, value["h10_week_observation_dates"])
                        need(entry.get("release_schedule") == h10 and entry.get("review_after_calendar_days") is None
                             and entry.get("published_at_utc") is None and status == "within_h10_schedule"
                             and value["h10_week_observation_dates"] == h10["expected_week_dates"],
                             "DTWEXBGS fuera del calendario nominal H.10")
                    else:
                        need("release_schedule" not in entry, f"Calendario H.10 impropio: {ident}")
                        status = "review_age" if age > entry["review_after_calendar_days"] else "within_review_window"
                    need(entry["status"] == status, f"Estado de cobertura incoherente: {ident}")
                    kind = "market" if market else "fred"
                    required_h10 = (set(h10["expected_week_dates"]) if manifest["schema_version"] == 2
                                    and ident == H10_SERIES else None)
                    length, last = csv_rows(z, f"{root}{kind}_{ident}.csv", ident, market, h10_dates=required_h10)
                    need(length == value["observations"] and last["date"] == value["last_date"],
                         f"CSV no concuerda con resumen: {ident}")
                    need(isclose(number(last["close" if market else "value"]),
                                 number(value["last_close" if market else "last_value"]),
                                 rel_tol=1e-10, abs_tol=1e-10), f"Último valor no concuerda: {ident}")
                    if market:
                        _, hl = csv_rows(z, f"historico/market_{ident}.csv", ident, True)
                        need(hl["date"] == expected_day and
                             isclose(number(hl["close"]), number(last["close"]), rel_tol=1e-10),
                             f"Histórico no concuerda con cierre: {ident}")
            need(radar["technical_common_last_date"] == expected_day and
                 all(radar["market_data"][s]["date"] == expected_day for s in MARKETS),
                 "Radar principal desalineado")
            for name, output in (("multiactivo", multi), ("rotación", rotation), ("diagnóstico", diagnosis)):
                need(output["reference_close_date"] == expected_day, f"Fecha incorrecta de {name}")
            need(multi["price_basis"] == BASIS and multi["benchmark"] == "SPY", "Base de precios multiactivo inesperada")
            coverage = multi["coverage"]
            ids = [row["symbol"] for row in multi["assets"]]
            need(len(set(ids)) == len(ids) == coverage["valid"] == coverage["expected"] == expected_assets,
                 "Cobertura multiactivo incompleta o duplicada")
            need(asset_symbols(multi, expected_day, "SPY", BASIS, expected_assets) == set(ASSETS),
                 "Activos del ranking distintos del universo de producción")
            check_asset_values(multi["assets"])
            verify_independent_closes(multi, report["collected_at_utc"])
            # El bloque independiente puede informar el día UTC anterior antes de
            # medianoche; eso no autoriza a incluir BTC del día NY en el ranking.
            generated = utc(multi["generated_at_utc"])
            for ticker in META:
                rank_end = session_end(ticker, date_expected)
                need(rank_end is not None and generated >= rank_end,
                     f"El cierre {ticker} de la fecha del ranking aún no había terminado")
            check_independent_ranking_prices(multi)
            diag = diagnosis["multi_asset_coverage"]
            need(diag["valid"] == diag["expected"] == expected_assets and diag["status"] == "complete",
                 "Diagnóstico contradice cobertura")
            ranks = rotation["rank_comparison"]
            need(rotation["comparison_status"] == ranks["status"] == "available"
                 and day(rotation["previous_close_date"]) < date_expected
                 and 15 <= ranks["common_count"] <= len(ids) <= ranks["union_count"]
                 and 5 * ranks["common_count"] >= 4 * ranks["union_count"]
                 and set(ids) == {row["symbol"] for row in rotation["assets"]}
                 and len(rotation["assets"]) == len(ids), "Rotación no comparable")
            snapshot_prefix = "historico_multiactivo/clasificacion_"
            current_name = f"{snapshot_prefix}{expected_day}.json"
            need(current_name in names, "Falta la fotografía histórica de la sesión")
            current = document(z, current_name)
            need(asset_symbols(current, expected_day, "SPY", BASIS, expected_assets) == set(ids),
                 "Fotografía histórica de la sesión parcial o con universo distinto")
            need(utc(current["generated_at_utc"]) <= utc(multi["generated_at_utc"]),
                 "Fotografía histórica posterior al radar")
            check_asset_values(current["assets"])
            check_rotation_values(rotation["assets"], current["assets"])
            previous = rotation["previous_close_date"]
            previous_name = f"{snapshot_prefix}{previous}.json"
            need(previous_name in names, "Falta la fotografía histórica de referencia")
            prior = document(z, previous_name)
            prior_rows = prior["assets"]
            prior_ids = {row["symbol"] for row in prior_rows}
            prior_cov = prior["coverage"]
            need(prior["reference_close_date"] == previous and prior["benchmark"] == "SPY"
                 and prior["price_basis"] == BASIS
                 and len(prior_ids) == len(prior_rows) == prior_cov["valid"] == prior_cov["expected"] == expected_assets
                 and all(row["date"] == previous for row in prior_rows),
                 "Referencia histórica de rotación parcial o incoherente")
            need(ranks["common_count"] == len(prior_ids & set(ids))
                 and ranks["union_count"] == len(prior_ids | set(ids)),
                 "Universo histórico de rotación contradice el resumen")
            snap = document(z, f"registro_senales/senal_{expected_day}.json")
            need(signals["latest_signal_date"] == snap["signal_date"] == expected_day,
                 "Registro de señales no corresponde al cierre")
            if signals.get("evaluation_version") == 2:
                need(signals["results_file"] == RESULTS_V2, "Archivo de evaluación v2 incorrecto")
                rows = document(z, "registro_senales/" + RESULTS_V2)
                need(isinstance(rows, dict) and len(rows) == signals["matured_outcomes"],
                     "Número de evaluaciones v2 incorrecto")
                for key, row in rows.items():
                    horizon = row["horizon_sessions"]
                    signal = day(row["signal_date"]).isoformat()
                    original = document(z, f"registro_senales/senal_{signal}.json")
                    stamp = utc(original["recorded_at_utc"])
                    window = closing_window(stamp, horizon)
                    need(key == f"{signal}_{horizon}" and row["evaluation_version"] == 2
                         and stamp == utc(row["recorded_at_utc"])
                         and row["entry_date"] == window[0]
                         and row["evaluation_date"] == window[-1] <= expected_day,
                         f"Ventana v2 incoherente: {key}")
            return {"status": "verified_candidate", "session": expected_day,
                    "series": len(series), "covered_assets": len(ids)}
    except InvalidBundle:
        raise
    except (OSError, KeyError, TypeError, ValueError, BadZipFile, RuntimeError, ZlibError) as err:
        raise InvalidBundle(f"Artefacto ilegible o inconsistente: {err}") from err


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", help="Archivo candidato; no se extrae ni se ejecuta")
    parser.add_argument("--sesion-esperada", required=True, help="YYYY-MM-DD, cierre NY corroborado")
    parser.add_argument("--activos", type=int, default=len(ASSETS))
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.zip, args.sesion_esperada, args.activos), ensure_ascii=False))
    except (InvalidBundle, ValueError) as err:
        parser.exit(2, f"ZIP NO VÁLIDO: {err}\n")


if __name__ == "__main__":
    main()
