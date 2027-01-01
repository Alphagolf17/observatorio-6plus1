"""Recopilación diaria 6+1. Fallo explícito ante series obligatorias incompletas."""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from calendario_radar import NY, last_closed_day, session_end
from calendario_h10 import SERIES as H10_SERIES, metadata as h10_metadata

OUT = Path('output')
OUT.mkdir(exist_ok=True)
STAMP = datetime.now(timezone.utc).isoformat()
SYMBOLS = ('SPY', 'QQQ', 'SMH', 'ASML', 'AVGO')
SERIES = ('WALCL', 'WTREGEN', 'RRPONTSYD', 'DGS10', 'DFII10', 'BAMLH0A0HYM2', 'VIXCLS', 'DTWEXBGS')
ERRORS = []
SUMMARY = {'collected_at_utc': STAMP, 'markets': {}, 'macro': {}, 'warnings': ERRORS,
           'complete': False, 'disclaimer': 'Datos con retrasos y frecuencias distintas. No representan flujos netos de capital.'}


# Ventanas de inspección en días naturales; no son calendarios de festivos
# ni estimaciones del tiempo que tardó la fuente en publicar el dato.
# Sesión principal, no horario ampliado. NYSE Arca (SPY) y Nasdaq
# (QQQ, SMH, ASML, AVGO) coinciden en 2026–2027 según calendarios oficiales.
# https://www.nyse.com/trade/hours-calendars
# https://www.nasdaq.com/market-activity/stock-market-holiday-schedule
# Nasdaq aún no acreditado para 2028: no extrapolar el calendario Arca.
MARKET_CALENDAR_YEARS = frozenset({2026, 2027})
MARKET_MAX_AGE_DAYS = 5
FRED_WEEKLY = frozenset({"WALCL", "WTREGEN"})
FRED_DAILY_MAX_AGE_DAYS = 7
FRED_WEEKLY_MAX_AGE_DAYS = 12


def series_manifest(summary):
    collected = datetime.fromisoformat(summary['collected_at_utc'])
    reference = collected.astimezone(ZoneInfo('America/New_York')).date()
    entries = []
    for group, required in (('markets', SYMBOLS), ('macro', SERIES)):
        market_group = group == 'markets'
        for identifier in required:
            datum = summary[group].get(identifier)
            last_date = datum['last_date'] if datum else None
            age = (reference - date.fromisoformat(last_date)).days if last_date else None
            weekly = not market_group and identifier in FRED_WEEKLY
            limit = (MARKET_MAX_AGE_DAYS if market_group else
                     FRED_WEEKLY_MAX_AGE_DAYS if weekly else FRED_DAILY_MAX_AGE_DAYS)
            if age is None:
                status = 'missing'
            elif age < 0:
                status = 'future_date'
            elif age > limit:
                status = 'review_age'
            else:
                status = 'within_review_window'
            h10 = None
            if identifier == H10_SERIES:
                h10, status = h10_metadata(last_date, collected,
                                           datum.get("h10_week_observation_dates", []) if datum else [])
                limit = None
            entries.append({
                'id': identifier,
                'group': group,
                'source': 'Alpha Vantage' if market_group else 'FRED',
                'source_url': ('https://www.alphavantage.co/documentation/#daily' if market_group
                               else f'https://fred.stlouisfed.org/series/{identifier}'),
                'frequency': ('market_session' if market_group else
                              'weekly' if weekly else 'business_day'),
                'last_observation_date': last_date,
                'collected_at_utc': summary['collected_at_utc'],
                'published_at_utc': None,
                'observation_age_calendar_days': age,
                'review_after_calendar_days': limit,
                'observations': datum['observations'] if datum else 0,
                'status': status,
                **({'release_schedule': h10} if h10 is not None else {}),
            })
    return {
        'schema_version': 2,
        'reference_date': reference.isoformat(),
        'reference_timezone': 'America/New_York',
        'note': ('La antigüedad no mide el retraso de publicación. '
                 'Ventanas orientativas salvo DTWEXBGS (calendario H.10 nominal, no publicación efectiva).'),
        'series': entries,
    }


def save_report():
    SUMMARY['series_manifest'] = series_manifest(SUMMARY)
    path = OUT / 'report.json'
    temp = path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(SUMMARY, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def safe_error(exc, key):
    message = str(exc)
    if key:
        for form in {key, urllib.parse.quote(key, safe=''), urllib.parse.quote_plus(key)}:
            message = message.replace(form, '[oculto]')
    return message


def fetch(url, params):
    req = urllib.request.Request(url + '?' + urllib.parse.urlencode(params),
                                 headers={'User-Agent': 'observatorio-6plus1/1.1'})
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)


