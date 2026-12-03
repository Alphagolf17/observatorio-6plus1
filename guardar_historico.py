"""Conserva CSV diarios de output/ en historico/ sin borrar fechas anteriores.
Solo almacena series públicas; no lee ni escribe claves API.
"""
from pathlib import Path
import csv
import os
from datetime import date, datetime, timezone
from decimal import Decimal

SOURCE = Path('output')
DEST = Path('historico')


def load_rows(path):
    if not path.exists():
        return [], []
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or 'date' not in reader.fieldnames:
            raise ValueError(f'CSV sin columna date: {path}')
        return reader.fieldnames, list(reader)


# No hacemos backfill desde el CSV consolidado: sus revisiones previas se perdieron.
# Hora de recogida = cota de lo que esta copia conocía, no fecha de publicación de FRED.
VINTAGE_FIELDS = ('date', 'known_at_utc', 'value')


def utc_instant(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError('Se requiere una hora de recogida con zona')
    return parsed.astimezone(timezone.utc)


def observation_value(value):
    parsed = Decimal(value)
    if not parsed.is_finite():
        raise ValueError('Valor FRED no finito')
    return parsed


def latest_versions(rows, as_of=None):
    latest = {}
    for row in rows:
        day = date.fromisoformat(row['date']).isoformat()
        known = utc_instant(row['known_at_utc'])
        value = observation_value(row['value'])
        if as_of is not None and known > as_of:
            continue
        previous = latest.get(day)
        if previous is None or known > previous[0]:
            latest[day] = (known, value, row)
        elif known == previous[0] and value != previous[1]:
            raise ValueError(f'Versiones FRED en conflicto: {day} {known.isoformat()}')
    return latest


def fred_as_of(vintage_path, cutoff):
    """Última versión recogida de cada fecha al corte indicado, sin rellenar ausencias."""
    _, rows = load_rows(vintage_path)
    return {day: item[2] for day, item in sorted(latest_versions(rows, utc_instant(cutoff)).items())}


def record_fred_versions(source, rows):
    target = DEST / 'fred_vintages' / source.name
    cols, old = load_rows(target)
    if cols and tuple(cols) != VINTAGE_FIELDS:
        raise ValueError(f'Esquema de versiones FRED no válido: {target}')
    previous = latest_versions(old)
    added = []
    seen = set()
    for row in rows:
        day = date.fromisoformat(row['date']).isoformat()
        if day in seen:
            raise ValueError(f'Fecha FRED duplicada en una recogida: {day}')
        seen.add(day)
        known = utc_instant(row['retrieved_at_utc'])
        value = observation_value(row['value'])
        earlier = previous.get(day)
        if earlier is not None:
            if known < earlier[0] or (known == earlier[0] and value != earlier[1]):
                raise ValueError(f'Recogida FRED fuera de orden o contradictoria: {day}')
            if value == earlier[1]:
                continue
        added.append({'date': day, 'known_at_utc': known.isoformat(), 'value': row['value']})
    if not added:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix('.csv.tmp')
    try:
        with temp.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=VINTAGE_FIELDS)
            writer.writeheader()
            writer.writerows(old)
            writer.writerows(added)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    print(f'{source.name}: {len(added)} versiones FRED nuevas')


def merge_one(source):
    target = DEST / source.name
    old_cols, old_rows = load_rows(target)
    new_cols, new_rows = load_rows(source)
    if not new_rows:
        print(f'Sin datos nuevos: {source.name}')
        return
    if source.name.startswith('fred_'):
        captured_times = {utc_instant(row['retrieved_at_utc']) for row in new_rows}
        if len(captured_times) != 1:
            raise ValueError(f'El CSV FRED debe representar una sola recogida: {source.name}')
        earlier_times = [utc_instant(row['retrieved_at_utc']) for row in old_rows
                         if row.get('retrieved_at_utc')]
        if earlier_times and next(iter(captured_times)) < max(earlier_times):
            raise ValueError(f'El CSV FRED es anterior a la última recogida: {source.name}')
        record_fred_versions(source, new_rows)
    cols = list(dict.fromkeys(old_cols + new_cols))
    # El CSV consolidado conserva la revisión más reciente; el registro FRED conserva las anteriores.
    # No se eliminan fechas históricas que falten en una respuesta de API.
    rows = {r['date']: r for r in old_rows if r.get('date')}
    for row in new_rows:
        if row.get('date'):
            rows[row['date']] = row
    DEST.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix('.csv.tmp')
    with temp.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        writer.writeheader()
        for date in sorted(rows):
            writer.writerow(rows[date])
    os.replace(temp, target)
    print(f'{source.name}: {len(old_rows)} previas + {len(new_rows)} recibidas => {len(rows)} fechas')


def main():
    sources = sorted(SOURCE.glob('market_*.csv')) + sorted(SOURCE.glob('fred_*.csv'))
    if not sources:
        raise SystemExit('ERROR: no hay CSV en output/. No se guardará un histórico vacío.')
    for source in sources:
        merge_one(source)
    print(f'Histórico actualizado: {len(sources)} series.')


if __name__ == '__main__':
    main()
