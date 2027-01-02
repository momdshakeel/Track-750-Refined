"""Look & feel for the NSE 500 scanner: fonts, global CSS, hero, KPI cards and
sortable, responsive HTML tables that follow Streamlit's light/dark theme."""
import json
import hashlib
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

_TABLE_COMPONENT = components.declare_component(
    "marketpulse_result_table", path=str(Path(__file__).with_name("table_component"))
)

# ---------------------------------------------------------------- fonts
FONTS = {
    "Inter": "Inter",
    "Poppins": "Poppins",
    "DM Sans": "DM Sans",
    "Manrope": "Manrope",
    "IBM Plex Sans": "IBM Plex Sans",
    "Space Grotesk": "Space Grotesk",
    "Source Sans 3": "Source Sans 3",
    "System default": None,
}
_FALLBACK = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"


def font_url(name: str) -> str:
    fam = FONTS.get(name)
    if not fam:
        return ""
    return (f"https://fonts.googleapis.com/css2?family={fam.replace(' ', '+')}"
            f":wght@400;500;600;700&display=swap")


def font_family(name: str) -> str:
    fam = FONTS.get(name)
    return f"'{fam}', {_FALLBACK}" if fam else _FALLBACK


# ---------------------------------------------------------------- page CSS
# Two complete in-app palettes. The selected one is written into the stylesheet on
# every rerun, so the theme toggle needs no JavaScript and works in embedded charts/
# tables too (they read the computed .stApp background and text colour).
_THEMES = {
    "light": dict(
        BG="#f4f7fc", SURFACE="#ffffff", SURFACE2="#eef3fa", TEXT="#101c30",
        MUTED="#60728d", LINE="#d9e3f0", ACCENT="#0284c7", ACCENT2="#7c3aed",
        GOOD="#059669", BAD="#e11d48", SHADOW="rgba(16,28,48,.09)",
        GLOW="rgba(2,132,199,.11)", HEROA="#e2f4ff", HEROB="#efe9ff"),
    "dark": dict(
        BG="#0a1120", SURFACE="#111c2e", SURFACE2="#18273e", TEXT="#e8f0ff",
        MUTED="#96a9c6", LINE="#2a3d5c", ACCENT="#22d3ee", ACCENT2="#a78bfa",
        GOOD="#34d399", BAD="#fb7185", SHADOW="rgba(0,0,0,.38)",
        GLOW="rgba(34,211,238,.13)", HEROA="#102b40", HEROB="#251d46"),
}

_PAGE_CSS = """
<style>
__IMPORT__
:root{
 --ui-font:__FAMILY__;
 --mp-bg:__BG__;--mp-surface:__SURFACE__;--mp-surface2:__SURFACE2__;
 --mp-text:__TEXT__;--mp-muted:__MUTED__;--mp-line:__LINE__;
 --mp-accent:__ACCENT__;--mp-accent2:__ACCENT2__;
 --mp-good:__GOOD__;--mp-bad:__BAD__;--mp-shadow:__SHADOW__;
 --mp-glow:__GLOW__;--mp-hero-a:__HEROA__;--mp-hero-b:__HEROB__;
 --accent:var(--mp-accent);--accent2:var(--mp-accent2);
 --line:var(--mp-line);--soft:var(--mp-surface2);
 --brand:var(--mp-accent);--muted:var(--mp-muted);
 color-scheme:__SCHEME__;
}
.stApp,[data-testid="stAppViewContainer"],header[data-testid="stHeader"]{
 background:var(--mp-bg)!important;color:var(--mp-text)!important}
section[data-testid="stSidebar"]{background:var(--mp-surface)!important;color:var(--mp-text)!important;
 border-right:1px solid var(--mp-line)!important}
.stApp p,.stApp label,.stApp li,.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp td,.stApp th,
[data-testid="stMarkdownContainer"],.stText,.stCaption,[data-testid="stCaptionContainer"],
[data-testid="stWidgetLabel"] p{color:var(--mp-text)}
/* Readable captions / info notes under charts and tables, in both themes */
.stCaption,[data-testid="stCaptionContainer"],.stCaption p,[data-testid="stCaptionContainer"] p{
 color:var(--mp-text)!important;font-weight:600!important;font-size:.82rem!important;line-height:1.45!important;opacity:1!important}
div[data-testid="stAlert"] p,div[data-testid="stAlert"] [data-testid="stMarkdownContainer"]{
 color:var(--mp-text)!important;font-weight:600!important;opacity:1!important}
.stApp div,.stApp p,.stApp label,.stApp li,.stApp h1,.stApp h2,.stApp h3,.stApp h4,
.stApp input,.stApp textarea,.stApp button,.stApp a,.stApp td,.stApp th{font-family:var(--ui-font)!important}
div[data-baseweb="select"]>div,.stTextInput input,.stNumberInput input,.stTextArea textarea{
 background:var(--mp-surface)!important;color:var(--mp-text)!important;
 border:1px solid var(--mp-line)!important;border-radius:11px!important}
.stButton>button,.stDownloadButton>button{background:var(--mp-surface)!important;color:var(--mp-text)!important;
 border:1px solid var(--mp-line)!important}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--mp-accent)!important;color:var(--mp-accent)!important}
.stButton>button[kind="primary"]{background:linear-gradient(120deg,var(--mp-accent),var(--mp-accent2))!important;
 color:#fff!important;border:0!important}
.stDivider{border-color:var(--mp-line)!important}
.st-key-theme-toggle button{padding:.1rem .5rem!important;min-height:32px!important;font-size:.85rem!important}
.block-container{width:100%;padding:3.75rem clamp(.8rem,2.2vw,2rem) 3rem!important;max-width:1600px}
header[data-testid="stHeader"]{background:transparent}
footer{visibility:hidden}
[data-testid="stAppDeployButton"],.stAppDeployButton{display:none!important}
div[data-testid="stElementContainer"]:has(> div > style),.element-container:has(> style){display:none}

/* hero */
.hero{position:relative;overflow:hidden;display:flex;justify-content:space-between;align-items:center;gap:10px;
flex-wrap:wrap;margin:1px 0 11px;padding:16px 18px;border:1px solid var(--mp-line);border-radius:18px;
background:linear-gradient(115deg,var(--mp-hero-a) 0%,var(--mp-surface) 58%,var(--mp-hero-b) 100%);
box-shadow:0 10px 28px var(--mp-shadow)}
.hero:after{content:"";position:absolute;right:-40px;top:-70px;width:240px;height:240px;border-radius:50%;
background:radial-gradient(circle,var(--mp-glow),transparent 68%);pointer-events:none}
.eyebrow{font-size:.62rem;letter-spacing:.18em;text-transform:uppercase;color:var(--mp-accent);font-weight:800}
.title{font-size:clamp(1.5rem,2.4vw,2.05rem);font-weight:800;line-height:1.08;margin:.2rem 0 .3rem;
background:linear-gradient(90deg,var(--mp-accent),var(--mp-accent2));-webkit-background-clip:text;
background-clip:text;color:transparent!important;-webkit-text-fill-color:transparent;letter-spacing:-.035em}
.sub{color:var(--mp-muted);font-size:.8rem;max-width:1000px;line-height:1.35}
.chips{display:flex;gap:7px;flex-wrap:wrap;justify-content:flex-start;position:relative;z-index:1}
.chip{border:1px solid var(--mp-line);background:var(--mp-surface);border-radius:999px;padding:4px 10px;
font-size:.68rem;white-space:nowrap;color:var(--mp-muted);box-shadow:0 2px 8px var(--mp-shadow)}
.chip b{color:var(--mp-text);font-weight:700}

/* KPI cards */
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;margin:0}
.kpi{position:relative;overflow:hidden;border:1px solid var(--mp-line);border-radius:15px;padding:12px 13px 11px 15px;
min-width:0;background:linear-gradient(155deg,var(--mp-surface),var(--mp-surface2));
box-shadow:0 5px 16px var(--mp-shadow);transition:transform .18s ease,box-shadow .18s ease}
.kpi:hover{transform:translateY(-2px);box-shadow:0 12px 24px var(--mp-shadow)}
.kpi:before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;
background:linear-gradient(180deg,var(--mp-accent),var(--mp-accent2))}
.kpi .ic{position:absolute;right:9px;top:9px;width:27px;height:27px;border-radius:9px;background:var(--mp-glow);
display:grid;place-items:center;font-size:.92rem;line-height:1}
.kpi .l{font-size:.63rem;letter-spacing:.07em;text-transform:uppercase;color:var(--mp-muted);font-weight:750;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:28px}
.kpi .v{font-size:1.5rem;font-weight:750;line-height:1.1;margin-top:5px;color:var(--mp-text);letter-spacing:-.02em}
.kpi .s{font-size:.66rem;color:var(--mp-muted);margin-top:3px;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}

/* tabs as pills (works with old and new Streamlit tab markup) */
[role="tablist"]{gap:8px!important;overflow-x:auto;border-bottom:none!important;box-shadow:none!important;
padding:3px 2px 11px;scrollbar-width:thin;scroll-snap-type:x proximity}
@media (min-width:900px){[role="tablist"]{flex-wrap:wrap!important;overflow:visible!important}}
[role="tablist"] [role="tab"]{border-radius:12px!important;padding:8px 17px!important;height:auto!important;
white-space:nowrap;flex-shrink:0;scroll-snap-align:start;background:var(--mp-surface2)!important;
border:1px solid var(--mp-line)!important;cursor:pointer}
[role="tablist"] [role="tab"] p{font-size:.88rem;font-weight:650;margin:0}
[role="tablist"] [role="tab"][aria-selected="true"]{
 background:linear-gradient(120deg,var(--mp-accent),var(--mp-accent2))!important;border-color:transparent!important;
 box-shadow:0 6px 16px var(--mp-shadow)}
[role="tablist"] [role="tab"][aria-selected="true"] p{color:#fff!important}
.react-aria-SelectionIndicator,[data-baseweb="tab-highlight"],[data-baseweb="tab-border"]{display:none!important}

/* sidebar + widgets */
section[data-testid="stSidebar"]{border-right:1px solid var(--line)}
section[data-testid="stSidebar"] h2,section[data-testid="stSidebar"] h3{font-size:1rem;letter-spacing:-.01em}
.stButton>button,.stDownloadButton>button{border-radius:10px;border:1px solid var(--line);font-weight:600}
.stDownloadButton>button{background:var(--soft)}
div[data-baseweb="select"]>div,.stTextInput input{border-radius:10px!important}
.meters{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:6px 0 18px}
.meter{border:1px solid var(--line);background:var(--soft);border-radius:14px;padding:12px 15px 11px}
.meter .mh{display:flex;justify-content:space-between;align-items:baseline;font-size:.8rem;font-weight:600}
.meter .mh b{font-size:1.25rem;letter-spacing:-.01em}
.meter .mt{height:8px;border-radius:99px;background:var(--line);margin-top:8px;overflow:hidden}
.meter .mf{height:100%;border-radius:99px;background:linear-gradient(90deg,var(--accent),var(--accent2))}
.meter .mn{font-size:.72rem;opacity:.6;margin-top:6px}
.advdec{display:flex;height:14px;border-radius:99px;overflow:hidden;margin:6px 0 4px;background:var(--line)}
.advdec .a{background:#10b981}.advdec .d{background:#ef4444}
.advlbl{display:flex;justify-content:space-between;font-size:.8rem;font-weight:600;margin-bottom:14px}
.tabnote{opacity:.72;font-size:.88rem;line-height:1.5;margin:2px 0 6px;max-width:1000px;overflow-wrap:anywhere}
.tabnote b{font-weight:600}
.screen-info{display:flex;flex-direction:column;justify-content:center;min-height:72px;padding:4px 2px}
.screen-info .kicker{font-size:.68rem;letter-spacing:.12em;text-transform:uppercase;opacity:.55;font-weight:700}
.screen-info .heading{font-size:1.05rem;font-weight:700;line-height:1.2;margin:3px 0}
.screen-info .description{font-size:.82rem;line-height:1.4;opacity:.7}
.st-key-screen-library-control{padding:8px 10px 1px;border-radius:12px;
background:linear-gradient(110deg,color-mix(in srgb,var(--accent) 10%,var(--soft)),var(--soft));
border:1px solid color-mix(in srgb,var(--accent) 26%,var(--line))}
.st-key-screen-library-control [data-baseweb="select"]>div{
background:color-mix(in srgb,var(--accent) 5%,var(--soft))!important;
border-color:color-mix(in srgb,var(--accent) 38%,var(--line))!important}
.st-key-screen-library-control [data-baseweb="select"]:hover>div{
border-color:color-mix(in srgb,var(--accent) 58%,var(--line))!important}
div[data-testid="stSelectbox"] label{font-size:.76rem!important;font-weight:700!important;letter-spacing:.02em}
div[data-testid="stSelectbox"] [data-baseweb="select"]>div{min-height:44px!important}

/* ---- dashboard chrome: header, pills, tabs, view row ---- */
[data-testid="stMainBlockContainer"]>[data-testid="stVerticalBlock"]{gap:.95rem}
.mp-brand{position:relative;overflow:hidden;padding:14px 17px;border:1px solid var(--mp-line);border-radius:17px;
background:linear-gradient(120deg,var(--mp-hero-a),var(--mp-surface) 62%,var(--mp-hero-b));
box-shadow:0 8px 22px var(--mp-shadow)}
.mp-brand:after{content:"";position:absolute;right:-30px;top:-45px;width:190px;height:190px;border-radius:50%;
background:radial-gradient(circle,var(--mp-glow),transparent 68%);pointer-events:none}
.mp-brand h1{margin:0;padding:0;font-size:1.5rem;line-height:1.15;font-weight:800;letter-spacing:-.03em;
display:flex;align-items:center;gap:10px;color:var(--mp-text);position:relative;z-index:1}
.mp-brand h1 .mp-mark{width:34px;height:34px;border-radius:11px;flex:none;display:grid;place-items:center;color:#fff;
background:linear-gradient(135deg,var(--mp-accent),var(--mp-accent2));box-shadow:0 5px 14px var(--mp-shadow)}
.mp-brand .tag{font-size:.64rem;letter-spacing:.17em;text-transform:uppercase;color:var(--mp-accent);font-weight:800;
margin:4px 0 2px;position:relative;z-index:1}
.mp-brand p{margin:2px 0 0;font-size:.79rem;line-height:1.35;color:var(--mp-muted);position:relative;z-index:1}
.st-key-top_stock_search [data-baseweb="select"]>div,.st-key-top_stock_search input{border-radius:11px!important}
.st-key-top_stock_search{min-width:0}
.pillrow{display:flex;gap:7px;overflow-x:auto;scrollbar-width:none;padding:2px 0;scroll-snap-type:x proximity;-webkit-overflow-scrolling:touch}
.pillrow::-webkit-scrollbar{display:none}
.pillrow span{flex:none;white-space:nowrap;border:1px solid var(--mp-line);background:var(--mp-surface);
padding:6px 12px;border-radius:999px;font-size:.75rem;color:var(--mp-muted);box-shadow:0 2px 8px var(--mp-shadow)}
.pillrow b{color:var(--mp-text);font-weight:750}
.st-key-screen-tabs [data-testid="stElementContainer"]{width:100%!important}
.st-key-screen-tabs [role="radiogroup"]{display:flex!important;flex-wrap:nowrap!important;gap:7px!important;width:100%;overflow-x:auto;
scrollbar-width:none;padding:5px!important;border:1px solid var(--mp-line);border-radius:15px;
background:var(--mp-surface);box-shadow:0 4px 14px var(--mp-shadow)}
.st-key-screen-tabs [role="radiogroup"]::-webkit-scrollbar{display:none}
.st-key-screen-tabs button{flex:none;background:transparent!important;border:1px solid transparent!important;border-radius:10px!important;
box-shadow:none!important;padding:8px 14px!important;min-height:0!important;color:var(--mp-muted)!important;white-space:nowrap}
.st-key-screen-tabs button p{font-size:.82rem!important;font-weight:650!important;margin:0}
.st-key-screen-tabs button:hover{color:var(--mp-accent)!important;background:var(--mp-surface2)!important}
.st-key-screen-tabs button[data-testid$="Active"],.st-key-screen-tabs button[aria-checked="true"],.st-key-screen-tabs button[aria-pressed="true"]{
color:#fff!important;background:linear-gradient(120deg,var(--mp-accent),var(--mp-accent2))!important;border-color:transparent!important;
box-shadow:0 5px 14px var(--mp-shadow)}
.st-key-screen-tabs button[data-testid$="Active"] p,.st-key-screen-tabs button[aria-checked="true"] p,
.st-key-screen-tabs button[aria-pressed="true"] p{color:#fff!important}
.viewhead{line-height:1.35;position:relative}
[data-testid="stMarkdownContainer"]:has(>.viewhead),[data-testid="stMarkdownContainer"]:has(>.mp-brand){margin-bottom:0!important}
.viewhead>b{font-size:1.02rem;font-weight:750}
.viewhead .cnt{display:inline-block;margin-left:9px;padding:2px 10px;border-radius:999px;font-size:.75rem;
font-weight:750;color:var(--mp-accent);background:var(--mp-glow);border:1px solid var(--mp-line);
vertical-align:1px;white-space:nowrap}
.viewhead .vd{margin-left:8px;font-size:.82rem;color:var(--muted)}
.viewhead .vd:before{content:"· "}
.viewhead .i{display:inline-block;width:15px;height:15px;margin-left:8px;border:1px solid color-mix(in srgb,currentColor 50%,transparent);
border-radius:50%;font:italic 700 10px/13px Georgia,serif;text-align:center;vertical-align:1px;cursor:pointer;outline:0;opacity:.75}
.viewhead .i:hover,.viewhead .i:focus{opacity:1;background:color-mix(in srgb,currentColor 12%,transparent)}
.viewhead .tip{display:none;position:absolute;left:0;top:calc(100% + 8px);width:min(560px,92vw);max-height:min(72vh,560px);overflow-y:auto;padding:11px 13px;border-radius:8px;
background:#1f2937;color:#f3f4f6;font:400 .8rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;font-style:normal;text-align:left;
z-index:90;box-shadow:0 8px 24px rgba(0,0,0,.3);cursor:default}
.viewhead .i:hover .tip,.viewhead .i:focus .tip{display:block}
.viewhead .tip .th{display:block;font-weight:700;font-size:.84rem;color:#fff;margin-bottom:5px}
.viewhead .tip .ln{display:block;margin-top:5px}
.viewhead .tip b{color:#fff}
.st-key-view-row button{border-radius:6px!important;min-height:34px!important;padding:.15rem .65rem!important;font-size:.8rem;border:1px solid var(--line)!important;background:transparent}
.st-key-view-row button p{font-size:.8rem!important;font-weight:600}
@media (max-width:640px){
  .st-key-view-row [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.4rem}
  .st-key-view-row [data-testid="stColumn"]{min-width:0!important;flex:1 1 calc(50% - .4rem)!important;width:auto!important}
  .st-key-view-row [data-testid="stColumn"]:first-child,.st-key-view-row [data-testid="stColumn"]:nth-child(2){flex-basis:100%!important}
  .st-key-screen-tabs [role="radiogroup"]{gap:16px!important}
  .mp-brand h1{font-size:1.15rem}
  .st-key-view-row button{padding:.15rem .4rem!important}
  .st-key-view-row button p{font-size:.74rem!important}
}
@media (max-width:1100px) and (min-width:641px){.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:900px){.sub{max-width:100%}.kpis{gap:8px}}
@media (max-width:640px){
  .screen-info{min-height:0;padding:0 2px}
  div[data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.5rem!important}
  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]{flex:1 1 100%!important;width:auto!important;min-width:0!important}
  .st-key-view-row div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]{flex:1 1 calc(50% - .4rem)!important}
  .st-key-view-row div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:first-child,
  .st-key-view-row div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2){flex-basis:100%!important}
  .block-container{padding-top:3.25rem!important;padding-bottom:calc(2rem + env(safe-area-inset-bottom))!important;padding-left:.7rem!important;padding-right:.7rem!important}
  .hero{align-items:flex-start;gap:7px;margin-bottom:8px;padding:10px 10px;border-radius:12px}.title{font-size:clamp(1.28rem,5.2vw,1.6rem)}
  .sub{font-size:.76rem;line-height:1.32}.chips{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%;gap:4px}
  .chip{font-size:.62rem;white-space:normal;overflow-wrap:anywhere;padding:3px 6px;text-align:center}
  .kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;margin-bottom:9px}
  .kpi{padding:10px 9px 9px 13px;border-radius:12px}
  .kpi .ic{width:22px;height:22px;right:7px;top:8px;font-size:.78rem}
  .kpi .l{font-size:.6rem;padding-right:22px}.kpi .v{font-size:1.3rem}.kpi .s{font-size:.62rem;line-height:1.15}
  [role="tablist"]{gap:6px!important;padding-bottom:8px}
  [role="tablist"] [role="tab"]{padding:7px 12px!important}
  [role="tablist"] [role="tab"] p{font-size:.82rem}
  [role="radiogroup"]{flex-wrap:wrap!important;gap:6px 12px!important}
  .meters{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .meter{padding:10px;border-radius:11px}.meter .mh{font-size:.74rem}.meter .mh b{font-size:1.05rem}
  .advlbl{gap:8px;font-size:.7rem;flex-wrap:wrap}
  .stDownloadButton>button,.stButton>button{min-height:42px}
}
@media (max-width:380px){
  .block-container{padding-left:.55rem!important;padding-right:.55rem!important}
  .kpi .v{font-size:1.16rem}.kpi .l{font-size:.57rem}.kpi .s{font-size:.6rem}
  .meter .mn{font-size:.65rem}.chip{font-size:.66rem}
}
/* --- DESKTOP FILTER STRIP SCROLL START (rollback-safe) --- */
/* Keep the screen/filter strip on one line at desktop widths too. Mobile keeps
   its hidden-scrollbar swipe; desktop gets a thin visible bar for mouse/trackpad. */
@media (min-width:641px){
  .st-key-screen-tabs [role="radiogroup"],
  .st-key-screen-tabs [role="tablist"]{
    flex-wrap:nowrap!important;
    overflow-x:auto!important;
    overflow-y:hidden!important;
    scroll-snap-type:x proximity;
    scrollbar-width:thin;
    scrollbar-color:color-mix(in srgb,var(--mp-accent) 55%,var(--mp-line)) transparent;
    -webkit-overflow-scrolling:touch;
  }
  .st-key-screen-tabs [role="radiogroup"]::-webkit-scrollbar,
  .st-key-screen-tabs [role="tablist"]::-webkit-scrollbar{display:block!important;height:6px!important}
  .st-key-screen-tabs [role="radiogroup"]::-webkit-scrollbar-track,
  .st-key-screen-tabs [role="tablist"]::-webkit-scrollbar-track{background:transparent}
  .st-key-screen-tabs [role="radiogroup"]::-webkit-scrollbar-thumb,
  .st-key-screen-tabs [role="tablist"]::-webkit-scrollbar-thumb{
    background:color-mix(in srgb,var(--mp-accent) 48%,var(--mp-line));border-radius:99px}
  .st-key-screen-tabs [role="radiogroup"]>*,
  .st-key-screen-tabs [role="tablist"]>{flex:none!important;scroll-snap-align:start}
}
/* --- DESKTOP FILTER STRIP SCROLL END --- */
/* --- GROUPED WORKSPACE SIDEBAR START (GUI-only, rollback-safe) --- */
.st-key-screen-tabs{display:none!important}
.st-key-top-controls [data-testid="stHorizontalBlock"]{width:100%;max-width:none;margin-left:0;gap:10px}
.st-key-top-controls [data-testid="stVerticalBlock"]{gap:0!important}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:.9rem!important;text-align:left!important}
section[data-testid="stSidebar"] .stButton>button{justify-content:flex-start!important;text-align:left!important}
section[data-testid="stSidebar"] .stButton>button *{text-align:left!important}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stWidgetLabel"],
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stWidgetLabel"] *,
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stCaptionContainer"] *,
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stMarkdownContainer"]{text-align:left!important}
.side-brand{display:flex;align-items:center;gap:10px;padding:10px 11px;margin:0 1px 8px;
 border:1px solid var(--mp-line);border-radius:14px;
 background:linear-gradient(120deg,var(--mp-hero-a),var(--mp-surface) 72%,var(--mp-hero-b));
 box-shadow:0 4px 14px var(--mp-shadow)}
.side-logo{width:32px;height:32px;flex:none;border-radius:10px;display:grid;place-items:center;
 color:#fff;font-weight:800;font-size:11px;letter-spacing:-.02em;
 background:linear-gradient(135deg,var(--mp-accent),var(--mp-accent2))}
.side-brand-title{font-size:14px;font-weight:800;line-height:1.1;color:var(--mp-text)}
.side-brand-sub{font-size:10px;line-height:1.25;color:var(--mp-muted);margin-top:2px}
.side-section-title{font-size:.62rem;letter-spacing:.12em;text-transform:uppercase;color:var(--mp-muted);
 font-weight:800;margin:12px 4px 5px;text-align:left!important}
.side-group-title{font-size:.61rem;letter-spacing:.1em;text-transform:uppercase;color:var(--mp-muted);
 font-weight:800;padding:7px 7px 3px;text-align:left!important}
.st-key-screen-nav [data-testid="stVerticalBlock"]{gap:.12rem!important;align-items:stretch!important}
.st-key-screen-nav .stButton>button{justify-content:flex-start!important;text-align:left!important;
 border:0!important;background:transparent!important;color:var(--mp-text)!important;
 box-shadow:none!important;padding:.36rem .58rem!important;min-height:32px!important;
 border-radius:9px!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.st-key-screen-nav .stButton>button *{justify-content:flex-start!important;text-align:left!important}
.st-key-screen-nav .stButton>button p{font-size:.78rem!important;font-weight:650!important;text-align:left!important}
.st-key-screen-nav .stButton>button:hover{background:var(--mp-surface2)!important;color:var(--mp-accent)!important}
.st-key-screen-nav .stButton>button:hover p{color:var(--mp-accent)!important}
.st-key-screen-nav .stButton>button[kind="primary"]{
 background:color-mix(in srgb,var(--mp-accent) 11%,var(--mp-surface))!important;
 color:var(--mp-accent)!important;box-shadow:inset 3px 0 0 var(--mp-accent)!important}
.st-key-screen-nav .stButton>button[kind="primary"] p{color:var(--mp-accent)!important;font-weight:750!important}
.st-key-side-filter-universe,.st-key-side-filter-rating,.st-key-side-filter-sector,
.st-key-side-filter-builder,.st-key-side-filter-appearance,.st-key-side-filter-data{
 border:1px solid var(--mp-line);background:var(--mp-surface2);border-radius:13px;
 padding:7px 10px 8px;margin:0 1px 9px}
.st-key-side-filter-universe [data-testid="stVerticalBlock"],
.st-key-side-filter-rating [data-testid="stVerticalBlock"],
.st-key-side-filter-sector [data-testid="stVerticalBlock"],
.st-key-side-filter-builder [data-testid="stVerticalBlock"],
.st-key-side-filter-appearance [data-testid="stVerticalBlock"],
.st-key-side-filter-data [data-testid="stVerticalBlock"]{gap:.42rem!important}
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{font-size:.74rem!important;font-weight:650!important}
section[data-testid="stSidebar"] .stCaption p,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{
 font-size:.7rem!important;font-weight:600!important;line-height:1.4!important;color:var(--mp-muted)!important}
@media (max-width:640px){
 .st-key-top-controls [data-testid="stHorizontalBlock"]{max-width:100%;margin-left:0}
}
/* --- GROUPED WORKSPACE SIDEBAR END --- */
/* --- TOP NAV / ALL SCANS GUI START (presentation only) --- */
.st-key-top-controls{padding:1px 0 3px}
.mp-topbrand{display:flex;align-items:center;gap:10px;min-width:0}
.mp-toplogo{width:38px;height:38px;flex:none;border-radius:12px;display:grid;place-items:center;color:#fff;
 background:linear-gradient(135deg,var(--mp-accent),var(--mp-accent2));box-shadow:0 6px 16px var(--mp-shadow)}
.mp-topname{display:flex;flex-direction:column;line-height:1.06;min-width:0}
.mp-topname b{font-size:1.04rem;font-weight:800;letter-spacing:-.025em;color:var(--mp-text);white-space:nowrap}
.mp-topname .mp-pulse{color:var(--mp-accent)}
.mp-topname .num{font-size:.72rem;font-weight:800;color:var(--mp-accent);letter-spacing:.08em}
.mp-topname small{font-size:.62rem;font-weight:650;color:var(--mp-muted);margin-top:3px;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.st-key-mp-topnav [data-testid="stHorizontalBlock"]{gap:4px!important}
.st-key-mp-topnav [data-testid="stPopover"]{min-width:0}
.st-key-mp-topnav [data-testid="stPopoverButton"]{
 justify-content:center!important;background:transparent!important;border:1px solid transparent!important;
 border-radius:10px!important;color:var(--mp-muted)!important;font-weight:750!important;
 min-height:38px;padding:.15rem .35rem!important;box-shadow:none!important;width:100%;white-space:nowrap}
.st-key-mp-topnav [data-testid="stPopoverButton"]:hover{
 color:var(--mp-accent)!important;background:var(--mp-surface2)!important;border-color:var(--mp-line)!important}
.st-key-mp-topnav [data-testid="stPopoverButton"] p{font-size:.8rem!important;font-weight:750!important}
[data-testid="stPopoverBody"]:has(.mp-menu-head){
 padding:6px!important;border:1px solid var(--mp-line)!important;border-radius:13px!important;
 background:var(--mp-surface)!important;box-shadow:0 18px 44px var(--mp-shadow)!important;
 min-width:250px!important;max-height:min(72vh,620px)!important;overflow:auto!important}
[data-testid="stPopoverBody"]:has(.mp-menu-head) .stButton>button{
 justify-content:flex-start!important;text-align:left!important;border:0!important;background:transparent!important;
 box-shadow:none!important;padding:.32rem .5rem!important;min-height:32px!important;border-radius:8px!important;
 width:100%!important}
[data-testid="stPopoverBody"]:has(.mp-menu-head) .stButton>button p{
 font-size:.8rem!important;font-weight:650!important;text-align:left!important}
[data-testid="stPopoverBody"]:has(.mp-menu-head) .stButton>button:hover{
 background:var(--mp-surface2)!important;color:var(--mp-accent)!important}
[data-testid="stPopoverBody"]:has(.mp-menu-head) .stButton>button[kind="primary"]{
 background:var(--mp-glow)!important;color:var(--mp-accent)!important}
.mp-menu-head{font-size:.62rem;letter-spacing:.12em;text-transform:uppercase;color:var(--mp-muted);
 font-weight:800;padding:7px 7px 3px}
.st-key-mp-scan-grid [data-testid="stHorizontalBlock"]{gap:8px!important}
.st-key-mp-scan-grid .stButton>button{
 justify-content:flex-start!important;text-align:left!important;min-height:54px;border-radius:13px!important;
 border:1px solid var(--mp-line)!important;background:linear-gradient(155deg,var(--mp-surface),var(--mp-surface2))!important;
 box-shadow:0 4px 12px var(--mp-shadow)!important;padding:.4rem .7rem!important;transition:transform .15s,border-color .15s}
.st-key-mp-scan-grid .stButton>button p{font-size:.82rem!important;font-weight:700!important;text-align:left!important}
.st-key-mp-scan-grid .stButton>button:hover{
 border-color:var(--mp-accent)!important;color:var(--mp-accent)!important;transform:translateY(-1px)}
.mp-scan-head{display:flex;align-items:baseline;justify-content:space-between;gap:10px;
 font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:var(--mp-muted);font-weight:800;
 margin:4px 2px 7px}
.mp-scan-head span{font-size:.66rem;letter-spacing:0;text-transform:none;font-weight:600;opacity:.8}
.st-key-mp-back{padding:2px 0 0}
.st-key-mp-back button{background:transparent!important;border:1px solid var(--mp-line)!important;
 border-radius:9px!important;min-height:31px!important;padding:.1rem .55rem!important}
.st-key-mp-back button p{font-size:.77rem!important;font-weight:650!important}
.st-key-mp-back button:hover{border-color:var(--mp-accent)!important;color:var(--mp-accent)!important}
.mp-set-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin:4px 0 12px}
.mp-set-card{border:1px solid var(--mp-line);border-radius:15px;padding:14px 16px;
 background:linear-gradient(155deg,var(--mp-surface),var(--mp-surface2));box-shadow:0 5px 16px var(--mp-shadow)}
.mp-set-title{font-size:1rem;font-weight:800;letter-spacing:-.01em;color:var(--mp-text)}
.mp-set-sub{font-size:.78rem;line-height:1.45;color:var(--mp-muted);margin:3px 0 10px}
.mp-set-row{display:flex;align-items:baseline;justify-content:space-between;gap:12px;
 padding:8px 0;border-top:1px solid var(--mp-line);font-size:.82rem}
.mp-set-row span{color:var(--mp-muted);font-weight:600}
.mp-set-row b{color:var(--mp-text);font-weight:750;text-align:right;overflow-wrap:anywhere}
@media (max-width:1200px){
 .st-key-mp-topnav [data-testid="stPopoverButton"]{padding:.1rem .2rem!important}
 .st-key-mp-topnav [data-testid="stPopoverButton"] p{font-size:.74rem!important}
 .st-key-mp-topnav [data-testid="stPopoverButton"] [data-testid="stIconMaterial"]{display:none!important}
}
@media (max-width:640px){
 .mp-topbrand{padding:0}
 .mp-topname b{font-size:.97rem}
 .mp-topname small{display:none}
 .st-key-mp-topnav [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:2px!important}
 .st-key-mp-topnav [data-testid="stHorizontalBlock"]>div[data-testid="stColumn"]{
  flex:1 1 0!important;width:auto!important;min-width:0!important}
 .st-key-mp-topnav [data-testid="stPopoverButton"]{min-height:34px;padding:.1rem .15rem!important}
 .st-key-mp-topnav [data-testid="stPopoverButton"] p{font-size:.71rem!important}
 .st-key-mp-scan-grid [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}
 .st-key-mp-scan-grid [data-testid="stHorizontalBlock"]>div[data-testid="stColumn"]{
  flex:1 1 calc(50% - .5rem)!important;width:auto!important;min-width:0!important}
 .st-key-mp-scan-grid .stButton>button{min-height:48px;padding:.35rem .5rem!important}
 .st-key-mp-scan-grid .stButton>button p{font-size:.75rem!important}
}
/* --- TOP NAV / ALL SCANS GUI END --- */
</style>
"""


