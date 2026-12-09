"""Look & feel: global CSS, animated hero header, stat cards, status pills.

Everything visual lives here so the pages stay readable. Streamlit has no
official styling API, so this injects CSS that targets Streamlit's
data-testid attributes, plus small HTML/JS components for the live clock and
count-up numbers.
"""
from __future__ import annotations

import html
import json

import streamlit as st
import streamlit.components.v1 as components

# Palette: pharmacy teal + fresh mint, with warm accents for warnings.
TEAL = "#0f766e"
TEAL_2 = "#14b8a6"
MINT = "#5eead4"
INK = "#0f172a"
AMBER = "#f59e0b"
ROSE = "#e11d48"
SKY = "#0284c7"

FONT_IMPORT = (
    "@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800"
    "&family=Unbounded:wght@600;700&display=swap');"
)

GLOBAL_CSS = f"""
<style>
{FONT_IMPORT}

:root {{
  --teal: {TEAL}; --teal2: {TEAL_2}; --mint: {MINT}; --ink: {INK};
  --amber: {AMBER}; --rose: {ROSE}; --sky: {SKY};
  --radius: 18px;
  --shadow: 0 10px 30px -12px rgba(15, 118, 110, .35);
}}

html, body, [class*="css"], .stApp, button, input, textarea, select {{
  font-family: 'Manrope', system-ui, sans-serif !important;
}}
h1, h2, h3, h4 {{ font-family: 'Unbounded', 'Manrope', sans-serif !important; letter-spacing: -.01em; }}

/* Soft moving background */
.stApp {{
  background:
    radial-gradient(1200px 600px at 110% -10%, rgba(94,234,212,.18), transparent 60%),
    radial-gradient(900px 500px at -10% 110%, rgba(2,132,199,.10), transparent 60%),
    #f8fafc;
}}
#MainMenu, footer, [data-testid="stDecoration"] {{ visibility: hidden; height: 0; }}
[data-testid="stHeader"] {{ background: transparent; }}

/* Entrance animation for every block, slightly staggered */
@keyframes fadeUp {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: none; }} }}
[data-testid="stMainBlockContainer"] [data-testid="stElementContainer"],
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlockBorderWrapper"] {{
  animation: fadeUp .5s cubic-bezier(.2,.7,.2,1) both;
}}
[data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]:nth-child(2) {{ animation-delay: .04s; }}
[data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]:nth-child(3) {{ animation-delay: .08s; }}
[data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]:nth-child(4) {{ animation-delay: .12s; }}
[data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]:nth-child(5) {{ animation-delay: .16s; }}
[data-testid="stMainBlockContainer"] [data-testid="stElementContainer"]:nth-child(n+6) {{ animation-delay: .2s; }}

/* Buttons */
.stButton button, .stFormSubmitButton button, .stDownloadButton button {{
  min-height: 3rem; font-size: 1.02rem; font-weight: 700; border-radius: 14px !important;
  transition: transform .15s ease, box-shadow .2s ease, filter .2s ease;
}}
.stButton button:hover, .stFormSubmitButton button:hover, .stDownloadButton button:hover {{
  transform: translateY(-2px); box-shadow: var(--shadow);
}}
.stButton button:active, .stFormSubmitButton button:active {{ transform: scale(.97); }}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: linear-gradient(135deg, var(--teal) 0%, var(--teal2) 100%) !important;
  border: none !important; color: #fff !important;
}}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{ filter: brightness(1.08); }}

/* Big glowing clock-in button (wrapped in .st-key-clockbtn via key) */
@keyframes ring {{
  0%   {{ box-shadow: 0 0 0 0 rgba(20,184,166,.55); }}
  70%  {{ box-shadow: 0 0 0 18px rgba(20,184,166,0); }}
  100% {{ box-shadow: 0 0 0 0 rgba(20,184,166,0); }}
}}
.st-key-clockin button, .st-key-clockout button {{
  min-height: 4.4rem !important; font-size: 1.35rem !important; border-radius: 22px !important;
}}
.st-key-clockin button:not(:disabled) {{ animation: ring 2s infinite; }}
.st-key-clockout button:not(:disabled) {{
  background: linear-gradient(135deg, #0f172a 0%, #334155 100%) !important;
}}
.stButton button:disabled {{ opacity: .45; animation: none !important; }}

/* Cards */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{
  border-radius: var(--radius) !important;
}}
[data-testid="stForm"], div[data-testid="stVerticalBlockBorderWrapper"][style*="border"] {{
  background: rgba(255,255,255,.85); backdrop-filter: blur(6px);
  border: 1px solid rgba(15,118,110,.12) !important; border-radius: var(--radius) !important;
  box-shadow: 0 6px 24px -14px rgba(15,23,42,.25);
  transition: transform .2s ease, box-shadow .2s ease;
}}
[data-testid="stMetric"] {{
  background: #fff; border-radius: var(--radius); padding: 14px 16px;
  border: 1px solid rgba(15,118,110,.12); box-shadow: 0 6px 20px -14px rgba(15,23,42,.3);
}}
[data-testid="stMetricValue"] {{ font-size: 1.25rem; font-weight: 800; }}

/* Alerts */
[data-testid="stAlert"] {{ border-radius: 14px; animation: fadeUp .45s both; }}

/* Inputs */
.stTextInput input, .stNumberInput input, .stTextArea textarea, [data-baseweb="select"] > div {{
  border-radius: 12px !important;
}}
.stTextInput input:focus, .stTextArea textarea:focus {{
  box-shadow: 0 0 0 3px rgba(20,184,166,.25) !important;
}}

/* Tables */
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {{
  border-radius: 14px; overflow: hidden; box-shadow: 0 6px 20px -16px rgba(15,23,42,.35);
}}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
.stTabs [data-baseweb="tab"] {{ border-radius: 12px 12px 0 0; font-weight: 700; }}

/* Sidebar */
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #042f2e 0%, #0f766e 100%);
}}
[data-testid="stSidebar"] * {{ color: #ecfeff !important; }}
[data-testid="stSidebarNav"] a {{ border-radius: 12px; transition: background .2s ease, transform .2s ease; }}
[data-testid="stSidebarNav"] a:hover {{ background: rgba(255,255,255,.12); transform: translateX(3px); }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: rgba(255,255,255,.2); }}
[data-testid="stSidebar"] .stButton button {{
  background: rgba(255,255,255,.12) !important; border: 1px solid rgba(255,255,255,.25) !important;
}}

/* Pills used in custom HTML */
.it-pill {{ display:inline-flex; align-items:center; gap:6px; padding:4px 12px; border-radius:999px;
  font-weight:700; font-size:.85rem; }}
.it-dot {{ width:8px; height:8px; border-radius:50%; background: currentColor; animation: blink 1.6s infinite; }}
@keyframes blink {{ 50% {{ opacity: .25; }} }}

.it-section {{ display:flex; align-items:center; gap:10px; margin: 18px 0 6px; font-weight:800;
  font-family:'Unbounded',sans-serif; font-size:1.02rem; color: var(--ink); }}
.it-section::after {{ content:""; flex:1; height:2px; border-radius:2px;
  background: linear-gradient(90deg, rgba(20,184,166,.5), transparent); }}

.it-shift {{ display:flex; align-items:center; gap:12px; padding:10px 14px; margin:6px 0;
  background:#fff; border-radius:14px; border:1px solid rgba(15,118,110,.12);
  animation: fadeUp .5s both; transition: transform .2s ease; }}
.it-shift:hover {{ transform: translateX(4px); }}
.it-day {{ width:46px; display:flex; flex-direction:column; align-items:center; text-align:center; font-weight:800; color: var(--teal); line-height:1.05; }}
.it-day small {{ display:block; font-weight:600; color:#64748b; font-size:.72rem; }}

/* Readable even if the browser/OS is in dark mode: keep main-area text dark and inputs light */
[data-testid="stMain"] {{ color: var(--ink); }}
[data-testid="stMain"] p, [data-testid="stMain"] li, [data-testid="stMain"] label,
[data-testid="stMain"] span, [data-testid="stMain"] small,
[data-testid="stMain"] [data-testid="stWidgetLabel"] *, [data-testid="stMain"] [data-testid="stMarkdownContainer"] * {{
  color: var(--ink);
}}
[data-testid="stMain"] [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stCaptionContainer"] * {{
  color: #64748b !important;
}}
[data-testid="stMain"] [data-baseweb="input"], [data-testid="stMain"] [data-baseweb="base-input"],
[data-testid="stMain"] [data-baseweb="textarea"], [data-testid="stMain"] [data-baseweb="select"] > div {{
  background-color: #fff !important; border-color: #cbd5e1 !important;
}}
[data-testid="stMain"] [data-baseweb="input"] div, [data-testid="stMain"] [data-baseweb="textarea"] div,
[data-testid="stMain"] [data-baseweb="select"] div, [data-testid="stMain"] input, [data-testid="stMain"] textarea {{
  background-color: #fff !important;
}}
[data-testid="stMain"] input, [data-testid="stMain"] textarea {{
  color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important;
}}
[data-testid="stMain"] input::placeholder, [data-testid="stMain"] textarea::placeholder {{
  color: #94a3b8 !important; -webkit-text-fill-color: #94a3b8 !important;
}}
[data-testid="stMain"] [data-baseweb="select"] * {{ color: var(--ink); }}
[data-testid="stMain"] [data-testid="stNumberInput"] button {{ background: #f1f5f9 !important; color: var(--ink) !important; }}
[data-testid="stMain"] .stButton button:not([data-testid="stBaseButton-primary"]),
[data-testid="stMain"] .stDownloadButton button:not([data-testid="stBaseButton-primary"]) {{
  background: #fff !important; border-color: #cbd5e1 !important;
}}
[data-testid="stMain"] [data-testid="stBaseButton-primary"] *, [data-testid="stMain"] [data-testid="stBaseButton-primaryFormSubmit"] *,
[data-testid="stMain"] .st-key-clockout button * {{ color: #fff !important; }}
[data-testid="stForm"] {{ background: #fff !important; }}
[data-testid="stHeader"] * {{ color: var(--ink); }}

/* Teal instead of Streamlit's default red, even without .streamlit/config.toml */
button[data-variant="segmented_control"][data-selected="true"], [data-testid="stBaseButton-segmented_controlActive"] {{
  background: rgba(20,184,166,.14) !important; border-color: var(--teal) !important; color: var(--teal) !important;
}}
button[data-variant="segmented_control"][data-selected="true"] * {{ color: var(--teal) !important; }}
.stTabs [aria-selected="true"] {{ color: var(--teal) !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: var(--teal) !important; }}
[data-baseweb="checkbox"] [aria-checked="true"] {{ background-color: var(--teal) !important; border-color: var(--teal) !important; }}
[data-testid="stToggle"] [aria-checked="true"] > div, label[data-baseweb="checkbox"] input:checked + div {{ background-color: var(--teal) !important; }}
.stTextInput [data-baseweb="input"]:focus-within, .stNumberInput [data-baseweb="input"]:focus-within,
.stTextArea [data-baseweb="textarea"]:focus-within, [data-baseweb="select"] > div:focus-within {{ border-color: var(--teal) !important; }}

/* Invisible GPS helper component: keep it running but take no space */
[data-testid="stElementContainer"]:has(iframe[title*="streamlit_js_eval"]) {{
  position: absolute !important; width: 1px !important; height: 0 !important; overflow: hidden; margin: 0 !important;
}}

/* Location row: keep the small refresh button beside the message on phones */
.st-key-georow [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: .6rem; }}
.st-key-georow [data-testid="stColumn"] {{ min-width: 0 !important; }}
.st-key-georow [data-testid="stColumn"]:last-child {{ flex: 0 0 3.4rem !important; width: 3.4rem !important; }}
.st-key-georow [data-testid="stAlert"] {{ margin: 0; }}

/* Button labels live in a <p>; size them too */
.st-key-clockin button p, .st-key-clockout button p {{ font-size: 1.35rem !important; font-weight: 800 !important; }}
.stButton button p, .stFormSubmitButton button p {{ font-weight: 700; }}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
}}
</style>
"""


