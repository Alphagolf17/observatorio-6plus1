"""One-off ALFRED archive audit. Prints only coverage and non-value metadata."""
import csv
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from alfred_disponibilidad import Archive, SERIES

endpoint = "https://api.stlouisfed.org/fred/series/observations"
start, end = "2015-12-01", "2026-12-02"
price_path = Path("historico_inicial/market_SPY_adjusted.csv")
with price_path.open(encoding="utf-8-sig", newline="") as stream:
    sessions = sorted({date.fromisoformat(r["date"]) for r in csv.DictReader(stream)
                       if "2016-01-01" <= r["date"] <= end})
if not sessions:
    raise SystemExit("No hay sesiones en el intervalo")
key = os.getenv("FRED_API_KEY")
if not key:
    raise SystemExit("No hay clave configurada para la fuente oficial FRED")

def retrieve(symbol):
    params = dict(series_id=symbol, api_key=key, file_type="json", units="lin",
                  output_type=1, realtime_start=start, realtime_end=end,
                  observation_start=start, observation_end=end, limit=10000)
    blob = None
    acc = []
    for _ in range(20):
        params["offset"] = len(acc)
        req = Request(endpoint + "?" + urlencode(params))
        with urlopen(req, timeout=30) as f:
            page = json.load(f)
        if page["offset"] != len(acc):
            raise ValueError("unexpected offset")
        if blob is None:
            blob = page
        if any(page[x] != blob[x] for x in ("count", "realtime_start", "realtime_end", "output_type", "units")):
            raise ValueError("page metadata changed")
        rows = page["observations"]
        acc.extend(rows)
        if len(acc) == blob["count"]:
            return dict(blob, observations=acc, offset=0)
        if not rows or len(acc) > blob["count"]:
            raise ValueError("incomplete or overlapping pages")
    raise ValueError("pagination limit")

def short_diagnosis(symbol):
    windows = (("2016-01-01", "2016-03-31"), ("2020-03-01", "2020-05-31"),
               ("2024-01-01", "2024-03-31"), ("2026-09-01", "2026-11-30"))
    result = []
    for lo, hi in windows:
        params = dict(series_id=symbol, api_key=key, file_type="json", units="lin",
                      output_type=1, realtime_start=lo, realtime_end=hi,
                      observation_start=lo, observation_end=hi, limit=10000)
        try:
            with urlopen(Request(endpoint + "?" + urlencode(params)), timeout=25) as f:
                raw = json.load(f)
            lo_, hi_ = date.fromisoformat(raw["realtime_start"]), date.fromisoformat(raw["realtime_end"])
            issues = Counter()
            for row in raw["observations"]:
                obs = date.fromisoformat(row["date"])
                a = date.fromisoformat(row["realtime_start"])
                b = date.fromisoformat(row["realtime_end"])
                is_missing = row["value"] in ("", ".", None)
                label = "missing" if is_missing else "numeric"
                for condition, reason in ((a < lo_, "start_before_requested"),
                                          (b > hi_, "end_after_requested"),
                                          (a > b, "range_inverted"),
                                          (obs > a, "observation_after_start")):
                    if condition:
                        issues[f"{reason}_{label}"] += 1
            arc = Archive(raw, quarantine_future_observations=True)
            days = [d for d in sessions if lo < d.isoformat() <= hi]
            result.append({"start": lo, "end": hi, "observations": len(arc.dates),
                           "quarantined": arc.quarantined_future_rows, "interval_issues": issues,
                           "states": Counter(arc.at(d, max_age=7)["status"] for d in days)})
        except (HTTPError, URLError) as exc:
            result.append({"start": lo, "end": hi, **safe_error(exc)})
        except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
            result.append({"start": lo, "end": hi, "status": "rejected_source_payload_or_intervals", "validation_reason": validation_reason(exc)})
    return result

