"""StudyHUB / Campus design system adapted for the AIU grade forecast Streamlit app."""

from functools import lru_cache
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Primary indigo palette aligned with DB-DT tokens.css
ACCENT_PRIMARY = "#504bc2"
ACCENT_DARK_PRIMARY = "#aaa8ff"
ACCENT_SECONDARY = "#8b6544"
ACCENT_SUCCESS = "#17674e"

BRAND_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" class="campus-brand-mark" aria-hidden="true">
  <defs>
    <linearGradient id="aiu-ink" x2="0.85" y2="1">
      <stop stop-color="#4c4998"/>
      <stop offset="1" stop-color="#24264f"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#aiu-ink)"/>
  <path fill="#a4abef" d="m18 22.6 31 10.9-3 8.2L15 30.8z"/>
  <path fill="#fff" d="M48 12v8.5L15 31v-5.3a4.5 4.5 0 0 1 3.2-4.3z"/>
  <path fill="#eeeefe" d="M49 33v5.3a4.5 4.5 0 0 1-3.2 4.3L16 52v-8.5z"/>
</svg>
""".strip()


@lru_cache(maxsize=1)
def _font_face_css() -> str:
    return """
@font-face {
  font-family: 'InterVariable';
  src: url('./app/static/InterVariable.woff2') format('woff2');
  font-weight: 100 900;
  font-style: normal;
  font-display: swap;
}
"""


def _theme_tokens(dark: bool) -> str:
    if dark:
        return """
