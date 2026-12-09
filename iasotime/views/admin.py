"""Admin (HR) pages."""
from __future__ import annotations

import io
import secrets
import string
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

from .. import db, ui
from ..auth import require_admin
from ..config import (
    KIND_CODES,
    MONTHS_MN,
    REQUEST_STATUS,
    REQUEST_TYPES,
    ROLE_LABELS,
    SHIFT_KINDS,
    SHIFT_TEMPLATES,
    WEEKDAYS_MN,
)
from ..logic import (
    STATUS_LABELS,
    attendance_status,
    build_monthly_report,
    fmt_time,
    format_cell,
    month_days,
    now_local,
    parse_cell,
    parse_ts,
    today_local,
)

UB_CENTER = (47.9185, 106.9176)


def _month_picker(key: str) -> tuple[int, int]:
    t = today_local()
    c1, c2 = st.columns(2)
    year = c1.selectbox("Он", list(range(t.year - 2, t.year + 2)), index=2, key=f"{key}_y")
    month = c2.selectbox("Сар", list(range(1, 13)), index=t.month - 1,
                         format_func=lambda m: MONTHS_MN[m - 1], key=f"{key}_m")
    return year, month


def _branch_filter(branches: list[dict], key: str) -> str | None:
    opts = [None] + [b["id"] for b in branches]
    names = {b["id"]: b["name"] for b in branches}
    return st.selectbox("Салбар", opts, format_func=lambda i: "Бүх салбар" if i is None else names[i], key=key)


def _gen_password(n: int = 8) -> str:
    return "".join(secrets.choice(string.digits) for _ in range(n))


# ------------------------------------------------------------------ dashboard


def dashboard_page() -> None:
    require_admin()
    now = now_local()
    today = now.date()
    branches = db.list_branches()
    bname = {b["id"]: b["name"] for b in branches}
    ui.hero("HR · Хянах самбар", "Өнөөдрийн ирц", f"{len(branches)} салбар", height=165)
    branch_id = _branch_filter(branches, "dash_branch")

    emps = [e for e in db.list_employees() if not branch_id or e.get("branch_id") == branch_id]
    shifts = {s["employee_id"]: s for s in db.list_shifts(today, today)}
    entries = db.list_entries(today, today)
    by_emp: dict[str, list[dict]] = {}
    for e in entries:
        by_emp.setdefault(e["employee_id"], []).append(e)
    pending = db.list_requests(status="pending")

    rows = []
    for emp in emps:
        es = sorted(by_emp.get(emp["id"], []), key=lambda e: e["clock_in"])
        sh = shifts.get(emp["id"])
        st_ = attendance_status(sh, es, now)
        inside = bool(es and not es[-1].get("clock_out"))
        rows.append({"emp": emp, "shift": sh, "status": st_, "inside": inside, "entries": es})

    late = [r for r in rows if r["status"]["status"] == "late"]
    absent = [r for r in rows if r["status"]["status"] == "absent"]
    working = [r for r in rows if r["inside"]]
    scheduled = [r for r in rows if r["shift"] and r["shift"]["kind"] == "work"]

    ui.stat_cards([
        {"icon": "activity", "label": "Ажиллаж байгаа", "value": len(working), "color": "#10b981"},
        {"icon": "alarm", "label": "Хоцорсон", "value": len(late), "color": "#f59e0b"},
        {"icon": "user-x", "label": "Ирээгүй", "value": len(absent), "color": "#e11d48"},
        {"icon": "inbox", "label": "Хүлээгдэж буй хүсэлт", "value": len(pending), "color": "#0284c7"},
    ])
    st.caption(f"Өнөөдөр хуваарьт {len(scheduled)} ажилтан")

    def table(rs: list[dict]) -> pd.DataFrame:
        return pd.DataFrame([{
            "Ажилтан": r["emp"]["full_name"],
            "Салбар": bname.get((r["entries"][0]["branch_id"] if r["entries"] else None)
                                or (r["shift"] or {}).get("branch_id") or r["emp"].get("branch_id"), ""),
            "Хуваарь": format_cell(r["shift"]) if r["shift"] else "",
            "Ирсэн": fmt_time(r["status"]["first_in"]) if r["status"]["first_in"] else "",
            "Хоцролт (мин)": r["status"]["late_min"],
            "Утас": r["emp"].get("phone") or "",
        } for r in rs])

    ui.section("Хоцорсон", "alarm")
    st.dataframe(table(late), hide_index=True, width="stretch") if late else st.caption("Хоцорсон хүн алга.")
    ui.section("Ирээгүй (хуваарьтай)", "user-x")
    st.dataframe(table(absent), hide_index=True, width="stretch") if absent else st.caption("Бүгд ирсэн.")

    with st.expander("Бүх ажилтны өнөөдрийн төлөв"):
        st.dataframe(pd.DataFrame([{
            "Ажилтан": r["emp"]["full_name"],
            "Хуваарь": (SHIFT_KINDS[r["shift"]["kind"]] + " " + format_cell(r["shift"])) if r["shift"] else "",
            "Төлөв": STATUS_LABELS[r["status"]["status"]],
            "Ирсэн": fmt_time(r["status"]["first_in"]) if r["status"]["first_in"] else "",
            "Одоо ажил дээр": bool(r["inside"]),
        } for r in rows]), hide_index=True, width="stretch")


