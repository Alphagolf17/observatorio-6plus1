"""Normalize Treasury DTS Table I without inventing publication timestamps."""
import argparse
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SOURCE = "https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/operating-cash-balance"
RENAME = date(2021, 10, 1)
REDESIGN = date(2022, 4, 18)
LEGACY = "Federal Reserve Account"
PRE_REDESIGN = "Treasury General Account (TGA)"
CLOSE = PRE_REDESIGN + " Closing Balance"
TARGETS = {LEGACY, PRE_REDESIGN, CLOSE}


def normalize(rows, retrieved_at):
    """Use a complete API response (unfiltered by account) for the dates required."""
    dt = datetime.fromisoformat(retrieved_at)
    if dt.utcoffset() is None:
        raise ValueError("retrieved_at requires a time zone")
    if not isinstance(rows, list) or not rows:
        raise ValueError("no DTS rows")
    capture_day = dt.astimezone(ZoneInfo("America/New_York")).date()
    by_date = {}
    for row in rows:
        raw_date = row["record_date"]
        day = date.fromisoformat(raw_date)
        if day.isoformat() != raw_date:
            raise ValueError("noncanonical DTS date")
        if day > capture_day:
            raise ValueError(f"DTS date after capture: {day}")
        kind = row["account_type"]
        expected = CLOSE if day >= REDESIGN else PRE_REDESIGN if day >= RENAME else LEGACY
        current = by_date.setdefault(day, [])
        if kind in TARGETS:
            if kind != expected:
                raise ValueError(f"unexpected TGA schema for {day}: {kind}")
            field = "open_today_bal" if day >= REDESIGN else "close_today_bal"
            value = str(row[field])
            if not re.fullmatch(r"[0-9]+", value):
                raise ValueError(f"invalid TGA close for {day}")
            current.append(int(value))
    if any(len(values) != 1 for values in by_date.values()):
        raise ValueError("expected exactly one TGA close for each returned date")
    return {
        "source": SOURCE,
        "unit": "USD millions",
        "retrieved_at": dt.astimezone(timezone.utc).isoformat(),
        "point_in_time_history": False,
        "observations": [
            {"statement_date": day.isoformat(), "balance": values[0], "published_at": None}
            for day, values in sorted(by_date.items())
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="complete Treasury API JSON")
    parser.add_argument("--retrieved-at", required=True, help="actual capture timestamp, ISO 8601 with zone")
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    rows = payload["data"]
    if payload["links"]["next"] is not None or len(rows) != payload["meta"]["total-count"]:
        raise ValueError("incomplete or paginated Treasury response")
    print(json.dumps(normalize(rows, args.retrieved_at), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