:root {
  color-scheme: dark;
  --bg: #131726;
  --white: #22283a;
  --surface: #22283a;
  --surface-alt: #272e44;
  --ink: #f0f2fa;
  --dark: #e4e8ff;
  --muted: #b0b8ce;
  --accent: #b4b3ff;
  --soft: #303455;
  --line: #384158;
  --line-strong: #4d5874;
  --control-border: #68748e;
  --focus: #b3b2ff;
  --amber: #f3cb87;
  --amber-bg: #443725;
  --blue: #b4d0ff;
  --blue-bg: #263753;
  --red: #ffb3c0;
  --red-bg: #4c2e3d;
  --success: #98debf;
  --success-bg: #203e37;
  --popup-bg: #22273c;
  --grid-filter: invert(1) hue-rotate(180deg) brightness(1.24) contrast(.88);
  --campus-ink: #f1f2fc;
  --campus-muted: #bbc0d9;
  --campus-accent: #c2c7ff;
  --campus-frost: rgb(29 33 53 / 85%);
  --campus-paper: rgb(34 39 60 / 96%);
  --campus-edge: rgb(210 219 255 / 20%);
  --campus-rule: #525b7b;
  --campus-hover: rgb(111 122 197 / 20%);
  --campus-selected: linear-gradient(112deg, #393f70, #454a80);
  --campus-curve: rgb(143 159 203 / 9%);
  --campus-wash:
    radial-gradient(ellipse at 95% 2%, #273956, transparent 47%),
    radial-gradient(ellipse at 20% 4%, #252642, transparent 45%),
    linear-gradient(140deg, #181d30, #121623 70%);
  --shadow-card: 0 6px 22px -12px rgb(0 0 0 / 46%);
  --campus-shadow: 0 14px 36px -18px rgb(3 6 23 / 64%);
  --active-surface: #353b54;
  --control-surface: #2b3249;
  --primary-fill: #aaa8ff;
  --primary-fill-hover: #c0beff;
  --on-primary: #191a38;
  --board-bg: linear-gradient(145deg, #272d58, #1a1f40 68%, #151932);
  --board-border: rgb(180 189 255 / 26%);
  --board-ink: #f4f5ff;
  --board-muted: #c2c8eb;
}
"""
    return """
:root {
  color-scheme: light;
  --bg: #eff1f8;
  --white: #ffffff;
  --surface: #ffffff;
  --surface-alt: #f5f6fa;
  --ink: #181c2c;
  --dark: #282e48;
  --muted: #586078;
  --accent: #4943ac;
  --soft: #ebebfb;
  --line: #dce0eb;
  --line-strong: #bfc6da;
  --control-border: #a9b1c7;
  --focus: #504aca;
  --amber: #825109;
  --amber-bg: #fff0d7;
  --blue: #305aa7;
  --blue-bg: #e6efff;
  --red: #a13245;
  --red-bg: #fbe9ec;
  --success: #17674e;
  --success-bg: #e2f4ed;
  --popup-bg: #fff;
  --campus-ink: #191c2d;
  --campus-muted: #595e75;
  --campus-accent: #4348bb;
  --campus-frost: rgb(247 249 255 / 72%);
  --campus-paper: rgb(253 253 255 / 93%);
  --campus-edge: rgb(255 255 255 / 94%);
  --campus-rule: #c8cde1;
  --campus-hover: rgb(216 221 251 / 52%);
  --campus-selected: linear-gradient(112deg, #e1e5fe, #cfd3fb);
  --campus-curve: rgb(255 255 255 / 46%);
  --campus-wash:
    radial-gradient(ellipse at 97% 0%, #c8d6f0 0%, transparent 46%),
    radial-gradient(ellipse at 24% 6%, #e2def2 0%, transparent 43%),
    linear-gradient(135deg, #eef0f8 7%, #f5f6fa 55%, #e5eaf5);
  --shadow-card: 0 4px 16px -9px rgb(43 57 99 / 20%);
  --campus-shadow: 0 12px 38px -24px rgb(38 48 110 / 38%);
  --active-surface: #e4e8f4;
  --control-surface: #eceff6;
  --primary-fill: #504bc2;
  --primary-fill-hover: #403aa8;
  --on-primary: #ffffff;
  --board-bg: linear-gradient(145deg, #32346d, #23254f 62%, #1a1c3f);
  --board-border: rgb(148 150 255 / 35%);
  --board-ink: #f6f7ff;
  --board-muted: #cdd1f6;
}
"""


@lru_cache(maxsize=2)
def build_theme_css(dark: bool = False) -> str:
    return f"""
<style>
{_font_face_css()}
{_theme_tokens(dark)}

:root {{
  --font-sans: 'InterVariable', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  --font-mono: ui-monospace, 'Cascadia Mono', Consolas, monospace;
  --radius-input: 12px;
  --radius-card: 22px;
  --radius-rail: 30px;
  --radius-pill: 999px;
  --tracking-display: -0.045em;
}}

html, body, [data-testid="stAppViewContainer"], .stApp {{
  font-family: var(--font-sans) !important;
  color: var(--campus-ink) !important;
  -webkit-font-smoothing: antialiased;
}}

[data-testid="stAppViewContainer"] {{
  background-color: var(--bg) !important;
  position: relative;
  isolation: isolate;
}}

[data-testid="stAppViewContainer"]::before {{
  content: '';
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background:
    radial-gradient(
      ellipse 76% 86% at 34% -50%,
      transparent 88.4%,
      var(--campus-curve) 88.6%,
      transparent 89.2%
    ),
    radial-gradient(
      ellipse 85% 80% at 104% 98%,
      transparent 81.6%,
      var(--campus-curve) 81.8%,
      transparent 82.2%
    ),
    var(--campus-wash);
}}

[data-testid="stAppViewContainer"] > .main,
[data-testid="stMain"] {{
  position: relative;
  z-index: 1;
}}

[data-testid="stHeader"] {{
  background: transparent !important;
  backdrop-filter: none !important;
}}

/* Floating frosted sidebar rail (DB-DT campus-shell.css) */
section[data-testid="stSidebar"] {{
  background: transparent !important;
  border-right: none !important;
}}

section[data-testid="stSidebar"] > div:first-child {{
  margin: 12px;
  width: calc(100% - 24px);
  box-sizing: border-box;
  height: calc(100dvh - 24px);
  border: 1px solid var(--campus-edge);
  border-radius: var(--radius-rail);
  background: var(--campus-frost) !important;
  box-shadow: var(--campus-shadow), inset 0 1px 0 var(--campus-edge);
  backdrop-filter: blur(22px) saturate(121%);
  -webkit-backdrop-filter: blur(22px) saturate(121%);
}}

section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button,
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarHeader"] button,
[data-testid="collapsedControl"] button,
[data-testid="stToolbar"] button {{
  color: var(--campus-ink) !important;
}}

section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button *,
[data-testid="stSidebarCollapseButton"] svg,
[data-testid="stSidebarHeader"] button svg,
[data-testid="collapsedControl"] svg,
[data-testid="stToolbar"] svg {{
  color: var(--campus-ink) !important;
  fill: currentColor !important;
}}

section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
  padding: 22px 14px 16px;
}}

@media (max-width: 768px) {{
  section[data-testid="stSidebar"] > div:first-child {{
    margin: 0;
    height: 100dvh;
    border-radius: 0 24px 24px 0;
  }}
}}

/* Sidebar Brand Header */
.campus-brand {{
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 2px 6px 18px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--campus-rule);
}}

.campus-brand-mark {{
  flex: 0 0 auto;
  width: 44px;
  height: 44px;
  display: block;
}}

.campus-brand-text {{
  min-width: 0;
}}

.campus-brand-title {{
  color: var(--campus-ink);
  font-size: 1.25rem;
  font-weight: 700;
  letter-spacing: -0.05em;
  line-height: 1.15;
}}

.campus-brand-sub {{
  color: var(--campus-muted);
  font-size: 0.74rem;
  font-weight: 500;
  margin-top: 2px;
}}

.sidebar-nav-label {{
  color: var(--campus-muted);
  font-size: 0.7rem;
  font-weight: 650;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  padding: 4px 10px 6px;
}}

/* Vertical Navigation inside Sidebar */
:is(.st-key-section_nav, .st-key-intl_nav) [role="radiogroup"] {{
  display: flex;
  flex-direction: column;
  gap: 5px;
}}

:is(.st-key-section_nav, .st-key-intl_nav) label {{
  width: 100%;
  min-height: 44px;
  margin: 0 !important;
  padding: 9px 14px !important;
  border-radius: 14px !important;
  border: 1px solid transparent !important;
  color: var(--campus-ink) !important;
  font-size: 0.9rem !important;
  font-weight: 530 !important;
  transition: background-color 140ms ease, color 140ms ease, box-shadow 140ms ease;
}}

:is(.st-key-section_nav, .st-key-intl_nav) label > div:first-child {{
  display: none !important;
}}

:is(.st-key-section_nav, .st-key-intl_nav) label:hover {{
  background: var(--campus-hover) !important;
}}

:is(.st-key-section_nav, .st-key-intl_nav) label:has(input:checked) {{
  background: var(--campus-selected) !important;
  color: var(--campus-accent) !important;
  font-weight: 650 !important;
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 26%);
}}

:is(.st-key-section_nav, .st-key-intl_nav) label p {{
  color: inherit !important;
  font-weight: inherit !important;
  font-size: 0.9rem !important;
}}

.sidebar-credit {{
  margin-top: 16px;
  padding: 12px 10px 2px;
  border-top: 1px solid var(--campus-rule);
  color: var(--campus-muted);
  font-size: 0.75rem;
  line-height: 1.48;
}}

.sidebar-credit strong {{
  color: var(--campus-ink);
  font-weight: 620;
}}

/* Main Container */
.block-container {{
  max-width: 1120px !important;
  padding: 2.8rem clamp(1.25rem, 2.8vw, 2.5rem) 3.5rem !important;
}}

h1, h2, h3, h4 {{
  font-family: var(--font-sans) !important;
  color: var(--campus-ink) !important;
}}

p, li, span, label, [data-testid="stMarkdownContainer"] {{
  color: var(--campus-ink);
}}

[data-testid="stCaptionContainer"], .stCaption {{
  color: var(--campus-muted) !important;
  font-size: 0.84rem !important;
}}

/* Page Heading (DB-DT .page-heading) */
.campus-page-heading {{
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 20px;
  padding-bottom: 18px;
  margin-bottom: 22px;
  border-bottom: 1px solid var(--campus-rule);
}}

.campus-eyebrow {{
  display: inline-block;
  color: var(--campus-accent);
  font-size: 0.74rem;
  font-weight: 680;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin-bottom: 6px;
}}

.campus-page-heading h1 {{
  margin: 0 !important;
  font-size: clamp(1.85rem, 3.2vw, 2.7rem) !important;
  font-weight: 660 !important;
  line-height: 1.09 !important;
  letter-spacing: var(--tracking-display) !important;
  color: var(--campus-ink) !important;
}}

.campus-page-heading p {{
  margin: 8px 0 0 !important;
  max-width: 64ch;
  color: var(--campus-muted) !important;
  font-size: 0.92rem !important;
  line-height: 1.5;
}}

/* Pills */
.campus-pill {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 13px;
  border-radius: var(--radius-pill);
  font-size: 0.78rem;
  font-weight: 600;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}}

.campus-pill.accent {{
  background: var(--soft);
  color: var(--accent);
}}

.campus-pill.success {{
  background: var(--success-bg);
  color: var(--success);
}}

.campus-pill.warning {{
  background: var(--amber-bg);
  color: var(--amber);
}}

.campus-pill.danger {{
  background: var(--red-bg);
  color: var(--red);
}}

.campus-pill.neutral {{
  background: var(--control-surface);
  color: var(--campus-muted);
}}

/* Glass Panels & KPI Metrics Grid (DB-DT statistics.module.css) */
.campus-panel {{
  border: 1px solid var(--campus-edge);
  border-radius: var(--radius-card);
  background: var(--campus-frost);
  padding: 20px 22px;
  box-shadow: var(--campus-shadow);
  margin-bottom: 16px;
}}

.campus-panel-head {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-bottom: 10px;
}}

.campus-panel-head h3 {{
  margin: 0 !important;
  font-size: 1.1rem !important;
  font-weight: 650 !important;
  letter-spacing: -0.025em;
  color: var(--campus-ink) !important;
}}

.campus-panel-sub {{
  color: var(--campus-muted);
  font-size: 0.84rem;
  line-height: 1.48;
  margin: 0;
}}

.campus-metrics {{
  display: grid;
  grid-template-columns: repeat(var(--cols, 4), minmax(0, 1fr));
  gap: 14px;
  margin: 0 0 18px;
}}

@media (max-width: 900px) {{
  .campus-metrics {{
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }}
}}

@media (max-width: 560px) {{
  .campus-metrics {{
    grid-template-columns: 1fr;
  }}
}}

.campus-metric {{
  display: flex;
  flex-direction: column;
  min-width: 0;
  border: 1px solid var(--campus-edge);
  border-radius: var(--radius-card);
  background: var(--campus-frost);
  padding: 18px 20px;
  box-shadow: var(--campus-shadow);
}}

.campus-metric-label {{
  color: var(--campus-ink);
  font-size: 0.85rem;
  font-weight: 600;
}}

.campus-metric-value {{
  margin: auto 0 4px;
  padding-top: 10px;
  color: var(--campus-ink);
  font-size: clamp(1.55rem, 2.7vw, 2.25rem);
  font-weight: 680;
  line-height: 1.08;
  letter-spacing: -0.045em;
  font-variant-numeric: tabular-nums;
}}

.campus-metric-value small {{
  font-size: 0.48em;
  font-weight: 560;
  color: var(--campus-muted);
  letter-spacing: 0;
}}

.campus-metric-note {{
  color: var(--campus-muted);
  font-size: 0.79rem;
  line-height: 1.38;
}}

/* Hero Forecast Card (DB-DT --color-board indigo panel) */
.forecast-hero {{
  border: 1px solid var(--board-border);
  border-radius: var(--radius-card);
  background: var(--board-bg);
  color: var(--board-ink);
  padding: 24px 26px;
  box-shadow: var(--campus-shadow);
  margin: 4px 0 12px;
}}

.forecast-hero.tone-warning {{
  background: linear-gradient(145deg, #4b3818, #2f2310);
  border-color: rgb(243 203 135 / 35%);
}}

.forecast-hero.tone-danger {{
  background: linear-gradient(145deg, #572433, #361722);
  border-color: rgb(255 179 192 / 35%);
}}

.forecast-hero-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}}

.forecast-hero-label {{
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--board-ink);
}}

.forecast-hero-badge {{
  padding: 4px 10px;
  border-radius: 999px;
  background: rgb(255 255 255 / 14%);
  color: var(--board-ink);
  font-size: 0.75rem;
  font-weight: 600;
}}

.forecast-hero-value {{
  font-size: clamp(2.4rem, 5vw, 4rem);
  font-weight: 690;
  line-height: 1.08;
  margin: 12px 0 10px;
  color: var(--board-ink);
  letter-spacing: -0.045em;
  font-variant-numeric: tabular-nums;
}}

.forecast-hero-value small {{
  font-size: 0.32em;
  font-weight: 540;
  color: var(--board-muted);
  letter-spacing: 0;
}}

.forecast-hero-note {{
  font-size: 0.92rem;
  line-height: 1.48;
  color: var(--board-muted);
}}

/* StudyHUB Band Progress Bars (statistics.module.css) */
.campus-bands {{
  display: grid;
  gap: 10px;
  margin-top: 12px;
}}

.campus-band-row {{
  display: grid;
  grid-template-columns: 64px 1fr minmax(56px, auto);
  align-items: center;
  gap: 12px;
  font-size: 0.84rem;
  font-variant-numeric: tabular-nums;
}}

.campus-band-label {{
  color: var(--campus-ink);
  font-weight: 580;
}}

.campus-band-track {{
  height: 8px;
  background: var(--campus-rule);
  border-radius: 8px;
  overflow: hidden;
}}

.campus-band-fill {{
  display: block;
  height: 100%;
  border-radius: 8px;
  background: var(--primary-fill);
}}

.campus-band-val {{
  text-align: right;
  color: var(--campus-ink);
  font-weight: 640;
}}

/* Formula Cards & KaTeX Styling */
.formula-card-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}}

.formula-card-title {{
  font-size: 0.98rem;
  font-weight: 650;
  color: var(--campus-ink);
  letter-spacing: -0.02em;
}}

.formula-card-desc {{
  color: var(--campus-muted);
  font-size: 0.83rem;
  line-height: 1.45;
  margin-bottom: 8px;
}}

.formula-vars {{
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}}

.formula-var {{
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--control-surface);
  color: var(--campus-muted);
  font-size: 0.77rem;
  line-height: 1.3;
}}

