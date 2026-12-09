"""IasoTime — employee time registration for Palomo / Zuunnast Pharmacy.

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from iasotime import auth, db, ui
from iasotime.config import APP_NAME, ROLE_LABELS
from iasotime.views import admin, employee

st.set_page_config(page_title=APP_NAME, page_icon=":material/schedule:", layout="centered", initial_sidebar_state="auto")

ui.inject_css()


def setup_missing() -> None:
    ui.page_title("clock", APP_NAME)
    st.error("Supabase тохиргоо алга байна.")
    st.markdown(
        "Streamlit Cloud → App → **Settings → Secrets** хэсэгт дараахыг нэмнэ үү:\n\n"
        "```toml\nSUPABASE_URL = \"https://xxxx.supabase.co\"\n"
        "SUPABASE_ANON_KEY = \"eyJ...\"\nSUPABASE_SERVICE_KEY = \"eyJ...\"\n```"
    )


def main() -> None:
    if not db.is_configured():
        setup_missing()
        return

    user = auth.current_user()
    if not user:
        if db.count_admins() == 0:
            auth.first_admin_page()
        else:
            auth.login_page()
        return

    emp_pages = [
        st.Page(employee.clock_page, title="Ирц бүртгэх", icon=":material/schedule:", url_path="clock", default=True),
        st.Page(employee.requests_page, title="Хүсэлт", icon=":material/edit_note:", url_path="my-requests"),
        st.Page(employee.schedule_page, title="Миний хуваарь", icon=":material/calendar_month:", url_path="my-schedule"),
        st.Page(employee.profile_page, title="Миний мэдээлэл", icon=":material/person:", url_path="me"),
    ]
    if user["role"] == "admin":
        pages = {
            "HR": [
                st.Page(admin.dashboard_page, title="Өнөөдөр", icon=":material/dashboard:", url_path="dashboard", default=True),
                st.Page(admin.requests_page, title="Хүсэлт батлах", icon=":material/task_alt:", url_path="approvals"),
                st.Page(admin.schedule_page, title="Сарын хуваарь", icon=":material/edit_calendar:", url_path="schedule"),
                st.Page(admin.employees_page, title="Ажилтнууд", icon=":material/group:", url_path="employees"),
                st.Page(admin.branches_page, title="Салбарууд", icon=":material/location_on:", url_path="branches"),
                st.Page(admin.reports_page, title="Тайлан / Excel", icon=":material/summarize:", url_path="reports"),
            ],
            "Би": [
                st.Page(employee.clock_page, title="Ирц бүртгэх", icon=":material/schedule:", url_path="clock"),
                *emp_pages[1:],
            ],
        }
    else:
        pages = emp_pages

    with st.sidebar:
        st.markdown(
            f"<div style='font-family:Unbounded,sans-serif;font-size:1.3rem;font-weight:700;display:flex;gap:10px;"
            f"align-items:center'>{ui.svg('clock', 24, '#5eead4', 2.4)}{APP_NAME}</div>"
            f"<div style='opacity:.8;margin:2px 0 10px'>{user['full_name']} · {ROLE_LABELS[user['role']]}</div>",
            unsafe_allow_html=True,
        )
        if st.button("Гарах", icon=":material/logout:", width="stretch"):
            auth.logout()
            st.rerun()

    nav = st.navigation(pages)
    ui.run_celebration()
    nav.run()


main()
