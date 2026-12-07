# Datenwörterbuch – Mart

🇬🇧 [English version](data_dictionary.md)

Beschreibt jede Tabelle und Spalte im Schema `mart` (Sternschema für Power BI, Stufe 1a: Verkäufe).

- **Befüllung:** alle Tabellen werden jede Nacht von `mart.usp_load_mart` komplett neu geladen (Full Refresh) –
  Quelle sind die Staging-Views.
- **Schlüssel -1:** „unbekannt“ (z. B. gelöschtes Produkt, Bestellung ohne E-Mail). So findet jede Faktenzeile
  einen Partner in der Dimension.
- **Beträge:** in EUR. „Netto“ = ohne Mehrwertsteuer.
- **Regel:** verweist auf die Geschäftsregel (`BR-…`), aus der die Spalte folgt.
- **Keine personenbezogenen Daten:** keine E-Mail-Adressen, Namen oder Adressen im Mart.

---

## mart.dim_date

Eine Zeile = ein Kalendertag, vom 01.01.2025 bis zum Ende des nächsten Jahres.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Datum als Zahl JJJJMMTT – Schlüssel für alle Datumsfelder der Fakten | 20251218 | – |
| date | DATE | Datum | 2025-12-18 | – |
| year | SMALLINT | Jahr | 2025 | – |
| quarter | TINYINT | Quartal (1–4) | 4 | – |
| month | TINYINT | Monat (1–12) | 12 | – |
| month_name | NVARCHAR(20) | Monatsname, deutsch | Dezember | – |
| year_month | CHAR(7) | Jahr und Monat (sortiert richtig als Text) | 2025-12 | – |
| iso_week | TINYINT | Kalenderwoche nach ISO 8601 | 51 | – |
| day_of_week | TINYINT | Wochentag, 1 = Montag … 7 = Sonntag | 4 | – |
| day_name | NVARCHAR(20) | Wochentag, deutsch | Donnerstag | – |
| is_weekend | BIT | 1 = Samstag oder Sonntag | 0 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | 2026-12-07 20:30 | – |

---

## mart.dim_category

Eine Zeile = eine Produktkategorie. Der zweistufige Kategoriebaum ist flach gemacht (Haupt- und Unterkategorie in
einer Zeile). Quelle: `staging.woocommerce_categories`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| category_key | BIGINT | WooCommerce-Kategorie-ID; -1 = ohne Kategorie | 106 | – |
| category_name | NVARCHAR(255) | Name der Kategorie | Tischelampen | – |
| category_level | NVARCHAR(10) | Ebene: `main` = Hauptkategorie, `sub` = Unterkategorie | sub | BR-CAT-01 |
| main_category_key | BIGINT | ID der Hauptkategorie (bei einer Hauptkategorie die eigene ID) | 74 | BR-CAT-01 |
| main_category | NVARCHAR(255) | Name der Hauptkategorie | Leuchten | BR-CAT-01 |
| subcategory | NVARCHAR(255) | Name der Unterkategorie; leer bei einer Hauptkategorie | Tischelampen | BR-CAT-01 |
| is_label | BIT | 1 = Label (Geschenke, Neuheiten, Uncategorized), 0 = Produktart. Labels werden bei der Wahl der Hauptkategorie eines Produkts übersprungen. | 0 | BR-CAT-02 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.dim_product