.formula-var code {{
  color: var(--campus-accent);
  font-family: var(--font-mono);
  font-weight: 620;
  background: transparent;
}}

[data-testid="stLatex"] {{
  padding: 12px 14px;
  border-radius: 16px;
  background: var(--campus-paper);
  border: 1px solid var(--line);
  margin: 6px 0 10px;
  overflow-x: auto;
  overflow-y: hidden;
  color: var(--campus-ink) !important;
}}

[data-testid="stLatex"] .katex {{
  color: var(--campus-ink) !important;
  font-size: 0.96rem;
}}

[data-testid="stLatex"] .katex-display {{
  margin: 0.25em 0 !important;
  overflow-x: auto;
  overflow-y: hidden;
}}

/* Segmented Radio Pills (Horizontal radios in main area) */
[data-testid="stMain"] [role="radiogroup"] {{
  display: inline-flex !important;
  flex-wrap: wrap;
  width: fit-content;
  max-width: 100%;
  padding: 4px !important;
  gap: 3px !important;
  border: 1px solid var(--campus-edge);
  border-radius: 14px;
  background: var(--control-surface);
  box-shadow: 0 1px 3px rgb(30 45 80 / 7%);
}}

[data-testid="stMain"] [role="radiogroup"] label {{
  margin: 0 !important;
  padding: 7px 14px !important;
  border-radius: 10px !important;
  border: 0 !important;
  background: transparent !important;
  color: var(--campus-muted) !important;
  font-weight: 560 !important;
  transition: background-color 120ms ease, color 120ms ease, box-shadow 120ms ease;
}}