def active_theme() -> str:
    """Theme chosen with the in-app toggle (falls back to light on first visit)."""
    value = str(st.session_state.get("appearance_theme", "light")).lower()
    return value if value in _THEMES else "light"


def inject_css(font: str, hide_sidebar: bool = False, theme: str | None = None) -> None:
    theme = (theme or active_theme()).lower()
    palette = _THEMES.get(theme, _THEMES["light"])
    css = _PAGE_CSS.replace("__IMPORT__", f"@import url('{font_url(font)}');" if font_url(font) else "")
    css = css.replace("__FAMILY__", font_family(font))
    css = css.replace("__SCHEME__", theme)
    for key, value in palette.items():
        css = css.replace("__" + key + "__", value)
    if hide_sidebar:
        css = css.replace("</style>", "section[data-testid='stSidebar'],button[data-testid='stSidebarCollapsedControl'],div[data-testid='stSidebarCollapsedControl']{display:none!important}</style>")
    st.markdown(css, unsafe_allow_html=True)


def hero(title: str, subtitle: str, chips: list, eyebrow: str = "MarketPulse 750 · Nifty Total Market") -> None:
    """Older header card (no longer used by the main page; kept for compatibility)."""
    chip_html = "".join(f'<span class="chip">{c}</span>' for c in chips)
    st.markdown(
        f'<div class="hero"><div><div class="eyebrow">{eyebrow}</div>'
        f'<div class="title">{title}</div><div class="sub">{subtitle}</div></div>'
        f'<div class="chips">{chip_html}</div></div>', unsafe_allow_html=True)


def brand(title: str, tagline: str, description: str) -> None:
    """New hero header: pulse logo, gradient title card, eyebrow and description."""
    pulse = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
             'stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">'
             '<path d="M2 13h4l3-7 4 13 3-6h6"/></svg>')
    st.markdown(
        f'<div class="mp-brand"><h1><span class="mp-mark">{pulse}</span>{title}</h1>'
        f'<div class="tag">{tagline}</div><p>{description}</p></div>', unsafe_allow_html=True)


def pills(items: list) -> None:
    """Single row of small status pills (as-of date, update time, counts)."""
    st.markdown('<div class="pillrow">' + "".join(f"<span>{i}</span>" for i in items) + "</div>",
                unsafe_allow_html=True)


_KPI_ICONS = (
    ("top picks", "★"), ("trend template", "✅"), ("vcp", "◧"), ("volume breakout", "🚀"),
    ("breakout", "🚀"), ("stage 1", "🌱"), ("blue dot", "🔵"), ("rated", "📊"),
    ("liquid", "💧"), ("breadth", "🧭"), ("advancing", "▲"), ("declining", "▼"),
    ("rs", "⚡"), ("sector", "🏭"), ("base", "🧱"), ("momentum", "📈"),
)


def _kpi_icon(label: str) -> str:
    text = str(label).lower()
    for needle, icon in _KPI_ICONS:
        if needle in text:
            return icon
    return "◆"


def kpis(items: list) -> None:
    """Redesigned stat cards. Each item is (label, value, sub, colour, [icon])."""
    cards = []
    for item in items:
        label, value, sub = item[0], item[1], item[2]
        icon = item[4] if len(item) > 4 else _kpi_icon(label)
        cards.append(
            f'<div class="kpi"><div class="ic">{icon}</div><div class="l">{label}</div>'
            f'<div class="v">{value}</div><div class="s">{sub}</div></div>')
    st.markdown(f'<div class="kpis">{"".join(cards)}</div>', unsafe_allow_html=True)


def meters(items: list) -> None:
    """items: (label, percent 0-100, small note)"""
    cards = "".join(
        f'<div class="meter"><div class="mh"><span>{l}</span><b>{p:.0f}%</b></div>'
        f'<div class="mt"><div class="mf" style="width:{max(0, min(100, p))}%"></div></div>'
        f'<div class="mn">{n}</div></div>' for l, p, n in items)
    st.markdown(f'<div class="meters">{cards}</div>', unsafe_allow_html=True)


