from datetime import date, datetime, time

import pytest

from iasotime.config import TZ
from iasotime.logic import (
    attendance_status,
    build_monthly_report,
    check_location,
    format_cell,
    haversine_m,
    parse_cell,
    worked_minutes,
)


def ub(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=TZ)


BR = [
    {"id": "b1", "name": "Салбар 1", "lat": 47.9185, "lng": 106.9176, "radius_m": 100},
    {"id": "b2", "name": "Салбар 2", "lat": 47.9200, "lng": 106.9300, "radius_m": 100},
]


def test_haversine_about_right():
    # 0.001 deg latitude ≈ 111 m
    assert 105 < haversine_m(47.0, 106.0, 47.001, 106.0) < 115


def test_check_location_inside_and_outside():
    ok = check_location(47.9186, 106.9177, 10, BR, "b2")
    assert ok["ok"] and ok["branch"]["id"] == "b1"
    far = check_location(47.93, 106.95, 10, BR, "b1")
    assert not far["ok"] and far["distance_m"] > 1000


def test_accuracy_tolerance_is_capped():
    # ~145 m away: radius 100 + accuracy capped at 50 → just inside; huge accuracy doesn't help further
    p = (47.9185 + 0.0013, 106.9176)
    assert check_location(*p, 500, BR, None)["ok"]
    p2 = (47.9185 + 0.0016, 106.9176)  # ~178 m
    assert not check_location(*p2, 5000, BR, None)["ok"]


@pytest.mark.parametrize("code,kind,start,end", [
    ("09-21", "work", time(9), time(21)),
    ("9:30-18", "work", time(9, 30), time(18)),
    ("АМ", "day_off", None, None),
    ("өв", "sick", None, None),
])
def test_parse_cell(code, kind, start, end):
    p = parse_cell(code)
    assert p == {"kind": kind, "start_time": start, "end_time": end}


@pytest.mark.parametrize("bad", ["21-09", "abc", "25-26"])
def test_parse_cell_bad(bad):
    with pytest.raises(ValueError):
        parse_cell(bad)


def test_cell_roundtrip():
    for code in ["09-21", "09:30-18", "ЭА", "БА"]:
        assert format_cell(parse_cell(code)) == code
    assert parse_cell("") is None


SHIFT = {"employee_id": "e1", "work_date": "2026-12-07", "kind": "work", "start_time": "09:00:00",
         "end_time": "21:00:00", "branch_id": "b1"}


def test_attendance_statuses():
    now = ub(2026, 12, 7, 10)
    assert attendance_status(SHIFT, [{"clock_in": ub(2026, 12, 7, 9, 3).isoformat()}], now)["status"] == "on_time"
    late = attendance_status(SHIFT, [{"clock_in": ub(2026, 12, 7, 9, 20).isoformat()}], now)
    assert late["status"] == "late" and late["late_min"] == 20
    assert attendance_status(SHIFT, [], ub(2026, 12, 7, 9, 4))["status"] == "upcoming"
    assert attendance_status(SHIFT, [], now)["status"] == "absent"
    assert attendance_status(None, [], now)["status"] == "no_shift"
    assert attendance_status({**SHIFT, "kind": "sick"}, [], now)["status"] == "off"


def test_worked_minutes_minus_breaks():
    e = {"clock_in": ub(2026, 12, 7, 9).isoformat(), "clock_out": ub(2026, 12, 7, 21).isoformat()}
    brk = [{"break_start": ub(2026, 12, 7, 13).isoformat(), "break_end": ub(2026, 12, 7, 14).isoformat()}]
    assert worked_minutes(e, brk) == 11 * 60


def test_monthly_report():
    emps = [{"id": "e1", "full_name": "Бат", "branch_id": "b1", "register_no": "УБ99", "position": "Эм зүйч"}]
    shifts = [SHIFT, {**SHIFT, "work_date": "2026-12-08"}, {**SHIFT, "work_date": "2026-12-09", "kind": "vacation",
                                                            "start_time": None, "end_time": None}]
    entries = [{"id": "t1", "employee_id": "e1", "branch_id": "b1", "work_date": "2026-12-07",
                "clock_in": ub(2026, 12, 7, 9, 15).isoformat(), "clock_out": ub(2026, 12, 7, 21).isoformat()}]
    reqs = [{"employee_id": "e1", "type": "overtime", "status": "approved", "work_date": "2026-12-07",
             "requested_start": ub(2026, 12, 7, 21).isoformat(), "requested_end": ub(2026, 12, 7, 22, 30).isoformat()}]
    detail, summary = build_monthly_report(emps, BR, shifts, entries, [], reqs, 2026, 12, now=ub(2026, 12, 10, 12))
    s = summary.iloc[0]
    assert s["Хоцорсон удаа"] == 1 and s["Хоцролт (мин)"] == 15
    assert s["Ирээгүй өдөр"] == 1  # 8th
    assert s["Ээлжийн амралт"] == 1
    assert s["Илүү цаг (цаг)"] == 1.5
    assert s["Ажилласан (цаг)"] == 11.75
    assert len(detail) == 3
