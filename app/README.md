# LUANDLA app (Streamlit): dashboards and agents

- **Analytics agent:** five dashboards: Overview, Products, Marketing, Customers (they replace the Power BI report, which was the design test, D137) and Purchasing and a question bar. Claude
  answers with the same KPI functions the dashboards use.
- **Price, Marketing and Market search agent, Business log:** planned, each page shows what is still missing.

The app only reads.

## Start

```bash
cd app
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt   # first time only
az login                                                                # if not signed in
.venv/bin/streamlit run streamlit_app.py
```

The first start takes up to two minutes if the database is paused. On a Mac the app then keeps a copy of the tables in
`~/Library/Application Support/LUANDLA/mart.pkl` and starts from it. It asks the database again only after the Sunday load, or with
*Load new data* in the sidebar. If the database does not answer (for example because its monthly free amount is used up), the app
shows the last copy and says so. Another place for the copy: environment variable `MART_COPY`.

**Desktop icon (Mac):** `./make_desktop_app.sh` puts *LUANDLA Operations* on the desktop. Double-click starts the
dashboard and opens the browser; *Quit* in the Dock stops it.

## Connect the agent

The dashboards work without it. The agent needs a Claude API account with prepaid credit
([platform.claude.com](https://platform.claude.com)): put the key as `ANTHROPIC_API_KEY=...` into `.env` in the project folder,
or sign in with `ant auth login` ([ant CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart)).

What is sent to Claude: the question, the selected filters and the figures the answer needs. No names, e-mail or postal
addresses (the mart has none). Opus 5.6 requires 30 days of data retention at Anthropic.

## Files

| File | Content |
|---|---|
| `data.py` | reads the mart tables (fixed `SELECT`s, Entra ID login, no password) and keeps the copy on the Mac |
| `metrics.py` | all KPI formulas, one place per metric |
| `agent.py` | the agent: instructions, the functions it may call, the conversation with Claude |
| `ui.py` | colours, number format, cards, tables, chart defaults |
| `views/` | one file per page |
| `tests/` | formulas, pages and agent, with made-up data and a simulated Claude: no database, no key, no cost |

Tests: `.venv/bin/pip install pytest`, then `.venv/bin/python -m pytest tests`

GitHub runs the same tests on every pull request and on `main` (`.github/workflows/tests.yml`), with made-up data only.

## Private pages

The agents are developed in a private repository (D143). `private/pages.json` lists pages outside this repository (path, title, icon,
optional section); a page with the title of a public one takes its place. Without the file the app shows only the public pages.

## Good to know

- **Contribution margin** = gross margin − payment fees − shipping paid by the shop − ads. Operating costs are not included.
- **Payment fees** leave out failed, pending and cancelled orders: these were never charged (D139).
- **Return on ad spend** leaves out orders that were refunded in full (BR-MKT-08).
- **The funnel** starts on 2026-01-26 and counts cancelled orders as orders (D110, D133).
- **Purchasing** shows the state of today, one line per product or variant (variants since 2026-12-25, D142). Reorder = stock lasts less than 30 days (assumed delivery time) at the
  pace of the last 90 days, returned units deducted, Christmas goods left out. "Stock added" can also be a return or a correction (D141).
