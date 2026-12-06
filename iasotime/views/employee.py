"""Employee pages: clock in/out, my requests, my schedule, my profile."""
from __future__ import annotations

import time as _time
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from .. import db
from ..auth import current_user, refresh_user
from ..config import REQUEST_STATUS, REQUEST_TYPES, SHIFT_KINDS, WEEKDAYS_MN
from ..logic import (
    STATUS_LABELS,
    at_local,
    attendance_status,
    check_location,
    fmt_minutes,
    fmt_time,
    format_cell,
    now_local,
    parse_ts,
    today_local,
    worked_minutes,
)

MAX_FIX_AGE_S = 120  # GPS fixes older than this are refused


def _get_location() -> dict | None:
    """Ask the phone for GPS. Returns {'lat','lng','acc'} or {'error': msg} or None while waiting."""
    from streamlit_js_eval import get_geolocation

    n = st.session_state.get("geo_n", 0)
    loc = get_geolocation(component_key=f"geo_{n}")
    if loc is None:
        return None
    if isinstance(loc, dict) and loc.get("error"):
        err = loc["error"]
        msg = err.get("message") if isinstance(err, dict) else str(err)
        return {"error": msg or "Байршил авах боломжгүй"}
    try:
        c = loc["coords"]
        ts = loc.get("timestamp")
        age = (_time.time() * 1000 - float(ts)) / 1000 if ts else 0
        return {"lat": float(c["latitude"]), "lng": float(c["longitude"]),
                "acc": float(c.get("accuracy") or 0), "age": age}
    except (KeyError, TypeError, ValueError):
        return {"error": "Байршлын мэдээлэл уншигдсангүй"}


def _refresh_location() -> None:
    st.session_state["geo_n"] = st.session_state.get("geo_n", 0) + 1


