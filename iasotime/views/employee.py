"""Employee pages: clock in/out, my requests, my schedule, my profile."""
from __future__ import annotations

import time as _time
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from .. import db, ui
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

    shifts = db.list_shifts(today, today + timedelta(days=6), me["id"])
    today_shift = next((s for s in shifts if s["work_date"] == today.isoformat()), None)
    entries = db.list_entries(today, today, me["id"])
    status = attendance_status(today_shift, entries, now)
    open_e = db.open_entry(me["id"])

    if today_shift:
        shift_txt = format_cell(today_shift) if today_shift["kind"] == "work" else SHIFT_KINDS[today_shift["kind"]]
    else:
        shift_txt = "Хуваарьгүй"
    status_txt = STATUS_LABELS[status["status"]]
    if status["status"] == "late":
        status_txt = f"Хоцорсон {status['late_min']}м"
    if status["status"] == "upcoming":
        status_txt = "Ирээгүй"
    color = {"on_time": "#6ee7b7", "late": "#fcd34d", "absent": "#fda4af", "upcoming": "#7dd3fc"}.get(
        status["status"], "#e2e8f0")
    chips = [(shift_txt, "#a7f3d0", "calendar"), (status_txt, color)]
    if open_e:
        chips.append((f"Ажил дээр {fmt_time(parse_ts(open_e['clock_in']))}", "#6ee7b7", "activity"))
    greet = "Өглөөний мэнд" if now.hour < 12 else ("Өдрийн мэнд" if now.hour < 18 else "Оройн мэнд")
    ui.hero(greet, me["full_name"], me.get("position") or "", chips, height=215)

    branches = db.list_branches()
    if not branches:
        st.warning("Салбарын байршил бүртгэгдээгүй байна. HR-т хандана уу.")
        return

    loc = _get_location()
    cols = st.container(key="georow").columns([5, 1], vertical_alignment="center")
    cols[1].button("", icon=":material/my_location:", on_click=_refresh_location, width="stretch", help="Байршил шинэчлэх")
    if loc is None:
        cols[0].info("Байршил тодорхойлж байна… Утас байршил асуувал **Allow / Зөвшөөрөх** дарна уу.", icon=":material/location_searching:")
        return
    if "error" in loc:
        cols[0].error(f"Байршил авч чадсангүй: {loc['error']}. "
                      "Утасны тохиргоонд браузерт байршлын зөвшөөрөл өгөөд шинэчлэх товчийг дарна уу.",
                      icon=":material/location_disabled:")
        return
    if loc.get("age", 0) > MAX_FIX_AGE_S:
        cols[0].warning("Байршил хуучирсан байна. Шинэчлэх товчийг дарна уу.", icon=":material/history:")
        return

    check = check_location(loc["lat"], loc["lng"], loc["acc"], branches, me.get("branch_id"))
    b = check["branch"]
    if check["ok"]:
        cols[0].success(f"**{b['name']}** салбарт байна ({check['distance_m']} м)", icon=":material/location_on:")
    else:
        cols[0].error(f"Салбарын бүсээс гадуур байна. Хамгийн ойр: **{b['name']}** — "
                      f"{check['distance_m']} м (зөвшөөрөгдөх {b['radius_m']} м).", icon=":material/wrong_location:")

    if open_e:
        cin = parse_ts(open_e["clock_in"])
        brks = db.list_breaks([open_e["id"]])
        on_break = next((x for x in brks if not x.get("break_end")), None)
        worked = worked_minutes(open_e, brks, until=now)
        st.markdown(
            f"<div class='it-shift'><div class='it-day'>{ui.svg('timer', 24)}</div><div><b>Ирсэн {fmt_time(cin)}</b>"
            f"<div style='color:#64748b'>Ажилласан {fmt_minutes(worked)}"
            f"{' · завсарлагатай' if on_break else ''}</div></div></div>",
            unsafe_allow_html=True,
        )
        if st.button("Явлаа", icon=":material/logout:", type="primary", width="stretch", disabled=not check["ok"], key="clockout"):
            db.clock_out(open_e["id"], loc["lat"], loc["lng"], check["distance_m"])
            ui.celebrate("out")
            _refresh_location()
            st.rerun()
        if on_break:
            if st.button("Завсарлага дуусгах", icon=":material/play_arrow:", width="stretch", key="break_end"):
                db.end_break(on_break["id"])
                ui.celebrate(("Завсарлага дууслаа", ":material/play_arrow:"))
                st.rerun()
        elif st.button("Завсарлага эхлэх", icon=":material/coffee:", width="stretch", key="break_start"):
            db.start_break(open_e["id"], me["id"])
            ui.celebrate(("Сайхан амраарай", ":material/coffee:"))
            st.rerun()
        if cin and cin.date() < today:
            st.warning(f"{cin.date()}-ны явсан цаг бүртгэгдээгүй байна. Хүсэлтийн хэсгээс засуулна уу.")
    else:
        if st.button("Ирлээ", icon=":material/login:", type="primary", width="stretch", disabled=not check["ok"], key="clockin"):
            db.clock_in(me["id"], b["id"], loc["lat"], loc["lng"], check["distance_m"])
            ui.celebrate("in")
            _refresh_location()
            st.rerun()
    if not check["ok"]:
        st.caption("Бүсээс гадуур бол бүртгэх боломжгүй. Мартсан бол **Хүсэлт** хэсгээс илгээнэ үү.")

    if entries:
        ui.section("Өнөөдрийн бүртгэл", "history")
        for e in entries:
            st.markdown(
                f"<div class='it-shift'><div class='it-day'>{ui.svg('history', 22)}</div><div><b>{fmt_time(parse_ts(e['clock_in']))}"
                f" → {fmt_time(parse_ts(e.get('clock_out')))}</b></div></div>",
                unsafe_allow_html=True,
            )

    upcoming = [s for s in shifts if s["work_date"] > today.isoformat()]
    if upcoming:
        ui.section("Ойрын хуваарь", "bell")
        rows = []
        for i, s in enumerate(upcoming):
            d = datetime.fromisoformat(s["work_date"]).date()
            txt = SHIFT_KINDS[s["kind"]] + (f" · {format_cell(s)}" if s["kind"] == "work" else "")
            rows.append(f"<div class='it-shift' style='animation-delay:{i * 0.06:.2f}s'>"
                        f"<div class='it-day'>{d.day}<small>{WEEKDAYS_MN[d.weekday()]}</small></div>"
                        f"<div><b>{txt}</b></div></div>")
        st.markdown("".join(rows), unsafe_allow_html=True)


