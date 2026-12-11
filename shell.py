"""Look & feel of the demo: CSS ported from MarketPulse_all_scans_preview.html and
small HTML builders. Streamlit supplies the behaviour; this file supplies the skin."""
from html import escape as esc

FONT_IMPORT = "@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&display=swap');"

BASE_CSS = r"""
:root{--font:var(--ui-font);
  --display:'Space Grotesk',var(--ui-font);
  --navh:66px;--maxw:1560px;--r:18px}

/* ---------- Streamlit chrome off ---------- */
header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stDecoration"],
[data-testid="stStatusWidget"],[data-testid="stAppDeployButton"],footer,#MainMenu{display:none!important}
.stApp{
  background-color:var(--bg)!important;
  background-image:
    radial-gradient(1100px 560px at 8% -14%, color-mix(in srgb,var(--accent) 8%,transparent), transparent 64%),
    radial-gradient(900px 460px at 94% -10%, color-mix(in srgb,var(--accent2) 7%,transparent), transparent 62%)!important;
  background-attachment:fixed;
  color:var(--text)!important;-webkit-font-smoothing:antialiased;
}
[data-testid="stMainBlockContainer"],.block-container{max-width:var(--maxw)!important;padding:0 22px 40px!important}

/* ---------- top bar ---------- */
.st-key-topbar{
  position:sticky;top:0;z-index:60;margin:0 -22px;padding:0 22px;
  background:color-mix(in srgb,var(--bg) 88%,transparent);
  -webkit-backdrop-filter:saturate(180%) blur(14px);backdrop-filter:saturate(180%) blur(14px);
  border-bottom:1px solid var(--line);
}
.st-key-topbar div[data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:10px;min-height:var(--navh);align-items:center}
.st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]{width:auto!important;flex:0 0 auto!important;min-width:0!important}
.st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:has(.st-key-top_stock_search){flex:1 1 auto!important}
.st-key-topbar [data-testid="stVerticalBlock"]{gap:0}
.x-brand{display:flex;align-items:center;gap:10px;min-width:0;flex:none}
.x-logo-tile{width:38px;height:38px;flex:none;border-radius:11px;display:grid;place-items:center;
  background:linear-gradient(135deg,var(--accent),var(--accent2));
  box-shadow:0 6px 16px var(--glow),inset 0 1px 0 rgba(255,255,255,.35)}
.x-logo-tile svg{width:22px;height:22px;display:block}
.x-brandtext{display:flex;flex-direction:column;gap:3px;min-width:0}
.x-wordmark{font-family:var(--display);font-weight:700;font-size:18px;letter-spacing:-.025em;line-height:1;white-space:nowrap;color:var(--text)}
.x-wordmark b{font-weight:700;background:linear-gradient(90deg,var(--accent),var(--accent2));
  -webkit-background-clip:text;background-clip:text;color:transparent}
.x-wordmark .x-num{font-weight:600;color:var(--muted);letter-spacing:-.01em;margin-left:1px}
.x-tagline{font-size:10.5px;line-height:1;color:var(--muted);font-weight:500;letter-spacing:.01em;white-space:nowrap}

/* nav pills = st.popover triggers */
[class*="st-key-nav_"] button,[class*="st-key-navm_"] button{
  height:38px;min-height:38px;padding:0 14px;border:0!important;border-radius:999px;background:transparent!important;
  color:var(--muted)!important;font-size:13px;font-weight:650;box-shadow:none!important;white-space:nowrap;
}
[class*="st-key-nav_"] button p,[class*="st-key-navm_"] button p{font-size:13px;font-weight:650;color:inherit!important}
[class*="st-key-nav_"] button:hover,[class*="st-key-navm_"] button:hover{background:var(--surface2)!important;color:var(--text)!important}
[class*="st-key-nav_"] button svg,[class*="st-key-navm_"] button svg{color:inherit;opacity:.7}
.x-nav-active button{color:var(--accent)!important;background:color-mix(in srgb,var(--accent) 11%,transparent)!important}

/* search pill */
.st-key-top_stock_search{max-width:720px;margin-left:auto}
.st-key-top_stock_search [data-baseweb="select"]{border-radius:999px!important;background:var(--surface2)!important}
.st-key-top_stock_search [data-baseweb="select"] div{background:transparent!important}
.st-key-top_stock_search [data-baseweb="select"]>div{border-radius:999px!important;height:40px;min-height:40px;
  border:1px solid var(--line)!important;padding-left:8px}
.st-key-top_stock_search input{color:var(--text)!important;-webkit-text-fill-color:var(--text)!important}
.st-key-top_stock_search [data-baseweb="select"]>div:focus-within{background:var(--surface)!important;border-color:var(--accent)!important;box-shadow:0 0 0 4px var(--glow)}
.st-key-top_stock_search input{font-size:12.5px;font-weight:500}
.st-key-top_stock_search [data-baseweb="select"] svg{opacity:.55}

/* status + theme + icon buttons */
.x-live{display:inline-flex;align-items:center;gap:7px;height:34px;padding:0 11px;border:1px solid var(--line);
  border-radius:999px;background:var(--surface2);color:var(--muted);font-size:11px;font-weight:650;white-space:nowrap}
.x-live .x-dot{width:7px;height:7px;border-radius:50%;background:var(--good);
  box-shadow:0 0 0 3px color-mix(in srgb,var(--good) 18%,transparent);animation:lpulse 2.2s ease-out infinite}
@keyframes lpulse{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--good) 45%,transparent)}
  70%{box-shadow:0 0 0 7px transparent}100%{box-shadow:0 0 0 0 transparent}}
.st-key-themebtn button{width:38px;height:38px;min-height:38px;padding:0;border-radius:11px;border:1px solid var(--line)!important;
  background:var(--surface)!important;color:var(--text)!important;font-size:15px;box-shadow:none!important}
.st-key-themebtn button:hover{border-color:var(--accent)!important;color:var(--accent)!important}

.st-key-open_mom{padding:0 16px 14px}

/* ---------- popover menus ---------- */
[data-testid="stPopoverBody"]{
  background:var(--surface)!important;color:var(--text);border:1px solid var(--line)!important;border-radius:14px!important;
  box-shadow:var(--shadow)!important;padding:8px!important;max-height:calc(100vh - 90px);overflow:auto}
[data-testid="stPopoverBody"]:has([class*="st-key-menu_"]:not(.st-key-menu_settings)),[data-testid="stPopoverBody"]:has([class*="st-key-menum_"]){width:min(382px,94vw)}
[data-testid="stPopoverBody"]:has(.st-key-menu_settings){width:min(1180px,96vw)!important;max-width:min(1180px,96vw)!important;
  padding:18px 20px 14px!important;transform:translate(calc((100vw - min(1180px,96vw))/2),56px)!important}
.x-menu-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 9px 7px;
  border-bottom:1px solid var(--line);margin-bottom:5px;color:var(--muted);font-size:10px;font-weight:800;
  letter-spacing:.12em;text-transform:uppercase}
.x-menu-head span{letter-spacing:0;text-transform:none;font-weight:600;font-size:10.5px;opacity:.85}
.x-menu-item{display:flex;align-items:center;gap:10px;padding:8px 9px;border-radius:9px;color:var(--text);
  transition:background .13s ease,color .13s ease}
.x-menu-item .x-mi{width:28px;height:28px;flex:none;border-radius:8px;display:grid;place-items:center;
  background:color-mix(in srgb,var(--accent) 9%,var(--surface2));color:var(--accent);font-size:12px;font-weight:800}
.x-menu-item .x-mt{display:flex;flex-direction:column;gap:1px;min-width:0}
.x-menu-item .x-mt b{font-size:12.5px;font-weight:650;line-height:1.2}
.x-menu-item .x-mt small{font-size:10.5px;color:var(--muted);line-height:1.25}
.x-menu-item .x-mcount{margin-left:auto;flex:none;min-width:24px;height:20px;padding:0 6px;border-radius:999px;
  display:inline-grid;place-items:center;background:var(--surface2);border:1px solid var(--line);
  color:var(--muted);font-size:9.5px;font-weight:800;font-variant-numeric:tabular-nums}
.x-menu-item.x-active{background:color-mix(in srgb,var(--accent) 8%,transparent)}
[class*="st-key-cb_menu"]:hover .x-menu-item{background:var(--surface2);color:var(--accent)}
[class*="st-key-menu_"] [data-testid="stVerticalBlock"],[class*="st-key-menum_"] [data-testid="stVerticalBlock"]{gap:2px}

/* ---------- overlay-button cards (whole card clickable) ---------- */
[class*="st-key-cb_"]{position:relative}
[class*="st-key-cb_"] [data-testid="stVerticalBlock"]{gap:0}
[class*="st-key-cb_"] [data-testid="stElementContainer"]:has(button){position:absolute!important;inset:0;z-index:5;width:100%!important;height:100%!important;margin:0!important}
[class*="st-key-cb_"] [data-testid="stButton"],[class*="st-key-cb_"] [data-testid="stButton"] button{width:100%;height:100%;min-height:0;padding:0}
[class*="st-key-cb_"] button{opacity:0;cursor:pointer;border:0;background:transparent}

/* ---------- hero (today) ---------- */
.st-key-today{position:relative;overflow:hidden;isolation:isolate;border:1px solid var(--line);border-radius:22px;
  background:linear-gradient(150deg,var(--surface) 28%,color-mix(in srgb,var(--surface2) 76%,var(--surface)));
  box-shadow:var(--shadow);padding:20px 20px 18px;margin-top:24px}
.st-key-today:before{content:"";position:absolute;z-index:-1;right:-90px;top:-130px;width:430px;height:330px;border-radius:50%;
  background:radial-gradient(closest-side,color-mix(in srgb,var(--accent) 16%,transparent),transparent 72%),
             radial-gradient(closest-side at 70% 60%,color-mix(in srgb,var(--accent2) 13%,transparent),transparent 72%);
  filter:blur(4px);pointer-events:none}
.x-today-top{display:flex;align-items:flex-start;justify-content:space-between;gap:22px}
.x-today-copy{min-width:0}
.x-eyebrow{display:inline-flex;align-items:center;gap:7px;padding:5px 10px;border-radius:999px;
  border:1px solid color-mix(in srgb,var(--accent) 24%,var(--line));background:color-mix(in srgb,var(--accent) 8%,transparent);
  color:var(--accent);font-size:9.5px;font-weight:800;letter-spacing:.11em;text-transform:uppercase;white-space:nowrap}
.x-eyebrow .x-dot{width:6px;height:6px;border-radius:50%;background:var(--good);box-shadow:0 0 0 3px color-mix(in srgb,var(--good) 17%,transparent)}
.x-today h1{font-family:var(--display)!important;font-size:clamp(27px,2.7vw,37px);line-height:1.04;letter-spacing:-.045em;
  font-weight:700;margin:10px 0 5px;padding:0;color:var(--text)}
.x-today .x-desc{color:var(--muted);font-size:13px;line-height:1.48;max-width:760px;margin:0}
.x-today .x-desc b{color:var(--text);font-weight:700}
.x-status-card{max-width:620px;min-width:300px;padding:12px;border:1px solid var(--line);border-radius:14px;
  background:color-mix(in srgb,var(--surface) 72%,transparent);box-shadow:var(--shadow-sm)}
.x-status-k{font-size:9.5px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:0 0 8px}
.x-status-sub{margin-top:8px;font-size:10px;color:var(--muted);opacity:.85}
.x-pills{display:flex;flex-wrap:wrap;gap:7px}
.x-pill{display:inline-flex;align-items:center;gap:5px;padding:5px 10px;border-radius:999px;border:1px solid var(--line);
  background:color-mix(in srgb,var(--surface) 86%,transparent);color:var(--muted);font-size:10.5px;box-shadow:var(--shadow-sm);white-space:nowrap}
.x-pill b{color:var(--text);font-weight:750}
.x-pill.x-ok{color:var(--good);border-color:color-mix(in srgb,var(--good) 34%,var(--line));background:color-mix(in srgb,var(--good) 7%,var(--surface))}
.x-pill.x-ok b{color:var(--good)}

/* quick links under the hero copy (real buttons) */
.st-key-todaylinks{margin-top:-4px}
.st-key-todaylinks [data-testid="stHorizontalBlock"]{gap:6px 18px;flex-wrap:wrap!important}
.st-key-todaylinks div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]{width:auto!important;flex:0 0 auto!important;min-width:0!important}
.st-key-todaylinks button{padding:0;min-height:0;height:auto;border:0!important;background:transparent!important;box-shadow:none!important;
  color:var(--muted)!important;font-size:12.5px;font-weight:500}
.st-key-todaylinks button:hover{color:var(--accent)!important}
.st-key-todaylinks button p{font-size:12.5px;color:inherit!important}

/* KPI grid */
.st-key-kpis [data-testid="stHorizontalBlock"]{display:grid!important;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}
.st-key-kpis div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]{width:auto!important;min-width:0!important;flex:none!important}
.x-kpi{position:relative;overflow:hidden;min-width:0;padding:12px 11px 11px 14px;border:1px solid var(--line);border-radius:14px;
  background:linear-gradient(155deg,var(--surface),color-mix(in srgb,var(--surface2) 82%,var(--surface)));
  box-shadow:var(--shadow-sm);transition:transform .18s ease,box-shadow .18s ease}
[class*="st-key-cb_kpi"]:hover .x-kpi{transform:translateY(-2px);box-shadow:var(--shadow)}
.x-kpi:before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:linear-gradient(180deg,var(--accent),var(--accent2))}
.x-kpi.x-c2:before{background:linear-gradient(180deg,var(--chart2),var(--accent))}
.x-kpi.x-c3:before{background:linear-gradient(180deg,var(--good),var(--chart2))}
.x-kpi.x-c4:before{background:linear-gradient(180deg,var(--chart4),var(--chart5))}
.x-kpi.x-c5:before{background:linear-gradient(180deg,var(--chart1),var(--chart4))}
.x-kpi.x-c6:before{background:linear-gradient(180deg,var(--chart3),var(--accent2))}
.x-kpi .x-ic{position:absolute;right:8px;top:8px;width:25px;height:25px;border-radius:8px;background:var(--glow);display:grid;place-items:center;font-size:11px}
.x-kpi .x-l{font-size:9px;font-weight:800;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:24px}
.x-kpi .x-v{font-size:24px;font-weight:800;line-height:1.08;letter-spacing:-.035em;margin-top:6px;color:var(--text)}
.x-kpi .x-s{font-size:9.5px;color:var(--muted);margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.x-kpi.x-hot .x-v{color:var(--accent)}.x-kpi.x-good .x-v{color:var(--good)}.x-kpi.x-blue .x-v{color:var(--chart2)}
.x-kpi.x-amber .x-v{color:var(--chart4)}.x-kpi.x-muted .x-v{color:var(--muted)}

/* ---------- sections & panels ---------- */
.x-section-head{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;flex-wrap:wrap;margin:10px 0 2px}
.x-section-kicker{font-size:9.5px;font-weight:800;letter-spacing:.15em;text-transform:uppercase;color:var(--accent)}
.x-section-head h2{font-family:var(--display)!important;font-size:clamp(21px,2vw,27px);letter-spacing:-.035em;line-height:1.1;margin:5px 0 4px;padding:0;font-weight:700}
.x-section-head p{color:var(--muted);font-size:12.5px;line-height:1.45;margin:0;max-width:720px}
.x-chip{display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 10px;border-radius:999px;border:1px solid var(--line);
  background:var(--surface);color:var(--muted);font-size:10.5px;font-weight:650;white-space:nowrap}
.x-chip .x-dot{width:6px;height:6px;border-radius:50%;background:var(--accent)}
.x-chip.x-good{color:var(--good);border-color:color-mix(in srgb,var(--good) 30%,var(--line))}.x-chip.x-good .x-dot{background:var(--good)}
.x-section-tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}

.x-panel{border:1px solid var(--line);border-radius:var(--r);background:var(--surface);box-shadow:var(--shadow);overflow:hidden;min-width:0}
.x-panel-head{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.x-panel-title{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);display:flex;align-items:center;gap:7px}
.x-panel-title .x-tick{width:7px;height:7px;border-radius:2px;background:var(--accent)}
.x-panel-title span.sub{color:var(--muted);font-weight:500;font-size:10.5px;letter-spacing:0;text-transform:none}
.x-panel-body{padding:14px 16px 15px}
.x-badge{display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:999px;font-size:9.5px;font-weight:750;
  border:1px solid var(--line);background:var(--surface2);color:var(--muted);white-space:nowrap}
.x-badge.x-good{color:var(--good);border-color:color-mix(in srgb,var(--good) 32%,var(--line));background:color-mix(in srgb,var(--good) 8%,transparent)}
.x-badge.x-warn{color:var(--warn);border-color:color-mix(in srgb,var(--warn) 32%,var(--line));background:color-mix(in srgb,var(--warn) 8%,transparent)}
.x-badge.x-bad{color:var(--bad);border-color:color-mix(in srgb,var(--bad) 32%,var(--line));background:color-mix(in srgb,var(--bad) 8%,transparent)}

/* keyed containers that act as panels around Streamlit elements (tables) */
.st-key-panel_momentum,.st-key-panel_sector{border:1px solid var(--line);border-radius:var(--r);background:var(--surface);
  box-shadow:var(--shadow);overflow:hidden;gap:0!important}
.st-key-panel_momentum [data-testid="stVerticalBlock"],.st-key-panel_sector [data-testid="stVerticalBlock"]{gap:0}
.st-key-panel_momentum .x-panel-head,.st-key-panel_sector .x-panel-head{border-radius:0}
.st-key-panel_momentum [data-testid="stElementContainer"]:has(iframe),
.st-key-panel_sector [data-testid="stElementContainer"]:has(iframe){padding:13px 16px 0}
.x-table-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 16px 14px;color:var(--muted);font-size:10.5px;flex-wrap:wrap}
.x-demo-note{display:inline-flex;align-items:center;gap:6px}.x-demo-note .x-dot{width:6px;height:6px;border-radius:50%;background:var(--accent2)}

/* breadth */
.x-breadth-top{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap}
.x-breadth-top .x-big{font-family:var(--display);font-size:22px;letter-spacing:-.03em;line-height:1.05;color:var(--text)}
.x-breadth-top .x-sub{font-size:10.5px;color:var(--muted);margin-top:2px}
.x-advbar{display:flex;height:12px;border-radius:999px;overflow:hidden;background:var(--line);margin:12px 0 7px}
.x-advbar i{display:block;height:100%}
.x-advbar .x-adv{background:linear-gradient(90deg,color-mix(in srgb,var(--good) 72%,var(--chart1)),var(--good))}
.x-advbar .x-unch{background:var(--chart3);opacity:.55}
.x-advbar .x-dec{background:linear-gradient(90deg,var(--chart5),var(--bad))}
.x-adv-legend{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:2px 0 15px}
.x-adv-legend .x-al{padding:8px 10px;border:1px solid var(--line);border-radius:10px;background:var(--surface2);min-width:0}
.x-adv-legend .x-al small{display:block;font-size:9px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);font-weight:750}
.x-adv-legend .x-al b{display:block;font-size:16px;line-height:1.1;margin-top:2px;letter-spacing:-.02em;color:var(--text)}
.x-adv-legend .x-al.x-g b{color:var(--good)}.x-adv-legend .x-al.x-r b{color:var(--bad)}
.x-adv-legend .x-al span{font-size:9.5px;color:var(--muted)}
.x-meters{display:grid;gap:9px}
.x-meter .x-top{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11px;font-weight:600}
.x-meter .x-top span{color:var(--muted);font-weight:500;font-size:10px}.x-meter .x-top b{font-variant-numeric:tabular-nums;font-weight:750}
.x-meter .x-track{height:6px;border-radius:999px;background:var(--surface2);overflow:hidden;margin-top:4px;border:1px solid color-mix(in srgb,var(--line) 60%,transparent)}
.x-meter .x-fill{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,var(--accent),var(--accent2))}
.x-meter .x-fill.x-g{background:linear-gradient(90deg,var(--chart1),var(--good))}
.x-meter .x-fill.x-a{background:linear-gradient(90deg,var(--chart4),var(--chart5))}
.x-signal-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.x-signal{padding:10px 11px;border:1px solid var(--line);border-radius:11px;background:var(--surface2);min-width:0}
.x-signal .x-sl{font-size:9px;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.x-signal .x-sv{font-size:21px;font-weight:800;letter-spacing:-.03em;line-height:1.1;margin-top:5px;color:var(--text)}
.x-signal .x-ss{font-size:9.5px;color:var(--muted);margin-top:2px}
.x-signal.x-g .x-sv{color:var(--good)}.x-signal.x-r .x-sv{color:var(--bad)}.x-signal.x-a .x-sv{color:var(--chart4)}.x-signal.x-b .x-sv{color:var(--chart2)}
.x-market-note{display:flex;gap:9px;align-items:flex-start;margin-top:10px;padding:10px 11px;border:1px solid color-mix(in srgb,var(--accent) 22%,var(--line));
  border-radius:11px;background:color-mix(in srgb,var(--accent) 6%,var(--surface2));color:var(--muted);font-size:10.5px;line-height:1.42}
.x-market-note .x-mi{width:20px;height:20px;flex:none;border-radius:6px;display:grid;place-items:center;background:var(--glow);color:var(--accent);font-size:10px}
.x-market-note b{color:var(--text)}
.x-quad-band{display:flex;flex-wrap:wrap;gap:7px;margin:0}
.x-quad{display:inline-flex;align-items:center;gap:8px;padding:6px 10px;border-radius:9px;border:1px solid var(--line);background:var(--surface2);font-size:10.5px;color:var(--muted)}
.x-quad b{color:var(--text);font-size:12px;font-weight:800}
.x-quad i{width:7px;height:7px;border-radius:50%;background:var(--chart1)}
.x-quad.x-im i{background:var(--chart2)}.x-quad.x-we i{background:var(--chart4)}.x-quad.x-la i{background:var(--chart5)}

/* ---------- scan view ---------- */
.st-key-panel_view{padding:0}
.x-view-top{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;padding:16px 16px 4px}
.x-view-copy{min-width:0;flex:1 1 420px}
.x-view-kicker{display:flex;align-items:center;gap:7px;font-size:9.5px;font-weight:800;letter-spacing:.15em;text-transform:uppercase;color:var(--accent)}
.x-view-kicker .x-dot{width:6px;height:6px;border-radius:50%;background:var(--accent)}
.x-view-title{font-family:var(--display)!important;font-size:clamp(23px,2.4vw,31px);letter-spacing:-.035em;line-height:1.07;margin:6px 0 4px;padding:0;font-weight:700;color:var(--text)}
.x-view-desc{margin:0;color:var(--muted);font-size:12.5px;line-height:1.5;max-width:760px}
.x-view-desc b{color:var(--text)}
.x-view-meta{display:flex;align-items:center;gap:7px;flex-wrap:wrap;justify-content:flex-end}

/* settings mega panel */
.x-mega-top h3{font-family:var(--display);font-size:17px;letter-spacing:-.02em;margin:0 0 3px;color:var(--text)}
.x-mega-top p{margin:0 0 12px;color:var(--muted);font-size:12px}
.x-mega-title{display:flex;align-items:center;gap:7px;font-size:11.5px;font-weight:750;line-height:1.25;margin-bottom:3px;color:var(--text)}
.x-mega-title .x-md{width:7px;height:7px;border-radius:50%;flex:none;background:var(--accent)}
.x-mega-sub{font-size:10.5px;color:var(--muted);line-height:1.4;margin:0 0 6px;min-height:29px}
.x-mega-row{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 0;border-top:1px dashed color-mix(in srgb,var(--line) 82%,transparent);font-size:11.5px;color:var(--muted)}
.x-mega-row b{color:var(--text);font-weight:650;font-size:11.5px;text-align:right}
.x-mega-foot{display:flex;align-items:center;gap:7px;margin-top:10px;padding-top:10px;border-top:1px solid var(--line);color:var(--muted);font-size:11px}
.x-mega-foot .x-dot{width:6px;height:6px;border-radius:50%;background:var(--accent2)}
[data-testid="stPopoverBody"]:has(.st-key-menu_settings) [data-testid="stColumn"]{
  padding:10px 12px;border:1px solid var(--line);border-radius:13px;
  background:linear-gradient(160deg,var(--surface),color-mix(in srgb,var(--surface2) 68%,var(--surface)))}

/* ---------- footer ---------- */
.x-site-foot{margin:34px -22px 0;border-top:1px solid var(--line);background:color-mix(in srgb,var(--surface) 72%,var(--bg))}
.x-foot-in{max-width:var(--maxw);margin:0 auto;padding:26px 22px 46px;color:var(--muted);font-size:12.5px;line-height:1.62}
.x-foot-in b{color:var(--text);font-weight:750}
.x-foot-credit{margin-top:8px}.x-foot-meta{margin-top:9px;font-size:11.5px}.x-foot-meta .x-sep{opacity:.45;margin:0 6px}
.x-foot-copy{margin-top:16px;padding-top:14px;border-top:1px solid var(--line);font-size:11.5px;opacity:.85}

/* ---------- responsive ---------- */
@media (max-width:1380px){.x-kpi .x-v{font-size:22px}}
@media (max-width:1180px){
    .st-key-kpis [data-testid="stHorizontalBlock"]{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media (max-width:980px){
  [data-testid="stColumn"]:has(.st-key-top_stock_search){display:none}
  .st-key-today [data-testid="stHorizontalBlock"]{flex-wrap:wrap}
  .x-today-top{flex-direction:column;gap:14px}.x-status-card{max-width:none;width:100%;min-width:0}
}
@media (max-width:760px){
  :root{--navh:58px}
  .st-key-topbar div[data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;row-gap:0;min-height:0;padding:8px 0 6px}
  .st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1){flex:1 1 calc(100% - 56px)!important;order:1}
  .st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(7){order:2}
  .st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2),.st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(3),
  .st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(4),.st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(5){order:3}
  .st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(6){display:none}
  .st-key-topbar div[data-testid="stHorizontalBlock"]{column-gap:2px}
  [class*="st-key-nav_"] button{height:34px;min-height:34px;padding:0 9px;gap:0}
  [class*="st-key-nav_"] button p{font-size:11.5px}
  [class*="st-key-nav_"] [data-testid="stIconMaterial"]{display:none}
  [data-testid="stMainBlockContainer"],.block-container{padding:0 14px 40px!important}
  .st-key-topbar{margin:0 -14px;padding:0 14px}
  .x-tagline,.x-live{display:none}
  .x-wordmark{font-size:16px}.x-logo-tile{width:34px;height:34px;border-radius:10px}
  .st-key-today{padding:16px 14px 14px;border-radius:17px;margin-top:16px}
  .x-today h1{font-size:27px}
  .st-key-kpis [data-testid="stHorizontalBlock"]{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .x-kpi{padding:11px 9px 10px 12px;border-radius:12px}.x-kpi .x-v{font-size:21px}
  .x-site-foot{margin:26px -14px 0}
}
@media (max-width:480px){.x-wordmark .x-num{display:none}.x-kpi .x-v{font-size:20px}}
@media (prefers-reduced-motion:reduce){*,*:before,*:after{animation-duration:.01ms!important;transition-duration:.01ms!important}}

/* ---------- integration with the existing app ---------- */
section[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],[data-testid="collapsedControl"]{display:none!important}
[data-testid="stMainBlockContainer"],.block-container{padding-top:0!important}
.st-key-theme-toggle{flex:none}
.st-key-theme-toggle [role="radiogroup"],.st-key-theme-toggle [data-baseweb="button-group"]{gap:2px;padding:3px;border:1px solid var(--line);
  border-radius:12px;background:var(--surface);box-shadow:var(--shadow-sm)}
.st-key-theme-toggle button{min-height:30px!important;padding:0 9px!important;border:0!important;border-radius:9px!important;background:transparent!important;box-shadow:none!important}
.st-key-theme-toggle button[aria-checked="true"],.st-key-theme-toggle button[data-testid$="Active"]{background:color-mix(in srgb,var(--accent) 16%,transparent)!important}

.x-back{margin:14px 0 8px}
.st-key-back_btn button{border-radius:999px!important;min-height:34px;padding:0 14px!important;border:1px solid var(--line)!important;background:var(--surface)!important;
  box-shadow:var(--shadow-sm)!important;font-size:12px!important;font-weight:650!important}
.st-key-back_btn{margin:14px 0 2px}

/* single-scan view: the whole screen becomes one rounded panel */
.st-key-panel_view{border:1px solid var(--line);border-radius:var(--r);background:var(--surface);box-shadow:var(--shadow);padding:16px 18px 18px;margin-top:8px}
.st-key-panel_view .viewhead{line-height:1.3}
.st-key-panel_view .viewhead>b{display:block;font-family:var(--display);font-size:clamp(23px,2.4vw,31px);letter-spacing:-.035em;font-weight:700;line-height:1.1}
.st-key-panel_view .viewhead .cnt{margin:6px 8px 0 0;background:color-mix(in srgb,var(--good) 9%,transparent);color:var(--good);
  border:1px solid color-mix(in srgb,var(--good) 30%,var(--line));font-weight:750}
.st-key-panel_view .viewhead .vd{display:inline;margin:0 8px 0 0;font-size:12.5px}
.st-key-panel_view .viewhead .vd:before{content:""}
/* overview page: plain container, no panel, no view row */
.st-key-panel_plain .st-key-view-row{display:none}
.st-key-panel_plain{margin-top:-18px}
.st-key-today{margin-top:0!important}

/* Research & Help / settings columns inside popovers keep the widgets readable */
[data-testid="stPopoverBody"] .stButton>button{font-size:12px}
.st-key-menu_settings [data-testid="stHorizontalBlock"]{gap:12px}
.st-key-menu_settings .stCaption,.st-key-menu_settings [data-testid="stCaptionContainer"] p{font-size:11px!important;font-weight:500!important;color:var(--muted)!important}
.st-key-open_mom,.st-key-open_more{padding:0 16px 14px}
.x-tlink{display:inline-flex;align-items:center;gap:5px;color:var(--muted)!important;font-weight:500;font-size:12.5px;
  text-decoration:none!important;cursor:pointer}
.x-tlink:hover{color:var(--accent)!important}.x-tlink .x-li{color:var(--accent);font-weight:800;font-size:10.5px}

/* two copies of each nav menu: full labels on desktop, short labels on phones */
[class*="st-key-navm_"]{display:none}
@media (max-width:760px){
  [class*="st-key-nav_scans"],[class*="st-key-nav_lists"],[class*="st-key-nav_research"]{display:none}
  [class*="st-key-navm_"]{display:block}
  [class*="st-key-navm_"] [data-testid="stIconMaterial"],.st-key-nav_settings [data-testid="stIconMaterial"]{display:none}
  .st-key-topbar div[data-testid="stHorizontalBlock"]{column-gap:0!important}
  [class*="st-key-navm_"] button,.st-key-nav_settings button{padding:0 11px!important}
  .st-key-topbar div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1){flex:1 1 calc(100% - 110px)!important}
  .st-key-theme-toggle [role="radiogroup"],.st-key-theme-toggle [data-baseweb="button-group"]{width:max-content}
  .st-key-theme-toggle button{flex:0 0 auto!important;padding:0 6px!important;min-width:0!important}
}

/* ---------- selected / open menu: clearly highlighted ---------- */
[class*="st-key-nav_"] button[aria-expanded="true"],[class*="st-key-navm_"] button[aria-expanded="true"]{
  background:var(--accent)!important;color:var(--on-accent)!important;font-weight:750!important;box-shadow:0 6px 16px var(--glow)!important}
[class*="st-key-nav_"] button[aria-expanded="true"] p,[class*="st-key-navm_"] button[aria-expanded="true"] p{color:var(--on-accent)!important;font-weight:750!important}
.st-key-topbar [class*="st-key-nav"] button{border:1px solid transparent!important}
.st-key-topbar [class*="st-key-nav"] button:hover{border-color:var(--line)!important}
.x-menu-item.x-active{background:color-mix(in srgb,var(--accent) 15%,var(--surface));box-shadow:inset 3px 0 0 var(--accent)}
.x-menu-item.x-active .x-mt b{color:var(--accent);font-weight:800}
.x-menu-item.x-active .x-mi{background:var(--accent);color:var(--on-accent)}
.x-menu-item.x-active .x-mcount{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}

/* newer Streamlit renders selectboxes with react-aria; style both generations */
.st-key-top_stock_search .react-aria-ComboBox>div{background:var(--surface2)!important;border:1px solid var(--line)!important;
  border-radius:999px!important;height:40px;padding-left:8px}
.st-key-top_stock_search .react-aria-ComboBox>div:focus-within{background:var(--surface)!important;border-color:var(--accent)!important;box-shadow:0 0 0 4px var(--glow)}
.st-key-top_stock_search .react-aria-ComboBox input{color:var(--text)!important;-webkit-text-fill-color:var(--text)!important;font-size:12.5px;font-weight:500}
.st-key-top_stock_search .react-aria-ComboBox input::placeholder{color:var(--muted)!important;opacity:1;-webkit-text-fill-color:var(--muted)}
"""


