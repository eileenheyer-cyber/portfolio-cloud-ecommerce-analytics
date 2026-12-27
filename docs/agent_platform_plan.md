# Agent Platform Plan

Plan for the Luandla agent platform: one Streamlit app with dashboards and AI agents on top of the mart.

Status: **dashboards and Analytics agent built, Claude API not connected yet** (updated 2026-12-25). Decisions are listed in [`decisions.md`](decisions.md)
(D109, D126, D128, D136–D139), their reasons in [`project_log.md`](project_log.md), the tables in [`data_dictionary.md`](data_dictionary.md).

---

## 1. Goal

One place to see the numbers of the shop, ask questions in natural language and get suggestions:

- **Dashboards:** four pages that answer the regular questions
- **Agents:** four specialists that answer new questions and suggest what to do next

The analytics part (dashboard and analytics agent) has priority. The other agents follow one by one.

## 2. Why one tool

Streamlit shows the dashboards and runs the agents (D137). Power BI was used to test the design; the four pages were then
rebuilt in Streamlit. One tool means one place for the formulas, and questions stand next to the charts. The price: a
design change needs code.

## 3. Architecture

```mermaid
flowchart LR
    MART[(Azure SQL<br/>mart)] --> KPI[KPI functions<br/>app/metrics.py]
    KPI --> DASH[Dashboards]
    KPI --> AG[Agents]
    AG <--> API[Claude API]
    AG -->|planned| INS[(agent.agent_insights)]
    LOG[Business log] -->|planned| INS
```

- **One definition per metric:** dashboards and agents call the same Python functions, so they show the same numbers.
- **Agents use these functions as tools.** They do not write their own SQL.
- **Insights and business log** get their own schema `agent` in the database (D128); `mart` stays read-only.
- **All agents share one structure.** They differ in their instructions and in the tools they may use.

## 4. Pages

| Page | Content |
|---|---|
| Home | Key figures, all agents; later the newest findings and open suggestions |
| Analytics agent | Four dashboards (Overview, Products, Marketing, Customers) with a question bar (D136) |
| Price, Marketing, Market search agent | One page each: figures, suggestions, question bar |
| Business log | Notes about events, so the agents can explain gaps and peaks |

Every answer shows the numbers it used.

## 5. Agents

| Agent | Job | Data available | Still missing |
|---|---|---|---|
| **Analytics** | What happened, and why? | complete mart | – |
| **Price** | Products priced too low, price suggestions | sales, cost, margin; stock, cost and price per day since 2026-12-02 (`fact_stock_daily`) | competitor prices |
| **Marketing** | Channels, budget, campaigns, newsletter topics | visits, ad cost, orders per channel | Google search terms in the mart (today only in raw and staging); newsletter results |
| **Market search** | Rising topics and seasons | own Google search terms, sales per month | outside sources (web search, Google Trends) |

## 6. Rules for all agents

1. **Read only on the mart.** The app uses its own database user. It may write only to the schema `agent` (D128).
2. **No personal data.** The mart has no names, e-mail addresses or postal addresses; agents get no access to raw or staging.
3. **Agents suggest, a person decides.** No agent changes prices, ads or the shop. *Accept* only saves the decision.
4. **Show the numbers** behind every answer.
5. **Say how sure it is,** and say so when the data cannot answer the question. The number of orders is still small.
6. **No secrets in the repository.** The API key is kept in `.env` locally and in Key Vault in Azure.

### Why read only (least privilege)

Every account gets only the rights its job needs. The app and the agents only read numbers, so their database user
`app_reader` may only run `SELECT` on the schema `mart`. The one addition comes with the first agent: adding rows to
`agent.agent_insights`, its own table outside the mart.

| What could go wrong | With admin rights | With `app_reader` |
|---|---|---|
| An agent follows a misleading instruction (e.g. text in a product name or a web result) and deletes data | data gone | the database refuses |
| A bug in the app runs the wrong SQL | tables changed or dropped | refused |
| The app's login is misused (laptop, hosted server) | full access, including personal data in raw | only the anonymous figures of the mart |
| An agent looks around in the database | sees raw and staging with names and e-mail addresses | sees only the mart and its own insights |

