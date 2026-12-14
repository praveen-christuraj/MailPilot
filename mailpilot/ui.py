"""Shared MailPilot Streamlit presentation helpers and accessible design tokens."""
from __future__ import annotations

import html
import re
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = PROJECT_ROOT / "assets"
APP_ICON = ASSET_DIR / "mailpilot-icon.png"
HERO_IMAGE = ASSET_DIR / "mailpilot-hero.png"
WORKFLOW_IMAGE = ASSET_DIR / "mailpilot-workflow.png"


THEME_CSS = r"""
<style>
:root {
  --mp-ink: #17223f;
  --mp-muted: #68748d;
  --mp-line: #e4e8f0;
  --mp-canvas: #f4f6fb;
  --mp-paper: #ffffff;
  --mp-indigo: #5364d6;
  --mp-indigo-dark: #3443a8;
  --mp-aqua: #20a9a5;
  --mp-shadow: 0 10px 28px rgba(37, 52, 91, .075);
}

html, body, [data-testid="stAppViewContainer"] {
  background: var(--mp-canvas) !important;
  color: var(--mp-ink);
}
[data-testid="stHeader"] {
  background: rgba(244, 246, 251, .90) !important;
  backdrop-filter: blur(16px) saturate(1.35);
  -webkit-backdrop-filter: blur(16px) saturate(1.35);
  border-bottom: 1px solid rgba(225, 230, 241, .65);
}
[data-testid="stToolbar"] { right: 1.2rem; }
main .block-container {
  max-width: 1480px;
  padding: 2.05rem 2.25rem 4rem;
}
section[data-testid="stSidebar"] {
  background: #fff;
  border-right: 1px solid var(--mp-line);
}
section[data-testid="stSidebar"] > div {
  background: #fff;
}
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
  padding: 1rem .85rem 1.5rem;
}
section[data-testid="stSidebar"] hr { border-color: var(--mp-line); margin: .9rem 0; }
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
  color: var(--mp-muted);
}

/* Navigation is a control surface: solid selected state, soft lens-like hover. */
div[data-testid="stSidebarNav"] { padding-top: .65rem; }
div[data-testid="stSidebarNav"] ul { gap: .16rem; }
div[data-testid="stSidebarNav"] a {
  border-radius: 13px;
  color: #4c5872;
  padding: .57rem .7rem;
  transition: background-color .18s ease, box-shadow .18s ease, transform .18s ease;
}
div[data-testid="stSidebarNav"] a:hover {
  background: rgba(238, 241, 250, .86);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.95), 0 3px 9px rgba(29, 45, 88, .07);
}
div[data-testid="stSidebarNav"] a[aria-current="page"] {
  background: #edf0ff;
  color: #3749b3;
  font-weight: 700;
  box-shadow: inset 0 0 0 1px rgba(83,100,214,.10);
}

/* Liquid-glass treatment is intentionally reserved for interactive controls. */
div.stButton > button,
div[data-testid="stDownloadButton"] > button,
div[data-testid="stPageLink"] a,
a[data-testid="stPageLink"] {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  text-decoration: none;
  padding: .58rem 1rem;
  min-height: 2.55rem;
  border-radius: 999px;
  border: 1px solid rgba(255,255,255,.96);
  color: #273556;
  background: linear-gradient(180deg, rgba(255,255,255,.97), rgba(246,248,254,.91));
  backdrop-filter: blur(16px) saturate(1.45);
  -webkit-backdrop-filter: blur(16px) saturate(1.45);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.98), inset 0 -1px 0 rgba(78,95,147,.09), 0 5px 13px rgba(43,58,97,.075);
  transition: transform .16s ease, box-shadow .16s ease, border-color .16s ease;
}
div.stButton > button:hover,
div[data-testid="stDownloadButton"] > button:hover,
div[data-testid="stPageLink"] a:hover,
a[data-testid="stPageLink"]:hover {
  border-color: rgba(83,100,214,.28);
  box-shadow: inset 0 1px 0 rgba(255,255,255,1), 0 8px 18px rgba(43,58,97,.12);
  transform: translateY(-1px);
}
div.stButton > button:active { transform: translateY(0) scale(.985); }
div.stButton > button[kind="primary"] {
  color: #fff !important;
  border-color: rgba(255,255,255,.42);
  background: linear-gradient(135deg, #596be0 0%, #3949b7 100%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.27), inset 0 -1px 0 rgba(8,20,79,.12), 0 7px 18px rgba(59,75,183,.25);
}
div.stButton > button[kind="primary"]:hover {
  color: #fff !important;
  background: linear-gradient(135deg, #6577eb 0%, #3e50c3 100%);
}
div.stButton > button:disabled { opacity: .50; transform: none; }

.stTextInput input, .stTextArea textarea, .stNumberInput input,
.stDateInput input, .stTimeInput input {
  border-radius: 15px !important;
  color: var(--mp-ink) !important;
  background: rgba(255,255,255,.98) !important;
  border: 1px solid rgba(218,224,237,.95) !important;
  box-shadow: inset 0 1px 2px rgba(34,49,86,.035), 0 4px 12px rgba(34,49,86,.035);
}
.stTextArea textarea { line-height: 1.62; }
div[data-baseweb="select"] > div {
  border-radius: 999px !important;
  background: rgba(255,255,255,.95) !important;
  border-color: rgba(218,224,237,.98) !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.98), 0 4px 11px rgba(34,49,86,.045);
}
div[data-testid="stSlider"] [data-baseweb="slider"] { padding-top: .25rem; }
[data-testid="stCheckbox"] label, [data-testid="stRadio"] label { color: var(--mp-ink); }
button[role="tab"] {
  border-radius: 999px !important;
  padding: .48rem .9rem !important;
  margin-right: .35rem;
  background: rgba(255,255,255,.84) !important;
  border: 1px solid rgba(226,231,241,.95) !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.95), 0 3px 9px rgba(35,49,86,.045);
}
button[role="tab"][aria-selected="true"] {
  color: #3548b2 !important;
  background: #edf0ff !important;
  border-color: rgba(83,100,214,.18) !important;
}
[data-testid="stAlert"] { border-radius: 15px; border: 1px solid rgba(221,227,239,.95); }
div[data-testid="stMetric"] { background: #fff; border: 1px solid var(--mp-line); border-radius: 16px; padding: .82rem 1rem; box-shadow: 0 4px 14px rgba(38,52,90,.035); }
div[data-testid="stMetricLabel"] { color: var(--mp-muted); }
div[data-testid="stMetricValue"] { color: var(--mp-ink); }
[data-testid="stExpander"] {
  border: 1px solid var(--mp-line);
  border-radius: 16px;
  background: #fff;
  overflow: hidden;
}
[data-testid="stDataFrame"], [data-testid="stTable"] { border-radius: 15px; overflow: hidden; }

/* Opaque, high-contrast content surfaces; no glass cards. */
.mp-page-heading { margin: .15rem 0 1.45rem; }
.mp-kicker {
  display: inline-flex; align-items: center; gap: .43rem;
  color: #4657c1; background: #e9edff; border: 1px solid #e0e5ff;
  border-radius: 999px; padding: .28rem .67rem; font-size: .73rem;
  font-weight: 800; letter-spacing: .095em; text-transform: uppercase;
}
.mp-page-heading h1 { color: var(--mp-ink); font-size: clamp(2rem, 3vw, 2.65rem); letter-spacing: -.045em; line-height: 1.08; margin: .62rem 0 .52rem; }
.mp-page-heading p { color: var(--mp-muted); font-size: 1.02rem; line-height: 1.6; max-width: 830px; margin: 0; }
.mp-hero {
  background: linear-gradient(128deg, #172448 0%, #263d79 58%, #344b9a 100%);
  color: #fff; border-radius: 25px; padding: clamp(1.45rem, 3vw, 2.45rem);
  min-height: 280px; box-shadow: 0 18px 38px rgba(27,42,91,.17);
  position: relative; overflow: hidden;
}
.mp-hero:after {
  content: ""; width: 310px; height: 310px; position: absolute; right: -120px; top: -170px;
  border-radius: 50%; background: radial-gradient(circle, rgba(93,206,204,.19) 0%, rgba(93,206,204,0) 71%);
  pointer-events: none;
}
.mp-hero-kicker { color: #b9c8ff; text-transform: uppercase; font-size: .72rem; font-weight: 800; letter-spacing: .13em; }
.mp-hero h1 { font-size: clamp(2rem, 3.5vw, 3.2rem); line-height: 1.02; letter-spacing: -.055em; color: #fff; margin: .7rem 0 .85rem; max-width: 660px; }
.mp-hero p { color: #d5def7; font-size: 1.02rem; line-height: 1.65; max-width: 620px; margin: 0; }
.mp-hero .mp-hero-quiet { margin-top: 1.15rem; color: #eff3ff; font-size: .83rem; font-weight: 650; }
.mp-metric, .mp-feature, .mp-step-card, .mp-status-card, .mp-mail-card {
  background: var(--mp-paper); border: 1px solid var(--mp-line); border-radius: 18px;
  box-shadow: 0 5px 16px rgba(38,52,90,.045);
}
.mp-metric { padding: 1.03rem 1.13rem; min-height: 106px; }
.mp-metric-label { color: var(--mp-muted); font-size: .81rem; font-weight: 700; }
.mp-metric-value { color: var(--mp-ink); font-size: 1.9rem; font-weight: 800; letter-spacing: -.045em; margin-top: .25rem; line-height: 1.15; }
.mp-metric-note { color: #8a94a8; font-size: .76rem; margin-top: .3rem; }
.mp-feature { padding: 1.15rem 1.2rem; height: 100%; }
.mp-feature-icon { width: 2.15rem; height: 2.15rem; display: grid; place-items: center; border-radius: 11px; background: #edf0ff; color: #4659c6; font-size: 1.05rem; margin-bottom: .8rem; }
.mp-feature h3 { font-size: 1.02rem; color: var(--mp-ink); margin: 0 0 .45rem; letter-spacing: -.015em; }
.mp-feature p { color: var(--mp-muted); font-size: .88rem; line-height: 1.55; margin: 0; }
.mp-callout { background: #eef2ff; color: #35446d; border: 1px solid #e2e8ff; border-left: 4px solid #6576db; border-radius: 13px; padding: .85rem 1rem; line-height: 1.55; }
.mp-callout.mp-callout-aqua { background: #eaf8f7; color: #235a5b; border-color: #d7efed; border-left-color: #27aaa5; }
.mp-callout.mp-callout-warm { background: #fff6e8; color: #6c4b1a; border-color: #f6e8ce; border-left-color: #e3a43b; }
.mp-callout code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .92em; background: rgba(48,65,112,.08); border-radius: 5px; padding: .08rem .28rem; }
.mp-pill { display: inline-flex; align-items: center; gap: .35rem; border-radius: 999px; padding: .23rem .62rem; font-size: .76rem; font-weight: 750; border: 1px solid transparent; white-space: nowrap; }
.mp-pill-green { color: #157249; background: #e7f7ee; border-color: #d4f0e0; }
.mp-pill-blue { color: #3548b2; background: #edf0ff; border-color: #e0e5ff; }
.mp-pill-amber { color: #865914; background: #fff5df; border-color: #f4e4bd; }
.mp-pill-gray { color: #65718a; background: #f0f2f6; border-color: #e6e9ef; }
.mp-pill-red { color: #a53c45; background: #fff0f1; border-color: #f5dfe1; }
.mp-section-title { color: var(--mp-ink); font-size: 1.18rem; letter-spacing: -.025em; font-weight: 780; margin: .35rem 0 .25rem; }
.mp-section-copy { color: var(--mp-muted); font-size: .89rem; margin: 0 0 .85rem; }
.mp-step-card { padding: 1rem 1.05rem; min-height: 138px; }
.mp-step-number { width: 1.85rem; height: 1.85rem; border-radius: 50%; display: inline-grid; place-items: center; background: #edf0ff; color: #4154be; font-size: .82rem; font-weight: 800; }
.mp-step-card h3 { color: var(--mp-ink); font-size: .98rem; margin: .6rem 0 .35rem; }
.mp-step-card p { color: var(--mp-muted); font-size: .83rem; line-height: 1.48; margin: 0; }
.mp-mail-card { padding: .86rem .9rem; margin: .45rem 0; }
.mp-mail-card-selected { border-color: #bcc5fb; box-shadow: 0 0 0 2px rgba(83,100,214,.11), 0 7px 18px rgba(43,58,97,.06); }
.mp-mail-sender { color: #43506b; font-size: .78rem; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mp-mail-subject { color: var(--mp-ink); font-size: .91rem; font-weight: 760; margin-top: .28rem; overflow-wrap: anywhere; }
.mp-mail-snippet { color: var(--mp-muted); font-size: .79rem; margin-top: .3rem; line-height: 1.45; }
.mp-mail-meta { color: #8993a6; font-size: .72rem; text-align: right; }
.mp-message-body { color: #26324c; background: #fff; border: 1px solid var(--mp-line); border-radius: 14px; padding: 1rem 1.1rem; margin: .6rem 0 .8rem; white-space: pre-wrap; overflow-wrap: anywhere; font-size: .91rem; line-height: 1.68; max-height: 620px; overflow-y: auto; }
.mp-muted { color: var(--mp-muted); }
.mp-privacy-strip { background: #fff; border: 1px solid var(--mp-line); border-radius: 16px; padding: .9rem 1rem; color: #46536e; }
.mp-privacy-strip b { color: var(--mp-ink); }
.mp-divider { height: 1px; background: var(--mp-line); margin: 1.25rem 0; }

:focus-visible { outline: 3px solid rgba(83,100,214,.58) !important; outline-offset: 2px !important; }
@media (max-width: 800px) {
  main .block-container { padding: 1.35rem 1rem 3rem; }
  .mp-hero { min-height: 0; }
  .mp-page-heading p { font-size: .94rem; }
}
@media (prefers-reduced-transparency: reduce) {
  [data-testid="stHeader"], div.stButton > button, div[data-testid="stDownloadButton"] > button,
  div[data-testid="stPageLink"] a, a[data-testid="stPageLink"], button[role="tab"],
  .stTextInput input, .stTextArea textarea, .stNumberInput input, div[data-baseweb="select"] > div {
    backdrop-filter: none !important; -webkit-backdrop-filter: none !important;
    background: #fff !important;
  }
  div.stButton > button[kind="primary"] { background: #3949b7 !important; }
}
@media (prefers-reduced-motion: reduce) {
  *, *:before, *:after { transition-duration: .01ms !important; animation-duration: .01ms !important; scroll-behavior: auto !important; }
}
</style>
"""