def stylesheet(theme: str, active_nav: str = "") -> str:
    """Stylesheet for the current theme. ui.inject_css() already defines the --mp-* palette per
    theme; here we alias it to the short names this stylesheet uses."""
    warn = "#fbbf24" if theme == "dark" else "#b45309"
    alias = (":root{--bg:var(--mp-bg);--surface:var(--mp-surface);--surface2:var(--mp-surface2);--text:var(--mp-text);"
             "--muted:var(--mp-muted);--line:var(--mp-line);--accent:var(--mp-accent);--accent2:var(--mp-accent2);"
             "--good:var(--mp-good);--bad:var(--mp-bad);--glow:var(--mp-glow);"
             f"--on-accent:{'#04202b' if theme == 'dark' else '#ffffff'};"
             "--shadow:0 14px 38px var(--mp-shadow);--shadow-sm:0 3px 12px var(--mp-shadow);"
             f"--warn:{warn};--chart1:#16a36a;--chart2:#3b82f6;--chart3:#9299a6;--chart4:#e6a323;--chart5:#dc4c5a}}")
    active = (f"[class*=\"st-key-{active_nav}\"] button,[class*=\"st-key-{active_nav.replace('nav_', 'navm_', 1)}\"] button{{"
              "background:var(--accent)!important;color:var(--on-accent)!important;font-weight:750!important;"
              "box-shadow:0 6px 16px var(--glow)!important}}") if active_nav else ""
    # Streamlit paints alerts with a light pastel in both themes, so their text must stay dark.
    alert_fix = ('div[data-testid="stAlert"] *,div[data-testid="stAlert"] p{color:#1b2330!important}'
                 if theme == "dark" else "")
    return f"<style>{FONT_IMPORT}{alias}{BASE_CSS}{alert_fix}{active}</style>"