def requests_page() -> None:
    me = current_user()
    ui.page_title("file", "Хүсэлт", "Мартсан ирц, илүү цаг, завсарлагын хүсэлтээ HR-т илгээнэ.")

    with st.form("new_req", clear_on_submit=True):
        rtype = st.selectbox("Төрөл", list(REQUEST_TYPES), format_func=REQUEST_TYPES.get)
        day = st.date_input("Огноо", value=today_local(), max_value=today_local() + timedelta(days=31))
        c1, c2 = st.columns(2)
        t1 = c1.time_input("Эхлэх / Ирсэн цаг", value=None, step=300)
        t2 = c2.time_input("Дуусах / Явсан цаг", value=None, step=300)
        reason = st.text_area("Шалтгаан")
        ok = st.form_submit_button("Илгээх", type="primary", icon=":material/send:")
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
            st.toast("Хүсэлт илгээгдлээ. HR шалгах болно.", icon=":material/send:")

    ui.section("Миний хүсэлтүүд", "inbox")
    reqs = db.list_requests(employee_id=me["id"])[:50]
    if not reqs:
        st.caption("Хүсэлт алга.")
    for r in reqs:
        icon = {"pending": ":orange[:material/hourglass_top:]", "approved": ":green[:material/check_circle:]",
                "declined": ":red[:material/cancel:]"}[r["status"]]
        s, e = parse_ts(r.get("requested_start")), parse_ts(r.get("requested_end"))
        with st.container(border=True):
            st.write(f"{icon} **{REQUEST_TYPES[r['type']]}** · {r['work_date']} · "
                     f"{fmt_time(s) if s else ''}{' – ' + fmt_time(e) if e else ''}")
            st.caption(f"{REQUEST_STATUS[r['status']]}" + (f" · HR: {r['review_note']}" if r.get("review_note") else ""))
            if r["status"] == "pending" and st.button("Цуцлах", icon=":material/undo:", key=f"cancel_{r['id']}"):
                db.cancel_request(r["id"], me["id"])
                st.rerun()


def schedule_page() -> None:
    me = current_user()
    ui.page_title("calendar", "Миний хуваарь")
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
    ui.page_title("user", "Миний мэдээлэл")
    st.write(f"**{me.get('last_name') or ''} {me['full_name']}** · {me.get('position') or ''}")
    st.caption(f"Нэвтрэх нэр: {me['login']}")
    ui.section("Нууц үг солих")
    with st.form("pw", clear_on_submit=True):
        old = st.text_input("Одоогийн нууц үг", type="password")
        new = st.text_input("Шинэ нууц үг (8+ тэмдэгт)", type="password")
        new2 = st.text_input("Шинэ нууц үг давтах", type="password")
        ok = st.form_submit_button("Солих", icon=":material/key:")
    if ok:
        if len(new) < 8 or new != new2:
            st.error("Шинэ нууц үг 8+ тэмдэгттэй, хоёулаа ижил байх ёстой.")
        elif db.sign_in(me["login"], old) != me["auth_user_id"]:
            st.error("Одоогийн нууц үг буруу байна.")
        else:
            db.set_password(me["auth_user_id"], new)
            st.success("Нууц үг солигдлоо.")
