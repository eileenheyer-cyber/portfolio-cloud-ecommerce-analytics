# KPI List

The KPIs from the two LUANDLA BI proposals (*Business Intelligence & KPI Framework Proposal* and *Business
Intelligence & Reporting Proposal*), checked against the current data model. Step 1 of the
[agent platform plan](agent_platform_plan.md#7-order-of-work).

Status: **draft for review** (2026-12-17). The open decisions in section 1 come first: several KPIs depend on them.

**Can the mart calculate it today?**
✅ yes · 🟡 partly or with a different definition (see note) · 🔶 data is in Azure (raw/staging), not in the mart ·
❌ data is not loaded, or does not exist · ⏸ left out for now

**Priority** = the proposal's priority (P1 core, P2 customer and conversion, P3 advanced).

**Facts as of 2026-12-17:** 43 orders since 2025-11-28: 37 `completed`, 2 `cancelled`, 2 `failed`, 2 `refunded`.
GA4 events tracked: `page_view`, `session_start`, `add_to_cart` (since 2026-01-26), `begin_checkout` (since
2026-01-26), `purchase` (since 2026-02-15), forms, scroll, search. **No `view_item`** (product view).

---

## 1. Open decisions

| # | Topic | Proposal | Model today | Options |
|---|---|---|---|---|
| O1 | **Valid order** – ✅ decided 2026-12-17 (D110) | "Unique non-cancelled orders" | Sale = `completed` only (BR-ORD-02) | **Valid order = `completed`, `processing`, `on-hold`, `refunded` or `cancelled`**, status exactly as WooCommerce shows it: the base for cancellation and return rate. Not valid: `failed`, `pending` (not paid, no order) |
| O2 | **Refunds in the period they are recorded** – ✅ decided 2026-12-17 (D113) | Revenue less refunds, by refund date | Fully refunded orders are excluded by status, on the **order** date; partial refunds are not extracted | Extract WooCommerce refunds (amount + date) into a refunds fact. Needed for Net Sales Revenue, Refund Amount, Refund Rate |
| O3 | **Funnel by distinct sessions** – ✅ decided 2026-12-17 (D111) | Sessions with each funnel step | GA4 is extracted as event counts | New GA4 report G1: sessions per funnel event (tested: works). **Purchases from WooCommerce**, not GA4 |
| O4 | **Product views** – ✅ decided 2026-12-17 (D112) | Product detail view events | `view_item` is not tracked (BR-WEB-05) | **Left out for now**: no product views, no product conversion; add-to-cart rate uses all sessions |
| O5 | **Total users** – ✅ covered by G6 (D111) | Unique users per period | Not in the mart: users cannot be added up across days (D68) | Extract users per reporting period (month, week) directly from GA4; show only for those periods – **tested: works** |
| O6 | **Delivery rate, delivery time** – ✅ left out 2026-12-17 (D114) | Delivered orders, time to delivery | DHL invoices have no delivery data; tracking numbers are not stored (BR-PRV-01) | a) drop; b) DHL tracking API (needs tracking numbers → privacy decision) |
| O7 | **Returns** – ✅ decided 2026-12-17: return = refund (BR-ORD-09) | Returned orders / units | WooCommerce has no return records; return labels are only a cost (BR-CST-12) | a) return = refund (with O2); b) manual returns log; c) drop |
| O8 | **Qualified visit** – ✅ dropped 2026-12-17 (D115): engagement rate covers it | Qualified sessions / sessions | Not defined | Define (e.g. engaged session with a product page, or ≥ 2 pages) |
| O9 | **Platform** – ✅ dashboards and agents = Streamlit (D137, 2026-12-25) | PostgreSQL, Power BI, Notion, Meta Ads, accounting | Azure SQL, Streamlit (D137), docs in the repo, Google Ads only | Proposal wording or architecture to be aligned |
| O10 | **Revenue base** – ✅ decided 2026-12-17 (BR-ORD-02, D117) | Revenue less refunds; cancelled orders excluded | Revenue = `completed` only (BR-ORD-02); refunds not extracted (BR-ORD-05) | Which statuses carry revenue now that refunds are deducted separately (D113)? Proposal: `completed`, `processing`, `on-hold`, `refunded` (not `cancelled`), refunds deducted on their date. Changes BR-ORD-02 and BR-ORD-05 |

---

## 2. Financial and sales performance

