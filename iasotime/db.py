"""All Supabase access lives here.

The app uses the service_role key on the server side only (Streamlit runs
Python on the server, so the key never reaches the phone). Every table has RLS
on with no policies, so the public anon key can't touch data.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Callable

import streamlit as st

from .config import PHONE_LOGIN_DOMAIN
from .logic import now_local, parse_ts

PAGE = 1000  # Supabase returns at most 1000 rows per request


class NotConfigured(RuntimeError):
    pass


def _secret(name: str) -> str | None:
    try:
        return st.secrets.get(name)  # type: ignore[no-any-return]
    except Exception:
        return None


def is_configured() -> bool:
    return all(_secret(k) for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_KEY"))


@st.cache_resource(show_spinner=False)
def _service_client():
    from supabase import create_client

    if not is_configured():
        raise NotConfigured("Supabase secrets are missing")
    return create_client(_secret("SUPABASE_URL"), _secret("SUPABASE_SERVICE_KEY"))


def sb():
    return _service_client()


def _iso(v: Any) -> Any:
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


def _clean(data: dict) -> dict:
    return {k: _iso(v) for k, v in data.items()}


def _fetch_all(build: Callable[[], Any]) -> list[dict]:
    """Run a select in pages of 1000 so months with many rows aren't cut off."""
    rows: list[dict] = []
    start = 0
    while True:
        res = build().range(start, start + PAGE - 1).execute()
        batch = res.data or []
        rows.extend(batch)
        if len(batch) < PAGE:
            return rows
        start += PAGE


# ------------------------------------------------------------------------ auth


def login_to_email(login: str) -> str:
    login = login.strip()
    if "@" in login:
        return login.lower()
    digits = re.sub(r"\D", "", login)
    if not digits:
        raise ValueError("Утасны дугаар эсвэл и-мэйл оруулна уу")
    return f"{digits}@{PHONE_LOGIN_DOMAIN}"


def normalize_login(login: str) -> str:
    login = login.strip()
    return login.lower() if "@" in login else re.sub(r"\D", "", login)


def sign_in(login: str, password: str) -> str | None:
    """Check a password with Supabase Auth. Returns the auth user id or None.

    A fresh anon-key client is used each time so one person's session never
    leaks into the shared service client.
    """
    from supabase import create_client

    client = create_client(_secret("SUPABASE_URL"), _secret("SUPABASE_ANON_KEY"))
    try:
        res = client.auth.sign_in_with_password({"email": login_to_email(login), "password": password})
    except Exception:
        return None
    finally:
        try:
            client.auth.sign_out()
        except Exception:
            pass
    return res.user.id if res and res.user else None


def set_password(auth_user_id: str, new_password: str) -> None:
    sb().auth.admin.update_user_by_id(auth_user_id, {"password": new_password})


# ------------------------------------------------------------------- branches


def list_branches(active_only: bool = True) -> list[dict]:
    def q():
        x = sb().table("branches").select("*").order("name")
        return x.eq("active", True) if active_only else x

    return _fetch_all(q)


def save_branch(data: dict, branch_id: str | None = None) -> dict:
    t = sb().table("branches")
    res = (t.update(_clean(data)).eq("id", branch_id) if branch_id else t.insert(_clean(data))).execute()
    return res.data[0]


# ------------------------------------------------------------------ employees


EMPLOYEE_FIELDS = (
    "full_name", "last_name", "register_no", "phone", "email", "position", "role", "branch_id",
    "birth_date", "hire_date", "address", "emergency_contact_name", "emergency_contact_phone",
    "emergency_contact_rel", "note", "active",
)


def list_employees(active_only: bool = True) -> list[dict]:
    def q():
        x = sb().table("employees").select("*").order("full_name")
        return x.eq("active", True) if active_only else x

    return _fetch_all(q)


def get_employee_by_auth(auth_user_id: str) -> dict | None:
    res = sb().table("employees").select("*").eq("auth_user_id", auth_user_id).limit(1).execute()
    return res.data[0] if res.data else None


def get_employee(employee_id: str) -> dict | None:
    res = sb().table("employees").select("*").eq("id", employee_id).limit(1).execute()
    return res.data[0] if res.data else None


def count_admins() -> int:
    res = sb().table("employees").select("id", count="exact").eq("role", "admin").eq("active", True).execute()
    return res.count or 0


def create_employee(data: dict, login: str, password: str) -> dict:
    email = login_to_email(login)
    user = sb().auth.admin.create_user({"email": email, "password": password, "email_confirm": True}).user
    row = {k: v for k, v in data.items() if k in EMPLOYEE_FIELDS}
    row.update(auth_user_id=user.id, login=normalize_login(login))
    try:
        return sb().table("employees").insert(_clean(row)).execute().data[0]
    except Exception:
        sb().auth.admin.delete_user(user.id)
        raise


def update_employee(employee_id: str, data: dict) -> dict:
    row = {k: v for k, v in data.items() if k in EMPLOYEE_FIELDS}
    return sb().table("employees").update(_clean(row)).eq("id", employee_id).execute().data[0]


# --------------------------------------------------------------------- shifts


def list_shifts(start: date, end: date, employee_id: str | None = None) -> list[dict]:
    def q():
        x = (sb().table("shifts").select("*").gte("work_date", start.isoformat())
             .lte("work_date", end.isoformat()).order("work_date"))
        return x.eq("employee_id", employee_id) if employee_id else x

    return _fetch_all(q)


def upsert_shifts(rows: list[dict]) -> None:
    for i in range(0, len(rows), 500):
        sb().table("shifts").upsert([_clean(r) for r in rows[i:i + 500]],
                                    on_conflict="employee_id,work_date").execute()