def adv_dec(adv: int, dec: int, unch: int) -> None:
    total = max(adv + dec + unch, 1)
    st.markdown(
        f'<div class="advdec"><div class="a" style="width:{adv / total * 100:.1f}%"></div>'
        f'<div class="d" style="width:{dec / total * 100:.1f}%"></div></div>'
        f'<div class="advlbl"><span style="color:#10b981">▲ {adv} advancing</span>'
        f'<span style="opacity:.6">{unch} unchanged</span>'
        f'<span style="color:#ef4444">{dec} declining ▼</span></div>', unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f'<div class="tabnote">{text}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- table columns
# type: sym txt rs chg sgn1 stage tt chk dot n0 n1 n2 pct spct bar text ago mult
# pri: 1 always shown | 2 hidden on small phones | 3 hidden on phones (tables scroll sideways otherwise)
SPEC = {
    "Symbol": dict(t="Symbol", type="sym", pri=1, left=True),
    "Trend_State": dict(t="Trend", type="text", pri=1, left=True),
    "Company Name": dict(t="Company", type="txt", pri=3, left=True),
    "Sector": dict(t="Sector", type="txt", pri=3, left=True),
    "Sector_Rank": dict(t="Sector #", type="n0", pri=3),
    "Sector_Strength": dict(t="Sector strength", type="bar", pri=3),
    "Liquid": dict(t="Liquid", type="chk", pri=2),
    "Avg_Value_Cr": dict(t="Avg value ₹ cr/day", type="cr", pri=2),
    "Market_Cap_Cr": dict(t="Mkt cap ₹ cr", type="cr0", pri=2),
    "RS_Rating": dict(t="RS", type="rs", pri=1),
    "RS_Excess_3M_%": dict(t="RS vs Nifty · 3M", type="spct", pri=2),
    "RS_Excess_6M_%": dict(t="RS vs Nifty · 6M", type="spct", pri=3),
    "RS_Improving": dict(t="RS improving", type="chk", pri=3),
    "RS_Change": dict(t="Chg", type="chg", pri=2),
    "Stage": dict(t="Stage", type="stage", pri=2, left=True),
    "TT_Score": dict(t="Trend Template", type="tt", pri=2),
    "RS_Line_New_High": dict(t="RS line high", type="chk", pri=3),
    "RS_Line_Near_High": dict(t="RS line near high", type="chk", pri=3),
    "RS_Line_Uptrend": dict(t="RS line rising", type="chk", pri=3),
    "RS_Blue_Dot": dict(t="Blue dot", type="dot", pri=3),
    "RSI14": dict(t="RSI", type="n1", pri=2),
    "Close": dict(t="Close", type="n2", pri=1),
    "Chg_1D_%": dict(t="1D change %", type="spct", pri=1),
    "Pct_From_52W_High": dict(t="From 52W high", type="pct", pri=2),
    "Pct_Above_50SMA": dict(t="Above 50 SMA", type="pct", pri=2),
    "Extension_State": dict(t="Extension", type="text", pri=3),
    "Volume_Pressure_20D": dict(t="20D volume pressure", type="text", pri=3),
    "AD_Score": dict(t="A/D Rating (est.)", type="ad", pri=2),
    "Up_Down_Vol_Ratio_20D": dict(t="Up/down vol · 20D", type="mult", pri=3),
    "Pct_Above_52W_Low": dict(t="Above 52W low", type="pct", pri=3),
    "Weighted_Return_%": dict(t="Weighted return", type="spct", pri=3),
    "VCP": dict(t="VCP", type="chk", pri=2),
    "VCP_Contractions": dict(t="Pullbacks %", type="text", pri=2, left=True),
    "VCP_Vol_Contracting": dict(t="Vol shrinking", type="chk", pri=3),
    "Vol_Dry_Up": dict(t="Vol dry-up", type="chk", pri=3),
    "VCP_Setup": dict(t="VCP setup", type="chk", pri=2),
    "VCP_Breakout": dict(t="VCP breakout", type="chk", pri=2),
    "VCP_Breakout_Days_Ago": dict(t="VCP breakout · days ago", type="ago", pri=2),
    "VCP_Breakout_Vol_x": dict(t="VCP breakout vol", type="mult", pri=2),
    "VCP_Breakout_Return_%": dict(t="Return since VCP breakout", type="spct", pri=2),
    # --- DARVAS BOX START (rollback-safe) ---
    "Darvas_Status": dict(t="Darvas status", type="text", pri=1, left=True),
    "Darvas_Box_Top": dict(t="Box top", type="n2", pri=1),
    "Darvas_Box_Bottom": dict(t="Box bottom / stop", type="n2", pri=1),
    "Darvas_Box_Height_%": dict(t="Box height", type="pct", pri=2),
    "Darvas_Breakout_Days_Ago": dict(t="Breakout · days ago", type="ago", pri=2),
    "Darvas_Breakout_Vol_x": dict(t="Breakout vol", type="mult", pri=2),
    "Darvas_In_Box_Days": dict(t="In box days", type="n0", pri=2),
    "Darvas_Pct_To_Top": dict(t="To box top", type="pct", pri=2),
    "Darvas_Stop": dict(t="Stop", type="n2", pri=2),
    "Darvas_Top_Date": dict(t="Top date", type="text", pri=3, left=True),
    "Darvas_Bottom_Date": dict(t="Bottom date", type="text", pri=3, left=True),
    "Darvas_Breakout_Date": dict(t="Breakout date", type="text", pri=3, left=True),
    "Darvas_Reason": dict(t="Box details", type="txt", pri=3, left=True),
    "Darvas_OK": dict(t="Darvas match", type="chk", pri=3),
    # --- DARVAS BOX END ---
    "Entry_Score": dict(t="Entry score", type="bar", pri=1),
    "Entry_Type": dict(t="Entry type", type="text", pri=1, left=True),
    "Entry_Reason": dict(t="Why it scored", type="txt", pri=2, left=True),
    # --- MASTER LIST START (rollback-safe) ---
    "Confluence_Score": dict(t="Confluence", type="bar", pri=1),
    "Tier": dict(t="Tier", type="tier", pri=1),
    "Filter_Count": dict(t="# filters", type="n0", pri=1),
    "In_Filters": dict(t="In filters", type="chips", pri=2, left=True),
    # --- MASTER LIST END ---
    # --- MF INFLOW PANEL START (rollback-safe) ---
    "MF_Month_Chg_%": dict(t="MF month chg %", type="spct", pri=1),
    "MF_Strength": dict(t="MF Strength (0-100)", type="bar", pri=1),
    "MF_Shares_M1": dict(t="MF shares (M1)", type="shares", pri=2),
    "MF_Shares_M2": dict(t="MF shares (M2)", type="shares", pri=3),
    "MF_Shares_M3": dict(t="MF shares (M3)", type="shares", pri=3),
    "MF_Shares_Chg_M1": dict(t="MF shares chg", type="sgn0", pri=2),
    "MF_Shares_Chg_M2": dict(t="MF shares chg M2", type="sgn0", pri=3),
    "MF_Shares_Chg_%": dict(t="MF shares chg %", type="spct", pri=2),
    "MF_Shares_Chg_3M": dict(t="MF shares 3M chg", type="sgn0", pri=3),
    "MF_Shares_3M_Chg_%": dict(t="MF shares 3M %", type="spct", pri=3),
    "MFs_Holders": dict(t="MFs holding", type="n0", pri=3),
    "MFs_Bought": dict(t="MFs bought", type="n0", pri=3),
    "MFs_Sold": dict(t="MFs sold", type="n0", pri=3),
    "MF_Data_Month": dict(t="MF month", type="text", pri=3, left=True),
    # --- MF INFLOW PANEL END ---
    # --- WEEKLY SHORTLIST START (rollback-safe) ---
    "Selection_Date": dict(t="Selected", type="text", pri=1, left=True),
    "Selected_Close": dict(t="Close at selection", type="n2", pri=2),
    "Gain_Since_Selection_%": dict(t="Gain since selection", type="spct", pri=1),
    "Change": dict(t="Added / Removed", type="text", pri=1, left=True),
    "Weeks_Held": dict(t="Weeks held", type="n0", pri=2),
    # --- WEEKLY SHORTLIST END ---
    # --- MONTHLY SHORTLIST START (rollback-safe) ---
    "Months_Held": dict(t="Months held", type="n0", pri=2),
    # --- MONTHLY SHORTLIST END ---
    # --- MODEL PORTFOLIO START (rollback-safe) ---
    "Units": dict(t="Units", type="n0", pri=1),
    "Avg_Price": dict(t="Avg price", type="n2", pri=2),
    "Position_Value": dict(t="Position value", type="money", pri=1),
    "Weight_%": dict(t="Weight", type="pct", pri=1),
    "P&L_%": dict(t="P&L", type="spct", pri=1),
    "Days_Held": dict(t="Days held", type="n0", pri=2),
    "Trade_Date": dict(t="Trade date", type="text", pri=1, left=True),
    "Action": dict(t="Action", type="text", pri=1, left=True),
    "Trade_Price": dict(t="Trade price", type="n2", pri=2),
    "Trade_Value": dict(t="Trade value", type="money", pri=1),
    "Reason": dict(t="Reason", type="txt", pri=2, left=True),
    "Cash_After": dict(t="Cash after", type="money", pri=3),
    "Portfolio_Value": dict(t="Portfolio value", type="money", pri=1),
    "Return_%": dict(t="Return", type="spct", pri=1),
    "Date": dict(t="Date", type="text", pri=1, left=True),
    "Scan_Date": dict(t="Price scan", type="text", pri=2, left=True),
    "Names": dict(t="Holdings", type="n0", pri=1),
    # --- MODEL PORTFOLIO END ---
    # --- QUANT MOMENTUM PANEL START (rollback-safe columns) ---
    "QM_Rank": dict(t="QM #", type="n0", pri=1),
    "QM_12_1_%": dict(t="QM 12-1 %", type="spct", pri=1),
    "FIP": dict(t="FIP", type="n2", pri=1),
    "Momentum_Rank": dict(t="Momentum #", type="n0", pri=2),
    "FIP_Rank": dict(t="FIP #", type="n0", pri=2),
    "QM_Quality": dict(t="QM quality", type="text", pri=1, left=True),
    "QM_Pos_Days_%": dict(t="Up days %", type="pct0", pri=3),
    "QM_Neg_Days_%": dict(t="Down days %", type="pct0", pri=3),
    "QM_History": dict(t="Price days", type="n0", pri=3),
    "QM_As_Of": dict(t="QM as of", type="text", pri=3, left=True),
    # --- QUANT MOMENTUM PANEL END ---
    # --- MOMENTUM PORTFOLIO START (rollback-safe) ---
    "Momentum_Score": dict(t="Score", type="n2", pri=1),
    "Return_6M_%": dict(t="6-1 return", type="spct", pri=1),
    "Return_12M_%": dict(t="12-1 return", type="spct", pri=1),
    "Std_Dev_%": dict(t="12m std dev", type="pct", pri=2),
    "Ratio_6M": dict(t="6m ratio", type="n2", pri=3),
    "Ratio_12M": dict(t="12m ratio", type="n2", pri=3),
    "Z_6M": dict(t="Z 6m", type="n2", pri=2),
    "Z_12M": dict(t="Z 12m", type="n2", pri=2),
    "Weighted_Z": dict(t="Weighted Z", type="n2", pri=2),
    "Status": dict(t="Status", type="text", pri=1, left=True),
    "Entry_Date": dict(t="Entry date", type="text", pri=2, left=True),
    "Month": dict(t="Month", type="text", pri=1, left=True),
    "Rebalance_Date": dict(t="Rebalance", type="text", pri=1, left=True),
    "Entries": dict(t="Entries", type="n0", pri=2),
    "Exits": dict(t="Exits", type="n0", pri=2),
    "Regime": dict(t="Regime", type="text", pri=2, left=True),
    "Limit": dict(t="Sector limit", type="n0", pri=3),
    "Cash": dict(t="Cash", type="money", pri=3),
    "Benchmark_Value": dict(t="Benchmark", type="money", pri=2),
    "Benchmark_Return_%": dict(t="Benchmark return", type="spct", pri=1),
    # --- MOMENTUM PORTFOLIO END ---
    "Stop_Distance_%": dict(t="Stop distance", type="pct", pri=2),
    "Pivot": dict(t="Pivot", type="n2", pri=2),
    "Pct_To_Pivot": dict(t="To pivot", type="pct", pri=1),
    "Vol_Breakout": dict(t="Breakout", type="chk", pri=2),
    "Breakout_Days_Ago": dict(t="When", type="ago", pri=2),
    "Breakout_Vol_x": dict(t="Breakout vol", type="mult", pri=2),
    "Vol_x_50d": dict(t="Vol today", type="mult", pri=3),
    # --- POCKET PIVOT START (rollback-safe: additive columns only) ---
    "Pocket_Pivot": dict(t="Pocket pivot", type="chk", pri=2),
    "Pocket_Pivot_Vol_Ratio": dict(t="Pocket pivot vol ×", type="mult", pri=2),
    "Pocket_Pivot_DownVol_Max": dict(t="Prior down-vol max", type="n0", pri=3),
    # --- POCKET PIVOT END ---
    "Stage1_Base": dict(t="Stage 1 base", type="chk", pri=3),
    "Base_Days": dict(t="Base length", type="days", pri=2),
    "Base_Depth_%": dict(t="Base depth", type="pct", pri=3),
    "Base_Forming": dict(t="Base forming", type="chk", pri=3),
    "Market_Above_10SMA": dict(t="Market above 10-day SMA", type="chk", pri=3),
    "Market_Above_20SMA": dict(t="Market above 20-day SMA", type="chk", pri=3),
    # industry table
    "Rank": dict(t="#", type="n0", pri=1),
    "Group": dict(t="Group", type="grp", pri=1, left=True),
    "Pct_Above_200": dict(t="Above 200 SMA", type="pct0", pri=3),
    "Pct_Stage2": dict(t="Stage 2", type="pct0", pri=3),
    "Sector_Score": dict(t="Strength", type="bar", pri=1),
    "Stocks": dict(t="Stocks", type="n0", pri=2),
    "Median_RS": dict(t="Median RS", type="n0", pri=2),
    "Avg_RS": dict(t="Avg RS", type="n1", pri=3),
    "Avg_RS_Change": dict(t="Avg chg", type="sgn1", pri=3),
    "Pct_RS80": dict(t="RS ≥ 80", type="pct0", pri=2),
    "Pct_TT_Pass": dict(t="Trend Template", type="pct0", pri=2),
    "TT_Pass_Count": dict(t="TT pass", type="n0", pri=3),
    "Blue_Dots": dict(t="Blue dots", type="n0", pri=3),
    "Avg_Weighted_Return_%": dict(t="Avg return", type="spct", pri=3),
    "Top_Stocks": dict(t="Leaders", type="text", pri=2, left=True),
}
COLS_DEFAULT = ["Symbol", "Trend_State", "Company Name", "Sector", "Sector_Rank", "RS_Rating", "AD_Score",
                "Sector_Strength", "RS_Excess_3M_%", "RS_Excess_6M_%", "RS_Improving", "RS_Change",
                "Stage", "TT_Score",
                "Volume_Pressure_20D", "Up_Down_Vol_Ratio_20D", "Pct_Above_50SMA", "Extension_State",
                "Liquid", "Avg_Value_Cr", "Market_Cap_Cr", "RS_Line_New_High", "RS_Blue_Dot", "RSI14", "Close", "Chg_1D_%",
                "Pct_From_52W_High", "Pct_Above_52W_Low", "Weighted_Return_%"]
COLS_PATTERN = ["Symbol", "RS_Rating", "Stage", "TT_Score", "VCP", "VCP_Contractions", "Vol_Dry_Up",
                "VCP_Setup", "Pivot", "Pct_To_Pivot", "Close", "Chg_1D_%", "Vol_Breakout", "Breakout_Days_Ago",
                "Breakout_Vol_x", "Vol_x_50d", "Stage1_Base", "Base_Days", "Base_Depth_%", "Liquid",
                "Avg_Value_Cr", "Market_Cap_Cr", "Sector", "Company Name"]
COLS_VCP_BREAKOUT = ["Symbol", "RS_Rating", "Stage", "TT_Score", "VCP_Contractions", "Pivot",
                     "VCP_Breakout_Days_Ago", "VCP_Breakout_Vol_x", "VCP_Breakout_Return_%",
                     "Close", "Chg_1D_%", "Pct_Above_50SMA", "RS_Line_Uptrend", "RS_Line_Near_High",
                     "Vol_x_50d", "Liquid", "Sector", "Company Name"]
# --- DARVAS BOX START (rollback-safe) ---
COLS_DARVAS = ["Symbol", "Darvas_Status", "RS_Rating", "TT_Score", "Stage", "Darvas_Box_Top",
               "Darvas_Box_Bottom", "Darvas_Box_Height_%", "Darvas_Breakout_Vol_x",
               "Darvas_Breakout_Days_Ago", "Darvas_In_Box_Days", "Darvas_Pct_To_Top",
               "Close", "Chg_1D_%", "Pct_From_52W_High", "Sector", "Company Name", "Darvas_Reason"]
# --- DARVAS BOX END ---
# --- POCKET PIVOT START (rollback-safe: additive column set) ---
COLS_POCKET = ["Symbol", "Pocket_Pivot", "Pocket_Pivot_Vol_Ratio", "RS_Rating", "Stage", "TT_Score",
               "Pct_Above_50SMA", "Pct_To_Pivot", "Breakout_Days_Ago", "Breakout_Vol_x", "Vol_x_50d",
               "Close", "Chg_1D_%", "Liquid", "Sector", "Company Name"]
# --- POCKET PIVOT END ---
COLS_ENTRY = ["Symbol", "Entry_Score", "Entry_Type", "RS_Rating", "TT_Score", "Sector_Strength",
              "Sector_Rank", "Pivot", "Pct_To_Pivot", "Breakout_Days_Ago", "Breakout_Vol_x",
              "VCP_Breakout_Days_Ago", "VCP_Breakout_Vol_x", "Pct_Above_50SMA", "Extension_State",
              "Stop_Distance_%", "RS_Change", "RS_Excess_3M_%", "RS_Improving", "Volume_Pressure_20D",
              "VCP_Contractions", "Entry_Reason", "Stage", "Close", "Chg_1D_%", "Sector", "Company Name"]
# --- MASTER LIST START (rollback-safe) ---
COLS_MASTER = ["Symbol", "Confluence_Score", "Tier", "Filter_Count", "In_Filters",
               "RS_Rating", "TT_Score", "Stage", "VCP_Contractions", "Pct_To_Pivot",
               "Pct_From_52W_High", "Pct_Above_50SMA", "Close", "Sector", "Company Name"]
# --- MASTER LIST END ---
# --- MF INFLOW PANEL START (rollback-safe) ---
COLS_MF_INFLOW = ["Symbol", "MF_Strength", "Confluence_Score", "Tier", "MF_Month_Chg_%", "MF_Shares_M1",
                  "MF_Shares_Chg_M1", "MF_Shares_Chg_%", "MF_Shares_M2", "MF_Shares_M3",
                  "MF_Shares_Chg_3M", "MF_Shares_3M_Chg_%", "MFs_Bought", "MFs_Sold",
                  "MFs_Holders", "MF_Data_Month", "Filter_Count", "In_Filters", "RS_Rating",
                  "TT_Score", "Stage", "VCP_Contractions", "Pct_To_Pivot", "Pct_From_52W_High",
                  "Pct_Above_50SMA", "Close", "Sector", "Company Name"]
# --- MF INFLOW PANEL END ---
# --- WEEKLY SHORTLIST START (rollback-safe) ---
COLS_WEEKLY = ["Symbol", "Confluence_Score", "Tier", "Filter_Count", "In_Filters",
               "Change", "Selection_Date", "Weeks_Held", "Selected_Close", "Close", "Price_Date",
               "Gain_Since_Selection_%", "RS_Rating", "TT_Score", "Stage", "Sector", "Company Name"]
# --- WEEKLY SHORTLIST END ---
# --- MONTHLY SHORTLIST START (rollback-safe) ---
COLS_MONTHLY = ["Symbol", "Confluence_Score", "Tier", "Filter_Count", "In_Filters",
                "Change", "Selection_Date", "Months_Held", "Selected_Close", "Close", "Price_Date",
                "Gain_Since_Selection_%", "RS_Rating", "TT_Score", "Stage", "Sector", "Company Name"]
# --- MONTHLY SHORTLIST END ---
# --- MODEL PORTFOLIO START (rollback-safe) ---
COLS_PORTFOLIO = ["Symbol", "Company Name", "Sector", "Units", "Avg_Price", "Close",
                  "Price_Date", "Position_Value", "Weight_%", "P&L_%", "Days_Held"]
COLS_TRADES = ["Trade_Date", "Action", "Symbol", "Company Name", "Units", "Trade_Price",
               "Trade_Value", "Reason", "Cash_After"]
COLS_PORTFOLIO_HISTORY = ["Date", "Portfolio_Value", "Return_%", "Cash", "Names",
                          "Price_Date", "Scan_Date"]
# --- MODEL PORTFOLIO END ---
# --- QUANT MOMENTUM PANEL START (rollback-safe defaults) ---
COLS_QUANT_MOMENTUM = ["Symbol", "QM_Rank", "QM_12_1_%", "FIP", "QM_Quality",
                       "Momentum_Rank", "FIP_Rank", "Close", "RS_Rating", "TT_Score",
                       "Stage", "QM_Pos_Days_%", "QM_Neg_Days_%", "QM_History",
                       "QM_As_Of", "Sector", "Company Name"]
# --- QUANT MOMENTUM PANEL END ---
# --- MOMENTUM PORTFOLIO START (rollback-safe columns) ---
COLS_MOMENTUM_HOLDINGS = ["Symbol", "Company Name", "Sector", "Momentum_Rank", "Units",
                          "Avg_Price", "Close", "Position_Value", "Weight_%", "P&L_%",
                          "Days_Held", "Entry_Date"]
COLS_MOMENTUM_POOL = ["Momentum_Rank", "Symbol", "Company Name", "Sector", "Momentum_Score",
                      "Return_6M_%", "Return_12M_%", "Std_Dev_%", "Z_6M", "Z_12M",
                      "RS_Rating", "Close", "Status"]
COLS_MOMENTUM_MONTHLY = ["Month", "Rebalance_Date", "Portfolio_Value", "Return_%", "Cash",
                         "Names", "Entries", "Exits", "Regime", "Scan_Date"]
COLS_MOMENTUM_SECTORS = ["Sector", "Stocks", "Position_Value", "Weight_%", "Limit"]
COLS_MOMENTUM_NAV = ["Date", "Portfolio_Value", "Return_%", "Benchmark_Value",
                     "Benchmark_Return_%", "Cash", "Names"]
# --- MOMENTUM PORTFOLIO END ---
COLS_SECTOR_STRENGTH = ["Rank", "Group", "Sector_Score", "Stocks", "Median_RS", "Avg_RS", "Avg_RS_Change",
                        "Pct_RS80", "Pct_TT_Pass", "Pct_Above_200", "Pct_Stage2", "TT_Pass_Count", "Blue_Dots",
                        "Avg_Weighted_Return_%", "Top_Stocks"]

# ---------------------------------------------------------------- table iframe
_TABLE_HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
__IMPORT__
:root{--fg:#31333f;--bg:#fff;--accent:#6366f1;--accent2:#ec4899;--rowh:__ROWH__px;--ff:__FAMILY__;
--line:color-mix(in srgb,var(--fg) 14%,transparent);--soft:color-mix(in srgb,var(--fg) 6%,transparent);
--g:#047857;--a:#92400e;--r:#b91c1c;--b:#1d4ed8}
html.dark{--g:#34d399;--a:#fbbf24;--r:#f87171;--b:#60a5fa}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);font:13.5px/1.35 var(--ff)}
.wrap{height:calc(100vh - 48px);overflow:auto;border:1px solid var(--line);border-radius:14px;
overscroll-behavior:contain;scrollbar-width:thin;-webkit-overflow-scrolling:touch;touch-action:pan-x pan-y}
table{border-collapse:separate;border-spacing:0;width:100%;min-width:max-content}
th{position:sticky;top:0;z-index:3;padding:0 12px;height:42px;text-align:right;white-space:nowrap;cursor:pointer;
user-select:none;font-size:.7rem;text-transform:uppercase;letter-spacing:.06em;font-weight:700;
color:color-mix(in srgb,var(--fg) 78%,var(--bg));background:color-mix(in srgb,var(--accent) 8%,var(--bg));
border-bottom:1px solid color-mix(in srgb,var(--accent) 24%,var(--line))}
th:hover{color:var(--fg)}
th.l,td.l{text-align:left}
th .ar{display:inline-block;width:12px;color:var(--accent)}
td{height:var(--rowh);padding:0 12px;white-space:nowrap;text-align:right;border-bottom:1px solid var(--line);
font-variant-numeric:tabular-nums}
tr:last-child td{border-bottom:none}
tbody tr:nth-child(even) td{background:color-mix(in srgb,var(--fg) 3.5%,var(--bg))}
tbody tr:hover td{background:color-mix(in srgb,var(--accent) 10%,var(--bg))}
th:first-child,td:first-child{position:sticky;left:0;z-index:2;background:var(--bg)}
th:first-child{z-index:4;background:color-mix(in srgb,var(--accent) 8%,var(--bg))}
tbody tr:nth-child(even) td:first-child{background:color-mix(in srgb,var(--fg) 3.5%,var(--bg))}
a.sym{color:var(--accent);font-weight:700;text-decoration:none}
a.sym:hover{text-decoration:underline}
.symcell{display:inline-flex;align-items:center;gap:6px}
.info-btn{position:relative;flex:none;width:20px;height:20px;padding:0;border:1px solid var(--line);border-radius:50%;
background:var(--soft);color:var(--accent);font:700 11px/18px var(--ff);cursor:pointer}
.info-btn::after{content:"";position:absolute;inset:-8px}
@media(pointer:coarse){.info-btn{width:24px;height:24px;line-height:22px}.info-btn::after{inset:-10px}}
.info-btn:hover{background:var(--accent);color:#fff}
.ell{display:inline-block;max-width:210px;overflow:hidden;text-overflow:ellipsis;vertical-align:middle;
color:color-mix(in srgb,var(--fg) 70%,var(--bg))}
.badge{display:inline-block;min-width:38px;text-align:center;padding:2px 9px;border-radius:999px;font-weight:700}
.c1{background:#059669;color:#fff}
.c2{background:color-mix(in srgb,#10b981 22%,var(--bg));color:var(--g)}
.c3{background:color-mix(in srgb,#f59e0b 24%,var(--bg));color:var(--a)}
html.dark .c3{color:#fbbf24}
.c4{background:var(--soft);color:color-mix(in srgb,var(--fg) 75%,var(--bg))}
.c5{background:color-mix(in srgb,#ef4444 18%,var(--bg));color:var(--r)}
.chipx{display:inline-block;padding:2px 10px;border-radius:8px;font-size:.78rem;font-weight:600}
.s1{background:color-mix(in srgb,#3b82f6 18%,var(--bg));color:var(--b)}
.s2{background:color-mix(in srgb,#10b981 20%,var(--bg));color:var(--g)}
.s3{background:color-mix(in srgb,#f59e0b 22%,var(--bg));color:var(--a)}
html.dark .s3{color:#fbbf24}
.s4{background:color-mix(in srgb,#ef4444 18%,var(--bg));color:var(--r)}
.s0{background:var(--soft)}
/* --- MASTER LIST START (rollback-safe) --- */
.tierbadge{display:inline-grid;place-items:center;min-width:24px;padding:2px 8px;border-radius:7px;font-weight:800;font-size:.78rem}
.ta{background:color-mix(in srgb,#10b981 20%,var(--bg));color:var(--g)}
.tb{background:color-mix(in srgb,#f59e0b 22%,var(--bg));color:var(--a)}
html.dark .tb{color:#fbbf24}
.tc{background:var(--soft);color:color-mix(in srgb,var(--fg) 70%,var(--bg))}
.chipsx{display:flex;flex-wrap:wrap;gap:4px;max-width:340px}
.chipx2{display:inline-block;padding:2px 7px;border-radius:6px;font-size:.72rem;font-weight:600;white-space:nowrap;
background:var(--soft);border:1px solid var(--line);color:color-mix(in srgb,var(--fg) 80%,var(--bg))}
.chipx2.key{background:color-mix(in srgb,var(--accent) 10%,var(--bg));border-color:color-mix(in srgb,var(--accent) 35%,var(--line));color:var(--accent)}
/* --- MASTER LIST END --- */
.seg{display:inline-flex;gap:2px;vertical-align:middle;margin-right:7px}
.seg i{width:5px;height:13px;border-radius:2px;background:var(--line)}
.seg i.on{background:var(--accent)}
.seg.full i.on{background:var(--g)}
.ttn{font-weight:600}.full+.ttn{color:var(--g)}
.up{color:var(--g);font-weight:600}.dn{color:var(--r);font-weight:600}
.faint{opacity:.55}
.ok{color:var(--g);font-weight:700}
.dotx{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--accent);
box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 25%,transparent)}
.bar{display:flex;align-items:center;gap:9px;min-width:150px}
.bar .t{flex:1;height:8px;border-radius:99px;background:var(--soft);overflow:hidden}
.bar .f{height:100%;border-radius:99px;background:linear-gradient(90deg,var(--accent),var(--accent2))}
.bar b{min-width:24px;text-align:right}
/* --- MF INFLOW PANEL START (rollback-safe) --- */
td.clickable{cursor:pointer;text-decoration:underline dotted color-mix(in srgb,var(--accent) 55%,transparent);text-underline-offset:3px}
td.clickable:hover{background:color-mix(in srgb,var(--accent) 10%,var(--bg))}
/* --- MF INFLOW PANEL END --- */
.txt{color:color-mix(in srgb,var(--fg) 85%,var(--bg))}
.adpill{display:inline-block;padding:2px 9px;border-radius:999px;border:1px solid;font-weight:600;font-size:.78rem;line-height:1.35;white-space:nowrap;cursor:help}
.adpill.g{color:#15803d;background:#dcfce7;border-color:#86efac}.adpill.f{color:#b45309;background:#fef3c7;border-color:#fcd34d}.adpill.p{color:#b91c1c;background:#fee2e2;border-color:#fca5a5}
html.dark .adpill.g{color:#86efac;background:rgba(20,83,45,.45);border-color:#16a34a}html.dark .adpill.f{color:#fcd34d;background:rgba(120,53,15,.45);border-color:#d97706}html.dark .adpill.p{color:#fca5a5;background:rgba(127,29,29,.45);border-color:#ef4444}
.empty{text-align:center;padding:36px 12px;opacity:.6}
.searchbar{display:flex;align-items:center;gap:10px;margin:0 0 8px}
.searchbar input{flex:1;min-width:0;padding:9px 12px;border:1px solid var(--line);border-radius:9px;
background:var(--bg);color:var(--fg);font:inherit;outline:none}
.searchbar input:focus{border-color:var(--accent);box-shadow:0 0 0 2px color-mix(in srgb,var(--accent) 18%,transparent)}
.count{font-size:.82rem;opacity:.65;white-space:nowrap}
@media (max-width:620px){td,th{padding:0 8px}html,body{font-size:12.5px}}
@media (max-width:420px){.searchbar{gap:6px}.searchbar input{font-size:16px;padding:9px}.count{font-size:.72rem}}
</style></head><body>
<div class="searchbar" id="searchbar" style="display:none"><input id="search" type="search" autocomplete="off">
<span class="count" id="count"></span></div>
<div class="wrap"><table><thead id="h"></thead><tbody id="b"></tbody></table></div>
<script>
const P=__PAYLOAD__;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fx=(v,d)=>v==null?'<span class="faint">–</span>':Number(v).toFixed(d);
function adGradeJS(sv){sv=Math.max(-100,Math.min(100,Math.round(Number(sv))));return sv>=55?'A+':sv>=45?'A':sv>=35?'A-':sv>=25?'B+':sv>=15?'B':sv>=5?'B-':sv>=0?'C+':sv>=-5?'C':sv>=-10?'C-':sv>=-15?'D+':sv>=-20?'D':sv>=-30?'D-':'E';}
function adBucketJS(g){g=String(g||'');return (g[0]==='A'||g[0]==='B')?'Good':(g[0]==='C'?'Fair':'Poor');}
const sg=(v,d,suf)=>v==null?'<span class="faint">–</span>':'<span class="'+(v>0?'up':v<0?'dn':'faint')+'">'+(v>0?'+':'')+Number(v).toFixed(d)+suf+'</span>';
let sk=P.sort[0],sd=P.sort[1];
const pc=c=>(c.pri==2?'p2':c.pri==3?'p3':'')+(c.left?' l':'');
let query='';
function cell(c,r){
  const v=r[c.k],cl=pc(c)+(P.detailCol&&c.k===P.detailCol?' clickable':'');
  const k='<td class="'+cl+'" data-k="'+c.k+'">';
  switch(c.type){
    case 'sym':return k+'<span class="symcell"><a class="sym" target="_blank" rel="noopener" href="https://www.tradingview.com/chart/?symbol=NSE%3A'+encodeURIComponent(v)+'">'+esc(v)+'</a><button class="info-btn" type="button" title="Stock details and chart" aria-label="Stock details and chart for '+esc(v)+'" data-symbol="'+esc(v)+'">i</button></span></td>';
    case 'grp':return k+'<b>'+esc(v)+'</b></td>';
    case 'cr0':return k+(v==null?'<span class="faint">–</span>':Number(v).toLocaleString('en-IN',{maximumFractionDigits:0}))+'</td>';
    case 'cr':return k+(v==null?'<span class="faint">–</span>':Number(v).toLocaleString('en-IN',{maximumFractionDigits:1}))+'</td>';
    /* --- MF INFLOW PANEL START (rollback-safe) --- */
    case 'shares':return k+(v==null?'<span class="faint">–</span>':Number(v).toLocaleString('en-IN',{maximumFractionDigits:0}))+'</td>';
    case 'sgn0':return k+(v==null?'<span class="faint">–</span>':'<span class="'+(v>0?'up':v<0?'dn':'faint')+'">'+(v>0?'+':'')+Number(v).toLocaleString('en-IN',{maximumFractionDigits:0})+'</span>')+'</td>';
    /* --- MF INFLOW PANEL END --- */
    case 'txt':return k+'<span class="ell" title="'+esc(v)+'">'+esc(v)+'</span></td>';
    case 'text':return k+(v?'<span class="txt">'+esc(v)+'</span>':'<span class="faint">–</span>')+'</td>';
    case 'rs':{if(v==null)return k+'–</td>';const q=v>=90?'c1':v>=80?'c2':v>=70?'c3':v>=50?'c4':'c5';return k+'<span class="badge '+q+'">'+v+'</span></td>';}
    case 'chg':return k+(v>0?'<span class="up">▲ '+v+'</span>':v<0?'<span class="dn">▼ '+Math.abs(v)+'</span>':'<span class="faint">0</span>')+'</td>';
    case 'sgn1':return k+sg(v,1,'')+'</td>';
    case 'spct':return k+sg(v,1,'%')+'</td>';
    case 'stage':{if(!v||v==='n/a')return k+'<span class="chipx s0">n/a</span></td>';const n=(v.match(/\d/)||[0])[0];return k+'<span class="chipx s'+n+'">'+esc(v.replace('Stage ','').replace(' · ',' · '))+'</span></td>';}
    case 'tt':{let s='';for(let i=1;i<=8;i++)s+='<i class="'+(i<=v?'on':'')+'"></i>';return k+'<span class="seg'+(v==8?' full':'')+'">'+s+'</span><span class="ttn">'+v+'/8</span></td>';}
    case 'chk':return k+(v?'<span class="ok">✓</span>':'<span class="faint">·</span>')+'</td>';
    case 'dot':return k+(v?'<span class="dotx" title="RS line at 52-week high before price"></span>':'<span class="faint">·</span>')+'</td>';
    case 'n0':return k+(v==null?'–':Math.round(v))+'</td>';
    case 'n1':return k+fx(v,1)+'</td>';
    case 'n2':return k+fx(v,2)+'</td>';
    case 'pct':return k+(v==null?'<span class="faint">–</span>':Number(v).toFixed(1)+'%')+'</td>';
    case 'pct0':return k+(v==null?'–':Math.round(v)+'%')+'</td>';
    case 'days':return k+(v?v+'d':'<span class="faint">–</span>')+'</td>';
    case 'ago':return k+(v==null?'<span class="faint">–</span>':v==0?'<span class="up">today</span>':v+'d ago')+'</td>';
    case 'mult':return k+(v==null?'<span class="faint">–</span>':Number(v).toFixed(1)+'×')+'</td>';
    case 'bar':return k+'<div class="bar"><div class="t"><div class="f" style="width:'+Math.max(0,Math.min(99,v||0))+'%"></div></div><b>'+(v==null?'–':v)+'</b></div></td>';
    case 'ad':{
      if(v==null||v===''||!Number.isFinite(Number(v))) return k+'<span class="faint">–</span></td>';
      const sv=Math.max(-100,Math.min(100,Math.round(Number(v))));
      const g=adGradeJS(sv), bucket=adBucketJS(g), bc=bucket==='Good'?'g':(bucket==='Fair'?'f':'p');
      const tip='A/D Rating (est.): '+bucket+' · '+g+' — score '+sv+' (-100 to +100). MarketPulse estimate from price and volume; not MarketSmith.';
      return k+'<span class="adpill '+bc+'" title="'+esc(tip)+'">'+bucket+' · '+g+'</span></td>';}
    /* --- MASTER LIST START (rollback-safe) --- */
    case 'tier':{const q=String(v||'').toUpperCase(),cl=q==='A'?'ta':q==='B'?'tb':'tc';return k+'<span class="tierbadge '+cl+'">'+esc(q||'–')+'</span></td>';}
    case 'chips':{const parts=String(v||'').split(' · ').filter(Boolean);return k+'<span class="chipsx">'+parts.map((p,i)=>'<span class="chipx2'+(i===0?' key':'')+'">'+esc(p)+'</span>').join('')+'</span></td>';}
    /* --- MASTER LIST END --- */
    /* --- MODEL PORTFOLIO START (rollback-safe) --- */
    case 'money':return k+(v==null?'<span class="faint">–</span>':'₹'+Number(v).toLocaleString('en-IN',{maximumFractionDigits:0}))+'</td>';
    /* --- MODEL PORTFOLIO END --- */
  }
  return k+esc(v)+'</td>';
}
function draw(){
  const rows=P.rows.filter((r,i)=>!query||P.searchRows[i].some(v=>String(v??'').toLocaleLowerCase().includes(query)));
  rows.sort((a,b)=>{let x=a[sk],y=b[sk];
    if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return -1;
    if(typeof x==='string')return sd*x.localeCompare(y);
    return sd*(Number(x)-Number(y));});
  document.getElementById('h').innerHTML='<tr>'+P.cols.map(c=>'<th class="'+pc(c)+'" data-k="'+c.k+'">'+esc(c.t)+'<span class="ar">'+(c.k===sk?(sd>0?'▲':'▼'):'')+'</span></th>').join('')+'</tr>';
  document.getElementById('b').innerHTML=rows.length?rows.map(r=>'<tr>'+P.cols.map(c=>cell(c,r)).join('')+'</tr>').join('')
    :'<tr><td class="empty" colspan="'+P.cols.length+'" style="text-align:center;position:static">'+esc(query?'No rows match your search.':P.empty)+'</td></tr>';
  if(P.searchLabel){document.getElementById('searchbar').style.display='flex';
    document.getElementById('search').placeholder=P.searchLabel;
    document.getElementById('count').textContent=query?rows.length+' of '+P.rows.length+' rows':P.rows.length+' rows';}
  document.querySelectorAll('th').forEach(th=>th.onclick=()=>{const k=th.dataset.k;
    if(k===sk)sd=-sd;else{sk=k;sd=P.cols.find(c=>c.k===k).left?1:-1;}draw();});
  document.querySelectorAll('.info-btn').forEach(btn=>btn.onclick=e=>{e.stopPropagation();window.parent.postMessage({type:'marketpulse:chart-request',symbol:btn.dataset.symbol,nonce:Date.now()},'*');});
  /* --- MF INFLOW PANEL START (rollback-safe) --- */
  if(P.detailCol){document.querySelectorAll('td.clickable').forEach(td=>td.onclick=e=>{
    if(e.target.closest('.info-btn'))return;
    const btn=td.closest('tr')?.querySelector('.info-btn');
    if(btn)window.parent.postMessage({type:'marketpulse:detail-request',symbol:btn.dataset.symbol,col:P.detailCol,nonce:Date.now()},'*');
  });}
  /* --- MF INFLOW PANEL END --- */
}
if(P.searchLabel)document.getElementById('search').addEventListener('input',e=>{query=e.target.value.trim().toLocaleLowerCase();draw();});
// follow the Streamlit theme (light / dark / custom) live
function sync(){
  let bg,fg;
  try{let d=window.parent.document,w=window.parent;if(!d.querySelector('.stApp')){w=window.parent.parent;d=w.document;}const app=d.querySelector('.stApp'),cs=w.getComputedStyle(app);bg=cs.backgroundColor;fg=cs.color;}catch(e){}
  if(!bg||bg==='rgba(0, 0, 0, 0)'||!fg){const d=matchMedia('(prefers-color-scheme: dark)').matches;bg=d?'rgb(14,17,23)':'rgb(255,255,255)';fg=d?'rgb(250,250,250)':'rgb(49,51,63)';}
  const r=document.documentElement;r.style.setProperty('--bg',bg);r.style.setProperty('--fg',fg);
  const m=(bg.match(/[\d.]+/g)||[255,255,255]).map(Number);r.classList.toggle('dark',(0.299*m[0]+0.587*m[1]+0.114*m[2])<128);
}
sync();setInterval(sync,2000);draw();

  // toolbar icon actions (fundamentals/symbol switch/keyboard nav)
  (function(){
    const $=id=>document.getElementById(id);
    function post(msg){ try{ window.parent.postMessage(msg,'*'); }catch(e){} try{ window.top.postMessage(msg,'*'); }catch(e){} }
    function getDocs(){ return [window.parent&&window.parent.document, window.top&&window.top.document].filter(Boolean); }


  // toolbar icon actions (fundamentals/symbol switch/keyboard nav)
  (function(){
    const $=id=>document.getElementById(id);
    function post(msg){ try{ window.parent.postMessage(msg,'*'); }catch(e){} try{ window.top.postMessage(msg,'*'); }catch(e){} }
    function getDocs(){ return [window.parent&&window.parent.document, window.top&&window.top.document].filter(Boolean); }
    function revealSymbolPicker(){
      for(const d of getDocs()){
        try{
          const dialog = d.querySelector('[data-testid="stDialog"]') || d;
          const bar = d.querySelector('div.st-key-chart-toolbar');
          if(bar){
            bar.classList.add('mp-show'); bar.classList.remove('mp-hidden');
            bar.style.cssText = 'position:fixed!important;left:50%!important;top:72px!important;transform:translateX(-50%)!important;width:min(520px,92vw)!important;height:auto!important;overflow:visible!important;opacity:1!important;pointer-events:auto!important;margin:0!important;padding:10px 12px!important;z-index:1000002!important;background:#fff!important;border:1px solid #d6deea!important;border-radius:12px!important;box-shadow:0 10px 28px rgba(15,23,42,.18)!important;display:block!important;';
          }
          const scope = bar || dialog;
          const btns = [...scope.querySelectorAll('button'), ...dialog.querySelectorAll('button')];
          const openBtn = btns.find(b=>{
            const t=(b.getAttribute('aria-label')||b.innerText||'').replace(/\s+/g,' ').trim().toLowerCase();
            const r=b.getBoundingClientRect();
            return t==='open' && r.width>0 && r.height>0;
          });
          const inp = scope.querySelector('input[role="combobox"]') || dialog.querySelector('input[role="combobox"]');
          if(openBtn){
            openBtn.dispatchEvent(new MouseEvent('mousedown',{bubbles:true,cancelable:true,view:d.defaultView}));
            openBtn.dispatchEvent(new MouseEvent('mouseup',{bubbles:true,cancelable:true,view:d.defaultView}));
            openBtn.click();
            setTimeout(()=>{ try{ if(inp){ inp.focus(); inp.click(); inp.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true})); } }catch(e){} }, 120);
            return true;
          }
          if(inp){ inp.focus(); inp.click(); inp.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true})); return true; }
        }catch(e){}
      }
      return false;
    }
    function clickFundamental(){
      for(const d of getDocs()){
        try{
          const dialog = d.querySelector('[data-testid="stDialog"]') || d;
          const btns = [...dialog.querySelectorAll('button')];
          const btn = btns.find(b=>{
            const t=(b.innerText||b.getAttribute('aria-label')||b.title||'').replace(/\s+/g,' ').trim().toLowerCase();
            if(b.closest('div.st-key-chart-nav')) return false;
            return t.includes('fundamental');
          });
          if(btn){ btn.dispatchEvent(new MouseEvent('mousedown',{bubbles:true,cancelable:true,view:d.defaultView})); btn.dispatchEvent(new MouseEvent('mouseup',{bubbles:true,cancelable:true,view:d.defaultView})); btn.click(); return true; }
        }catch(e){}
      }
      return false;
    }
    function callParent(fnName, fallbackAction){
      for(const w of [window.parent, window.top].filter(Boolean)){
        try{ if(typeof w[fnName] === 'function'){ const r = w[fnName](fallbackAction==='prev'?'prev':fallbackAction==='next'?'next':undefined); if(r!==false) return true; } }catch(e){}
      }
      post({type:'mpChartAction', action:fallbackAction});
      return false;
    }
    const fundBtn=$('fundbtn');
    if(fundBtn) fundBtn.onclick=()=>{ callParent('__mpChartOpenFundamentals','fundamentals'); setTimeout(()=>{ try{ clickFundamental(); }catch(e){} }, 150); };
    const symBtn=$('symlabel');
    if(symBtn) symBtn.onclick=()=>{ callParent('__mpChartFocusSymbol','symbol'); setTimeout(()=>{ try{ revealSymbolPicker(); }catch(e){} }, 150); };
    window.addEventListener('keydown', (e)=>{
      if(e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target;
      const tag = (t && t.tagName || '').toLowerCase();
      const typing = tag === 'input' || tag === 'textarea' || tag === 'select' || (t && t.isContentEditable);
      if(typing) return;
      if(e.key === 'ArrowLeft'){ e.preventDefault(); post({type:'mpChartAction', action:'prev'}); for(const w of [window.parent,window.top]){ try{ if(typeof w.__mpChartNav==='function') w.__mpChartNav('prev'); }catch(e){} } }
      if(e.key === 'ArrowRight'){ e.preventDefault(); post({type:'mpChartAction', action:'next'}); for(const w of [window.parent,window.top]){ try{ if(typeof w.__mpChartNav==='function') w.__mpChartNav('next'); }catch(e){} } }
    });
  })();
</script></body></html>"""


def table(df, keys, sort, font="Inter", density="Comfortable",
          empty="No stocks match the current filters.", titles=None, search_keys=None,
          search_label="Search stock / symbol or company name", market_context=None,
          detail_col=None, detail_state_key=None):
    """Render a sortable, theme-aware table. `sort` = (column key, -1 desc | 1 asc)."""
    cols = [dict(SPEC[k], k=k) for k in keys if k in df.columns and k in SPEC]
    for c in cols:
        if titles and c["k"] in titles:
            c["t"] = titles[c["k"]]
    data = json.loads(df[[c["k"] for c in cols]].to_json(orient="records")) if len(df) else []
    search_rows = (df[search_keys].fillna("").astype(str).values.tolist()
                   if search_keys and len(df) else [])
    rowh = 31 if density == "Compact" else 41
    height = (120 if not data else min(len(data) * rowh + 46, 640)) + 48
    payload = json.dumps({"cols": cols, "rows": data, "searchRows": search_rows,
                          "searchLabel": search_label if search_keys else "",
                          "sort": list(sort), "empty": empty,
                          "detailCol": detail_col if detail_state_key else ""}).replace("</", "<\\/")
    html = (_TABLE_HTML
            .replace("__IMPORT__", f"@import url('{font_url(font)}');" if font_url(font) else "")
            .replace("__FAMILY__", font_family(font))
            .replace("__ROWH__", str(rowh))
            .replace("__PAYLOAD__", payload))
    identity_key = "Symbol" if "Symbol" in df.columns else (df.columns[0] if len(df.columns) else "table")
    identity = df[identity_key].head(3).fillna("").astype(str).tolist() if len(df) and identity_key in df else []
    key_source = json.dumps([keys, search_keys or [], search_label, titles or {}, identity_key,
                             identity, detail_col if detail_state_key else ""], sort_keys=True)
    component_key = "mp_table_" + hashlib.md5(key_source.encode("utf-8")).hexdigest()[:14]
    clicked = _TABLE_COMPONENT(html=html, height=height, key=component_key, default=None)
    if isinstance(clicked, dict) and clicked.get("detail") and detail_state_key:
        nonce = clicked.get("nonce")
        if nonce and nonce != st.session_state.get("_last_table_detail_click"):
            st.session_state["_last_table_detail_click"] = nonce
            st.session_state[detail_state_key] = str(clicked["detail"])
            st.rerun()
    elif isinstance(clicked, dict) and clicked.get("symbol"):
        nonce = clicked.get("nonce")
        if nonce and nonce != st.session_state.get("_last_table_chart_click"):
            st.session_state["_last_table_chart_click"] = nonce
            st.session_state["_symbol_chart_request"] = str(clicked["symbol"])
            # Remember this table's order so the chart dialog can offer Previous / Next.
            if "Symbol" in df.columns:
                st.session_state["_chart_context_symbols"] = list(
                    dict.fromkeys(df["Symbol"].dropna().astype(str).tolist()))
            else:
                st.session_state.pop("_chart_context_symbols", None)
            st.rerun()


def _embed(html: str, height: int) -> None:
    """st.iframe on current Streamlit; the older components.html call as a fallback."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height, scrolling=False)


_KLINE_SRC = "https://cdn.jsdelivr.net/npm/klinecharts@10.1.1/dist/umd/klinecharts.min.js"

_CHART_HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--fg:#1f2937;--bg:#fff;--accent:#2563eb;--line:rgba(31,41,55,.16);--soft:rgba(31,41,55,.07);--up:#16a34a;--dn:#dc2626}
*{box-sizing:border-box}
html,body{margin:0;height:100%;overflow:hidden;background:var(--bg);color:var(--fg);
font:12.5px/1.35 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
body{display:flex;flex-direction:column;gap:4px}
#hd{display:flex;flex-direction:column;gap:3px}
.r{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sym{font:800 24px/1.05 Georgia,"Times New Roman",serif;letter-spacing:.01em}
.co{font-size:14px;font-weight:600}
.sub{opacity:.62;font-size:12px}
.pill{display:inline-flex;align-items:center;padding:1px 7px;border-radius:999px;font-size:10px;font-weight:700;white-space:nowrap;
color:var(--c);background:color-mix(in srgb,var(--c) 15%,transparent)}
.pill.solid{color:#fff;background:var(--c)}
.px{font:700 18px/1.1 system-ui,sans-serif}
.chg{font-weight:700;font-size:11px}
.up{color:var(--up)}.dn{color:var(--dn)}
.lab{font-weight:700;opacity:.8}
.rsd{font-weight:700;font-size:12px}
.rsp{display:inline-flex;align-items:baseline;flex-wrap:wrap;font-size:10px;opacity:.9;margin-left:4px}
.rsp b{font-weight:700}
.rsp .k{opacity:.6;margin-left:7px;margin-right:2px}
#tb{display:flex;flex-direction:column;gap:4px}
#bar,#chips{display:flex;align-items:center;gap:4px;overflow:visible;white-space:nowrap;position:relative;flex-wrap:wrap}
#symlabel{display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:12px;color:#102a4b;border:1px solid var(--line);background:#fff;border-radius:8px;padding:3px 8px;height:26px;flex:none;cursor:pointer;max-width:180px}
#symlabel:hover{background:var(--soft)}
#symlabel svg{width:13px;height:13px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none;opacity:.85}
#symtxt{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#tb{display:flex;flex-direction:row;flex-wrap:wrap;align-items:center;gap:4px 6px;min-width:0}
#bar,#chips{display:contents}
.fsbtn{appearance:none;border:1px solid var(--line);background:transparent;color:var(--fg);padding:0 7px;border-radius:8px;cursor:pointer;white-space:nowrap;flex:none;margin-left:auto;height:26px;min-width:28px;display:inline-flex;align-items:center;justify-content:center;line-height:1}
.fsbtn svg{width:14px;height:14px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;display:block}
.iconbtn{display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);background:#fff;color:#334155;border-radius:8px;padding:0 7px;cursor:pointer;flex:none;height:26px;min-width:28px;line-height:1}
.iconbtn:hover{background:#f7faff}
.fsbtn:hover{background:var(--soft)}
html:fullscreen,html:-webkit-full-screen{background:var(--bg)}
html:fullscreen body,html:-webkit-full-screen body,body.mp-expanded{height:100vh;overflow:auto;padding:8px 10px}
html:fullscreen #hd,html:fullscreen #tb,html:fullscreen #ft,html:-webkit-full-screen #hd,html:-webkit-full-screen #tb,html:-webkit-full-screen #ft,body.mp-expanded #hd,body.mp-expanded #tb,body.mp-expanded #ft{flex:none}
html:fullscreen #wrap,html:-webkit-full-screen #wrap,body.mp-expanded #wrap{flex:1 1 auto;min-height:360px;height:auto}
#bar::-webkit-scrollbar,#chips::-webkit-scrollbar{display:none}
.tools{position:absolute;left:10px;top:48px;bottom:8px;z-index:6;display:flex;flex-direction:column;align-items:flex-start;gap:5px}
.tools #tdraw{width:30px;height:30px;min-width:30px;padding:0;display:inline-flex;align-items:center;justify-content:center;
  border:0;border-radius:50%;background:color-mix(in srgb,var(--bg) 72%,transparent);color:var(--fg);opacity:.55;
  box-shadow:0 2px 9px rgba(0,0,0,.12);cursor:pointer;transition:opacity .15s,background .15s,color .15s;backdrop-filter:blur(3px)}
.tools #tdraw svg{width:15px;height:15px;display:block}
.tools #tdraw:hover,.tools #tdraw:focus-visible{opacity:1;color:var(--accent)}
.tools #tdraw.on{opacity:1;background:var(--accent);color:#fff;box-shadow:0 3px 12px rgba(37,99,235,.35)}
#toolpanel{display:none;flex:1;min-height:0;flex-direction:column;align-items:stretch;gap:1px;overflow-y:auto;white-space:nowrap;scrollbar-width:thin;scrollbar-color:var(--line) transparent;padding:5px;border:1px solid var(--line);border-radius:10px;background:color-mix(in srgb,var(--bg) 94%,transparent);box-shadow:0 8px 24px rgba(0,0,0,.18);backdrop-filter:blur(4px)}
.tools.open #toolpanel{display:flex}
.tools button{flex:none;border:1px solid var(--line);background:transparent;color:inherit;border-radius:7px;font:inherit;font-size:10px;line-height:1.15;font-weight:700;padding:2px 7px;cursor:pointer;width:150px;text-align:left}
.tools button.on{background:var(--fg);color:var(--bg);border-color:var(--fg)}
.tools .tsep{width:100%;height:1px;background:var(--line);margin:2px 0;flex:none}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden;flex:none}
.seg button{border:0;background:transparent;color:inherit;font:inherit;font-weight:600;font-size:11px;padding:3px 8px;cursor:pointer;min-width:26px;line-height:1.2}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on{background:var(--fg);color:var(--bg)}
#rng button.on{background:var(--soft);color:inherit;box-shadow:inset 0 -2px 0 var(--accent)}
select{flex:none;border:1px solid var(--line);border-radius:8px;background:transparent;color:inherit;font:inherit;font-weight:600;font-size:11px;padding:3px 6px;height:26px;line-height:1.2}
select option{color:#111;background:#fff}
.chip{flex:none;display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line);border-radius:999px;
background:transparent;color:inherit;font:inherit;font-size:11px;padding:3px 7px;cursor:pointer;opacity:.55}
.chip i{width:10px;height:3px;border-radius:2px;background:var(--c)}
.chip i.b{height:9px;width:9px;border-radius:2px}
.chip.on{opacity:1;background:var(--soft)}
.ind{position:relative;flex:none}
.ind #indbtn{display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);background:var(--soft);color:#334155;border-radius:8px;padding:0 7px;cursor:pointer;white-space:nowrap;height:26px;min-width:28px;line-height:1}
.ind #indbtn .fx{font:700 13px/1 Georgia,"Times New Roman",serif;letter-spacing:-.2px;color:#1f3f6b}
.ind #indbtn .fx sub{font-size:.72em;line-height:0;vertical-align:-.25em;font-weight:700}
.ind #indbtn.on,.ind.open #indbtn{background:var(--soft)}
.indpanel{display:none;position:absolute;left:0;top:calc(100% + 6px);z-index:20;width:min(430px,calc(100vw - 28px));max-height:60vh;overflow:auto;padding:10px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--fg);box-shadow:0 10px 24px rgba(0,0,0,.14)}
.ind.open .indpanel{display:block}
.atrext-help{margin:4px 0 6px;padding:9px 10px;border:1px solid var(--line);border-radius:8px;background:var(--soft);font-size:11px;line-height:1.48;color:var(--fg)}
.atrext-help .ah-h{font-weight:800;margin-bottom:4px}
.atrext-help .ah-r{margin:4px 0}
.atrext-help code{font:700 10.5px ui-monospace,Consolas,monospace;background:var(--bg);padding:1px 4px;border-radius:4px}
.atrext-help b.g{color:#16a34a}
.atrext-help b.r{color:#dc2626}
.atrext-help .ah-dim{opacity:.78;font-size:10.5px}
.indsec{margin-bottom:8px}.indsec:last-child{margin-bottom:0}
.indsec .hd{font-size:10px;font-weight:800;opacity:.65;margin:0 0 6px;text-transform:uppercase;letter-spacing:.3px}
.irow{display:flex;align-items:center;gap:8px;padding:4px 0;font-size:11px;flex-wrap:wrap}
.irow label{display:flex;align-items:center;gap:7px;cursor:pointer;flex:1;min-width:0}
.irow input[type="checkbox"]{margin:0}
.irow .sw{width:12px;height:12px;border-radius:3px;border:1px solid var(--line);flex:none}
.irow input[type="color"]{width:22px;height:22px;padding:0;border:1px solid var(--line);border-radius:4px;background:transparent;cursor:pointer;flex:none}
.irow select,.addsma select{border:1px solid var(--line);border-radius:6px;background:transparent;color:inherit;font:inherit;font-size:10px;padding:3px 4px;cursor:pointer}
.irow select[data-sma-width]{width:48px}
.irow select[data-sma-pattern]{width:68px}
.irow .smaCtrl{display:flex;align-items:center;gap:5px;flex:none}
.irow .del{border:0;background:transparent;color:inherit;cursor:pointer;opacity:.55;font-size:13px;padding:0 2px;line-height:1}
.irow .del:hover{opacity:1}
.isep{height:1px;background:var(--line);margin:8px 0}
.addsma{display:flex;align-items:center;gap:6px;margin-top:6px;flex-wrap:wrap}
.addsma input[type="number"]{width:68px;border:1px solid var(--line);border-radius:6px;background:transparent;color:inherit;font:inherit;font-size:11px;padding:4px 6px}
.addsma select{font-size:11px;padding:4px 6px;width:68px}
.addsma button{border:1px solid var(--line);background:transparent;color:inherit;border-radius:6px;font:inherit;font-size:11px;font-weight:700;padding:4px 8px;cursor:pointer}
.vmode{display:flex;gap:6px;flex-wrap:wrap}
.vmode button{border:1px solid var(--line);background:transparent;color:inherit;border-radius:999px;font:inherit;font-size:10px;font-weight:700;padding:4px 8px;cursor:pointer;opacity:.65}
.vmode button.on{opacity:1;background:var(--soft)}
#wrap{position:relative;flex:1;min-height:240px}
#chart{position:absolute;inset:0;border:1px solid var(--line);border-radius:10px;overflow:hidden;touch-action:none}
#lg{position:absolute;left:10px;right:auto;top:7px;z-index:3;pointer-events:none;font-size:11.5px;line-height:1.5;max-width:calc(100% - 92px);text-align:left}
#lg>div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#lg .m{opacity:.6;margin-left:6px}#lg .dt{font-weight:600;margin-right:4px}
#lg .hl{color:#2563eb;font-weight:600}
/* --- HOVER INFO START (rollback-safe) --- */
#hinfo{position:absolute;display:none;z-index:4;pointer-events:none;min-width:175px;max-width:290px;
  padding:7px 9px;border-radius:8px;border:1px solid var(--line);background:var(--bg);color:var(--fg);
  font-size:11px;line-height:1.45;box-shadow:0 6px 16px rgba(0,0,0,.10)}
#hinfo .hd{font-weight:700;margin-bottom:4px;opacity:.9}
#hinfo .row{display:flex;justify-content:space-between;gap:10px;white-space:nowrap}
#hinfo .k{opacity:.78;flex-shrink:0}
#hinfo .v{font-weight:700;font-variant-numeric:tabular-nums}
/* --- HOVER INFO END --- */
#ft{font-size:10.5px;opacity:.6;text-align:right}
.err{padding:16px;opacity:.75}
@media(max-width:1149px){.sn{display:none}}
@media(max-width:700px){#lg{font-size:10px;max-width:calc(100% - 72px)}.tools{left:6px;top:34px;bottom:6px;gap:4px}.tools #tdraw{width:26px;height:26px;min-width:26px;opacity:.62}.tools #tdraw svg{width:13px;height:13px}.tools button{width:132px;font-size:10px}}
@media(max-width:560px){.sym{font-size:20px}.px{font-size:21px}.co{font-size:13px}.sub,.asof,.long,.sn,#lg .hl,#lg .dt{display:none}.seg button{padding:5px 8px;min-width:30px}#lg{font-size:10px;max-width:calc(100% - 72px)}.tools{left:6px;top:34px;bottom:6px;gap:4px}.tools #tdraw{width:26px;height:26px;min-width:26px;opacity:.62}.tools #tdraw svg{width:13px;height:13px}.tools button{width:132px;font-size:10px}#lg .m{margin-left:4px}.r{gap:6px}#hd{gap:4px}}
</style></head><body>
<div id="hd"></div>
<div id="tb">
<div id="bar">
 <button type="button" id="symlabel" title="Search / switch symbol"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><line x1="15.5" y1="15.5" x2="20" y2="20"/></svg><span id="symtxt"></span></button>
 <div class="seg" id="tf"><button type="button" data-t="D">D</button><button type="button" data-t="W">W</button><button type="button" data-t="M">M</button></div>
 <select id="ctype" title="Chart type"><option value="candle_solid">Candles</option><option value="candle_up_stroke">Hollow</option><option value="ohlc">OHLC bars</option><option value="hlc" selected>HLC bars</option><option value="area">Line</option></select>
 <div class="seg" id="rng"></div>
 <div class="ind" id="indwrap">
  <button type="button" id="indbtn" class="on" aria-expanded="false" title="Indicators (0)"><span class="fx" aria-hidden="true">f<sub>x</sub></span></button>
  <div class="indpanel" id="indpanel">
   <div class="indsec">
    <div class="hd">Moving averages</div>
    <div id="smaRows"></div>
    <div class="addsma">
     <input id="smaPeriod" type="number" min="2" max="500" step="1" placeholder="Period">
     <input id="smaColor" type="color" value="#0ea5e9" title="SMA color">
     <select id="smaWidth" title="SMA line thickness">
      <option value="1">1px</option><option value="1.5" selected>1.5px</option><option value="2">2px</option><option value="2.5">2.5px</option><option value="3">3px</option><option value="4">4px</option><option value="5">5px</option>
     </select>
     <select id="smaPattern" title="SMA line pattern">
      <option value="solid" selected>Solid</option><option value="dash">Dashed</option><option value="dot">Dotted</option>
     </select>
     <button type="button" id="smaAdd">Add SMA</button>
    </div>
   </div>
   <div class="isep"></div>
   <div class="indsec">
    <div class="hd">Signals / overlays</div>
    <div class="irow"><label><input type="checkbox" id="i_cross" checked><span class="sw" style="background:#166534"></span>SMA 10/20 cross</label></div>
    <div class="irow"><label><input type="checkbox" id="i_ema1020" checked><span class="sw" style="background:#14532d"></span>EMA Cross 10/20</label></div>
    <div class="irow"><label><input type="checkbox" id="i_ema2050" checked><span class="sw" style="background:#1d4ed8"></span>EMA Cross 20/50</label></div>
    <div class="irow"><label><input type="checkbox" id="i_ema50200" checked><span class="sw" style="background:#7f1d1d"></span>EMA Cross 50/200</label></div>
    <div class="irow"><label><input type="checkbox" id="i_rs" checked><span class="sw" style="background:#16a34a"></span>RS line</label></div>
    <div class="irow"><label><input type="checkbox" id="i_vcp" checked><span class="sw" style="background:#0891b2"></span>VCP pivot boxes</label></div>
    <div class="irow"><label><input type="checkbox" id="i_base" checked><span class="sw" style="background:#3b82f6"></span>Base markers</label></div>
    <div class="irow"><label><input type="checkbox" id="i_darvas" checked><span class="sw" style="background:#8b5cf6"></span>Darvas boxes</label></div>
    <div class="irow" style="gap:6px"><label style="flex:1"><input type="checkbox" id="i_atrext"><span class="sw" style="background:#059669"></span>ATR% extension from MA</label><button type="button" id="atrext_info" title="About ATR% Multiple from MA — click for uses" aria-label="About ATR% Multiple from MA" aria-expanded="false" style="width:18px;height:18px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--muted);font:700 10px Inter,system-ui,sans-serif;line-height:1;cursor:pointer;padding:0;flex:0 0 18px">i</button></div>
    <div class="atrext-help" id="atrextHelp" style="display:none">
      <div class="ah-h">ATR% Multiple from MA — how to use</div>
      <div class="ah-r"><b>Formula (14 ATR, 50 SMA):</b><br><code>ATR Mult = % from MA ÷ ATR%</code><br><span class="ah-dim">i.e. ((Close − SMA50) / SMA50) ÷ (ATR14 / Close). ATR uses Wilder (RMA) smoothing.</span></div>
      <div class="ah-r"><b>Labels on chart:</b><br><b class="g">Green number above bar</b> = <code>≥ 10×</code> above SMA50 (stretched up).<br><b class="r">Red number below bar</b> = <code>≤ −4×</code> below SMA50 (shows magnitude).</div>
      <div class="ah-r"><b>Why use it:</b> Normalizes stretch by volatility, so you compare extension fairly across calm and volatile stocks — a +20% move on a quiet stock is far more extreme than on a high-ATR stock.</div>
      <div class="ah-r"><b>Uses:</b><br>• <b>Book partial profits / trim:</b> 7–10×+ above MA is extended; &gt;10× is highly extended — avoid fresh late entries and consider scaling out.<br>• <b>Avoid chasing:</b> Skip entries at extreme multiples; wait for a pullback toward the MA or a new base.<br>• <b>Downside context:</b> −4× or lower flags an unusually sharp drop below the MA (context only, not an automatic buy).</div>
      <div class="ah-dim">Tip: Hover any bar to see its exact ATR Mult, ATR% and % from MA in the info box. Extension ≠ immediate reversal — strong uptrends can stay extended, so use with Stage / RS / bases. Computed on the active timeframe (D/W/M). Stock thresholds 10×/4× (not ETF 7×).</div>
    </div>
   </div>
<div class="isep"></div>
   <div class="indsec" id="stageSec">
    <div class="irow" style="gap:6px"><label style="flex:1"><input type="checkbox" id="i_stagec"><span class="sw" style="background:#2563eb"></span>Stage Dotted SMA 150</label><button type="button" id="stage_info" title="About Weinstein Stage (our Stage rule)" aria-label="About Weinstein Stage" aria-expanded="false" style="width:18px;height:18px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--muted);font:700 10px Inter,system-ui,sans-serif;line-height:1;cursor:pointer;padding:0;flex:0 0 18px">i</button></div>
    <div class="atrext-help" id="stageHelp" style="display:none">
<div class="ah-h">Our scanner Stage formula — applied to every day</div><div class="ah-r"><b>Reference MA:</b> 150-day SMA (~30-week MA). <b>Slope:</b> 150-SMA change over last <code>30</code> sessions; <code>±1%</code> = flat. <b>Prior slope:</b> 150-SMA change over the <code>80</code> sessions before that.</div><div class="ah-r"><b style="color:#16a34a">Stage 2 · Green:</b> Close &gt; SMA150 and slope &gt; +1%.<br><b style="color:#dc2626">Stage 4 · Red:</b> Close &lt; SMA150 and (slope &lt; −1% or Close &gt;20% below SMA150).<br><b style="color:#2563eb">Stage 1 · Blue:</b> otherwise, prior slope &lt; −1% (or prior flat &amp; price in lower 50% of 52w range).<br><b style="color:#d97706">Stage 3 · Orange:</b> otherwise, prior slope &gt; +1% (or prior flat &amp; price in upper 50% of 52w range).</div><div class="ah-r"><b>History &amp; warmup:</b> Each bar is classified using only data available on that day (no future leak). First ~260 sessions are warmup (<code>0</code>) and have no stage color. On <b>W/M</b> bars show the daily stage as of that bar’s last trading day — <b>D is cleanest</b>. Header <i>Stage</i> pill is from the saved scanner date; chart colors &amp; hover use each bar’s own date.</div><div class="ah-r"><b>Stage-colored Dotted SMA 150:</b><br><b>Candles keep their 100% original colors</b> (normal green/red bars or candles — never recolored by stage). The <b>SMA 150 dotted line</b> is what takes stage colors: <b style="color:#2563eb">Blue = S1 Basing</b>, <b style="color:#16a34a">Green = S2 Advancing</b>, <b style="color:#d97706">Orange = S3 Topping</b>, <b style="color:#dc2626">Red = S4 Declining</b> (stays purple only during the first ~260 warmup days). Small diamonds <b>on the dotted line</b> mark exact days the stage changed.</div><div class="ah-r"><b>Default ON indicators:</b> SMA 10/20/50/200, EMA Cross 10/20, EMA Cross 20/50, EMA Cross 50/200, VCP Pivot Box, Darvas Box, Base Marker and Stage Dotted SMA 150 - with original candle colors and an auto-fit price scale (tight symmetric margins, never stretched down to 0). <b>Your indicators stay on across stocks:</b> <b>any indicator, overlay, or SMA you turn on or off stays that way when you change stock/symbol</b> (and on reload). Chart type (HLC / candles) is also kept, and candle colors stay original. Turning Stage OFF hides the dotted line and restores your prior settings. Hover any bar (or check top-left legend) for its Stage.</div><div class="ah-dim">Browser-only calculation on already-loaded chart bars. Never changes scanner Stage, scores, scans or portfolios. Default ON.</div>
    </div>
   </div>
   <div class="isep"></div>
   <div class="indsec">
    <div class="hd">Volume</div>
    <div class="vmode" id="vmode">
     <button type="button" data-v="off">Off</button>
     <button type="button" data-v="vol">Volume</button>
     <button type="button" data-v="hve" class="on">HVE/HVY/HVQ</button>
    </div>
     <div class="irow" style="margin-top:6px"><label><input type="checkbox" id="i_ad"><span class="sw" style="background:#0d9488"></span>A/D Rating (est.) · 13W pane</label></div>
   </div>
  </div>
 </div>
 <button type="button" id="fundbtn" class="iconbtn" title="Fundamentals" aria-label="Fundamentals"><svg viewBox="0 0 24 24" aria-hidden="true" style="width:13px;height:13px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;display:block"><path d="M4 20h16"/><path d="M7 16V9"/><path d="M12 16V5"/><path d="M17 16v-7"/></svg></button>
</div>
<div id="chips">
 <button type="button" id="fsbtn" class="fsbtn" aria-pressed="false" title="Full screen" aria-label="Full screen"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3H3v5"/><path d="M16 3h5v5"/><path d="M8 21H3v-5"/><path d="M16 21h5v-5"/></svg></button>
</div>
</div>
<div id="wrap">
<div id="tools" class="tools" title="Optional drawing tools. Right-click a drawing to delete it.">
  <button type="button" id="tdraw" title="Open or close drawing tools" aria-label="Drawing tools" aria-expanded="false"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/></svg></button>
  <div id="toolpanel">
    <button type="button" data-tool="trend" title="Trend line — click start and end">╱ Trend line</button>
    <button type="button" data-tool="ray" title="Ray — click start and direction">⟍ Ray</button>
    <button type="button" data-tool="hline" title="Horizontal line — click once">━ Horizontal line</button>
    <button type="button" data-tool="vline" title="Vertical line — click once">│ Vertical line</button>
    <button type="button" data-tool="channel" title="Parallel channel — click two edges and width">∥ Parallel channel</button>
    <button type="button" data-tool="arrow" title="Arrow — click start and end">↗ Arrow</button>
    <button type="button" data-tool="rect" title="Rectangle — click two corners">▭ Rectangle</button>
    <span class="tsep"></span>
    <button type="button" data-tool="text" title="Text — click to place">T Text</button>
    <button type="button" data-tool="price" title="Price label — click to place">⌁ Price label</button>
    <button type="button" data-tool="callout" title="Callout — click to place">▣ Callout</button>
    <button type="button" data-tool="measure" title="Measure — click two points">% Measure</button>
    <button type="button" data-tool="daterange" title="Date range — click two dates">▤ Date range</button>
    <span class="tsep"></span>
    <button type="button" id="uundo" title="Undo (Ctrl+Z)">↶ Undo</button>
    <button type="button" id="uredo" title="Redo (Ctrl+Y)">↷ Redo</button>
    <button type="button" id="udel" title="Delete the last drawing (Delete key)">⌫ Delete</button>
    <button type="button" id="uclear" title="Clear all drawings on this symbol and timeframe">🧹 Clear all</button>
    <button type="button" id="uhide" title="Hide or show your drawings">🙈 Hide drawing</button>
  </div>
</div>
<div id="lg"></div><div id="hinfo"></div><div id="chart"></div></div>
<div id="ft"></div>
<script src="__KLINE_SRC__"></script>
<script>
const P=__PAYLOAD__;
  var symTxt=document.getElementById('symtxt'); if(symTxt&&P.symbol) symTxt.textContent=P.symbol;
const I=P.info||null;
const $=id=>document.getElementById(id);
const SPANS={D:{'3M':63,'6M':126,'1Y':252,'2Y':504,'5Y':1260},W:{'3M':13,'6M':26,'1Y':52,'2Y':104,'5Y':260},M:{'3M':3,'6M':6,'1Y':12,'2Y':24,'5Y':60}};
const RLIST=['3M','6M','1Y','2Y','5Y'],PERIOD={D:'day',W:'week',M:'month'};
/* --- INDICATOR MENU START (rollback-safe) --- */
const SMA_DEFAULTS=[
  {n:10,on:true,color:'#ef4444',width:1.5,pattern:'solid',id:'sma10',builtin:true},
  {n:20,on:true,color:'#16a34a',width:1.5,pattern:'solid',id:'sma20',builtin:true},
  {n:50,on:true,color:'#2563eb',width:1.5,pattern:'solid',id:'sma50',builtin:true},
  {n:150,on:true,color:'#000000',width:1.5,pattern:'solid',id:'sma150',builtin:true},
  {n:200,on:true,color:'#eab308',width:1.5,pattern:'solid',id:'sma200',builtin:true}
];
const SMA_WIDTHS=['1','1.5','2','2.5','3','4','5'];
const SMA_PATTERNS=[['solid','Solid'],['dash','Dashed'],['dot','Dotted']];
let smaDefs=SMA_DEFAULTS.map(x=>Object.assign({},x));
const on={vol:false,hve:false,rs:false,vcp:true,base:true,darvas:true,cross:false,ema1020:true,ema2050:true,ema50200:true,ad:false,atrext:false,stagec:true}; // default ON: SMA 10/20/50/200, EMA crosses, VCP, Darvas, Base, Stage SMA 150
function activeSmas(){return smaDefs.filter(d=>d.on);}
function indCount(){let n=activeSmas().length; if(on.cross)n++; if(on.ema1020)n++; if(on.ema2050)n++; if(on.ema50200)n++; if(on.rs)n++; if(on.vcp)n++; if(on.base)n++; if(on.darvas)n++; if(on.vol||on.hve)n++; if(on.ad)n++; if(on.atrext)n++; if(on.stagec)n++; return n;}
function syncIndCount(){const n=indCount(); const el=$('indcount'); if(el) el.textContent='('+n+')'; const b=$('indbtn'); if(b){ b.classList.toggle('on',n>0); b.title='Indicators ('+n+')'; b.setAttribute('aria-label','Indicators ('+n+')'); } }
function smaDashValue(pattern){
  if(pattern==='dash') return [5,4];
  if(pattern==='dot') return [1,3];   // KLineChart supports solid/dashed; dotted is a dash pattern
  return [2,2];
}
function smaLineStyles(def){
  const width=Math.max(1,Math.min(6,Number(def.width)||1.5));
  const pattern=def.pattern||'solid';
  return {lines:[{color:def.color||'#2563eb',size:width,style:pattern==='solid'?'solid':'dashed',smooth:false,dashedValue:smaDashValue(pattern)}]};
}
function applySmaDef(def){
  const id='sma_'+def.id;
  // remove existing
  try{ chart.removeIndicator({id:id, paneId:'candle_pane'}); }catch(e){}
  try{ chart.removeIndicator({name:'MA', id:id}); }catch(e){}
  if(!def.on) return;
  try{
    chart.createIndicator({id:id, name:'MA', calcParams:[Number(def.n)], paneId:'candle_pane', createTooltipDataSource:BLANK,
      styles:smaLineStyles(def)
    }, true);
  }catch(e){
    try{ chart.createIndicator({name:'MA', calcParams:[Number(def.n)], paneId:'candle_pane', createTooltipDataSource:BLANK,
      styles:smaLineStyles(def)
    }, true); }catch(e2){}
  }
}
function syncSmas(){smaDefs.forEach(applySmaDef); syncIndCount();}
function renderSmaRows(){
  const box=$('smaRows'); if(!box) return;
  box.innerHTML=smaDefs.map((d)=>{
    const del = d.builtin?'' : '<button type="button" class="del" data-del-sma="'+esc(d.id)+'" title="Remove">x</button>';
    const wOpts=SMA_WIDTHS.map(v=>'<option value="'+v+'"'+(String(Number(d.width||1.5))===v?' selected':'')+'>'+v+'px</option>').join('');
    const pOpts=SMA_PATTERNS.map(p=>'<option value="'+p[0]+'"'+((d.pattern||'solid')===p[0]?' selected':'')+'>'+p[1]+'</option>').join('');
    return '<div class="irow"><label><input type="checkbox" data-sma="'+esc(d.id)+'"'+(d.on?' checked':'')+'>'+
      '<span class="sw" style="background:'+esc(d.color)+'"></span>SMA '+esc(d.n)+'</label>'+
      '<span class="smaCtrl">'+
        '<input type="color" data-sma-color="'+esc(d.id)+'" value="'+esc(d.color)+'" title="Color">'+
        '<select data-sma-width="'+esc(d.id)+'" title="Line thickness">'+wOpts+'</select>'+
        '<select data-sma-pattern="'+esc(d.id)+'" title="Line pattern">'+pOpts+'</select>'+del+
      '</span></div>';
  }).join('');
  box.querySelectorAll('input[data-sma]').forEach(cb=>cb.addEventListener('change',()=>{
    const d=smaDefs.find(x=>x.id===cb.dataset.sma); if(!d) return; d.on=cb.checked; applySmaDef(d); legend(); hideHinfo(); syncIndCount(); persistSettings();
  }));
  box.querySelectorAll('input[data-sma-color]').forEach(cp=>cp.addEventListener('input',()=>{
    const d=smaDefs.find(x=>x.id===cp.dataset.smaColor); if(!d) return; d.color=cp.value; if(d.on){ applySmaDef(d); } legend(); hideHinfo(); persistSettings();
  }));
  box.querySelectorAll('select[data-sma-width]').forEach(sel=>sel.addEventListener('change',()=>{
    const d=smaDefs.find(x=>x.id===sel.dataset.smaWidth); if(!d) return; d.width=Number(sel.value)||1.5; if(d.on){ applySmaDef(d); } legend(); hideHinfo(); persistSettings();
  }));
  box.querySelectorAll('select[data-sma-pattern]').forEach(sel=>sel.addEventListener('change',()=>{
    const d=smaDefs.find(x=>x.id===sel.dataset.smaPattern); if(!d) return; d.pattern=sel.value||'solid'; if(d.on){ applySmaDef(d); } legend(); hideHinfo(); persistSettings();
  }));
  box.querySelectorAll('[data-del-sma]').forEach(btn=>btn.addEventListener('click',()=>{
    const id=btn.dataset.delSma; const d=smaDefs.find(x=>x.id===id); if(!d) return; d.on=false; applySmaDef(d); smaDefs=smaDefs.filter(x=>x.id!==id); renderSmaRows(); legend(); hideHinfo(); syncIndCount(); persistSettings();
  }));
}
/* --- INDICATOR MENU END --- */
const DRAW_GID='mpDraw';
const TOOLS={
  trend:{name:'segment',styles:{line:{color:'#f59e0b',size:1.8}}},
  ray:{name:'rayLine',styles:{line:{color:'#f59e0b',size:1.7}}},
  hline:{name:'horizontalStraightLine',styles:{line:{color:'#f59e0b',size:1.3,style:'dashed',dashedValue:[4,3]},text:{color:'#f59e0b'}}},
  vline:{name:'verticalStraightLine',styles:{line:{color:'#8b5cf6',size:1.3,style:'dashed',dashedValue:[4,3]},text:{color:'#8b5cf6'}}},
  channel:{name:'parallelStraightLine',styles:{line:{color:'#0ea5e9',size:1.4}}},
  arrow:{name:'mpArrow'},
  rect:{name:'mpRect'},
  text:{name:'mpText'},
  price:{name:'mpPrice'},
  callout:{name:'mpCallout'},
  measure:{name:'mpMeasure'},
  daterange:{name:'mpDateRange'}
};
const NEED={segment:2,rayLine:2,horizontalStraightLine:1,verticalStraightLine:1,parallelStraightLine:3,
  mpArrow:2,mpRect:2,mpText:1,mpPrice:1,mpCallout:2,mpMeasure:2,mpDateRange:2};
const needPts=n=>NEED[n]||1;
let chart=null,tf='D',rng=RLIST.includes(P.range)?P.range:'1Y',chartType='hlc',viewMode='range',savedBarSpace=null,data=P.bars,dark=false,rsBase=0,pal={};
let drawHidden=false,activeTool=null,hist=[],future=[],lastSnap='';

/* --- PERSISTENT CHART SETTINGS START (rollback-safe) --- */
const SETTINGS_KEY='mpChartSettings:v2';
function loadSettings(){ try{ const v=JSON.parse(localStorage.getItem(SETTINGS_KEY)||'null'); return (v&&typeof v==='object')?v:{}; }catch(e){ return {}; } }
function saveSettings(patch){ try{ const cur=loadSettings(); localStorage.setItem(SETTINGS_KEY, JSON.stringify(Object.assign({},cur,patch||{}))); }catch(e){} }
function normSmaDef(d,fallback){
  const n=Math.round(Number(d&&d.n));
  if(!Number.isFinite(n)||n<2||n>500) return null;
  const id=String((d&&d.id)||((fallback&&fallback.id)||('sma'+n)));
  const color=(d&&typeof d.color==='string'&&/^#([0-9a-fA-F]{3,8})$/.test(d.color))?d.color:((fallback&&fallback.color)||'#2563eb');
  const width=[1,1.5,2,2.5,3,4,5].includes(Number(d&&d.width))?Number(d.width):((fallback&&fallback.width)||1.5);
  const pattern=['solid','dash','dot'].includes(d&&d.pattern)?d.pattern:((fallback&&fallback.pattern)||'solid');
  return {n:n,on:!!(d&&d.on),color:color,width:width,pattern:pattern,id:id,builtin:!!(d&&d.builtin)||!!(fallback&&fallback.builtin)};
}
function currentSettings(){
  const _so=on, _sd=smaDefs;
  let bs=null; try{ bs=(chart&&chart.getBarSpace)?chart.getBarSpace().bar:null; }catch(e){}
  const zbs=(viewMode==='zoom'&&Number.isFinite(Number(savedBarSpace)))?Number(savedBarSpace):bs;
  return {
    tf:tf, rng:rng, chartType:chartType||'hlc', viewMode:viewMode||'range',
    barSpace:(Number.isFinite(Number(zbs))?Number(zbs):null),
    on:{vol:!!_so.vol,hve:!!_so.hve,rs:!!_so.rs,vcp:!!_so.vcp,base:!!_so.base,darvas:!!_so.darvas,cross:!!_so.cross,ema1020:!!_so.ema1020,ema2050:!!_so.ema2050,ema50200:!!_so.ema50200,ad:!!_so.ad,atrext:!!_so.atrext,stagec:!!on.stagec},
    smaDefs:_sd.map(d=>({n:Number(d.n),on:!!d.on,color:d.color,width:Number(d.width)||1.5,pattern:d.pattern||'solid',id:d.id,builtin:!!d.builtin}))
  };
}
function persistSettings(){ saveSettings(currentSettings()); }
(function applySavedSettings(){
  const sv=loadSettings();
  if(Object.prototype.hasOwnProperty.call(sv,'smaDefs') && Array.isArray(sv.smaDefs)){
    const merged=[],seen=new Set();
    sv.smaDefs.forEach(d=>{
      const fb=SMA_DEFAULTS.find(x=>x.id===(d&&d.id)) || SMA_DEFAULTS.find(x=>x.n===Number(d&&d.n));
      const nd=normSmaDef(d,fb);
      if(!nd||seen.has(nd.id)) return;
      seen.add(nd.id); merged.push(nd);
    });
    smaDefs=merged;
  }
  if(sv.on&&typeof sv.on==='object'){
    ['vol','hve','rs','vcp','base','darvas','cross','ema1020','ema2050','ema50200','ad','atrext','stagec'].forEach(k=>{ if(typeof sv.on[k]==='boolean') on[k]=sv.on[k]; });
    if(on.vol&&on.hve) on.hve=false;
  }
  if(['D','W','M'].includes(sv.tf)) tf=sv.tf;
  rng='1Y'; // default visible window 1Y on fresh chart open (range buttons still work live)
  if(['candle_solid','candle_up_stroke','ohlc','hlc','area'].includes(sv.chartType)) chartType=sv.chartType;
  viewMode='range'; savedBarSpace=null;
  data=aggregate(tf);
})();
/* --- PERSISTENT CHART SETTINGS END --- */
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fmt=v=>v==null?'–':Number(v).toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
const sgn=(v,d=1)=>(v>=0?'+':'−')+Math.abs(v).toFixed(d);
function adGradeJS(sv){sv=Math.max(-100,Math.min(100,Math.round(Number(sv))));return sv>=55?'A+':sv>=45?'A':sv>=35?'A-':sv>=25?'B+':sv>=15?'B':sv>=5?'B-':sv>=0?'C+':sv>=-5?'C':sv>=-10?'C-':sv>=-15?'D+':sv>=-20?'D':sv>=-30?'D-':'E';}
function adBucketJS(g){g=String(g||'');return (g[0]==='A'||g[0]==='B')?'Good':(g[0]==='C'?'Fair':'Poor');}
function adRHE(x){const f=Math.floor(x),d=x-f;return d>0.5?f+1:d<0.5?f:(f%2===0?f:f+1);}
let _adDailyCache=null;
function adDailyResults(){
  if(_adDailyCache&&_adDailyCache.bars===P.bars)return _adDailyCache;
  const list=P.bars||[],n=list.length;
  const c=new Float64Array(n),h=new Float64Array(n),l=new Float64Array(n),v=new Float64Array(n);
  for(let i=0;i<n;i++){const b=list[i]||{};c[i]=Number(b.close);h[i]=Number(b.high);l[i]=Number(b.low);v[i]=Number(b.volume);}
  const pRaw=new Float64Array(n).fill(NaN),pSm=new Float64Array(n).fill(NaN),wBase=new Float64Array(n).fill(NaN);
  for(let i=0;i<n;i++){
    if(i>0){const pc=c[i-1];if(Number.isFinite(pc)&&pc>0&&Number.isFinite(v[i])&&v[i]>0&&Number.isFinite(c[i])){
      const inter=Math.max(-1,Math.min(1,((c[i]/pc)-1)/0.04));
      const hl=h[i]-l[i];
      const clv=(!Number.isFinite(hl)||hl===0)?0:Math.max(-1,Math.min(1,((c[i]-l[i])-(h[i]-c[i]))/hl));
      pRaw[i]=0.5*inter+0.5*clv;
    }}
  }
  let e=NaN;
  for(let i=0;i<n;i++){const x=pRaw[i];if(Number.isNaN(x)){pSm[i]=e;}else{e=Number.isNaN(e)?x:(0.5*x+0.5*e);pSm[i]=e;}}
  for(let i=0;i<n;i++){
    let sum=0,cnt=0;
    for(let j=Math.max(0,i-20);j<i;j++){const vv=v[j];if(!Number.isNaN(vv)){sum+=vv;cnt++;}}
    const v20=cnt>=5?sum/cnt:NaN;
    const rv=v[i]/v20;
    if(!Number.isNaN(rv)&&Number.isFinite(rv)&&rv>0)wBase[i]=Math.pow(Math.min(rv,3),0.25);
  }
  const res=new Array(n),byTs=new Map();
  for(let t=0;t<n;t++){
    const t0=Math.max(0,t-62);
    let den=0,num=0,cnt=0;
    for(let idx=t0;idx<=t;idx++){
      const p=pSm[idx],w=wBase[idx];
      if(Number.isNaN(p)||Number.isNaN(w))continue;
      cnt++;
      const dec=Math.pow(0.5,(t-idx)/63);
      den+=w*dec;num+=p*w*dec;
    }
    let sv=null;
    if(cnt>=20&&den>0){
      const fpv=num/den,diff=fpv-(-0.030);
      const raw=(diff>=0?440:195)*diff;
      sv=Math.max(-100,Math.min(100,adRHE(raw)));
    }
    const grade=sv==null?null:adGradeJS(sv),bucket=grade==null?null:adBucketJS(grade);
    const item={score:sv,grade:grade,bucket:bucket};
    res[t]=item;
    const ts=list[t]&&list[t].timestamp;
    if(ts!=null)byTs.set(Number(ts),item);
  }
  _adDailyCache={bars:P.bars,res:res,byTs:byTs};
  return _adDailyCache;
}
function adForList(kLineDataList){
  const c=adDailyResults();
  return (kLineDataList||[]).map(k=>{
    const r=(k&&k.timestamp!=null)?c.byTs.get(Number(k.timestamp)):null;
    return r?{score:r.score,grade:r.grade,bucket:r.bucket}:{score:null};
  });
}
/* Dates: weekday + DD-MM-YYYY (e.g. Mon 07-12-2026), always in IST. */
const DOW=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'],MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const p2=n=>String(n).padStart(2,'0');
const istParts=ts=>{const d=new Date(Number(ts)+330*60000);return {y:d.getUTCFullYear(),m:d.getUTCMonth(),d:d.getUTCDate(),w:d.getUTCDay()};};
const fmtTs=ts=>{const p=istParts(ts);return DOW[p.w]+' '+p2(p.d)+'-'+p2(p.m+1)+'-'+p.y;};
const fmtISO=s=>{const m=String(s==null?'':s).match(/^(\d{4})-(\d{2})-(\d{2})/);if(!m)return String(s==null?'':s);
  const d=new Date(Date.UTC(+m[1],+m[2]-1,+m[3]));return DOW[d.getUTCDay()]+' '+m[3]+'-'+m[2]+'-'+m[1];};

/* ---------- header ---------- */
function header(){
  if(!I){$('hd').style.display='none';return;}
  const up=I.change>=0,st=String(I.stage||''),sn=parseInt((st.match(/\d/)||[0])[0]);
  const sc={1:'#64748b',2:'#15803d',3:'#d97706',4:'#dc2626'}[sn]||'#64748b';
  let r2='<div class="r"><span class="px">'+fmt(I.price).replace(/\.00$/,'')+'</span><span class="chg '+(up?'up':'dn')+'">'+sgn(I.change,2)+'%<span class="asof">'+(I.asOf?' on '+esc(fmtISO(I.asOf)):'')+'</span></span>';
  if(I.rs!=null)r2+='<span class="lab">RS</span><span class="pill solid" style="--c:#15803d">'+I.rs+'</span>'+(I.rsChange?'<span class="rsd '+(I.rsChange>0?'up':'dn')+'">'+(I.rsChange>0?'+':'')+I.rsChange+'</span>':'');
  if(I.ttScore!=null)r2+='<span class="pill'+(I.ttPass?' solid':'')+'" style="--c:'+(I.ttPass?'#059669':'#d97706')+'" title="Minervini Trend Template: 8 price/volume conditions. All 8 must pass.">TT '+I.ttScore+'/8'+(I.ttPass?' ✓':'')+'</span>';
  if(I.adScore!=null&&Number.isFinite(Number(I.adScore))){const s=Math.round(Number(I.adScore)),g=adGradeJS(s),b=adBucketJS(g),c=b==='Good'?'#15803d':(b==='Fair'?'#b45309':'#dc2626');r2+='<span class="pill solid" style="--c:'+c+'" title="A/D Rating (est.): '+b+' · '+g+' (score '+s+' of -100 to +100). MarketPulse estimate from price/volume; not MarketSmith.">A/D (est.): '+b+' · '+g+' ('+s+')</span>';}
  if(st)r2+='<span class="pill solid" style="--c:'+sc+'">'+esc(st)+'</span>';
  if(I.vcpPivot!=null)r2+='<span class="pill" style="--c:#0891b2" title="VCP pivot from the scan: the high of the last tightening pullback. It can be lower than the chart Base history pivot, which is the broader base high.">'+
    '<span class="long">VCP pivot </span>'+fmt(I.vcpPivot).replace(/\.00$/,'')+(I.vcpContractions?'<span class="sn"> · '+esc(I.vcpContractions)+'</span>':'')+'</span>';
  if(I.sectorStrength!=null)r2+='<span class="pill" style="--c:#7c3aed" title="Sector strength score (1-99): blended median RS, share of RS>=80 leaders and Trend Template pass rate."><span class="long">Sector strength </span>Sec '+I.sectorStrength+'</span>';
  if(I.sectorBadge)r2+='<span class="pill" style="--c:#2563eb" title="'+esc(I.sector||'')+'">'+esc(I.sectorBadge)+(I.sector?'<span class="sn"> · '+esc(I.sector)+'</span>':'')+'</span>';
  if(I.rsPeriods&&I.rsPeriods.length)r2+='<span class="rsp"><span class="lab">RS Δ<span class="long"> vs '+esc(I.benchmark||'index')+'</span></span>'+
    I.rsPeriods.map(p=>'<span class="k">'+p[0]+'</span><b class="'+(p[1]==null?'':p[1]>=0?'up':'dn')+'">'+(p[1]==null?'–':sgn(p[1],1)+'%')+'</b>').join('')+'</span>';
  r2+='</div>';
  $('hd').innerHTML=r2;
}

/* --- STAGE DOTTED SMA 150 START (browser-only, additive — never touches scanner Stage) --- */

/* --- STAGE DOTTED SMA 150 CORE (our scanner Stage formula, browser-only, additive) --- */
const STAGE_NAMES_JS={1:'Stage 1 · Basing',2:'Stage 2 · Advancing',3:'Stage 3 · Topping',4:'Stage 4 · Declining'};
const STAGE_WORD_JS={1:'Basing',2:'Advancing',3:'Topping',4:'Declining'};
function stageColor(s){
  const L={1:'#2563eb',2:'#16a34a',3:'#d97706',4:'#dc2626'},D={1:'#60a5fa',2:'#4ade80',3:'#fbbf24',4:'#f87171'};
  return (dark?D:L)[s]||'#64748b';
}
function stageBandColor(s){return {1:'#2563eb',2:'#16a34a',3:'#d97706',4:'#dc2626'}[s]||'#64748b';}
let _stageDailyCache=null;
function stageDaily(){
  const bars=P.bars||[];
  if(_stageDailyCache&&_stageDailyCache.bars===bars&&_stageDailyCache.n===bars.length)return _stageDailyCache;
  const n=bars.length,c=new Float64Array(n),sma=new Float64Array(n).fill(NaN);
  for(let i=0;i<n;i++)c[i]=Number(bars[i].close);
  for(let i=149;i<n;i++){let s=0;for(let j=i-149;j<=i;j++)s+=c[j];sma[i]=s/150;}
  const st=new Uint8Array(n),byTs=new Map(),tsArr=new Float64Array(n);
  const K=30,PRIOR=80,FLAT=0.01,S4D=0.20;
  for(let i=0;i<n;i++){
    tsArr[i]=bars[i]&&bars[i].timestamp!=null?Number(bars[i].timestamp):0;
    const m0=sma[i],mk=i>=K?sma[i-K]:NaN,mp=i>=K+PRIOR?sma[i-K-PRIOR]:NaN;
    if(!Number.isFinite(m0)||!Number.isFinite(mk)||!Number.isFinite(mp)){
      st[i]=0;if(tsArr[i])byTs.set(tsArr[i],0);continue;
    }
    const slope=m0/mk-1,prior=mk/mp-1,dist=c[i]/m0-1;
    let wmin=Infinity,wmax=-Infinity;
    for(let j=Math.max(0,i-251);j<=i;j++){const v=c[j];if(v<wmin)wmin=v;if(v>wmax)wmax=v;}
    const pos=wmax>wmin?(c[i]-wmin)/(wmax-wmin):NaN;
    let v=3;
    if(c[i]>m0&&slope>FLAT)v=2;
    else if(c[i]<m0&&(slope<-FLAT||dist<-S4D))v=4;
    else if(prior<-FLAT||(Math.abs(prior)<=FLAT&&pos<0.5))v=1;
    st[i]=v;if(tsArr[i])byTs.set(tsArr[i],v);
  }
  _stageDailyCache={bars,n,st,byTs,ts:tsArr};
  return _stageDailyCache;
}
function stageAtTs(ts){
  const d=stageDaily();if(!d.n||ts==null||!Number.isFinite(Number(ts)))return 0;
  const t=Number(ts);
  if(d.byTs.has(t))return d.byTs.get(t);
  let lo=0,hi=d.n-1,best=-1;
  while(lo<=hi){const m=(lo+hi)>>1;if(d.ts[m]<=t){best=m;lo=m+1;}else hi=m-1;}
  return best>=0?d.st[best]:0;
}
function stageForList(list){return (list||[]).map(k=>k&&k.timestamp!=null?stageAtTs(Number(k.timestamp)):0);}
function stageLegendTag(k){
  if(!k||typeof on==='undefined')return '';
  const active=!!on.stagec;
  if(!active)return '';
  const s=k.timestamp!=null?stageAtTs(Number(k.timestamp)):0;
  return s?'<span style="margin-left:8px;padding:1px 6px;border-radius:4px;font-weight:700;font-size:10.5px;color:#fff;background:'+stageBandColor(s)+'">'+STAGE_NAMES_JS[s]+'</span>':'<span style="margin-left:8px;opacity:.6;font-size:10.5px">Stage warmup</span>';
}
function stageHinfoRows(k){
  if(!k||typeof on==='undefined'||!on.stagec)return [];
  const s=k.timestamp!=null?stageAtTs(Number(k.timestamp)):0;
  return [['Stage',s?STAGE_NAMES_JS[s]:'– (warmup)',s?stageColor(s):'#64748b']];
}
function wrapStageIndsForOrder(){
  if(typeof IND==='undefined'||IND._stageWrapped)return;
  IND._stageWrapped=true;
  ['vol','hve','rs','ad'].forEach(k=>{
    const orig=IND[k]; if(typeof orig!=='function')return;
    IND[k]=function(){
      try{dropInd(k);}catch(e){}
      return orig.apply(this,arguments);
    };
  });
}
/* --- END WEINSTEIN STAGE HISTORY CORE --- */

/* --- STAGE DOTTED SMA 150: original candles + stage-colored dotted SMA 150 (browser-only) --- */
let _stagePrev=null;
const STAGE_FOCUS_PAUSE=['vol','hve','rs','cross','ad','atrext']; // extra panes/cross markers not in default ON set
const STAGE_DEFAULT_OVERLAYS=['vcp','base','darvas','ema1020','ema2050','ema50200'];
const STAGE_DEFAULT_SMAS=[10,20,50,150,200];
function applyPriceAutoFit(){
  if(!chart)return;
  try{
    chart.overrideYAxis({
      paneId:'candle_pane',
      gap:{top:18,bottom:18},
      createRange:({defaultRange})=>{
        const r=Object.assign({},defaultRange);
        let from=r.realFrom,to=r.realTo;
        if(!(Number.isFinite(from)||Number.isFinite(to))){return r;}
        if(!(to>from)){to=from+1;}
        const span=to-from;
        let h=400;
        try{const cp=chart.getDrawPaneById('candle_pane');const b=cp&&cp.getBounding();if(b&&b.height>0)h=b.height;}catch(e){}
        const bottomRate=18/h;
        // clamp so the post-gap bottom (from - span*bottomRate) is never negative
        if(from<span*bottomRate){from=span*bottomRate;}
        r.realFrom=from;r.realTo=to;r.realRange=to-from;r.range=to-from;
        r.displayFrom=from;r.displayTo=to;r.displayRange=to-from;
        return r;
      }
    });
  }catch(e){}
}
function stageSyncMenuChecks(){
  const m={i_cross:'cross',i_ema1020:'ema1020',i_ema2050:'ema2050',i_ema50200:'ema50200',i_rs:'rs',i_vcp:'vcp',i_base:'base',i_darvas:'darvas',i_ad:'ad',i_atrext:'atrext',i_stagec:'stagec'};
  Object.keys(m).forEach(id=>{const el=$(id);if(el)el.checked=!!on[m[id]];});
  document.querySelectorAll('#vmode button').forEach(b=>b.classList.toggle('on',b.dataset.v===(on.hve?'hve':(on.vol?'vol':'off'))));
}
function wrapSma150ForStage(){
  if(typeof applySmaDef!=='function'||window.__sma150Wrapped)return;
  window.__sma150Wrapped=true;
  const orig=applySmaDef;
  applySmaDef=function(def){
    if(on.stagec&&def&&Number(def.n)===150){
      const id='sma_'+def.id;
      try{chart.removeIndicator({id:id,paneId:'candle_pane'});}catch(e){}
      try{chart.removeIndicator({name:'MA',id:id});}catch(e){}
      return;
    }
    return orig.apply(this,arguments);
  };
}
function applyStageCandles(){
  if(!chart)return;
  wrapSma150ForStage();
  // Candles always keep their ORIGINAL up/down colors and native type (HLC or candle)
  const hlc=chartType==='hlc';
  try{chart.setStyles({candle:{type:hlc?'ohlc':chartType,bar:barStyle(hlc)}});}catch(e){}
  try{chart.removeIndicator({name:'MP_HLC'});}catch(e){}
  if(hlc){try{chart.createIndicator({name:'MP_HLC',paneId:'candle_pane',createTooltipDataSource:BLANK},true);}catch(e){}}
  // Remove native MA line(s) for SMA 150 — drawn instead by our stage-colored dotted line indicator
  try{smaDefs.forEach(d=>{if(Number(d.n)===150){chart.removeIndicator({id:'sma_'+d.id,paneId:'candle_pane'});chart.removeIndicator({name:'MA',id:'sma_'+d.id});}});}catch(e){}
  try{(chart.getIndicators({name:'MA'})||[]).forEach(mi=>{if(mi.calcParams&&Number(mi.calcParams[0])===150){try{chart.removeIndicator({id:mi.id,paneId:mi.paneId});}catch(e){}}});}catch(e){}
  try{chart.removeIndicator({name:'MP_STAGE_CANDLES'});}catch(e){}
  if(!on.stagec){applyPriceAutoFit();return;}
  try{chart.createIndicator({name:'MP_STAGE_CANDLES',paneId:'candle_pane',createTooltipDataSource:BLANK},true);}catch(e){}
  try{chart.resize();}catch(e){}
  applyPriceAutoFit();
}
function syncPaneIndsLive(){
  ['vol','hve','rs','ad','cross'].forEach(k=>{try{dropInd(k);}catch(e){}});
  try{chart.removeIndicator({name:'MP_AD_RATING'});}catch(e){}
  try{ if(on.vol) IND.vol(); }catch(e){}
  try{ if(on.hve) IND.hve(); }catch(e){}
  try{ if(on.rs) IND.rs(); }catch(e){}
  try{ if(on.cross) IND.cross(); }catch(e){}
  try{ if(on.ad) IND.ad(); }catch(e){}
}
function enterStageFocus(save,preserve){
  if(!chart)return;
  wrapSma150ForStage();
  on.stagec=true;
  if(preserve){
    // Symbol switch / reload while Stage Focus was already ON:
    // keep every indicator and SMA the user has enabled — never re-pause them.
    _stagePrev=null;
    let has150=false;
    smaDefs.forEach(d=>{if(Number(d.n)===150){has150=true;d.on=true;}});
    if(!has150)smaDefs.push({n:150,on:true,color:'#8b5cf6',width:2.5,pattern:'dot',id:'sma150_stagefocus',builtin:false});
  }else{
    // Fresh Focus entry: snapshot prior settings, then apply the default ON indicator set.
    _stagePrev={on:Object.assign({},on),smaDefs:smaDefs.map(d=>Object.assign({},d))};
    STAGE_FOCUS_PAUSE.forEach(k=>{on[k]=false;});
    STAGE_DEFAULT_OVERLAYS.forEach(k=>{on[k]=true;});
    smaDefs.forEach(d=>{d.on=STAGE_DEFAULT_SMAS.includes(Number(d.n));});
    STAGE_DEFAULT_SMAS.forEach(n=>{if(!smaDefs.some(d=>Number(d.n)===n)){const fb=SMA_DEFAULTS.find(x=>Number(x.n)===n);if(fb)smaDefs.push(Object.assign({},fb));}});
    smaDefs.forEach(d=>{if(Number(d.n)===150){d.color='#8b5cf6';d.width=2.5;d.pattern='dot';}});
  }
  syncPaneIndsLive();
  try{chart.removeOverlay({groupId:'mpAtrExt'});}catch(e){}
  renderSmaRows();syncSmas();
  drawBases();drawVcp();drawDarvas();drawEmaCross();drawAtrExt();
  if($('ctype')){$('ctype').disabled=false;$('ctype').title='Chart type — candles keep original colors';}
  applyStageCandles();
  stageSyncMenuChecks();legend();hideHinfo();syncIndCount();
  try{chart.resize();}catch(e){}
  persistSettings();
}
function exitStageFocus(save){
  on.stagec=false;
  if(_stagePrev){
    Object.keys(_stagePrev.on).forEach(k=>{if(k!=='stagec')on[k]=_stagePrev.on[k];});
    smaDefs=_stagePrev.smaDefs.map(d=>Object.assign({},d));
    _stagePrev=null;
  }else{
    // Restore native SMA 150 default style if it still carries the Focus dot style
    const fb=(typeof SMA_DEFAULTS!=='undefined'?SMA_DEFAULTS:[]).find(x=>Number(x.n)===150);
    if(fb)smaDefs.forEach(d=>{if(Number(d.n)===150&&d.pattern==='dot'){d.color=fb.color;d.width=fb.width;d.pattern=fb.pattern;}});
  }
  try{chart.removeIndicator({name:'MP_STAGE_CANDLES'});}catch(e){}
  syncPaneIndsLive();
  renderSmaRows();syncSmas();
  drawBases();drawVcp();drawDarvas();drawEmaCross();drawAtrExt();
  if($('ctype')){$('ctype').disabled=false;$('ctype').title='Chart type';}
  setType(chartType,false);
  stageSyncMenuChecks();legend();hideHinfo();syncIndCount();
  try{chart.resize();}catch(e){}
  applyPriceAutoFit();
  if(save)persistSettings();
}
const STAGE_CANDLES_REG=function(){
  try{klinecharts.registerIndicator({name:'MP_STAGE_CANDLES',shortName:'Stage SMA150',series:'price',precision:2,figures:[],calc:l=>l.map(()=>({})),createTooltipDataSource:BLANK,
    draw:({ctx,chart:c,xAxis,yAxis})=>{
      const list=c.getDataList(),vr=c.getVisibleRange();if(!list.length||!vr)return false;
      const st=stageForList(list),n=list.length;
      const N=150,sma=new Float64Array(n).fill(NaN);let sum=0;
      for(let i=0;i<n;i++){
        sum+=Number(list[i].close)||0;
        if(i>=N)sum-=Number(list[i-N].close)||0;
        if(i>=N-1)sma[i]=sum/N;
      }
      const from=Math.max(0,vr.from-2),to=Math.min(n,vr.to+2);
      const d150=(typeof smaDefs!=='undefined'?smaDefs:[]).find(d=>Number(d.n)===150);
      const lineOn=!d150||!!d150.on;
      const warmCol=dark?'#a78bfa':'#8b5cf6';
      ctx.save();
      ctx.lineCap='round';ctx.lineJoin='round';
      if(lineOn){
        // Round-cap micro-dashes -> crisp separated dots, continuous within each stage run
        ctx.setLineDash([0.1,4.2]);
        ctx.lineWidth=Math.max(1.5,Math.min(5,Number(d150&&d150.width)||2.5));
        let i=Math.max(N-1,from);
        while(i<to){
          const s=st[i]||0;let j=i;
          while(j+1<to&&(st[j+1]||0)===s)j++;
          if(i<=j&&Number.isFinite(sma[i])&&Number.isFinite(sma[j])){
            ctx.beginPath();
            for(let q=i;q<=j;q++){
              const px=xAxis.convertToPixel(q),py=yAxis.convertToPixel(sma[q]);
              if(q===i)ctx.moveTo(px,py);else ctx.lineTo(px,py);
            }
            ctx.strokeStyle=s?stageColor(s):warmCol;
            ctx.stroke();
          }
          i=j+1;
        }
        ctx.setLineDash([]);
      }
      // Stage-change diamonds placed on the dotted SMA 150 line
      for(let i=Math.max(1,from);i<to;i++){
        const s=st[i],prev=st[i-1];
        if(s>0&&prev>0&&s!==prev&&Number.isFinite(sma[i])){
          const x=xAxis.convertToPixel(i),y=yAxis.convertToPixel(sma[i]);
          const r=4.2;
          ctx.beginPath();ctx.moveTo(x,y-r);ctx.lineTo(x+r,y);ctx.lineTo(x,y+r);ctx.lineTo(x-r,y);ctx.closePath();
          ctx.fillStyle=stageColor(s);ctx.fill();
          ctx.lineWidth=1.3;ctx.strokeStyle=dark?'#0b1220':'#ffffff';ctx.stroke();
        }
      }
      ctx.restore();
      return true;
    }});}catch(e){}
};
/* --- END STAGE DOTTED SMA 150 --- */

/* --- STAGE DOTTED SMA 150 END --- */

/* ---------- theme ---------- */
function rgb(s){const m=(s||'').match(/[\d.]+/g);return m&&m.length>=3?m.slice(0,3).map(Number):null}
function readTheme(){
  let bg,fg;
  try{let w=window.parent,d=w.document;if(!d.querySelector('.stApp')){w=w.parent;d=w.document;}
    const cs=w.getComputedStyle(d.querySelector('.stApp'));bg=cs.backgroundColor;fg=cs.color;}catch(e){}
  let b=rgb(bg),f=rgb(fg);
  if(!b||!f||bg==='rgba(0, 0, 0, 0)'){const d=matchMedia('(prefers-color-scheme: dark)').matches;b=d?[14,17,23]:[255,255,255];f=d?[250,250,250]:[31,41,55];}
  dark=(0.299*b[0]+0.587*b[1]+0.114*b[2])<128;
  const r=document.documentElement.style,a=x=>'rgba('+f.join(',')+','+x+')';
  r.setProperty('--fg','rgb('+f.join(',')+')');r.setProperty('--bg','rgb('+b.join(',')+')');
  r.setProperty('--line',a(.16));r.setProperty('--soft',a(.08));
  r.setProperty('--up',dark?'#34d399':'#16a34a');r.setProperty('--dn',dark?'#f87171':'#dc2626');
  pal={text:a(.78),grid:a(dark?.08:.06),line:a(.22),
    s10:dark?'#e5e7eb':'#111827',s20:'#d4a017',s50:'#3b82f6',s150:'#8b5cf6',s200:dark?'#f87171':'#991b1b',ema21:'#d4a017',
    up:'#22a06b',dn:'#e5484d'};
  // old chip color hooks removed (indicator menu v1); guard kept for rollback safety
  try{ if(typeof MAS!=='undefined' && Array.isArray(MAS)) MAS.forEach(n=>{const el=$('t_s'+n); if(el) el.style.setProperty('--c',pal['s'+n]);}); }catch(e){}
  return pal;
}
const NARROW=()=>innerWidth<560;
function chartStyles(){
  const axis={axisLine:{color:pal.line},tickLine:{color:pal.line},tickText:{color:pal.text,size:11}};
  const tip=dark?'#475569':'#334155';
  const tipBg=dark?'rgba(30,41,59,.96)':'rgba(248,250,252,.97)';
  const tipBorder=dark?'rgba(148,163,184,.32)':'rgba(31,41,55,.20)';
  const tipText=dark?'#f1f5f9':'#1e293b';
  return {grid:{horizontal:{color:pal.grid},vertical:{color:pal.grid}},
    candle:{bar:{upColor:pal.up,downColor:pal.dn,noChangeColor:'#94a3b8',upBorderColor:pal.up,downBorderColor:pal.dn,noChangeBorderColor:'#94a3b8',
                 upWickColor:pal.up,downWickColor:pal.dn,noChangeWickColor:'#94a3b8'},
            priceMark:{high:{show:false},low:{show:false},last:{upColor:pal.up,downColor:pal.dn,noChangeColor:'#94a3b8',line:{show:false}}},
            tooltip:{showRule:'none',showType:'rect',
                     rect:{position:'fixed',color:tipBg,borderColor:tipBorder,borderSize:1,borderRadius:6,
                           paddingLeft:8,paddingRight:8,paddingTop:6,paddingBottom:6,
                           offsetLeft:6,offsetTop:8,offsetRight:6,offsetBottom:8},
                     legend:{color:tipText,size:11}}},
    indicator:{bars:[{style:'fill',borderStyle:'solid',borderSize:1,borderDashedValue:[2,2],upColor:'rgba(34,160,107,.55)',downColor:'rgba(229,72,77,.55)',noChangeColor:'#94a3b8'}],
               tooltip:{showRule:'always',showType:'rect',legend:{color:tipText,size:11}},
               lastValueMark:{show:false}},
    xAxis:axis,yAxis:axis,separator:{color:pal.line},
    crosshair:{horizontal:{line:{color:pal.line},text:{backgroundColor:tip,color:'#fff'}},vertical:{line:{color:pal.line},text:{backgroundColor:tip,color:'#fff'}}}};
}

/* ---------- data ---------- */
function aggregate(kind){
  if(kind==='D')return P.bars;
  const out=[];let key0=null,cur=null;
  for(const b of P.bars){
    let key;
    if(kind==='M')key=b.date.slice(0,7);
    else{const d=new Date(b.date+'T00:00:00Z'),dow=(d.getUTCDay()+6)%7;key=new Date(d.getTime()-dow*864e5).toISOString().slice(0,10);}
    if(key!==key0){cur=Object.assign({},b);out.push(cur);key0=key;}
    else{cur.high=Math.max(cur.high,b.high);cur.low=Math.min(cur.low,b.low);cur.close=b.close;cur.volume+=b.volume;cur.rs=b.rs;cur.timestamp=b.timestamp;cur.date=b.date;}
  }
  return out;
}
function rsCalc(list){
  const w={D:252,W:52,M:12}[tf],a=data[rsBase],b0=a&&a.rs?a.rs:1;
  return list.map((k,i)=>{
    if(k.rs==null)return {rs:null,dot:null};
    const pct=(k.rs/b0-1)*100;let hi=false;
    if(i>=Math.min(w,60)){let m=-Infinity;for(let j=Math.max(0,i-w);j<=i;j++){const v=list[j].rs;if(v!=null&&v>m)m=v;}hi=k.rs>=m;}
    return {rs:pct,dot:hi?pct:null};
  });
}

/* ---------- indicators ---------- */
const BLANK=()=>({name:'',calcParamsText:'',features:[],legends:[]});
const paneOf=n=>{const i=chart.getIndicators({name:n})[0];return i&&i.paneId;};
const sizePane=(n,h)=>{const id=paneOf(n);if(id)try{chart.setPaneOptions({id,height:h});}catch(e){}};
const IND={
  vol:()=>{chart.createIndicator({name:'VOL',calcParams:[50],createTooltipDataSource:BLANK,
        styles:{lines:[{color:pal.ema21,size:1.2,style:'solid',smooth:false,dashedValue:[2,2]}]}},false);sizePane('VOL',78);},
  rs:()=>{chart.createIndicator('MP_RS_LINE',false);sizePane('MP_RS_LINE',92);},
  cross:()=>{chart.createIndicator({name:'MP_SMA_CROSS',paneId:'candle_pane',createTooltipDataSource:BLANK},true);},
  // --- HVE/HVY/HVQ VOLUME START (rollback-safe, additive) ---
  hve:()=>{chart.createIndicator({name:'MP_HVE_VOL',calcParams:[63,252,50],createTooltipDataSource:BLANK,
        styles:{lines:[{color:pal.ema21,size:1.2,style:'solid',smooth:false,dashedValue:[2,2]}]}},false);sizePane('MP_HVE_VOL',78);},
  // --- A/D RATING (est.) START (optional pane, default OFF) ---
  ad:()=>{try{chart.removeIndicator({name:'MP_AD_RATING'});}catch(e){}chart.createIndicator({name:'MP_AD_RATING',createTooltipDataSource:BLANK},false);sizePane('MP_AD_RATING',96);}
  // --- A/D RATING (est.) END ---
  // --- HVE/HVY/HVQ VOLUME END ---
};
// --- HVE/HVY/HVQ VOLUME START (rollback-safe, additive) ---
const DEL={vol:'VOL',rs:'MP_RS_LINE',cross:'MP_SMA_CROSS',hve:'MP_HVE_VOL',ad:'MP_AD_RATING'};
// --- HVE/HVY/HVQ VOLUME END ---
// Legacy SMA hooks (kept for rollback safety; menu v1 uses applySmaDef/syncSmas)
const MAS=[10,20,50,150,200];
MAS.forEach(n=>{
  IND['s'+n]=()=>chart.createIndicator({id:'sma'+n,name:'MA',calcParams:[n],paneId:'candle_pane',createTooltipDataSource:BLANK,
    styles:{lines:[{color:(pal&&pal['s'+n])||'#2563eb',size:n>=150?1.5:1.2,style:'solid',smooth:false,dashedValue:[2,2]}]}},true);
});
const dropInd=k=>{
  if(!k) return;
  if(DEL[k]){ try{chart.removeIndicator({name:DEL[k]});}catch(e){} return; }
  // legacy sma key like s10
  try{chart.removeIndicator({id:'sma'+String(k).slice(1)});}catch(e){}
};

/* ---------- optional drawing tools (isolated from scan/chart logic) ---------- */
function drawKey(){return 'mpDrawings:'+String(P.symbol||'')+':'+String(tf);}
function hideKey(){return 'mpDrawHidden:'+String(P.symbol||'')+':'+String(tf);}
function readSaved(){try{const v=JSON.parse(localStorage.getItem(drawKey())||'[]');return Array.isArray(v)?v:[];}catch(e){return [];}}
function writeSaved(v){try{localStorage.setItem(drawKey(),JSON.stringify(v||[]));}catch(e){}}
function readHidden(){try{return localStorage.getItem(hideKey())==='1';}catch(e){return false;}}
function writeHidden(v){try{localStorage.setItem(hideKey(),v?'1':'0');}catch(e){}}
function drawOverlays(){try{return chart?(chart.getOverlays({groupId:DRAW_GID})||[]):[];}catch(e){return [];}}
function dropIncomplete(){drawOverlays().forEach(o=>{if((o.points||[]).length<needPts(o.name))try{chart.removeOverlay({id:o.id});}catch(e){}});}
function serializeDraw(){
  const out=[];
  drawOverlays().forEach(o=>{
    const pts=(o.points||[]).filter(p=>p&&typeof p.timestamp==='number').map(p=>({timestamp:p.timestamp,value:p.value,dataIndex:p.dataIndex}));
    if(pts.length<needPts(o.name))return;
    const item={name:o.name,points:pts,mode:o.mode||'normal'};
    if(o.extendData!==undefined)item.extendData=o.extendData;
    if(o.styles)item.styles=o.styles;
    out.push(item);
  });
  return out;
}
function restoreDraw(list){
  if(!chart)return;
  try{chart.removeOverlay({groupId:DRAW_GID});}catch(e){}
  (list||[]).forEach(o=>{
    try{chart.createOverlay({name:o.name,groupId:DRAW_GID,mode:o.mode||'normal',visible:!drawHidden,points:o.points,extendData:o.extendData,styles:o.styles});}catch(e){}
  });
}
function setDrawHidden(v,persist=true){
  drawHidden=!!v;
  if(persist)writeHidden(drawHidden);
  try{chart.overrideOverlay({groupId:DRAW_GID,visible:!drawHidden});}catch(e){}
  const b=$('uhide');
  if(b){b.textContent=drawHidden?'🙈 Show drawing':'🙈 Hide drawing';b.classList.toggle('on',drawHidden);}
}
function persistIfChanged(){
  const cur=serializeDraw(),k=JSON.stringify(cur);
  if(k===lastSnap)return;
  writeSaved(cur);hist.push(cur);if(hist.length>60)hist.shift();future=[];lastSnap=k;
}
function commitDraw(){setTimeout(persistIfChanged,0);}
function undoDraw(){
  if(hist.length<2)return;
  future.push(hist.pop());const s=hist[hist.length-1];restoreDraw(s);writeSaved(s);
  const cur=serializeDraw();hist[hist.length-1]=cur;lastSnap=JSON.stringify(cur);
}
function redoDraw(){
  if(!future.length)return;
  const s=future.pop();hist.push(s);restoreDraw(s);writeSaved(s);
  const cur=serializeDraw();hist[hist.length-1]=cur;lastSnap=JSON.stringify(cur);
}
function deleteDraw(){
  const list=drawOverlays();if(!list.length)return;
  try{chart.removeOverlay({id:list[list.length-1].id});}catch(e){}
  commitDraw();
}
function clearDraw(){
  const cur=serializeDraw();
  try{chart.removeOverlay({groupId:DRAW_GID});}catch(e){}
  setDrawHidden(false);writeSaved([]);
  hist.push(cur);if(hist.length>60)hist.shift();future=[];lastSnap='[]';
}
function toggleToolPanel(force){
  const open=typeof force==='boolean'?force:!$('tools').classList.contains('open');
  $('tools').classList.toggle('open',open);
  $('tdraw').classList.toggle('on',open);
  $('tdraw').setAttribute('aria-expanded',open?'true':'false');
  if(!open){dropIncomplete();setActiveTool(null);}
}
function setActiveTool(t){
  activeTool=t||null;
  document.querySelectorAll('#toolpanel [data-tool]').forEach(b=>b.classList.toggle('on',b.dataset.tool===activeTool));
  $('chart').style.cursor=activeTool?'crosshair':'default';
}
function promptText(t){
  if(t==='price'){
    let v='';try{v=window.prompt('Price label (optional)','')||'';}catch(e){v='';}
    return String(v).trim();
  }
  if(t!=='text'&&t!=='callout')return undefined;
  let v='';
  try{v=window.prompt(t==='text'?'Text label':'Callout text',t==='text'?'Label':'Callout');}catch(e){v=t==='text'?'Label':'Callout';}
  if(v==null||!String(v).trim())return null;
  return String(v).trim();
}
function startDraw(t){
  if(!chart||!TOOLS[t])return;
  if(activeTool===t){dropIncomplete();setActiveTool(null);return;}
  dropIncomplete();
  if(drawHidden)setDrawHidden(false);
  const cfg=TOOLS[t],ext=promptText(t);
  if(ext===null)return;
  const o={name:cfg.name,groupId:DRAW_GID,visible:true,
    onDrawEnd:()=>setTimeout(()=>{setActiveTool(null);commitDraw();},0)};
  if(cfg.styles)o.styles=cfg.styles;
  if(ext!==undefined&&ext!=='')o.extendData=ext;
  try{chart.createOverlay(o);setActiveTool(t);}catch(e){setActiveTool(null);}
}

/* ---------- bases ---------- */
const tsOf=s=>{const a=s.split('-').map(Number);return Date.UTC(a[0],a[1]-1,a[2])-330*60000};
function drawBases(){
  try{chart.removeOverlay({name:'mpBase'});chart.removeOverlay({name:'mpUser'});}catch(e){}
  const last=P.bars[P.bars.length-1];
  if(on.base)(P.bases||[]).forEach(b=>{
    const label=b._forming?('Pivot '+fmt(b._pivot).replace(/\.00$/,'')+' ('+sgn((last.close/b._pivot-1)*100,1)+'%)'):'';
    chart.createOverlay({name:'mpBase',lock:true,points:[{timestamp:tsOf(b._start),value:b._pivot},{timestamp:tsOf(b._end),value:b._low}],
      extendData:{n:b._n,forming:!!b._forming,label}});
  });
  if(P.start&&P.end&&P.pivot){
    const dash=c=>({line:{style:'dashed',color:c,size:1}});
    chart.createOverlay({name:'verticalStraightLine',points:[{timestamp:tsOf(P.start)}],styles:dash('#8b5cf6'),lock:true});
    chart.createOverlay({name:'verticalStraightLine',points:[{timestamp:tsOf(P.end)}],styles:dash('#8b5cf6'),lock:true});
    chart.createOverlay({name:'priceLine',points:[{timestamp:tsOf(P.end),value:P.pivot}],styles:dash('#f59e0b'),lock:true});
  }
}

/* --- VCP BOX START (rollback-safe overlay drawing) --- */
function drawVcp(){
  try{chart.removeOverlay({groupId:'mpVcp'});}catch(e){}
  if(!on.vcp||!P.vcp||!P.vcp.length||!data.length)return;
  P.vcp.forEach((b,i)=>{
    const pivot=Number(b._pivot),bottom=Number(b._bottom);
    if(!Number.isFinite(pivot)||!Number.isFinite(bottom)||bottom>=pivot)return;
    const left=idxOfDate(b._left),low=idxOfDate(b._low),right=idxOfDate(b._right);
    const mark=b._breakout?idxOfDate(b._breakout):right;
    chart.createOverlay({name:'mpVcp',groupId:'mpVcp',lock:true,
      points:[{timestamp:data[left].timestamp,value:pivot},
              {timestamp:data[low].timestamp,value:bottom},
              {timestamp:data[right].timestamp,value:pivot},
              {timestamp:data[mark].timestamp,value:pivot}],
      extendData:{n:b._n||('V'+(i+1)),breakout:!!b._breakout,vol:b._vol,pullbacks:b._pullbacks||''}});
  });
}
/* --- VCP BOX END --- */

/* --- DARVAS BOX START (rollback-safe overlay drawing) --- */
const idxOfDate=s=>{
  if(!s||!data.length)return Math.max(0,data.length-1);
  const t=tsOf(s);let best=0,diff=Infinity;
  for(let i=0;i<data.length;i++){const d=Math.abs(data[i].timestamp-t);if(d<diff){diff=d;best=i;}}
  return best;
};
function drawDarvas(){
  try{chart.removeOverlay({groupId:'mpDarvas'});}catch(e){}
  if(!on.darvas||!data.length)return;
  (P.darvas||[]).forEach((b,i)=>{
    const top=Number(b._top),stop=Number(b._bottom);
    if(!Number.isFinite(top)||!Number.isFinite(stop)||stop>=top)return;
    let iTop=idxOfDate(b._top_date),iBot=idxOfDate(b._bottom_date);
    let iEnd=idxOfDate(b._end_date||b._breakout_date||data[data.length-1].date);
    if(iEnd<=iTop)iEnd=Math.min(data.length-1,iTop+1);
    if(iBot<=iTop)iBot=Math.min(iEnd,iTop+1);
    let iBrk=b._breakout_date?idxOfDate(b._breakout_date):iEnd;
    iBrk=Math.max(iBot,Math.min(iEnd,iBrk));
    chart.createOverlay({name:'mpDarvas',groupId:'mpDarvas',lock:true,
      points:[{timestamp:data[iTop].timestamp,value:top},
              {timestamp:data[iBot].timestamp,value:stop},
              {timestamp:data[iEnd].timestamp,value:top},
              {timestamp:data[iBrk].timestamp,value:top}],
      extendData:{n:b._n||(i+1),breakout:!!b._breakout,vol:b._vol,status:b._status||''}});
  });
}
/* --- DARVAS BOX END --- */

/* --- EMA CROSS MARKERS START (rollback-safe) --- */
function emaSeries(list, period){
  const n=Math.max(1, Math.round(Number(period)||1));
  const out=new Array(list.length).fill(null);
  if(!list.length) return out;
  const k=2/(n+1);
  let prev=Number(list[0].close);
  if(!Number.isFinite(prev)) return out;
  out[0]=prev;
  for(let i=1;i<list.length;i++){
    const c=Number(list[i].close);
    if(!Number.isFinite(c)){ out[i]=prev; continue; }
    prev = c*k + prev*(1-k);
    out[i]=prev;
  }
  return out;
}
function latestEmaCross(fastN, slowN, lookback, label){
  const n=data.length;
  if(n<Math.max(fastN,slowN)+2) return null;
  const fast=emaSeries(data, fastN);
  const slow=emaSeries(data, slowN);
  const start=Math.max(1, n - Math.max(2, Math.round(Number(lookback)||0)));
  let found=null;
  for(let i=start;i<n;i++){
    const a=fast[i-1], b=slow[i-1], c=fast[i], d=slow[i];
    if(a==null||b==null||c==null||d==null) continue;
    const prev=a-b, cur=c-d;
    if((prev<=0 && cur>0) || (prev>=0 && cur<0)){
      const up=cur>0;
      found={idx:i, dir:up?'up':'down', label:label+(up?'↑':'↓')};
    }
  }
  return found;
}
function drawEmaCross(){
  try{chart.removeOverlay({groupId:'mpEmaCross'});}catch(e){}
  if(!chart||!data||data.length<25) return;
  const pairs=[
    {key:'ema1020',fast:10,slow:20,lookback:60,label:'10/20',on:on.ema1020},
    {key:'ema2050',fast:20,slow:50,lookback:120,label:'20/50',on:on.ema2050},
    {key:'ema50200',fast:50,slow:200,lookback:300,label:'50/200',on:on.ema50200}
  ].filter(p=>p.on);
  pairs.forEach(p=>{
    const m=latestEmaCross(p.fast,p.slow,p.lookback,p.label);
    if(!m) return;
    const bar=data[m.idx];
    if(!bar||!Number.isFinite(Number(bar.timestamp))) return;
    const price=m.dir==='up' ? Number(bar.low) : Number(bar.high);
    if(!Number.isFinite(price)) return;
    try{
      chart.createOverlay({name:'mpEmaCross',groupId:'mpEmaCross',lock:true,
        points:[{timestamp:bar.timestamp, value:price}],
        extendData:{dir:m.dir,label:m.label,fast:p.fast,slow:p.slow}});
    }catch(e){}
  });
}
/* --- EMA CROSS MARKERS END --- */

/* --- ATR% MULTIPLE FROM MA START (overlay labels + hover values, default OFF) --- */
const ATREXT_CFG={atrLen:14,maLen:50,up:10,dn:4,maxLabels:500};
let atrExtCache={key:'',rows:[]};
function atrExtRows(){
  const n=(data&&data.length)||0;
  if(!n)return [];
  const last=data[n-1]||{},first=data[0]||{};
  const key=tf+'|'+n+'|'+(first.timestamp||'')+'|'+(last.timestamp||'')+'|'+(last.close||'');
  if(atrExtCache.key===key)return atrExtCache.rows;
  const A=ATREXT_CFG.atrLen,M=ATREXT_CFG.maLen;
  const out=new Array(n).fill(null);
  const tr=new Array(n).fill(0);
  for(let i=0;i<n;i++){
    const h=Number(data[i].high),l=Number(data[i].low);
    if(i===0){tr[i]=Math.max(0,h-l);continue;}
    const pc=Number(data[i-1].close);
    tr[i]=Math.max(h-l,Math.abs(h-pc),Math.abs(l-pc));
  }
  const rma=new Array(n).fill(null);
  for(let i=A-1;i<n;i++){
    if(i===A-1){let s=0;for(let j=0;j<A;j++)s+=tr[j];rma[i]=s/A;}
    else rma[i]=(rma[i-1]*(A-1)+tr[i])/A;
  }
  let cs=0;
  for(let i=0;i<n;i++){
    cs+=Number(data[i].close);
    if(i>=M)cs-=Number(data[i-M].close);
    if(i<M-1||rma[i]==null)continue;
    const c=Number(data[i].close),ma=cs/M,atr=rma[i];
    if(!Number.isFinite(c)||!Number.isFinite(ma)||ma===0||c===0)continue;
    const atrPct=atr/c,gain=(c-ma)/ma;
    const mult=atrPct!==0?gain/atrPct:0;
    if(Number.isFinite(mult))out[i]={mult:mult,atrPct:atrPct*100,gainPct:gain*100,atr:atr,ma:ma};
  }
  atrExtCache={key:key,rows:out};
  return out;
}
function drawAtrExt(){
  if(!chart)return;
  try{chart.removeOverlay({groupId:'mpAtrExt'});}catch(e){}
  if(!on.atrext||!data||!data.length)return;
  const rows=atrExtRows(),C=ATREXT_CFG,sig=[];
  for(let i=0;i<data.length;i++){
    const r=rows[i];if(!r)continue;
    if(r.mult>=C.up)sig.push({i:i,above:true,text:String(Math.round(r.mult))});
    else if(r.mult<=-C.dn)sig.push({i:i,above:false,text:String(Math.round(Math.abs(r.mult)))});
  }
  const list=sig.length>C.maxLabels?sig.slice(sig.length-C.maxLabels):sig;
  list.forEach(s=>{
    const bar=data[s.i];
    if(!bar||!Number.isFinite(Number(bar.timestamp)))return;
    const price=s.above?Number(bar.high):Number(bar.low);
    if(!Number.isFinite(price))return;
    try{
      chart.createOverlay({name:'mpAtrExt',groupId:'mpAtrExt',lock:true,
        points:[{timestamp:bar.timestamp,value:price}],
        extendData:{above:s.above,text:s.text}});
    }catch(e){}
  });
}
/* --- ATR% MULTIPLE FROM MA END --- */

/* ---------- hover info popup (per-candle, chip-aware) ---------- */
const volFmt=v=>{
  const n=Number(v);
  if(!Number.isFinite(n)||n<=0)return '-';
  if(n>=1e7)return (n/1e7).toFixed(2)+' Cr';
  if(n>=1e5)return (n/1e5).toFixed(2)+' L';
  return Math.round(n).toLocaleString('en-IN');
};
let smaCache={key:'',vals:null};
function smaValues(){
  const list=data||[];
  const last=list.length?list[list.length-1]:null;
  const key=list.length+'|'+(list[0]?list[0].timestamp:'')+'|'+(last?last.timestamp:'')+'|'+(last?last.close:'')+'|'+smaDefs.map(d=>d.id+':'+d.n+':'+(d.on?1:0)).join(',');
  if(smaCache.key===key&&smaCache.vals)return smaCache.vals;
  const vals={};
  smaDefs.forEach(d=>{
    const n=Number(d.n); if(!n||n<2) return;
    const out=[];let sum=0;
    for(let i=0;i<list.length;i++){
      const c=Number(list[i].close);sum+=c;
      if(i>=n)sum-=Number(list[i-n].close);
      out.push(i>=n-1?+(sum/n):null);
    }
    vals[d.id]=out;
  });
  smaCache={key:key,vals:vals};
  return vals;
}
function volMaValue(i){
  const name = on.hve ? 'MP_HVE_VOL' : (on.vol ? 'VOL' : null);
  if(!name || !chart) return null;
  try{
    const ind = chart.getIndicators({name:name})[0];
    const r = ind && ind.result && ind.result[i];
    if(!r) return null;
    if(Number.isFinite(Number(r.ma))) return Number(r.ma);
    if(Number.isFinite(Number(r.ma50))) return Number(r.ma50);
    const k = Object.keys(r).find(key=>/^ma\d*$/i.test(key) && Number.isFinite(Number(r[key])));
    return k ? Number(r[k]) : null;
  }catch(e){ return null; }
}
function hideHinfo(){try{const el=$('hinfo');if(el){el.style.display='none';el.innerHTML='';}}catch(e){}}
function showHinfo(i,x,y){
  const k=data[i];if(!k){hideHinfo();return;}
  const rows=[],sv=smaValues();
  const close=Number(k.close);
  smaDefs.forEach(d=>{
    if(!d.on) return;
    const v=sv[d.id]?sv[d.id][i]:null;
    let extra=null;
    if(v!=null&&Number.isFinite(Number(v))&&Number(v)!==0&&Number.isFinite(close)){
      const pct=(close-Number(v))/Number(v)*100;
      const pc=pct>=0?(dark?'#4ade80':'#15803d'):(dark?'#f87171':'#dc2626');
      extra=['('+sgn(pct,2)+'%)',pc];
    }
    rows.push(['SMA '+d.n, v==null?'-':fmt(v), d.color, extra]);
  });
  if(on.rs&&k.rs!=null){
    const a=data[rsBase],b0=(a&&a.rs)?a.rs:1;
    const pct=(k.rs/b0-1)*100;
    rows.push(['RS line',sgn(pct,2)+'%', dark?'#4ade80':'#15803d']);
  }
  if((on.vol||on.hve)&&k.volume!=null){
    const up=Number(k.close)>=Number(k.open);
    rows.push(['Volume',volFmt(k.volume), up?pal.up:pal.dn]);
    const vma = volMaValue(i);
    if(vma!=null) rows.push(['VOL MA 50', volFmt(vma), pal.ema21]);
  }
  if(on.ad){
    const c=adDailyResults(), r=(k.timestamp!=null?c.byTs.get(Number(k.timestamp)):null)||c.res[i];
    if(r&&r.score!=null){const col=r.bucket==='Good'?(dark?'#4ade80':'#15803d'):(r.bucket==='Fair'?(dark?'#fbbf24':'#b45309'):(dark?'#f87171':'#dc2626'));rows.push(['A/D (est.)',r.bucket+' · '+r.grade+' ('+r.score+')',col]);}
  }
  if(on.atrext){
    const er=atrExtRows()[i];
    if(er){
      const cUp=dark?'#4ade80':'#16a34a',cDn=dark?'#f87171':'#dc2626',cMid=dark?'#cbd5e1':'#334155';
      const mc=er.mult>=ATREXT_CFG.up?cUp:(er.mult<=-ATREXT_CFG.dn?cDn:cMid);
      rows.push(['ATR Mult',(er.mult>=0?'+':'')+er.mult.toFixed(2)+'×',mc]);
      rows.push(['ATR% (14)',er.atrPct.toFixed(2)+'%',cMid]);
      rows.push(['% from MA 50',(er.gainPct>=0?'+':'')+er.gainPct.toFixed(2)+'%',er.gainPct>=0?cUp:cDn]);
    }
  }
  stageHinfoRows(k).forEach(r=>rows.push(r));
  if(!rows.length){hideHinfo();return;}
  const dt=k.timestamp?fmtTs(k.timestamp):(k.date?fmtISO(k.date):'');
  let html='<div class="hd">'+esc(dt)+'</div>';
  rows.forEach(r=>{html+='<div class="row"><span class="k" style="color:'+esc(r[2])+'">'+esc(r[0])+'</span>'+
    '<span class="v" style="color:'+esc(r[2])+'">'+esc(r[1])+
    (r[3]?'<span style="color:'+esc(r[3][1])+';margin-left:5px">'+esc(r[3][0])+'</span>':'')+
    '</span></div>';});
  const el=$('hinfo'),wrap=$('wrap');
  el.innerHTML=html;el.style.display='block';
  const rr=wrap.getBoundingClientRect(),w=el.offsetWidth,h=el.offsetHeight;
  let left=x+14,top=y-h-12;
  if(left+w>rr.width-6)left=x-w-14;
  if(left<6)left=6;
  if(top<6)top=y+14;
  if(top+h>rr.height-6)top=Math.max(6,rr.height-h-6);
  el.style.left=left+'px';el.style.top=top+'px';
}
/* ---------- legend (OHLC + 52-week) ---------- */
function legend(i){
  const k=data[i]||data[data.length-1],p=data[(data.indexOf(k))-1];
  const chg=p?(k.close/p.close-1)*100:0,c=chg>=0?'up':'dn';
  const d=P.bars,n=Math.min(252,d.length);let hi=-1,lo=1e18;
  for(let j=d.length-n;j<d.length;j++){if(d[j].high>hi)hi=d[j].high;if(d[j].low<lo)lo=d[j].low;}
  const cl=d[d.length-1].close;
  const dt=k.timestamp?fmtTs(k.timestamp):(k.date?fmtISO(k.date):'');
  $('lg').innerHTML='<div><span class="dt">'+dt+'</span><span class="m">O</span> '+fmt(k.open)+'<span class="m">H</span> '+fmt(k.high)+'<span class="m">L</span> '+fmt(k.low)+
    '<span class="m">C</span> '+fmt(k.close)+' <b class="'+c+'">'+sgn(chg,2)+'%</b>'+stageLegendTag(k)+'</div>'+
    '<div class="hl">52w high '+fmt(hi).replace(/\.00$/,'')+' ('+sgn((cl/hi-1)*100,1)+'%) <span style="opacity:.6;font-weight:400">· low '+fmt(lo).replace(/\.00$/,'')+'</span></div>';
}

/* ---------- range / zoom ---------- */
function chartRightGap(){ return NARROW()?16:48; }
function syncRsToBars(n){
  const nb=Math.max(0,data.length-n);
  if(on.rs&&nb!==rsBase){rsBase=nb;try{chart.removeIndicator({name:'MP_RS_LINE'});IND.rs();}catch(e){}}else rsBase=nb;
}
function setRange(r,save){
  rng=r; viewMode='range'; savedBarSpace=null;
  document.querySelectorAll('#rng button').forEach(b=>b.classList.toggle('on',b.dataset.r===r));
  if(save) persistSettings();
  if(!chart)return;
  const n=Math.max(8,Math.min(SPANS[tf][r],data.length)),gap=chartRightGap(),w=Math.max(200,$('chart').clientWidth-64-gap);
  try{chart.setOffsetRightDistance(gap);}catch(e){}
  chart.setBarSpace(Math.max(1,Math.min(50,w/n)));chart.scrollToRealTime();
  syncRsToBars(n);
}
function setZoom(bs,save){
  const b=Math.max(1,Math.min(50,Number(bs)||6));
  savedBarSpace=b; viewMode='zoom';
  document.querySelectorAll('#rng button').forEach(btn=>btn.classList.remove('on'));
  if(save) persistSettings();
  if(!chart)return;
  const gap=chartRightGap(),w=Math.max(200,$('chart').clientWidth-64-gap);
  try{chart.setOffsetRightDistance(gap);}catch(e){}
  chart.setBarSpace(b);chart.scrollToRealTime();
  const n=Math.max(8,Math.min(data.length,Math.round(w/b)));
  syncRsToBars(n);
}
function applyView(save){
  if(viewMode==='zoom'&&Number.isFinite(Number(savedBarSpace))) setZoom(savedBarSpace,save);
  else setRange(rng,save);
}
function setTF(t){
  if(t===tf)return;
  writeSaved(serializeDraw());
  tf=t;data=aggregate(t);persistSettings();document.querySelectorAll('#tf button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));
  rsBase=0;chart.setPeriod({span:1,type:PERIOD[t]});
  setTimeout(()=>{
    // re-apply active indicators for the new timeframe (indicators reset on period change)
    try{ if(on.vol) IND.vol(); else dropInd('vol'); }catch(e){}
    try{ if(on.hve) IND.hve(); else dropInd('hve'); }catch(e){}
    try{ if(on.rs) IND.rs(); else dropInd('rs'); }catch(e){}
    try{ if(on.cross) IND.cross(); else dropInd('cross'); }catch(e){}
    try{ if(on.ad) IND.ad(); else dropInd('ad'); }catch(e){}
    document.querySelectorAll('#vmode button').forEach(b=>b.classList.toggle('on', b.dataset.v===(on.hve?'hve':(on.vol?'vol':'off'))));
    syncSmas();
    if(on.stagec){try{applyStageCandles();}catch(e){}}else if(chartType==='hlc'&&!chart.getIndicators({name:'MP_HLC'}).length){try{setType(chartType,false);}catch(e){}}
    drawBases();drawVcp();drawDarvas();drawEmaCross();drawAtrExt();restoreDraw(readSaved());setDrawHidden(readHidden(),false);
    const cur=serializeDraw();hist=[cur];future=[];lastSnap=JSON.stringify(cur);
    applyView();applyPriceAutoFit();legend();hideHinfo();syncIndCount();
  },160);
}

/* ---------- start ---------- */
function start(){
  readTheme();header();
  $('ft').textContent=P.footer||'';
  if($('ctype')) $('ctype').value=chartType;
  document.querySelectorAll('#tf button').forEach(b=>b.classList.toggle('on',b.dataset.t===tf));
  if(!window.klinecharts){$('chart').innerHTML='<div class="err">Chart library did not load. Check the network and reload.</div>';return;}
  try{const f=window.frameElement;if(f){
    const pf=(window.parent&&window.parent.frameElement)||null;
    let avail=0;
    try{const pr=pf&&pf.getBoundingClientRect?pf.getBoundingClientRect():{height:0};if(pr&&pr.height)avail=pr.height;}catch(e){}
    if(!avail){avail=(window.parent&&window.parent.innerHeight)||window.innerHeight||0;}
    if(avail){const h=Math.min(Math.max(Math.round(avail*1.05),480),940);f.style.height=h+'px';f.setAttribute('height',h);try{const w=f.parentElement,o=w.getBoundingClientRect().height;w.style.marginBottom=(h-o)+'';}catch(e){}}
  }}catch(e){}
  const bench=(I&&I.benchmark)||'index';
  /* --- HVE/HVY/HVQ VOLUME START (browser-only indicator, no impact on scans) --- */
  try{klinecharts.registerIndicator({name:'MP_HVE_VOL',shortName:'Vol M',series:'normal',precision:0,
    calcParams:[63,252,50],shouldOhlc:false,shouldFormatBigNumber:true,
    figures:[
      {key:'volume',title:'',type:'bar',baseValue:0,
       styles:({data})=>{const d=(data&&data.current)||{};return {style:'fill',color:d.barColor||'#94a3b8',opacity:1,borderStyle:'solid',borderSize:0,borderDashedValue:[2,2],borderColor:'transparent'};}},
      {key:'ma',title:'MA50: ',type:'line',
       styles:()=>({style:'solid',smooth:false,size:1.4,dashedValue:[2,2],color:dark?'#fbbf24':'#ca8a04'})}
    ],
    calc:(kLineDataList,{calcParams})=>{
      const qtrLen=Math.max(1,Number((calcParams&&calcParams[0])||63));
      const yrLen=Math.max(1,Number((calcParams&&calcParams[1])||252));
      const maLen=Math.max(1,Number((calcParams&&calcParams[2])||50));
      const n=kLineDataList.length;
      const q=[],y=[],m=[];let qSum=0,ySum=0,mSum=0,maxEver=0;const out=[];
      for(let i=0;i<n;i++){
        const k=kLineDataList[i],v=Number(k.volume)||0,isUp=Number(k.close)>=Number(k.open);
        q.push(v);qSum+=v;if(q.length>qtrLen)qSum-=q.shift();
        y.push(v);ySum+=v;if(y.length>yrLen)ySum-=y.shift();
        m.push(v);mSum+=v;if(m.length>maLen)mSum-=m.shift();
        const highestQtr=q.length>=qtrLen?Math.max.apply(null,q):null;
        const highestYr=y.length>=yrLen?Math.max.apply(null,y):null;
        const volMa=m.length>=maLen?mSum/maLen:null;
        const isHVE=i>0&&v>maxEver; // "highest volume ever" within loaded history
        const isHVY=!isHVE&&highestYr!=null&&v===highestYr&&i>=qtrLen;
        const isHVQ=!isHVE&&!isHVY&&highestQtr!=null&&v===highestQtr&&i>=20;
        if(v>maxEver)maxEver=v;
        let barColor=dark?'rgba(148,163,184,.35)':'rgba(148,163,184,.45)';
        if(isHVE) barColor=isUp?'#00E676':'#FF1744';
        else if(isHVY) barColor=isUp?'#2962FF':'#D500F9';
        else if(isHVQ) barColor=isUp?'#00B0FF':'#FF9100';
        else if(volMa!=null&&v>volMa) barColor=isUp?(dark?'rgba(76,175,80,.55)':'rgba(76,175,80,.60)'):(dark?'rgba(239,83,80,.55)':'rgba(239,83,80,.60)');
        const tag=isHVE?'HVE':(isHVY?'HVY':(isHVQ?'HVQ':null));
        out.push({volume:v,ma:volMa,barColor,tag});
      }
      return out;
    },
    draw:({ctx,chart:c,xAxis,yAxis})=>{
      // draw milestone labels using indicator result (bars/MA drawn by figures)
      const list=c.getDataList(),vr=c.getVisibleRange();
      const inds=c.getIndicators({name:'MP_HVE_VOL'});
      if(!inds||!inds.length||!vr)return false;
      const ind=inds[0]; const result=(ind&&ind.result)||[]; if(!result.length)return false;
      const bs=c.getBarSpace().bar||6; const fs=Math.max(8,Math.min(10,bs*.9));
      ctx.save(); ctx.textAlign='center'; ctx.textBaseline='bottom'; ctx.font='bold '+fs+'px sans-serif';
      for(let i=Math.max(0,vr.from);i<Math.min(list.length,vr.to,result.length);i++){
        const r=result[i]; if(!r||!r.tag) continue;
        const x=xAxis.convertToPixel(i); const y=yAxis.convertToPixel(r.volume)-3;
        const label=r.tag; const pad=3,tw=ctx.measureText(label).width,bw=tw+pad*2,bh=fs+pad*2;
        const bg=label==='HVE'?'#111827':(label==='HVY'?'#1e3a8a':'#0f766e');
        const ly=Math.max(bh+2,y);
        ctx.fillStyle=bg; ctx.fillRect(x-bw/2,ly-bh,bw,bh);
        ctx.fillStyle='#ffffff'; ctx.fillText(label,x,ly-pad+1);
      }
      ctx.restore();
      return false; // let default figures (bars/ma line) render
    }
  });}catch(e){}
  /* --- HVE/HVY/HVQ VOLUME END --- */
  // --- A/D RATING (est.) pane indicator (default OFF; pure browser calc on loaded OHLCV) ---
  try{klinecharts.registerIndicator({name:'MP_AD_RATING',shortName:'A/D (est.)',series:'normal',precision:0,
    calcParams:[],shouldOhlc:false,shouldFormatBigNumber:false,
    figures:[
      {key:'score',title:'A/D (est.): ',type:'bar',baseValue:0,
       styles:({data})=>{const d=(data&&data.current)||{};return {style:'fill',color:d.barColor||'transparent'};}}
    ],
    calc:(kLineDataList)=>adForList(kLineDataList).map(r=>{
      const b=r.bucket;
      const bc=b==='Good'?(dark?'rgba(34,197,94,.8)':'rgba(22,163,74,.78)'):b==='Fair'?(dark?'rgba(245,158,11,.85)':'rgba(217,119,6,.78)'):(dark?'rgba(239,68,68,.8)':'rgba(220,38,38,.78)');
      return {score:r.score,barColor:r.score==null?'transparent':bc};
    })
  });}catch(e){}
  try{klinecharts.registerIndicator({name:'MP_RS_LINE',shortName:'RS',series:'normal',precision:1,
    figures:[{key:'rs',title:'',type:'line',styles:()=>({color:dark?'#4ade80':'#15803d',size:1.6})},
             {key:'dot',title:'',type:'circle',
              attrs:({coordinate})=>coordinate.current&&coordinate.current.dot!=null?{x:coordinate.current.x,y:coordinate.current.dot,r:2.8}:null,
              styles:()=>({style:'fill',color:'#2563eb',borderColor:'#2563eb'})}],
    createTooltipDataSource:()=>({name:'RS line vs '+bench+' (% since start of chart)',calcParamsText:'',features:[],legends:[]}),
    calc:rsCalc});}catch(e){}
  try{klinecharts.registerIndicator({name:'MP_HLC',shortName:'HLC',series:'price',precision:2,figures:[],calc:l=>l.map(()=>({})),
    draw:({ctx,chart:c,xAxis,yAxis})=>{
      const list=c.getDataList(),vr=c.getVisibleRange(),bs=c.getBarSpace().bar,tick=Math.max(2,Math.min(8,bs*.45));
      ctx.lineWidth=Math.max(1,Math.min(2,bs/4));ctx.lineCap='butt';
      for(let i=Math.max(0,vr.from);i<Math.min(list.length,vr.to);i++){
        const k=list[i],p=list[i-1],x=xAxis.convertToPixel(i);
        ctx.strokeStyle=(!p||k.close>=p.close)?pal.up:pal.dn;
        const yh=yAxis.convertToPixel(k.high),yl=yAxis.convertToPixel(k.low),yc=yAxis.convertToPixel(k.close);
        ctx.beginPath();ctx.moveTo(x,yh);ctx.lineTo(x,yl);ctx.moveTo(x,yc);ctx.lineTo(x+tick,yc);ctx.stroke();
      }
      return true;}});}catch(e){}
  /* --- SMA 10/20 CROSS START (browser-only marker layer) --- */
  let crossCache={key:'',up:null,dn:null};
  function crossSets(list){
    const last=list[list.length-1];
    const key=list.length+'|'+(list[0]?list[0].timestamp:'')+'|'+(last?last.timestamp:'')+'|'+(last?last.close:'');
    if(crossCache.key===key&&crossCache.up&&crossCache.dn)return crossCache;
    const up=new Set(),dn=new Set();
    if(list.length>20){
      let s10=0,s20=0,p10=null,p20=null;
      for(let i=0;i<list.length;i++){
        const c=Number(list[i].close);
        s10+=c;s20+=c;
        if(i>=10)s10-=Number(list[i-10].close);
        if(i>=20)s20-=Number(list[i-20].close);
        const a10=i>=9?s10/10:null,a20=i>=19?s20/20:null;
        if(a10!=null&&a20!=null&&p10!=null&&p20!=null){
          if(p10<=p20&&a10>a20)up.add(i);
          else if(p10>=p20&&a10<a20)dn.add(i);
        }
        p10=a10;p20=a20;
      }
    }
    crossCache={key:key,up:up,dn:dn};
    return crossCache;
  }
  try{klinecharts.registerIndicator({name:'MP_SMA_CROSS',shortName:'10/20',series:'price',precision:2,figures:[],calc:l=>l.map(()=>({})),
    draw:({ctx,chart:c,xAxis,yAxis})=>{
      if(!on.cross)return true;
      const list=c.getDataList(),vr=c.getVisibleRange();
      if(!list||!list.length||!vr)return true;
      const sets=crossSets(list);
      if(!sets.up.size&&!sets.dn.size)return true;
      const bs=c.getBarSpace().bar||6,sz=Math.max(3,Math.min(6,bs*.55)),off=Math.max(6,Math.min(15,bs*.6));
      const upC=dark?'#22c55e':'#166534',dnC=dark?'#ef4444':'#991b1b';
      ctx.save();
      for(let i=Math.max(0,vr.from);i<Math.min(list.length,vr.to);i++){
        const k=list[i],x=xAxis.convertToPixel(i);
        if(sets.up.has(i)){
          const y=yAxis.convertToPixel(k.low)+off;
          ctx.fillStyle=upC;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x-sz,y+sz*1.5);ctx.lineTo(x+sz,y+sz*1.5);ctx.closePath();ctx.fill();
        }else if(sets.dn.has(i)){
          const y=yAxis.convertToPixel(k.high)-off;
          ctx.fillStyle=dnC;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x-sz,y-sz*1.5);ctx.lineTo(x+sz,y-sz*1.5);ctx.closePath();ctx.fill();
        }
      }
      ctx.restore();
      return true;}});}catch(e){}
  /* --- SMA 10/20 CROSS END --- */
  try{klinecharts.registerOverlay({name:'mpBase',totalStep:3,lock:true,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,bounding,overlay})=>{
      if(!coordinates||coordinates.length<2)return [];
      const d=overlay.extendData||{},x0=coordinates[0].x,y0=coordinates[0].y,y1=coordinates[1].y;
      const x1=d.forming?bounding.width:coordinates[1].x,blue='#3b82f6';
      const out=[
        {type:'rect',attrs:{x:x0,y:y0,width:Math.max(1,x1-x0),height:Math.max(1,y1-y0)},styles:{style:'fill',color:dark?'rgba(96,165,250,.16)':'rgba(59,130,246,.10)'}},
        {type:'line',attrs:{coordinates:[{x:x0,y:y0},{x:x1,y:y0}]},styles:{style:'dashed',color:blue,size:1,dashedValue:[4,3]}},
        {type:'circle',attrs:{x:x0+13,y:y0+14,r:9},styles:{style:'fill',color:'#2563eb',borderColor:'#2563eb'}},
        {type:'text',attrs:{x:x0+13,y:y0+14,text:String(d.n),align:'center',baseline:'middle'},styles:{color:'#fff',size:11,weight:'bold',backgroundColor:'transparent',borderSize:0}}];
      if(d.forming&&d.label){const need=d.label.length*6.3+34,left=x0+need<bounding.width;
        out.push({type:'text',attrs:{x:left?x0+28:bounding.width-6,y:y0-9,text:d.label,align:left?'left':'right',baseline:'middle'},styles:{color:blue,size:11,backgroundColor:'transparent',borderSize:0}});}
      return out;
    }});}catch(e){}
  /* --- VCP BOX START (rollback-safe overlay registration) --- */
  try{klinecharts.registerOverlay({name:'mpVcp',totalStep:4,lock:true,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,bounding,overlay})=>{
      if(!coordinates||coordinates.length<4)return [];
      const d=overlay.extendData||{},x0=coordinates[0].x,xb=coordinates[1].x,x1=coordinates[2].x,xm=coordinates[3].x;
      const yt=coordinates[0].y,yb=coordinates[1].y;
      if(![x0,xb,x1,xm,yt,yb].every(Number.isFinite))return [];
      const teal='#0891b2',gold='#f59e0b',red='#dc2626';
      const bw=(bounding&&bounding.width)||3000,ry=Math.min(yt,yb),rh=Math.max(2,Math.abs(yb-yt));
      const out=[
        {type:'rect',attrs:{x:x0,y:ry,width:Math.max(2,x1-x0),height:rh},styles:{style:'fill',color:dark?'rgba(8,145,178,.16)':'rgba(8,145,178,.09)'}},
        {type:'line',attrs:{coordinates:[{x:x0,y:yt},{x:x1,y:yt}]},styles:{style:'dashed',color:teal,size:1.4,dashedValue:[5,3]}},
        {type:'line',attrs:{coordinates:[{x:xb,y:yb},{x:x1,y:yb}]},styles:{style:'dashed',color:red,size:1.2,dashedValue:[5,3]}},
        {type:'line',attrs:{coordinates:[{x:x0,y:ry},{x:x0,y:ry+rh}]},styles:{color:teal,size:1.4}},
        {type:'line',attrs:{coordinates:[{x:x1,y:ry},{x:x1,y:ry+rh}]},styles:{style:'dashed',color:teal,size:1.2,dashedValue:[4,3]}},
        {type:'circle',attrs:{x:x0+13,y:ry+14,r:9},styles:{style:'fill',color:teal,borderColor:teal}},
        {type:'text',attrs:{x:x0+13,y:ry+14,text:String(d.n||'V1'),align:'center',baseline:'middle'},styles:{color:'#fff',size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}}];
      if(d.breakout){
        const bx=Math.max(30,Math.min(bw-30,xm));
        out.push({type:'line',attrs:{coordinates:[{x:bx,y:yt-3},{x:bx,y:yt-18}]},styles:{color:gold,size:1.7}});
        out.push({type:'text',attrs:{x:bx,y:yt-20,text:d.vol!=null?('B '+Number(d.vol).toFixed(1)+'×'):'BREAKOUT',align:'center',baseline:'bottom'},
          styles:{color:gold,size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}});
      }else{
        out.push({type:'text',attrs:{x:Math.max(30,Math.min(bw-30,x1)),y:ry-8,text:'BUILDING',align:'center',baseline:'bottom'},
          styles:{color:teal,size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}});
      }
      return out;
    }});}catch(e){}
  /* --- VCP BOX END --- */
  /* --- DARVAS BOX START (rollback-safe overlay registration) --- */
  try{klinecharts.registerOverlay({name:'mpDarvas',totalStep:4,lock:true,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,bounding,overlay})=>{
      if(!coordinates||coordinates.length<4)return [];
      const d=overlay.extendData||{},x0=coordinates[0].x,xb=coordinates[1].x,x1=coordinates[2].x,xbr=coordinates[3].x;
      const yt=coordinates[0].y,yb=coordinates[1].y;
      if(![x0,xb,x1,xbr,yt,yb].every(Number.isFinite))return [];
      const up=!!d.breakout,gold='#f59e0b',red='#dc2626',purple='#8b5cf6';
      const bw=(bounding&&bounding.width)||3000,ry=Math.min(yt,yb),rh=Math.max(2,Math.abs(yb-yt));
      const fill=up?(dark?'rgba(16,185,129,.14)':'rgba(16,185,129,.08)'):(dark?'rgba(139,92,246,.14)':'rgba(139,92,246,.07)');
      const out=[
        {type:'rect',attrs:{x:x0,y:ry,width:Math.max(2,x1-x0),height:rh},styles:{style:'fill',color:fill}},
        {type:'line',attrs:{coordinates:[{x:x0,y:yt},{x:x1,y:yt}]},styles:{style:'dashed',color:gold,size:1.3,dashedValue:[5,3]}},
        {type:'line',attrs:{coordinates:[{x:xb,y:yb},{x:x1,y:yb}]},styles:{style:'dashed',color:red,size:1.3,dashedValue:[5,3]}},
        {type:'circle',attrs:{x:x0+13,y:yt+14,r:9},styles:{style:'fill',color:purple,borderColor:purple}},
        {type:'text',attrs:{x:x0+13,y:yt+14,text:'D'+String(d.n||''),align:'center',baseline:'middle'},styles:{color:'#fff',size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}}];
      if(up){
        const bx=Math.max(30,Math.min(bw-30,xbr));
        out.push({type:'line',attrs:{coordinates:[{x:bx,y:yt-3},{x:bx,y:yt-18}]},styles:{color:gold,size:1.6}});
        out.push({type:'text',attrs:{x:bx,y:yt-20,text:d.vol!=null?('B '+Number(d.vol).toFixed(1)+'×'):'BREAKOUT',align:'center',baseline:'bottom'},
          styles:{color:gold,size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}});
      }
      return out;
    }});}catch(e){}
  /* --- DARVAS BOX END --- */
  try{klinecharts.registerOverlay({name:'mpRect',totalStep:3,needDefaultPointFigure:true,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates})=>{
      if(!coordinates||coordinates.length<2)return [];
      const a=coordinates[0],b=coordinates[1];
      return {type:'rect',attrs:{x:Math.min(a.x,b.x),y:Math.min(a.y,b.y),width:Math.max(2,Math.abs(a.x-b.x)),height:Math.max(2,Math.abs(a.y-b.y))},
        styles:{style:'stroke',color:'#f59e0b',borderColor:'#f59e0b',size:1.6}};
    }});}catch(e){}
  try{klinecharts.registerOverlay({name:'mpText',totalStep:2,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,overlay})=>{
      if(!coordinates||!coordinates.length)return [];
      return {type:'text',attrs:{x:coordinates[0].x+8,y:coordinates[0].y-8,text:String(overlay.extendData||''),baseline:'bottom'},
        styles:{color:'#f59e0b',size:12,backgroundColor:'transparent',borderSize:0}};
    }});}catch(e){}
  try{klinecharts.registerOverlay({name:'mpMeasure',totalStep:3,needDefaultPointFigure:true,needDefaultXAxisFigure:true,needDefaultYAxisFigure:true,
    createPointFigures:({coordinates,overlay})=>{
      if(!coordinates||coordinates.length<2)return [];
      const a=overlay.points[0]||{},b=overlay.points[1]||{};let txt='';
      if(typeof a.value==='number'&&typeof b.value==='number'&&a.value){
        const pct=(b.value/a.value-1)*100,bars=Math.abs((b.dataIndex||0)-(a.dataIndex||0));
        txt=(pct>=0?'+':'')+pct.toFixed(2)+'% · '+bars+' bars';
      }
      const mid={x:(coordinates[0].x+coordinates[1].x)/2,y:(coordinates[0].y+coordinates[1].y)/2};
      const out=[{type:'line',attrs:{coordinates},styles:{color:'#0ea5e9',size:1.4,style:'dashed',dashedValue:[4,3]}}];
      if(txt)out.push({type:'text',attrs:{x:mid.x,y:mid.y-8,text:txt,align:'center',baseline:'bottom'},styles:{color:'#0ea5e9',size:11,backgroundColor:'transparent',borderSize:0}});
      return out;
    }});}catch(e){}
  try{klinecharts.registerOverlay({name:'mpArrow',totalStep:3,needDefaultPointFigure:true,needDefaultXAxisFigure:true,needDefaultYAxisFigure:true,
    createPointFigures:({coordinates})=>{
      if(!coordinates||coordinates.length<2)return [];
      const a=coordinates[0],b=coordinates[1],dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy)||1;
      if(len<4)return [];
      const ux=dx/len,uy=dy/len,base={x:b.x-ux*12,y:b.y-uy*12},px=-uy*6,py=ux*6;
      return [
        {type:'line',attrs:{coordinates:[a,{x:base.x,y:base.y}]},styles:{color:'#0ea5e9',size:1.8}},
        {type:'polygon',attrs:{coordinates:[b,{x:base.x+px,y:base.y+py},{x:base.x-px,y:base.y-py}]},
          styles:{style:'fill',color:'#0ea5e9',borderColor:'#0ea5e9',borderSize:1}}
      ];
    }});}catch(e){}
  try{klinecharts.registerOverlay({name:'mpPrice',totalStep:2,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,bounding,overlay})=>{
      if(!coordinates||!coordinates.length)return [];
      const y=coordinates[0].y,p=overlay.points&&overlay.points[0],val=p&&typeof p.value==='number'?fmt(p.value):'';
      const extra=String(overlay.extendData||'').trim(),text=(extra?extra+' · ':'')+val;
      const w=Math.max(58,text.length*6.4+14),x=Math.max(4,bounding.width-w-4);
      return [
        {type:'line',attrs:{coordinates:[{x:0,y},{x:bounding.width,y}]},styles:{color:'#f59e0b',size:1.2,style:'dashed',dashedValue:[4,3]}},
        {type:'rect',attrs:{x,y:y-10,width:w,height:20},styles:{style:'fill',color:dark?'rgba(245,158,11,.22)':'rgba(245,158,11,.14)',borderColor:'#f59e0b',borderSize:1}},
        {type:'text',attrs:{x:x+w/2,y,text,align:'center',baseline:'middle'},styles:{color:'#f59e0b',size:11,weight:'bold',backgroundColor:'transparent',borderSize:0}}
      ];
    }});}catch(e){}
  try{klinecharts.registerOverlay({name:'mpCallout',totalStep:3,needDefaultPointFigure:true,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,bounding,overlay})=>{
      if(!coordinates||coordinates.length<2)return [];
      const a=coordinates[0],b=coordinates[1],text=String(overlay.extendData||'Callout');
      const w=Math.max(70,Math.min(190,text.length*6.2+20)),h=34;
      const x=Math.max(3,Math.min(bounding.width-w-3,b.x-w/2)),y=Math.max(3,Math.min(bounding.height-h-3,b.y-h/2));
      return [
        {type:'line',attrs:{coordinates:[a,{x:x+w/2,y:y+h/2}]},styles:{color:'#8b5cf6',size:1.3}},
        {type:'rect',attrs:{x,y,width:w,height:h},styles:{style:'fill',color:'#8b5cf6',borderColor:'#8b5cf6',borderSize:1}},
        {type:'text',attrs:{x:x+w/2,y:y+h/2,text,align:'center',baseline:'middle'},styles:{color:'#fff',size:11,backgroundColor:'transparent',borderSize:0}}
      ];
    }});}catch(e){}
  try{klinecharts.registerOverlay({name:'mpDateRange',totalStep:3,needDefaultPointFigure:true,needDefaultXAxisFigure:true,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,bounding,overlay})=>{
      if(!coordinates||coordinates.length<2)return [];
      let x0=Math.min(coordinates[0].x,coordinates[1].x),x1=Math.max(coordinates[0].x,coordinates[1].x);
      x0=Math.max(0,x0);x1=Math.min(bounding.width,x1);
      const pts=overlay.points||[];
      const ds=i=>{const p=pts[i];return p&&typeof p.timestamp==='number'?fmtTs(p.timestamp):'';};
      const lab=ds(0)+' → '+ds(1);
      const out=[{type:'rect',attrs:{x:x0,y:0,width:Math.max(2,x1-x0),height:bounding.height},
        styles:{style:'fill',color:dark?'rgba(14,165,233,.12)':'rgba(14,165,233,.08)'}}];
      [x0,x1].forEach(x=>out.push({type:'line',attrs:{coordinates:[{x,y:0},{x,y:bounding.height}]},
        styles:{color:'#0ea5e9',size:1.2,style:'dashed',dashedValue:[4,3]}}));
      if(lab)out.push({type:'text',attrs:{x:Math.min(bounding.width-4,Math.max(4,(x0+x1)/2)),y:14,text:lab,align:'center',baseline:'middle'},
        styles:{color:'#0ea5e9',size:10.5,backgroundColor:'transparent',borderSize:0}});
      return out;
    }});}catch(e){}
  /* --- EMA CROSS MARKERS START (rollback-safe) --- */
  try{klinecharts.registerOverlay({name:'mpEmaCross',totalStep:1,lock:true,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,overlay})=>{
      if(!coordinates||!coordinates[0])return [];
      const dir=(overlay.extendData&&overlay.extendData.dir)||'up';
      const label=String((overlay.extendData&&overlay.extendData.label)||'');
      const x=coordinates[0].x,y=coordinates[0].y;
      const up=dir==='up';
      const color=up?'#14532d':'#7f1d1d';
      const signColor=up?'#15803d':'#b91c1c';
      const chipBg=dark?'rgba(248,250,252,.96)':'rgba(255,255,255,.98)';
      const gap=9, tw=Math.max(44,label.length*7.1+12), th=18;
      if(up){
        const tipY=y+gap, baseY=tipY+8, boxY=baseY+2, textY=boxY+th/2;
        return [
          {type:'polygon',attrs:{coordinates:[{x,y:tipY},{x:x-5,y:baseY},{x:x+5,y:baseY}]},styles:{style:'fill',color:signColor,borderColor:color,borderSize:1}},
          {type:'rect',attrs:{x:x-tw/2,y:boxY,width:tw,height:th},styles:{style:'stroke_fill',fillColor:chipBg,borderColor:color,borderSize:1.2,borderRadius:3}},
          {type:'text',attrs:{x:x,y:textY,text:label,align:'center',baseline:'middle'},styles:{color:color,size:11,weight:'bold',backgroundColor:'transparent',borderSize:0}}
        ];
      }
      const tipY=y-gap, baseY=tipY-8, boxY=baseY-2-th, textY=boxY+th/2;
      return [
        {type:'polygon',attrs:{coordinates:[{x,y:tipY},{x:x-5,y:baseY},{x:x+5,y:baseY}]},styles:{style:'fill',color:signColor,borderColor:color,borderSize:1}},
        {type:'rect',attrs:{x:x-tw/2,y:boxY,width:tw,height:th},styles:{style:'stroke_fill',fillColor:chipBg,borderColor:color,borderSize:1.2,borderRadius:3}},
        {type:'text',attrs:{x:x,y:textY,text:label,align:'center',baseline:'middle'},styles:{color:color,size:11,weight:'bold',backgroundColor:'transparent',borderSize:0}}
      ];
    }});}catch(e){}
  /* --- EMA CROSS MARKERS END --- */
  /* --- ATR% MULTIPLE FROM MA START (rollback-safe overlay registration) --- */
  try{klinecharts.registerOverlay({name:'mpAtrExt',totalStep:1,lock:true,needDefaultPointFigure:false,needDefaultXAxisFigure:false,needDefaultYAxisFigure:false,
    createPointFigures:({coordinates,overlay})=>{
      if(!coordinates||!coordinates[0])return [];
      const d=overlay.extendData||{},above=d.above!==false,text=String(d.text||'');
      const x=coordinates[0].x,y=coordinates[0].y;
      if(!Number.isFinite(x)||!Number.isFinite(y))return [];
      const col=above?(dark?'#4ade80':'#16a34a'):(dark?'#f87171':'#dc2626');
      const chipBg=dark?'rgba(15,23,42,.92)':'rgba(255,255,255,.95)';
      const th=15,tw=Math.max(16,text.length*6.4+8);
      if(above){
        const boxY=y-7-th,tipY=y-2,baseY=y-7;
        return [
          {type:'rect',attrs:{x:x-tw/2,y:boxY,width:tw,height:th},styles:{style:'stroke_fill',fillColor:chipBg,borderColor:col,borderSize:1,borderRadius:3}},
          {type:'polygon',attrs:{coordinates:[{x:x,y:tipY},{x:x-3,y:baseY},{x:x+3,y:baseY}]},styles:{style:'fill',color:col,borderColor:col,borderSize:0}},
          {type:'text',attrs:{x:x,y:boxY+th/2,text:text,align:'center',baseline:'middle'},styles:{color:col,size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}}
        ];
      }
      const tipY=y+2,baseY=y+7,boxY=baseY;
      return [
        {type:'rect',attrs:{x:x-tw/2,y:boxY,width:tw,height:th},styles:{style:'stroke_fill',fillColor:chipBg,borderColor:col,borderSize:1,borderRadius:3}},
        {type:'polygon',attrs:{coordinates:[{x:x,y:tipY},{x:x-3,y:baseY},{x:x+3,y:baseY}]},styles:{style:'fill',color:col,borderColor:col,borderSize:0}},
        {type:'text',attrs:{x:x,y:boxY+th/2,text:text,align:'center',baseline:'middle'},styles:{color:col,size:10,weight:'bold',backgroundColor:'transparent',borderSize:0}}
      ];
    }});}catch(e){}
  /* --- ATR% MULTIPLE FROM MA END --- */
  STAGE_CANDLES_REG();
  chart=klinecharts.init('chart');chart.setTimezone('Asia/Kolkata');chart.setStyles(chartStyles());applyPriceAutoFit();
  chart.setSymbol({ticker:P.symbol,pricePrecision:2,volumePrecision:0});chart.setPeriod({span:1,type:PERIOD[tf]});
  chart.setLocale('en-US');
  chart.setFormatter({formatDate:({timestamp,template,type})=>{
    if(timestamp==null||!Number.isFinite(Number(timestamp)))return '';
    const p=istParts(timestamp),long=type==='tooltip'||type==='crosshair';
    if(long)return tf==='M'?(MON[p.m]+' '+p.y):fmtTs(timestamp);
    const tpl=String(template||'');
    if(tf==='M'||(/YYYY/.test(tpl)&&!/DD/.test(tpl)))return MON[p.m]+' '+p.y;
    return p2(p.d)+'-'+p2(p.m+1)+'-'+p.y;
  }});
  chart.setDataLoader({getBars:({callback})=>callback(data)});
  // --- INDICATOR MENU START (rollback-safe) ---
  renderSmaRows();
  wrapSma150ForStage();
  syncSmas();
  wrapStageIndsForOrder();
  if(on.vol) IND.vol();
  if(on.hve) IND.hve();
  if(on.rs) IND.rs();
  if(on.cross) { try{IND.cross();}catch(e){} }
  if(on.ad) { try{IND.ad();}catch(e){} }
  const _ic=(id,v)=>{const e=$(id); if(e) e.checked=!!v;};
  _ic('i_cross',on.cross); _ic('i_rs',on.rs); _ic('i_vcp',on.vcp); _ic('i_base',on.base); _ic('i_darvas',on.darvas);
  _ic('i_ema1020',on.ema1020); _ic('i_ema2050',on.ema2050); _ic('i_ema50200',on.ema50200); _ic('i_ad',on.ad);
  _ic('i_atrext',on.atrext);
  _ic('i_stagec',on.stagec);
  document.querySelectorAll('#vmode button').forEach(b=>b.classList.toggle('on', b.dataset.v===(on.hve?'hve':(on.vol?'vol':'off'))));
  syncIndCount();
  // --- INDICATOR MENU END ---
  setType(chartType,false);
  if(on.stagec){ try{ const _sv=loadSettings(); const _keep=!!(_sv&&_sv.on&&_sv.on.stagec===true); enterStageFocus(false,_keep); }catch(e){} }
  chart.subscribeAction('onCrosshairChange',c=>{
    if(!c||c.x==null){legend();hideHinfo();return;}
    let i;
    try{const r=chart.convertFromPixel({x:c.x,y:c.y},{paneId:'candle_pane'});i=r&&r.dataIndex;}catch(e){}
    const ok=typeof i==='number'&&i>=0&&i<data.length;
    legend(ok?i:undefined);
    // --- HOVER INFO START (chip-aware popup) ---
    if(ok)showHinfo(i,c.x,c.y);else hideHinfo();
    // --- HOVER INFO END ---
  });
  $('chart').addEventListener('mouseleave',()=>{legend();hideHinfo();});
  // --- INDICATOR MENU START (rollback-safe) ---
  function openIndMenu(open){
    const w=$('indwrap'); if(!w) return;
    w.classList.toggle('open', !!open);
    const b=$('indbtn'); if(b) b.setAttribute('aria-expanded', open?'true':'false');
  }
  const _ib=$('indbtn'); if(_ib) _ib.addEventListener('click',function(e){ e.stopPropagation(); openIndMenu(!$('indwrap').classList.contains('open')); });
  document.addEventListener('click',function(e){ const w=$('indwrap'); if(w && !w.contains(e.target)) openIndMenu(false); });
  const _smaAdd=$('smaAdd'); if(_smaAdd) _smaAdd.addEventListener('click',function(){
    const n=Math.round(Number(($('smaPeriod').value||'').trim()));
    if(!Number.isFinite(n) || n<2 || n>500){ alert('Enter SMA period between 2 and 500.'); return; }
    const id='sma'+n+'_'+Math.random().toString(36).slice(2,7);
    const color=($('smaColor')&&$('smaColor').value)||'#0ea5e9';
    const width=Number(($('smaWidth')&&$('smaWidth').value)||1.5);
    const pattern=($('smaPattern')&&$('smaPattern').value)||'solid';
    smaDefs.push({n:n,on:true,color:color,width:width,pattern:pattern,id:id,builtin:false});
    if($('smaPeriod')) $('smaPeriod').value='';
    renderSmaRows(); applySmaDef(smaDefs[smaDefs.length-1]); legend(); hideHinfo(); syncIndCount(); persistSettings();
  });
  function bindCheck(id, key, fn){ const el=$(id); if(!el) return; el.addEventListener('change',function(){ on[key]=!!this.checked; if(fn) fn(); syncIndCount(); persistSettings(); }); }
  bindCheck('i_cross','cross',function(){ try{ if(on.cross) IND.cross(); else dropInd('cross'); }catch(e){} hideHinfo(); try{chart.resize();}catch(e){} });
  bindCheck('i_ema1020','ema1020',function(){ drawEmaCross(); });
  bindCheck('i_ema2050','ema2050',function(){ drawEmaCross(); });
  bindCheck('i_ema50200','ema50200',function(){ drawEmaCross(); });
  bindCheck('i_rs','rs',function(){ if(on.rs) IND.rs(); else dropInd('rs'); hideHinfo(); });
  bindCheck('i_ad','ad',function(){ try{if(on.ad) IND.ad(); else dropInd('ad');}catch(e){} hideHinfo(); try{chart.resize();}catch(e){} });
  bindCheck('i_vcp','vcp',function(){ drawVcp(); });
  bindCheck('i_base','base',function(){ drawBases(); });
  bindCheck('i_darvas','darvas',function(){ drawDarvas(); });
  bindCheck('i_atrext','atrext',function(){ drawAtrExt(); hideHinfo(); });
  const _scb=$('i_stagec'); if(_scb) _scb.addEventListener('change',function(){ if(this.checked) enterStageFocus(true,false); else exitStageFocus(true); });
  const _si=$('stage_info'); if(_si) _si.addEventListener('click',function(e){
    e.stopPropagation(); e.preventDefault();
    const h=$('stageHelp'); if(!h) return;
    const open=h.style.display==='none'||!h.style.display;
    h.style.display=open?'block':'none';
    _si.setAttribute('aria-expanded',open?'true':'false');
  });
  const _ai=$('atrext_info'); if(_ai) _ai.addEventListener('click',function(e){
    e.stopPropagation(); e.preventDefault();
    const h=$('atrextHelp'); if(!h) return;
    const open=h.style.display==='none'||!h.style.display;
    h.style.display=open?'block':'none';
    _ai.setAttribute('aria-expanded',open?'true':'false');
  });
  document.querySelectorAll('#vmode button').forEach(btn=>btn.addEventListener('click',function(){
    const v=this.dataset.v;
    on.vol = (v==='vol'); on.hve = (v==='hve');
    document.querySelectorAll('#vmode button').forEach(b=>b.classList.toggle('on', b===btn));
    if(on.vol) IND.vol(); else dropInd('vol');
    if(on.hve) IND.hve(); else dropInd('hve');
    hideHinfo(); syncIndCount(); persistSettings();
  }));
  // --- INDICATOR MENU END ---
  $('chart').addEventListener('mouseup',()=>setTimeout(commitDraw,40));
  $('chart').addEventListener('contextmenu',()=>setTimeout(commitDraw,60));
  setTimeout(()=>{
    if(on.cross&&!chart.getIndicators({name:'MP_SMA_CROSS'}).length)IND.cross();
    drawBases();drawVcp();drawDarvas();drawEmaCross();drawAtrExt();restoreDraw(readSaved());setDrawHidden(readHidden(),false);
    const cur=serializeDraw();hist=[cur];future=[];lastSnap=JSON.stringify(cur);
    applyView();legend();
  },250);
  new ResizeObserver(()=>{chart.resize();applyView();}).observe($('chart'));
}
$('rng').innerHTML=RLIST.map(r=>'<button type="button" data-r="'+r+'">'+r+'</button>').join('');
$('rng').onclick=e=>{const r=e.target.dataset&&e.target.dataset.r;if(r)setRange(r,true);};
$('tf').onclick=e=>{const t=e.target.dataset&&e.target.dataset.t;if(t&&t!==tf)setTF(t);};
function barStyle(hide){
  const c=hide?'rgba(0,0,0,0)':null,g='#94a3b8';
  return {upColor:c||pal.up,downColor:c||pal.dn,noChangeColor:c||g,upBorderColor:c||pal.up,downBorderColor:c||pal.dn,noChangeBorderColor:c||g,
          upWickColor:c||pal.up,downWickColor:c||pal.dn,noChangeWickColor:c||g};
}
function setType(v,save){
  chartType=v;
  const hlc=v==='hlc';
  if($('ctype')) $('ctype').value=v;
  chart.setStyles({candle:{type:hlc?'ohlc':v,bar:barStyle(hlc)}});
  try{chart.removeIndicator({name:'MP_HLC'});}catch(e){}
  if(hlc)chart.createIndicator({name:'MP_HLC',paneId:'candle_pane',createTooltipDataSource:BLANK},true);
  if(save) persistSettings();
}
$('ctype').onchange=e=>setType(e.target.value,true);
const _zin=$('zin'); if(_zin) _zin.onclick=()=>{if(!chart)return;const b=chart.getBarSpace().bar||6;setZoom(b*1.3,true);};
const _zout=$('zout'); if(_zout) _zout.onclick=()=>{if(!chart)return;const b=chart.getBarSpace().bar||6;setZoom(b/1.3,true);};

/* --- FULL SCREEN TOGGLE START (rollback-safe) --- */
let mpExpanded=false,mpOldFrameH=null,mpOldFrameMargin=null;
function fsSyncLabel(){
  const b=$('fsbtn'); if(!b)return;
  const txt=mpExpanded?'Normal size':'Full screen';
  b.title = mpExpanded ? 'Exit full screen' : 'Full screen';
  b.setAttribute('aria-label', txt);
  // keep icon SVG (do not replace with text)
  b.setAttribute('aria-pressed',mpExpanded?'true':'false');
}
function fsAfter(){ try{ if(chart) chart.resize(); }catch(e){} applyView(); }
function fsApplyFrameSize(big){
  try{
    const f=window.frameElement; if(!f)return;
    const w=f.parentElement;
    if(big){
      if(mpOldFrameH==null){ const ah=f.getAttribute('height'); mpOldFrameH=f.style.height||(ah?ah+'px':''); }
      if(mpOldFrameMargin==null) mpOldFrameMargin=w?w.style.marginBottom:'';
      const ph=(window.parent&&window.parent.innerHeight)||window.innerHeight||900;
      let top=0;
      try{
        const pf=(window.parent&&window.parent.frameElement)||null;
        const pr=pf&&pf.getBoundingClientRect?pf.getBoundingClientRect():{top:0};
        const fr=f.getBoundingClientRect();
        top=Math.max(0,Number(pr.top)||0)+Math.max(0,Number(fr.top)||0);
      }catch(e){ try{ top=Math.max(0,Number(f.getBoundingClientRect().top)||0);}catch(e2){} }
      const baseH=parseInt(mpOldFrameH,10)||760;
      const avail=Math.round(ph-top-16);
      const target=Math.round(ph*0.92);
      const h=Math.max(baseH, avail, target, 480);
      f.style.height=h+'px'; f.setAttribute('height',String(h));
      if(w){ const o=w.getBoundingClientRect().height; w.style.marginBottom=Math.max(0,h-o)+'px'; }
      try{ f.scrollIntoView({block:'start',behavior:'instant'}); }catch(e){}
    }else{
      if(mpOldFrameH!=null){ f.style.height=mpOldFrameH; f.setAttribute('height',String(mpOldFrameH).replace(/px$/,'')); }
      if(w&&mpOldFrameMargin!=null) w.style.marginBottom=mpOldFrameMargin;
      mpOldFrameH=null; mpOldFrameMargin=null;
    }
  }catch(e){}
}
function fsSet(expanded){
  mpExpanded=!!expanded;
  document.body.classList.toggle('mp-expanded',mpExpanded);
  fsApplyFrameSize(mpExpanded);
  fsSyncLabel();
  setTimeout(fsAfter,80);
}
const _fs=$('fsbtn');
if(_fs) _fs.addEventListener('click',()=>fsSet(!mpExpanded));
document.addEventListener('keydown',e=>{ if(e&&e.key==='Escape'&&mpExpanded) fsSet(false); });
fsSyncLabel();
/* --- FULL SCREEN TOGGLE END --- */
/* Indicator controls moved to Indicators menu (v1). Old chip handlers removed for rollback-safe cleanup. */
$('tools').onclick=e=>{
  const b=e.target&&e.target.closest?e.target.closest('button'):null;if(!b)return;
  if(b.id==='tdraw'){toggleToolPanel();return;}
  if(b.dataset.tool){startDraw(b.dataset.tool);return;}
  if(b.id==='uundo')undoDraw();
  else if(b.id==='uredo')redoDraw();
  else if(b.id==='udel')deleteDraw();
  else if(b.id==='uclear')clearDraw();
  else if(b.id==='uhide')setDrawHidden(!drawHidden);
};
document.addEventListener('keydown',e=>{
  const k=(e.key||'').toLowerCase();
  if((e.ctrlKey||e.metaKey)&&k==='z'){e.preventDefault();e.shiftKey?redoDraw():undoDraw();}
  else if((e.ctrlKey||e.metaKey)&&k==='y'){e.preventDefault();redoDraw();}
  else if(k==='delete'||k==='backspace'){e.preventDefault();deleteDraw();}
  else if(k==='escape'){dropIncomplete();setActiveTool(null);}
});
/* --- CHART KEYBOARD NAV START (rollback-safe) --- */
function mpChartStep(delta){
  try{
    let d=window.parent&&window.parent.document;
    if(!d||!d.querySelector('[data-testid="stDialog"]')){
      const w=window.parent&&window.parent.parent;d=w&&w.document;
    }
    if(!d)return false;
    const key=delta<0?'chart_prev':'chart_next';
    const btn=d.querySelector('[data-testid="stDialog"] .st-key-'+key+' button[data-testid="stBaseButton-secondary"]')
           ||d.querySelector('[data-testid="stDialog"] .st-key-'+key+' button')
           ||d.querySelector('.st-key-'+key+' button');
    if(btn&&!btn.disabled){btn.click();return true;}
  }catch(e){}
  return false;
}
document.addEventListener('keydown',e=>{
  if(!e||e.defaultPrevented||e.repeat||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
  if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
  const a=document.activeElement,t=a&&a.tagName;
  if(t==='INPUT'||t==='TEXTAREA'||t==='SELECT'||(a&&a.isContentEditable))return;
  if(activeTool)return;
  if(mpChartStep(e.key==='ArrowRight'?1:-1))e.preventDefault();
});
try{
  const pw=window.parent;
  if(pw&&pw!==window&&pw.document){
    if(pw.__mpChartNavKeyHandler)pw.document.removeEventListener('keydown',pw.__mpChartNavKeyHandler);
    const h=e=>{
      if(!e||e.defaultPrevented||e.repeat||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
      if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
      if(!pw.document.querySelector('[data-testid="stDialog"]'))return;
      if(pw.document.querySelectorAll('[role="dialog"]').length>1)return;
      const a=pw.document.activeElement,t=a&&a.tagName;
      if(t==='INPUT'||t==='TEXTAREA'||t==='SELECT'||(a&&a.isContentEditable))return;
      if(mpChartStep(e.key==='ArrowRight'?1:-1))e.preventDefault();
    };
    pw.__mpChartNavKeyHandler=h;
    pw.document.addEventListener('keydown',h);
  }
}catch(e){}
/* --- CHART KEYBOARD NAV END --- */
window.addEventListener('beforeunload',()=>writeSaved(serializeDraw()));
document.querySelectorAll('#tf button').forEach(b=>b.classList.toggle('on',b.dataset.t===tf));
document.querySelectorAll('#rng button').forEach(b=>b.classList.toggle('on',b.dataset.r===rng));
start();
</script></body></html>
"""


def chart_explorer(bars, symbol: str, base_start: str, base_end: str, pivot: float,
                   base_history=None, vcp_history=None, darvas_history=None, visible_window="1Y", height: int = 760,
                   info=None, footer: str = "") -> None:
    """Render the transient stock chart: header, D/W/M, range buttons, indicator toggles,
    numbered base boxes, scanner VCP pivot boxes from the last 12 months, Darvas boxes, volume and RS-line panes.
    Everything is drawn in the browser from the bars passed in, so switching timeframe or range
    never reruns Streamlit.

    `base_start` / `base_end` / `pivot` draw an optional manual marker (pass "" / "" / 0 to skip).
    `vcp_history` adds scanner-style VCP boxes with true left/right boundaries and breakout
    markers; `darvas_history` adds an isolated Darvas overlay. Both have their own chips and the
    base markers stay independent.
    `info` fills the header (symbol, company, price, RS, stage...); omit it to hide the header.
    """
    window = str(visible_window).upper()
    window = window if window in ("3M", "6M", "1Y", "2Y", "5Y") else "1Y"
    bases = [{k: v for k, v in row.items() if str(k).startswith("_")} for row in (base_history or [])
             if row.get("_start")]
    # --- VCP BOX START (rollback-safe payload) ---
    vcp = [{k: v for k, v in row.items() if str(k).startswith("_")}
           for row in (vcp_history or []) if row.get("_left")]
    # --- VCP BOX END ---
    # --- DARVAS BOX START (rollback-safe payload) ---
    darvas = [{k: v for k, v in row.items() if str(k).startswith("_")}
              for row in (darvas_history or []) if row.get("_top_date")]
    # --- DARVAS BOX END ---
    payload = json.dumps({"symbol": symbol, "bars": bars, "start": base_start or "", "end": base_end or "",
                          "pivot": float(pivot or 0), "bases": bases,
                          # --- VCP BOX START (rollback-safe payload) ---
                          "vcp": vcp,
                          # --- VCP BOX END ---
                          # --- DARVAS BOX START (rollback-safe payload) ---
                          "darvas": darvas,
                          # --- DARVAS BOX END ---
                          "range": window,
                          "height": int(height), "info": info, "footer": footer}).replace("</", "<\\/")
    html = _CHART_HTML.replace("__KLINE_SRC__", _KLINE_SRC).replace("__PAYLOAD__", payload)
    _embed(html, int(height))