# ------------------------------------------------------------------- requests


def requests_page() -> None:
    me = require_admin()
    ui.page_title("check", "Хүсэлт батлах")
    emps = {e["id"]: e for e in db.list_employees(active_only=False)}
    status = st.segmented_control("Төлөв", list(REQUEST_STATUS), default="pending",
                                  format_func=REQUEST_STATUS.get, key="req_status") or "pending"
    reqs = db.list_requests(status=status)
    if status != "pending":
        reqs = reqs[:100]
    if not reqs:
        st.caption("Хүсэлт алга.")
    for r in reqs:
        emp = emps.get(r["employee_id"], {})
        s, e = parse_ts(r.get("requested_start")), parse_ts(r.get("requested_end"))
        with st.container(border=True):
            st.markdown(f"**{emp.get('full_name', '?')}** · {REQUEST_TYPES[r['type']]} · {r['work_date']}")
            times = " – ".join(x for x in [fmt_time(s) if s else "", fmt_time(e) if e else ""] if x)
            st.write(f":material/schedule: {times or '—'}")
            if r.get("reason"):
                st.caption(f"Шалтгаан: {r['reason']}")
            if status == "pending":
                note = st.text_input("Тайлбар (заавал биш)", key=f"note_{r['id']}")
                a, b = st.columns(2)
                if a.button("Зөвшөөрөх", icon=":material/check:", key=f"ok_{r['id']}", type="primary", width="stretch"):
                    try:
                        db.review_request(r, True, me["id"], note)
                        ui.celebrate(("Зөвшөөрлөө", ":material/task_alt:"))
                        st.rerun()
                    except ValueError as ex:
                        st.error(str(ex))
                if b.button("Татгалзах", icon=":material/close:", key=f"no_{r['id']}", width="stretch"):
                    db.review_request(r, False, me["id"], note)
                    ui.celebrate(("Татгалзлаа", ":material/block:"))
                    st.rerun()
            else:
                rev = emps.get(r.get("reviewed_by") or "", {})
                st.caption(f"{REQUEST_STATUS[r['status']]} · {rev.get('full_name', '')}"
                           + (f" · {r['review_note']}" if r.get("review_note") else ""))


# ------------------------------------------------------------------- schedule


CELL_PATTERN = r"^$|^\d{1,2}(:\d{2})?-\d{1,2}(:\d{2})?$|^(" + "|".join(KIND_CODES.values()) + ")$"


