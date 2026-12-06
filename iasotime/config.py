"""Constants and Mongolian labels shared across the app."""
from __future__ import annotations

from datetime import time
from zoneinfo import ZoneInfo

APP_NAME = "IasoTime"
COMPANY = "Palomo · Зууннаст эмийн сан"
TZ = ZoneInfo("Asia/Ulaanbaatar")

# Minutes after the scheduled start before someone counts as late.
LATE_GRACE_MIN = 5

# Phone logins are turned into this internal e-mail for Supabase Auth.
PHONE_LOGIN_DOMAIN = "staff.iasotime.app"

ROLE_LABELS = {"admin": "Админ (HR)", "employee": "Ажилтан"}

SHIFT_KINDS = {
    "work": "Ажлын өдөр",
    "day_off": "Амралтын өдөр",
    "vacation": "Ээлжийн амралт",
    "sick": "Өвчтэй",
    "holiday": "Баярын өдөр",
    "leave": "Чөлөө",
}

# Codes used in the monthly calendar grid. Work shifts are written "HH-HH".
KIND_CODES = {
    "day_off": "АМ",
    "vacation": "ЭА",
    "sick": "ӨВ",
    "holiday": "БА",
    "leave": "ЧӨ",
}
CODE_TO_KIND = {v: k for k, v in KIND_CODES.items()}

# Ready-made work shifts for the calendar (pharmacy 09–21, back office 08–17 / 09–18).
SHIFT_TEMPLATES = {
    "09-21": (time(9, 0), time(21, 0)),
    "08-17": (time(8, 0), time(17, 0)),
    "09-18": (time(9, 0), time(18, 0)),
    "09-15": (time(9, 0), time(15, 0)),
    "15-21": (time(15, 0), time(21, 0)),
}

REQUEST_TYPES = {
    "missed_in": "Ирсэн цаг бүртгүүлээгүй",
    "missed_out": "Явсан цаг бүртгүүлээгүй",
    "overtime": "Илүү цаг",
    "break": "Завсарлага",
}

REQUEST_STATUS = {
    "pending": "Хүлээгдэж буй",
    "approved": "Зөвшөөрсөн",
    "declined": "Татгалзсан",
}

WEEKDAYS_MN = ["Да", "Мя", "Лх", "Пү", "Ба", "Бя", "Ня"]
MONTHS_MN = [
    "1-р сар", "2-р сар", "3-р сар", "4-р сар", "5-р сар", "6-р сар",
    "7-р сар", "8-р сар", "9-р сар", "10-р сар", "11-р сар", "12-р сар",
]
