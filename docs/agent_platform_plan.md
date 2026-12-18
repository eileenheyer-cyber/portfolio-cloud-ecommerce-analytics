# Agent Platform Plan

Plan for the Luandla agent platform: one Streamlit app with a dashboard and AI agents on top of the mart.

Status: **plan, not built yet** (2026-12-12). Decisions are listed in [`decisions.md`](decisions.md)
(D108, D109), their reasons in [`project_log.md`](project_log.md), the tables in [`data_dictionary.md`](data_dictionary.md).

---

## 1. Goal

One place to see the numbers of the shop, ask questions in natural language and get suggestions:

- **Dashboard:** three pages that answer the regular questions
- **Agents:** four specialists that answer new questions and suggest what to do next

The analytics part (dashboard and analytics agent) has priority. The other agents follow one by one.

## 2. Why Streamlit

| Requirement | Streamlit | Power BI |
|---|---|---|
| Own AI chat next to the charts | yes | difficult; Copilot needs a paid plan |
| Runs on a Mac | yes | Desktop needs Windows |
| Charts and filters | yes, programmed in Python | yes, built in |

Streamlit replaces Power BI as the main frontend. A Power BI report on the same mart is an option for later.

## 3. Architecture

```mermaid
flowchart LR
    MART[(Azure SQL<br/>mart)] --> KPI[Shared KPI functions<br/>one formula per metric]
    KPI --> DASH[Dashboard pages]
    KPI --> AG[Agents]
    AG <--> API[Claude API]
    DASH --> APP[Streamlit app]
    AG --> APP
```

- **One formula per metric:** dashboard and agents use the same Python functions, so they always show the same numbers.
- **Agents call these functions as tools.** They do not write their own SQL.
- **All agents share one structure.** They differ in their instructions and in the tools they may use.

## 4. Pages

| Part | Page | Question |
|---|---|---|
| Dashboard | Overview | Does the shop earn money? |
| Dashboard | Products | What should we sell more of? |
| Dashboard | Marketing | Where do buyers come from, and do the ads pay off? |
| Agents | All agents | Newest findings, open suggestions, one chat for all agents |
| Agents | One page per agent | Chat, suggestions, and what the agent can and cannot see |

Every dashboard page has the analytics agent as a chat on the right. Every answer shows the numbers it used.

## 5. Agents

| Agent | Job | Data available | Still missing |
|---|---|---|---|
| **Analytics** | What happened, and why? | complete mart | – |
| **Product and pricing** | Strong and weak products, price suggestions | sales, cost, margin; daily product files with prices since 2026-12-02 | price history and stock in the mart; competitor prices |
| **Marketing strategy** | Channels, budget, campaigns, newsletter topics | visits, ad cost, orders per channel | Google search terms in the mart (today only in raw and staging); newsletter results |
| **Trends** | Rising topics and seasons | own Google search terms, sales per month | outside sources (web search, Google Trends) |

## 6. Rules for all agents

1. **Read only.** The app uses its own database user that can only read the mart.
2. **No personal data.** The mart has no names, e-mail addresses or postal addresses; agents get no access to raw or staging.
3. **Agents suggest, a person decides.** No agent changes prices, ads or the shop. *Accept* only saves the decision.
4. **Show the numbers** behind every answer.
5. **Say how sure it is,** and say so when the data cannot answer the question. The number of orders is still small.
6. **No secrets in the repository.** The API key is kept in `.env` locally and in Key Vault in Azure.

### Why read only (least privilege)

Every account gets only the rights its job needs. The app and the agents only read numbers, so their database user
`app_reader` may only run `SELECT` on the schema `mart` – nothing else.

| What could go wrong | With admin rights | With `app_reader` |
|---|---|---|
| An agent follows a misleading instruction (e.g. text in a product name or a web result) and deletes data | data gone | the database refuses |
| A bug in the app runs the wrong SQL | tables changed or dropped | refused |
| The app's password leaks (laptop, log, hosted server) | full access, including personal data in raw | only the anonymous figures of the mart |
| An agent looks around in the database | sees raw and staging with names and e-mail addresses | sees only the mart |

- **Protection against mistakes:** only the nightly load builds the mart; the app can never change it, not even by accident.
- **Privacy enforced by the database:** personal data exists only in raw and staging (BR-PRV-01). Rule 2 is then a
  database setting, not only an instruction to the agent.
- **Limited damage:** if something gets out, it is only what this one user can do.

| Account | Used for | Rights |
|---|---|---|
| Admin login (Entra ID) | building and maintaining: scripts `02`–`06`, terminal | everything |
| `app_reader` | Streamlit app and agents | `SELECT` on `mart` only |
| Data Factory / Function App identities | nightly load | what the load needs (unchanged) |

Locally `app_reader` signs in with a password from Key Vault (copied to `.env`); in Azure the app uses its managed
identity with the same rights and no password (D126).

## 7. Order of work

Each step gives a usable result. The next step starts when the one before is checked.

| Step | Result | Done when |
|---|---|---|
| 1. KPI list | Formula, source columns and filters for every metric | all formulas approved |
| 2. KPI functions | Python functions that read the mart | results match SQL checks |
| 3. Dashboard | Three pages with live data and working filters | every number matches step 2 |
| 4. Analytics agent | Chat on every dashboard page | test questions answered correctly |
| 5. Product and pricing agent | Price suggestions | price history and stock are in the mart |
| 6. Marketing strategy agent | Marketing suggestions | search terms are in the mart |
| 7. Trends agent | Trend report | outside sources are connected |
| 8. Hosting | App runs in **Azure Container Apps** (Docker image, scales to zero) with a Microsoft login (D126) | only approved users can open it |

Until step 8 the app runs locally on the Mac – from step 2 on as a Docker container, so the move to Azure needs no
rebuild.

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
- [ ] Optional: public portfolio demo on Streamlit Community Cloud with made-up sample data (no database access)
- [ ] Language of the app: German or English
