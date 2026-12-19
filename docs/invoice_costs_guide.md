# Invoice Costs Guide – From PDF Invoice to Mart

How DHL invoices and other cost invoices get from a PDF on the Mac into the `mart` tables that Power BI reads.

**Status (2026-12-19):** DHL is live. Operating costs are built and tested, but not live yet.

## Overview

```mermaid
flowchart TD
    PDF[Invoice PDF] --> INBOX[Inbox: new documents]
    INBOX --> AGENT[Accounting agent<br/>reads, names and files it]

    subgraph MAC[On the Mac: the PDFs never leave it]
        INBOX
        AGENT
        AGENT -- DHL: copy of the PDF --> DHLPDF[06_DHL_Shipping]
        AGENT -- every invoice: one entry --> REG[Register_Export.csv]
        REG --> CHECK[You check unclear entries<br/>Prüfen.command]
        MANUAL[manual_costs.csv<br/>costs without invoice]
        RULES[cost_rules.csv<br/>12 months, category]
        DHLPDF --> S1[[dhl_invoices.py]]
        CHECK --> S2[[operating_costs.py]]
        MANUAL --> S2
        RULES --> S2
    end

    subgraph AZURE[In Azure: every night]
        L1[(Data Lake<br/>raw/dhl/dhl_parcels.csv)]
        L2[(Data Lake<br/>raw/costs/operating_costs.csv)]
        L1 -- pl_copy_dhl_to_raw --> R1[raw.dhl_parcels]
        L2 -- pl_copy_costs_to_raw --> R2[raw.operating_costs]
        R1 --> ST1[staging.dhl_parcels]
        R2 --> ST2[staging.operating_costs]
        ST1 -- usp_load_mart --> M1[mart.fact_shipping_monthly]
        ST2 -- usp_load_mart --> M2[mart.fact_operating_costs<br/>mart.dim_cost_category]
    end

    S1 -- upload --> L1
    S2 -- upload --> L2
    M1 --> PBI[Power BI]
    M2 --> PBI
```

**You do:** drop the PDF in the inbox, check unclear entries, start the two scripts.
**Runs by itself:** filing on the Mac, and everything in Azure (night run at 03:00 UTC).

---

## Which cost goes which way?

| Cost | Way into the mart | Mart table |
|---|---|---|
| DHL shipping | DHL invoice → `dhl_invoices.py` | `fact_shipping_monthly` |
| Software, packaging, equipment, other | Invoice → register → `operating_costs.py` | `fact_operating_costs` |
| Costs without an invoice, e.g. bank fees | `manual_costs.csv` → `operating_costs.py` | `fact_operating_costs` |
| Goods for the shop | Purchase price typed into WooCommerce | `fact_order_items.cogs_net` |
| Google Ads | GA4 | `fact_ad_spend_daily` |
| Payment fees | Stored on the WooCommerce order | `fact_orders.payment_fee` |

Every cost has exactly one way, so nothing counts twice. Invoices for goods are filed too, but the script leaves them
out.

---

## Step by step

### 1. File the invoice (you, then the agent)

1. Put the PDF in the **inbox for new documents** (folder on the Mac: `luandla/00_Eingang/Neu`).
2. The accounting agent reads it on the Mac and files it in `01_Finanzen/<year>/<quarter>/Ausgaben/<type>`. The type is
   `Waren`, `DHL`, `Software_Dienstleistungen`, `Verpackung` or `Sonstiges`.
3. It writes one entry per invoice to the register: supplier, number, date, net, VAT, gross, status.
4. A DHL invoice is also copied to `06_DHL_Shipping/<year>/<quarter>`.

### 2. Check unclear entries (you)

Open `Prüfen.command` in the agent's folder. Correct the entries with status `Prüfen` and file them, so the status
becomes `Abgelegt`. Compare the amounts with the PDF, especially for foreign currencies and discounts.

This step matters for operating costs only. The DHL script reads the PDFs itself and does not use the register.

### 3. Start the script (you)

In the project folder, with a valid `az login`:

```bash
scripts/.venv/bin/python scripts/dhl_invoices.py       # after new DHL invoices
scripts/.venv/bin/python scripts/operating_costs.py    # after other new costs
```

With `--no-upload` a script only writes the local CSV, so you can look at it first.

| | `dhl_invoices.py` | `operating_costs.py` |
|---|---|---|
| **Reads** | All DHL PDFs in `06_DHL_Shipping` | Register, `manual_costs.csv`, `cost_rules.csv`, `excluded_costs.csv` – no PDFs |
| **One row =** | One parcel with its surcharges, one flat fee or one late charge | One invoice, or one cost without invoice |
| **Checks** | Lines = invoice total, VAT, number of parcels | Status `Abgelegt`, net + VAT = gross, EUR, date, supplier, no duplicate |
| **If a check fails** | Stops, nothing is uploaded | Leaves the invoice out and prints the reason (unchecked duplicates and *Keine Rechnung* are left out without a message) |
| **Local file** | `data/dhl/dhl_parcels.csv` | `data/costs/operating_costs.csv` |
| **File in the lake** | `raw/dhl/dhl_parcels.csv` | `raw/costs/operating_costs.csv` |