[data-testid="stMain"] [role="radiogroup"] label > div:first-child {{
  display: none !important;
}}

[data-testid="stMain"] [role="radiogroup"] label:hover {{
  background: var(--campus-hover) !important;
  color: var(--campus-ink) !important;
}}

[data-testid="stMain"] [role="radiogroup"] label:has(input:checked) {{
  background: var(--campus-paper) !important;
  color: var(--campus-accent) !important;
  font-weight: 640 !important;
  box-shadow: 0 1px 4px rgb(22 28 48 / 14%);
}}

[data-testid="stMain"] [role="radiogroup"] label p {{
  color: inherit !important;
  font-weight: inherit !important;
  font-size: 0.87rem !important;
}}

/* Inputs, Selectboxes, NumberInputs */
[data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stTextInput"] [data-baseweb="input"],
[data-baseweb="select"] > div {{
  border-radius: var(--radius-input) !important;
  border-color: var(--control-border) !important;
  background-color: var(--campus-paper) !important;
  color: var(--campus-ink) !important;
}}

[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input {{
  background-color: transparent !important;
  color: var(--campus-ink) !important;
}}

[data-testid="stNumberInput"] input::placeholder,
[data-testid="stTextInput"] input::placeholder {{
  color: var(--campus-muted) !important;
  opacity: 0.9 !important;
  -webkit-text-fill-color: var(--campus-muted) !important;
}}

[data-testid="stNumberInput"] button[data-testid^="stNumberInputStep"] {{
  background-color: var(--control-surface) !important;
  color: var(--campus-ink) !important;
  border-color: var(--line) !important;
}}

[data-testid="stNumberInput"] button:disabled {{
  opacity:0.5;
}}

[data-testid="stNumberInput"] button svg {{
  color: var(--campus-ink) !important;
}}

/* Buttons (Pill style) */
[data-testid="stButton"] button,
[data-testid="stDownloadButton"] button {{
  border-radius: var(--radius-pill) !important;
  min-height: 42px !important;
  font-weight: 580 !important;
  padding: 0 18px !important;
  white-space: nowrap !important;
  border: 1px solid var(--line) !important;
  background: var(--campus-paper) !important;
  color: var(--campus-ink) !important;
  box-shadow: 0 1px 2px rgb(27 39 80 / 6%);
  transition: border-color 130ms ease, background-color 130ms ease, box-shadow 130ms ease;
}}

[data-testid="stButton"] button:hover,
[data-testid="stDownloadButton"] button:hover {{
  border-color: var(--line-strong) !important;
  box-shadow: var(--shadow-card);
}}

[data-testid="stButton"] button[kind="primary"],
[data-testid="stDownloadButton"] button[kind="primary"] {{
  background: var(--primary-fill) !important;
  color: var(--on-primary) !important;
  border-color: transparent !important;
}}

[data-testid="stButton"] button[kind="primary"]:hover,
[data-testid="stDownloadButton"] button[kind="primary"]:hover {{
  background: var(--primary-fill-hover) !important;
}}

[data-testid="stButton"] button[kind="primary"] *,
[data-testid="stDownloadButton"] button[kind="primary"] * {{
  color: var(--on-primary) !important;
}}

[data-testid="stButton"] button[kind="primary"] svg,
[data-testid="stDownloadButton"] button[kind="primary"] svg {{
  fill: currentColor !important;
}}

/* StudyHUB Tables (DB-DT statistics.module.css / campus.css) */
.campus-table-wrap {{
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--campus-paper);
  margin: 8px 0 12px;
}}

.campus-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
  font-variant-numeric: tabular-nums;
}}

