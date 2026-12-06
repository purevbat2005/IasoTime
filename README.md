# ⏱️ IasoTime (Streamlit)

Employee time registration for **Palomo · Zuunnast Pharmacy**, built by Iaso-Tech.
Python + Streamlit + Supabase. Mongolian UI. Works on phones in the browser.

## What it does

**Employees (phone)**
- Clock in / clock out with GPS: only allowed inside a branch's radius
- Start and end breaks
- Send requests for a missed clock-in/out, overtime or a break
- See this week's shifts on the home screen and the month under *My schedule*
- Change their own password

**Admin / HR**
- **Today:** who's working, who's late (5 min grace), who hasn't come, pending requests, filter by branch
- **Approvals:** approve or decline requests. Approving a missed clock-in/out fixes the time record automatically.
- **Monthly schedule:** a spreadsheet-style grid. Type `09-21`, `08-17`, `9:30-18`, or a code: `АМ` day off, `ЭА` vacation, `ӨВ` sick, `БА` holiday, `ЧӨ` leave. A bulk-fill option covers many people and days at once.
- **Employees (Palomo profiles):** name, register number, phone, position, branch, hire date, address and emergency contact; create logins and reset passwords
- **Branches:** click the map to pin a branch and set its clock-in radius
- **Reports / Excel:** monthly summary, daily detail, requests and profiles in one `.xlsx`, plus manual fixes to time records

## 1. Supabase

1. Create a project at [supabase.com](https://supabase.com) (region: Singapore is closest).
2. **SQL Editor → New query** → paste `supabase/schema.sql` → **Run**.
3. **Authentication → Sign In / Providers:** make sure **Email** is enabled. Accounts are created by the app already confirmed, so no e-mails are sent.
4. **Project Settings → API:** copy the Project URL, the `anon` key and the `service_role` key.

> The `service_role` key only lives in Streamlit secrets on the server. It never reaches the phone. All tables have RLS on with no policies, so the public anon key can't read anything.

## 2. Run locally

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # fill in the 3 values
streamlit run app.py
```

The first time it opens, the app asks you to create the HR admin account.

## 3. Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
2. **Create app** → choose repo `iasotime-streamlit`, branch `main`, main file `app.py`.
3. **Advanced settings → Secrets:** paste:
   ```toml
   SUPABASE_URL = "https://xxxx.supabase.co"
   SUPABASE_ANON_KEY = "eyJ..."
   SUPABASE_SERVICE_KEY = "eyJ..."
   ```
4. Deploy, then open the app and create the HR admin.
5. Optional custom address: in app settings, pick a subdomain such as `iasotime.streamlit.app`.

**On staff phones:** open the link → Share/⋮ → **Add to Home Screen**. When the browser asks for location, staff must choose **Allow**.

## Notes / limits

- **Login:** staff sign in with their phone number (or e-mail) and a password that HR sets.
- **GPS:** allowed distance = branch radius + phone GPS accuracy, with accuracy capped at 50 m. Fixes older than 2 minutes are refused. Clock-in works at any active branch, so cover shifts at another branch are fine.
- **Time zone:** Asia/Ulaanbaatar.
- **No push notifications.** Streamlit can't send them. Upcoming shifts show on the home screen instead. Real reminders would need an extra service (e.g. a Telegram bot).
- **Sleep:** free Streamlit Cloud apps sleep after a few days without visitors. Daily use keeps it awake.
- **Session:** refreshing the page logs the user out (a Streamlit limitation).

## Tests

```bash
pip install pytest
python -m pytest -q
```

## Structure

```
app.py                  entry point + navigation
iasotime/config.py      constants, Mongolian labels, shift codes
iasotime/logic.py       GPS, lateness, hours, monthly report (pure, tested)
iasotime/db.py          all Supabase calls
iasotime/auth.py        login / first-admin setup
iasotime/views/         employee.py, admin.py pages
supabase/schema.sql     database schema
tests/                  unit tests + page smoke tests with a fake DB
```
