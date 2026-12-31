# Project Log

Daily documentation of the work on the cloud e-commerce analytics pipeline
(WooCommerce + GA4 + Search Console → Azure SQL (stored procedures, orchestrated by Data Factory) → Power BI).

**How to use:** add a new entry at the top for every working day. Copy the template below
and fill in only the sections that apply. Keep it short: what was done, what was decided
and why, what went wrong and how it was solved. A new decision also gets a row in
[decisions.md](decisions.md).

The repository is public: business figures of the shop are left out (removed from older entries on 2026-12-27).

---

<!--
## YYYY-MM-DD – Short title

**Done**
-

**Decisions**
- Decision – reason

**Problems & solutions**
- Problem → solution

**Open / next steps**
- [ ]
-->

## 2026-12-31 – Portfolio home page: new top

**Done**
- **New blue top on the [portfolio home page](https://eileenheyer-cyber.github.io/Yuanyuan_zhang.github.io/)**: new headline and intro text,
  two product photos that stand for the two main projects; checked at computer and phone size and on the public address
- Home page, Pennydrop and the Lula case study are online and tested on their public addresses

**Problems & solutions**
- The pages uploaded on 2026-12-30 came online only after more than two hours → delay at GitHub (jobs waited in the queue), not
  an error in the pages; waited instead of starting the jobs again

**Open / next steps**
- [ ] Portfolio: German version of the home page
- [ ] Pennydrop: Impressum and privacy page, then allow search engines (`noindex` until then)
- [ ] After 2027-01-01 (new free amount of the database): open the app with live data, check that the second start uses the copy
- [ ] Check the Sunday load of 2027-01-03; check the database use at the end of January
- [ ] Then merge `feature/market-search-agent` into `main`
- [ ] README: the number of quality checks is out of date

## 2026-12-30 – New look of the app, local data copy, portfolio website

**Done**
- **New look of the app** (D147): soft light grey, white cards, cobalt blue as the main colour, menu at the top
- **The app starts from a copy of the data on the Mac** (D148) and asks the database again only after the Sunday load or with
  *Load new data*; tests with made-up data in `app/tests/test_data.py`
- **Marketing agent** built in the private repository (D143); the public page stays a placeholder
- **Pennydrop**: showcase website for this project (the app, the data platform behind it, a small demo with made-up figures), published
  under the portfolio website
- **Portfolio home page rebuilt** for employers: two main projects (Lula, Pennydrop), then the other projects, skills, articles and
  contact. The Lula case study is new; the older Lula page forwards to it

**Decisions**
- D147: soft light look with cobalt blue, replaces D140 – see decisions.md
- D148: the app starts from a local copy of the data

**Problems & solutions**
- The app could not load data → the monthly free amount of the database was used up, it is paused until 2027-01-01. The local
  copy (D148) keeps the app from waking the database at every start

## 2026-12-27 – Tests on GitHub, documents without business figures

**Done**
- **Tests on GitHub** (set up on the evening of 2026-12-26): code check and app tests run on every pull request and on `main`
  (`.github/workflows/tests.yml`), with made-up data only
- **Business figures left out** of all documents; amounts and order numbers in the data dictionary are invented
- **Azure upgraded to pay-as-you-go**; the database keeps the free offer and pauses when the free amount is used up
- **Load once a week** (D145): `start_weekly_load` in the Function App, 8 tests; checked against the real run list
- **Stock and prices of the days in between** are added by the weekly load (D146); tested on a temporary copy: two removed days came
  back identical, a second run added nothing. `scripts/stock_history.py` is no longer needed
- **Trend agent renamed to Market search agent** in the app and the documents; the public page stays a placeholder

**Decisions**
- D144: the database stays on Azure SQL, no move to PostgreSQL – see decisions.md
- D145: extract every night, load the database on Sundays
- D146: the weekly load also adds stock and prices of the days in between

## 2026-12-26 – Night run checked, private agent pages

**Done**
- **First night run with the stock tables checked:** 102 checks, no errors, 4 known warnings; stock of 2026-12-26 saved with 19 variants;
  net sales and refunds unchanged
- The app can show a private page in place of a public one with the same title; `Shop.prices` also holds products without a managed stock

**Decisions**
- D143: new agents are developed in a private repository – see decisions.md

## 2026-12-25 – Streamlit app: four dashboards and the Analytics agent (not connected to Claude yet)

**Done**
- **Streamlit app** in [`app/`](../app/README.md), reads the mart live (fixed `SELECT`s, Entra ID login, no password).
  Runs locally on the Mac with a desktop icon (`app/make_desktop_app.sh`), reachable only from this computer
- **Four dashboards** as in the Power BI report: Executive Overview, Products, Marketing & Channels, Customers. All KPI
  formulas in one file (`app/metrics.py`)
- **Checked against Power BI:** the state of the report screenshots (about 2026-12-18) rebuilt; the main figures of all
  four pages match (e.g. net sales, gross margin, contribution margin); only engaged visits
  differ by one
- **Marketing page adapted:** funnel from `fact_funnel_daily` (visits → cart → checkout → orders), new tables for Google
  Ads and newsletters
- **Analytics agent:** question bar under the dashboards, answers next to them with the numbers used and the cost. Claude
  gets nine read-only KPI functions, no SQL. Price, Marketing and Trend agent and the business log are placeholder pages
- **Purchasing dashboard** (fifth tab): stock value, products to reorder, products without a sale, stock added, stock by brand.
  New `mart.fact_stock_daily`, filled back to 2026-12-02 from the daily product files (`scripts/stock_history.py`); two new checks
- **Stock per variant:** `variations.py` also reads the stock, new column in the pipeline and in raw, `variation_key` in the mart;
  19 variants with their own stock
- 85 automated tests (formulas, pages, agent) with made-up data and a simulated Claude
- **Charts with round corners:** columns, bars and every block of a stacked column (`ui.stacked`)
- The app can load private pages listed in `private/pages.json`; the file and the pages are not in the repository
- Pull requests #6, #7 and #8 merged into `main`

**Decisions**
- D136: app layout with one page per agent; the Analytics agent opens on the dashboards – see decisions.md
- D137: Streamlit replaces Power BI, which was only used to test the design
- D138: test orders are left out in staging; deployed and mart reloaded, exactly these 4 orders gone, no failed checks
- D139: payment fees only for orders with revenue
- D140: light "fresh" look for all pages (a dark version was tried first), new Overview layout, Marketing sorted by question (visits, funnel, sources, what paid off); the "What to do next" boxes are gone
- D141: `fact_stock_daily` is the only mart table that keeps its history
- D142: stock and sales per variant with `variation_key`, no own dimension
- Claude is connected only when design and everything else are finished; the model is chosen then

**Problems & solutions**
- Payment fees lower than in Power BI → Power BI adds the fees of all orders, also failed, pending and cancelled ones. They
  were never charged, so the app leaves them out (D139)
- Plotly only rounds the end of a stacked column → each block gets its own start value and is drawn separately. Clicking the
  legend no longer hides a part, because it would leave a gap

**Open / next steps**
- [x] Finish the design of the app

*Tomorrow (2026-12-26)*
- [ ] Check the first automatic night run with the new stock tables: new day in `fact_stock_daily` with variants, checks
  `stock_units` and `stock_without_cost`, net sales and refunds unchanged
- [ ] Price agent: mockup of the page (calculations with fixed formulas first, Claude explains later)

*Soon*
- [ ] Azure upgrade of the subscription on Sunday, 2026-12-27 (deadline: before 2027-01-01)

*Later*
- [ ] Connect the Claude API, then compare the models with 20 test questions; no real answer has been tested yet
- [ ] Purchasing: delivery time per supplier, purchase list (open orders); purchase prices of 4 Bugaia products
- [ ] Own read-only database user for the app before hosting (today: own Entra ID login)
- [ ] Docker image and hosting (D126); business log and saved insights (schema `agent`, D128)

## 2026-12-25 – Purchase funnel and email funnel in the mart; linting set up

**Done**
- GA4 report G1 (`funnel_sessions`): sessions per day, channel and funnel event (`session_start`, `add_to_cart`,
  `begin_checkout`), tested read-only against the GA4 property: 628 rows from 2026-01-08
- New tables: `raw.ga4_funnel_sessions`, `staging.ga4_funnel_sessions`, `mart.dim_funnel_step`,
  `mart.fact_funnel_daily`; copy step in `pl_copy_ga4_to_raw`; check `funnel_steps` (and raw row count)
- KPIs K34–K37 now have their data
- Linting: ruff (Python) and sqlfluff (T-SQL) with project settings (`pyproject.toml`, `.sqlfluff`); a Claude Code
  hook lints every file Claude edits. Fixed: `zip(strict=True)` in the GA4 extract, variable names in the DHL script
- Email funnel: WordPress endpoint (`wordpress/email_stats_endpoint.php`) + `extract/mailpoet.py` (MailPoet totals, daily), `raw.email_campaigns`,
  `staging.email_campaigns`, `mart.fact_email_campaigns`, pipeline `pl_copy_email_to_raw` (after costs in
  `pl_daily_load`), checks `email_orders` and `email_campaign_not_in_csv`
- **Live since 2026-12-25:** Function App deployed, Data Factory published, two full runs (7.0 and 6.6 min), 97 checks
  (60 raw, 37 mart), 3 warnings: the two welcome emails have no MailPoet totals (expected), one unnamed payment method,
  three orders without payment fee
- `fact_email_campaigns` keeps only newsletters with a `utm_campaign` slug (D135): 3 rows instead of 13
- `.env.example` lists all five local settings (`AZURE_SUBSCRIPTION_ID`, `DHL_INVOICE_DIR` were missing)

**Decisions**
- D133: funnel counts sessions, not events; one row per day × channel × step; starts 2026-01-26 – see decisions.md
- D134: email funnel from an own read-only WordPress endpoint (free MailPoet has no statistics API); replaces the
  hand-filled CSV planned earlier the same day
- D135: newsletters without a slug stay in raw only – no visits or orders can be matched to them

**Problems & solutions**
- GA4 shows more `begin_checkout` than `add_to_cart` events → count sessions with the event, not events
- sqlfluff skipped every file over 20 KB (02, 03, 05, 06) without an error → `large_file_skip_byte_limit = 0`
- First run of `extract.mailpoet` by hand failed: text typed into `mailpoet.py` by mistake (IndentationError), and
  `python-dotenv` was missing in `function_app/.venv` → line restored, package installed locally

**Open / next steps**
- [x] Endpoint live in WPCode (995112), with `tracked`: blocked without the API key, all totals match the MailPoet page
- [ ] Find out why MailPoet sent almost all emails without tracking on 2026-12-17
- [x] Deploy (2026-12-25): 02 → `extract.mailpoet` → publish Data Factory → deploy Function App → full run → 03–06 →
  second full run
- [ ] Name the payment method behind `unmapped_payment_method`; look up the three missing payment fees
- [ ] Azure: upgrade the free trial before 2027-01-01, otherwise the services are switched off
- [ ] Power BI: email funnel per newsletter on `fact_email_campaigns`
- [ ] Power BI: funnel chart on `fact_funnel_daily`
- [ ] Sort the 891 sqlfluff findings in the big scripts (mostly style)

## 2026-12-19 – Channel and campaign on order lines; Search Console in the mart

**Done**
- **`fact_order_items`: `channel_key` and `campaign_key` added** (D129); product sales per channel and campaign.
- **Search Console for the mart** (D130): second report `gsc_daily_totals`, new `fact_search_daily` (day × search
  type: clicks, impressions, position). 7 new checks. Live since 2026-12-19: one full run
  (`pl_daily_load` 5 min 55 s), 88 checks, only the known warning `missing_payment_fee`.

- **Operating costs** (D131): `scripts/operating_costs.py` reads the accounting register, new `dim_cost_category` and
  `fact_operating_costs`, pipeline `pl_copy_costs_to_raw`. Live since 2026-12-19: 91 checks, only the known warning.
  Single invoices can be left out of the model with `data/costs/excluded_costs.csv`.
- **Landing pages** (D132): new `fact_landing_page_daily` (visits and sales per first page), 3 new checks. Live
  since 2026-12-19: sessions and sales match, 94 checks, only the known warning.

**Problems & solutions**
- `gsc_search_performance` holds only a part of the real web clicks, because Google hides rare queries → site totals
  extracted separately.

**Open / next steps**
- [x] Merge to `main` (pull requests 1 and 2), then publish in Data Factory Studio
- [ ] Power BI: refresh, 5 new relationships (3 for D129/D130, 2 for operating costs)
- [x] Operating costs: go-live
- [ ] First night run with the cost step (`run_costs`)
- [ ] Landing pages: load in Power BI, link `date_key` to `dim_date`
- [ ] Azure: upgrade the free trial before 2027-01-01, otherwise the services are switched off; then set a budget alert

## 2026-12-19 – Power BI model: tables loaded, category modelling confirmed

**Done**
- **Power BI Desktop** (Windows PC) connected to the mart in Import mode: 5 dimensions, 6 facts, without `dim_category`.
- **Login for Power BI:** own work account in Entra ID with `SELECT` on the schema `mart` only.

**Decisions**
- **Category stays a column in `dim_product`** (D70 confirmed): star schema instead of a snowflake through
  `dim_category`. Switch when there are facts per category (e.g. targets) or reports need subcategories.

**Problems & solutions**
- Power BI refused the admin login → it is a personal Microsoft account (guest in the directory) → separate work
  account. The SQL server accepts Entra ID logins only, so the planned users with passwords are not possible.

**Open / next steps**
- [ ] Check the 17 relationships in Power BI, then the first measure (net sales)
- [ ] Choose the passwordless login for the Streamlit app when it runs locally

## 2026-12-18 – Night run checked; parcels check for months invoiced in part

**Done**
- **First night run with refunds**: function wrote `refunds_2026-12-18.json`, `pl_daily_load` green (9.6 min),
  same refunds in raw and `mart.fact_refunds`, refund checks ok. December shipping matches the DHL invoice.
- **`parcels_vs_orders` changed** (BR-CST-11): counts only orders shipped up to the last invoiced drop-off date
  (date completed; refunded orders: order date). `06` deployed, test run: 81 checks, 2 known warnings.
- **Payment code `stripe_klarna` → Klarna** (BR-ORD-08): warning `unmapped_payment_method` cleared. The other warning
  `missing_payment_fee` (old orders) is accepted as known.
- **`dim_campaign`: run time from the data** (D123): `first_active_date`, `last_active_date`, `active_days`,
  `inactive_days`, `campaign_status`. PMax Weihnachten: 24.11.–15.12., 21 active days, 1 inactive (website down on
  07.12), ended. Reasons for gaps stay out of the model (separate business log later).
- **`dim_category`: column `subcategory` removed** – it duplicated `category_name` on subcategory rows.
- **`fact_refunds`: `order_status` and `is_vat_corrected` removed** (D125): facts keep their own dimension keys, never
  a fact-to-fact link; plain order details are read in `fact_orders`. 19 columns.
- **Docs:** `discount_net` = coupon discounts only, sale prices are not included (BR-ORD-03). New
  `sql/mart_overview.sql`: first 5 rows of every mart table.

**Problems & solutions**
- New warning `parcels_vs_orders` (fewer parcels than shipped December orders) → the invoice of 10.12 covers drop-offs
  01.–09.12 only; some orders were shipped after that. Up to 09.12 parcels and orders match → ok.
- `MAX(run_id)` picked an old run → `run_id` is a GUID; filter check results by `checked_at`.

**Decisions**
- Markdown figure (revenue given away by sale prices) postponed: today's `regular_price` turns later price increases
  into fake markdowns; it needs the price history from the daily product files in the lake (since 2026-12-02).
- **Dashboard in Power BI, agents in Streamlit** (D127, replaces D108): design without code; Windows PC available.
  Compared with Tableau Cloud, Looker Studio, Metabase and Streamlit charts.
- **Connection through the database** (D128): shared KPI views, insights table in the schema `agent`, links both ways.
- **Hosting of the Streamlit app:** Azure Container Apps with Docker (D126).

**Open / next steps**
- [ ] KPI views and read-only database users; then Power BI Desktop on the Windows PC (Import mode)
- [ ] Power BI theme file (colours of the mockup)
- [ ] Run time 9.6 min instead of about 6 min (WooCommerce copy 6.5 min) – watch the next runs

## 2026-12-17 – Refunds from WooCommerce to the mart; new revenue rule; KPI list

**Done**
- **KPI list** [kpi_list.md](kpi_list.md) from the two BI proposals: 58 KPIs in 6 domains, executive scorecard,
  GA4 plan, model changes. Decisions D110–D117 (valid orders, GA4 scope, refunds, revenue base).
- **Refunds extract** `function_app/extract/refunds.py`: global `/refunds` endpoint, `_fields` without reason text and
  refunding user (data minimization); amounts reconcile. Wired into `function_app.py`
  after the orders; **Function App deployed** (Core Tools 4.17.0 installed with Homebrew).
- **Raw:** `raw.woocommerce_refunds` and `raw.woocommerce_refund_items`; two copy steps in
  `pl_copy_woocommerce_to_raw` (full refresh, `line_items` collection reference). Debug run green, branch merged into
  `main`, **Data Factory published**. Raw checks cover the two tables (54 raw checks).
- **Staging:** `staging.woocommerce_refunds`, `staging.woocommerce_refund_items` – WooCommerce's negative values
  turned positive.
- **Mart:** `mart.fact_refunds`, one row per refund part (`product`, `shipping`, `other`); `fact_orders` gets
  `is_valid_order` and `is_shipped`, `fact_order_items` `is_shipped`; `is_sale` = completed, processing, on-hold,
  refunded. Shipping summary counts completed + refunded orders. 4 new mart checks (27 mart checks), all ok.
- **Result:** gross sales, sales returns and gross margin after returns per month, all net of VAT.
- Docs: data dictionary (EN/DE), decisions D118–D122 and R12, business rules BR-ORD-02/05/09, BR-MKT-08, BR-CST-08,
  new BR-CST-16, Function App guide (deploy without `local.settings.json`).

**Decisions**
- **One refund table instead of header + lines** (D118) – a header table repeated its lines; shipping and amounts
  without a line become own rows. No stored margin column.
- **Refunds reverse the cost of the returned goods** (D119, BR-CST-16) – standard retail accounting: sales returns
  reduce sales, goods back in stock reduce COGS; net sales − net COGS = gross margin.
- **Refunded orders count as shipped** (D120) – WooCommerce keeps no shipping date on them; their refunds are returns
  and they count in the shipping summary (D121).
- **Accounting terms** everywhere (D122).

**Problems & solutions**
- Data Factory Studio showed the old pipeline → it opens the collaboration branch `main`; switch the branch.
  *Veröffentlichen* is grey on a feature branch → publish only from `main`.
- Debug run `SqlFailedToConnect` (routing timeout) → database waking up from auto-pause took longer than the 2 retries;
  ran again once it was online.
- `func … publish`: "Can't determine project language" → no `local.settings.json` on the new Mac → `--python`.
- Homebrew refused the `azure/functions` tap → trusted only the two Core Tools formulas.

**Open / next steps**
- [x] Check tonight's run: refunds file written by the function, refund tables loaded, checks ok; December shipping
  complete (done 2026-12-18)
- [ ] Frontend measures: net sales, sales returns, net COGS, gross margin (accounting view by refund date)
- [ ] Check the product costs behind the November gross margin
- [x] Warning `unmapped_payment_method` = 2 since 2026-12-16 – find the two payment codes

## 2026-12-17 – New Mac set up for Azure; December DHL invoice uploaded; full refresh kept

**Done**
- **Azure on the new Mac:** Azure CLI 2.94.1 and `sqlcmd` 1.11.0 installed with Homebrew (`/opt/homebrew/bin`, stay
  installed; no more `~/.local/bin` or temporary downloads); `az login` to the business subscription.
- **SQL firewall:** home IP had changed → rule `ClientIP_2026-12-02` replaced by `ClientIP_2026-12-17`;
  `AllowAllWindowsAzureIps` kept for Data Factory and the Function App. Login with `ActiveDirectoryAzCli` works.
- **Local settings rebuilt from Key Vault** instead of copying them from the old Mac: `.env` (WooCommerce keys,
  subscription ID, `DHL_INVOICE_DIR`) and the Google key as `~/.config/luandla/google-key.json` (outside the repo,
  readable only by me). `scripts/.venv` rebuilt with Python 3.13.
- **DHL invoices in year/quarter subfolders:** `dhl_invoices.py` reads subfolders (`glob` → `rglob`);
  `DHL_INVOICE_DIR` = `06_DHL_Shipping`. Test with `--no-upload`: the invoices already in `raw.dhl_parcels`
  identical line by line; new: invoice of 2026-12-10. Uploaded, net and VAT totals match the invoices.
- Docs: [daily_run_guide.md](daily_run_guide.md) Part 6 (subfolders, all years read every time).

**Decisions**
- **DHL load stays a full refresh, not incremental** – every step rebuilds from all PDFs: the script writes the whole
  CSV and overwrites it in the lake, `pl_copy_dhl_to_raw` runs `DELETE FROM raw.dhl_parcels` before the insert,
  `mart.usp_load_mart` truncates `fact_shipping_monthly`. Together with the script skipping an invoice number it has
  already seen, an invoice cannot be loaded twice. Incremental would remove three of these four safeguards and need
  new ones (primary key or `MERGE` on the invoice number), for a very small table and a 6-minute night run. Revisit only for
  large tables (e.g. orders, GA4).
- **No data quality check for one parcel billed on two invoice numbers** (corrected invoice) – not seen so far,
  small amounts, and every invoice is filed by hand. A corrected invoice replaces the original
  PDF instead of being saved next to it. Add a "more parcels than orders" warning only if volume grows a lot.
- **Keys come from Key Vault on a new machine** – one source for Azure and local runs; no copies of `.env` between
  machines.

**Problems & solutions**
- `az: command not found` right after the install → terminal opened before the install; new terminal (or `rehash`).
- Error 40613 twice → database waking up from auto-pause; retry after about a minute. Once it paused after 44 min
  instead of the set 60 min; cause unknown, watch it.
- `DHL_INVOICE_DIR` on the top folder would find 0 invoices, on one quarter only that quarter (and the CSV would
  lose all others) → `rglob`.

**Open / next steps**
- [x] Check tonight's run: `mart.fact_shipping_monthly` for `20261201` matches the invoice (done 2026-12-18)
- [x] Commit `dhl_invoices.py` (`rglob`) and the doc changes
- [ ] If needed: Terraform and Azurite on the new Mac (Core Tools installed, see the entry above)

## 2026-12-12 – Mart review finished; UTM values cleaned; raw checks for all 15 tables

**Done**
- **Night run** (03:01 UTC): `pl_daily_load` succeeded in about 6 min, all 7 steps green; first scheduled `run_dhl`
  loaded all rows; 65 checks (42 raw, 23 mart), no errors, 1 warning (`missing_payment_fee` = 2).
- **Purchase prices complete:** `missing_cost` is ok; only the lines of deleted products have no cost (BR-PRD-04).
- **Staging:** UTM values trimmed, non-breaking spaces included (one newsletter name ended with one).
- **Mart review finished:**
  - `fact_order_items`: `variation_id`, `item_name`, `unit_price_net`, `revenue_before_discount` dropped → 14 columns.
  - `fact_web_daily`: `total_users` dropped (still in raw and staging).
  - `fact_ad_spend_daily`: no change.
  - `fact_shipping_monthly`: `shipping_revenue_net` → `customer_paid_shipping_net`; `shipping_result` →
    `shop_paid_shipping_net` (DHL cost − customer part, so now positive).
- **Raw checks** (empty table, freshness, row count drop) now cover `raw.dhl_parcels` and
  `raw.woocommerce_variations` → 71 checks (48 raw, 23 mart).
- All changes run in Azure; totals compared before/after: orders, sales and net revenue unchanged.
- Docs: both data dictionaries; business rules BR-CST-08 and BR-PRD-04 (private repo).

**Decisions**
- **No columns in a fact that other columns give exactly** – price per piece and revenue before discount are measures.
  Exceptions: `gross_margin` and `shop_paid_shipping_net` stay, because they are NULL when the cost is missing; a
  difference of two totals in Power BI would count those rows wrongly.
- **`total_users` not in the mart** – cannot be added up across days (a user on two days counts twice).
- **Shipping is a service, not a source of profit** (BR-CST-08) – orders above a limit ship free, so the table shows
  who paid the DHL cost instead of a "result": DHL cost = customers' part + shop's part.
- **Purchase prices are always net.**

**Problems & solutions**
- `TRIM` alone did not change the newsletter name: the last character was a non-breaking space (code 160) →
  `TRIM(REPLACE(meta_value, NCHAR(160), ' '))`.
- No Google Ads row for 2026-12-07 → correct: the campaign was paused for one day because of a website problem.
- Database paused in the middle of the work (error 40613) → retry after the wake-up.

**Open / next steps**
- [x] Payment fees of the Mollie and the Klarna order: left empty on purpose, the warning `missing_payment_fee` = 2 is
  expected
- [ ] Check tonight's run: 71 checks, first real `row_count_drop` comparison for the 2 new tables, GA4 data for
  2026-12-11
- [ ] Power BI: `fact_shipping_monthly.month_key` → `dim_date.date_key`
- [ ] `cogs_value` per unit or per line – check on the first new order with a value (BR-CST-03)
- [ ] WooCommerce clean-up: spelling *Tischelampen*, empty categories, SKUs, vague product names
- [ ] Azure: upgrade to Pay-as-you-go before the free trial ends (about 2027-01-01)

## 2026-12-11 – Night run checked; DHL parcels in raw; monthly shipping summary; mart review

**Done**
- **Night run** (03:01 UTC): `pl_daily_load` succeeded in about 5¾ min (WooCommerce, GA4, GSC copies all green);
  63 checks (42 raw, 21 mart), no errors, 2 warnings: `missing_payment_fee` (Mollie, Klarna) and
  `missing_cost` (sold lines without purchase price); `unknown_member` counts the deleted-product lines.
- **DHL return label invoice** checked: already in the data.
- **DHL one row per parcel:** `scripts/dhl_invoices.py` now writes `raw/dhl/dhl_parcels.csv` (invoice number, drop-off
  date, product, is_parcel, net, VAT); surcharges are added to their parcel, quantity 2 → 2 rows, flat fee and late
  charges are own rows (`is_parcel` = 0). Net and VAT totals are the same
  as in the invoice lines. Old `dhl_invoice_lines.csv` deleted (lake and Mac).
- **Raw:** `raw.dhl_parcels` (no primary key, full refresh). **Data Factory:** `ds_csv_lake` (generic CSV dataset),
  `pl_copy_dhl_to_raw` (DELETE, then copy), step `run_dhl` in `pl_daily_load` after GSC; debug run green,
  published.
- **Staging:** `staging.dhl_parcels` (1:1, only `TRIM` – the parser already cleans the PDF text).
- **Mart:** `mart.fact_shipping_monthly`, one row per month: DHL parcels, cost and VAT by drop-off month, sales and
  shipping paid by customers by order month, shipping result; 14 months. New check `parcels_vs_orders` → 64 checks
  (42 raw, 22 mart), all ok.
- **First result:** shows per month how much of the DHL cost the customers and the shop paid, incl. the monthly flat fee.
- Docs: both data dictionaries; business rules BR-CST-05/08/10/11 (private repo).
- **Mart review, one table at a time** (afternoon):
  - `dim_channel`: meaning and examples of every GA4 channel and how orders get their channel, in both data
    dictionaries.
  - `dim_category`: labels (*Geschenke*, *Neuheiten*, *Uncategorized*) not loaded, `is_label` dropped → 21 rows
    (7 main categories + unknown member, 13 subcategories).
  - `dim_product`: down to 7 columns (key, `product_name`, `brand`, `main_category`, `is_in_shop`, `created_date`,
    `loaded_at`); short product names for reports without brand and description (BR-PRD-05, 68 unique names);
    `&amp;` in names fixed in staging.
  - `dim_customer`: down to 7 columns; `first_purchase_date` as DATE; `customer_number` dropped.
  - `fact_orders`: `source_type` and `utm_medium` dropped; `payment_method` readable (PayPal, Karte, Klarna,
    Apple Pay; BR-ORD-08) with new check `unmapped_payment_method`; `utm_campaign` renamed to `email_campaign`
    (newsletter name, Email channel only).
  - Data dictionaries: raw layer source overview (15 raw tables), naming rule and language rule for labels.
  - `docs/daily_run_guide.md` updated (DHL step, checks, e-mail alert, monthly DHL routine).
  - All changes run in Azure; every review step compared before/after: same rows and values;
    65 checks: 63 ok + the 2 known warnings.

**Decisions**
- **One row per parcel instead of one row per invoice line** (BR-CST-05) – one invoice line per row made no sense
  for the analysis; prices on the invoice are per parcel, so splitting quantity 2 is exact, not an estimate.
- **Only 6 columns** – ICR number, unit price, VAT code and rate, gross amount and invoice date dropped (derivable
  or not needed); ICR is used only inside the parser to find a surcharge's parcel.
- **Late charge = own row** (e.g. *Sperrgut*, billed on the next invoice) – adding it to its parcel would
  mix two invoices; the monthly sum is right either way (month = drop-off date, BR-CST-09).
- **One table for parcels, flat fees and late charges** – one CSV, one copy step; `is_parcel` tells them apart.
- **Orders by order month, not completed month** (BR-CST-08) – the completion date was set by hand until 2026-12-08
  (on average 22 days later); by order month parcels and orders line up.
- **`parcels_vs_orders` checks only the latest invoiced month** (BR-CST-11) – 12.2025, 05.2026 and 06.2026 have fewer
  parcels than orders for a known reason.
- **Dimensions hold filter attributes only** – prices, stock, order counts and last purchase change over time and
  are measures from the facts, not columns in a dimension.
- **`main_category` stays a column in `dim_product`; `dim_category` is not linked in Power BI** – a second
  relationship from product to category would be a snowflake; one product has one main category, so a column is
  simpler and faster in the model.
- **Naming:** column names lower snake_case English; codes as the source delivers them; shop names never changed;
  labels in German like the shop (`Ohne Kategorie`, `Gelöschtes Produkt`, `Keine Kampagne`, `Karte`), GA4 channel
  names in English (industry standard), brand names not translated.
- **`email_campaign` instead of `utm_campaign`** – for Paid Search the column only repeated `campaign_key`
  (`google_cpc` or the campaign ID); the newsletter name is the only new information.

**Problems & solutions**
- `sqlcmd` gone again (scratchpad cleared) → downloaded again; this Mac needs the Intel build (`darwin-amd64`),
  the ARM build fails with *bad CPU type*.
- First query after the pause failed with error 40613 → retry worked.
- Parser stopped on invoice 1297041079: *Sperrgut* without a parcel above it (late charge) → own row.
- Debug run failed: *'1' of type String cannot be converted to type bit* → parser writes `True`/`False`.
- New pipeline not shown on the ADF home page (only recently opened items) → Author view, Refresh.
- Tables shown in the review without their keys, and with calculated columns that are not in the table → always
  show the key and mark calculated columns.

**Open / next steps**
- [ ] Look up the payment fees of the Mollie and the Klarna order at the providers
- [x] Check tonight's run: `run_dhl` green, 41 rows in `raw.dhl_parcels`
- [ ] Power BI: `fact_shipping_monthly.month_key` → `dim_date.date_key`
- [x] Raw checks (empty table, freshness, row count drop) do not cover `raw.dhl_parcels` and
  `raw.woocommerce_variations` yet
- [x] Missing purchase prices (see tasks for 2026-12-11 below)
- [x] `TRIM` for UTM values in staging (newsletter name ends with a space: *…LUANDLA ! *)
- [x] Continue the mart review: `fact_order_items`, `fact_web_daily`, `fact_ad_spend_daily`, `fact_shipping_monthly`
- [ ] WooCommerce clean-up: spelling *Tischelampen*, empty categories, SKUs, vague product names

## 2026-12-10 – DHL invoice parser with VAT; payment fee per order

**Done**
- **DHL invoices analysed:** 26 PDFs (12.2025–11.2026), up to three invoices per month (10th, 20th, month end); one
  invoice can span two months and carry late charges from the previous month. Layouts: flat fee only, domestic
  parcels, late charges ("vorherige Zeiträume"), return label (no ICR number), international parcel (Deutsche Post
  layout, wrapped product name).
- **Parser** `scripts/dhl_invoices.py` (runs on the Mac, own venv `scripts/.venv`, `pypdf` + `pycryptodome` for the
  AES-encrypted PDFs): one CSV row per invoice line from the detail lists, flat fee from the summary; no address,
  IBAN, customer number or tracking number. Uploads `raw/dhl/dhl_invoice_lines.csv` with `az` (login, no key).
- **Checks per invoice:** lines = invoice total (net), parcels = DHL's "Anzahl Sendungen", line VAT = invoice VAT,
  unknown VAT code → stop. Result: all invoices pass.
- **Payment fee per order:** found on the order in WooCommerce (`_paypal_fee`, `_stripe_fee`,
  `_wcpay_transaction_fee`) for almost all orders.
  Extract keeps the three keys (as text), `staging.woocommerce_order_meta.payment_fee`, `fact_orders.payment_fee`,
  new check `missing_payment_fee` → 63 checks (42 raw, 21 mart). Function App and SQL 03–06 deployed.
- Docs: both data dictionaries; business rules BR-CST-05/07/08/09/10/11/12/13/14/15, BR-PRV-02 (private repo).

**Decisions**
- **All DHL costs are shipping cost, return labels included** (BR-CST-12) – returns are not separated or matched to
  orders; the planned returns table gets no `return_shipping_cost`.
- **Monthly shipping summary instead of a cost per order** (BR-CST-08 postponed, BR-CST-10 postponed) – per month DHL
  cost incl. the flat fee (BR-CST-07), shipping revenue from customers, shipping result, parcels and shipped orders;
  nothing estimated, a month without invoice shows no cost. A cost per order can be added later (÷ shipped orders).
- **Parcels vs. orders check** (BR-CST-11) – warns only when there are fewer parcels than shipped orders.
- **Month of a DHL cost = drop-off date of the line** (BR-CST-09), not the service period; flat fee → invoice date.
- **PDFs stay on the Mac, only the CSV goes to the lake** – personal data (address, IBAN) never leaves the Mac
  (BR-PRV-01); one command per month. From 2027 DHL sends e-invoices (XRechnung/ZUGFeRD) → structured data instead
  of PDF text.
- **VAT is stored with 4 decimals, rounded to cents only in sums** (BR-CST-15) – DHL rounds once per invoice; rounding
  each line gave a few cents too much VAT. Net stays the main figure, VAT and gross next to it.
- **Payment fee = fee stored on the order, no VAT, kept on refunds, no estimate** (BR-CST-13).
- **No purchase VAT in the pipeline** (BR-CST-14 dropped) – the purchase list on the Mac is for accounting only; the
  analysis uses net purchase costs.

**Problems & solutions**
- `pdfplumber` could not be installed (its `cryptography` dependency needs a build on this Mac) → `pypdf`.
- Some PDFs are AES-encrypted → `pycryptodome`.
- Column headers and wrapped international lines broke the line parser → header list (`NOISE`), lines joined until
  they end with unit price + total.
- Python `round()` gave 1.99 instead of 2.00 for 1.995 → `Decimal` with `ROUND_HALF_UP`.
- Folder path with a space in `.env` broke `source .env` → value in quotes.

**Open / next steps**
- [x] DHL invoice with returns (BR-CST-12)
- [ ] Check the night run – moved to 2026-12-11

**Tasks for 2026-12-11**
1. [x] **Check the night run:** all steps green, 63 results in `dq.check_results`, `missing_payment_fee` = 2 (Mollie
   order, one Klarna order – look up the fees at the providers).
2. [x] **DHL step 2:** upload the CSV with VAT, `raw.dhl_invoice_lines`, ADF CSV dataset, `pl_copy_dhl_to_raw`, step in
   `pl_daily_load` (Claude writes SQL + JSON in Git; refresh from Git, Debug and Publish in ADF Studio).
3. [x] **DHL step 3:** staging view, monthly shipping summary in the mart, check BR-CST-11.
4. [ ] Still open from 2026-12-09: enter missing purchase prices in WooCommerce; `cogs_value` per unit or per line.

## 2026-12-09 – Night run checked; deleted products; mart stage 2: purchase cost and gross margin

**Done**
- **Night run** (03:00 UTC): `pl_daily_load` all 6 steps succeeded in about 6¾ min; 61 checks (42 raw, 19 mart), no
  errors, 1 warning (lines of deleted products); one new order.
- **Deleted products:** the lines on `product_key` -1 are X'mas products deleted after the season (WooCommerce sends
  `product_id` 0). `unknown_member` now only counts them, no warning (BR-PRD-04).
