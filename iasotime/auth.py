"""Login, logout and first-admin setup."""
from __future__ import annotations

import streamlit as st

from . import db, ui
from .config import APP_NAME, COMPANY


def current_user() -> dict | None:
    return st.session_state.get("user")


def is_admin() -> bool:
    u = current_user()
    return bool(u and u.get("role") == "admin")


def refresh_user() -> None:
    u = current_user()
    if u:
        fresh = db.get_employee(u["id"])
        if fresh and fresh.get("active"):
            st.session_state["user"] = fresh
        else:
            logout()


def logout() -> None:
    for k in list(st.session_state.keys()):
        del st.session_state[k]


def require_admin() -> dict:
    u = current_user()
    if not u or u.get("role") != "admin":
        st.error("Энэ хэсэг зөвхөн админд нээлттэй.")
        st.stop()
    return u


def _header() -> None:
    ui.hero(COMPANY, APP_NAME, "Ажлын цагийн бүртгэл · Iaso-Tech", height=200, icon="clock")


def login_page() -> None:
    _header()
    with st.form("login"):
        login = st.text_input("Утасны дугаар эсвэл и-мэйл", autocomplete="username")
        password = st.text_input("Нууц үг", type="password", autocomplete="current-password")
        ok = st.form_submit_button("Нэвтрэх", type="primary", icon=":material/login:", width="stretch")
    if ok:
        if not login or not password:
            st.error("Нэвтрэх нэр, нууц үгээ оруулна уу.")
            return
        try:
            auth_id = db.sign_in(login, password)
        except ValueError as e:
            st.error(str(e))
            return
        emp = db.get_employee_by_auth(auth_id) if auth_id else None
        if not emp:
            st.error("Нэвтрэх нэр эсвэл нууц үг буруу байна.")
            return
        if not emp.get("active"):
            st.error("Таны эрх идэвхгүй байна. HR-тай холбогдоно уу.")
            return
        st.session_state["user"] = emp
        st.rerun()


def first_admin_page() -> None:
    """Shown only while the database has no admin yet."""
    _header()
    st.info("Анхны тохиргоо: HR админ хэрэглэгчийг үүсгэнэ үү. Энэ хуудас админ үүссэний дараа алга болно.")
    with st.form("first_admin"):
        name = st.text_input("Нэр")
        login = st.text_input("Утасны дугаар эсвэл и-мэйл (нэвтрэх нэр)")
        pw = st.text_input("Нууц үг (8+ тэмдэгт)", type="password")
        pw2 = st.text_input("Нууц үг давтах", type="password")
        ok = st.form_submit_button("Админ үүсгэх", type="primary", icon=":material/admin_panel_settings:")
    if ok:
        if not name or not login or len(pw) < 8 or pw != pw2:
            st.error("Бүх талбарыг бөглөж, 8+ тэмдэгттэй ижил нууц үг оруулна уу.")
            return
        try:
            emp = db.create_employee({"full_name": name, "role": "admin", "position": "HR"}, login, pw)
        except Exception as e:  # noqa: BLE001
            st.error(f"Үүсгэж чадсангүй: {e}")
            return
        st.session_state["user"] = emp
        st.rerun()