Both scripts read everything again each time and replace the file in the lake. Running them twice does no harm.

### 4. Load into Azure (automatic, every night)

`pl_daily_load` runs these steps. Each one starts only if the step before succeeded.

| Step | DHL | Operating costs |
|---|---|---|
| **Copy** to `raw` (old rows deleted first) | `pl_copy_dhl_to_raw` → `raw.dhl_parcels` | `pl_copy_costs_to_raw` → `raw.operating_costs` |
| **Check** raw | Not empty, fresh, not > 10 % fewer rows; otherwise the mart is not loaded | Left out on purpose: the list may be empty |
| **Clean** (`staging` views) | `staging.dhl_parcels` | `staging.operating_costs` |
| **Load** the mart | `fact_shipping_monthly` | `fact_operating_costs`, `dim_cost_category` |
| **Check** the mart | `parcels_vs_orders`: fewer parcels than shipped orders? | `operating_costs`: staging = mart · `no_operating_costs`: warning if empty · `unmapped_cost_category` |

### 5. What the mart does with the numbers

| | DHL | Operating costs |
|---|---|---|
| **One row =** | One month | One invoice per month it covers |
| **Month** | Drop-off date of the parcel; flat fee: invoice date | Invoice date |
| **Spreading** | None | Yearly subscription: 12 months. Everything else: one month |
| **Extra** | Compared with the shipping paid by customers | Category: Software, Verpackung, Ausstattung, Sonstiges |

**Example (invented numbers):** a yearly subscription of 120.00 EUR net, invoiced on 15.03.2026, gives 12 rows of
10.00 EUR, from March 2026 to February 2027. If it does not divide evenly, the last month takes the difference.

All amounts are net. In Power BI both tables use `dim_date` (`month_key`), so they show up in the same month view.

---

## The three files you fill in

All three are in `data/costs/` (on the Mac only, not in Git).

**`manual_costs.csv`** – costs without an invoice:

```
date;supplier;category;net;vat;spread_months;note
31.01.2026;Bank;other;5,00;0;1;account fee
```

**`cost_rules.csv`** – one line per supplier that needs a special rule:

```
supplier;category;spread_months
Example Software;software;12
```

`category` is `software`, `packaging`, `equipment` or `other`. `spread_months` is 1 to 12. The supplier name must be
written as in the register. Without a rule, the category comes from the folder and the cost counts in one month.

**`excluded_costs.csv`** – invoices that stay in the register but must not count as a cost in the model:

```
document_id;reason
LU-2026-000099;replaced by an upgrade
```

The script lists every excluded invoice with its reason on each run. Delete the line to count the invoice again.

---

## German names in this guide

The bookkeeping folder `luandla` stays in German, because the tax advisor works with it. Code, tables and docs are in
English; labels in Power BI are in German, like the shop.

| Name | English |
|---|---|
| `00_Eingang/Neu` | Inbox / new |
| `00_Eingang/Prüfen` | Inbox / to check |
| `01_Finanzen` | Finance |
| `Ausgaben` / `Einnahmen` | Expenses / income |
| `Waren` | Goods |
| `Software_Dienstleistungen` | Software and services |
| `Verpackung` | Packaging |
| `Ausstattung` | Equipment |
| `Sonstiges` | Other |
| Status `Prüfen` / `Abgelegt` | To check / filed |

---

## What leaves the Mac

| Stays on the Mac | Goes to Azure |
|---|---|
| PDFs, bank details, addresses, tracking numbers, the register, notes in `manual_costs.csv` | DHL: invoice number, drop-off date, product, net, VAT |
| | Other costs: document ID, date, supplier, invoice number, category, net, VAT, months |

---

## If something is missing in Power BI

| What you see | Likely reason | What to do |
|---|---|---|
| No DHL cost for a month | Invoice not there yet, or script not started | File the invoice, run `dhl_invoices.py` |
| A cost invoice is missing | Status still `Prüfen`, or a check failed | Run `operating_costs.py --no-upload` and read the list *NOT loaded* |
| A yearly subscription sits in one month | No rule for the supplier | Add it to `cost_rules.csv`, run the script again |
| A cost is in the wrong category | Filed in the wrong folder, or a rule is needed | Correct it in the agent, or add a rule |
| Goods show up as *Sonstiges* | Supplier unknown to the agent | Add the supplier to the agent's `config.yaml` as `Waren`, correct the entry |
| Everything is uploaded, but nothing new shows | The night run has not run yet, or Power BI is not refreshed | Wait for the night run, then refresh |

---

## More details

- Daily run, failures, manual start: [daily_run_guide.md](daily_run_guide.md)
- All columns: [data_dictionary.md](data_dictionary.md)
- Why it is built this way: [decisions.md](decisions.md) (D131 for operating costs)
