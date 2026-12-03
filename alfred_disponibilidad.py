"""Reproduce qué versión macro constaba en ALFRED antes de cada sesión."""
import argparse
import csv
import json
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

SERIES = ("WALCL", "WTREGEN", "RRPONTSYD", "DGS10", "DFII10",
          "BAMLH0A0HYM2", "VIXCLS", "DTWEXBGS")
DAY = timedelta(days=1)


def day(raw):
    parsed = date.fromisoformat(raw)
    if raw != parsed.isoformat():
        raise ValueError(f"Fecha no canónica: {raw!r}")
    return parsed


@dataclass(frozen=True)
class Version:
    start: date
    end: date
    value: str | None


class Archive:
    """Intervalos de vigencia inclusivos, por fecha de observación."""

    def __init__(self, response, *, quarantine_future_observations=False):
        if response["output_type"] != 1 or response.get("units", "lin") != "lin":
            raise ValueError("Se necesita ALFRED output_type=1 sin transformaciones")
        self.start = day(response["realtime_start"])
        self.end = day(response["realtime_end"])
        if self.start >= self.end:
            raise ValueError("Se necesita un intervalo de tiempo real histórico")
        observations = response["observations"]
        if response["offset"] != 0 or response["count"] != len(observations):
            raise ValueError("Respuesta paginada o incompleta: reúne todas las páginas")
        groups = {}
        self.quarantined_future_rows = 0
        for row in observations:
            observed = day(row["date"])
            start, end = day(row["realtime_start"]), day(row["realtime_end"])
            if not self.start <= start <= end <= self.end:
                raise ValueError(f"Intervalo inválido para {observed}")
            if observed > start:
                if not quarantine_future_observations:
                    raise ValueError(f"Observación posterior al inicio para {observed}")
                self.quarantined_future_rows += 1
                continue
            raw = row["value"]
            value = None if raw in (".", "", None) else str(raw)
            if value is not None and not Decimal(value).is_finite():
                raise ValueError(f"Valor no finito para {observed}")
            groups.setdefault(observed, []).append(Version(start, end, value))
        self.versions = {}
        for observed, versions in groups.items():
            ordered = sorted(versions, key=lambda x: x.start)
            if any(a.end >= b.start for a, b in zip(ordered, ordered[1:])):
                raise ValueError(f"Versiones superpuestas para {observed}")
            self.versions[observed] = ([x.start for x in ordered], ordered)
        self.dates = sorted(groups)

    def at(self, session, max_age=None, on_or_before=None):
        """Última observación utilizable para una fecha de decisión de NY.

        Sin hora de publicación no se usa el vintage de ese mismo día.
        Una revisión explícita a valor ausente no resucita el dato retirado.
        """
        cutoff = session - DAY
        if not self.start <= cutoff <= self.end:
            return {"status": "outside_archive", "cutoff": cutoff.isoformat()}
        upper = min(cutoff, on_or_before) if on_or_before is not None else cutoff
        pos = bisect_right(self.dates, upper)
        for i in range(pos - 1, -1, -1):
            observed = self.dates[i]
            starts, versions = self.versions[observed]
            current = bisect_right(starts, cutoff) - 1
            if current < 0:
                continue
            row = versions[current]
            if row.end < cutoff or row.value is None:
                continue
            age = (session - observed).days
            return {
                "status": "available" if max_age is None or age <= max_age else "stale",
                "cutoff": cutoff.isoformat(), "observation_date": observed.isoformat(),
                "vintage_start": row.start.isoformat(), "value": row.value,
                "observation_age_days": age,
                "vintage_start_possibly_clipped": row.start == self.start,
            }
        return {"status": "unavailable", "cutoff": cutoff.isoformat()}


def build(directory, sessions, *, quarantine_future_observations=False):
    archives = {}
    for symbol in SERIES:
        path = directory / f"{symbol}.json"
        if path.exists():
            archives[symbol] = Archive(json.loads(path.read_text(encoding="utf-8")),
                                       quarantine_future_observations=quarantine_future_observations)
    if not archives:
        raise ValueError("No hay archivos de series ALFRED")
    dates = [day(s) for s in sessions]
    if not dates or dates != sorted(set(dates)):
        raise ValueError("Las sesiones deben estar ordenadas, sin duplicados")
    rows = []
    for session in dates:
        rows.append({"session": session.isoformat(), "series": {
            symbol: (archives[symbol].at(session, max_age=12 if symbol in ("WALCL", "WTREGEN") else 7)
                     if symbol in archives else {"status": "missing_archive"})
            for symbol in SERIES
        }})
    return {"schema_version": 1, "timezone": "America/New_York",
            "availability_rule": "previous_calendar_day_no_same_day_without_release_time",
            "source": "ALFRED real-time periods (output_type=1)",
            "quarantined_future_rows": {k: a.quarantined_future_rows for k, a in archives.items()},
            "sessions": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_dir", type=Path)
    parser.add_argument("market_sessions_csv", type=Path, help="Sesiones de NY en columna date")
    parser.add_argument("result_json", type=Path)
    parser.add_argument("--quarantine-future-observations", action="store_true",
                        help="Descarta filas cuya observación sea posterior al inicio declarado.")
    args = parser.parse_args()
    with args.market_sessions_csv.open(newline="", encoding="utf-8-sig") as f:
        out = build(args.archive_dir, [r["date"] for r in csv.DictReader(f)],
                    quarantine_future_observations=args.quarantine_future_observations)
    temp = args.result_json.with_suffix(args.result_json.suffix + ".tmp")
    temp.write_text(json.dumps(out, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(args.result_json)


if __name__ == "__main__":
    main()