def schedule_page() -> None:
    require_admin()
    ui.page_title("calendar", "Сарын хуваарь")
    year, month = _month_picker("sched")
    branches = db.list_branches()
    branch_id = _branch_filter(branches, "sched_branch")
    emps = [e for e in db.list_employees() if not branch_id or e.get("branch_id") == branch_id]
    if not emps:
        st.info("Ажилтан алга. Эхлээд **Ажилтнууд** хэсгээс нэмнэ үү.")
        return
    days = month_days(year, month)
    shifts = db.list_shifts(days[0], days[-1])
    cell = {(s["employee_id"], s["work_date"]): format_cell(s) for s in shifts}

    legend = " · ".join(f"**{c}** {SHIFT_KINDS[k]}" for k, c in KIND_CODES.items())
    st.caption(f"Ажлын цагийг `09-21`, `08-17`, `9:30-18` гэж бичнэ. {legend}. Хоосон = хуваарьгүй.")

    with st.expander("Бөөнөөр бөглөх", icon=":material/bolt:"):
        with st.form("bulk"):
            who = st.multiselect("Ажилтнууд", [e["id"] for e in emps],
                                 format_func=lambda i: next(e["full_name"] for e in emps if e["id"] == i))
            c1, c2 = st.columns(2)
            d1 = c1.date_input("Эхлэх", value=days[0], min_value=days[0], max_value=days[-1])
            d2 = c2.date_input("Дуусах", value=days[-1], min_value=days[0], max_value=days[-1])
            wd = st.multiselect("Гарагууд", list(range(7)), default=list(range(7)),
                                format_func=lambda i: WEEKDAYS_MN[i])
            code = st.selectbox("Хуваарь", list(SHIFT_TEMPLATES) + list(KIND_CODES.values()) + ["(арилгах)"])
            go = st.form_submit_button("Бөглөх", type="primary", icon=":material/format_paint:")
        if go:
            if not who:
                st.error("Ажилтан сонгоно уу.")
            else:
                ups, n = [], 0
                for emp_id in who:
                    emp = next(e for e in emps if e["id"] == emp_id)
                    dels = []
                    for d in days:
                        if d1 <= d <= d2 and d.weekday() in wd:
                            if code == "(арилгах)":
                                dels.append(d)
                            else:
                                p = parse_cell(code)
                                ups.append({"employee_id": emp_id, "work_date": d, "branch_id": emp.get("branch_id"), **p})
                            n += 1
                    db.delete_shifts(emp_id, dels)
                db.upsert_shifts(ups)
                st.success(f"{n} өдөр шинэчлэгдлээ.")
                st.rerun()

    col_names = {d: f"{d.day:02d} {WEEKDAYS_MN[d.weekday()]}" for d in days}
    data = [{"id": e["id"], "Ажилтан": e["full_name"],
             **{col_names[d]: cell.get((e["id"], d.isoformat()), "") for d in days}} for e in emps]
    df = pd.DataFrame(data).set_index("id")
    cfg = {"Ажилтан": st.column_config.TextColumn(disabled=True, pinned=True, width="medium")}
    for d in days:
        cfg[col_names[d]] = st.column_config.TextColumn(width="small", validate=CELL_PATTERN)
    edited = st.data_editor(df, column_config=cfg, hide_index=True, width="stretch",
                            num_rows="fixed", key=f"grid_{year}_{month}_{branch_id}")

    counts = {col: int((edited[col].astype(str).str.contains("-")).sum()) for col in col_names.values()}
    st.caption("Өдөр бүр ажиллах хүний тоо: " + ", ".join(f"{k.split()[0]}:{v}" for k, v in counts.items()))

    if st.button("Хадгалах", icon=":material/save:", type="primary"):
        ups, errors, changed = [], [], 0
        emp_by = {e["id"]: e for e in emps}
        for emp_id, row in edited.iterrows():
            dels = []
            for d in days:
                new = str(row[col_names[d]] or "").strip()
                old = cell.get((emp_id, d.isoformat()), "")
                if new == old:
                    continue
                changed += 1
                try:
                    p = parse_cell(new)
                except ValueError as ex:
                    errors.append(f"{emp_by[emp_id]['full_name']} {d}: {ex}")
                    continue
                if p is None:
                    dels.append(d)
                else:
                    ups.append({"employee_id": emp_id, "work_date": d,
                                "branch_id": emp_by[emp_id].get("branch_id"), **p})
            db.delete_shifts(emp_id, dels)
        db.upsert_shifts(ups)
        if errors:
            st.error("Зарим нүд буруу:\n\n" + "\n\n".join(errors))
        st.success(f"{changed - len(errors)} өөрчлөлт хадгалагдлаа.")