- **Purchase prices found:** WooCommerce core field "Cost of goods (€)" (API `cost_of_goods_sold`) – 25 of 56 simple
  products and all 26 variations (11 variable products) have a value; order-line `cogs_value` is empty on all lines.
- **Extract:** `products.py` reads the cost, new `variations.py` (variations of all variable products), costs sent as
  text; Function App deployed.
- **Raw:** `raw.woocommerce_variations`, `cost_of_goods_sold` (products), `cogs_value` (order lines);
  `pl_copy_woocommerce_to_raw` now loads 7 tables (`copy_variations_json_to_sql`), published.
- **Staging:** `cost_net` for products and variations (0 → NULL), new view `staging.woocommerce_variations`
  (attribute names in one spelling), `cogs_value` on order lines.
- **Mart:** `fact_order_items.cogs_net` (variation cost, otherwise product cost, × quantity) and `gross_margin`;
  new check `missing_cost` → 62 checks (42 raw, 20 mart).
- **First margin** for the sold lines with a cost; the others still need one.
- Docs: both data dictionaries; business rules BR-PRD-04, BR-CST-01/02/03/04/06 (private repo).

**Decisions**
- **Purchase price = WooCommerce COGS, net** (BR-CST-01) – variations have their own cost, sets have their own cost.
- **Variations are a lookup only** – no `dim_variation`, no variation level in Power BI; the mart procedure reads the
  cost from staging. Variations stay in the shop (two candles have different costs per variation).