def save_csv(filename, rows, fields):
    target = OUT / filename
    temp = target.with_suffix(target.suffix + '.tmp')
    try:
        with temp.open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def market(symbol, key):
    cutoff = datetime.fromisoformat(STAMP)
    if cutoff.utcoffset() is None or symbol not in SYMBOLS:
        raise ValueError("Mercado o corte de recogida no verificable")
    if cutoff.astimezone(NY).year not in MARKET_CALENDAR_YEARS:
        raise ValueError("Año sin calendario común de mercado verificado")
    expected = last_closed_day(symbol, cutoff)
    if expected is None or expected.year not in MARKET_CALENDAR_YEARS:
        raise ValueError("Último cierre de mercado no verificable")
    data = fetch('https://www.alphavantage.co/query', {
        'function': 'TIME_SERIES_DAILY', 'symbol': symbol, 'outputsize': 'compact', 'apikey': key})
    series = data.get('Time Series (Daily)')
    if not isinstance(series, dict) or not series:
        msg = data.get('Note') or data.get('Information') or data.get('Error Message')
        raise ValueError(f'Serie diaria no disponible: {str(msg or "respuesta sin serie")[:180]}')
    rows = []
    for day, val in sorted(series.items()):
        session = date.fromisoformat(day)
        if session.isoformat() != day:
            raise ValueError(f'Fecha diaria no canónica para {symbol}: {day}')
        end = session_end(symbol, session)
        reason = None
        if session.year not in MARKET_CALENDAR_YEARS:
            reason = "calendario no verificado"
        elif session > cutoff.astimezone(NY).date():
            reason = "fecha futura"
        elif end is None:
            reason = "día no negociable"
        elif end > cutoff:
            reason = "sesión regular aún abierta o no iniciada"
        if reason is not None:
            ERRORS.append({'source': 'Alpha Vantage', 'symbol': symbol,
                           'date': day, 'warning': reason})
            print(f'ADVERTENCIA mercado {symbol}: descartado {day} ({reason})')
            continue
        op, hi, lo, cl = (float(val[k]) for k in ('1. open', '2. high', '3. low', '4. close'))
        vol = int(val['5. volume'])
        if not (0 < lo <= min(op, cl) <= max(op, cl) <= hi and vol >= 0):
            raise ValueError(f'OHLCV inválido para {symbol} en {day}')
        rows.append({'date': day, 'open': val['1. open'], 'high': val['2. high'],
                     'low': val['3. low'], 'close': val['4. close'], 'volume': val['5. volume'],
                     'symbol': symbol, 'source': 'Alpha Vantage', 'retrieved_at_utc': STAMP})
    if not rows or rows[-1]['date'] != expected.isoformat():
        raise ValueError(f'Falta último cierre esperado {expected.isoformat()} para {symbol}')
    if len(rows) < 21:
        raise ValueError(f'Solo {len(rows)} sesiones para {symbol}')
    save_csv(f'market_{symbol}.csv', rows, list(rows[0]))
    SUMMARY['markets'][symbol] = {'last_date': rows[-1]['date'], 'last_close': float(rows[-1]['close']),
                                  'last_volume': int(rows[-1]['volume']), 'observations': len(rows)}


def fred(series_id, key):
    data = fetch('https://api.stlouisfed.org/fred/series/observations', {
        'series_id': series_id, 'api_key': key, 'file_type': 'json', 'observation_start': '2016-01-01'})
    retrieved_at = datetime.now(timezone.utc).isoformat()
    if 'observations' not in data:
        raise ValueError(f'FRED sin observaciones: {str(data.get("error_message", "respuesta inválida"))[:180]}')
    rows = []
    for v in data['observations']:
        if v.get('value') in ('.', None, ''):
            continue
        datetime.strptime(v['date'], '%Y-%m-%d')
        float(v['value'])
        rows.append({'date': v['date'], 'value': v['value'], 'series': series_id,
                     'source': 'FRED', 'retrieved_at_utc': retrieved_at})
    rows.sort(key=lambda r: r['date'])
    if not rows:
        raise ValueError('Serie FRED sin observaciones válidas')
    save_csv(f'fred_{series_id}.csv', rows, list(rows[0]))
    SUMMARY['macro'][series_id] = {'last_date': rows[-1]['date'],
                                   'last_value': float(rows[-1]['value']), 'observations': len(rows)}
    if series_id == H10_SERIES:
        # Preserve only the relevant expected-week dates in the summary, not a second history.
        found = [r['date'] for r in rows]
        schedule, _ = h10_metadata(rows[-1]['date'], datetime.fromisoformat(STAMP), found)
        SUMMARY['macro'][series_id]['h10_week_observation_dates'] = sorted(
            set(found) & set(schedule['expected_week_dates'] or []))


def main():
    global STAMP
    STAMP = datetime.now(timezone.utc).isoformat()
    SUMMARY.update(collected_at_utc=STAMP, markets={}, macro={}, complete=False)
    ERRORS.clear()
    av, fk = os.environ.get('ALPHAVANTAGE_API_KEY'), os.environ.get('FRED_API_KEY')
    # Evitar reutilizar como actuales los CSV de una ejecución anterior que falle.
    for symbol in SYMBOLS:
        (OUT / f'market_{symbol}.csv').unlink(missing_ok=True)
    for series in SERIES:
        (OUT / f'fred_{series}.csv').unlink(missing_ok=True)
    if not av or not fk:
        ERRORS.append({'error': 'Faltan secretos ALPHAVANTAGE_API_KEY o FRED_API_KEY'})
        save_report()
        print('Faltan secretos ALPHAVANTAGE_API_KEY o FRED_API_KEY', file=sys.stderr)
        return 1
    for symbol in SYMBOLS:
        try:
            market(symbol, av)
            print('OK mercado:', symbol)
        except Exception as exc:
            ERRORS.append({'source': 'Alpha Vantage', 'symbol': symbol, 'error': safe_error(exc, av)})
            print('ERROR mercado:', symbol, type(exc).__name__)
        time.sleep(1)
    for series in SERIES:
        try:
            fred(series, fk)
            print('OK macro:', series)
        except Exception as exc:
            ERRORS.append({'source': 'FRED', 'series': series, 'error': safe_error(exc, fk)})
            print('ERROR macro:', series, type(exc).__name__)
    SUMMARY['complete'] = len(SUMMARY['markets']) == len(SYMBOLS) and len(SUMMARY['macro']) == len(SERIES)
    save_report()
    if not SUMMARY['complete']:
        print(f'RECOPILACIÓN INCOMPLETA: {len(SUMMARY["markets"])}/{len(SYMBOLS)} mercados, '
              f'{len(SUMMARY["macro"])}/{len(SERIES)} series macro', file=sys.stderr)
    return 0 if SUMMARY['complete'] else 1


if __name__ == '__main__':
    sys.exit(main())