# ------------------------------------------------------------------ employees


def _employee_form(emp: dict | None, branches: list[dict], key: str) -> dict | None:
    e = emp or {}
    bopts = [None] + [b["id"] for b in branches]
    bnames = {b["id"]: b["name"] for b in branches}
    with st.form(key):
        c1, c2 = st.columns(2)
        last = c1.text_input("Овог", e.get("last_name") or "")
        name = c2.text_input("Нэр *", e.get("full_name") or "")
        reg = c1.text_input("Регистрийн дугаар", e.get("register_no") or "")
        phone = c2.text_input("Утас", e.get("phone") or "")
        email = c1.text_input("И-мэйл", e.get("email") or "")
        pos = c2.text_input("Албан тушаал", e.get("position") or "")
        branch = c1.selectbox("Салбар", bopts, index=bopts.index(e.get("branch_id")) if e.get("branch_id") in bopts else 0,
                              format_func=lambda i: "—" if i is None else bnames[i])
        role = c2.selectbox("Эрх", list(ROLE_LABELS), index=list(ROLE_LABELS).index(e.get("role", "employee")),
                            format_func=ROLE_LABELS.get)
        bd = c1.date_input("Төрсөн огноо", value=date.fromisoformat(e["birth_date"]) if e.get("birth_date") else None,
                           min_value=date(1940, 1, 1), max_value=today_local())
        hd = c2.date_input("Ажилд орсон огноо", value=date.fromisoformat(e["hire_date"]) if e.get("hire_date") else None,
                           min_value=date(1990, 1, 1))
        addr = st.text_input("Гэрийн хаяг", e.get("address") or "")
        st.markdown("**Яаралтай үед холбоо барих**")
        c3, c4, c5 = st.columns(3)
        ecn = c3.text_input("Нэр", e.get("emergency_contact_name") or "")
        ecp = c4.text_input("Утас ", e.get("emergency_contact_phone") or "")
        ecr = c5.text_input("Хамаарал", e.get("emergency_contact_rel") or "")
        note = st.text_area("Тэмдэглэл", e.get("note") or "")
        extra = {}
        if emp is None:
            st.markdown("**Нэвтрэх**")
            c6, c7 = st.columns(2)
            extra["login"] = c6.text_input("Нэвтрэх нэр (утас эсвэл и-мэйл) *", help="Хоосон бол дээрх утсыг ашиглана")
            extra["password"] = c7.text_input("Анхны нууц үг", value=st.session_state.setdefault(f"{key}_pw", _gen_password()))
        else:
            extra["active"] = st.checkbox("Идэвхтэй", value=e.get("active", True))
        ok = st.form_submit_button("Хадгалах", type="primary", icon=":material/save:")
    if not ok:
        return None
    if not name.strip():
        st.error("Нэр заавал.")
        return None
    return {
        "full_name": name.strip(), "last_name": last.strip() or None, "register_no": reg.strip().upper() or None,
        "phone": phone.strip() or None, "email": email.strip() or None, "position": pos.strip() or None,
        "branch_id": branch, "role": role, "birth_date": bd, "hire_date": hd, "address": addr.strip() or None,
        "emergency_contact_name": ecn.strip() or None, "emergency_contact_phone": ecp.strip() or None,
        "emergency_contact_rel": ecr.strip() or None, "note": note.strip() or None, **extra,
    }