# ----------------------------------------------------------------------- icons
# Line icons (Lucide, MIT licence) drawn as inline SVG so they work everywhere:
# in the main page, inside the hero/stat-card iframes, and offline.
ICONS = {
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "timer": '<line x1="10" x2="14" y1="2" y2="2"/><line x1="12" x2="15" y1="14" y2="11"/><circle cx="12" cy="14" r="8"/>',
    "pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'
             '<path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "user-x": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="m17 8 5 5M22 8l-5 5"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
    "alarm": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2 2M5 3 2 6M22 6l-3-3"/>',
    "inbox": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
            '<path d="M14 2v4a2 2 0 0 0 2 2h4M16 13H8M16 17H8M10 9H8"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M18 17V9M13 17V5M8 17v-3"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "login": '<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/>'
             '<line x1="15" x2="3" y1="12" y2="12"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5M12 7v5l4 2"/>',
    "coffee": '<path d="M17 8h1a4 4 0 1 1 0 8h-1"/><path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/>'
              '<path d="M6 2v2M10 2v2M14 2v2"/>',
    "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    "cross": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6M9 9l6 6"/>',
}


def svg(name: str, size: int = 20, color: str = "currentColor", stroke: float = 2) -> str:
    """Inline SVG icon by name (see ICONS)."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round" '
            f'style="flex:none;vertical-align:middle">{ICONS[name]}</svg>')


def inject_css() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def section(title: str, icon: str | None = None) -> None:
    ic = f"<span style='color:{TEAL};display:inline-flex'>{svg(icon, 20)}</span>" if icon else ""
    st.markdown(f"<div class='it-section'>{ic}{html.escape(title)}</div>", unsafe_allow_html=True)


STATUS_COLORS = {
    "on_time": ("#047857", "#d1fae5"),
    "late": ("#b45309", "#fef3c7"),
    "absent": ("#be123c", "#ffe4e6"),
    "upcoming": ("#0369a1", "#e0f2fe"),
    "off": ("#6d28d9", "#ede9fe"),
    "no_shift": ("#475569", "#f1f5f9"),
}


def pill(text: str, status: str) -> str:
    fg, bg = STATUS_COLORS.get(status, STATUS_COLORS["no_shift"])
    return (f"<span class='it-pill' style='color:{fg};background:{bg}'>"
            f"<span class='it-dot'></span>{html.escape(text)}</span>")


_HERO_TEMPLATE = """
<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@500;700;800&family=Unbounded:wght@600;700&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; }
  html { background: transparent; }
  body { font-family: Manrope, system-ui, sans-serif; background: transparent; padding: 4px 6px 26px; }
  .hero {
    position: relative; overflow: hidden; border-radius: 24px; padding: 22px 24px; color: #fff;
    background: linear-gradient(120deg, #042f2e, #0f766e, #14b8a6, #0ea5e9, #0f766e);
    background-size: 300% 300%; animation: flow 14s ease infinite, rise .6s cubic-bezier(.2,.7,.2,1) both;
    box-shadow: 0 14px 24px -16px rgba(15,118,110,.75);
  }
  @keyframes flow { 0%,100% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } }
  @keyframes rise { from { opacity: 0; transform: translateY(16px) scale(.98); } to { opacity: 1; transform: none; } }
  .blob { position: absolute; border-radius: 50%; filter: blur(2px); opacity: .25; background: #fff; }
  .b1 { width: 160px; height: 160px; right: -40px; top: -50px; animation: float 7s ease-in-out infinite; }
  .b2 { width: 90px; height: 90px; right: 110px; bottom: -40px; animation: float 9s ease-in-out infinite reverse; }
  @keyframes float { 50% { transform: translate(-12px, 14px) scale(1.08); } }
  .top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; position: relative; }
  .kicker { font-size: .8rem; letter-spacing: .14em; text-transform: uppercase; opacity: .8; font-weight: 700; }
  h1 { font-family: Unbounded, sans-serif; font-size: 1.45rem; margin-top: 4px; line-height: 1.2; }
  .sub { opacity: .85; margin-top: 4px; font-weight: 500; }
  .clock { text-align: right; font-family: Unbounded, sans-serif; }
  .time { font-size: 2.1rem; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1; }
  .sec { font-size: 1rem; opacity: .7; }
  .colon { animation: tick 1s steps(1) infinite; }
  @keyframes tick { 50% { opacity: .2; } }
  .date { font-family: Manrope, system-ui, sans-serif; font-size: .85rem; opacity: .85; margin-top: 6px; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; position: relative; }
  .chip { display: inline-flex; align-items: center; gap: 7px; padding: 6px 13px; border-radius: 999px;
          background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.28);
          backdrop-filter: blur(6px); font-weight: 700; font-size: .88rem;
          animation: rise .6s both; }
  .chip:nth-child(2) { animation-delay: .1s; } .chip:nth-child(3) { animation-delay: .2s; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--c, #a7f3d0);
         box-shadow: 0 0 0 0 var(--c, #a7f3d0); animation: pulse 1.8s infinite; }
  @keyframes pulse { 0% { box-shadow: 0 0 0 0 var(--c); } 70% { box-shadow: 0 0 0 8px transparent; } 100% { box-shadow: 0 0 0 0 transparent; } }
  @media (max-width: 480px) { h1 { font-size: 1.15rem; } .time { font-size: 1.6rem; } .hero { padding: 18px; }
    .chip { font-size: .8rem; padding: 5px 10px; } .chips { gap: 6px; margin-top: 12px; } }
  @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }
</style></head><body>
<div class="hero">
  <div class="blob b1"></div><div class="blob b2"></div>
  <div class="top">
    <div>
      <div class="kicker">__KICKER__</div>
      <h1>__TITLE__</h1>
      <div class="sub">__SUB__</div>
    </div>
    <div class="clock">
      <div class="time"><span id="hh">--</span><span class="colon">:</span><span id="mm">--</span><span class="sec" id="ss"></span></div>
      <div class="date" id="date"></div>
    </div>
  </div>
  <div class="chips">__CHIPS__</div>
</div>
<script>
  const days = ["Ням","Даваа","Мягмар","Лхагва","Пүрэв","Баасан","Бямба"];
  function pad(n){ return String(n).padStart(2,"0"); }
  function tick(){
    const d = new Date(new Date().toLocaleString("en-US", { timeZone: "Asia/Ulaanbaatar" }));
    document.getElementById("hh").textContent = pad(d.getHours());
    document.getElementById("mm").textContent = pad(d.getMinutes());
    document.getElementById("ss").textContent = " " + pad(d.getSeconds());
    document.getElementById("date").textContent =
      d.getFullYear() + "." + pad(d.getMonth()+1) + "." + pad(d.getDate()) + " · " + days[d.getDay()];
  }
  tick(); setInterval(tick, 1000);
</script>
</body></html>
"""


def hero(kicker: str, title: str, sub: str = "", chips: list[tuple] | None = None, height: int = 205,
         icon: str | None = None) -> None:
    """Animated gradient banner with a live Ulaanbaatar clock.

    chips: list of (text, color) or (text, color, icon_name) shown as glassy badges.
    """
    parts = []
    for chip in chips or []:
        t, c = chip[0], chip[1]
        lead = svg(chip[2], 15, "#fff") if len(chip) > 2 and chip[2] else "<span class='dot'></span>"
        parts.append(f"<span class='chip' style='--c:{c}'>{lead}{html.escape(t)}</span>")
    chip_html = "".join(parts)
    title_html = html.escape(title)
    if icon:
        title_html = f"<span style='display:inline-flex;gap:10px;align-items:center'>{svg(icon, 24, '#fff', 2.4)}{title_html}</span>"
    doc = (_HERO_TEMPLATE.replace("__KICKER__", html.escape(kicker))
           .replace("__TITLE__", title_html)
           .replace("__SUB__", html.escape(sub))
           .replace("__CHIPS__", chip_html))
    components.html(doc, height=height)


_STATS_TEMPLATE = """
<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=Unbounded:wght@700&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; }
  html { background: transparent; }
  body { font-family: Manrope, system-ui, sans-serif; background: transparent; padding: 2px 4px 14px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; }
  .card { position: relative; overflow: hidden; background: #fff; border-radius: 18px; padding: 16px 16px 14px;
          border: 1px solid rgba(15,118,110,.12); box-shadow: 0 10px 26px -18px rgba(15,23,42,.45);
          animation: pop .55s cubic-bezier(.2,.8,.2,1.2) both; transition: transform .2s ease; }
  .card:hover { transform: translateY(-3px); }
  .card::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 5px; background: var(--c); }
  .card::after { content: ""; position: absolute; width: 90px; height: 90px; right: -30px; top: -30px;
                 border-radius: 50%; background: var(--c); opacity: .08; }
  @keyframes pop { from { opacity: 0; transform: translateY(14px) scale(.95); } to { opacity: 1; transform: none; } }
  .icon { width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center;
          background: color-mix(in srgb, var(--c) 12%, white); }
  .num { font-family: Unbounded, sans-serif; font-size: 2rem; font-weight: 700; color: #0f172a; margin-top: 6px;
         font-variant-numeric: tabular-nums; }
  .label { color: #64748b; font-weight: 700; font-size: .85rem; margin-top: 2px; }
  @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }
