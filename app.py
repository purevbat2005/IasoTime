"""IasoTime — employee time registration for Palomo / Zuunnast Pharmacy.

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from iasotime import auth, db
from iasotime.config import APP_NAME, ROLE_LABELS
from iasotime.views import admin, employee

st.set_page_config(page_title=APP_NAME, page_icon="⏱️", layout="centered", initial_sidebar_state="auto")

st.markdown(
    """
    <style>
      /* bigger tap targets on phones */
      .stButton button, .stFormSubmitButton button, .stDownloadButton button { min-height: 3rem; font-size: 1.05rem; }
      [data-testid="stMetricValue"] { font-size: 1.3rem; }
      #MainMenu, footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)


def setup_missing() -> None:
    st.title(f"⏱️ {APP_NAME}")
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
        st.Page(employee.clock_page, title="Ирц бүртгэх", icon="⏱️", url_path="clock", default=True),
        st.Page(employee.requests_page, title="Хүсэлт", icon="📝", url_path="my-requests"),
        st.Page(employee.schedule_page, title="Миний хуваарь", icon="📅", url_path="my-schedule"),
        st.Page(employee.profile_page, title="Миний мэдээлэл", icon="👤", url_path="me"),
    ]
    if user["role"] == "admin":
        pages = {
            "HR": [
                st.Page(admin.dashboard_page, title="Өнөөдөр", icon="📊", url_path="dashboard", default=True),
                st.Page(admin.requests_page, title="Хүсэлт батлах", icon="✅", url_path="approvals"),
                st.Page(admin.schedule_page, title="Сарын хуваарь", icon="🗓️", url_path="schedule"),
                st.Page(admin.employees_page, title="Ажилтнууд", icon="👥", url_path="employees"),
                st.Page(admin.branches_page, title="Салбарууд", icon="📍", url_path="branches"),
                st.Page(admin.reports_page, title="Тайлан / Excel", icon="📑", url_path="reports"),
            ],
            "Би": [
                st.Page(employee.clock_page, title="Ирц бүртгэх", icon="⏱️", url_path="clock"),
                *emp_pages[1:],
            ],
        }
    else:
        pages = emp_pages

    with st.sidebar:
        st.markdown(f"**⏱️ {APP_NAME}**")
        st.caption(f"{user['full_name']} · {ROLE_LABELS[user['role']]}")
        if st.button("Гарах", width="stretch"):
            auth.logout()
            st.rerun()

    st.navigation(pages).run()


main()