def install_theme() -> None:
    """Apply the shared theme once per Streamlit rerun."""
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def escape(value: object) -> str:
    """HTML-escape dynamic values before placing them in custom UI markup."""
    return html.escape(str(value if value is not None else ""), quote=True)


def page_header(kicker: str, title: str, description: str, icon: str = "") -> None:
    icon_html = f'<span aria-hidden="true">{escape(icon)}</span> ' if icon else ""
    st.markdown(
        f'<div class="mp-page-heading"><div class="mp-kicker">{icon_html}{escape(kicker)}</div>'
        f'<h1>{escape(title)}</h1><p>{escape(description)}</p></div>',
        unsafe_allow_html=True,
    )


def metric_tile(label: str, value: object, note: str = "") -> None:
    st.markdown(
        '<div class="mp-metric">'
        f'<div class="mp-metric-label">{escape(label)}</div>'
        f'<div class="mp-metric-value">{escape(value)}</div>'
        f'<div class="mp-metric-note">{escape(note)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def status_pill(label: str, tone: str = "gray") -> str:
    safe_tone = tone if tone in {"green", "blue", "amber", "gray", "red"} else "gray"
    return f'<span class="mp-pill mp-pill-{safe_tone}">{escape(label)}</span>'


def _inline_code(text: str) -> str:
    parts = re.split(r"(`[^`]+`)", str(text))
    return "".join(
        f'<code>{escape(part[1:-1])}</code>' if part.startswith("`") and part.endswith("`") else escape(part)
        for part in parts
    )


def callout(text: str, tone: str = "blue") -> None:
    safe_tone = tone if tone in {"blue", "aqua", "warm"} else "blue"
    st.markdown(f'<div class="mp-callout mp-callout-{safe_tone}">{_inline_code(text)}</div>', unsafe_allow_html=True)


def format_bytes(value: int | float | None) -> str:
    amount = max(0, int(value or 0))
    if amount < 1024:
        return f"{amount} B"
    if amount < 1024**2:
        return f"{amount / 1024:.1f} KB"
    if amount < 1024**3:
        return f"{amount / (1024**2):.1f} MB"
    return f"{amount / (1024**3):.2f} GB"