def validation_reason(exc):
    if not isinstance(exc, ValueError):
        return type(exc).__name__
    for prefix, code in (("Intervalo inválido", "interval_invalid"),
                         ("Versiones superpuestas", "overlap"),
                         ("Fecha no canónica", "date_format"),
                         ("Valor no finito", "non_finite"),
                         ("Respuesta paginada", "pagination"),
                         ("Se necesita", "metadata")):
        if str(exc).startswith(prefix):
            return code
    return "validation_unknown"

def safe_error(exc):
    label = "not_classified"
    if isinstance(exc, HTTPError):
        try:
            msg = json.loads(exc.read(4096)).get("error_message", "").lower()
        except (ValueError, TypeError, AttributeError):
            msg = ""
        if "realtime" in msg and any(s in msg for s in ("limit", "maximum", "range", "too many", "timespan", "exceed")):
            label = "real_time_range_or_limit"
        elif "too many" in msg or "exceed" in msg or "maximum" in msg:
            label = "provider_limit"
        elif "no vintage" in msg or "does not exist" in msg or "not available" in msg:
            label = "archive_not_available_for_request"
        elif "api_key" in msg or "api key" in msg:
            label = "api_authentication"
        elif "observation" in msg and ("date" in msg or "range" in msg):
            label = "observation_range"
        elif "invalid" in msg or "parameter" in msg:
            label = "request_parameter"
    return {"status": "source_error", "error_type": type(exc).__name__,
            "http_status": getattr(exc, "code", None), "reason_class": label}

results = {}
for symbol in ("VIXCLS",):
    try:
        raw = retrieve(symbol)
        ar = Archive(raw)
        max_age = 12 if symbol in ("WALCL", "WTREGEN") else 7
        bins = {"2016_2022": Counter(), "2023_plus": Counter()}
        first = latest = first_uncensored = None
        delays = []
        strictly_revised = 0
        for obs, (_, vv) in ar.versions.items():
            first_real = next((v.start for v in vv if v.value is not None), None)
            if first_real and first_real > ar.start:
                delays.append((first_real - obs).days)
            strictly_revised += len({v.value for v in vv if v.value is not None}) > 1
        for session in sessions:
            row = ar.at(session, max_age=max_age)
            bin_ = "2016_2022" if session.year < 2023 else "2023_plus"
            bins[bin_][row["status"]] += 1
            if row["status"] == "available":
                selected = {k: row[k] for k in ("observation_date", "vintage_start", "vintage_start_possibly_clipped")}
                selected["session"] = session.isoformat()
                first = first or selected
                latest = selected
                if not selected["vintage_start_possibly_clipped"]:
                    first_uncensored = first_uncensored or selected
        qs = sorted(delays)
        lag = {k:qs[min(len(qs)-1,int((len(qs)-1)*p))] for k,p in [("p10",.1),("median",.5),("p90",.9)]} if qs else {}
        results[symbol] = {"versions": len(raw["observations"]), "observations": len(ar.dates),
                           "observations_revised_to_distinct_value": strictly_revised,
                           "period_status": bins, "first_available": first,
                           "first_available_not_left_censored": first_uncensored,
                           "last_available": latest, "lag_days_excluding_left_censor": lag}
    except (HTTPError, URLError) as exc:
        results[symbol] = safe_error(exc)
        if getattr(exc, "code", None) == 400:
            results[symbol]["short_windows"] = short_diagnosis(symbol)
    except (ValueError, KeyError, TypeError, ArithmeticError):
        results[symbol] = {"status": "rejected_source_payload_or_intervals"}
print(json.dumps({"as_of_start":start,"as_of_end":end,"market_first":sessions[0].isoformat(),
                  "market_last":sessions[-1].isoformat(),"market_sessions":len(sessions),
                  "series":results}, ensure_ascii=True, indent=2))
if not all("states" in w for row in results.values() for w in row.get("short_windows", [])):
    raise SystemExit(2)
