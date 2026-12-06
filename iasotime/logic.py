"""Pure business logic (no Streamlit, no database) so it can be unit-tested."""
from __future__ import annotations

import math
import re
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from typing import Any, Iterable

import pandas as pd

from .config import (
    CODE_TO_KIND,
    KIND_CODES,
    LATE_GRACE_MIN,
    REQUEST_TYPES,
    SHIFT_KINDS,
    TZ,
)

# --------------------------------------------------------------------------- time


def now_local() -> datetime:
    return datetime.now(TZ)


def today_local() -> date:
    return now_local().date()


def parse_ts(value: Any) -> datetime | None:
    """Parse a Supabase timestamptz (ISO string) into an aware datetime in UB time."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    return dt.astimezone(TZ)


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def parse_time(value: Any) -> time | None:
    if value is None or value == "":
        return None
    if isinstance(value, time):
        return value
    return time.fromisoformat(str(value)[:8])


def at_local(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=TZ)


def fmt_time(dt: datetime | None) -> str:
    return dt.astimezone(TZ).strftime("%H:%M") if dt else "—"


def fmt_minutes(minutes: float | int | None) -> str:
    if minutes is None:
        return "—"
    m = int(round(minutes))
    sign = "-" if m < 0 else ""
    m = abs(m)
    return f"{sign}{m // 60}ц {m % 60:02d}м"


# ------------------------------------------------------------------------ geo


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance in metres between two GPS points."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_branch(lat: float, lng: float, branches: Iterable[dict]) -> tuple[dict | None, float | None]:
    best, best_d = None, None
    for b in branches:
        d = haversine_m(lat, lng, float(b["lat"]), float(b["lng"]))
        if best_d is None or d < best_d:
            best, best_d = b, d
    return best, best_d


def check_location(
    lat: float, lng: float, accuracy: float | None, branches: list[dict], assigned_branch_id: str | None
) -> dict:
    """Decide whether a clock-in/out at (lat, lng) is allowed.

    The employee may clock in at any active branch whose radius they are inside
    (pharmacists sometimes cover another branch). GPS accuracy is added as
    tolerance, capped at 50 m so a very poor fix cannot pass from far away.
    """
    tolerance = min(float(accuracy or 0), 50.0)
    inside = []
    for b in branches:
        d = haversine_m(lat, lng, float(b["lat"]), float(b["lng"]))
        if d <= float(b["radius_m"]) + tolerance:
            inside.append((b, d))
    if inside:
        # Prefer the assigned branch, otherwise the closest one.
        inside.sort(key=lambda bd: (bd[0]["id"] != assigned_branch_id, bd[1]))
        b, d = inside[0]
        return {"ok": True, "branch": b, "distance_m": round(d)}
    b, d = nearest_branch(lat, lng, branches)
    return {"ok": False, "branch": b, "distance_m": round(d) if d is not None else None}


# ---------------------------------------------------------------- calendar cells


_WORK_RE = re.compile(r"^\s*(\d{1,2})(?::(\d{2}))?\s*-\s*(\d{1,2})(?::(\d{2}))?\s*$")


def parse_cell(code: Any) -> dict | None:
    """'09-21' / '9:30-18' → work shift; 'АМ', 'ЭА', … → non-work day; '' → nothing."""
    if code is None:
        return None
    code = str(code).strip()
    if not code or code.lower() == "nan":
        return None
    if code.upper() in CODE_TO_KIND:
        return {"kind": CODE_TO_KIND[code.upper()], "start_time": None, "end_time": None}
    m = _WORK_RE.match(code)
    if not m:
        raise ValueError(f"Танигдаагүй код: {code!r}")
    h1, m1, h2, m2 = int(m[1]), int(m[2] or 0), int(m[3]), int(m[4] or 0)
    if not (0 <= h1 <= 23 and 0 <= h2 <= 24 and m1 < 60 and m2 < 60):
        raise ValueError(f"Буруу цаг: {code!r}")
    end = time(23, 59) if h2 == 24 else time(h2, m2)
    start = time(h1, m1)
    if end <= start:
        raise ValueError(f"Дуусах цаг эхлэхээс өмнө байна: {code!r}")
    return {"kind": "work", "start_time": start, "end_time": end}


def format_cell(shift: dict | None) -> str:
    if not shift:
        return ""
    kind = shift.get("kind")
    if kind != "work":
        return KIND_CODES.get(kind, "")
    st_, en = parse_time(shift.get("start_time")), parse_time(shift.get("end_time"))
    if not st_ or not en:
        return ""

    def f(t: time) -> str:
        return f"{t.hour:02d}" if t.minute == 0 else f"{t.hour:02d}:{t.minute:02d}"

    return f"{f(st_)}-{f(en)}"


def month_days(year: int, month: int) -> list[date]:
    return [date(year, month, d) for d in range(1, monthrange(year, month)[1] + 1)]


# ------------------------------------------------------------------- attendance


def break_minutes(breaks: Iterable[dict], until: datetime | None = None) -> float:
    total = 0.0
    for br in breaks:
        s = parse_ts(br.get("break_start"))
        e = parse_ts(br.get("break_end")) or until
        if s and e and e > s:
            total += (e - s).total_seconds() / 60
    return total


def worked_minutes(entry: dict, breaks: Iterable[dict] = (), until: datetime | None = None) -> float | None:
    cin = parse_ts(entry.get("clock_in"))
    cout = parse_ts(entry.get("clock_out")) or until
    if not cin or not cout or cout <= cin:
        return None
    return (cout - cin).total_seconds() / 60 - break_minutes(breaks, until=cout)


def attendance_status(shift: dict | None, entries: list[dict], now: datetime) -> dict:
    """Status of one employee for one day.

    Returns dict(status, late_min, first_in) where status is one of:
    no_shift, off, upcoming, on_time, late, absent.
    """
    first_in = min((parse_ts(e["clock_in"]) for e in entries if e.get("clock_in")), default=None)
    if not shift:
        return {"status": "no_shift", "late_min": 0, "first_in": first_in}
    if shift.get("kind") != "work":
        return {"status": "off", "late_min": 0, "first_in": first_in}
    d = parse_date(shift["work_date"])
    start = at_local(d, parse_time(shift["start_time"]))
    deadline = start + timedelta(minutes=LATE_GRACE_MIN)
    if first_in is not None:
        late = max(0.0, (first_in - start).total_seconds() / 60)
        status = "late" if first_in > deadline else "on_time"
        return {"status": status, "late_min": round(late) if status == "late" else 0, "first_in": first_in}
    if now <= deadline:
        return {"status": "upcoming", "late_min": 0, "first_in": None}
    end = at_local(d, parse_time(shift["end_time"]))
    late = (min(now, end) - start).total_seconds() / 60
    return {"status": "absent", "late_min": round(late), "first_in": None}


STATUS_LABELS = {
    "no_shift": "Хуваарьгүй",
    "off": "Ажлын бус өдөр",
    "upcoming": "Ирээгүй (хугацаа болоогүй)",
    "on_time": "Цагтаа ирсэн",
    "late": "Хоцорсон",
    "absent": "Ирээгүй",
}


# ---------------------------------------------------------------------- reports


def _group(rows: Iterable[dict], key: str) -> dict[Any, list[dict]]:
    out: dict[Any, list[dict]] = {}
    for r in rows:
        out.setdefault(r[key], []).append(r)
    return out


def build_monthly_report(
    employees: list[dict],
    branches: list[dict],
    shifts: list[dict],
    entries: list[dict],
    breaks: list[dict],
    requests: list[dict],
    year: int,
    month: int,
    now: datetime | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (daily detail, per-employee summary) for one month."""
    now = now or now_local()
    branch_name = {b["id"]: b["name"] for b in branches}
    shift_by = {(s["employee_id"], str(s["work_date"])[:10]): s for s in shifts}
    entries_by = _group(entries, "employee_id")
    breaks_by_entry = _group(breaks, "entry_id")
    approved = [r for r in requests if r.get("status") == "approved"]
    ot_by = {}
    for r in approved:
        if r["type"] != "overtime":
            continue
        s, e = parse_ts(r.get("requested_start")), parse_ts(r.get("requested_end"))
        if s and e and e > s:
            k = (r["employee_id"], str(r["work_date"])[:10])
            ot_by[k] = ot_by.get(k, 0) + (e - s).total_seconds() / 60

    detail_rows, summary_rows = [], []
    days = month_days(year, month)
    for emp in sorted(employees, key=lambda e: (e.get("full_name") or "")):
        emp_entries = entries_by.get(emp["id"], [])
        by_day = _group(emp_entries, "work_date") if emp_entries else {}
        tot = {"sched": 0.0, "worked": 0.0, "late_n": 0, "late_min": 0, "absent": 0, "ot": 0.0,
               "work_days": 0, "kinds": {k: 0 for k in SHIFT_KINDS}}
        for d in days:
            ds = d.isoformat()
            if d > now.date():
                continue
            shift = shift_by.get((emp["id"], ds))
            day_entries = sorted(by_day.get(ds, []), key=lambda e: e["clock_in"])
            st = attendance_status(shift, day_entries, now)
            sched = 0.0
            if shift and shift["kind"] == "work":
                sched = (datetime.combine(d, parse_time(shift["end_time"]))
                         - datetime.combine(d, parse_time(shift["start_time"]))).total_seconds() / 60
            if shift:
                tot["kinds"][shift["kind"]] += 1
            worked, brk = 0.0, 0.0
            for e in day_entries:
                ebr = breaks_by_entry.get(e["id"], [])
                w = worked_minutes(e, ebr)
                worked += w or 0
                brk += break_minutes(ebr, until=parse_ts(e.get("clock_out")))
            last_out = max((parse_ts(e["clock_out"]) for e in day_entries if e.get("clock_out")), default=None)
            ot = ot_by.get((emp["id"], ds), 0.0)
            if not shift and not day_entries and not ot:
                continue
            tot["sched"] += sched
            tot["worked"] += worked
            tot["ot"] += ot
            if day_entries:
                tot["work_days"] += 1
            if st["status"] == "late":
                tot["late_n"] += 1
                tot["late_min"] += st["late_min"]
            if st["status"] == "absent":
                tot["absent"] += 1
            detail_rows.append({
                "Огноо": ds,
                "Гараг": ["Да", "Мя", "Лх", "Пү", "Ба", "Бя", "Ня"][d.weekday()],
                "Ажилтан": emp.get("full_name"),
                "Салбар": branch_name.get((day_entries[0]["branch_id"] if day_entries else None)
                                          or (shift or {}).get("branch_id") or emp.get("branch_id"), ""),
                "Хуваарь": SHIFT_KINDS.get(shift["kind"], "") + (f" {format_cell(shift)}" if shift and shift["kind"] == "work" else "") if shift else "",
                "Ирсэн": fmt_time(st["first_in"]) if st["first_in"] else "",
                "Явсан": fmt_time(last_out) if last_out else "",
                "Завсарлага (мин)": round(brk),
                "Ажилласан (цаг)": round(worked / 60, 2),
                "Хоцролт (мин)": st["late_min"] if st["status"] == "late" else 0,
                "Төлөв": STATUS_LABELS[st["status"]],
                "Илүү цаг (цаг)": round(ot / 60, 2),
            })
        summary_rows.append({
            "Ажилтан": emp.get("full_name"),
            "Регистр": emp.get("register_no") or "",
            "Албан тушаал": emp.get("position") or "",
            "Салбар": branch_name.get(emp.get("branch_id"), ""),
            "Ажилласан өдөр": tot["work_days"],
            "Төлөвлөсөн (цаг)": round(tot["sched"] / 60, 2),
            "Ажилласан (цаг)": round(tot["worked"] / 60, 2),
            "Хоцорсон удаа": tot["late_n"],
            "Хоцролт (мин)": tot["late_min"],
            "Ирээгүй өдөр": tot["absent"],
            "Илүү цаг (цаг)": round(tot["ot"] / 60, 2),
            "Ээлжийн амралт": tot["kinds"]["vacation"],
            "Өвчтэй": tot["kinds"]["sick"],
            "Чөлөө": tot["kinds"]["leave"],
            "Баярын өдөр": tot["kinds"]["holiday"],
        })
    return pd.DataFrame(detail_rows), pd.DataFrame(summary_rows)


def request_label(req_type: str) -> str:
    return REQUEST_TYPES.get(req_type, req_type)