| ID | KPI | Definition (proposal) | Formula / source | Prio | Today |
|---|---|---|---|---|---|
| K01 | Net sales revenue | Net of VAT and discounts, less refunds in the period recorded | `SUM(net_revenue)` of `completed`, `processing`, `on-hold`, `refunded` orders − sales returns (`fact_refunds.net_refund`, product and other rows) by refund date (BR-ORD-02, BR-ORD-05) | P1 | ✅ since 2026-12-17 |
| K02 | Valid orders | Unique orders incl. cancelled (D110) | `COUNT(order_id)` with `is_valid_order = 1` | P1 | ✅ since 2026-12-17 |
| K03 | Average order value | K01 / K02 | `fact_orders` | P1 | ✅ |
| K04 | Units sold | Quantity sold | `SUM(quantity)`, `fact_order_items` | P1 | ✅ |
| K05 | Revenue growth | K01 vs. previous period | `dim_date` | P1 | ✅ history from 11.2025 |
| K06 | Order growth | K02 vs. previous period | `dim_date` | P1 | ✅ |
| K07 | Gross margin | Net sales − net COGS | (gross sales − sales returns) − (COGS − cost of returned goods): `fact_order_items` − `fact_refunds` (BR-CST-16) | P1 | ✅ |
| K08 | Gross margin % | K07 / revenue | revenue of lines **with** a cost (BR-CST-02) | P1 | ✅ |
| K09 | Contribution margin | Revenue − product cost − direct variable costs | K07 − payment fees − shipping − ad cost | P3 | 🟡 per **month** only: shipping cost exists per month |

## 3. Customer analytics

| ID | KPI | Definition (proposal) | Formula / source | Prio | Today |
|---|---|---|---|---|---|
| K10 | Total customers | Unique purchasing customers | `COUNT(DISTINCT customer_key)` of valid orders | P1 | ✅ |
| K11 | New customers | First recorded purchase | `customer_order_number = 1` | P1 | ✅ |
| K12 | Returning customers | Customers with earlier purchases | `customer_order_number > 1` | P2 | ✅ |
| K13 | Repeat purchase rate | ≥ 2 purchases / purchasing customers | `fact_orders` | P2 | ✅ |
| K14 | Purchase frequency | Orders / purchasing customers | `fact_orders` | P2 | ✅ |
| K15 | Average customer revenue | K01 / K10 | `fact_orders` | P2 | ✅ |
| K16 | Customer lifetime value | Historical or estimated cumulative value | historical: revenue per customer since the first order | P3 | ✅ historical · ❌ estimated (too few customers for a model) |
| K17 | Customer retention (cohorts) | Returning customers of a cohort / cohort | first-order month (`first_purchase_date`) | P2 | ✅ |
| K18 | Segmentation, lifecycle, revenue distribution | – | rules on recency, frequency, revenue (RFM) | P3 | ✅ data available · rules to be defined |

## 4. Marketing and website performance

| ID | KPI | Definition (proposal) | Formula / source | Prio | Today |
|---|---|---|---|---|---|
| K19 | Search impressions | Search result appearances | `SUM(impressions)`, `fact_search_daily` | P1 | ✅ |
| K20 | Search clicks | Clicks from Google search | `SUM(clicks)`, `fact_search_daily` | P1 | ✅ |
| K21 | Search CTR | Clicks / impressions | `SUM(clicks)` ÷ `SUM(impressions)`, `fact_search_daily` | P1 | ✅ |
| K22 | Average search position | Average ranking position | `SUM(weighted_position)` ÷ `SUM(impressions)`, `fact_search_daily` (D60, D130) | P1 | ✅ |
| K23 | Sessions | Website sessions | `fact_web_daily` | P1 | ✅ |
| K24 | Total users | Unique users | GA4 per period | P2 | 🟡 not additive (O5) |
| K25 | New users | First-time users | `fact_web_daily` | P2 | ✅ |
| K26 | Engaged sessions, engagement rate | Engaged / sessions | `fact_web_daily` | P2 | ✅ |
| K27 | Qualified visit rate | Qualified sessions / sessions | – | – | ⏸ dropped (D115): engagement rate K26 covers it |
| K28 | Traffic by channel | – | `fact_web_daily` × `dim_channel` | P1 | ✅ |
| K29 | Top landing pages (sessions, engagement) | – | `fact_landing_page_daily` (D132) | P2 | ✅ table live (not shown in the app yet) |
| K30 | Device and country analysis | – | GA4 `audience` | P2 | 🔶 staging |
| K31 | Weekly user activity cohort | Activity of users by first-visit week | GA4 cohort report | P3 | ❌ daily totals cannot rebuild user cohorts; needs a GA4 cohort extract |

## 5. Conversion and customer journey