- **Protection against mistakes:** only the nightly load builds the mart; the app can never change it, not even by accident.
- **Privacy enforced by the database:** personal data exists only in raw and staging (BR-PRV-01). Rule 2 is then a
  database setting, not only an instruction to the agent.
- **Limited damage:** if something gets out, it is only what this one user can do.

| Account | Used for | Rights |
|---|---|---|
| Admin login (Entra ID) | building and maintaining: scripts `02`–`06`, terminal | everything |
| `app_reader` | Streamlit app and agents | `SELECT` on `mart`; from step 4 on also `SELECT` and `INSERT` on schema `agent` |
| Data Factory / Function App identities | nightly load | what the load needs (unchanged) |

The SQL server accepts Entra ID logins only, no database passwords (D20). In Azure the app therefore uses its managed
identity (D126); the login for running it locally is still open.

## 7. Order of work

Each step gives a usable result. The next step starts when the one before is checked.

| Step | Result | Done when |
|---|---|---|
| 1. KPI list | Formula, source columns and filters for every metric | all formulas approved |
| 2. KPI functions ✅ | Python functions on the mart (`app/metrics.py`) | results match the Power BI report |
| 3. Dashboards ✅ | Four Streamlit pages with real data and working filters | every number matches step 2 |
| 4. Analytics agent 🟡 | Built; Claude API, saved insights and read-only database user still open | test questions answered correctly |
| 5. Price agent | Price suggestions | ✅ price history and stock are in the mart (D141) |
| 6. Marketing agent | Marketing suggestions | search terms are in the mart |
| 7. Market search agent | Market report | outside sources are connected |
| 8. Hosting | Streamlit app runs in **Azure Container Apps** (Docker image, scales to zero) with a Microsoft login (D126) | only approved users can open it |

Until step 8 the app runs locally on the Mac – the Docker image follows before step 8.

## 8. Claude API cost

Prices per million tokens (USD, [official price list](https://platform.claude.com/docs/en/about-claude/pricing), 2026-12-12):

| Model | Input | Output |
|---|---|---|
| Claude Haiku 5.5 (prompts up to 100,000 tokens) | 0.10 | 0.50 |
| Claude Sonnet 5.5 | 2.00 | 10.00 |
| Claude Opus 5.5 | 4.00 | 20.00 |

Web search (trends agent): 10 USD per 1,000 searches, plus tokens.

**Estimate.** Assumptions, to be replaced by measured values in step 4:

- normal question: 24,000 input and 2,500 output tokens (about three model calls)
- strategy report: 100,000 input and 10,000 output tokens, spread over several calls
- no prompt caching, which would lower the cost

| | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|
| One normal question | 0.004 USD | 0.07 USD | 0.15 USD |
| One strategy report | 0.015 USD | 0.30 USD | 0.60 USD |
| **Light month:** 100 questions, 10 reports | 0.50 USD | 10 USD | 21 USD |
| **Busy month:** 300 questions, 30 reports | 1.50 USD | 31 USD | 62 USD |

**Choosing the model:** in step 4 the same 20 test questions run on all three models. The cheapest model that answers
them correctly is used. Each agent can use a different model.

**Cost control:** prepaid credits without automatic top-up, and token usage logged per question.

## 9. Open points

- [ ] Model per agent (step 4)
- [ ] Monthly budget for the API
- [ ] Source for competitor prices (step 5)
- [x] Hosting and login (step 8): Azure Container Apps + Microsoft login, managed identity to the mart (D126)
- [ ] Public version of the app with made-up data for the portfolio
- [ ] Optional: public portfolio demo of the agents on Streamlit Community Cloud with made-up sample data (no database access)
- [ ] Language of the app: German or English