.campus-table th {{
  background: var(--surface-alt);
  color: var(--campus-muted);
  font-size: 0.78rem;
  font-weight: 620;
  text-align: left;
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  white-space: nowrap;
}}

.campus-table td {{
  color: var(--campus-ink);
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  line-height: 1.4;
}}

.campus-table tbody tr:last-child td {{
  border-bottom: 0;
}}

.campus-table tbody tr:hover td {{
  background: var(--surface-alt);
}}

.campus-table th.num,
.campus-table td.num {{
  text-align: right;
}}

.campus-table tr.is-winner td:first-child {{
  color: var(--campus-accent);
  font-weight: 650;
}}

/* File Uploader Dropzone */
[data-testid="stFileUploaderDropzone"] {{
  border: 1.5px dashed var(--campus-rule) !important;
  border-radius: var(--radius-card) !important;
  background: var(--campus-paper) !important;
  padding: 1.3rem !important;
  color: var(--campus-ink) !important;
}}

[data-testid="stFileUploaderDropzone"] small,
[data-testid="stFileUploaderDropzone"] span {{
  color: var(--campus-muted) !important;
}}

[data-testid="stFileUploaderDropzone"]:hover {{
  border-color: var(--campus-accent) !important;
}}

/* Dropdown Popovers & Checkboxes / Toggles */
[data-baseweb="popover"],
[data-baseweb="menu"],
[role="listbox"] {{
  background-color: var(--campus-paper) !important;
  color: var(--campus-ink) !important;
  border-color: var(--line) !important;
}}