def employees_page() -> None:
    me = require_admin()
    ui.page_title("users", "Ажилтнууд", "Palomo profiles")
    branches = db.list_branches()
    bname = {b["id"]: b["name"] for b in branches}
    show_inactive = st.toggle("Идэвхгүйг харуулах")
    emps = db.list_employees(active_only=not show_inactive)

    tab_list, tab_add, tab_edit = st.tabs([":material/list: Жагсаалт", ":material/person_add: Нэмэх", ":material/edit: Засах"])
    with tab_list:
        q = st.text_input("Хайх", placeholder="Нэр, утас, регистр…")
        rows = [{
            "Овог": e.get("last_name") or "", "Нэр": e["full_name"], "Регистр": e.get("register_no") or "",
            "Утас": e.get("phone") or "", "Албан тушаал": e.get("position") or "",
            "Салбар": bname.get(e.get("branch_id"), ""), "Эрх": ROLE_LABELS[e["role"]],
            "Нэвтрэх": e["login"], "Идэвхтэй": bool(e["active"]),
        } for e in emps]
        df = pd.DataFrame(rows)
        if q and not df.empty:
            df = df[df.apply(lambda r: q.lower() in " ".join(map(str, r.values)).lower(), axis=1)]
        st.dataframe(df, hide_index=True, width="stretch")
        st.caption(f"{len(df)} ажилтан")

    with tab_add:
        data = _employee_form(None, branches, "add_emp")
        if data:
            login = data.pop("login").strip() or (data.get("phone") or "")
            pw = data.pop("password")
            if not login:
                st.error("Нэвтрэх нэр эсвэл утас оруулна уу.")
            elif len(pw) < 6:
                st.error("Нууц үг 6+ тэмдэгт байх ёстой.")
            else:
                try:
                    db.create_employee(data, login, pw)
                    st.session_state.pop("add_emp_pw", None)
                    st.success(f"{data['full_name']} нэмэгдлээ. Нэвтрэх нэр: **{db.normalize_login(login)}**, "
                               f"нууц үг: **{pw}** — ажилтанд дамжуулаарай.")
                except Exception as ex:  # noqa: BLE001
                    st.error(f"Нэмж чадсангүй: {ex}")

    with tab_edit:
        if not emps:
            st.caption("Ажилтан алга.")
            return
        emp_id = st.selectbox("Ажилтан", [e["id"] for e in emps],
                              format_func=lambda i: next(f"{e['full_name']} ({e['login']})" for e in emps if e["id"] == i))
        emp = next(e for e in emps if e["id"] == emp_id)
        data = _employee_form(emp, branches, f"edit_{emp_id}")
        if data:
            if emp_id == me["id"] and (data["role"] != "admin" or not data.get("active", True)):
                st.error("Өөрийн админ эрхийг хасах / идэвхгүй болгох боломжгүй.")
            else:
                db.update_employee(emp_id, data)
                st.success("Хадгалагдлаа.")
                st.rerun()
        with st.expander("Нууц үг шинэчлэх", icon=":material/key:"):
            new_pw = st.text_input("Шинэ нууц үг", value=_gen_password(), key=f"rpw_{emp_id}")
            if st.button("Шинэчлэх", icon=":material/key:", key=f"rbtn_{emp_id}"):
                if len(new_pw) < 6 or not emp.get("auth_user_id"):
                    st.error("6+ тэмдэгт оруулна уу.")
                else:
                    db.set_password(emp["auth_user_id"], new_pw)
                    st.success(f"Шинэ нууц үг: **{new_pw}**")


# -------------------------------------------------------------------- branches