def clock_page() -> None:
    refresh_user()
    me = current_user()
    now = now_local()
    today = now.date()
    st.subheader(f"Сайн байна уу, {me['full_name']} 👋")
    st.caption(f"{today.isoformat()} ({WEEKDAYS_MN[today.weekday()]}) · {now.strftime('%H:%M')}")

    shifts = db.list_shifts(today, today + timedelta(days=6), me["id"])
    today_shift = next((s for s in shifts if s["work_date"] == today.isoformat()), None)
    entries = db.list_entries(today, today, me["id"])
    status = attendance_status(today_shift, entries, now)

    c1, c2 = st.columns(2)
    if today_shift:
        label = SHIFT_KINDS[today_shift["kind"]]
        if today_shift["kind"] == "work":
            label += f" · {format_cell(today_shift)}"
        c1.metric("Өнөөдрийн хуваарь", label)
    else:
        c1.metric("Өнөөдрийн хуваарь", "Хуваарьгүй")
    c2.metric("Төлөв", STATUS_LABELS[status["status"]],
              delta=f"{status['late_min']} мин хоцорсон" if status["status"] == "late" else None,
              delta_color="inverse")

    open_e = db.open_entry(me["id"])
    branches = db.list_branches()
    if not branches:
        st.warning("Салбарын байршил бүртгэгдээгүй байна. HR-т хандана уу.")
        return

    st.divider()
    loc = _get_location()
    cols = st.columns([3, 1])
    cols[1].button("🔄 Байршил", on_click=_refresh_location, width="stretch")
    if loc is None:
        cols[0].info("📍 Байршил тодорхойлж байна… Утас байршил асуувал **Allow / Зөвшөөрөх** дарна уу.")
        return
    if "error" in loc:
        cols[0].error(f"📍 Байршил авч чадсангүй: {loc['error']}. "
                      "Утасны тохиргоонд браузерт байршлын зөвшөөрөл өгөөд 🔄 дарна уу.")
        return
    if loc.get("age", 0) > MAX_FIX_AGE_S:
        cols[0].warning("📍 Байршил хуучирсан байна. 🔄 дарж шинэчилнэ үү.")
        return

    check = check_location(loc["lat"], loc["lng"], loc["acc"], branches, me.get("branch_id"))
    b = check["branch"]
    if check["ok"]:
        cols[0].success(f"📍 **{b['name']}** салбарт байна ({check['distance_m']} м)")
    else:
        cols[0].error(f"📍 Салбарын бүсээс гадуур байна. Хамгийн ойр: **{b['name']}** — "
                      f"{check['distance_m']} м (зөвшөөрөгдөх {b['radius_m']} м).")

    if open_e:
        cin = parse_ts(open_e["clock_in"])
        brks = db.list_breaks([open_e["id"]])
        on_break = next((x for x in brks if not x.get("break_end")), None)
        st.write(f"🟢 Ирсэн: **{fmt_time(cin)}** · Ажилласан: **{fmt_minutes(worked_minutes(open_e, brks, until=now))}**")
        a, bcol = st.columns(2)
        if on_break:
            if a.button("☕ Завсарлага дуусгах", width="stretch"):
                db.end_break(on_break["id"])
                st.rerun()
        else:
            if a.button("☕ Завсарлага эхлэх", width="stretch"):
                db.start_break(open_e["id"], me["id"])
                st.rerun()
        if bcol.button("🚪 Явлаа", type="primary", width="stretch", disabled=not check["ok"]):
            db.clock_out(open_e["id"], loc["lat"], loc["lng"], check["distance_m"])
            st.success("Явсан цаг бүртгэгдлээ. Баярлалаа!")
            _refresh_location()
            st.rerun()
        if cin and cin.date() < today:
            st.warning(f"{cin.date()}-ны явсан цаг бүртгэгдээгүй байна. Хүсэлтийн хэсгээс засуулна уу.")
    else:
        if st.button("✅ Ирлээ", type="primary", width="stretch", disabled=not check["ok"]):
            db.clock_in(me["id"], b["id"], loc["lat"], loc["lng"], check["distance_m"])
            st.success("Ирсэн цаг бүртгэгдлээ!")
            _refresh_location()
            st.rerun()
    if not check["ok"]:
        st.caption("Бүсээс гадуур бол бүртгэх боломжгүй. Мартсан бол **Хүсэлт** хэсгээс илгээнэ үү.")

    if entries:
        st.divider()
        st.markdown("**Өнөөдрийн бүртгэл**")
        st.dataframe(pd.DataFrame([{"Ирсэн": fmt_time(parse_ts(e["clock_in"])),
                                    "Явсан": fmt_time(parse_ts(e.get("clock_out")))} for e in entries]),
                     hide_index=True, width="stretch")

    upcoming = [s for s in shifts if s["work_date"] > today.isoformat()]
    if upcoming:
        st.divider()
        st.markdown("**🔔 Ойрын хуваарь**")
        for s in upcoming:
            d = datetime.fromisoformat(s["work_date"]).date()
            txt = SHIFT_KINDS[s["kind"]] + (f" · {format_cell(s)}" if s["kind"] == "work" else "")
            st.write(f"{d.isoformat()} ({WEEKDAYS_MN[d.weekday()]}) — {txt}")