[role="option"] {{
  background-color: transparent !important;
  color: var(--campus-ink) !important;
}}

[role="option"]:hover,
[role="option"][aria-selected="true"] {{
  background-color: var(--campus-hover) !important;
  color: var(--campus-accent) !important;
}}

[data-testid="stCheckbox"] label,
[data-testid="stToggle"] label {{
  color: var(--campus-ink) !important;
}}

[data-testid="stAlert"] {{
  border-radius: 16px !important;
}}

/* Expanders & Containers with border=True */
[data-testid="stExpander"] {{
  border: 1px solid var(--campus-edge) !important;
  border-radius: var(--radius-card) !important;
  background: var(--campus-frost) !important;
  box-shadow: var(--shadow-card);
  overflow: hidden;
}}

[data-testid="stExpander"] summary {{
  color: var(--campus-ink) !important;
  font-weight: 600 !important;
}}

[data-testid="stVerticalBlockBorderWrapper"] {{
  border-radius: var(--radius-card) !important;
  border-color: var(--campus-edge) !important;
  background: var(--campus-frost) !important;
  box-shadow: var(--campus-shadow);
}}

/* Metrics & DataFrames */
[data-testid="stMetric"] {{
  border: 1px solid var(--campus-edge);
  border-radius: var(--radius-card);
  background: var(--campus-frost);
  padding: 14px 18px;
  box-shadow: var(--shadow-card);
}}