- **No estimated costs** (BR-CST-02/06) – no 50 % fallback, no `is_cost_estimated`, no cost in `dim_product`; a line
  without a cost has no margin. All costs are entered in WooCommerce before the data reaches Power BI.
- **Past orders use today's cost** (BR-CST-03) – there is no price history; `cogs_value` wins once new orders carry it.
- **Negative and low margins are allowed** (e.g. clearance items); no "cost higher than price" check.

**Problems & solutions**
- ADF mapping typed in the UI was stored as a column name (`$['$[\'cost_of_goods_sold\']…']`) → mapping rows and the
  variations activity written in the pipeline JSON in Git, ADF reloaded from Git.
- ADF guessed `Int64` from the first cost (0) and failed on 12.5 → the extract sends costs as text (`as_text`).
- `cogs_value` empty on every line → ADF could not infer a type → explicit sink types on all new mapping rows.
- Cost lookup planned in staging → against the staging rule (no joins) → moved to `mart.usp_load_mart`.
- `sqlcmd` gone (session scratchpad cleared) → downloaded again.

**Open / next steps**
- [x] Check the night run
- [x] Mart stage 2 start – purchase prices (COGS)
- [ ] DHL invoice with returns (BR-CST-12) – moved to 2026-12-10

**Tasks for 2026-12-10**
1. [ ] **Check the night run** – first run with the new extract, pipeline and mart: all steps green, 26 rows in
   `raw.woocommerce_variations`, 62 results in `dq.check_results`, `missing_cost` count.
