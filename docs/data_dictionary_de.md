# Datenwörterbuch – Raw, Mart und Datenqualität

🇬🇧 [English version](data_dictionary.md)

Beschreibt jede Tabelle und Spalte im Schema `mart` (Sternschema für Power BI, Stufe 1c: Verkäufe, Erstattungen, Kanäle, Web-Traffic, Werbekosten; Versandkosten) und im Schema `dq`
(Ergebnisse der Datenqualitätsprüfungen, [unten](#schema-dq--datenqualität)). Vorab eine kurze Übersicht der Raw-Tabellen
([Quellenübersicht](#raw-schicht--quellenübersicht)).

- **Befüllung:** alle Tabellen werden einmal pro Woche (sonntags, D145) von `mart.usp_load_mart` komplett neu geladen (Full Refresh) –
  Quelle sind die Staging-Views.
- **Schlüssel -1:** „unbekannt“ (z. B. gelöschtes Produkt, Bestellung ohne E-Mail). So findet jede Faktenzeile
  einen Partner in der Dimension.
- **Beträge:** in EUR. „Netto“ = ohne Mehrwertsteuer. Beträge und Bestellnummern in den Beispielen sind erfunden.
- **Regel:** verweist auf die Geschäftsregel (`BR-…`), aus der die Spalte folgt.
- **Namen und Werte:** Spaltennamen klein und mit Unterstrich auf Englisch (`net_revenue`). Kürzel bleiben wie von der
  Quelle geliefert (`completed`, `organic`); Bezeichnungen für Leser werden normal geschrieben (PayPal, Organic Search);
  Namen aus dem Shop (Produkte, Marken, Kategorien) werden nie verändert.
- **Sprache der Bezeichnungen:** Deutsch, wie der Shop – Produkt- und Kategorienamen, Monats- und Tagesnamen, die
  Unbekannt-Zeilen (`Ohne Kategorie`, `Gelöschtes Produkt`, `Keine Kampagne`) und die Zahlungsart `Karte`. Ausnahme:
  GA4-Kanalnamen bleiben Englisch (Organic Search, Unassigned), der Branchenstandard, den auch GA4 selbst zeigt.
  Markennamen (PayPal, Klarna, Apple Pay) werden nicht übersetzt.
- **Keine personenbezogenen Daten:** keine E-Mail-Adressen, Namen oder Adressen im Mart.

---

## Raw-Schicht – Quellenübersicht

Die Raw-Tabellen enthalten die Daten so, wie die Quellen sie liefern (Spalten kommentiert in
`sql/02_create_raw_tables.sql`). Bei jedem Lauf wird jede Tabelle geleert und aus der neuesten Datei neu geladen (Full
Refresh); die Staging-Views (`sql/03_create_staging_views.sql`) bereinigen sie. Diese Übersicht zeigt, woher jede
Tabelle kommt und was man über sie wissen muss – die Spalten selbst sind nur für den Mart beschrieben. Zeilen: Stand
2026-12-11.

| Raw-Tabelle | Quelle → Datei im Lake (`raw/…`) | Eine Zeile = | Schlüssel | Zeilen | Gut zu wissen |
|---|---|---|---|---|---|
| **WooCommerce** (REST-API, Function App) | | | | | |
| woocommerce_orders | `woocommerce/orders_<Datum>.json` | eine Bestellung, jeder Status | order_id | 42 | **Personenbezogene Daten** (Name, E-Mail, Ort, PLZ der Rechnung) – nur in Raw und Staging, nicht im Mart (BR-PRV-01). Beträge als Text, `''` statt leer |
| woocommerce_order_items | dieselbe Datei | eine Produktposition einer Bestellung | item_id | 74 | Beträge als Text; Einkaufspreis (`cogs_value`) bei älteren Bestellungen leer |
| woocommerce_order_meta | dieselbe Datei | ein Meta-Eintrag einer Bestellung (Schlüssel + Wert) | order_id, meta_key | 281 | Nur ausgewählte Schlüssel: Bestellherkunft und Zahlungsgebühren; Staging macht daraus eine Zeile pro Bestellung. Bestellungen ohne Herkunft haben keine Zeilen (→ Unassigned) |
| woocommerce_products | `woocommerce/products_<Datum>.json` | ein Produkt, auch Entwürfe | product_id | 67 | Namen mit HTML-Codes (`&amp;`); Preise als Text; Einkaufspreis 0 = nicht eingetragen |
| woocommerce_product_categories | dieselbe Datei | eine Zuordnung Produkt → Kategorie | product_id, category_id | 175 | Ein Produkt kann in mehreren Kategorien sein |
| woocommerce_variations | `woocommerce/variations_<Datum>.json` | eine Variante eines variablen Produkts | variation_id | 26 | Eigener Preis und Einkaufspreis pro Variante |
| woocommerce_refunds | `woocommerce/refunds/refunds_<Datum>.json` | eine Erstattung (voll oder teilweise) | refund_id | 3 | Betrag positiv, Versand und Einkaufspreis negativ (Staging macht alles positiv); kein Grundtext, kein erstattender Benutzer (Datensparsamkeit) |
| woocommerce_refund_items | gleiche Datei | eine erstattete Produktposition | refund_item_id | 4 | Mengen und Beträge negativ; `order_item_id` verweist auf die erstattete Bestellposition |
| woocommerce_stock_history | `woocommerce/stock_history/stock_history.json` | ein Produkt oder eine Variante an einem der letzten 14 Tage | stock_date, product_id, variation_id | 798 | Von `extract/stock_history.py` aus den täglichen Produktdateien gebaut (D146); immer derselbe Dateiname |
| woocommerce_categories | `woocommerce/categories_<Datum>.json` | eine Kategorie (Haupt- und Unterkategorie) | category_id | 30 | Namen mit HTML-Codes; enthält die Labels Geschenke, Neuheiten, Uncategorized |
| **GA4** (Data API, Function App) | | | | | |
| ga4_daily_traffic | `ga4/daily_traffic_<Datum>.json` | ein Tag pro Kanal, Quelle, Medium, Kampagne | report_date + 4 Spalten | 503 | Datum als Text (`20261211`); GA4 ist immer etwa 2 Tage im Rückstand |
| ga4_daily_events | `ga4/daily_events_<Datum>.json` | ein Tag pro Ereignis | report_date, event_name | 1.761 | wie oben |
| ga4_landing_pages | `ga4/landing_pages_<Datum>.json` | ein Tag pro Einstiegsseite | report_date, landing_page | 1.062 | wie oben |
| ga4_page_events | `ga4/page_events_<Datum>.json` | ein Tag pro Seite und Ereignis | report_date, page_path, event_name | 6.941 | Pfade mit und ohne Schrägstrich am Ende; Staging führt sie zusammen |
| ga4_audience | `ga4/audience_<Datum>.json` | ein Tag pro Gerät und Land | report_date, device_category, country | 592 | wie oben |
| ga4_google_ads_daily | `ga4/google_ads_daily_<Datum>.json` | ein Tag pro Google-Ads-Kampagne | report_date, campaign_id | 15 | Aus Google Ads in GA4 importiert (Verknüpfung); Kosten mit 6 Nachkommastellen; Kampagnen-ID als Text |
| ga4_funnel_sessions | `ga4/funnel_sessions_<Datum>.json` | ein Tag pro Kanal und Funnel-Ereignis (`session_start`, `add_to_cart`, `begin_checkout`) | report_date, session_default_channel_group, event_name | – | `sessions` zählt jede Sitzung einmal pro Ereignis, egal wie oft es ausgelöst wurde (D111); Ereignisanzahl zum Vergleich |
| **Search Console** (API, Function App) | | | | | |
| gsc_search_performance | `gsc/search_performance_<Datum>.json` | ein Tag pro Suchanfrage, Seite, Land, Gerät, Suchtyp | keiner | 23.226 | Manche Suchanfragen kommen doppelt in verschiedenen Unicode-Formen → kein Schlüssel möglich, Staging führt sie zusammen. Volle URLs, Staging macht Pfade daraus. Einige Tage Verzögerung |
| gsc_daily_totals | `gsc/daily_totals_<Datum>.json` | ein Tag pro Suchtyp | report_date, search_type | 1.532 | Summen der ganzen Website mit **allen** Suchen. In `gsc_search_performance` fehlen seltene Suchanfragen (mehr als die Hälfte der Web-Klicks), deshalb nur für Suchanfragen und Seiten nutzen, nie für Summen |
| **DHL** (Rechnungs-PDFs, von Hand) | | | | | |
| dhl_parcels | PDFs auf dem Mac → `scripts/dhl_invoices.py` → `dhl/dhl_parcels.csv` (immer dieselbe Datei, monatlich) | ein Paket, eine Monatspauschale oder eine Nachbelastung | keiner | 41 | Vom Skript schon bereinigt; keine personenbezogenen Daten; `is_parcel` 0 = Pauschale oder Nachbelastung |
| **Betriebskosten** (Buchhaltungsregister, von Hand) | | | | | |
| operating_costs | Register auf dem Mac → `scripts/operating_costs.py` → `costs/operating_costs.csv` (immer dieselbe Datei) | eine geprüfte Kostenrechnung oder eine Ausgabe ohne Rechnung | document_id | – | Software, Verpackung, Ausstattung, Sonstiges. Ohne Waren, DHL, Werbung und Zahlungsgebühren (schon im Mart). Darf leer sein |
| **Newsletter** (MailPoet-Statistik, eigener Endpunkt) | | | | | |
| email_campaigns | eigener WordPress-Endpunkt, nur lesend (`wordpress/email_stats_endpoint.php`) → `function_app/extract/mailpoet.py` → `email/email_campaigns.csv` (immer dieselbe Datei) | ein Newsletter mit seinen Summen (versendet, messbar, geöffnet, geklickt) | campaign | – | Schlüssel = `utm_campaign`-Slug der Newsletter-Links, ohne Slug `mailpoet-<id>`. Nur Summen, keine Abonnentendaten (BR-PRV-01, D134). Darf leer sein |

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
  landet auf Unassigned, während GA4 den Besuch richtig zählt.
- **Cross-network-Bestellungen** haben keine Kampagnen-ID und landen auf einem anderen Kanal (siehe ROAS unter
  `fact_ad_spend_daily`).
- **Unassigned-Bestellungen** haben gar keine Herkunft und lassen sich
  nachträglich nicht korrigieren.

---

## mart.dim_campaign

Eine Zeile = eine Google-Ads-Kampagne. Quelle: `staging.ga4_google_ads_daily`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| campaign_key | BIGINT | Kampagnen-ID aus Google Ads; -1 = keine Kampagne | 12345678901 | BR-MKT-04 |
| campaign_name | NVARCHAR(255) | Kampagnenname aus Google Ads | PMax Weihnachten DE 11/2026 | – |
| first_active_date | DATE | Erster Tag mit Anzeigen-Impressionen (tatsächliche Laufzeit, nicht der geplante Start); NULL = nie ausgeliefert | 2026-11-24 | D123 |
| last_active_date | DATE | Letzter Tag mit Impressionen bisher | 2026-12-15 | D123 |
| active_days | INT | Tage mit Impressionen; Pausen zählen nicht | 21 | D123 |
| inactive_days | INT | Tage ohne Impressionen zwischen erstem und letztem aktivem Tag (Pause, Ausfall); der Grund steht nicht in den Daten | 1 | D123 |
| campaign_status | NVARCHAR(20) | `running` = letzte Impression höchstens 2 Tage alt (GA4-Verzögerung), `ended`, `never delivered`; `n/a` für -1. Wird bei jedem Laden gesetzt | ended | D123 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.dim_category

Eine Zeile = eine Produktkategorie. Der zweistufige Kategoriebaum ist flach gemacht: jede Zeile trägt ihre
Hauptkategorie; der Name einer Unterkategorie steht in `category_name` (Ebene `sub`). Nur Produktarten: die Labels Geschenke (mit ihren 7 Unterkategorien), Neuheiten und Uncategorized
werden nicht geladen (BR-CAT-02). 21 Zeilen: 7 Haupt- und 13 Unterkategorien plus -1. Quelle:
`staging.woocommerce_categories`.
**In Power BI nicht verbunden:** Produkte tragen ihre Hauptkategorie als Spalte (`dim_product.main_category`); die
Tabelle bleibt für künftige Fakten auf Kategorieebene (z. B. Ziele oder Aufrufe von Kategorieseiten pro Kategorie).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| category_key | BIGINT | WooCommerce-Kategorie-ID; -1 = ohne Kategorie | 106 | – |
| category_name | NVARCHAR(255) | Name der Kategorie | Tischelampen | – |
| category_level | NVARCHAR(10) | Ebene: `main` = Hauptkategorie, `sub` = Unterkategorie | sub | BR-CAT-01 |
| main_category_key | BIGINT | ID der Hauptkategorie (bei einer Hauptkategorie die eigene ID) | 74 | BR-CAT-01 |
| main_category | NVARCHAR(255) | Name der Hauptkategorie | Leuchten | BR-CAT-01 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.dim_product

Eine Zeile = ein WooCommerce-Produkt, auch Entwürfe. Quelle: `staging.woocommerce_products`. Nur Merkmale für die
Analyse: Preise und Lagerbestand stehen nicht hier, weil sie nur den heutigen Stand zeigen (die bezahlten Preise stehen
in `fact_order_items`). Die Hauptkategorie ist eine Spalte (Sternschema), keine Verbindung zu `dim_category`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| product_key | BIGINT | WooCommerce-Produkt-ID; -1 = gelöschtes Produkt | 987658 | BR-PRD-01, BR-PRD-04 |
| product_name | NVARCHAR(255) | Kurzname für Berichte: Shop-Name bis zum ersten „ – “ (ohne Duftbeschreibung und Marke); würden zwei Produkte gleich heißen, behalten beide den vollen Namen ohne Marke | Duftwachs 10 Su | BR-PRD-05 |
| brand | NVARCHAR(100) | Marke; leer nur beim gelöschten Produkt | Eleven People | – |
| main_category | NVARCHAR(255) | Hauptkategorie: die mit den meisten Zuordnungen, Labels übersprungen, bei Gleichstand die kleinste ID; Ohne Kategorie = keine | Raumdüfte | BR-CAT-03 |
| is_in_shop | BIT | 1 = veröffentlicht, Kunden können es sehen und kaufen; 0 = Entwurf oder gelöscht. Stand heute, als Filter (z. B. „Produkte im Shop ohne Verkauf“) | 1 | BR-PRD-02 |
| created_date | DATE | Tag, an dem das Produkt in WooCommerce angelegt wurde (kann vor der Veröffentlichung liegen) | 2025-11-25 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.dim_customer

Eine Zeile = ein Kunde. Ein Kunde ist eine Rechnungs-E-Mail-Adresse; die E-Mail selbst steht nicht im Mart.
Quelle: `staging.woocommerce_orders`. Nur Merkmale zum Filtern und Gruppieren: Anzahl Käufe und letzter Kauf sind
Measures in Power BI (aus `fact_orders`), weil sie vom betrachteten Zeitraum abhängen.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| customer_key | INT | Kundennummer als Zahl, vergeben nach der ersten Bestellung (1 = ältester Kunde); -1 = unbekannt. Für Verknüpfungen. | 4 | BR-CUS-01, BR-CUS-02 |
| has_account | BIT | 1 = hat ein Kundenkonto im Shop, 0 = nur Gastbestellungen | 0 | BR-CUS-03 |
| country | CHAR(2) | Rechnungsland der letzten Bestellung (ISO-Code) | DE | BR-PRV-01 |
| first_purchase_date | DATE | Tag des ersten Kaufs (abgeschlossene Bestellung), Grundlage für Kohorten; leer = noch nie gekauft | 2025-12-19 | BR-ORD-02 |
| is_repeat_customer | BIT | 1 = mehr als ein Kauf (Stand heute) | 1 | – |
| acquisition_channel | NVARCHAR(50) | Kanal des ersten Verkaufs (Name aus `dim_channel`); leer = noch nie gekauft | Unassigned | BR-MKT-07 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_orders

Eine Zeile = eine Bestellung, **in jedem Status**. Drei Kennzeichen wählen die Bestellungen, die eine Kennzahl
braucht: `is_sale` (Umsatz), `is_valid_order` (Bestellzahlen, Storno- und Retourenquote) und `is_shipped` (Versand,
Retouren). Erstattungen werden getrennt abgezogen ([fact_refunds](#martfact_refunds)); eine erstattete Bestellung
behält ihren Umsatz im Bestellmonat. Quellen: `staging.woocommerce_orders`, `staging.woocommerce_order_meta`;
die Beträge der Positionen kommen aus `mart.fact_order_items`.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| order_id | BIGINT | WooCommerce-Bestellnummer | 100001 | – |
| order_date_key | INT | Bestelldatum = wann die Bestellung aufgegeben wurde (Verweis auf `dim_date`) | 20251219 | BR-ORD-06 |
| completed_date_key | INT | Datum „abgeschlossen“ = Versandtag seit 2026-12-08 (vorher von Hand gesetzt, im Schnitt 22 Tage später); leer = nicht abgeschlossen | 20260105 | BR-ORD-02 |
| customer_key | INT | Kunde (Verweis auf `dim_customer`); -1 = unbekannt | 4 | BR-CUS-01 |
| channel_key | INT | Kanal (Verweis auf `dim_channel`); -1 = Unassigned | 2 | BR-MKT-07 |
| campaign_key | BIGINT | Google-Ads-Kampagne (Verweis auf `dim_campaign`): Kampagnen-ID aus `utm_campaign` (seit 2026-12-01), eine frühere Bestellung von Hand zugeordnet; -1 = keine Kampagne | 12345678901 | BR-MKT-04 |
| status | NVARCHAR(50) | WooCommerce-Status: `completed`, `processing`, `refunded`, … | completed | – |
| is_sale | BIT | 1 = Bestellung mit Umsatz: Status `completed`, `processing`, `on-hold` oder `refunded` | 1 | BR-ORD-02 |
| is_valid_order | BIT | 1 = zählt als Bestellung: `is_sale` oder `cancelled` (nicht `failed`, `pending`) | 1 | BR-ORD-02, D110 |
| is_shipped | BIT | 1 = versendet: `completed` oder `refunded` (WooCommerce speichert bei erstatteten Bestellungen kein Versanddatum) | 1 | BR-ORD-09 |
| customer_order_number | INT | Wievielter Kauf des Kunden (1 = Erstkauf); leer, wenn kein Verkauf | 1 | – |
| utm_source | NVARCHAR(255) | UTM-Quelle | mailpoet | – |
| email_campaign | NVARCHAR(255) | Newsletter-Name aus `utm_campaign`, nur für den Kanal Email; andere Kanäle NULL (die Google-Ads-Kampagne steht in `campaign_key`) | Willkommen bei Luandla – hier ist dein Geschenk | – |
| device_type | NVARCHAR(50) | Gerät: Desktop, Mobile, Tablet | Mobile | – |
| payment_method | NVARCHAR(100) | Zahlungsart, lesbar: PayPal, Karte, Klarna, Apple Pay; ein neues Plugin-Kürzel bleibt stehen und die Prüfung `unmapped_payment_method` warnt | PayPal | BR-ORD-08 |
| item_count | INT | Anzahl Positionen (Zeilen) der Bestellung | 2 | – |
| quantity | INT | Anzahl Artikel (Stück) | 3 | – |
| net_revenue | DECIMAL(10,2) | **Umsatz netto**: ohne MwSt., ohne Versand, nach Rabatt (Summe der Positionen) | 100.00 | BR-ORD-03 |
| discount_net | DECIMAL(10,2) | Rabatt netto (Summe der Positionen). Nur Gutschein-Rabatte, von WooCommerce anteilig nach Preis auf die Positionen verteilt; reduzierte Sale-Preise sind nicht enthalten (der Preis selbst ist niedriger) | 10.00 | BR-ORD-03 |
| shipping_charged | DECIMAL(10,2) | Versand, den der Kunde bezahlt hat, netto – **nicht** die DHL-Kosten | 5.00 | BR-ORD-03 |
| tax_total | DECIMAL(10,2) | MwSt. der Bestellung (Waren und Versand) | 19.95 | – |
| order_total | DECIMAL(10,2) | Gezahlter Betrag, brutto = net_revenue + shipping_charged + tax_total | 124.95 | – |
| is_vat_corrected | BIT | 1 = in WooCommerce versehentlich ohne MwSt. gebucht; Netto- und MwSt.-Beträge neu berechnet (brutto ÷ 1,19) | 0 | BR-ORD-07 |
| payment_fee | DECIMAL(10,2) | Gebühr des Zahlungsanbieters (PayPal, Stripe, WooPayments) laut Bestellung, ohne MwSt.; bleibt bei Erstattungen; NULL = nicht gespeichert | 4.00 | BR-CST-13 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_order_items

Eine Zeile = eine Produktposition einer Bestellung, **in jedem Status** (`is_sale` wie bei `fact_orders`).
Quelle: `staging.woocommerce_order_items`; Einkaufspreis aus `staging.woocommerce_variations` bzw. `staging.woocommerce_products` (nur Nachschlagen, keine eigene Dimension).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| item_id | BIGINT | WooCommerce-Positions-ID | 728 | – |
| order_id | BIGINT | Bestellung (Verweis auf `fact_orders`) | 100001 | – |
| order_date_key | INT | Bestelldatum (Verweis auf `dim_date`) | 20251218 | BR-ORD-06 |
| customer_key | INT | Kunde (Verweis auf `dim_customer`) | 3 | BR-CUS-01 |
| product_key | BIGINT | Produkt (Verweis auf `dim_product`); -1 = Produkt wurde gelöscht, die Position zählt trotzdem zum Umsatz | 987666 | BR-PRD-04 |
| variation_key | BIGINT | Variante (z. B. Größe); 0 = keine Variante | 993964 | D142 |
| channel_key | INT | Kanal der Bestellung (Verweis auf `dim_channel`), gleicher Wert wie in `fact_orders` | 3 | BR-MKT-07 |
| campaign_key | BIGINT | Google-Ads-Kampagne der Bestellung (Verweis auf `dim_campaign`), gleicher Wert wie in `fact_orders`; -1 = keine Kampagne | 12345678901 | BR-MKT-04 |
| is_sale | BIT | wie in `fact_orders` | 1 | BR-ORD-02 |
| is_shipped | BIT | wie in `fact_orders` | 1 | BR-ORD-09 |
| quantity | INT | Anzahl Stück | 1 | – |
| discount_net | DECIMAL(10,2) | Rabatt netto; net_revenue + discount_net = Umsatz vor Rabatt. Nur Gutschein-Rabatte, von WooCommerce anteilig nach Preis auf die Positionen verteilt; reduzierte Sale-Preise sind nicht enthalten (der Preis selbst ist niedriger) | 10.00 | BR-ORD-03 |
| net_revenue | DECIMAL(10,2) | **Umsatz netto** nach Rabatt | 100.00 | BR-ORD-03 |
| tax | DECIMAL(10,2) | MwSt. der Position | 19.00 | – |
| is_vat_corrected | BIT | wie in `fact_orders` | 0 | BR-ORD-07 |
| cogs_net | DECIMAL(10,2) | Einkaufspreis netto = Einkaufspreis pro Stück (Variante, sonst Produkt, aus WooCommerce) × Menge; leer = kein Einkaufspreis gepflegt oder Produkt gelöscht | 60.00 | BR-CST-01, BR-CST-02, BR-CST-03 |
| gross_margin | DECIMAL(10,2) | Rohertrag netto = net_revenue − cogs_net; leer, wenn der Einkaufspreis fehlt | 40.00 | BR-CST-06 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_refunds

Eine Zeile = ein **Teil einer Erstattung**: eine erstattete Produktposition (`product`), der erstattete Versand
(`shipping`) oder ein Betrag ohne Position (`other`). Eine Erstattung mit zwei Produkten hat zwei Zeilen. Quellen:
`staging.woocommerce_refunds`, `staging.woocommerce_refund_items`; Schlüssel und Kennzeichen von der Bestellung,
Einkaufspreis aus `mart.fact_order_items`.

**Warum die Schlüssel der Bestellung kopiert sind:** Erstattungen brauchen eigene Verbindungen zu den Dimensionen
(Datum, Kunde, Kanal, Produkt), damit ein Filter Umsatz und Erlösschmälerungen gleichzeitig filtert. Eine Verbindung
`fact_refunds` → `fact_orders` über `order_id` wäre eine Fakt-zu-Fakt-Beziehung (D125). Reine Bestellangaben ohne
Dimension (Status, MwSt.-Korrektur) stehen nur in `fact_orders`.

Alle Beträge sind netto (ohne MwSt.).

| Position | Berechnung im Mart |
|---|---|
| Umsatzerlöse | `net_revenue` aus `fact_order_items` mit `is_sale = 1`, nach Bestelldatum |
| − Erlösschmälerungen (Retouren, Erstattungen) | `net_refund` aus `fact_refunds` mit `is_revenue_deduction = 1` und `line_type <> 'shipping'`, nach Erstattungsdatum (Versand ist kein Umsatz) |
| **= Nettoumsatzerlöse** | |
| Wareneinsatz | `cogs_net` aus `fact_order_items` mit `is_sale = 1` |
| − Wareneinsatz der Retouren (Ware zurück im Lager) | `cogs_net` derselben Zeilen aus `fact_refunds` |
| **= Nettowareneinsatz** | |
| **Rohertrag** | Nettoumsatzerlöse − Nettowareneinsatz (keine gespeicherte Spalte) |

- **Retouren:** Zeilen mit `is_return = 1`; Anzahl Erstattungen = `COUNT(DISTINCT refund_id)`, Bestellungen mit
  Retoure = `COUNT(DISTINCT order_id)`, zurückgegebene Stück = `SUM(quantity)`.
- **Zwei Sichten:** nach `refund_date_key` (Periode der Retoure, wie in der Buchhaltung) oder nach `order_date_key`
  (wie gut die Bestellungen eines Monats waren).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| refund_id | BIGINT | WooCommerce-Erstattungs-ID | 200001 | – |
| line_type | NVARCHAR(10) | `product`, `shipping` oder `other` (Betrag ohne Position, netto mit dem Nettoanteil der Bestellung geschätzt; Prüfung `unallocated_refund`) | product | BR-ORD-05 |
| refund_item_id | BIGINT | WooCommerce-ID der Erstattungsposition; 0 = Versand oder Sonstiges | 917 | – |
| order_id | BIGINT | Erstattete Bestellung (Verweis auf `fact_orders`) | 100002 | – |
| item_id | BIGINT | Erstattete Bestellposition (Verweis auf `fact_order_items`); leer = Versand oder Sonstiges | 898 | – |
| refund_date_key | INT | Datum der Erstattung = Monat, in dem abgezogen wird (Verweis auf `dim_date`) | 20261124 | BR-ORD-05 |
| order_date_key | INT | Bestelldatum (Verweis auf `dim_date`) | 20261117 | BR-ORD-06 |
| customer_key | INT | Kunde der Bestellung (Verweis auf `dim_customer`) | 26 | BR-CUS-01 |
| channel_key | INT | Kanal der Bestellung (Verweis auf `dim_channel`) | 1 | BR-MKT-07 |
| product_key | BIGINT | Produkt (Verweis auf `dim_product`); -1 = gelöschtes Produkt, Versand oder Sonstiges | 987683 | BR-PRD-04 |
| variation_key | BIGINT | Variante (z. B. Größe); 0 = keine Variante | 993964 | D142 |
| refund_type | NVARCHAR(20) | `full` oder `partial` (wie in WooCommerce gespeichert) | full | – |
| is_revenue_deduction | BIT | 1 = die Bestellung hat Umsatz (`is_sale`), die Erstattung wird abgezogen; 0 = z. B. stornierte Bestellung, nichts abzuziehen | 1 | BR-ORD-05 |
| is_return | BIT | 1 = die Bestellung wurde versendet (`completed` oder `refunded`), die Erstattung ist eine Retoure | 1 | BR-ORD-09 |
| is_payment_refunded | BIT | 1 = über den Zahlungsanbieter zurückgezahlt, 0 = von Hand erstattet | 0 | – |
| quantity | INT | Zurückgegebene Stück; 0 bei Versand und Sonstigem | 3 | BR-ORD-09 |
| net_refund | DECIMAL(10,2) | Erstatteter Betrag, netto (positiv) | 100.00 | BR-ORD-05 |
| tax | DECIMAL(10,2) | MwSt. auf den erstatteten Betrag; net_refund + tax = zurückgezahlter Betrag | 19.00 | – |
| cogs_net | DECIMAL(10,2) | Wareneinsatz der Retoure (Ware zurück im Lager), netto = erstattete Stück × Einkaufspreis pro Stück der Bestellposition; leer = Versand, Sonstiges oder kein Einkaufspreis bekannt | 60.00 | BR-CST-03 |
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
| campaign_key | BIGINT | Kampagne (Verweis auf `dim_campaign`) | 12345678901 | – |
| ad_cost | DECIMAL(18,6) | Werbekosten in EUR, alle Nachkommastellen wie geliefert | 5.000000 | BR-MKT-03 |
| ad_clicks | INT | Klicks auf die Anzeige | 23 | – |
| ad_impressions | INT | Wie oft die Anzeige gezeigt wurde | 1015 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**ROAS** = Nettoumsatz der Bestellungen mit dieser `campaign_key` (aus `fact_orders`) ÷ Summe `ad_cost`. Mindestwert:
Bestellungen über *Cross-network* ohne Kampagnen-ID fehlen.

---

## mart.fact_search_daily

Eine Zeile = ein Tag pro Google-Suchtyp: Klicks und Impressionen in den unbezahlten Google-Ergebnissen (Search Console).
Quelle: `staging.gsc_daily_totals`. Tage ohne Impressionen haben keine Zeile. Keine Verbindung zu `dim_channel`: Die
Zahlen sind Suchen, keine Besuche oder Bestellungen.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Tag (Verweis auf `dim_date`) | 20261206 | – |
| search_type | NVARCHAR(20) | Google-Suchtyp: `web`, `image` (auch `video`, `news`, falls es dort Impressionen gibt) | web | – |
| clicks | INT | Klicks aus der Google-Suche in den Shop | 4 | – |
| impressions | INT | Wie oft der Shop in den Ergebnissen erschien | 120 | – |
| avg_position | FLOAT | Durchschnittliche Position dieses Tages, 1 = ganz oben; nie summieren oder mitteln | 10.2 | – |
| weighted_position | FLOAT | avg_position × impressions, nur zum Berechnen des Durchschnitts über mehrere Tage | 1224.0 | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**Durchschnittliche Position eines Zeitraums** = Summe `weighted_position` ÷ Summe `impressions`. **Such-CTR** = Summe
`clicks` ÷ Summe `impressions`. Immer auf einen `search_type` filtern: Web liegt etwa auf Position 10, Bilder etwa auf 43,
eine Mischung sagt nichts aus.

---

## mart.fact_landing_page_daily

Eine Zeile = ein Tag pro Einstiegsseite (erste Seite eines Besuchs): Besuche aus GA4, Verkäufe aus WooCommerce. Quellen:
`staging.ga4_landing_pages` und die pro Bestellung gespeicherte erste Seite (`session_entry`), beide als gleicher Pfad.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Tag des Besuchs bzw. der Bestellung (Verweis auf `dim_date`) | 20261206 | – |
| landing_page | NVARCHAR(400) | Pfad ohne Domain, Parameter und Schrägstrich am Ende; `(not set)` = unbekannt | /brand/beispiel | – |
| is_shop_page | BIT | 0 = WordPress-Login oder unbekannte Seite; beim Seitenvergleich auf 1 filtern | 1 | – |
| sessions | INT | Besuche, die auf dieser Seite begannen (GA4) | 12 | – |
| engaged_sessions | INT | Davon Besuche mit Interaktion (GA4) | 11 | – |
| sales_orders | INT | Verkäufe, deren Besuch auf dieser Seite begann | 1 | BR-ORD-02 |
| net_revenue | DECIMAL(10,2) | Nettoumsatz dieser Bestellungen, vor Erlösschmälerungen durch Retouren | 100.00 | BR-ORD-02 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**Conversion pro Seite** = Summe `sales_orders` ÷ Summe `sessions`, ab 08.01.2026 (erster Tag mit GA4-Daten). Nur ein
Anhaltspunkt: GA4 zählt nur Besucher mit Cookie-Zustimmung, und pro Seite gibt es wenige Verkäufe. Bestellungen ohne
gespeicherte erste Seite stehen unter `(not set)`, daher stimmen die Summen über alle Seiten mit `fact_orders` überein.

---

## mart.dim_funnel_step

Eine Zeile = ein Schritt des Kauf-Funnels. Feste Werte, gesetzt in `mart.usp_load_mart` (D111, D133).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| funnel_step_key | INT | Feste Nummer = Reihenfolge der Schritte; danach den Funnel sortieren | 2 | – |
| funnel_step | NVARCHAR(50) | Bezeichnung: Visit, Add to cart, Checkout started, Order | Add to cart | – |
| source | NVARCHAR(50) | Was gezählt wird: `GA4 sessions` oder `WooCommerce orders` | GA4 sessions | D111 |
| ga4_event_name | NVARCHAR(100) | GA4-Ereignis hinter dem Schritt; NULL beim Bestellschritt | add_to_cart | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_funnel_daily

Eine Zeile = ein Tag pro Kanal und Funnel-Schritt. Quellen: `staging.ga4_funnel_sessions` (Schritte 1–3: Sitzungen, in
denen das Ereignis mindestens einmal vorkam) und `fact_orders` (Schritt 4: gültige Bestellungen nach Bestelldatum, D110).
Beginnt am **26.01.2026**, dem ersten Tag mit Messung von `add_to_cart` und `begin_checkout` (D133).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Tag der Sitzung bzw. der Bestellung (Verweis auf `dim_date`) | 20261206 | – |
| channel_key | INT | GA4-Kanalgruppe bzw. Bestellzuordnung (Verweis auf `dim_channel`); unbekannt → -1 | 2 | BR-MKT-07 |
| funnel_step_key | INT | Funnel-Schritt (Verweis auf `dim_funnel_step`) | 3 | – |
| step_count | INT | Sitzungen mit dem Schritt (GA4) bzw. gültige Bestellungen (WooCommerce) | 4 | D110, D111 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

**Funnel-Diagramm:** `dim_funnel_step[funnel_step]` als Kategorie, sortiert nach `funnel_step_key`, Summe von
`step_count` als Wert. Schritte 1–3 sind Sitzungen, Schritt 4 Bestellungen: GA4 zählt nur Besucher mit
Cookie-Zustimmung, WooCommerce jede Bestellung. Der letzte Schritt ist daher im Vergleich zu hoch, an einzelnen Tagen oder
in einzelnen Kanälen kann es mehr Bestellungen als Checkout-Sitzungen geben. Für Trends über die Zeit nutzen (D111).

---

## mart.fact_shipping_monthly

Eine Zeile = ein Monat: DHL-Kosten gegenüber dem Versand, den die Kunden bezahlt haben. Quellen: `staging.dhl_parcels`
(DHL-Rechnungen, eine Zeile pro Paket, Pauschale oder Nachbelastung) und `mart.fact_orders`. Es wird nichts geschätzt;
Kosten pro Bestellung gibt es noch nicht (BR-CST-08).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| month_key | INT | Erster Tag des Monats (Verweis auf `dim_date`) | 20261101 | – |
| parcels | INT | DHL-Pakete nach Einlieferungsmonat, Retourenlabels eingeschlossen | 9 | BR-CST-09, BR-CST-12 |
| dhl_cost_net | DECIMAL(10,2) | Alle DHL-Kosten des Monats, netto: Pakete mit Zuschlägen, Monatspauschale, Nachbelastungen; leer = noch keine Rechnung | 50.00 | BR-CST-07, BR-CST-09, BR-CST-10 |
| dhl_vat | DECIMAL(10,2) | MwSt. auf die DHL-Kosten, Summe auf Cent gerundet | 9.50 | BR-CST-15 |
| shipped_orders | INT | Versendete Bestellungen (`is_shipped = 1`: abgeschlossen oder erstattet) nach Bestellmonat | 9 | BR-CST-08, BR-ORD-09 |
| customer_paid_shipping_net | DECIMAL(10,2) | Versand, den die Kunden bezahlt haben, netto (Summe `shipping_charged`) | 20.00 | BR-CST-08 |
| shop_paid_shipping_net | DECIMAL(10,2) | Teil der DHL-Kosten, den der Shop bezahlt (kostenloser Versand, Pauschale, Retourenlabels) = dhl_cost_net − customer_paid_shipping_net; leer = noch keine Rechnung | 30.00 | BR-CST-08 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

Die Summe von `dhl_vat` kann um einen Cent von der MwSt. der Rechnungen abweichen, weil jeder Monat für sich gerundet wird.

---

## mart.dim_cost_category

Eine Zeile = eine Kategorie der Betriebskosten.

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| cost_category_key | INT | Feste Nummer; -1 = unbekannt | 1 | – |
| cost_category | NVARCHAR(50) | Bezeichnung für Berichte: Software, Verpackung, Ausstattung, Sonstiges | Software | – |
| source_category | NVARCHAR(20) | Name in Staging | software | – |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_operating_costs

Eine Zeile = ein Kostenbeleg pro Monat, für den er gilt. Ein Jahresabo hat 12 Zeilen, alles andere eine Zeile im
Rechnungsmonat (Verpackung: Monat des Kaufs). Quelle: `staging.operating_costs`. Auch Monate in der Zukunft können Zeilen
haben (Rest eines Abos).

**Nicht enthalten, weil schon im Mart:** Waren (`cogs_net`), DHL (`fact_shipping_monthly`), Werbung
(`fact_ad_spend_daily`), Zahlungsgebühren (`fact_orders.payment_fee`).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| document_id | NVARCHAR(20) | Beleg im Buchhaltungsregister; `MANUAL-…` = Ausgabe ohne Rechnung | LU-2025-000001 | – |
| month_key | INT | Erster Tag des Monats, für den die Kosten zählen (Verweis auf `dim_date`) | 20251201 | BR-CST-18 |
| cost_category_key | INT | Kategorie (Verweis auf `dim_cost_category`) | 1 | – |
| supplier | NVARCHAR(100) | Lieferant | – | – |
| invoice_date_key | INT | Rechnungsdatum (ohne Beziehung, nur zur Information) | 20251202 | – |
| spread_months | INT | Anzahl Monate, auf die die Kosten verteilt werden | 12 | BR-CST-18 |
| net_cost | DECIMAL(10,2) | Anteil dieses Monats in EUR, netto; der letzte Monat trägt die Rundungsdifferenz | 10.00 | BR-CST-18 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_email_campaigns

Eine Zeile = ein Newsletter mit seinem E-Mail-Funnel: versendet → geöffnet → geklickt (MailPoet) → Besuche (GA4) →
Bestellungen (WooCommerce). Verknüpft über den `utm_campaign`-Slug der Newsletter-Links (D134). Ein Newsletter mit
Besuchen oder Bestellungen, der noch nicht in der MailPoet-CSV steht, bekommt trotzdem eine Zeile, mit leerem `sent`, `tracked`,
`opened`, `clicked` (Warnung `email_campaign_not_in_csv`).

**Vorsichtig lesen:** Messbar sind nur Empfänger in `tracked`, daher Öffnungs- und Klickrate = `opened` bzw. `clicked` ÷
`tracked` (leer, wenn `tracked` 0 ist). Bei wenigen messbaren Empfängern sagen die Raten nichts aus.
Newsletter ohne Slug (`mailpoet-<id>`) fehlen in dieser Tabelle und stehen nur in `raw.email_campaigns`, weil ihnen keine
Besuche oder Bestellungen zugeordnet werden können (D135). Jeder Newsletter braucht einen `utm_campaign`-Slug, sonst erscheint er hier nicht.
`opened` ist zu hoch (Apple Mail öffnet jede Mail von selbst), deshalb ist `clicked` der
verlässliche E-Mail-Schritt. `sessions` zählt nur Besucher mit Cookie-Zustimmung und kann daher unter `clicked` liegen.
Bestellungen zählen alle, mit oder ohne Zustimmung (wie in `fact_funnel_daily`).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| campaign | NVARCHAR(255) | `utm_campaign`-Slug des Newsletters, kleingeschrieben; Newsletter ohne Slug fehlen | letzte-chance-weihnachten | D134, D135 |
| send_date_key | INT | Versanddatum (Verweis auf `dim_date`); leer = nicht in der MailPoet-CSV | 20261220 | – |
| sent | INT | Empfänger (MailPoet); leer = keine MailPoet-Summen | 1204 | – |
| tracked | INT | Empfänger, deren E-Mail mit Tracking versendet wurde (MailPoet); Basis für die Raten | 950 | D134 |
| opened | INT | Eindeutige Öffnungen (MailPoet), wegen Apple Mail zu hoch | 480 | – |
| clicked | INT | Eindeutige Klicks (MailPoet) | 31 | – |
| sessions | INT | GA4-Sitzungen im Kanal Email mit diesem Kampagnennamen | 24 | – |
| valid_orders | INT | Zählende Bestellungen (`is_valid_order`) mit dieser `email_campaign` | 3 | D110 |
| sales_orders | INT | Bestellungen mit Umsatz (`is_sale`) | 3 | BR-ORD-02 |
| net_revenue | DECIMAL(10,2) | Nettoumsatz dieser Verkäufe in EUR, vor Erlösschmälerungen | 100.00 | BR-ORD-03 |
| loaded_at | DATETIME2 | Zeitpunkt des Ladens (UTC) | | – |

---

## mart.fact_stock_daily

Eine Zeile = ein Produkt oder eine Variante im Shop an einem Tag (D141, D142). **Die einzige Mart-Tabelle, die ihre Historie behält:**
Jeder Lauf ersetzt nur den aktuellen Tag. Beginnt am 2026-12-02; 2026-12-03 und 2026-12-04 fehlen (keine
Produktdatei). Varianten (Sockengröße, Topffarbe) sind ab 2026-12-25 erfasst; Varianten mit gemeinsamem Bestand sind eine Zeile
(`variation_key` 0).
Geladen wird einmal pro Woche; der Lauf ergänzt die Tage dazwischen aus den täglichen Dateien im Data Lake (`raw.woocommerce_stock_history`, D146).

| Spalte | Typ | Beschreibung | Beispiel | Regel |
|---|---|---|---|---|
| date_key | INT | Tag der Produktdatei (verweist auf `dim_date`) | 20261225 | D141 |
| product_key | BIGINT | Produkt (verweist auf `dim_product`) | 987682 | – |
| variation_key | BIGINT | WooCommerce-ID der Variante; 0 = keine Variante | 993964 | D142 |
| variant | NVARCHAR(100) | Name der Variante; leer = keine Variante | 36-40 | D142 |
| stock_quantity | INT | Bestand in Stück; leer = Bestand in WooCommerce nicht verwaltet | 2 | – |
| unit_cost | DECIMAL(12,4) | Einkaufspreis pro Stück an diesem Tag, netto; leer = nicht eingetragen | 20.0000 | BR-CST-01 |
| price | DECIMAL(10,2) | Verkaufspreis des Tages inkl. MwSt. (Angebotspreis, falls reduziert) | 39.00 | – |
| loaded_at | DATETIME2 | Ladezeitpunkt der Zeile (UTC) | | – |

**Mit Vorsicht lesen:** Mehr Stück als am Vortag = Lieferung, Retoure oder manuelle Korrektur; die Tabelle kann das nicht unterscheiden.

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
| fact_order_items.channel_key | dim_channel.channel_key |
| fact_order_items.campaign_key | dim_campaign.campaign_key |
| fact_refunds.refund_date_key | dim_date.date_key (aktiv) |
| fact_refunds.order_date_key | dim_date.date_key (inaktiv, für die Bestellsicht) |
| fact_refunds.customer_key | dim_customer.customer_key |
| fact_refunds.channel_key | dim_channel.channel_key |
| fact_refunds.product_key | dim_product.product_key |
| fact_web_daily.date_key | dim_date.date_key |
| fact_web_daily.channel_key | dim_channel.channel_key |
| fact_ad_spend_daily.date_key | dim_date.date_key |
| fact_ad_spend_daily.campaign_key | dim_campaign.campaign_key |
| fact_search_daily.date_key | dim_date.date_key |
| fact_landing_page_daily.date_key | dim_date.date_key |
| fact_funnel_daily.date_key | dim_date.date_key |
| fact_funnel_daily.channel_key | dim_channel.channel_key |
| fact_funnel_daily.funnel_step_key | dim_funnel_step.funnel_step_key |
| fact_shipping_monthly.month_key | dim_date.date_key |
| fact_operating_costs.month_key | dim_date.date_key |
| fact_operating_costs.cost_category_key | dim_cost_category.cost_category_key |
| fact_email_campaigns.send_date_key | dim_date.date_key |
| fact_stock_daily.date_key | dim_date.date_key |
| fact_stock_daily.product_key | dim_product.product_key |

---

## Schema dq – Datenqualität

Bei jedem Lauf prüft `dq.usp_run_checks` die Daten zweimal: nach dem Laden der Raw-Tabellen (`stage = raw`, vor dem
Mart-Laden) und nach dem Mart-Laden (`stage = mart`). Schlägt eine Prüfung der Stufe `error` fehl, bricht die
Data-Factory-Pipeline ab; nach `check_raw` wird der Mart dann nicht neu geladen und behält den Stand vom Vortag.
Skript: `sql/06_create_quality_checks.sql`.

### dq.check_results

Eine Zeile = eine Prüfung in einem Lauf (57 raw und 42 mart pro Nacht).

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
| refund_count | mart | Anzahl Erstattungen: Staging = Mart (eine Erstattung ohne Bestellung würde fehlen) | error | 0 Abweichung |
| refund_total | mart | Zurückgezahlter Betrag gesamt: Staging = Mart (netto + MwSt.) | error | ≤ 0,01 EUR |
| unallocated_refund | mart | Erstattungsteile ohne Position oder Versand (`line_type = other`, netto geschätzt) | warning | 0 |
| order_balance | mart | Pro Bestellung: Nettoumsatz + Versand + MwSt. = gezahlter Betrag | warning | ≤ 0,05 EUR (MwSt. wird pro Position gerundet) |
| sessions | mart | GA4-Besuche gesamt: Staging = Mart | error | 0 Abweichung |
| ad_cost | mart | Werbekosten gesamt: Staging = Mart | error | ≤ 0,01 EUR |
| search_totals | mart | Search-Console-Klicks und -Impressionen: Staging = Mart | error | 0 Abweichung |
| landing_page_sessions | mart | GA4-Sitzungen pro Einstiegsseite: Staging = Mart | error | 0 Abweichung |
| landing_page_sales | mart | Verkäufe und Nettoumsatz pro Einstiegsseite = `fact_orders` | error | 0 Bestellungen, 0,01 EUR |
| funnel_steps | mart | Funnel ab 26.01.2026: GA4-Sitzungen pro Schritt = Staging, Bestellungen = gültige Bestellungen in `fact_orders` | error | 0 Abweichung |
| operating_costs | mart | Betriebskosten gesamt: Staging = Mart | error | ≤ 0,01 EUR |
| no_operating_costs | mart | Gar keine Kostenzeilen (der Gewinn sähe zu hoch aus) | warning | ≥ 1 Zeile |
| unmapped_cost_category | mart | Kostenzeilen ohne bekannte Kategorie | warning | 0 |
| email_orders | mart | Zählende Bestellungen je Newsletter ergeben die zählenden E-Mail-Bestellungen in `fact_orders` | error | 0 Differenz |
| email_campaign_not_in_csv | mart | Newsletter mit Besuchen oder Bestellungen, aber ohne MailPoet-Summen (Abruf fehlgeschlagen oder Newsletter-Links ohne bzw. mit anderem `utm_campaign`) | warning | 0 |
| paid_order_without_campaign | mart | Paid-Search-Bestellungen ohne bekannte Kampagne (fehlen im ROAS) | warning | 0 |
| unmapped_channel | mart | GA4-Kanalgruppen, die in `dim_channel` fehlen (landen auf Unassigned) | warning | 0 |
| unmapped_payment_method | mart | Bestellungen mit einem Zahlungsart-Kürzel ohne lesbaren Namen (neues Zahlungs-Plugin) | warning | 0 |
| vat_free_order | mart | Bestellungen ohne MwSt., die die Korrekturregel nicht erfasst (neues Land oder echte Steuerbefreiung?) | warning | 0 |
| orphan_keys | mart | Jede Faktenzeile hat ihren Partner (Produkt, Kunde, Kanal, Kampagne, Tag, Bestellung; Erstattungen: Produkt) – der Mart hat keine Fremdschlüssel | error | 0 |
| missing_cost | mart | Verkaufte Positionen (bestehender Produkte) ohne Einkaufspreis – in WooCommerce nachtragen | warning | 0 |
| stock_units | mart | Bestand in Stück am letzten Tag: Staging = Mart | error | 0 Abweichung |
| stock_without_cost | mart | Produkte mit Bestand, aber ohne Einkaufspreis (fehlen im Lagerwert) – in WooCommerce nachtragen | warning | 0 |
| missing_payment_fee | mart | Bezahlte Bestellungen (abgeschlossen oder erstattet) ohne Zahlungsgebühr – beim Anbieter nachsehen | warning | 0 |
| parcels_vs_orders | mart | Letzter Monat mit DHL-Rechnung: mehr bis zur letzten abgerechneten Einlieferung versendete Bestellungen als Pakete (Bestellung fehlt auf der Rechnung?); ein nur teilweise abgerechneter Monat gibt keinen Fehlalarm; ältere Monate werden nicht mehr geprüft | warning | 0 |
| unknown_member | mart | Faktenzeilen auf Schlüssel -1: Bestellung ohne E-Mail (warnt); Positionen gelöschter Produkte werden nur gezählt (erwartet, BR-PRD-04) | warning | 0 (Kunde); Produkt: nur gezählt |

Nicht geprüft, weil Primärschlüssel es bereits verhindern: doppelte oder leere Schlüssel in 20 von 22 Raw-Tabellen
und in allen Mart-Tabellen.