Eine Zeile = ein WooCommerce-Produkt, auch Entwürfe. Quelle: `staging.woocommerce_products`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| product_key | BIGINT | WooCommerce-Produkt-ID; -1 = gelöschtes Produkt | 987658 | BR-PRD-01, BR-PRD-04 |
| product_name | NVARCHAR(255) | Produktname | Duftwachs 10 Su – Bergamotte und Mandarine | – |
| slug | NVARCHAR(255) | Teil der Produkt-URL; verbindet mit GA4 und Search Console | lufterfrischer-su-eleven-people | – |
| product_type | NVARCHAR(50) | `simple` = einfaches Produkt, `variable` = Produkt mit Varianten (z. B. Größen) | simple | – |
| status | NVARCHAR(50) | WooCommerce-Status: `publish`, `draft`, … | publish | – |
| is_published | BIT | 1 = im Shop sichtbar, 0 = Entwurf oder unbekannt | 1 | BR-PRD-02 |
| sku | NVARCHAR(100) | Artikelnummer; nicht bei jedem Produkt vorhanden | EP-WB-10 | BR-PRD-01 |
| brand | NVARCHAR(100) | Marke | | – |
| main_category_key | BIGINT | ID der Hauptkategorie (Verweis auf `dim_category.category_key`); -1 = ohne Kategorie | 156 | BR-CAT-03 |
| main_category | NVARCHAR(255) | Hauptkategorie: die mit den meisten Zuordnungen, Labels übersprungen, bei Gleichstand die kleinste ID | Raumdüfte | BR-CAT-03 |
| price | DECIMAL(10,2) | Aktueller Preis, brutto; bei variablen Produkten der „ab“-Preis | 12.00 | BR-PRD-03 |
| regular_price | DECIMAL(10,2) | Normalpreis, brutto; leer bei variablen Produkten | 12.00 | BR-PRD-03 |
| sale_price | DECIMAL(10,2) | Angebotspreis, brutto; leer = kein Angebot | | BR-PRD-03 |
| stock_quantity | INT | Lagerbestand; leer bei variablen Produkten | 1 | – |
| date_created | DATETIME2 | Anlagedatum des Produkts (Shop-Zeit) | | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.dim_customer

Eine Zeile = ein Kunde. Ein Kunde ist eine Rechnungs-E-Mail-Adresse; die E-Mail selbst steht nicht im Mart.
Quelle: `staging.woocommerce_orders`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| customer_key | INT | Kundennummer als Zahl, vergeben nach der ersten Bestellung (1 = ältester Kunde); -1 = unbekannt. Für Verknüpfungen. | 4 | BR-CUS-01, BR-CUS-02 |
| customer_number | NVARCHAR(10) | Kundennummer zur Anzeige; „unbekannt“ bei -1 | K00004 | BR-CUS-02 |
| has_account | BIT | 1 = hat ein Kundenkonto im Shop, 0 = nur Gastbestellungen | 0 | BR-CUS-03 |
| country | CHAR(2) | Rechnungsland der letzten Bestellung (ISO-Code) | DE | BR-PRV-01 |
| first_order_date_key | INT | Datum des ersten Verkaufs (abgeschlossene Bestellung); leer = noch nie gekauft | 20251219 | BR-ORD-02 |
| last_order_date_key | INT | Datum des letzten Verkaufs; leer = noch nie gekauft | 20261104 | BR-ORD-02 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_orders