2. [ ] **Enter the missing purchase prices in WooCommerce** until `missing_cost` = 0 (biggest gaps: Duftwachs sets and
   09/07/11, Sapor umbrellas, Kalenderkerzen, teapot Joséphine, Serenity, Geschenkset 04/05, X'mas diffuser).
3. [ ] **DHL invoice with returns:** decide how return shipping is billed (BR-CST-12) before the DHL parser.
4. [ ] **`cogs_value`:** on the first new order with a value, check whether it is per unit or per line, then use it
   in the mart (BR-CST-03).

**Later:** see 2026-12-08 (DHL parser, Power BI model, returns table, price snapshot) and the dashboard/agent plan.

## 2026-12-08 – Checks live in pl_daily_load; e-mail alert; mart stage 1b and 1c (conversion rate, ROAS)

**Done**
- **Night run** (03:00 UTC, old pipeline): function 44 s (10 files), `pl_daily_load` 7 min 57 s,
  all succeeded; raw counts match the extract log (orders, lines, meta entries, GSC rows).
- **`pl_daily_load` published** with 6 steps: `run_woocommerce → run_ga4 → run_gsc → check_raw → load_mart →
  check_mart`. Test run (Trigger now, `load_date` 2026-12-08): all 6 steps succeeded in about 7 minutes.
- **Check results of the test run:** 52 results (42 raw, 10 mart) – 51 ok, 1 warning (lines with deleted products).
  Reconciliation: orders, amount paid and net revenue are the same in staging and mart. The mart is now
  loaded by the pipeline.
- **Docs:** README (German + English) – data quality section, mart and checks automated, limitations updated; both
  data dictionaries describe the `dq` schema and all checks.
- First order analysis: revenue by category, items per order, repeat customers.
- **E-mail alert** (Terraform): action group `ag-luandla-alerts` + metric alert `alert-adf-pipeline-failed`
  (`PipelineFailedRuns` > 0, checked hourly); e-mail address in the gitignored `terraform.tfvars`.
- **Mart stage 1b:** `dim_channel` with GA4 channel names; customer key 1, 2, 3 … plus `customer_number` K00001;
  `completed_date_key`, `customer_order_number`, order attribution columns; VAT correction for orders booked
  without VAT (DE + AT, 19 %).
- **Mart stage 1c:** `dim_campaign`, `fact_web_daily` (day × channel, 461 rows), `fact_ad_spend_daily`
  (day × campaign, 13 rows), `fact_orders.campaign_key`. 7 new checks → 61 per night, all ok except the known
  warning (lines with deleted products).
- **First results:** conversion rate overall and per channel, ROAS per campaign.
- **Business rules moved to a private repo** (`luandla-private-docs`, nested in `private/`, ignored by this repo).
- Docs: both data dictionaries and both READMEs for stage 1b/1c and the e-mail alert; returns table planned.

**Decisions**
- **Storage health warning is harmless** – appears once about 30 s after a new instance starts (managed identity not
  ready at the first health probe); storage works right after (timer, lake uploads). No longer watched.
- **Revenue = completed orders only** (BR-ORD-02) – the shop now sets `completed` on the shipping day.
- **ROAS counts all paid, non-reversed orders** (completed, processing, on-hold; BR-MKT-08) – ad decisions need fast
  numbers; revenue stays completed-only.
- **Channel names = GA4 names** (BR-MKT-07) – orders and sessions comparable per channel without joining the facts.
- **VAT-free orders were a system mistake** – corrected in the mart at 19 % (BR-ORD-07); new cases show up as warning
  `vat_free_order`.
- **Free returns cost shipping** – return labels belong in the shipping cost (BR-CST-12, open until a DHL invoice
  with returns is checked).

**Problems & solutions**
- `row_count_drop` reported "no previous run" in the test → expected, the test history was cleared on 2026-12-07;
  tonight's run is the first real comparison.
- VAT correction first covered only DE → one order was from Austria; AT added, plus the `vat_free_order` check.
- Test notification of the action group failed ("not supported on a free subscription") → real alerts still work.
- Conversion rate of *Unassigned* looks far too high → not real: unattributed orders land there, GA4 counts the same
  sessions as Direct/Organic Search. Documented as a known limitation.

**Open / next steps**
- [x] E-mail alert when `pl_daily_load` fails
- [x] Orders without VAT → system mistake, corrected in the mart (BR-ORD-07)
- [x] Conversion rate and ROAS (stage 1c)

**Tasks for 2026-12-09**
1. [x] **Check the night run** – first scheduled run with checks and the new tables: all 6 steps green, 61 results in
   `dq.check_results`, first real `row_count_drop` comparison, `fact_web_daily` / `fact_ad_spend_daily` filled
   with the new day, no alert e-mail.
2. [x] **Mart stage 2 start – purchase prices (COGS):** check where WooCommerce stores the cost per product, add it to
   the product extract, `dim_product.cost_net`, first gross margin per product and category (BR-CST-01).
3. [ ] **DHL invoice with returns:** pick one monthly invoice that contains return labels → decide how return
   shipping is billed (BR-CST-12) before the DHL PDF → CSV parser is built.

**Later**
- [ ] DHL PDF → CSV parser (only parcel lines, no addresses or IBAN), shipping cost per order, margin after shipping
- [ ] Power BI: semantic model with measures (revenue, conversion rate, ROAS per BR-MKT-08)
- [ ] Fix the category typo "Tischelampen" in WooCommerce
- [ ] **Returns table (task D)** – today only `fact_orders.status = 'refunded'`; partial
  returns, returned products, refund amount/date and return shipping are not visible.
  - Extract: WooCommerce refunds per order (amount, date, reason, refunded items) → raw table → staging view
  - `mart.fact_returns`, one row per returned item: `refund_id`, `order_id`, `refund_date_key`, `customer_key`,
    `product_key`, `quantity_returned`, `refund_net`, `refund_reason`, `is_full_refund`, `return_shipping_cost`
    (from DHL invoices in stage 2, BR-CST-12)
  - Checks: refund total staging = mart, orphan keys
  - Open question: refund ≠ return (goodwill refund without return, return before refund) → mark in the refund
    reason, e.g. "Retoure" / "Kulanz"?
- [ ] **Daily price snapshot** of products – start soon, so price history exists for later price tests.

**Plan: dashboard and agent phase** *(draft, will change)*
- **Dashboard = Power BI** – the one place to check the business. Mac → decide first: Windows VM, browser only or
  Windows VM in Azure. Copilot not used (goal: build agents myself).
- **Agents = several specialists, one shared tool layer:**
  - Shared tools (MCP server): `query_mart` (read-only), `get_business_rule`, `describe_table`; privacy rule
    BR-PRV-01 applies to all agents.
  - **Marketing agent** – channels, conversion rate, campaigns, ROAS (data ready; missing: Search Console in the
    mart, B3).
  - **Sales agent** – revenue, products, categories, baskets, customers (data ready; missing: returns, task D).
  - **Pricing** – only after stage 2 (COGS, DHL costs → margin); needs the price history.
- **Order:** 1) MCP server + agents as Claude projects (own instructions and rules per agent) → 2) Streamlit with the
  Claude API: own agent loop, router between agents, hosting in Azure – reuses the same tools.
- **Rule for all agents:** they analyse and recommend; decisions (prices, ad budget) stay with me.

## 2026-12-07 – First automatic run checked; storage keys off; mart stage 1; data quality checks

**Done**
- **Mart stage 1 (sales):** `sql/04_create_mart_tables.sql` (6 tables) and `sql/05_create_mart_procedures.sql`
  (`mart.usp_load_mart`, full refresh in one transaction). Run in Azure: `dim_date` 1095, `dim_category` 31,
  `dim_product` 68, customers, orders and order items filled.
- **Data dictionary** for the mart in German (`docs/data_dictionary_de.md`) and English (`docs/data_dictionary.md`).
- **Data quality checks:** `sql/06_create_quality_checks.sql` – schema `dq`, `dq.check_results`,
  `dq.row_count_history`, `dq.usp_run_checks @stage = 'raw' / 'mart'` (empty tables, table and source freshness,
  row count drop, GSC duplicates, staging-vs-mart reconciliation, orphan keys, unknown members). `GRANT EXECUTE` on
  `dq` and `mart` for the Data Factory identity. Test run: all error-level checks OK.
- **`pl_daily_load`** extended in Git: `run_gsc → check_raw → load_mart → check_mart` (committed, **not yet
  published**).
- **README** rebuilt (German + English `README_en.md`): architecture diagram, automated vs. manual, load strategy per
  source, failure behavior, design decisions with trade-offs, known limitations.
- Business rules catalog started (kept locally, not in the repo).
- WooCommerce checks: refunds – only full refunds, no partial refunds on completed orders; COGS – WooCommerce 11.3.1 has
  purchase prices built in, 5 of 67 products filled.
- **First timer run** (03:00 UTC): function 39 s (`load_date` 2026-12-07, 10 files), `pl_daily_load` 6 min 17 s, all
  succeeded. Rows copied per activity in Data Factory match the extract log for all 13 raw tables (e.g. 67 products,
  175 product categories).
- **Storage keys off on `stluandlafunc`** (`--allow-shared-key-access false`). Before: storage metrics showed 0 key
  requests since 2026-12-06 21:20, only OAuth. After: restart, `Host lock lease acquired`, no warnings.
- `daily_run_guide.md`: log query with `--offset 24h`.

**Decisions**
- **Tenant ID stays in the public repo** (exception to "no account IDs") – Data Factory writes it into
  `adf/factory/adf-luandla-analytics.json` itself on every save; it is not a secret and gives no access without a
  login and a role. Making the repo private would hide the portfolio.
- **Sales = completed orders only; revenue = net, without shipping, after discounts; order date = when placed** – the
  basis for margin and ROAS.