def delete_shifts(employee_id: str, days: list[date]) -> None:
    if days:
        (sb().table("shifts").delete().eq("employee_id", employee_id)
         .in_("work_date", [d.isoformat() for d in days]).execute())


# ---------------------------------------------------------------- time entries


def list_entries(start: date, end: date, employee_id: str | None = None) -> list[dict]:
    def q():
        x = (sb().table("time_entries").select("*").gte("work_date", start.isoformat())
             .lte("work_date", end.isoformat()).order("clock_in"))
        return x.eq("employee_id", employee_id) if employee_id else x

    return _fetch_all(q)


def open_entry(employee_id: str) -> dict | None:
    res = (sb().table("time_entries").select("*").eq("employee_id", employee_id)
           .is_("clock_out", "null").order("clock_in", desc=True).limit(1).execute())
    return res.data[0] if res.data else None


def clock_in(employee_id: str, branch_id: str, lat: float | None, lng: float | None,
             distance_m: int | None, source: str = "gps", at: datetime | None = None) -> dict:
    at = at or now_local()
    return sb().table("time_entries").insert(_clean({
        "employee_id": employee_id, "branch_id": branch_id, "work_date": at.date(),
        "clock_in": at, "in_lat": lat, "in_lng": lng, "in_distance_m": distance_m, "source": source,
    })).execute().data[0]


def clock_out(entry_id: str, lat: float | None, lng: float | None, distance_m: int | None,
              at: datetime | None = None) -> dict:
    at = at or now_local()
    # close any open break first
    (sb().table("breaks").update({"break_end": at.isoformat()}).eq("entry_id", entry_id)
     .is_("break_end", "null").execute())
    return sb().table("time_entries").update(_clean({
        "clock_out": at, "out_lat": lat, "out_lng": lng, "out_distance_m": distance_m,
    })).eq("id", entry_id).execute().data[0]


def update_entry(entry_id: str, data: dict) -> None:
    sb().table("time_entries").update(_clean(data)).eq("id", entry_id).execute()


def delete_entry(entry_id: str) -> None:
    sb().table("time_entries").delete().eq("id", entry_id).execute()


# ----------------------------------------------------------------------- breaks


def list_breaks(entry_ids: list[str]) -> list[dict]:
    out: list[dict] = []
    for i in range(0, len(entry_ids), 200):
        chunk = entry_ids[i:i + 200]
        out += _fetch_all(lambda c=chunk: sb().table("breaks").select("*").in_("entry_id", c).order("break_start"))
    return out


def start_break(entry_id: str, employee_id: str) -> None:
    sb().table("breaks").insert(_clean({"entry_id": entry_id, "employee_id": employee_id,
                                        "break_start": now_local()})).execute()


def end_break(break_id: str) -> None:
    sb().table("breaks").update({"break_end": now_local().isoformat()}).eq("id", break_id).execute()


# --------------------------------------------------------------------- requests


def list_requests(status: str | None = None, employee_id: str | None = None,
                  start: date | None = None, end: date | None = None) -> list[dict]:
    def q():
        x = sb().table("time_requests").select("*").order("created_at", desc=True)
        if status:
            x = x.eq("status", status)
        if employee_id:
            x = x.eq("employee_id", employee_id)
        if start:
            x = x.gte("work_date", start.isoformat())
        if end:
            x = x.lte("work_date", end.isoformat())
        return x

    return _fetch_all(q)


def create_request(data: dict) -> None:
    sb().table("time_requests").insert(_clean(data)).execute()


def cancel_request(request_id: str, employee_id: str) -> None:
    (sb().table("time_requests").delete().eq("id", request_id).eq("employee_id", employee_id)
     .eq("status", "pending").execute())


def review_request(req: dict, approve: bool, reviewer_id: str, note: str = "") -> None:
    """Approve or decline. Approving a missed clock-in/out or break fixes the time records."""
    if approve:
        _apply_request(req)
    sb().table("time_requests").update(_clean({
        "status": "approved" if approve else "declined",
        "reviewed_by": reviewer_id, "reviewed_at": now_local(), "review_note": note or None,
    })).eq("id", req["id"]).execute()


def _apply_request(req: dict) -> None:
    emp = get_employee(req["employee_id"]) or {}
    day = date.fromisoformat(str(req["work_date"])[:10])
    start, end = parse_ts(req.get("requested_start")), parse_ts(req.get("requested_end"))
    entries = list_entries(day, day, req["employee_id"])
    if req["type"] == "missed_in":
        if not start:
            raise ValueError("Ирсэн цаг байхгүй байна")
        if entries:
            update_entry(entries[0]["id"], {"clock_in": start})
        else:
            row = clock_in(req["employee_id"], emp.get("branch_id"), None, None, None, source="request", at=start)
            if end:
                update_entry(row["id"], {"clock_out": end})
    elif req["type"] == "missed_out":
        if not end:
            raise ValueError("Явсан цаг байхгүй байна")
        if entries:
            update_entry(entries[-1]["id"], {"clock_out": end})
        elif start:
            row = clock_in(req["employee_id"], emp.get("branch_id"), None, None, None, source="request", at=start)
            update_entry(row["id"], {"clock_out": end})
        else:
            raise ValueError("Тухайн өдөр ирсэн бүртгэл алга. Ирсэн цагийг мөн оруулна уу.")
    elif req["type"] == "break" and entries and start and end:
        sb().table("breaks").insert(_clean({"entry_id": entries[-1]["id"], "employee_id": req["employee_id"],
                                            "break_start": start, "break_end": end})).execute()
    # overtime: approval itself is the record (counted in reports)
