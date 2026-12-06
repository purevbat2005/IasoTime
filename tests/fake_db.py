"""In-memory stand-in for iasotime.db so pages can be rendered without Supabase."""
from __future__ import annotations

import uuid
from datetime import date, datetime

from iasotime import db as real
from iasotime.logic import now_local, parse_ts

STORE: dict[str, list[dict]] = {}
PASSWORDS: dict[str, str] = {}
_ORIG_APPLY = real._apply_request


def _id() -> str:
    return str(uuid.uuid4())


def _c(d: dict) -> dict:
    return {k: real._iso(v) for k, v in d.items()}


def reset() -> None:
    STORE.clear()
    PASSWORDS.clear()
    for t in ("branches", "employees", "shifts", "time_entries", "breaks", "time_requests"):
        STORE[t] = []


def is_configured():
    return True


def sign_in(login, password):
    email = real.login_to_email(login)
    return email if PASSWORDS.get(email) == password else None


def set_password(auth_user_id, pw):
    PASSWORDS[auth_user_id] = pw


def list_branches(active_only=True):
    return sorted([b for b in STORE["branches"] if b["active"] or not active_only], key=lambda b: b["name"])


def save_branch(data, branch_id=None):
    if branch_id:
        b = next(x for x in STORE["branches"] if x["id"] == branch_id)
        b.update(_c(data))
        return b
    b = {"id": _id(), "active": True, **_c(data)}
    STORE["branches"].append(b)
    return b


def list_employees(active_only=True):
    return sorted([e for e in STORE["employees"] if e["active"] or not active_only], key=lambda e: e["full_name"])


def get_employee(i):
    return next((e for e in STORE["employees"] if e["id"] == i), None)


def get_employee_by_auth(a):
    return next((e for e in STORE["employees"] if e["auth_user_id"] == a), None)


def count_admins():
    return sum(1 for e in STORE["employees"] if e["role"] == "admin" and e["active"])


def create_employee(data, login, password):
    email = real.login_to_email(login)
    PASSWORDS[email] = password
    base = {k: None for k in real.EMPLOYEE_FIELDS}
    base.update(role="employee", active=True)
    e = {**base, **_c({k: v for k, v in data.items() if k in real.EMPLOYEE_FIELDS}),
         "id": _id(), "auth_user_id": email, "login": real.normalize_login(login)}
    STORE["employees"].append(e)
    return e


def update_employee(i, data):
    e = get_employee(i)
    e.update(_c({k: v for k, v in data.items() if k in real.EMPLOYEE_FIELDS}))
    return e


def _between(rows, start, end, employee_id):
    return [r for r in rows if start.isoformat() <= r["work_date"] <= end.isoformat()
            and (not employee_id or r["employee_id"] == employee_id)]


def list_shifts(start, end, employee_id=None):
    return sorted(_between(STORE["shifts"], start, end, employee_id), key=lambda s: s["work_date"])


def upsert_shifts(rows):
    for r in rows:
        r = _c(r)
        ex = next((s for s in STORE["shifts"] if s["employee_id"] == r["employee_id"]
                   and s["work_date"] == r["work_date"]), None)
        if ex:
            ex.update(r)
        else:
            STORE["shifts"].append({"id": _id(), "note": None, **r})


def delete_shifts(employee_id, days):
    ds = {d.isoformat() for d in days}
    STORE["shifts"] = [s for s in STORE["shifts"] if not (s["employee_id"] == employee_id and s["work_date"] in ds)]


def list_entries(start, end, employee_id=None):
    return sorted(_between(STORE["time_entries"], start, end, employee_id), key=lambda e: e["clock_in"])


def open_entry(employee_id):
    es = [e for e in STORE["time_entries"] if e["employee_id"] == employee_id and not e.get("clock_out")]
    return sorted(es, key=lambda e: e["clock_in"])[-1] if es else None


def clock_in(employee_id, branch_id, lat, lng, distance_m, source="gps", at=None):
    at = at or now_local()
    e = _c({"id": _id(), "employee_id": employee_id, "branch_id": branch_id, "work_date": at.date(),
            "clock_in": at, "clock_out": None, "in_lat": lat, "in_lng": lng, "in_distance_m": distance_m,
            "source": source})
    STORE["time_entries"].append(e)
    return e


def clock_out(entry_id, lat, lng, distance_m, at=None):
    at = at or now_local()
    e = next(x for x in STORE["time_entries"] if x["id"] == entry_id)
    e.update(_c({"clock_out": at, "out_lat": lat, "out_lng": lng, "out_distance_m": distance_m}))
    return e


def update_entry(entry_id, data):
    next(x for x in STORE["time_entries"] if x["id"] == entry_id).update(_c(data))


def delete_entry(entry_id):
    STORE["time_entries"] = [x for x in STORE["time_entries"] if x["id"] != entry_id]


def list_breaks(ids):
    return [b for b in STORE["breaks"] if b["entry_id"] in ids]


def start_break(entry_id, employee_id):
    STORE["breaks"].append(_c({"id": _id(), "entry_id": entry_id, "employee_id": employee_id,
                               "break_start": now_local(), "break_end": None}))


def end_break(break_id):
    next(b for b in STORE["breaks"] if b["id"] == break_id)["break_end"] = now_local().isoformat()


def list_requests(status=None, employee_id=None, start=None, end=None):
    rs = [r for r in STORE["time_requests"]
          if (not status or r["status"] == status) and (not employee_id or r["employee_id"] == employee_id)
          and (not start or r["work_date"] >= start.isoformat()) and (not end or r["work_date"] <= end.isoformat())]
    return sorted(rs, key=lambda r: r["created_at"], reverse=True)


def create_request(data):
    STORE["time_requests"].append({"id": _id(), "status": "pending", "created_at": now_local().isoformat(),
                                   "reviewed_by": None, "review_note": None, **_c(data)})


def cancel_request(rid, employee_id):
    STORE["time_requests"] = [r for r in STORE["time_requests"]
                              if not (r["id"] == rid and r["employee_id"] == employee_id and r["status"] == "pending")]


def review_request(req, approve, reviewer_id, note=""):
    if approve:
        _ORIG_APPLY(req)
    r = next(x for x in STORE["time_requests"] if x["id"] == req["id"])
    r.update(status="approved" if approve else "declined", reviewed_by=reviewer_id, review_note=note or None)


PATCHED = [n for n in dir() if not n.startswith("_") and callable(globals()[n])
           and n not in ("reset", "real", "date", "datetime", "now_local", "parse_ts", "uuid") and hasattr(real, n)]


def install(monkeypatch) -> None:
    reset()
    for n in PATCHED:
        monkeypatch.setattr(real, n, globals()[n])