- **Fact tables keep all statuses** with an `is_sale` flag – cancellation rates stay possible; every measure filters
  on `is_sale = 1`.
- **Customer key = 1, 2, 3 … by first order, shown as K00001** instead of an e-mail hash – easier to read; the e-mail
  is used only during the load. Numbers shift only if an older order is deleted.
- **Main category = most assignments**, labels (Geschenke, Neuheiten, Uncategorized) skipped, tie → lowest ID.
- **Purchase price from WooCommerce COGS, 50 % of the price as fallback** (flagged as estimated); **DHL invoices: PDF →
  CSV**, cost = monthly average per parcel, monthly flat fee = overhead.
- **Refunds: rule plus check** – full refunds have status `refunded` and are excluded; partial refunds go into the
  extract when the first one occurs.
- **Checks in SQL instead of dbt** – no new tool; raw checks run before the mart load, so broken raw data never
  replaces a good mart (circuit breaker). Duplicate and NULL keys are not re-checked where primary keys already
  enforce them.
- **Thresholds:** row count drop > 10 % and table older than 30 h = error; GA4 > 3 days and GSC > 5 days behind =
  warning; 1 cent tolerance on totals, 5 cents per order.

**Problems & solutions**
- No SQL client on the Mac → Microsoft `sqlcmd` (go-sqlcmd) as a temporary download, login with `az login`
  (`--authentication-method ActiveDirectoryAzCli`); first attempt after a pause fails with error 40613 → retry.
- Data Factory had no `EXECUTE` permission → `GRANT EXECUTE ON SCHEMA::dq / mart` in `06`.
- First check run: one order off by 2 cents → WooCommerce rounds tax per line; 5 cents tolerance per order.
  GA4 always 2 days behind (yesterday is incomplete at 04:00) → warning only from 3 days.
- `→` shown as `?` in check details → non-Unicode text; replaced with `->`.
- Log query for the 03:00 run returned 0 rows → `az monitor app-insights query` only searches the last hour by
  default; `--offset 24h`.
- One health check warning at 14:13 UTC on a new instance: *Unable to create client for AzureWebJobsStorage* → only
  once, the host lock worked before and after, no failed runs; keep an eye on it.

**Open / next steps**
- [x] Data Factory descriptions point to the Function App modules (old script names removed, published)
- [x] Tenant ID in `adf/factory/adf-luandla-analytics.json`: accepted (see decisions)
- [x] Watch for the storage health warning; check tonight's run (harmless, see 2026-12-08)
- [x] Mart design (stage 1: sales)
- [x] Publish `pl_daily_load` in Data Factory, test run with all 6 steps (2026-12-08)
- [x] After the first real run: README + docs for the `dq` checks (2026-12-08)
- [ ] E-mail alert when `pl_daily_load` fails
- [ ] Mart stage 2: COGS in the extract, DHL PDF → CSV, first margin and ROAS
- [ ] Fix the category typo "Tischelampen" in WooCommerce

## 2026-12-06 – Go-live in Azure: Terraform, Key Vault, pl_daily_load, deployment

**Done**
- **Terraform** set up in `infra/` (installed via conda, provider `azurerm` 4.81.0, local state). Creates the Key Vault
  `kv-luandla-analytics` (RBAC) and four role assignments: own user *Key Vault Secrets Officer*; Function App
  *Key Vault Secrets User*, *Data Factory Contributor* and *Storage Blob Data Owner* on `stluandlafunc`. Existing
  resources are only read (`data` blocks). Guide: `docs/terraform_guide.md`.
- **Secrets** `wc-consumer-key`, `wc-consumer-secret`, `google-key-json` stored by hand; the app settings
  `WC_CONSUMER_KEY`, `WC_CONSUMER_SECRET`, `GOOGLE_KEY_JSON` are Key Vault references (all green). No code change:
  `google_auth.py` already read `GOOGLE_KEY_JSON`.
- **`pl_daily_load`** in Data Factory: parameter `load_date`, Execute Pipeline WooCommerce → GA4 → GSC (wait on
  completion, on success). First copy activity of each copy pipeline: retry 2× after 60 s. Debug run succeeded.
- **Pipeline start from the function:** new `function_app/data_factory.py` (`start_daily_load`, logs the run ID),
  called after the last module; `azure-mgmt-datafactory==10.0.0`; app setting `AZURE_SUBSCRIPTION_ID`. Local test:
  function 64 s, `pl_daily_load` 5 min, all succeeded.
- **Deployed** to `fn-luandla-analytics` (21 KB, remote build). **First run in Azure**, started by hand: function 29 s
  (10 files), `pl_daily_load` 4 min 43 s, all succeeded.
- **Function App storage without keys:** `AzureWebJobsStorage__accountName = stluandlafunc` and deployment storage
  with `SystemAssignedIdentity`; both connection strings removed. Redeploy and second run fine (`Host lock lease
  acquired`, no warnings).
- **Cleanup:** old scripts in `data/` removed; `pipeline_guide.md`, `function_app_guide.md`, `table_design.md` and
  `README.md` updated. New `docs/daily_run_guide.md` (triggers, run order, failures, manual runs).

**Decisions**
- **Terraform starts with new resources** – the existing ones are read with `data` blocks; `terraform import` later.
- **Secret values and app settings outside Terraform** – values in Terraform end up in plain text in the state file;
  app settings can only be set on resources Terraform manages (the Function App is only read).
- **Key Vault: RBAC, soft delete 7 days, no purge protection** – roles instead of access policies; the vault can be
  deleted for good when the project ends.
- **Only one trigger: the timer in the Function App** – the function starts `pl_daily_load` only after all files exist
  and never after a failed extract; Data Factory has no schedule of its own (shown there as *Manueller Trigger*).
- **The function does not wait for the load** – Data Factory reports its own result; the run ID in the function log
  links both.
- **Data Factory Contributor** – no built-in role can only start runs; scoped to this factory.
- **Retry only on the first copy activity** – it wakes the paused database; safe because every copy empties its table
  first.
- **Storage Blob Data Owner on `stluandlafunc`** – the runtime needs blob leases (timer lock); *Contributor* is not
  enough.
- **`daily_run_guide.md` separate from `pipeline_guide.md`** – one explains how it runs, the other how it was built.

**Problems & solutions**
- `brew: command not found` → `conda install -c conda-forge terraform`.
- Text typed while conda was solving went into its `Proceed ([y]/n)?` prompt → wait for the prompt, then type `y`.
- `read -s` length 143 or 0 instead of 43 → double-click the value in VS Code to copy only the key; check with
  `echo ${#VAR}` and `echo ${VAR:0:3}`.
- Key Vault secret names allow no underscores → `wc-consumer-key` etc.; the app setting names keep underscores.
- Debug run: *Server provided routing information, but timeout already expired* → the serverless database was paused;
  second run fine; retry 2× 60 s added.
- Publish failed: *invalid reference 'ds_json_lake'* → the live factory was empty (only debug runs so far, but
  `adf_publish` said "published"); checked with `az rest` that live held nothing, then *Overwrite live mode*.
- Retries in Git but not live → the change was saved after publishing; always *Save all*, then *Publish*.
- `defaultHostName` empty for the Flex Consumption app → `properties.defaultHostName`.
- `function_app/.azurite/` (local Azurite data) showed up in Git → `.gitignore` and `.funcignore`.
- `func start`: *Value cannot be null. (Parameter 'source')* → harmless Core Tools message, the host starts normally.

**Open / next steps**
- [x] Check the first timer run on 2026-12-07 (03:00 UTC): timer fired 03:00:00, function 39 s, `pl_daily_load`
      6 min 17 s, all succeeded
- [x] Count rows in the raw tables: all 13 match the extract log (rows copied per activity in Data Factory, e.g.
      67 products)
- [x] Turn off storage key access on `stluandlafunc` (2026-12-07)
- [ ] Terraform: remote state; `terraform import` for the existing resources
- [ ] Data Factory pipeline descriptions still name the old scripts (`extract_gsc.py`, `extract_orders.py`)
- [ ] Switch the timer to weekly when the free trial ends
- [ ] Still open from 2026-12-05 and 2026-12-03: order without attribution entries, first ROAS, mart design, DHL

## 2026-12-05 – Function App code: extract scripts as modules, first local run

**Done**
- Rebuilt the five extract scripts as modules in `function_app/extract/` (`categories`, `products`, `orders`, `ga4`,
  `gsc`), each with `main(load_date)` and an `if __name__ == "__main__"` block for local runs. Shared helpers:
  `lake.py` (`save_json`), `woocommerce.py` (`get_all`, with `timeout=60` and `raise_for_status`),
  `google_auth.py` (Google key from `GOOGLE_KEY_JSON` in Azure or `GOOGLE_KEY_FILE` locally). Same fields, filters
  and lake paths as before – Data Factory needs no changes.
- `function_app.py`: timer trigger `daily_extract`, every day at 03:00 UTC, one `load_date` for all files; stops on
  the first error. Plus `requirements.txt` (versions pinned to the tested ones), `host.json` (30-minute timeout),
  `local.settings.json` (not in Git), `.funcignore`, `function_app/README.md`.
- Each script tested on its own: categories, products, orders, GA4 and Search
  Console files written.
- Installed Azure Functions Core Tools 4.17.0, Azurite 3.38.0 and `azure-functions`; created `function_app/.venv`.
  **First run in the local Azure Functions runtime: Succeeded, 9 files, about 60 seconds.**
- Logging: `print` → `logging.info` in all scripts; the `azure` loggers set to `WARNING`.
- New guide `docs/function_app_guide.md` (what a Function App is, setup, code, local run, troubleshooting).

**Decisions**
- **Code moved to `function_app/`** instead of copies – Azure uploads only this folder; one place, nothing gets out of
  sync. The old scripts in `data/` stay until the Function App runs in Azure.
- **Function App extracts, Data Factory loads** – the function starts the pipeline only after all files exist.
- **Key Vault** for the WooCommerce keys and the Google key, not plain app settings.
- **Daily during the free trial, weekly afterwards** (`schedule="0 0 3 * * 1"`) – the main cost is Data Factory
  (roughly €6–7 a month daily, €1–2 weekly, estimated from list prices). Whether ads run does not matter.
- **Stop the whole run on the first error** – a failed run is visible, a half load is not.
- **`pandas` removed** from the extract scripts – it was only used for `print(head())`.
- **Logging instead of print** – `print` output arrived only at the end of a run; logging lines appear immediately
  with a level. Azure SDK logs at `WARNING`: 29 lines per run instead of about 750 (Application Insights is billed by
  volume).
- **`host.json` without comments** – JSON allows none; the settings are explained in `function_app/README.md`.

**Problems & solutions**
- `No module named 'extract'` → started from the home folder; `cd function_app` first (`python -m extract.<script>`).
- `func --version`: `ENOENT … bin/func` → the first-time setup downloaded the runtime zip (650 MB) but stopped
  unpacking; unzipped it by hand in the Core Tools `bin` folder and `chmod +x func`.
- `python3 exited with code 139` → the Functions worker loads its own gRPC 1.70 / protobuf 5.29 before the conda
  environment (gRPC 1.84 / protobuf 7 needed by `google-analytics-data`). The worker only prioritizes a
  `site-packages` folder inside the project, so: `.venv` inside `function_app/` with only `requirements.txt`.
- `Failed building wheel for cryptography` → the newest version has no package for Intel Macs (would need Rust);
  `pip install … --only-binary=:all:` takes 48.0.1. Local only, `requirements.txt` unchanged.
- `Connection refused (127.0.0.1:10000)` → Azurite was not running; it needs its own terminal window.
- About 700 lines of HTTP request headers per run → `logging.getLogger("azure").setLevel(logging.WARNING)`.

**Open / next steps**
- [ ] The 37th order has no order attribution entries (meta stays at 210) – check whether it is a manual/test order or
      a declined cookie banner
- [ ] Optional: delete the Core Tools zip (650 MB) in the Core Tools `bin` folder
- [ ] Open points from 2026-12-03 still apply (first ROAS, mart design, DHL)

**Plan for 2026-12-06**
1. [x] **Key Vault** `kv-luandla-analytics` (Sweden Central): secrets for `WC_CONSUMER_KEY`, `WC_CONSUMER_SECRET` and
   the content of the Google key file (`GOOGLE_KEY_JSON`); role *Key Vault Secrets User* for the Function App's
   managed identity; app settings with `@Microsoft.KeyVault(...)` references.
2. [x] **Master pipeline** `pl_daily_load` in Data Factory (UI): parameter `load_date`, Execute Pipeline activities
   for `pl_copy_woocommerce_to_raw` → `pl_copy_ga4_to_raw` → `pl_copy_gsc_to_raw`.