[data-testid="stMetricValue"] {{
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.04em;
  color: var(--campus-ink) !important;
}}

[data-testid="stDataFrame"] {{
  border-radius: 16px !important;
  overflow: hidden;
  border: 1px solid var(--line);
}}

/* Vega-Lite transparent canvas */
[data-testid="stVegaLiteChart"] {{
  background: transparent !important;
}}

/* Links */
[data-testid="stMain"] a {{
  color: var(--campus-accent);
  font-weight: 560;
}}
{(ROOT / 'assets' / 'campus.css').read_text(encoding='utf-8')}
</style>
""".strip()


def brand_header_html(subtitle="Прогноз успеваемости") -> str:
    return f"""
<div class="campus-brand">
  {BRAND_SVG}
  <div class="campus-brand-text">
    <div class="campus-brand-title">AIU Forecast</div>
    <div class="campus-brand-sub">{escape(subtitle)}</div>
  </div>
</div>
""".strip()


def page_heading_html(eyebrow: str, title: str, subtitle: str, badge: str = "", tone: str = "accent") -> str:
    badge_html = (
        f'<span class="campus-pill {escape(tone)}">{escape(badge)}</span>' if badge else ""
    )
    return f"""
<header class="campus-page-heading">
  <div>
    <span class="campus-eyebrow">{escape(eyebrow)}</span>
    <h1>{escape(title)}</h1>
    <p>{escape(subtitle)}</p>
  </div>
  {badge_html}
