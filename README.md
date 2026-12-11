# MarketPulse 750

A free Streamlit web app that scans the **Nifty Total Market** (Nifty 500 + Nifty Microcap 250, about 750 NSE stocks)
for relative strength, momentum, and classic trend / pattern setups. Educational tool - not investment advice.

## What the app shows

- **RS Rating (1-99):** percentile rank of a weighted 3 / 6 / 9 / 12-month return (40 / 20 / 20 / 20%).
- **Minervini Trend Template:** the 8 conditions, plus RS-line new highs, RS "blue dot" and RSI.
- **Weinstein stages (1-4)**, sideways **bases**, **VCP setups**, **Darvas boxes** and **volume breakouts**.
- **Liquidity:** average daily traded value (close x volume) over 20 sessions; liquid = at least Rs 10 crore.
  The left sidebar can limit stock lists to liquid stocks.
- **Market-cap filter:** shares outstanding x latest close, in Rs crore.
- **Breadth and sector strength** (liquid stocks only): advancers / decliners, 52-week highs and lows, share of
  stocks above the 50 / 150 / 200-day averages, Stage 2 and Trend Template shares, and a sector ranking.
- **Weekly Shortlist** tab: Sunday 5 PM IST snapshots of the top 20 Master List names, with price gain since
  selection and added / removed changes; 13 weekly lists are retained.
- **Monthly Shortlist** tab: first-of-month 5 PM IST snapshots of the same top 20 Master List names, with price
  gain since selection and added / removed changes; 13 monthly lists are retained.
- **Monthly Model Portfolio** tab: a paper 20-stock equal-weight portfolio rebalanced from the Monthly Shortlist in the
  first week of each month, with holdings, a BUY / SELL trade log and monthly NAV history.
- **Momentum Portfolio** screen (List & Portfolio menu): a paper portfolio of 20 equal-weight stocks (₹5,00,000 start, no costs)
  rebalanced on the first trading day of each month. Liquid, rated EQ stocks above ₹500 crore with a positive 12-1 month return
  and a price above the 200-day average are ranked by a blend of return/risk, 6-month return, smoothness and nearness to the
  52-week high. The top 40 are the candidates: holdings still in the top 40 are kept, those that fall out are sold, and the freed
  slots go to the best-ranked candidates not already held (at most 5 per sector). It shows the value against the Nifty 500, holdings,
  the top-40 ranking, the trade log and the rebalance history.
- **Quant Momentum** tab: optional on-demand book-faithful screen (12-1 return, top momentum decile,
  FIP smoothness, maximum 50 holdings) using Yahoo adjusted closes held only in the browser session.
- Sortable, responsive tables, font choice, light / dark mode, CSV downloads.
- **Refreshed layout:** a sticky top bar (brand, **All Scans / List & Portfolio / Research & Help** dropdown menus with live
  counts, **Settings**, stock search, data pill and ☀️ / 🌙 switch) replaces the sidebar. **Settings** holds every filter,
  the custom screen builder, appearance, data status, reset and reload. The landing page is the **All Scans Overview**:
  a hero with six clickable scan cards, breadth and signal panels, a Momentum Leader preview and the sector table.
  Every other screen opens inside one rounded panel with a **Back to overview** button. Phones get short menu labels.
- **Momentum Candidates:** a staged screen requiring a supportive benchmark (above its 10- and 20-day averages),
  price within 25% of its 52-week high and above its 50-day average, a base no deeper than 20%, a pivot within
  10%, and an RS line within 5% of its 52-week high. First-leg quality, 10/20-day base support, heavy-volume
  rejection, a strong first leg (roughly 40% or more, with stronger up candles and above-average volume),
  and price-action smoothness remain chart-review checks.

## How it works

```
GitHub Actions (weekdays ~5 pm IST)  ->  build_data.py  ->  latest scan + 30-day setup history
GitHub Actions (Sunday ~5 pm IST)    ->  weekly_shortlist.py ->  13 weekly top-20 snapshots
GitHub Actions (1st of month ~5 pm IST) -> monthly_shortlist.py -> 13 monthly top-20 snapshots
GitHub Actions (first week ~6:30 pm IST) -> model_portfolio.py -> paper portfolio + trade log
                                                                  |
                                      Streamlit app (app.py) reads data/  ->  opens in seconds
```