3. [x] **Start it from the function:** role for the Function App's managed identity on the Data Factory; code at the
   end of `daily_extract` that starts `pl_daily_load` with the same `load_date`; test locally.
4. [x] **Deploy** to `fn-luandla-analytics` and start the first run in Azure by hand; check Application Insights,
   the lake files and the raw tables.
5. [x] Function App storage: switch `AzureWebJobsStorage` from the storage key to the managed identity.
6. [x] If everything runs: remove the old scripts in `data/` and update `pipeline_guide.md` and `README.md`.

## 2026-12-03 – Google Ads cost in the pipeline; staging layer complete

**Done**
- GA4 ads test passed: Google Ads cost, clicks and impressions arrive through the GA4 Data API (checked
  for two days of one campaign).
- New GA4 report `google_ads_daily` in `extract_ga4.py` (date × campaign → cost, clicks, impressions), table
  `raw.ga4_google_ads_daily`, Copy activity `copy_google_ads_daily_json_to_sql` in `pl_copy_ga4_to_raw`, view
  `staging.ga4_google_ads_daily` (date as DATE, campaign ID as BIGINT, cost with all six decimals). First load:
  24 Nov – 2 Dec.
- `staging.ga4_page_events`: removed the trailing `/` from `page_path` (5,239 of 6,474 rows), so paths match
  `staging.gsc_search_performance`; rows are summed per day, path and event. Checked `ga4_landing_pages`: GA4 already
  delivers it without the slash. Staging is complete: 13 raw tables, 13 views.

**Decisions**
- **No backfill table** – GA4 imported 24–30 Nov by itself a few hours after the test (the same query returned 0
  rows in the morning). The values match the Google Ads CSV export to the cent; the CSV in `ads-backfill/` is only a
  reference now.
- **Campaign level only** – Performance Max has no ad groups or keywords; GA4 returns 0 rows with these dimensions.
- **Name `google_ads_daily`** – "ads" alone would be ambiguous if other ad platforms are added.
- **Own raw table** – different grain from the other GA4 reports (one row per day and campaign).
- **Cost not rounded in staging** – rounding is a reporting decision; rounding each day first would make totals less
  exact.
- **Database auto-pause stays at 60 minutes** – the free offer allows only the default delay when the database pauses
  after the free amount is used; 15 minutes would need billing beyond the free amount.

**Problems & solutions**
- `run_report` converted every metric with `int()` → `advertiserAdCost` is a decimal; added `decimal_metrics`.
- SQL connection timeout → the serverless database was resuming from auto-pause; worked on retry.

**Open / next steps**
- [ ] First ROAS per campaign (WooCommerce revenue ÷ ad cost, joined on the campaign ID)
- [ ] Mart design: business questions, facts, dimensions (read `docs/table_design.md` first)
- [ ] DHL shipping cost: decide how to get the invoices into the pipeline – goal: as much automation as possible
      (nothing decided yet; check invoice format and mailbox first)
- [ ] Bot traffic (e.g. `/wp-login.php`, 2nd most viewed page) – filter in the mart
- [ ] Decide on order 988712; Google Ads "missing Google tag" warning and old GA4 link

## 2026-12-02 – Move to the business's own Azure subscription; less customer data

**Done**
- Moved the whole project from the university subscription (Azure for Students, university login) to the business's
  own subscription (free trial, budget alert set). New resources in `rg-ecommerce-analytics`, region
  **Sweden Central**: lake `stluandlalake`, SQL server `sql-luandla-analytics` (Entra ID only) with database
  `ecommerce-analytics-db` (serverless, free offer), Data Factory `adf-luandla-analytics`.
- Recreated the setup: schemas, 12 raw tables and 12 staging views from `sql/01–03`; Data Factory user with
  `db_datareader`, `db_datawriter`, `db_ddladmin`; role *Storage Blob Data Contributor* on the lake for me and for the
  Data Factory managed identity; SQL firewall (Azure services + my client IP).
- Connected the new Data Factory to this repository (same branches and root folder); pipelines, datasets and linked
  services came from Git. Updated the lake and server names in the linked services and in the 5 extract scripts.
- Backed up the old lake locally before the move.
- Created the Function App `fn-luandla-analytics` (Flex Consumption, Python 3.13 like the local `python_course`
  environment, managed identity with *Storage Blob Data Contributor* on the lake) and its storage account
  `stluandlafunc`; no code yet. The old Function App was empty (no functions, only default settings).
- Deleted the university resource groups (`rg-ecommerce-analytics`, `DefaultResourceGroup-DEWC`) after checking: same
  24 database objects in old and new database, old lake fully backed up, no triggers in the old Data Factory.
  Removed the old factory file `adf/factory/adf-ecommerce-analytics-26.json`.
- First full load into the new setup (load date 2026-12-02): 30 categories, 67 products, 175 product-category links,
  orders with items and attribution, Search Console and the 5 GA4 tables.

**Decisions**
- **Own subscription** – the project holds business data and must not depend on a university account that ends with
  the studies.
- **Sweden Central** instead of Germany West Central – Germany West Central did not allow new SQL servers on this
  subscription; Sweden Central is still in the EU.
- **Drop street (`billing_address_1`) and `payment_method_title`** – not needed for the analysis;
  `payment_method_title` can contain the PayPal e-mail address. Removed from `_fields`, the raw table, the staging view
  and the mapping (orders mapping 21 → 19 columns). First and last name, e-mail, postcode, city and country are kept
  (top customers, regions). This closes the open point "Mart: do not pass on `payment_method_title`".
- **Same resource names in the new subscription where possible** – keeps the docs and code changes small.

**Problems & solutions**
- `RegionDoesNotAllowProvisioning` for the SQL server in Germany West Central → deleted the resource group (only the
  empty lake was in it) and recreated everything in Sweden Central.