# ------------------------------------------------------------------ HTML builders
LOGO = ('<svg viewBox="0 0 24 24" fill="none"><path d="M2 13.5h3.2L7.4 6l3.5 12.5L14 10l2.1 3.5H22" '
        'stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def brand() -> str:
    return (f'<div class="x-brand"><span class="x-logo-tile">{LOGO}</span><span class="x-brandtext">'
            '<span class="x-wordmark">Market<b>Pulse</b> <span class="x-num">750</span></span>'
            '<span class="x-tagline">Nifty Total Market · Scanner</span></span></div>')


def live_pill(text: str) -> str:
    return f'<span class="x-live"><span class="x-dot"></span>{esc(text)}</span>'


def menu_head(title: str, sub: str) -> str:
    return f'<div class="x-menu-head">{esc(title)} <span>{esc(sub)}</span></div>'


def menu_item(icon: str, title: str, sub: str, count=None, active=False) -> str:
    c = f'<span class="x-mcount">{count}</span>' if count is not None else ""
    return (f'<div class="x-menu-item{" x-active" if active else ""}"><span class="x-mi">{icon}</span>'
            f'<span class="x-mt"><b>{esc(title)}</b><small>{esc(sub)}</small></span>{c}</div>')


def _x(names: str) -> str:
    """Prefix every class token (keeps this stylesheet from clashing with ui.py's)."""
    return " ".join("x-" + t for t in str(names).split())


def kpi_card(cls: str, icon: str, label: str, value, sub: str) -> str:
    return (f'<div class="x-kpi {_x(cls)}"><div class="x-ic">{icon}</div><div class="x-l">{esc(label)}</div>'
            f'<div class="x-v">{value}</div><div class="x-s">{esc(sub)}</div></div>')


def hero_top(eyebrow: str, title: str, desc_html: str, pills: list, sub: str) -> str:
    ps = "".join(f'<span class="x-pill{" x-ok" if ok else ""}"><b>{b}</b> {esc(t)}</span>' for b, t, ok in pills)
    return (f'<div class="x-today"><div class="x-today-top"><div class="x-today-copy">'
            f'<span class="x-eyebrow"><span class="x-dot"></span>{esc(eyebrow)}</span><h1>{esc(title)}</h1>'
            f'<p class="x-desc">{desc_html}</p></div>'
            f'<div class="x-status-card"><div class="x-status-k">Data status</div><div class="x-pills">{ps}</div>'
            f'<div class="x-status-sub">{esc(sub)}</div></div></div></div>')


def section_head(kicker: str, title: str, desc: str, chips: str) -> str:
    return (f'<div class="x-section-head"><div><div class="x-section-kicker">{esc(kicker)}</div><h2>{esc(title)}</h2>'
            f'<p>{esc(desc)}</p></div><div class="x-section-tools">{chips}</div></div>')


def chip(text: str, good=False) -> str:
    return f'<span class="x-chip{" x-good" if good else ""}"><span class="x-dot"></span>{esc(text)}</span>'


def panel_head(title: str, sub: str = "", badge: str = "") -> str:
    s = f'<span class="x-sub">{esc(sub)}</span>' if sub else ""
    return (f'<div class="x-panel-head"><div class="x-panel-title"><span class="x-tick"></span>{esc(title)} {s}</div>'
            f'{badge}</div>')


def badge(text: str, kind: str = "") -> str:
    return f'<span class="x-badge {_x(kind)}">{esc(text)}</span>'


def table_foot(left: str, right: str = "Saved scan data") -> str:
    return (f'<div class="x-table-foot"><span>{esc(left)}</span>'
            f'<span class="x-demo-note"><span class="x-dot"></span>{esc(right)}</span></div>')


def breadth_panel(b: dict) -> str:
    n = max(b["stocks"], 1)
    adv, dec, unch = b["advancers"], b["decliners"], b["unchanged"]
    pa, pu, pd_ = adv / n * 100, unch / n * 100, dec / n * 100
    kind = {"Supportive": "good", "Weak": "bad"}.get(b["market_state"], "warn")
    ad = adv - dec
    meters = [
        ("Above 50-day SMA", b["pct_above_50"], ""), ("Above 150-day SMA", b["pct_above_150"], ""),
        ("Above 200-day SMA", b["pct_above_200"], "a" if b["pct_above_200"] < 50 else ""),
        ("Stage 2 · advancing", b["pct_stage2"], "g"), ("Pass Trend Template", b["pct_tt"], ""),
    ]
    ms = "".join(f'<div class="x-meter"><div class="x-top"><span>{t}</span><b>{v:.0f}%</b></div>'
                 f'<div class="x-track"><span class="x-fill {_x(c)}" style="width:{min(v, 100):.0f}%"></span></div></div>'
                 for t, v, c in meters)
    return (f'<div class="x-panel">{panel_head("Market breadth", "· closing basis", badge(b["market_state"], kind))}'
            f'<div class="x-panel-body"><div class="x-breadth-top"><div><div class="x-big">{adv:,} advancers</div>'
            f'<div class="x-sub">{pa:.1f}% of {b["stocks"]:,} liquid stocks</div></div>'
            f'{badge(f"AD line {ad:+,}", "good" if ad >= 0 else "bad")}</div>'
            f'<div class="x-advbar"><i class="x-adv" style="width:{pa:.1f}%"></i><i class="x-unch" style="width:{pu:.1f}%"></i>'
            f'<i class="x-dec" style="width:{pd_:.1f}%"></i></div>'
            f'<div class="x-adv-legend"><div class="x-al x-g"><small>Advancers</small><b>{adv:,}</b><span>{pa:.1f}%</span></div>'
            f'<div class="x-al"><small>Unchanged</small><b>{unch:,}</b><span>{pu:.1f}%</span></div>'
            f'<div class="x-al x-r"><small>Decliners</small><b>{dec:,}</b><span>{pd_:.1f}%</span></div></div>'
            f'<div class="x-meters">{ms}</div></div></div>')


def signals_panel(b: dict, note_html: str) -> str:
    sig = [("g", "52-week highs", f'{b["new_52w_highs"]:,}', "closing basis"),
           ("r", "52-week lows", f'{b["new_52w_lows"]:,}', "closing basis"),
           ("b", "RS line at high", f'{b["pct_rsline_high"]:.0f}%', "of liquid stocks"),
           ("a", "RS ≥ 80", f'{b["pct_rs80"]:.0f}%', "market leaders")]
    cells = "".join(f'<div class="x-signal x-{c}"><div class="x-sl">{l}</div><div class="x-sv">{v}</div><div class="x-ss">{s}</div></div>'
                    for c, l, v, s in sig)
    n_badge = badge(f'{b["stocks"]:,} stocks')
    return (f'<div class="x-panel">{panel_head("Breadth signals", "· liquid universe", n_badge)}'
            f'<div class="x-panel-body"><div class="x-signal-grid">{cells}</div>'
            f'<div class="x-market-note"><span class="x-mi">i</span><span>{note_html}</span></div></div></div>')


def quad_band(counts: dict) -> str:
    items = [("", "Leading", "Leading"), ("im", "Improving", "Improving"),
             ("we", "Weakening", "Weakening"), ("la", "Lagging", "Lagging")]
    return '<div class="x-quad-band">' + "".join(
        f'<span class="x-quad {_x(c)}"><i></i>{t} <b>{counts.get(k, 0)}</b></span>' for c, t, k in items) + "</div>"


def view_top(kicker: str, title: str, desc_html: str, meta_html: str = "") -> str:
    return (f'<div class="x-view-top"><div class="x-view-copy"><span class="x-view-kicker"><span class="x-dot"></span>{esc(kicker)}</span>'
            f'<h1 class="x-view-title">{esc(title)}</h1><p class="x-view-desc">{desc_html}</p></div>'
            f'<div class="x-view-meta">{meta_html}</div></div>')


def footer(updated: str, as_of: str) -> str:
    return (f'<div class="x-site-foot"><div class="x-foot-in"><div><b>MarketPulse 750</b> · stock screening and '
            'market analytics for Indian equities. Educational use only, not investment advice.'
            f'<div class="x-foot-meta">Updated · {esc(updated)}<span class="x-sep">|</span>Prices as of · {esc(as_of)}'
            '<span class="x-sep">|</span>End-of-day data from Yahoo Finance</div></div>'
            '<div class="x-foot-copy">© 2026 MarketPulse 750</div></div></div>')
