"""Download restricted inputs only to runner temp for the isolated pilot."""
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from piloto_macro import SYMBOLS

ENDPOINT = "https://api.stlouisfed.org/fred/series/observations"
START, END = "2015-12-01", "2026-12-02"


def retrieve(symbol, key):
    params = dict(series_id=symbol, api_key=key, file_type="json", units="lin",
                  output_type=1, realtime_start=START, realtime_end=END,
                  observation_start=START, observation_end=END, limit=10000)
    first, acc = None, []
    for _ in range(20):
        params["offset"] = len(acc)
        with urlopen(ENDPOINT+"?"+urlencode(params), timeout=30) as f:
            page = json.load(f)
        if page["offset"] != len(acc):
            raise ValueError("unexpected offset")
        if first is None:
            first = page
        if any(page[x] != first[x] for x in ("count","realtime_start","realtime_end","output_type","units")):
            raise ValueError("page metadata changed")
        rows = page["observations"]
        acc.extend(rows)
        if len(acc) == first["count"]:
            return dict(first, observations=acc, offset=0)
        if not rows or len(acc)>first["count"]:
            break
    raise ValueError("incomplete pagination")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    key = os.getenv("FRED_API_KEY")
    if not key:
        raise SystemExit("FRED_API_KEY unavailable")
    for s in SYMBOLS:
        try:
            payload = retrieve(s,key)
        except Exception as exc:
            status = getattr(exc,"code",None)
            raise SystemExit(f"{s}: {type(exc).__name__} {status or ''}") from None
        (out/f"{s}.json").write_text(json.dumps(payload),encoding="utf-8")