</style></head><body>
<div class="grid" id="g"></div>
<script>
  const data = __DATA__;
  const g = document.getElementById("g");
  data.forEach((d, i) => {
    const el = document.createElement("div");
    el.className = "card"; el.style.setProperty("--c", d.color); el.style.animationDelay = (i * 0.08) + "s";
    el.innerHTML = `<div class="icon">${d.icon}</div><div class="num" data-v="${d.value}">0</div><div class="label"></div>`;
    el.querySelector(".label").textContent = d.label;
    g.appendChild(el);
  });
  document.querySelectorAll(".num").forEach((n, i) => {
    const target = Number(n.dataset.v); const t0 = performance.now() + i * 80; const dur = 900;
    function step(t) {
      const p = Math.min(1, Math.max(0, (t - t0) / dur));
      const e = 1 - Math.pow(1 - p, 3);
      n.textContent = Math.round(target * e);
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });
</script>
</body></html>
"""


def stat_cards(items: list[dict], height: int = 158) -> None:
    """items: [{'icon','label','value','color'}] — animated count-up cards."""
    safe = [{"icon": svg(i["icon"], 22, i.get("color", TEAL), 2.2), "label": str(i["label"]),
             "value": int(i["value"]), "color": i.get("color", TEAL)} for i in items]
    components.html(_STATS_TEMPLATE.replace("__DATA__", json.dumps(safe, ensure_ascii=False)), height=height)


def celebrate(kind: str | tuple[str, str]) -> None:
    """Queue a celebration for the next rerun (after st.rerun())."""
    st.session_state["_celebrate"] = kind


def run_celebration() -> None:
    kind = st.session_state.pop("_celebrate", None)
    if kind == "in":
        st.balloons()
        st.toast("Ирсэн цаг бүртгэгдлээ. Сайхан ажиллаарай!", icon=":material/login:")
    elif kind == "out":
        st.toast("Явсан цаг бүртгэгдлээ. Баярлалаа, сайхан амраарай!", icon=":material/logout:")
    elif isinstance(kind, tuple):
        st.toast(kind[0], icon=kind[1])
    elif kind:
        st.toast(kind, icon=":material/check_circle:")


def page_title(icon: str, title: str, caption: str = "") -> None:
    """icon is a name from ICONS."""
    """Gradient page heading used on every inner page."""
    cap = f"<div style='color:#64748b;font-weight:600;margin-top:2px'>{html.escape(caption)}</div>" if caption else ""
    st.markdown(
        f"""<div style="animation:fadeUp .5s both;margin:4px 0 14px">
        <div style="display:flex;align-items:center;gap:12px">
          <div style="width:46px;height:46px;border-radius:14px;display:grid;place-items:center;font-size:1.4rem;
               background:linear-gradient(135deg,{TEAL},{TEAL_2});box-shadow:0 10px 22px -10px {TEAL}">{svg(icon, 22, "#fff", 2.2)}</div>
          <div style="font-family:Unbounded,sans-serif;font-weight:700;font-size:1.45rem;line-height:1.15;
               background:linear-gradient(90deg,{INK},{TEAL});-webkit-background-clip:text;background-clip:text;
               color:transparent">{html.escape(title)}</div>
        </div>{cap}</div>""",
        unsafe_allow_html=True,
    )