def requests_page() -> None:
    me = current_user()
    st.subheader("📝 Хүсэлт")
    st.caption("Ирсэн/явсан цагаа бүртгүүлэхээ мартсан, илүү цаг, завсарлагын хүсэлтээ HR-т илгээнэ.")

    with st.form("new_req", clear_on_submit=True):
        rtype = st.selectbox("Төрөл", list(REQUEST_TYPES), format_func=REQUEST_TYPES.get)
        day = st.date_input("Огноо", value=today_local(), max_value=today_local() + timedelta(days=31))
        c1, c2 = st.columns(2)
        t1 = c1.time_input("Эхлэх / Ирсэн цаг", value=None, step=300)
        t2 = c2.time_input("Дуусах / Явсан цаг", value=None, step=300)
        reason = st.text_area("Шалтгаан")
        ok = st.form_submit_button("Илгээх", type="primary")
    if ok:
        err = None
        if rtype == "missed_in" and not t1:
            err = "Ирсэн цагаа оруулна уу."
        elif rtype == "missed_out" and not t2:
            err = "Явсан цагаа оруулна уу."
        elif rtype in ("overtime", "break") and not (t1 and t2):
            err = "Эхлэх, дуусах цагаа оруулна уу."
        elif t1 and t2 and t2 <= t1:
            err = "Дуусах цаг эхлэхээс хойш байх ёстой."
        elif not reason.strip():
            err = "Шалтгаанаа бичнэ үү."
        if err:
            st.error(err)
        else:
            db.create_request({
                "employee_id": me["id"], "type": rtype, "work_date": day,
                "requested_start": at_local(day, t1) if t1 else None,
                "requested_end": at_local(day, t2) if t2 else None,
                "reason": reason.strip(),
            })
            st.success("Хүсэлт илгээгдлээ.")

    st.markdown("**Миний хүсэлтүүд**")
    reqs = db.list_requests(employee_id=me["id"])[:50]
    if not reqs:
        st.caption("Хүсэлт алга.")
    for r in reqs:
        icon = {"pending": "⏳", "approved": "✅", "declined": "❌"}[r["status"]]
        s, e = parse_ts(r.get("requested_start")), parse_ts(r.get("requested_end"))
        with st.container(border=True):
            st.write(f"{icon} **{REQUEST_TYPES[r['type']]}** · {r['work_date']} · "
                     f"{fmt_time(s) if s else ''}{' – ' + fmt_time(e) if e else ''}")
            st.caption(f"{REQUEST_STATUS[r['status']]}" + (f" · HR: {r['review_note']}" if r.get("review_note") else ""))
            if r["status"] == "pending" and st.button("Цуцлах", key=f"cancel_{r['id']}"):
                db.cancel_request(r["id"], me["id"])
                st.rerun()


def schedule_page() -> None:
    me = current_user()
    st.subheader("📅 Миний хуваарь")
    today = today_local()
    month = st.date_input("Сар", value=today.replace(day=1), format="YYYY-MM-DD").replace(day=1)
    nxt = (month + timedelta(days=32)).replace(day=1)
    shifts = db.list_shifts(month, nxt - timedelta(days=1), me["id"])
    entries = db.list_entries(month, nxt - timedelta(days=1), me["id"])
    by_day = {}
    for e in entries:
        by_day.setdefault(e["work_date"], []).append(e)
    rows = []
    for s in shifts:
        d = datetime.fromisoformat(s["work_date"]).date()
        es = by_day.get(s["work_date"], [])
        rows.append({
            "Огноо": s["work_date"], "Гараг": WEEKDAYS_MN[d.weekday()],
            "Хуваарь": SHIFT_KINDS[s["kind"]] + (f" {format_cell(s)}" if s["kind"] == "work" else ""),
            "Ирсэн": fmt_time(parse_ts(es[0]["clock_in"])) if es else "",
            "Явсан": fmt_time(parse_ts(es[-1].get("clock_out"))) if es else "",
        })
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.caption("Энэ сард хуваарь оруулаагүй байна.")


def profile_page() -> None:
    refresh_user()
    me = current_user()
    st.subheader("👤 Миний мэдээлэл")
    st.write(f"**{me.get('last_name') or ''} {me['full_name']}** · {me.get('position') or ''}")
    st.caption(f"Нэвтрэх нэр: {me['login']}")
    st.divider()
    st.markdown("**Нууц үг солих**")
    with st.form("pw", clear_on_submit=True):
        old = st.text_input("Одоогийн нууц үг", type="password")
        new = st.text_input("Шинэ нууц үг (8+ тэмдэгт)", type="password")
        new2 = st.text_input("Шинэ нууц үг давтах", type="password")
        ok = st.form_submit_button("Солих")
    if ok:
        if len(new) < 8 or new != new2:
            st.error("Шинэ нууц үг 8+ тэмдэгттэй, хоёулаа ижил байх ёстой.")
        elif db.sign_in(me["login"], old) != me["auth_user_id"]:
            st.error("Одоогийн нууц үг буруу байна.")
        else:
            db.set_password(me["auth_user_id"], new)
            st.success("Нууц үг солигдлоо.")