The heavy work (downloading prices from Yahoo Finance and calculating everything) happens once a day in a free
GitHub job. The app only reads the saved results, so visitors never wait. The one exception is the **Quant Momentum**
tab: it calls Yahoo only when its Run button is pressed; a 12-hour in-memory cache prevents repeat downloads and no
raw price history is saved.
Darvas boxes are computed in that same job from the OHLCV already downloaded for the other scans, and the resulting
`Darvas_*` columns are saved directly in `data/latest.csv`. Older saved scans without those columns still use the
one-click on-demand fallback in the app.
The VCP detector also saves `VCP_Base_Start`, `VCP_Base_End`, `VCP_Box_Low`, `VCP_Low_Date`,
`VCP_Breakout_Date` and `VCP_Box_Breakout_Vol_x`. On the chart, the overlay rolls the same detector across
the session's in-memory history and draws up to six teal VCP pivot boxes from the last 12 months, newest first,
with true left/right boundaries, the pullback bottom and a labelled breakout marker. Its chip is independent
of Base markers and Darvas boxes.
If `data/latest.csv` does not exist yet, the app falls back to calculating live (3-5 minutes).
For the VCP and Breakouts screens, the daily workflow also archives one full scan per market date under
`data/history/` and removes snapshots older than 30 calendar days. Their date selector applies the existing
sidebar filters to the chosen snapshot; the dashboard header and summary cards continue to show the latest scan.
Every Sunday at 5 pm IST, `weekly_shortlist.py` reads `latest.csv`, rebuilds the same 11-filter Master List and
saves the top 20 names with their selection close to `data/weekly/weekly_shortlist.json`. The app compares each
name with the latest scan to show gain since selection and with the previous Sunday to show added / removed names.
On the 1st of every month at 5 pm IST, `monthly_shortlist.py` performs the same selection and writes it to
`data/monthly/monthly_shortlist.json`. The Monthly Shortlist tab compares with the latest scan and the previous
month, and keeps thirteen monthly snapshots.
`model_portfolio.py` reads that monthly list and the saved scan, then rebalances a paper portfolio to equal weight
(20 names, about 5% each) using whole shares. Trades, leftover cash and the monthly NAV history are written to
`data/portfolio/model_portfolio.json`. It runs in the first week of each month at 6:30 pm IST, after the daily scan,
and a manual run on any day creates the first portfolio. No brokerage, slippage or taxes are applied.

### Quant Momentum (optional, on demand)

The **Quant Momentum** tab implements the core model from *Quantitative Momentum* by Wesley R. Gray and
Jack R. Vogel without changing any other screen. It uses the full Nifty Total Market universe from the current
scan, downloads adjusted daily closes from Yahoo Finance only when **Run Quant Momentum screen** is clicked,
calculates the 12-month return skipping the latest month, keeps the top decile by that signal, then keeps the
smoother half by the frog-in-the-pan (FIP) measure, capped at 50 names (`FIP = sign(return) × (% down − % up)`
over the last 252 sessions; lower is better). Nothing is written to `data/`, any cache folder or GitHub.
The computed score table is cached in Streamlit memory for 12 hours, so repeat Run clicks do not fetch Yahoo again;
there is deliberately no manual Refresh button.
The book's suggested rebalance months are February, May, August and November; the tab shows the current signal,
not a trade schedule.

## Repository layout