Eine Zeile = eine Bestellung, **in jedem Status**. Nur Zeilen mit `is_sale = 1` sind Verkäufe – Kennzahlen für
Umsatz und Bestellungen müssen danach filtern. Quellen: `staging.woocommerce_orders`, `staging.woocommerce_order_meta`;
die Beträge der Positionen kommen aus `mart.fact_order_items`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| order_id | BIGINT | WooCommerce-Bestellnummer | 990926 | – |
| order_date_key | INT | Bestelldatum = wann die Bestellung aufgegeben wurde (Verweis auf `dim_date`) | 20251219 | BR-ORD-06 |
| customer_key | INT | Kunde (Verweis auf `dim_customer`); -1 = unbekannt | 4 | BR-CUS-01 |
| status | NVARCHAR(50) | WooCommerce-Status: `completed`, `processing`, `refunded`, … | completed | – |
| is_sale | BIT | 1 = Verkauf (nur Status `completed`) | 1 | BR-ORD-02 |
| customer_order_number | INT | Wievielter Kauf des Kunden (1 = Erstkauf); leer, wenn kein Verkauf | 1 | – |
| source_type | NVARCHAR(50) | Herkunft des Besuchs: `typein` (direkt), `organic`, `utm`, `referral`, …; leer = keine Zuordnung (z. B. Cookies abgelehnt) | utm | – |
| utm_source | NVARCHAR(255) | UTM-Quelle | mailpoet | – |
| utm_medium | NVARCHAR(255) | UTM-Medium | email | – |
| utm_campaign | NVARCHAR(255) | UTM-Kampagne | | – |
| device_type | NVARCHAR(50) | Gerät: Desktop, Mobile, Tablet | Mobile | – |
| payment_method | NVARCHAR(100) | Zahlungsart (WooCommerce-Kürzel, z. B. `ppcp` = PayPal) | ppcp | – |
| item_count | INT | Anzahl Positionen (Zeilen) der Bestellung | 2 | – |
| quantity | INT | Anzahl Artikel (Stück) | 3 | – |
| net_revenue | DECIMAL(10,2) | **Umsatz netto**: ohne MwSt., ohne Versand, nach Rabatt (Summe der Positionen) | 53.78 | BR-ORD-03 |
| discount_net | DECIMAL(10,2) | Rabatt netto (Summe der Positionen) | 0.00 | BR-ORD-03 |
| shipping_charged | DECIMAL(10,2) | Versand, den der Kunde bezahlt hat, netto – **nicht** die DHL-Kosten | 4.96 | BR-ORD-03 |
| tax_total | DECIMAL(10,2) | MwSt. der Bestellung (Waren und Versand) | 11.16 | – |
| order_total | DECIMAL(10,2) | Gezahlter Betrag, brutto = net_revenue + shipping_charged + tax_total | 69.90 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_order_items

Eine Zeile = eine Produktposition einer Bestellung, **in jedem Status** (`is_sale` wie bei `fact_orders`).
Quelle: `staging.woocommerce_order_items`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| item_id | BIGINT | WooCommerce-Positions-ID | 728 | – |
| order_id | BIGINT | Bestellung (Verweis auf `fact_orders`) | 990917 | – |
| order_date_key | INT | Bestelldatum (Verweis auf `dim_date`) | 20251218 | BR-ORD-06 |
| customer_key | INT | Kunde (Verweis auf `dim_customer`) | 3 | BR-CUS-01 |
| product_key | BIGINT | Produkt (Verweis auf `dim_product`); -1 = Produkt wurde gelöscht, die Position zählt trotzdem zum Umsatz | 987666 | BR-PRD-04 |
| variation_id | BIGINT | Variante (z. B. Größe); leer = keine Variante | | BR-PRD-03 |
| is_sale | BIT | 1 = gehört zu einem Verkauf (Status `completed`) | 1 | BR-ORD-02 |
| quantity | INT | Anzahl Stück | 1 | – |
| unit_price_net | DECIMAL(18,8) | Preis pro Stück, netto, nach Rabatt, volle Genauigkeit | 9.07563000 | – |
| revenue_before_discount | DECIMAL(10,2) | Umsatz netto vor Rabatt | 10.08 | – |
| discount_net | DECIMAL(10,2) | Rabatt netto = revenue_before_discount − net_revenue | 1.00 | BR-ORD-03 |
| net_revenue | DECIMAL(10,2) | **Umsatz netto** nach Rabatt | 9.08 | BR-ORD-03 |
| tax | DECIMAL(10,2) | MwSt. der Position | 1.72 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## Beziehungen (für Power BI)

| Von (viele) | Nach (eins) |
|---|---|
| fact_orders.order_date_key | dim_date.date_key |
| fact_orders.customer_key | dim_customer.customer_key |
| fact_order_items.order_date_key | dim_date.date_key |
| fact_order_items.customer_key | dim_customer.customer_key |
| fact_order_items.product_key | dim_product.product_key |
| dim_product.main_category_key | dim_category.category_key |