- *Fehler beim Verbinden* when testing `ls_adls_datalake` → the lake had no data role assignments (most likely removed
  by Azure's clean-up after the first lake with the same name was deleted); recreated both roles, the test passed after
  a few minutes.
- The firewall rule for Azure services failed right after the server was created → worked on the second try.
- `MissingSubscriptionRegistration` when creating the Function App → the new subscription had never used these
  services; registered `Microsoft.Web`, `Microsoft.Insights`, `Microsoft.OperationalInsights`,
  `Microsoft.AlertsManagement` (one-time, free).

**Open / next steps**
- [x] Delete the university resource group; remove `adf/factory/adf-ecommerce-analytics-26.json`
- [ ] Function App: switch its own storage (`AzureWebJobsStorage`) from the storage key to the managed identity when
      the code is deployed
- [ ] Delete the local lake backup (contains full customer data) once the new setup has run for a while
- [ ] Upgrade the trial to Pay-as-you-go before it ends (30 days, about 2027-01-01)
- [ ] Open points from 2026-12-01 still apply (GA4 ads test, mart, order 988712, Google tag)

**Plan for 2026-12-03**
1. [x] GA4 ads test (read-only): do cost, clicks and impressions arrive for 1–2 December? If not, check the GA4 ↔ Ads
   link and wait another day.
2. [ ] Ad cost into the pipeline (only if the test shows data):
   - [x] `extract_ga4.py`: new report date × campaign × ad group × keyword → cost, clicks, impressions
         (campaign level only, see 2026-12-03)
   - [x] raw table + Copy activity in `pl_copy_ga4_to_raw` + staging view
   - [x] backfill: load the CSV for 24–30 Nov (`ads-backfill/`) into the lake and the database
         (not needed: GA4 imported these days itself)
   - [ ] first ROAS per campaign (WooCommerce revenue ÷ ad cost)
3. [x] If time: staging – remove the trailing `/` from `ga4_page_events.page_path`

Later this week: mart design (business questions, facts, dimensions); Function App code + trigger (automation);
DHL shipping cost (check invoice format and mailbox first); decide on order 988712; Google Ads "missing Google tag"
warning and old GA4 link.

## 2026-12-01 – Data check, firewall fix and Google Ads setup

**Done**
- Checked the first 5 rows of all 11 staging views (see *Open / next steps* for the findings).
- Replaced the SQL server firewall rule for my client IP (new rule `ClientIP_2026-12-01`, old rule from 2026-09-24
  deleted).
- Read-only checks for Google Ads: GA4 Data API (ads metrics by campaign, ad group, keyword, search term, device,
  network type) and WooCommerce order attribution (`meta_data`).
- Linked GA4 to the correct Google Ads account (the old link pointed to an account without campaigns); auto-tagging on.
- Set the Final URL suffix in Google Ads (account level):
  `utm_source=google&utm_medium=cpc&utm_campaign={campaignid}`.
- Saved the Google Ads export for 24–30 Nov 2026 in `ads-backfill/` (`google_ads_daily_2026-11-24_to_2026-11-30.csv`
  to load, `Campaign report.csv` as the original export).
- **Order attribution loaded:** `extract_orders.py` also requests `meta_data` and keeps the 11 attribution keys
  (`META_KEYS`); new raw table `raw.woocommerce_order_meta` (`order_id`, `meta_key`, `meta_value`); new Copy activity
  `copy_order_meta_json_to_sql` (collection reference `$['meta_data']`, runs after the order items); new view
  `staging.woocommerce_order_meta` (pivot to one row per order). Checked: all values kept.
- Reloaded all WooCommerce tables (first load since October): 30 categories, 67 products, 175 product-category
  links, all orders with their items.

**Decisions**
- **Google Ads cost from the GA4 Data API** (`advertiserAdCost`, clicks, impressions) – no new credentials, same
  pipeline as the other GA4 reports. The Google Ads API (developer token) only if more detail is needed later.
- **ROAS from WooCommerce revenue, not from GA4** – GA4 purchases have no revenue; WooCommerce order attribution
  (`_wc_order_attribution_*`) links each order to its source and, from 2026-12-01, to the campaign ID.
- **Campaign ID as the join key** between orders and ad cost (`{campaignid}` in the URL suffix), not the campaign name.
- **Cost for 24–30 Nov from the backfill CSV** – GA4 only has cost data from the day of the new link (2026-12-01).
- **One order mapped manually** to its campaign – its click came before the URL suffix (`utm_campaign`
  was filled with `google_cpc` by WooCommerce from the `gclid`; `gad_campaignid` in the landing URL does
  not match the Ads campaign ID).
- Attribution fields `user_agent` and the full `session_entry` URL (with `gclid`) are not loaded – personal tracking
  data that the analysis does not need.
- **`meta_data` filtered in `extract_orders.py`** (exception to "save the API response unchanged") – the 84 meta keys
  include payment tokens, card digits and a plugin secret key; keeping only `META_KEYS` is data minimization, like
  `_fields`. Alternatives rejected: all of `meta_data` in the lake; `meta_data` as one JSON text column in
  `raw.woocommerce_orders` (needs *map complex values to string*, harder to inspect).
- **One generic table `raw.woocommerce_order_meta`** (key–value rows, filled with a collection reference like
  `order_items`) instead of attribution columns in `raw.woocommerce_orders` – new keys (fees, shipping dates) only
  need `META_KEYS` and the staging view. The pivot to columns happens in staging.
- **`ads-backfill/` is not committed** (added to `.gitignore`) – source data belongs in the Data Lake, not in Git,
  and the export contains the Google Ads account ID (public repository). The CSV goes to the lake when the ads load
  is built.
- **No language field** – `itrk_wc_order_locale` is `de` on all orders that have it; `wpml_language` and
  `linguise_language` appear on one order each. A language or A/B test later needs its own stored variant.

**Problems & solutions**
- Python could not connect to Azure SQL (`DefaultAzureCredential` failed) → the Azure CLI is in `~/.local/bin`,
  which is not on the PATH of every shell; added it to the PATH for the run.
- Connection timeout after login → my home IP had changed since the firewall rule was created; replaced the rule.
  Happens again whenever the provider assigns a new IP.
- GA4 returned 0 rows for all ads metrics → GA4 was linked to the wrong Google Ads account; linked the campaign
  account.
- Cloned the whole pipeline instead of the activity, and typed the activity name into the pipeline's
  *Eigenschaften* panel → discarded it; cloned the activity on the canvas (⧉) and named it in the bottom panel.
- The `</>` code of a single activity is read-only → edited the mapping in the pipeline code (`{}`); the replaced
  `translator` block had taken the closing brace of `typeProperties` with it → added it again.
- `PathNotFound` for `categories_2026-12-01..json` → a full stop typed after `load_date` in the *Debuggen* popup.
- `python: can't open file '/Users/Eileen/data/…'` → the Mac Terminal starts in the home folder; `cd` into the
  project first.

**Open / next steps**
- [ ] Rerun the GA4 ads test in 1–2 days to confirm cost data arrives from 2026-12-01
- [ ] `extract_ga4.py`: new ads report (date × campaign × ad group × keyword → cost, clicks, impressions); raw table,
      Copy activity, staging view
- [ ] Load the backfill CSV (24–30 Nov) as a raw table
- [x] `extract_orders.py`: add the attribution fields; raw table and staging view
- [x] Reload WooCommerce data – raw still has only the orders from October
- [x] Check the 12 new products (categories, prices) in staging – all have categories and prices; findings
      (variable products, drafts) in `docs/table_design.md`, section 5 (`dim_product`)
- [ ] Mart: `session_entry` → path (same rule as `gsc_search_performance.page_path`) for joins with GA4/GSC
- [ ] Staging: remove the trailing `/` from `ga4_page_events.page_path` (landing pages have none)
- [x] Mart: do not pass on `payment_method_title` as delivered (contains PayPal e-mail addresses) – no longer loaded
      (2026-12-02)
- [ ] Mart: match product pages by slug – Search Console also has `/shop/<category>/<slug>` paths
- [ ] Mart: join order items on `product_id`, revenue from order items (names and prices changed since purchase)
- [ ] Decide whether order 988712 (own test order?) is excluded
- [ ] Google Ads: fix "your website is missing a Google tag" (conversion tracking); remove the old GA4 link

## 2026-10-04 – Staging layer: 11 views

**Done**
- `sql/03_create_staging_views.sql`: one view per raw table (5 WooCommerce, 5 GA4, 1 Search Console), all created
  in Azure SQL and checked against raw (row counts; for Search Console also the sums of clicks and impressions and the
  unique key). Cleaning rules per view: `docs/table_design.md`, section 4.
- Data checks before each view (HTML entities, decimal separator, empty strings, `0` as "no ID", date formats,
  `(not set)`, URL formats) – results and mart notes in `docs/table_design.md`, sections 5–7.

**Decisions**
- `''` → `NULL` and `0` as "no ID" → `NULL` (`parent_id`, `customer_id`, `product_id`, `variation_id`) – a missing
  value is always `NULL`.
- Amounts with `CAST`, not `TRY_CAST` – an unexpected format fails loudly instead of silently becoming `NULL`.
  Order item `price` as `DECIMAL(18,8)` (up to 7 decimals delivered), all other amounts `DECIMAL(10,2)`.
- `billing_email` trimmed and in lower case – the mart's customer key (hash of the e-mail) needs one spelling per
  address. Customer = normalized e-mail for all orders, not `customer_id` with a fallback (most orders are guest
  orders; a guest who later opens an account would count twice).
- GA4 `(not set)` kept – GA4's label for "could not be measured", not an empty value.
- Search Console: duplicates merged with `GROUP BY`; `ctr` recalculated from the sums, `position` weighted by
  impressions. No NFC normalization in SQL needed – Data Factory had already normalized the queries, so the pairs are
  identical text. New column `page_path` (domain, query string and trailing slash removed) to match GA4 paths.
- Values are not rounded in staging – rounding is formatting for Power BI.
- `loaded_at` dropped from all views; `slug` kept in categories (category page URLs); `sku` kept although not needed
  for the analysis.

**Problems & solutions**
- All objects "invalid" in a new query window → the window was connected to `master` (`SELECT DB_NAME()`); switched
  with *MS SQL: Change Database* (`USE` does not work in Azure SQL Database). New query windows from the SQL Server
  sidebar (*Azure ECommerce SQL* → *New Query*) start in the right database.
- `LIMIT 20` fails → T-SQL uses `SELECT TOP 20` or `OFFSET … FETCH`.
- GSC URLs end with `/`, GA4 paths do not → `page_path` removes the trailing slash; checked: GSC and GA4 paths now
  match.

**Open / next steps**
- [ ] Mart design (`docs/table_design.md`, section 5): business questions, dimensions, facts
- [ ] Stored procedures to fill the mart, started by Data Factory
- [ ] CSV with purchase prices per `product_id` (margins)
- [ ] Check the Austrian order with `total_tax = 0.00` in WooCommerce (tax settings)

## 2026-10-03 – Search Console via Data Factory

**Done**
- `extract_gsc.py` saves the search performance as JSON to `raw/gsc/search_performance`; new pipeline
  `pl_copy_gsc_to_raw` (one Copy activity, pre-copy script `DELETE FROM raw.gsc_search_performance`,
  timeout 30 minutes) loaded 20,362 rows.
- `report_date` in `raw.gsc_search_performance` changed from `DATE` to `NVARCHAR(10)` (table dropped and recreated).
- Removed the UNIQUE constraint `UQ_gsc_search_performance` (live table and `sql/02_create_raw_tables.sql`).
- Removed the direct SQL load from all extract scripts – they only save JSON to the lake, Data Factory loads raw.
  Deleted `extract_order_items.py` (order items come from the orders file) and the transform step in the
  WooCommerce scripts (they save the unchanged API response, the transform only fed the SQL load).
- Connected Data Factory to GitHub (collaboration branch `main`, root folder `/adf`, publish branch `adf_publish`,
  existing resources imported): 3 pipelines, 2 datasets, 2 linked services, no secrets.
- `docs/pipeline_guide.md`: step-by-step guide from the APIs to the raw tables, including pitfalls.

**Decisions**
- GSC `report_date` stored as text in raw (e.g. `2026-03-15`) – same as GA4, converted in staging.
- **No unique key on the Search Console raw table** – Google delivers some queries twice in different Unicode forms
  (`é` as one character `U+00E9` and as `e` + combining accent `U+0301`); Data Factory normalizes both to the same
  text, so 4 keys collided (`desayuno japonés tradicional`, US, desktop, image search). Both rows are real source data,
  so raw keeps them; staging normalizes the queries and merges the rows (sum clicks/impressions, recalculate CTR,
  position weighted by impressions). Alternatives rejected: normalizing in Python (transformation in the extract
  script), fault tolerance in the Copy activity (rows silently skipped).
- **Transformations as SQL in Azure SQL, started by Data Factory** (instead of Mapping Data Flows) – the database does
  the work at almost no cost, the logic stays readable SQL in `sql/`; Data Flows run on Spark (~€10–15/month, minutes
  of start-up per run) and would exceed the budget. Data Factory orchestrates, Azure SQL transforms.
- **Staging as views, mart as tables** – staging is a thin 1:1 cleaning layer per raw table: no extra load step, always
  current, easy to change while the rules are still evolving, and fast enough at ≤ ~20k rows per table. The mart is
  stored as tables (filled by stored procedures, full refresh, started by Data Factory) because Power BI reads it and
  foreign keys check the model. This is the common pattern in SQL warehouses (e.g. dbt's default). Alternative
  considered: staging as tables with its own Data Factory step (more visible, snapshot per layer) – more SQL and a
  risk of stale data; can be switched later without changing the mart.
- **Technical transformations in staging, business rules in the mart** – staging converts types, `''` → `NULL`, HTML
  unescape, `product_id = 0` → `NULL`, NFC-normalizes GSC queries, URL → path, renames columns; the mart derives
  customers, maps country codes, joins sources and adds keys. Test: would two people interpret it the same way?
- **Data Factory files in `/adf`** – keeps them separate from `data/`, `sql/` and `docs/`. The AzureDataFactory
  OAuth app gets access to all repositories of the GitHub account (cannot be limited to one) – revoke it after grading
  (GitHub → Settings → Applications → Authorized OAuth Apps).

**Problems & solutions**
- `PathNotFound` for `search_performance_2026-10-03 .json` although the pipeline code was clean → the space came from
  the `load_date` value in the *Debuggen* / *Schemas importieren* popups, which keep the last entered value; typed it again
- *Schemas importieren* kept failing with the same space → temporarily set `file_name` to the plain file name,
  imported the schema, then restored the expression (the mapping stores only column names, not the file)
- `Violation of UNIQUE KEY constraint 'UQ_gsc_search_performance'` although the Python load of the same data worked
  → Unicode normalization in Data Factory (see decisions); found by comparing the lake file with different
  normalization rules. Data Factory rolls back the whole copy on an error, so the table was empty afterwards
- Mapping types show `any` for the JSON source → normal without a stored dataset schema; the SQL column types decide

**Open / next steps**
- [x] Staging for Search Console: NFC-normalize `query`, merge duplicates, convert `report_date`
- [x] Remove the direct SQL load from the extract scripts once all pipelines work
- [ ] Trigger only after an Azure Function does the extraction; trigger passes `load_date` (today) to the pipelines
      and starts them only after the extraction has finished
- [x] Connect Data Factory to GitHub (pipelines stored as JSON in the repository)
- [ ] Optional: explicit mapping (*Schemas importieren*) for the 5 GA4 Copy activities (currently mapped by name)

## 2026-10-01 – Orders, order items and GA4 via Data Factory

**Done**
- `extract_orders.py` saves the orders as JSON to the lake; the full pipeline (5 Copy activities) loaded all WooCommerce tables (29 / 55 / 142 / 17 / 29 rows).
- `extract_ga4.py` saves the 5 GA4 reports as JSON to `raw/ga4/<report>`; new pipeline `pl_copy_ga4_to_raw` loaded them (353 / 1,336 / 759 / 4,591 / 456 rows).

**Decisions**
- One orders file feeds both `orders` and `order_items` (collection reference `line_items`) – same API data, no need to store it twice.
- Amounts (orders, order items) and GA4 `report_date` stored as text in raw – converted in staging.
- GA4 JSON uses the raw column names and long texts are cut in Python – no mapping needed, and Data Factory would fail on too-long values.

**Problems & solutions**
- Mapping import created `$['line_items'][0][…]` paths, so only the first item per order was loaded (17 instead of 29) → relative paths `['id']` with `collectionReference` set in the activity JSON.

**Open / next steps**
- [ ] Search Console → lake → Data Factory
- [ ] Trigger only after an Azure Function does the extraction

## 2026-09-30 – Products and product categories via Data Factory

**Done**
- Copy activity `copy_products_json_to_sql` in `pl_copy_woocommerce_to_raw` (runs after categories, on success):
  source `ds_json_lake` (`woocommerce/products`, `products_<load_date>.json`), pre-copy script
  `DELETE FROM raw.woocommerce_products`, mapping `id→product_id`, `$['brands'][0]['name']→brand`.
  Debug run successful: 55 products.
- Copy activity `copy_product_categories_json_to_sql` (runs after products, on success): same products file,
  collection reference `$['categories']`, mapping `$['id']→product_id` (product) and `['id']→category_id` (category).
  Debug run successful: 142 links, 55 products, 23 categories.
- Changed `price`, `regular_price`, `sale_price` in `raw.woocommerce_products` from `DECIMAL(18,2)` to `NVARCHAR(20)`
  (`ALTER TABLE` in the database and `sql/02_create_raw_tables.sql`).
- Checked the 6 categories without products: Leuchten, Tischelampen, Accessoires, Haustierbedarf,
  Vase (under Wohnen & Deko), Grußkarten (under Geschenke).

**Decisions**
- **Prices are stored as text in raw** – WooCommerce delivers prices as text, and an empty `sale_price`/`regular_price`
  is `''`, which cannot be converted to `DECIMAL`. Raw keeps the values as delivered; staging converts them
  (e.g. `TRY_CAST(NULLIF(price, '') AS DECIMAL(18,2))`). Alternative rejected: fault tolerance in the Copy activity,
  because it skips rows and products would be missing.
- **All three prices are kept** – `price` (current), `regular_price` (normal) and `sale_price` (discount) together show
  whether and how much a product is discounted.
- **Product categories as a separate bridge table** – one product has several categories and one category has several
  products (many-to-many); a category column in the products table could only hold one of them.
- **Generic datasets have no stored schema** – `ds_json_lake` is used for different files; the mapping is stored in
  each Copy activity.

**Problems & solutions**
- *Schemas importieren* showed the category fields for the products file → `ds_json_lake` still had the categories
  schema stored; cleared it on the dataset's *Schema* tab
- `PathNotFound` → space at the end of `folder_path` (`woocommerce/products `)
- *Alle veröffentlichen* failed with "Die Zuordnung sink ist leer" → Data Factory validates the whole factory
  before publishing; finish the mapping first, then publish
- `Column 'regular_price' contains an invalid value ''` → prices changed to `NVARCHAR(20)`; the mapping still had the
  old sink type `Decimal` stored, so changed it to `String`/`nvarchar` in the pipeline code (`{}`)
- `brand` was `NULL` for all 55 products → the brand row had been deleted from the mapping together with the other
  brand rows; added it again
- `Column 'product_id' does not allow DBNull.Value` → a new mapping row in the UI saves the input as a field name
  (`$['$[\'id\']']`); corrected the paths in the pipeline code to `$['id']` and `['id']`
- Debug runs wait 1–3 minutes "In Warteschlange" → Data Factory starts its compute and the database wakes up
  from auto-pause; normal

**Open / next steps**
- [ ] `extract_orders.py`: save orders as JSON to the lake; Copy activities for `orders` and `order_items`
      (collection reference on `line_items`)
- [ ] Save GA4/Search Console data as JSON to the lake; one Copy activity per table
- [ ] Remove the direct SQL load (sections 4 and 5) from the extract scripts once the pipelines work
- [ ] Staging: convert prices (`''` → `NULL`, text → number), HTML unescape (e.g. `Wohnen &amp; Deko`)
- [ ] Fix the category name "Tischelampen" in WooCommerce (typo)
- [ ] Data Factory cost rules: turn off Data Flow debug after use, no trigger while building, delete after grading
- [ ] Connect Data Factory to GitHub (pipelines stored as JSON in the repository)
- [ ] Rewrite `docs/table_design.md` (current mart design is based on the GA4 BigQuery export)
- [ ] Design and create the `staging` and `mart` tables (`sql/03_…`, `sql/04_…`)
- [ ] Add `timeout=` to the WooCommerce API requests
- [ ] Later: trigger every 2 weeks, Azure Functions, Key Vault, Azure Monitor, Terraform

## 2026-09-27 – Git, Data Lake and first Data Factory pipeline

**Done**
- Moved the WooCommerce keys and the Google key file path into `.env` (read with `python-dotenv`, ignored by git);
  `.env.example` documents the variables.
- Initialized git and pushed the project to GitHub (`eileenheyer-cyber/portfolio-cloud-ecommerce-analytics`);
  `practice/` stays local only.
- README: project introduction, goals, data sources, technologies, architecture diagram from the concept phase,
  structure updated (Data Factory instead of dbt, Terraform planned).
- Created the Data Lake storage account `stecommercelake26` (ADLS Gen2) with container `raw`; settings verified
  with the Azure CLI. Role *Storage Blob Data Contributor* for me.
- Created Data Factory `adf-ecommerce-analytics-26` (Germany West Central, V2, Git configured later,
  no managed VNet, public endpoint).
- Budget alert `budget-ecommerce-analytics`: €10/month on `rg-ecommerce-analytics`, e-mail at 80 % and 100 %
  actual cost and at 100 % forecasted cost.
- Data Factory managed identity: role *Storage Blob Data Contributor* on the Data Lake; database user
  `FROM EXTERNAL PROVIDER` with `db_datareader`, `db_datawriter`, `db_ddladmin`.
- `extract_categories.py` saves the API response (fields `id,name,slug,parent`) as JSON to
  `raw/woocommerce/categories/categories_YYYY-MM-DD.json` (login via `DefaultAzureCredential`);
  the direct SQL load stays until all pipelines work.
- First Data Factory pipeline `pl_copy_woocommerce_categories_to_raw`:
  - linked services `ls_adls_datalake` and `ls_azure_sql` (managed identity, no keys or passwords)
  - datasets `ds_json_woocommerce_categories` (source) and `ds_sql_raw_woocommerce_categories` (sink)
  - Copy activity `copy_categories_json_to_sql`: pre-copy script `DELETE FROM raw.woocommerce_categories`
    (full refresh), mapping `id→category_id`, `name→name`, `slug→slug`, `parent→parent_id`
  - debug run successful: 29 categories copied (checked via `loaded_at`)
- Made the Data Factory datasets generic: `ds_json_lake` (parameters `folder_path`, `file_name`) and `ds_sql_table`
  (parameters `schema_name`, `table_name`); pipeline parameter `load_date` builds the file name
  `@concat('categories_', pipeline().parameters.load_date, '.json')`. Old table-specific datasets deleted.
  Pipeline renamed to `pl_copy_woocommerce_to_raw` (one pipeline per source, one Copy activity per table).
  Debug run successful (29 categories).
- `extract_products.py` saves the products as JSON to `raw/woocommerce/products/products_YYYY-MM-DD.json`
  (`_fields`: 14 fields incl. the nested lists `categories` and `brands`; 55 products, 142 category links).

**Decisions**
- **Azure Data Factory for the transformations** (`raw` → `staging` → `mart`) instead of dbt – this is a cloud portfolio
  project (IU Cloud Programming), so it should show Azure services and cloud concepts; dbt is not an Azure service.
  This also follows the architecture concept (`docs/architecture.png`).
- **Cost is acceptable because Data Factory is only used short-term** – the expensive part are Data Flows
  (Spark cluster, roughly €10–15/month when run daily); copy activities and orchestration cost about €1–3/month.
- Alternatives considered: dbt Core (free, SQL in git, built-in tests) – rejected because it runs outside Azure
  and would not demonstrate the cloud services of the concept.
- **Separate storage account for the Data Lake** (`stecommercelake26`) – the existing account `rgecommerceanalyticb0b6`
  belongs to the Function App (internal files, no hierarchical namespace) and stays untouched.
- **Data Lake settings:** hierarchical namespace on (ADLS Gen2), Standard performance, LRS redundancy (cheapest),
  access tier Hot, region Germany West Central (same as the database).
- **Anonymous access disabled; access only through Microsoft Entra ID (role-based)** – the lake stores order data
  with customer names, e-mail and billing addresses (personal data under GDPR), and no part of the pipeline needs
  public access: scripts, Data Factory and Power BI sign in with an Azure identity.
- **WooCommerce data is loaded every 2 weeks, not daily** – the shop has few changes (few orders so far; categories
  and products rarely change), so fewer runs are enough and save cost. Only the schedule (trigger) is affected;
  the extract scripts stay the same. The schedule for GA4 and Search Console is decided later
  (Search Console keeps only 16 months of data).
- **Categories are still extracted from their own API endpoint** – the products API lists a product's categories
  without `parent`, so the main/subcategory hierarchy (needed for drill-down in Power BI) only comes from the
  categories endpoint; also 6 of 29 categories have no products and would be missing.
- **Only the needed fields are requested from the API (`_fields`)** – e.g. categories: `id,name,slug,parent`.
  Descriptions, images and SEO data (Yoast) are not needed (file size 346 KB → 3 KB). Raw now means
  "requested fields, unchanged" – data minimization, which matters most later for orders (personal data).
- **Storage account keys disabled, Entra ID as default in the portal** – no shared master keys that give full access
  without a person attached; every access goes through a role assignment (e.g. *Storage Blob Data Contributor*).
- **SQL firewall exception "Allow Azure services and resources to access this server"** – Data Factory runs on
  Azure machines without a fixed IP, so a single IP rule is not possible. The exception only opens the network layer;
  access still requires an Entra ID login (no SQL passwords) and a database user (only me and Data Factory).
  In production a private endpoint with a managed virtual network would be used instead (extra cost, not needed here).
- **Naming convention for Azure resources** (Microsoft Cloud Adoption Framework): `rg-`, `st`, `adf-`, `fn-`, `sql`;
  in Data Factory `ls_` (linked service), `ds_` (dataset), `pl_` (pipeline).
- **Next pipelines use generic datasets with parameters** (one JSON dataset for folder/file, one SQL dataset for
  schema/table) instead of two datasets per table; one Copy activity per table with its own column mapping.
  A ForEach loop over a table list is possible later.

**Problems & solutions**
- WooCommerce requests hung at `sock.connect` → broken IPv6 on the home Wi-Fi; set macOS "Configure IPv6" to Link-local only
- Linked service not shown when creating a dataset → it had never been created/published; in Data Factory every change
  must be saved with *Publish all*
- Data Factory could not reach SQL → enabled the server exception "Allow Azure services and resources to access this server"
  (access still requires an Entra ID user)

**Open / next steps**
- [x] Copy activities for `products` (brand from `$['brands'][0]['name']`, prices text → number) and
      `product_categories` (collection reference on `categories`)
- [ ] Save products, orders and GA4/Search Console data as JSON to the lake; one Copy activity per table
      (`order_items` and `product_categories` come from nested lists via the collection reference)
- [ ] Remove the direct SQL load (sections 4 and 5) from the extract scripts once the pipelines work
- [ ] Data Factory cost rules: turn off Data Flow debug after use, no trigger while building, delete after grading
- [ ] Connect Data Factory to GitHub (pipelines stored as JSON in the repository)
- [ ] Rewrite `docs/table_design.md` (current mart design is based on the GA4 BigQuery export)
- [ ] Design and create the `staging` and `mart` tables (`sql/03_…`, `sql/04_…`)
- [ ] Add `timeout=` to the WooCommerce API requests
- [ ] Later: trigger every 2 weeks, Azure Functions, Key Vault, Azure Monitor, Terraform

## 2026-09-25 – Raw layer for all three data sources

**Done**
- Connected Python to Azure SQL: replaced `pyodbc` with `mssql-python`, which brings its own SQL Server driver.
- Loaded the first WooCommerce tables (customers, categories, products, orders, order items) into `dbo`.
- Connected the **GA4 Data API** and the **Search Console API** with a Google Cloud service account
  (GA4 property `518947113`, Search Console property `https://luandla.de/`).
- Designed a GA4 star schema and a Search Console fact table, then moved them to the planned dbt mart layer.
- Created the layered database structure: schemas `raw`, `staging`, `mart`
  (`sql/00_drop_old_tables.sql`, `sql/01_create_schemas.sql`, `sql/02_create_raw_tables.sql`).
- Created 11 raw tables and rewrote the six load scripts in `data/` for them.
- Loaded all raw tables: orders with items, 55 products, 29 categories, 142 product-category links,
  GA4 reports and Search Console.
- Installed the Azure CLI; the load scripts now log in with `az login` instead of a browser window.
- Created `docs/table_design.md`.

**Decisions**
- **Layers as schemas** (`raw.…`, `staging.…`, `mart.…`) instead of name prefixes – standard in dbt, clearer in the database explorer.
- **Raw stores data as delivered** – cleaning (HTML entities, `product_id = 0`, customer deduplication,
  admin-page filter, country codes) happens in dbt staging, so raw always shows what the source sent.
- **Customers are derived from order billing data** – most orders are guest orders without a customer account.
- **GA4 via Data API** (aggregated daily reports) instead of the BigQuery export – available now with history since January 2026;
  the BigQuery export would only collect data from the day it is enabled.
- **`dim_date` and all `dim_`/`fact_` tables belong to the mart** and will be built with dbt.
- **Load scripts do a full refresh** (delete + insert in one transaction) – safe to rerun at any time.
- **Started the database fresh** instead of migrating the old `dbo` tables – all data can be reloaded from the APIs.
- **All keys stay `BIGINT`** – consistent with the source systems.
- **Database auto-pause set to 15 minutes** (was 60) to save student credit.

**Problems & solutions**
- `ODBC Driver 18 for SQL Server` not found; Homebrew does not support Intel Macs → switched to `mssql-python`.
- `mssql-python` could not find OpenSSL → linked Anaconda's OpenSSL into `/usr/local/opt/openssl/lib`.
- `ModuleNotFoundError: mssql_python` → the script ran in a different Python environment; installed the package in `python_course`.
- Live `customers` table had only 4 columns → added the missing columns; later replaced by the raw design.
- Foreign-key error when loading order items → orders and products must be loaded first (no longer relevant in raw).
- GA4 purchases have no transaction ID or revenue, and no `view_item` events are tracked → GA4 cannot be joined to single orders.
- Search Console load failed (`Unable to cast … float`) → the API mixes whole numbers and decimals; values are now always converted to `float`.
- Azure SQL free offer cannot be applied to an existing paid database → kept the paid database with 15-minute auto-pause.

**Open / next steps**
- [ ] Rewrite `docs/table_design.md` for the raw layer
- [ ] Move WooCommerce API keys into a `.env` file, then `git init` and first commit
- [ ] Add `timeout=` to the WooCommerce API requests
- [ ] Set up dbt: staging models, then mart (`dim_date`, dimensions, facts)
- [ ] Later: Terraform for the Azure resources, Azure Functions for daily loads