| ID | KPI | Definition (proposal) | Formula / source | Prio | Today |
|---|---|---|---|---|---|
| K32 | Purchase conversion rate | Purchasing sessions / relevant sessions | WooCommerce valid orders ÷ GA4 sessions, per day and channel (D111) | P2 | ✅ |
| K33 | Product views | Product detail view events | – | – | ⏸ left out for now (D112) |
| K34 | Add-to-cart rate | Sessions with add-to-cart / sessions (product views left out, D112) | GA4 G1 | P2 | ✅ `fact_funnel_daily` (D133) |
| K35 | Checkout-start rate | Sessions with checkout / sessions with add-to-cart | GA4 G1 | P2 | ✅ `fact_funnel_daily` (D133) |
| K36 | Checkout completion rate | Orders / checkout sessions | WooCommerce valid orders ÷ GA4 checkout sessions | P2 | ✅ `fact_funnel_daily` (D133) · mixes sources (see section 10) |
| K37 | Cart abandonment rate | 1 − orders / add-to-cart sessions | WooCommerce valid orders, GA4 G1 | P2 | ✅ `fact_funnel_daily` (D133) · mixes sources |
| K38 | Landing-page conversion | Orders / sessions per landing page | orders per landing page from WooCommerce `session_entry` ÷ GA4 sessions per landing page | P2 | ✅ `fact_landing_page_daily` live (D132); only a hint: few sales, GA4 counts consenting visitors only |
| K39 | Device conversion | Orders / sessions per device | `fact_orders.device_type` (WooCommerce) ÷ GA4 sessions per device | P2 | 🔶 sessions per device in staging |
| K40 | Product conversion rate | Purchasing sessions / product-view sessions | – | – | ⏸ left out for now (D112) |

## 6. Product and category performance

| ID | KPI | Definition (proposal) | Formula / source | Prio | Today |
|---|---|---|---|---|---|
| K41 | Product revenue | Net product sales | `fact_order_items` | P1 | ✅ |
| K42 | Units sold per product | Quantity | `fact_order_items` | P1 | ✅ |
| K43 | Product gross margin, % | Revenue − product cost | `gross_margin` | P1 | ✅ |
| K44 | Average selling price | Product revenue / units | `fact_order_items` | P1 | ✅ |
| K45 | Category revenue contribution | Category revenue / total | `dim_product.main_category` | P1 | ✅ |
| K46 | ABC, Pareto, performance matrix | – | ranks of K41 and K43 | P3 | ✅ |
| K47 | Product sales trend | – | K41 over time | P1 | ✅ |
| K48 | Product return rate | Returned units / sold units | refunded quantities ÷ units sold of shipped orders (BR-ORD-09) | P3 | ✅ `fact_refunds.quantity` (`is_return = 1`) ÷ `fact_order_items.quantity` (`is_shipped = 1`) |

## 7. Returns and operations

| ID | KPI | Definition (proposal) | Formula / source | Prio | Today |
|---|---|---|---|---|---|
| K49 | Cancellation rate | Cancelled / all orders | `fact_orders.status` | P1 | ✅ |
| K50 | Refund amount | Sales returns recorded in the period | `SUM(net_refund)` of `fact_refunds` by refund date | P1 | ✅ |
| K51 | Refund rate | Sales returns / gross sales | K50 ÷ gross sales of the same period | P1 | ✅ |
| K52 | Return rate | Returned orders / shipped orders (delivery not tracked) | orders with a refund ÷ `completed` + `refunded` orders (BR-ORD-09) | P3 | ✅ `COUNT(DISTINCT order_id)` with `is_return = 1` ÷ orders with `is_shipped = 1` |
| K53 | Shipping cost | Total shipping expenses | `fact_shipping_monthly.dhl_cost_net` | P3 | ✅ per month |
| K54 | Shipping cost per order | Shipping expenses / shipped orders | `dhl_cost_net` ÷ `shipped_orders` | P3 | ✅ monthly average (exact per order impossible: parcels cannot be matched) |
| K55 | Shipping profitability | Who pays the shipping | `customer_paid_shipping_net`, `shop_paid_shipping_net` | P3 | ✅ per month |
| K56 | Shipping cost by destination | – | – | P3 | ❌ parcels have no destination; not matchable to orders |
| K57 | Delivery rate, delivery time | – | – | – | ⏸ left out (D114) |
| K58 | Order status development | – | `fact_orders.status` over time | P1 | ✅ |
| K59 | Operating costs | Software, packaging, equipment, other | `SUM(net_cost)`, `fact_operating_costs` per month (D131) | P2 | ✅ table live (measure in Power BI open) |
| K60 | Operating profit | Gross margin − shipping paid by the shop − ad cost − payment fees − operating costs | K07 − `shop_paid_shipping_net` − `ad_cost` − `payment_fee` − K59, per month | P2 | 🔶 all inputs live, measure open |
| K61 | Stock value | Money tied up in stock, at cost | `SUM(stock_quantity × unit_cost)` of one day, `fact_stock_daily` (D141) | P2 | ✅ |
| K62 | Months of stock | How long the stock lasts | K61 ÷ net COGS per month of the last 90 days | P2 | ✅ |
| K63 | Slow stock | Stock value of products without a sale in 90 days | K61 of these products, new deliveries left out | P2 | ✅ |