```
app.py                         the Streamlit app
shell.py                       top bar, hero, panels and menus (the refreshed look; class names are x- prefixed)
ui.py                          look and feel (fonts, cards, tables)
nse500_rs_rating.py            all calculations
build_data.py                  the daily job
master_engine.py               shared 11-filter Master List logic used by app + shortlist jobs
weekly_shortlist.py            the Sunday top-20 job
monthly_shortlist.py           the first-of-month top-20 job
model_portfolio.py             paper equal-weight portfolio + trade log from the monthly list
scan_guard.py                  day-end close guard: no live prices or carried-forward prices in portfolios / shortlists
momentum_portfolio.py          momentum paper portfolio: top-40 rank buffer, 20 holdings, monthly rebalance (daily job)
tests/test_momentum_portfolio.py   offline tests for the momentum portfolio rules
tests/test_scan_guard.py       offline tests for the day-end close guard
quant_momentum.py              on-demand 12-1 + FIP screen (session-only Yahoo data)
archive_scan.py                save a dated snapshot and prune history to 30 days
requirements.txt               Python packages for the app
.github/workflows/daily_scan.yml     the weekday schedule (GitHub Actions)
.github/workflows/weekly_shortlist.yml   the Sunday schedule (GitHub Actions)
.github/workflows/monthly_shortlist.yml  the first-of-month schedule (GitHub Actions)
.github/workflows/model_portfolio.yml    the paper portfolio schedule (GitHub Actions)
.github/workflows/momentum_portfolio.yml the momentum portfolio schedule (weekdays 7:15 pm IST)
data/portfolio/                paper portfolio state and trade log used by the Monthly Model Portfolio tab
data/momentum/                 momentum portfolio state, trade log, daily value and monthly rankings
.streamlit/config.toml         optional theme colour
data/                          created by the daily job - do not edit by hand
data/history/                  dated scan snapshots used by VCP / Breakouts history
data/weekly/                   13 Sunday shortlist snapshots used by the Weekly Shortlist tab
data/monthly/                  13 first-of-month snapshots used by the Monthly Shortlist tab
```

## Setup (first time)

1. Create a **public** GitHub repository and upload the files above.
2. Repository **Settings -> Actions -> General -> Workflow permissions -> Read and write permissions -> Save**.
3. **Actions** tab -> **Daily scan** -> **Run workflow**. After 5-20 minutes a `data/` folder appears.
4. **Actions** tab -> **Weekly shortlist** -> **Run workflow** once to create the first Sunday snapshot.
5. **Actions** tab -> **Monthly shortlist** -> **Run workflow** once to create the first monthly snapshot.
6. **Actions** tab -> **Model portfolio** -> **Run workflow** once to create the first paper portfolio (any day works).
7. **Actions** tab -> **Momentum portfolio** -> **Run workflow** once to build the first momentum portfolio (any day; it downloads
   18 months of prices for the eligible stocks, about 3-6 minutes). After that it runs every weekday evening.
8. On share.streamlit.io choose **New app**, pick the repository, branch `main`, main file `app.py`, then **Deploy**.

## Running it

- The daily job runs every weekday at 11:30 UTC (5:00 pm IST); the weekly job runs every Sunday at the same time;
  the monthly job runs on the 1st of every month at the same time. All can be started by hand from the Actions tab.
- The portfolio job runs on days 1-3 of each month at 13:00 UTC (6:30 pm IST), after the daily scan, but only acts
  in the first week. A manual run bootstraps the first portfolio on any day; later months skip a repeat rebalance.
- The weekly, monthly and portfolio jobs use the existing saved scan, so they need no Yahoo download and finish quickly.
- If a run fails, the previous good data stays in place and GitHub emails you.
- The app shows a warning when the data is more than 4 days old.
- GitHub can pause scheduled jobs in a repository with no activity for 60 days; click **Enable** in the Actions tab.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Job fails on "Save the results" with a permission error | Settings -> Actions -> General -> Workflow permissions -> Read and write |
| Job fails: "Yahoo returned too little data" | Yahoo was throttling; run the job again later |
| App says "calculating live" | `data/latest.csv` is missing - run the Daily scan job, then reboot the app |
| App shows an old date | Click **Reload latest data** in the sidebar, or reboot the app from Streamlit's menu |

## Method notes

- Liquid = 20-session average of close x volume of at least Rs 10 crore; RS ranks use every rated stock.
- Stocks with under 12 months of history or no Yahoo data are not rated.
- 52-week highs / lows use closing prices. Stages use the 150-day average (about 30 weeks).
- VCP, bases and breakouts are rule-based approximations - always confirm on a chart.
- The RS line is measured against the Nifty 500 index. Yahoo data can have gaps.
- Momentum Candidates uses the RS benchmark series as its market gate (Nifty 500, with Nifty 50 fallback).
  The gate requires the benchmark close above both its 10-day and 20-day averages; it uses the latest daily close.
