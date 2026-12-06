"""Render every page against the in-memory fake DB and check there are no exceptions."""
from datetime import timedelta

import pytest
from streamlit.testing.v1 import AppTest

from iasotime.logic import at_local, today_local
from tests import fake_db

T = 30


@pytest.fixture()
def seeded(monkeypatch):
    fake_db.install(monkeypatch)
    b = fake_db.save_branch({"name": "Зууннаст 1", "address": "СБД", "lat": 47.9185, "lng": 106.9176, "radius_m": 100})
    admin = fake_db.create_employee({"full_name": "HR Сараа", "role": "admin"}, "99110000", "secret123")
    emp = fake_db.create_employee({"full_name": "Бат", "branch_id": b["id"], "phone": "88112233",
                                   "position": "Эм зүйч"}, "88112233", "pass1234")
    today = today_local()
    fake_db.upsert_shifts([{"employee_id": emp["id"], "work_date": today + timedelta(days=i), "branch_id": b["id"],
                            "kind": "work", "start_time": "09:00:00", "end_time": "21:00:00"} for i in range(-3, 5)])
    fake_db.clock_in(emp["id"], b["id"], 47.9185, 106.9176, 3, at=at_local(today - timedelta(days=1),
                                                                          __import__("datetime").time(9, 12)))
    fake_db.create_request({"employee_id": emp["id"], "type": "missed_out", "work_date": today - timedelta(days=1),
                            "requested_end": at_local(today - timedelta(days=1), __import__("datetime").time(21)),
                            "reason": "Мартсан"})
    return {"admin": admin, "emp": emp, "branch": b}


def page(module: str, fn: str, user: dict) -> AppTest:
    at = AppTest.from_string(f"from iasotime.views import {module}\n{module}.{fn}()\n", default_timeout=T)
    at.session_state["user"] = user
    return at.run()


def ok(at: AppTest):
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_first_admin_then_login(monkeypatch):
    fake_db.install(monkeypatch)
    at = AppTest.from_file("../app.py", default_timeout=T).run()
    ok(at)
    assert any("Анхны тохиргоо" in i.value for i in at.info)
    at.text_input[0].input("HR")
    at.text_input[1].input("99112233")
    at.text_input[2].input("password1")
    at.text_input[3].input("password1")
    at.button[0].click().run()
    ok(at)
    assert at.session_state["user"]["role"] == "admin"
    # logout → login page with the same credentials
    at.session_state["user"] = None
    del at.session_state["user"]
    at.run()
    at.text_input[0].input("9911-2233")
    at.text_input[1].input("password1")
    at.button[0].click().run()
    ok(at)
    assert at.session_state["user"]["full_name"] == "HR"


def test_wrong_password(seeded):
    at = AppTest.from_file("../app.py", default_timeout=T).run()
    at.text_input[0].input("88112233")
    at.text_input[1].input("nope")
    at.button[0].click().run()
    ok(at)
    assert at.error and "буруу" in at.error[0].value


def test_app_shell_employee_and_admin(seeded):
    for who in ("emp", "admin"):
        at = AppTest.from_file("../app.py", default_timeout=T)
        at.session_state["user"] = seeded[who]
        ok(at.run())


@pytest.mark.parametrize("fn", ["clock_page", "requests_page", "schedule_page", "profile_page"])
def test_employee_pages(seeded, fn):
    ok(page("employee", fn, seeded["emp"]))


@pytest.mark.parametrize("fn", ["dashboard_page", "requests_page", "schedule_page", "employees_page",
                                "branches_page", "reports_page"])
def test_admin_pages(seeded, fn):
    ok(page("admin", fn, seeded["admin"]))


def test_employee_blocked_from_admin(seeded):
    at = page("admin", "dashboard_page", seeded["emp"])
    assert at.error and "админ" in at.error[0].value


def test_approve_missed_out_fixes_entry(seeded):
    at = ok(page("admin", "requests_page", seeded["admin"]))
    next(b for b in at.button if "Зөвшөөрөх" in b.label).click().run()
    ok(at)
    e = fake_db.STORE["time_entries"][0]
    assert e["clock_out"] and e["clock_out"].startswith((today_local() - timedelta(days=1)).isoformat())
    assert fake_db.STORE["time_requests"][0]["status"] == "approved"


def test_employee_sends_request(seeded):
    at = ok(page("employee", "requests_page", seeded["emp"]))
    at.selectbox[0].set_value("overtime")
    import datetime as dt
    at.time_input[0].set_value(dt.time(21))
    at.time_input[1].set_value(dt.time(22))
    at.text_area[0].input("Бараа тооллого")
    next(b for b in at.button if b.label == "Илгээх").click().run()
    ok(at)
    assert any(r["type"] == "overtime" for r in fake_db.STORE["time_requests"])


def test_schedule_bulk_fill(seeded):
    at = ok(page("admin", "schedule_page", seeded["admin"]))
    at.multiselect[0].set_value([seeded["emp"]["id"]])
    sel = next(s for s in at.selectbox if s.label == "Хуваарь")
    sel.set_value("ЭА")
    next(b for b in at.button if b.label == "Бөглөх").click().run()
    ok(at)
    assert all(s["kind"] == "vacation" for s in fake_db.STORE["shifts"])
    assert len(fake_db.STORE["shifts"]) >= 28


def test_reports_excel(seeded):
    at = ok(page("admin", "reports_page", seeded["admin"]))
    assert at.get("download_button")