def branches_page() -> None:
    require_admin()
    import folium
    from streamlit_folium import st_folium

    ui.page_title("pin", "Салбарууд")
    st.caption("Газрын зураг дээр дарж салбарын байршлыг сонгоод доорх маягтыг бөглөнө. "
               "Тойрог нь ирц бүртгэх зөвшөөрөгдсөн бүс.")
    branches = db.list_branches(active_only=False)

    pick = st.session_state.get("branch_pick")
    center = pick or (UB_CENTER if not branches else (branches[0]["lat"], branches[0]["lng"]))
    m = folium.Map(location=center, zoom_start=13 if not pick else 16)
    for b in branches:
        color = "#2563eb" if b["active"] else "#9ca3af"
        folium.Circle((b["lat"], b["lng"]), radius=b["radius_m"], color=color, fill=True, fill_opacity=0.15).add_to(m)
        folium.Marker((b["lat"], b["lng"]), tooltip=b["name"],
                      icon=folium.Icon(color="blue" if b["active"] else "gray", icon="plus-sign")).add_to(m)
    if pick:
        folium.Marker(pick, tooltip="Шинэ байршил", icon=folium.Icon(color="red")).add_to(m)
    out = st_folium(m, height=420, use_container_width=True, returned_objects=["last_clicked"], key="branch_map")
    if out and out.get("last_clicked"):
        p = (round(out["last_clicked"]["lat"], 6), round(out["last_clicked"]["lng"], 6))
        if p != pick:
            st.session_state["branch_pick"] = p
            st.rerun()

    mode_opts = [None] + [b["id"] for b in branches]
    names = {b["id"]: b["name"] + ("" if b["active"] else " (идэвхгүй)") for b in branches}
    edit_id = st.selectbox("Үйлдэл", mode_opts, format_func=lambda i: "+ Шинэ салбар" if i is None else f"Засах: {names[i]}")
    b = next((x for x in branches if x["id"] == edit_id), {})
    lat0 = pick[0] if pick else b.get("lat", UB_CENTER[0])
    lng0 = pick[1] if pick else b.get("lng", UB_CENTER[1])
    with st.form(f"branch_{edit_id}"):
        name = st.text_input("Нэр *", b.get("name", ""))
        addr = st.text_input("Хаяг", b.get("address") or "")
        c1, c2, c3 = st.columns(3)
        lat = c1.number_input("Өргөрөг (lat)", value=float(lat0), format="%.6f")
        lng = c2.number_input("Уртраг (lng)", value=float(lng0), format="%.6f")
        radius = c3.number_input("Радиус (м)", min_value=10, max_value=5000, value=int(b.get("radius_m", 100)), step=10)
        active = st.checkbox("Идэвхтэй", value=b.get("active", True))
        ok = st.form_submit_button("Хадгалах", type="primary", icon=":material/save:")
    if ok:
        if not name.strip():
            st.error("Нэр заавал.")
        else:
            db.save_branch({"name": name.strip(), "address": addr.strip() or None, "lat": lat, "lng": lng,
                            "radius_m": int(radius), "active": active}, edit_id)
            st.session_state.pop("branch_pick", None)
            st.success("Хадгалагдлаа.")
            st.rerun()


# --------------------------------------------------------------------- reports


def _to_excel(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
            ws = xw.sheets[name]
            ws.freeze_panes = "B2"
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col) + 2
                ws.column_dimensions[col[0].column_letter].width = min(max(width, 8), 40)
    return buf.getvalue()


