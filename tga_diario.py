"""Normalize Treasury DTS Table I without inventing publication timestamps."""
import argparse
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

SOURCE = "https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/operating-cash-balance"
API = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance"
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


def _complete_rows(payload):
    rows = payload["data"]
    if payload["links"]["next"] is not None or len(rows) != payload["meta"]["total-count"]:
        raise ValueError("incomplete or paginated Treasury response")
    return rows


def latest():
    """Fetch a small complete window; time-stamp the actual response."""
    cutoff = datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=14)
    query = urlencode({
        "filter": f"record_date:gte:{cutoff.isoformat()}",
        "page[size]": 100,
        "sort": "record_date",
        "fields": "record_date,account_type,open_today_bal,close_today_bal",
    })
    with urlopen(f"{API}?{query}", timeout=15) as result:
        payload = json.load(result)
        retrieved_at = datetime.now(timezone.utc).isoformat()
    return normalize(_complete_rows(payload), retrieved_at)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?", help="complete Treasury API JSON")
    parser.add_argument("--retrieved-at", help="actual capture timestamp, ISO 8601 with zone")
    parser.add_argument("--latest", action="store_true", help="fetch the latest window without credentials")
    args = parser.parse_args()
    if args.latest:
        if args.input is not None or args.retrieved_at is not None:
            parser.error("--latest cannot be combined with a saved input")
        result = latest()
    else:
        if args.input is None or args.retrieved_at is None:
            parser.error("provide --latest or a saved input with --retrieved-at")
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        result = normalize(_complete_rows(payload), args.retrieved_at)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