---

## 8. Executive scorecard (12 KPIs)

| # | KPI | ID | Today |
|---|---|---|---|
| 1 | Net sales revenue | K01 | ✅ |
| 2 | Valid orders | K02 | ✅ |
| 3 | Average order value | K03 | ✅ |
| 4 | Gross margin % | K08 | ✅ |
| 5 | New customers | K11 | ✅ |
| 6 | Returning customers | K12 | ✅ |
| 7 | Sessions | K23 | ✅ |
| 8 | Search impressions | K19 | ✅ |
| 9 | Search CTR | K21 | ✅ |
| 10 | Purchase conversion rate | K32 | ✅ WooCommerce orders ÷ GA4 sessions |
| 11 | Repeat purchase rate | K13 | ✅ |
| 12 | Refund rate | K51 | ✅ |

**All 12 work today** (since 2026-12-17: net sales, valid orders and refund rate with the refunds fact; since
2026-12-19: search impressions and CTR with `fact_search_daily`).

---

## 9. What the model needs

| Change | KPIs | Effort | Depends on |
|---|---|---|---|
| **A. Move staging data into the mart** (no new extract): Search Console fact, landing page fact (GA4 sessions + WooCommerce orders by landing page), device × country fact | K19–K22, K29, K30, K38, K39 | low | – |
| ~~**A2. Valid-order flag** in `fact_orders`~~ ✅ done 2026-12-17 (`is_valid_order`, `is_shipped`) | K02, K49, K52 | low | D110 |
| ~~**B. Refunds fact** from the WooCommerce refunds API~~ ✅ done 2026-12-17 (`mart.fact_refunds`, D118) | K01, K48, K50–K52 | medium | D113, BR-ORD-09 |
| **C. Two new GA4 reports:** ~~G1 funnel sessions~~ ✅ done 2026-12-25 (`fact_funnel_daily`, D133), G6 users per period | K24, K34–K37 | medium | – |
| **E. GA4 cohort extract** | K31 | medium | – |
| **Not possible with current sources** | K56, exact K54 | – | – |

---

## 10. GA4 extract plan

**Rule (D111):** GA4 is used for **marketing and customer behaviour** – visits, users, engagement, channels, landing
pages, devices, the steps before the purchase. **Orders, purchases and revenue always come from WooCommerce.** Product
views are left out for now (D112).

| # | Report | Dimensions | Metrics | New / change | For |
|---|---|---|---|---|---|
| G1 | **Funnel sessions** | date, eventName (`session_start`, `add_to_cart`, `begin_checkout`) | sessions, eventCount | ✅ done 2026-12-25, also per channel (D133) | K34–K37 |
| G6 | **Users per period** | yearMonth; isoYearIsoWeek | totalUsers, activeUsers | new | K24 |
| G7 | Cohorts | cohort spec (first visit week) | activeUsers | later (P3), not tested | K31 |

**Nothing is removed:** all six existing GA4 reports stay exactly as they are, including the `purchase` event counts; GA4
data is only added when a KPI needs it (D111). GA4 purchases are kept for comparison, but KPIs count orders from
WooCommerce.

**Tested read-only on 2026-12-17 (last 90 days):** sessions per event work (699 sessions → 54 with `add_to_cart` →
33 with `begin_checkout`); users per month work. GA4 events carry no product items, and `purchaseRevenue` is 0.

**Mixed rates (K36, K37):** GA4 sees only visitors who accept cookies, WooCommerce sees every order. A rate with
WooCommerce orders over GA4 sessions is therefore too high (last 90 days: 16 sessions with a GA4 purchase). Use these
rates for trends over time, not as exact values.

**Landing-page conversion (K38) needs no GA4 change:** the landing page of each order is already extracted from
WooCommerce (`_wc_order_attribution_session_entry`); the mart turns it into a path like GA4's `landingPage`.

---

## Also available, not in the proposals

Kept from the first draft; the proposals place advertising in priority 3 because the ad budget is small.

| KPI | Source | Today |
|---|---|---|
| ROAS per campaign (paid orders, BR-MKT-08) | `fact_orders`, `fact_ad_spend_daily` | ✅ |
| Ad cost, clicks, CTR, CPC, cost per order | `fact_ad_spend_daily` | ✅ |
| Customer acquisition cost | ad cost ÷ new customers from paid channels | ✅ |
| Discount rate | `fact_orders.discount_net` | ✅ |
| Payment fees | `fact_orders.payment_fee` | ✅ |
| Newsletter revenue | `fact_orders.email_campaign` | ✅ |
| Email funnel per newsletter: click rate (clicked ÷ tracked), visits, orders, net revenue per recipient | `fact_email_campaigns` (D134) | ✅ table (MailPoet totals loaded daily; measures in Power BI open) |