def reports_page() -> None:
    require_admin()
    ui.page_title("chart", "Тайлан ба Excel")
    year, month = _month_picker("rep")
    branches = db.list_branches(active_only=False)
    branch_id = _branch_filter([b for b in branches if b["active"]], "rep_branch")
    days = month_days(year, month)
    emps = [e for e in db.list_employees(active_only=False) if not branch_id or e.get("branch_id") == branch_id]
    shifts = db.list_shifts(days[0], days[-1])
    entries = db.list_entries(days[0], days[-1])
    breaks = db.list_breaks([e["id"] for e in entries]) if entries else []
    reqs = db.list_requests(start=days[0], end=days[-1])
    detail, summary = build_monthly_report(emps, branches, shifts, entries, breaks, reqs, year, month)

    ui.section("Нэгтгэл", "chart")
    st.dataframe(summary, hide_index=True, width="stretch")
    with st.expander("Өдөр тутмын дэлгэрэнгүй"):
        st.dataframe(detail, hide_index=True, width="stretch")

    emp_by = {e["id"]: e for e in emps}
    req_df = pd.DataFrame([{
        "Ажилтан": emp_by[r["employee_id"]]["full_name"], "Төрөл": REQUEST_TYPES[r["type"]],
        "Огноо": r["work_date"], "Эхлэх": fmt_time(parse_ts(r.get("requested_start"))),
        "Дуусах": fmt_time(parse_ts(r.get("requested_end"))), "Шалтгаан": r.get("reason") or "",
        "Төлөв": REQUEST_STATUS[r["status"]],
    } for r in reqs if r["employee_id"] in emp_by])
    profiles = pd.DataFrame([{
        "Овог": e.get("last_name") or "", "Нэр": e["full_name"], "Регистр": e.get("register_no") or "",
        "Утас": e.get("phone") or "", "И-мэйл": e.get("email") or "", "Албан тушаал": e.get("position") or "",
        "Салбар": next((b["name"] for b in branches if b["id"] == e.get("branch_id")), ""),
        "Ажилд орсон": e.get("hire_date") or "", "Яаралтай холбоо": e.get("emergency_contact_name") or "",
        "Яаралтай утас": e.get("emergency_contact_phone") or "", "Идэвхтэй": "Тийм" if e["active"] else "Үгүй",
    } for e in emps])
    xls = _to_excel({"Нэгтгэл": summary, "Өдөр тутам": detail, "Хүсэлт": req_df, "Ажилтнууд": profiles})
    st.download_button("Excel татах", xls, icon=":material/download:", file_name=f"IasoTime_{year}-{month:02d}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")

    ui.section("Цагийн бүртгэл засах", "edit")
    st.caption("Алдаатай ирсэн/явсан цагийг гараар засна. Цагийг `ЖЖЖЖ-СС-ӨӨ ЦЦ:ММ` хэлбэрээр.")
    emp_id = st.selectbox("Ажилтан", [None] + [e["id"] for e in emps],
                          format_func=lambda i: "— сонгох —" if i is None else emp_by[i]["full_name"], key="fix_emp")
    if not emp_id:
        return
    mine = [e for e in entries if e["employee_id"] == emp_id]
    df = pd.DataFrame([{
        "id": e["id"],
        "Ирсэн": parse_ts(e["clock_in"]).strftime("%Y-%m-%d %H:%M"),
        "Явсан": parse_ts(e["clock_out"]).strftime("%Y-%m-%d %H:%M") if e.get("clock_out") else "",
        "Устгах": False,
    } for e in mine], columns=["id", "Ирсэн", "Явсан", "Устгах"])
    ed = st.data_editor(df.set_index("id") if not df.empty else df, hide_index=True, width="stretch",
                        key=f"fix_{emp_id}_{year}_{month}")
    if st.button("Засвар хадгалах", icon=":material/save:") and not df.empty:
        def parse_local(s: str) -> datetime | None:
            s = (s or "").strip()
            return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=now_local().tzinfo) if s else None
        try:
            for eid, row in ed.iterrows():
                orig = next(e for e in mine if e["id"] == eid)
                if row["Устгах"]:
                    db.delete_entry(eid)
                    continue
                cin, cout = parse_local(row["Ирсэн"]), parse_local(row["Явсан"])
                if cin is None:
                    raise ValueError("Ирсэн цаг хоосон байж болохгүй")
                if cout and cout <= cin:
                    raise ValueError(f"{row['Ирсэн']}: явсан цаг ирснээс хойш байх ёстой")
                if cin != parse_ts(orig["clock_in"]) or cout != parse_ts(orig.get("clock_out")):
                    db.update_entry(eid, {"clock_in": cin, "clock_out": cout, "work_date": cin.date(),
                                          "source": "admin"})
            st.success("Хадгалагдлаа.")
            st.rerun()
        except ValueError as ex:
            st.error(f"Алдаа: {ex}")

    with st.expander("Гараар бүртгэл нэмэх", icon=":material/add_circle:"):
        with st.form(f"add_entry_{emp_id}"):
            d = st.date_input("Огноо", value=today_local(), min_value=days[0], max_value=days[-1])
            c1, c2 = st.columns(2)
            t1 = c1.time_input("Ирсэн", value=None, step=300)
            t2 = c2.time_input("Явсан", value=None, step=300)
            ok = st.form_submit_button("Нэмэх", icon=":material/add:")
        if ok:
            if not t1 or (t2 and t2 <= t1):
                st.error("Ирсэн цаг оруулж, явсан цаг түүнээс хойш байх ёстой.")
            else:
                tz = now_local().tzinfo
                row = db.clock_in(emp_id, emp_by[emp_id].get("branch_id"), None, None, None, source="admin",
                                  at=datetime.combine(d, t1, tzinfo=tz))
                if t2:
                    db.update_entry(row["id"], {"clock_out": datetime.combine(d, t2, tzinfo=tz)})
                st.success("Нэмэгдлээ.")
                st.rerun()
