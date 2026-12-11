# Datenwörterbuch – Mart und Datenqualität

🇬🇧 [English version](data_dictionary.md)

Beschreibt jede Tabelle und Spalte im Schema `mart` (Sternschema für Power BI, Stufe 1c: Verkäufe, Kanäle, Web-Traffic, Werbekosten; Versandkosten) und im Schema `dq`
(Ergebnisse der Datenqualitätsprüfungen, [unten](#schema-dq--datenqualität)).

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

## mart.dim_channel

Eine Zeile = ein Marketingkanal. Namen wie die Standard-Kanalgruppen von GA4, damit Bestellungen (WooCommerce) und
Besuche (GA4) pro Kanal verglichen werden können. Feste Liste mit 10 Zeilen, im Ladeprozess angelegt.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| channel_key | INT | Feste Nummer; -1 = Unassigned | 2 | BR-MKT-07 |
| channel | NVARCHAR(50) | Kanalname wie in GA4 (siehe unten) | Organic Search | BR-MKT-07 |
| is_paid | BIT | 1 = bezahlte Werbung | 0 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**Die Kanäle**

| Key | Kanal | Bedeutung | Beispiel | Bestellungen | Besuche |
|---|---|---|---|---|---|
| -1 | Unassigned | **Herkunft unbekannt**: WooCommerce oder GA4 hat nicht gespeichert, woher der Kunde kam (z. B. Cookies abgelehnt). Kein echter Kanal. | – | ✓ | ✓ |
| 1 | Direct | Adresse eingetippt, Lesezeichen oder Link ohne Herkunft | luandla.de eingetippt | ✓ | ✓ |
| 2 | Organic Search | Unbezahltes Ergebnis in einer Suchmaschine | Google-Suche | ✓ | ✓ |
| 3 | Paid Search | Bezahlte Suchanzeige | Google-Ads-Suchkampagne | ✓ | ✓ |
| 4 | Email | Link in einer E-Mail | MailPoet-Newsletter | ✓ | ✓ |
| 5 | Referral | Link auf einer anderen Website (nicht Suche, Social, Anzeige oder E-Mail) | Blogbeitrag, Geschenkeführer, Partnershop | ✓ | ✓ |
| 6 | Organic Social | Unbezahlter Beitrag in einem sozialen Netzwerk | Instagram, Pinterest | – | ✓ |
| 7 | Cross-network | Google-Ads-Kampagne über mehrere Netzwerke (Performance Max) | PMax-Kampagne | – | ✓ |
| 8 | Organic Shopping | Kostenloser Produkteintrag in Google Shopping | Google-Shopping-Tab | – | ✓ |
| 9 | AI Assistant | Link aus einem KI-Chat | ChatGPT, Perplexity | – | ✓ |

**Zuordnung einer Bestellung** (aus der WooCommerce-Bestellherkunft): `typein` → Direct · `organic` → Organic Search ·
utm_medium `cpc`/`ppc` → Paid Search · utm_medium `email` → Email · `referral` → Referral · keine Herkunft oder alles
andere → Unassigned.

**Grenzen**
- **Bestellungen erreichen nur 6 der 10 Kanäle.** Eine Bestellung über Instagram, Google Shopping oder einen KI-Chat
  landet auf Unassigned, während GA4 den Besuch richtig zählt. Bisher betrifft das 0 Verkäufe.
- **Cross-network-Bestellungen** haben keine Kampagnen-ID und landen auf einem anderen Kanal (siehe ROAS unter
  `fact_ad_spend_daily`).
- **Unassigned-Bestellungen** (13 von 40 Verkäufen, Stand 2026-12-11) haben gar keine Herkunft und lassen sich
  nachträglich nicht korrigieren.

---

## mart.dim_campaign

Eine Zeile = eine Google-Ads-Kampagne. Quelle: `staging.ga4_google_ads_daily`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| campaign_key | BIGINT | Kampagnen-ID aus Google Ads; -1 = keine Kampagne | 24548357986 | BR-MKT-04 |
| campaign_name | NVARCHAR(255) | Kampagnenname aus Google Ads | PMax Weihnachten DE 11/2026 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.dim_category

Eine Zeile = eine Produktkategorie. Der zweistufige Kategoriebaum ist flach gemacht (Haupt- und Unterkategorie in
einer Zeile). Nur Produktarten: die Labels Geschenke (mit ihren 7 Unterkategorien), Neuheiten und Uncategorized
werden nicht geladen (BR-CAT-02). 21 Zeilen: 7 Haupt- und 13 Unterkategorien plus -1. Quelle:
`staging.woocommerce_categories`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| category_key | BIGINT | WooCommerce-Kategorie-ID; -1 = ohne Kategorie | 106 | – |
| category_name | NVARCHAR(255) | Name der Kategorie | Tischelampen | – |
| category_level | NVARCHAR(10) | Ebene: `main` = Hauptkategorie, `sub` = Unterkategorie | sub | BR-CAT-01 |
| main_category_key | BIGINT | ID der Hauptkategorie (bei einer Hauptkategorie die eigene ID) | 74 | BR-CAT-01 |
| main_category | NVARCHAR(255) | Name der Hauptkategorie | Leuchten | BR-CAT-01 |
| subcategory | NVARCHAR(255) | Name der Unterkategorie; leer bei einer Hauptkategorie | Tischelampen | BR-CAT-01 |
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
| order_count | INT | Anzahl Verkäufe (abgeschlossene Bestellungen) | 2 | BR-ORD-02 |
| is_repeat_customer | BIT | 1 = mehr als ein Verkauf | 1 | – |
| acquisition_channel | NVARCHAR(50) | Kanal des ersten Verkaufs (Name aus `dim_channel`); leer = noch nie gekauft | Unassigned | BR-MKT-07 |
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
| completed_date_key | INT | Datum „abgeschlossen“ = Versandtag seit 2026-12-08 (vorher von Hand gesetzt, im Schnitt 22 Tage später); leer = nicht abgeschlossen | 20260105 | BR-ORD-02 |
| customer_key | INT | Kunde (Verweis auf `dim_customer`); -1 = unbekannt | 4 | BR-CUS-01 |
| channel_key | INT | Kanal (Verweis auf `dim_channel`); -1 = Unassigned | 2 | BR-MKT-07 |
| campaign_key | BIGINT | Google-Ads-Kampagne (Verweis auf `dim_campaign`): Kampagnen-ID aus `utm_campaign` (seit 2026-12-01), eine frühere Bestellung von Hand zugeordnet; -1 = keine Kampagne | 24548357986 | BR-MKT-04 |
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
| is_vat_corrected | BIT | 1 = in WooCommerce versehentlich ohne MwSt. gebucht; Netto- und MwSt.-Beträge neu berechnet (brutto ÷ 1,19) | 0 | BR-ORD-07 |
| payment_fee | DECIMAL(10,2) | Gebühr des Zahlungsanbieters (PayPal, Stripe, WooPayments) laut Bestellung, ohne MwSt.; bleibt bei Erstattungen; NULL = nicht gespeichert | 2.29 | BR-CST-13 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_order_items

Eine Zeile = eine Produktposition einer Bestellung, **in jedem Status** (`is_sale` wie bei `fact_orders`).
Quelle: `staging.woocommerce_order_items`; Einkaufspreis aus `staging.woocommerce_variations` bzw. `staging.woocommerce_products` (nur Nachschlagen, keine eigene Dimension).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| item_id | BIGINT | WooCommerce-Positions-ID | 728 | – |
| order_id | BIGINT | Bestellung (Verweis auf `fact_orders`) | 990917 | – |
| order_date_key | INT | Bestelldatum (Verweis auf `dim_date`) | 20251218 | BR-ORD-06 |
| customer_key | INT | Kunde (Verweis auf `dim_customer`) | 3 | BR-CUS-01 |
| product_key | BIGINT | Produkt (Verweis auf `dim_product`); -1 = Produkt wurde gelöscht, die Position zählt trotzdem zum Umsatz | 987666 | BR-PRD-04 |
| variation_id | BIGINT | Variante (z. B. Größe); leer = keine Variante | | BR-PRD-03 |
| item_name | NVARCHAR(255) | Produktname zum Zeitpunkt des Kaufs – bleibt erhalten, wenn das Produkt später gelöscht wird | Geschenkset X’mas | BR-PRD-04 |
| is_sale | BIT | 1 = gehört zu einem Verkauf (Status `completed`) | 1 | BR-ORD-02 |
| quantity | INT | Anzahl Stück | 1 | – |
| unit_price_net | DECIMAL(18,8) | Preis pro Stück, netto, nach Rabatt, volle Genauigkeit | 9.07563000 | – |
| revenue_before_discount | DECIMAL(10,2) | Umsatz netto vor Rabatt | 10.08 | – |
| discount_net | DECIMAL(10,2) | Rabatt netto = revenue_before_discount − net_revenue | 1.00 | BR-ORD-03 |
| net_revenue | DECIMAL(10,2) | **Umsatz netto** nach Rabatt | 9.08 | BR-ORD-03 |
| tax | DECIMAL(10,2) | MwSt. der Position | 1.72 | – |
| is_vat_corrected | BIT | wie in `fact_orders` | 0 | BR-ORD-07 |
| cogs_net | DECIMAL(10,2) | Einkaufspreis netto = Einkaufspreis pro Stück (Variante, sonst Produkt, aus WooCommerce) × Menge; leer = kein Einkaufspreis gepflegt oder Produkt gelöscht | 12.50 | BR-CST-01, BR-CST-02, BR-CST-03 |
| gross_margin | DECIMAL(10,2) | Rohertrag netto = net_revenue − cogs_net; leer, wenn der Einkaufspreis fehlt | 8.51 | BR-CST-06 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_web_daily

Eine Zeile = ein Tag pro Kanal (GA4-Besuche). Quelle: `staging.ga4_daily_traffic`, zusammengefasst von
Tag × Kanal × Quelle × Medium × Kampagne auf Tag × Kanal. Für die Conversion-Rate: Bestellungen aus `fact_orders` und
Besuche von hier **getrennt** pro Tag und Kanal summieren, dann teilen – nie die beiden Fakten direkt verbinden.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Tag (Verweis auf `dim_date`) | 20261206 | – |
| channel_key | INT | GA4-Kanalgruppe (Verweis auf `dim_channel`); unbekannter Name → -1 | 7 | BR-MKT-07 |
| sessions | INT | Besuche | 15 | – |
| engaged_sessions | INT | Besuche mit Interaktion (≥ 10 s, ≥ 2 Seiten oder ein Ereignis) | 14 | – |
| total_users | INT | Nutzer an diesem Tag – **nicht über Tage addierbar** (ein Nutzer an zwei Tagen zählt doppelt) | 14 | – |
| new_users | INT | Erstbesucher | 13 | – |
| page_views | INT | Seitenaufrufe | 35 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**Hinweis:** Bestellungen ohne Herkunft landen im Shop auf *Unassigned*, GA4 zählt dieselben Besuche aber oft als
Direct oder Organic Search. Die Conversion-Rate gesamt ist verlässlich, pro Kanal nur ungefähr.

---

## mart.fact_ad_spend_daily

Eine Zeile = ein Tag pro Google-Ads-Kampagne. Quelle: `staging.ga4_google_ads_daily`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Tag (Verweis auf `dim_date`) | 20261206 | – |
| campaign_key | BIGINT | Kampagne (Verweis auf `dim_campaign`) | 24548357986 | – |
| ad_cost | DECIMAL(18,6) | Werbekosten in EUR, alle Nachkommastellen wie geliefert | 5.150000 | BR-MKT-03 |
| ad_clicks | INT | Klicks auf die Anzeige | 23 | – |
| ad_impressions | INT | Wie oft die Anzeige gezeigt wurde | 1015 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**ROAS** = Nettoumsatz der Bestellungen mit dieser `campaign_key` (aus `fact_orders`) ÷ Summe `ad_cost`. Mindestwert:
Bestellungen über *Cross-network* ohne Kampagnen-ID fehlen.

---

## mart.fact_shipping_monthly

Eine Zeile = ein Monat: DHL-Kosten gegenüber dem Versand, den die Kunden bezahlt haben. Quellen: `staging.dhl_parcels`
(DHL-Rechnungen, eine Zeile pro Paket, Pauschale oder Nachbelastung) und `mart.fact_orders`. Es wird nichts geschätzt;
Kosten pro Bestellung gibt es noch nicht (BR-CST-08).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| month_key | INT | Erster Tag des Monats (Verweis auf `dim_date`) | 20261101 | – |
| parcels | INT | DHL-Pakete nach Einlieferungsmonat, Retourenlabels eingeschlossen | 9 | BR-CST-09, BR-CST-12 |
| dhl_cost_net | DECIMAL(10,2) | Alle DHL-Kosten des Monats, netto: Pakete mit Zuschlägen, Monatspauschale, Nachbelastungen; leer = noch keine Rechnung | 61.40 | BR-CST-07, BR-CST-09, BR-CST-10 |
| dhl_vat | DECIMAL(10,2) | MwSt. auf die DHL-Kosten, Summe auf Cent gerundet | 11.67 | BR-CST-15 |
| shipped_orders | INT | Verkäufe (`is_sale = 1`) nach Bestellmonat | 8 | BR-CST-08 |
| shipping_revenue_net | DECIMAL(10,2) | Versand, den die Kunden bezahlt haben, netto (Summe `shipping_charged`) | 34.72 | BR-CST-08 |
| shipping_result | DECIMAL(10,2) | Versandergebnis = shipping_revenue_net − dhl_cost_net; leer = noch keine Rechnung | -26.68 | BR-CST-08 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

Die Summe von `dhl_vat` kann um einen Cent von der MwSt. der Rechnungen abweichen, weil jeder Monat für sich gerundet wird.

---

## Beziehungen (für Power BI)

| Von (viele) | Nach (eins) |
|---|---|
| fact_orders.order_date_key | dim_date.date_key |
| fact_orders.customer_key | dim_customer.customer_key |
| fact_orders.channel_key | dim_channel.channel_key |
| fact_orders.campaign_key | dim_campaign.campaign_key |
| fact_order_items.order_date_key | dim_date.date_key |
| fact_order_items.customer_key | dim_customer.customer_key |
| fact_order_items.product_key | dim_product.product_key |
| dim_product.main_category_key | dim_category.category_key |
| fact_web_daily.date_key | dim_date.date_key |
| fact_web_daily.channel_key | dim_channel.channel_key |
| fact_ad_spend_daily.date_key | dim_date.date_key |
| fact_ad_spend_daily.campaign_key | dim_campaign.campaign_key |
| fact_shipping_monthly.month_key | dim_date.date_key |

---

## Schema dq – Datenqualität

Jede Nacht prüft `dq.usp_run_checks` die Daten zweimal: nach dem Laden der Raw-Tabellen (`stage = raw`, vor dem
Mart-Laden) und nach dem Mart-Laden (`stage = mart`). Schlägt eine Prüfung der Stufe `error` fehl, bricht die
Data-Factory-Pipeline ab; nach `check_raw` wird der Mart dann nicht neu geladen und behält den Stand vom Vortag.
Skript: `sql/06_create_quality_checks.sql`.

### dq.check_results

Eine Zeile = eine Prüfung in einem Lauf (63 pro Nacht: 42 raw, 21 mart).

| Spalte | Typ | Beschreibung | Beispiel |
|---|---|---|---|
| result_id | BIGINT | Laufende Nummer | 1 |
| run_id | NVARCHAR(100) | Data-Factory-Lauf-ID – verbindet das Ergebnis mit dem Lauf in *Überwachen* | 8ef2ace2-… |
| stage | NVARCHAR(10) | `raw` = nach dem Raw-Laden, `mart` = nach dem Mart-Laden | raw |
| check_name | NVARCHAR(100) | Name der Prüfung (siehe unten) | row_count_drop |
| object_name | NVARCHAR(200) | Geprüfte Tabelle, View oder Spalte | raw.woocommerce_orders |
| severity | NVARCHAR(10) | Schwere bei einem Fehlschlag: `error` (Pipeline bricht ab) oder `warning` (nur vermerkt) | error |
| status | NVARCHAR(10) | Ergebnis: `ok`, `warning` oder `error` | ok |
| actual_value | DECIMAL(18,2) | Gemessener Wert | 0.00 |
| threshold | DECIMAL(18,2) | Grenzwert | 10.00 |
| details | NVARCHAR(400) | Erklärung in Worten | % fewer rows than last run (39 -> 40) |
| checked_at | DATETIME2 | Zeitpunkt der Prüfung (UTC) | 2026-12-08 18:52 |

### dq.row_count_history

Eine Zeile = Zeilenzahl einer Raw-Tabelle in einem Lauf. Grundlage für den Vergleich mit dem nächsten Lauf.

| Spalte | Typ | Beschreibung | Beispiel |
|---|---|---|---|
| history_id | BIGINT | Laufende Nummer | 1 |
| run_id | NVARCHAR(100) | Data-Factory-Lauf-ID | 8ef2ace2-… |
| object_name | NVARCHAR(200) | Raw-Tabelle | raw.woocommerce_orders |
| row_count | INT | Anzahl Zeilen | 40 |
| last_loaded_at | DATETIME2 | Neuester `loaded_at` der Tabelle (UTC) | 2026-12-08 18:47 |
| counted_at | DATETIME2 | Zeitpunkt der Zählung (UTC) | 2026-12-08 18:52 |

### Prüfungen

| check_name | Stufe | Prüft | Schwere | Grenzwert |
|---|---|---|---|---|
| empty_table | raw | Raw-Tabelle ist nicht leer | error | ≥ 1 Zeile |
| table_freshness | raw | Raw-Tabelle wurde kürzlich geladen | error | ≤ 30 Stunden |
| row_count_drop | raw | Zeilenzahl ist nicht stark gesunken gegenüber dem letzten Lauf | error | ≤ 10 % weniger |
| source_freshness | raw | Neuester Tag in GA4 bzw. Search Console | warning | GA4 ≤ 3 Tage, GSC ≤ 5 Tage |
| duplicate_keys | raw | Keine doppelten Schlüssel in `staging.gsc_search_performance` (einzige Quelle ohne Primärschlüssel) | error | 0 |
| order_count | mart | Anzahl Bestellungen: Staging = Mart | error | 0 Abweichung |
| order_total | mart | Gezahlter Betrag gesamt: Staging = Mart | error | ≤ 0,01 EUR |
| net_revenue | mart | Summe der Positionen: Staging = Mart (bei MwSt.-korrigierten Positionen: netto + MwSt.) | error | ≤ 0,01 EUR |
| order_balance | mart | Pro Bestellung: Nettoumsatz + Versand + MwSt. = gezahlter Betrag | warning | ≤ 0,05 EUR (MwSt. wird pro Position gerundet) |
| sessions | mart | GA4-Besuche gesamt: Staging = Mart | error | 0 Abweichung |
| ad_cost | mart | Werbekosten gesamt: Staging = Mart | error | ≤ 0,01 EUR |
| paid_order_without_campaign | mart | Paid-Search-Bestellungen ohne bekannte Kampagne (fehlen im ROAS) | warning | 0 |
| unmapped_channel | mart | GA4-Kanalgruppen, die in `dim_channel` fehlen (landen auf Unassigned) | warning | 0 |
| vat_free_order | mart | Bestellungen ohne MwSt., die die Korrekturregel nicht erfasst (neues Land oder echte Steuerbefreiung?) | warning | 0 |
| orphan_keys | mart | Jede Faktenzeile hat ihren Partner (Produkt, Kunde, Kanal, Kampagne, Tag, Bestellung) – der Mart hat keine Fremdschlüssel | error | 0 |
| missing_cost | mart | Verkaufte Positionen (bestehender Produkte) ohne Einkaufspreis – in WooCommerce nachtragen | warning | 0 |
| missing_payment_fee | mart | Bezahlte Bestellungen (abgeschlossen oder erstattet) ohne Zahlungsgebühr – beim Anbieter nachsehen | warning | 0 |
| parcels_vs_orders | mart | Letzter Monat mit DHL-Rechnung: weniger Pakete als Bestellungen (Bestellung fehlt auf der Rechnung?); ältere Monate werden nicht mehr geprüft | warning | 0 |
| unknown_member | mart | Faktenzeilen auf Schlüssel -1: Bestellung ohne E-Mail (warnt); Positionen gelöschter Produkte werden nur gezählt (erwartet, BR-PRD-04) | warning | 0 (Kunde); Produkt: nur gezählt |

Nicht geprüft, weil Primärschlüssel es bereits verhindern: doppelte oder leere Schlüssel in 13 von 15 Raw-Tabellen
und in allen Mart-Tabellen.
