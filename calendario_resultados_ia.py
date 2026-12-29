"""Agenda manual de resultados de ASML y TSMC, período Q4 2026 explícito."""
import argparse
from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

UTC = timezone.utc
TSM = "https://investor.tsmc.com/english/quarterly-results/2026/q4"
ASML = "https://investor.asml.com/events/event-details/q4-and-full-year-2026-financial-results"
SCOPE = "Q4 2026"
MONTHS = {m: i for i, m in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), 1)}


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chunks = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden-1)

    def handle_data(self, data):
        if not self.hidden:
            self.chunks.append(data)


def visible(html):
    parser = VisibleText()
    parser.feed(html)
    return " ".join(" ".join(parser.chunks).split())


def unique(regex, text):
    matches = set(re.findall(regex, text, flags=re.I))
    if len(matches) != 1:
        raise ValueError("Evento no identificado de forma inequívoca")
    return matches.pop()


def event(symbol, kind, day, stamp=None):
    if not date(2027,1,1) <= day <= date(2027,3,31):
        raise ValueError("Fecha fuera del periodo previsto Q4 2026")
    return {"symbol": symbol, "period": SCOPE, "event_type": kind,
            "date_announced": day.isoformat(),
            "scheduled_utc": stamp.astimezone(UTC).isoformat() if stamp else None,
            "scheduled_madrid": stamp.astimezone(ZoneInfo("Europe/Madrid")).isoformat() if stamp else None,
            "timezone_source": "Asia/Taipei" if stamp else None,
            "status": "scheduled_not_confirmed", "actual_publication_utc": None}


def parse_tsm(html):
    weekday, month, day, year, hour, minute, eh, em = unique(
        r"TSMC Fourth Quarter 2026 Earnings Conference will be held on "
        r"(\w+), (\w+) (\d{1,2}), (\d{4}), at (\d{1,2}):(\d{2}) Taiwan time\s*/\s*"
        r"(\d{1,2}):(\d{2})\s*Eastern Time", visible(html))
    d = date(int(year), MONTHS[month.title()], int(day))
    stamp = datetime.combine(d, time(int(hour), int(minute)), ZoneInfo("Asia/Taipei"))
    eastern = stamp.astimezone(ZoneInfo("America/New_York"))
    weekdays = ("Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday")
    if weekdays[d.weekday()].lower() != weekday.lower() or (eastern.hour,eastern.minute) != (int(eh),int(em)):
        raise ValueError("Día u horarios oficiales en conflicto")
    return event("TSM", "earnings_conference", d, stamp)


def parse_asml(html):
    month, day, year = unique(r"Q4 2026\s+([A-Za-z]{3}) (\d{1,2}), (\d{4})\s+Quarterly and full-year results",
                              visible(html))
    months = {m[:3].lower(): i for m,i in MONTHS.items()}
    return event("ASML", "quarterly_and_full_year_results_date", date(int(year),months[month.lower()],int(day)))


def manual_asml(data, now):
    if data["source"] != ASML or data["period"] != SCOPE or data["event_type"] != "quarterly_and_full_year_results_date":
        raise ValueError("Evidencia manual incompatible")
    captured = datetime.fromisoformat(data["captured_utc"])
    if captured.utcoffset() != timedelta(0) or not timedelta(0) <= now-captured <= timedelta(hours=48):
        raise ValueError("Evidencia manual ausente o antigua")
    return event("ASML", data["event_type"], date.fromisoformat(data["date_announced"])), captured


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent":"Mozilla/5.0"}), timeout=12) as res:
        if res.geturl() != url:
            raise ValueError("Redireccion no verificada")
        raw = res.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Documento demasiado grande")
        return raw.decode("utf-8")


def run(now, loader=fetch, evidence=None):
    if now.utcoffset() is None:
        raise ValueError("Corte sin zona")
    now = now.astimezone(UTC)
    sources, events = {}, []
    for symbol, url, parse in (("TSM",TSM,parse_tsm), ("ASML",ASML,parse_asml)):
        try:
            result = parse(loader(url))
            captured = datetime.now(UTC)
            mode = "direct_ir"
            reason = None
        except (OSError, ValueError, KeyError) as exc:
            reason = type(exc).__name__
            if symbol != "ASML" or evidence is None:
                sources[symbol] = {"status":"unavailable", "source":url, "reason":reason}
                continue
            try:
                result, captured = manual_asml(evidence, now)
                mode = "manual_ir_evidence"
            except (ValueError, KeyError, TypeError):
                sources[symbol] = {"status":"unavailable", "source":url,
                                   "reason":reason, "manual_evidence":"rejected"}
                continue
        stamp = result["scheduled_utc"]
        if (stamp and datetime.fromisoformat(stamp) < now) or date.fromisoformat(result["date_announced"]) < now.date():
            sources[symbol] = {"status":"past_schedule_not_verified", "source":url}
            continue
        meta = {"status":mode, "source":url,"captured_utc":captured.isoformat()}
        if reason:
            meta["direct_failure"] = reason
        sources[symbol] = meta
        events.append({**result, "source":url, "captured_utc":captured.isoformat(), "capture_mode":mode})
    n = len(events)
    return {"scope":SCOPE,"requested_utc":now.isoformat(),
            "status":"complete" if n==2 else "partial" if n else "unavailable",
            "coverage":n,"expected":2, "sources":sources,
            "events": sorted(events,key=lambda e:e["date_announced"]),
            "limitations":"Agenda programada, no resultados publicados. Hora de conferencia TSM no es hora de publicación; "
                          "ASML solo fecha. Evidencia manual no equivale a consulta directa; sin renovación automática."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asml-evidence", type=Path, help="JSON de consulta manual oficial, máximo 48h")
    args = parser.parse_args()
    evidence = None
    if args.asml_evidence:
        try:
            evidence = json.loads(args.asml_evidence.read_text())
        except (OSError, ValueError):
            evidence = {}
    payload = run(datetime.now(UTC), evidence=evidence)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return int(payload["coverage"]==0)


if __name__ == "__main__":
    raise SystemExit(main())