</header>
""".strip()


def kpi_grid_html(items: list[dict[str, str]]) -> str:
    cols = max(1, min(len(items), 4))
    cards = []
    for item in items:
        unit = f" <small>{escape(item['unit'])}</small>" if item.get("unit") else ""
        note = f'<div class="campus-metric-note">{escape(item["note"])}</div>' if item.get("note") else ""
        cards.append(
            f"""
<article class="campus-metric">
  <div class="campus-metric-label">{escape(item["label"])}</div>
  <div class="campus-metric-value">{escape(item["value"])}{unit}</div>
  {note}
</article>
""".strip()
        )
    return f'<section class="campus-metrics" style="--cols:{cols}">{"".join(cards)}</section>'


def forecast_hero_card_html(
    label: str,
    value: str,
    note: str,
    unit: str = "",
    badge: str = "",
    tone: str = "default",
) -> str:
    tone_cls = f" tone-{escape(tone)}" if tone in ("warning", "danger") else ""
    unit_html = f" <small>{escape(unit)}</small>" if unit else ""
    badge_html = f'<span class="forecast-hero-badge">{escape(badge)}</span>' if badge else ""
    return f"""
<section class="forecast-hero{tone_cls}" aria-label="{escape(label)}">
  <div class="forecast-hero-top">
    <div class="forecast-hero-label">{escape(label)}</div>
    {badge_html}
  </div>
  <div class="forecast-hero-value">{escape(value)}{unit_html}</div>
  <div class="forecast-hero-note">{escape(note)}</div>
</section>
""".strip()


def panel_header_html(title: str, subtitle: str = "", badge: str = "", tone: str = "accent") -> str:
    badge_html = f'<span class="campus-pill {escape(tone)}">{escape(badge)}</span>' if badge else ""
    sub_html = f'<p class="campus-panel-sub">{escape(subtitle)}</p>' if subtitle else ""
    return f"""
<div class="campus-panel-head">
  <h3>{escape(title)}</h3>
  {badge_html}
</div>
{sub_html}
""".strip()


def band_bars_html(rows: list[dict[str, object]], max_value: float | None = None) -> str:
    if not rows:
        return ""
    peak = max_value or max(float(r["value"]) for r in rows) or 1.0
    items = []
    for row in rows:
        pct = max(4.0, min(100.0, (float(row["value"]) / peak) * 100.0))
        items.append(
            f"""
<div class="campus-band-row">
  <span class="campus-band-label">{escape(str(row["label"]))}</span>
  <div class="campus-band-track"><i class="campus-band-fill" style="width:{pct:.1f}%"></i></div>
  <span class="campus-band-val">{escape(str(row["display"]))}</span>
</div>
""".strip()
        )
    return f'<div class="campus-bands">{"".join(items)}</div>'


def formula_header_html(title: str, tag: str, description: str, variables: list[tuple[str, str]] | None = None) -> str:
    var_html = ""
    if variables:
        chips = "".join(
            f'<span class="formula-var"><code>{escape(sym)}</code> — {escape(desc)}</span>'
            for sym, desc in variables
        )
        var_html = f'<div class="formula-vars">{chips}</div>'
    return f"""
<div class="formula-card-head">
  <div class="formula-card-title">{escape(title)}</div>
  <span class="campus-pill accent">{escape(tag)}</span>
</div>
<div class="formula-card-desc">{escape(description)}</div>
{var_html}
""".strip()


def campus_table_html(
    headers: list[str],
    rows: list[list[str]],
    numeric_cols: set[int] | None = None,
    highlight_row: int | None = None,
) -> str:
    numeric = numeric_cols or set()
    ths = "".join(
        f'<th class="{"num" if idx in numeric else ""}">{escape(h)}</th>'
        for idx, h in enumerate(headers)
    )
    trs = []
    for r_idx, row in enumerate(rows):
        cls = ' class="is-winner"' if highlight_row is not None and r_idx == highlight_row else ""
        tds = "".join(
            f'<td class="{"num" if idx in numeric else ""}">{escape(cell)}</td>'
            for idx, cell in enumerate(row)
        )
        trs.append(f"<tr{cls}>{tds}</tr>")
    return f'<div class="campus-table-wrap"><table class="campus-table"><thead><tr>{ths}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
