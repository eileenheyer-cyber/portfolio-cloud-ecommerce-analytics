# Cloud E-Commerce Analytics

🇬🇧 [English version](README_en.md)

Automatisierte Batch-Datenplattform auf Microsoft Azure für einen realen Online-Shop für Wohn- und Lifestyleprodukte
([luandla.de](https://luandla.de/)). Bestellungen, Website-Traffic und Google-Suchdaten werden jede Nacht per API
abgerufen und als Rohdateien im Data Lake abgelegt, einmal pro Woche in Azure SQL bereinigt und zu einem Sternschema für eine Streamlit-App mit Dashboards
aufbereitet.

Portfolio-Projekt im Kurs **Cloud Programming** (IU, DLBSEPCP01_D).

## Auf einen Blick

| | |
|---|---|
| **Betrieb** | Läuft seit 2026-12-06 automatisch in Azure: Extraktion jede Nacht, Laden sonntags (bis 2026-12-27 täglich) |
| **Umfang pro Lauf** | 4 Quellen → 15 JSON-Dateien + 3 CSV (DHL, Betriebskosten, Newsletter) → 22 Raw-Tabellen → 20 Mart-Tabellen |
| **Laufzeit** | ca. 7 Minuten (Extraktion ca. 40 s, Laden ca. 6 min; erster automatischer Lauf 2026-12-07) |
| **Datenvolumen** | klein: ein kleiner Online-Shop mit 67 Produkten, Webdaten seit 2025-11 |
| **Datenqualität** | über 100 automatische Prüfungen pro vollständigem Lauf; fehlerhafte Rohdaten erreichen den Mart nicht |
| **Zugangsdaten** | keine Passwörter oder Schlüssel im Code – Managed Identity und Key Vault |
| **Stand** | Raw, Staging und Mart umgesetzt; Streamlit-Dashboards laufen lokal, KI-Agenten in Arbeit ([Roadmap](#roadmap)) |

## Fachliche Fragen

- Welche Produkte und Kategorien verkaufen sich, mit welchem Nettoumsatz?
- Über welche Kanäle kommen Besucher und Käufer in den Shop, und wie viele Besuche werden zu Bestellungen (Conversion-Rate)?
- Wie viel Nettoumsatz bringt jeder Euro Google-Ads-Budget (ROAS)?
- Mit welchen Suchbegriffen wird der Shop bei Google gefunden?
- *(Stufe 2)* Welche Marge bleibt nach Einkaufspreis und Versandkosten?

## Architektur

```mermaid
flowchart LR
    subgraph Quellen
        WC[WooCommerce API]
        GA[GA4 Data API]
        GSC[Search Console API]
    end

    subgraph Azure
        KV[Key Vault<br/>API-Schlüssel]
        FN[Function App<br/>Timer 03:00 UTC]
        DL[(Data Lake Gen2<br/>JSON pro Tag)]
        ADF[Data Factory<br/>pl_daily_load]
        subgraph SQL[Azure SQL Database serverless]
            RAW[raw<br/>Tabellen]
            STG[staging<br/>Views]
            MART[mart<br/>Sternschema]
            DQ[dq<br/>Prüfungen]
        end
        AI[Application Insights]
    end

    APP[Streamlit-App<br/>Dashboards, Agenten]

    WC --> FN
    GA --> FN
    GSC --> FN
    KV -. Schlüssel .-> FN
    FN --> DL
    FN -- startet --> ADF
    DL --> ADF
    ADF --> RAW
    RAW --> STG
    STG -- usp_load_mart --> MART
    RAW -. geprüft .-> DQ
    MART -. geprüft .-> DQ
    MART --> APP
    FN -. Logs .-> AI
```

### Was läuft automatisch, was manuell?

| Komponente | Status |
|---|---|
| Extraktion (Function App, Timer) | ✅ automatisch |
| Laden in `raw` (Data Factory, von der Function gestartet) | ✅ automatisch |
| Bereinigung in `staging` (Views, beim Lesen berechnet) | ✅ automatisch |
| Datenqualitätsprüfungen vor und nach dem Mart (`dq.usp_run_checks`) | ✅ automatisch |
| Laden des Marts (`mart.usp_load_mart`) | ✅ automatisch – nur, wenn die Raw-Prüfungen bestanden sind |
| Deployment Function App | 🔧 manuell (`func azure functionapp publish`) |
| Deployment Data Factory | 🔧 manuell (Save im Portal → Git, dann Publish) |
| Infrastruktur | 🟡 teilweise Terraform (Key Vault, Rollen); übrige Ressourcen im Portal angelegt |
| Dashboards (Streamlit) | 🟡 laufen lokal, Hosting in Azure geplant |
| CI/CD | ⏳ geplant |

Das ursprüngliche Konzept aus Phase 1: [docs/architecture.png](docs/architecture.png)
([Quelle](docs/architecture_concept.html)).

## Ablauf

1. **03:00 UTC** – Timer startet die Function `daily_extract`.
2. **Extraktion** – Die Function liest die drei APIs nacheinander und speichert jede Antwort als
   `raw/<quelle>/<name>_<datum>.json` im Data Lake. Scheitert eine Quelle, stoppt der Lauf, und Data Factory wird
   nicht gestartet.
3. **Laden** – Sonntags startet die Function `pl_daily_load` (scheitert der Lauf, versucht sie es an den nächsten Tagen erneut). Diese führt die Pipelines für WooCommerce, GA4 und Search
   Console nacheinander aus (jeweils nur nach Erfolg der vorherigen). Jeder Kopierschritt leert seine Raw-Tabelle und
   lädt die Datei des Tages.
4. **Staging** – Views für Typen, leere Werte und Namen; nichts muss geladen werden.
5. **Raw prüfen** (`check_raw`) – leere, veraltete oder stark geschrumpfte Tabellen stoppen den Lauf; der Mart behält
   dann den Stand des letzten Laufs.
6. **Mart** (`load_mart`) – `mart.usp_load_mart` lädt alle Mart-Tabellen in einer Transaktion neu.
7. **Mart prüfen** (`check_mart`) – Abgleich mit Staging (Bestellungen, Beträge, Besuche, Werbekosten) und fehlende Verknüpfungen.

```
run_woocommerce → run_ga4 → run_gsc → check_raw → load_mart → check_mart
```

Details: [docs/daily_run_guide.md](docs/daily_run_guide.md)

## Datenquellen und Ladestrategie

Jede Quelle wird anders geladen, weil sich ihre Daten unterschiedlich verhalten:

| Quelle | Schnittstelle | Was pro Lauf geladen wird | Warum so |
|---|---|---|---|
| WooCommerce | REST API, 100 Datensätze pro Seite | alle Bestellungen (inkl. Positionen und Attribution), Produkte, Kategorien | Bestellungen ändern sich nachträglich (Status, Erstattung); bei diesem Volumen ist „alles neu“ einfacher und sicherer als Änderungsabfragen |
| Google Analytics 4 | GA4 Data API | 6 Tagesberichte seit 2025-11-01 (Traffic, Events, Landingpages, Seitenaufrufe, Zielgruppe, Google-Ads-Kosten) | GA4 korrigiert Werte der letzten Tage nachträglich; ein vollständiger Abruf übernimmt diese Korrekturen automatisch |
| Google Search Console | Search Console API, 25.000 Zeilen pro Seite | Suchleistung der letzten 16 Monate (API-Grenze) | dieselbe Begründung; Daten älter als 16 Monate liegen weiterhin in den Tagesdateien im Data Lake |

Die Search Console war im Konzept nicht vorgesehen und wurde ergänzt: Sie zeigt die Suchbegriffe, die GA4 nicht
liefert. Sie nutzt dasselbe Google-Dienstkonto wie GA4 – ohne zusätzlichen Dienst oder Kosten.

## Zuverlässigkeit: Was passiert, wenn …

| Situation | Verhalten heute |
|---|---|
| eine API antwortet mit einem Fehler | Function bricht ab, Data Factory startet nicht; die Tabellen behalten den Stand des letzten Laufs. Nächster Versuch: nächster Timer oder manueller Start |
| die Datenbank pausiert (serverless) | erster Kopierschritt jeder Pipeline wiederholt bis zu 2-mal nach 60 s, bis sie aufgewacht ist |
| ein Lauf am selben Tag wiederholt wird | Tagesdatei wird überschrieben, Raw-Tabellen werden geleert und neu geladen → **keine Duplikate** |
| ein Kopierschritt mittendrin scheitert | ⚠️ die betroffene Raw-Tabelle kann bis zum nächsten erfolgreichen Lauf leer oder unvollständig sein; der Mart wird nicht neu geladen und behält den Stand des letzten Laufs |
| Rohdaten unvollständig sind (leer, veraltet, > 10 % weniger Zeilen) | `check_raw` bricht ab, der Mart behält den Stand des letzten Laufs |
| der Mart nicht zu Staging passt | `check_mart` bricht ab; Ergebnis in `dq.check_results` |
| die Mart-Ladeprozedur scheitert | Transaktion wird zurückgerollt; der Mart behält den vorherigen Stand |
| alte Daten neu geladen werden sollen | jede Tagesdatei bleibt im Data Lake; jeder Tag lässt sich mit seinem `load_date` erneut laden |

## Datenmodell (Mart)

Sternschema in Azure SQL, Stufe 1 (Verkäufe, Kanäle, Web-Traffic, Werbekosten):

| Tabelle | Eine Zeile = | Schlüssel |
|---|---|---|
| `dim_date` | ein Kalendertag | `date_key` (JJJJMMTT) |
| `dim_channel` | ein Marketingkanal, benannt wie die GA4-Kanalgruppen (Direct, Organic Search, Paid Search, …) | feste Nummer |
| `dim_campaign` | eine Google-Ads-Kampagne | Kampagnen-ID |
| `dim_category` | eine Kategorie (Haupt- und Unterkategorie flach) | WooCommerce-ID |
| `dim_product` | ein Produkt, mit Hauptkategorie | WooCommerce-ID |
| `dim_customer` | ein Kunde (= eine Rechnungs-E-Mail), nummeriert 1, 2, 3 … nach der ersten Bestellung | fortlaufende Nummer |
| `fact_orders` | eine Bestellung (alle Status, `is_sale` markiert Verkäufe) | Bestellnummer |
| `fact_order_items` | eine Bestellposition | Positions-ID |
| `fact_web_daily` | ein Tag pro Kanal (GA4-Besuche) | Tag + Kanal |
| `fact_ad_spend_daily` | ein Tag pro Kampagne (Kosten, Klicks, Impressionen) | Tag + Kampagne |
| `fact_search_daily` | ein Tag pro Google-Suchtyp (Search Console: Klicks, Impressionen, Position) | Tag + Suchtyp |
| `fact_landing_page_daily` | ein Tag pro Einstiegsseite (Besuche aus GA4, Verkäufe aus WooCommerce) | Tag + Seite |
| `dim_funnel_step` | ein Schritt des Kauf-Funnels (Besuch → Warenkorb → Checkout → Bestellung) | feste Nummer = Reihenfolge |
| `fact_funnel_daily` | ein Tag pro Kanal und Funnel-Schritt (Sitzungen aus GA4, Bestellungen aus WooCommerce) | Tag + Kanal + Schritt |
| `fact_operating_costs` | ein Kostenbeleg pro Monat (Software, Verpackung, Ausstattung, Sonstiges) | Beleg + Monat |
| `fact_email_campaigns` | ein Newsletter mit E-Mail-Funnel (versendet, geöffnet, geklickt aus MailPoet; Besuche aus GA4; Bestellungen aus WooCommerce) | Kampagnen-Slug |
| `fact_stock_daily` | ein Produkt oder eine Variante im Shop an einem Tag (Bestand, Einkaufspreis, Verkaufspreis); behält seine Historie | Tag + Produkt + Variante |

Bestellungen und Besuche teilen sich `dim_date` und `dim_channel`: Beide werden erst pro Tag und Kanal summiert und
dann verglichen. Ein direkter Join würde jede Bestellung pro Besuchszeile wiederholen und den Umsatz vervielfachen.

**Semantische Schicht:** Alle Geschäftsregeln – was als Verkauf zählt, wie der Umsatz berechnet wird, wer ein Kunde
ist, welche Hauptkategorie ein Produkt bekommt – werden einmal in der Ladeprozedur angewendet und mit Regel-IDs
(`BR-…`) im Datenwörterbuch dokumentiert. Die Dashboards und die KI-Agenten bauen darauf auf;
Quoten und weitere KPIs stehen an einer Stelle in `app/metrics.py`.

Alle Spalten: [Datenwörterbuch (Deutsch)](docs/data_dictionary_de.md) · [Data dictionary (English)](docs/data_dictionary.md)

## Datenqualität

Jeder Lauf prüft die Daten zweimal und schreibt jedes Ergebnis nach `dq.check_results` (über 100 Ergebnisse pro vollständigem Lauf):

| Stufe | Prüfungen | Bei einem Fehler |
|---|---|---|
| **raw** (vor dem Mart) | Tabelle nicht leer · in den letzten 30 h geladen · nicht > 10 % weniger Zeilen als im letzten Lauf · GA4/Search Console aktuell · keine doppelten Schlüssel | Lauf stoppt, Mart bleibt unverändert |
| **mart** (danach) | Bestellungen, gezahlter Betrag, Nettoumsatz, GA4-Besuche und Werbekosten: Staging = Mart · jede Faktenzeile hat ihre Partner (Produkt, Kunde, Kanal, Kampagne, Tag, Bestellung) · Zeilen auf „unbekannt“ · Bestellungen ohne MwSt. · Paid-Bestellungen ohne Kampagne · neue GA4-Kanäle | Lauf wird als fehlgeschlagen markiert |

Doppelte und leere Schlüssel werden nur dort geprüft, wo kein Primärschlüssel sie verhindert. Schon der erste Lauf
fand zwei echte Auffälligkeiten: eine Bestellung mit 2 Cent Rundungsdifferenz (MwSt. wird pro Position gerundet) und
3 Positionen mit gelöschten Produkten. Alle Prüfungen und Grenzwerte: [Datenwörterbuch](docs/data_dictionary_de.md#schema-dq--datenqualität)

## Designentscheidungen

Die wichtigsten; alle Entscheidungen mit Status: [docs/decisions.md](docs/decisions.md) (Englisch).

| Entscheidung | Warum | Nachteil | Überdenken, wenn … |
|---|---|---|---|
| **Full Refresh** statt inkrementell | kleines Volumen; Korrekturen der Quellen kommen automatisch an; Wiederholung ohne Duplikate | jeder Lauf lädt alles erneut | Laufzeit oder API-Limits spürbar werden |
| **Rohdaten zuerst als Datei** im Data Lake | jeder Tag ist erhalten und erneut ladbar | zusätzlicher Schritt gegenüber direktem Laden in SQL | – |
| **JSON** statt Parquet | so, wie die APIs liefern; im Portal lesbar; kleine Dateien | größer und langsamer zu lesen als Parquet | Dateien groß werden |
| **Data Factory** für das Laden in SQL | Monitoring, Wiederholungen und Verbindungen ohne eigenen Code | zwei Orchestrierungsorte (Function und Data Factory) | die Pipelines komplexer werden oder Kosten steigen |
| **Staging als Views, Mart als Tabellen** | Bereinigung ohne Speicher; die App liest fertige Tabellen | Views werden bei jedem Lesen neu berechnet | Staging-Abfragen langsam werden |
| **Stored Procedure** statt dbt | keine weitere Software; eine Prozedur, eine Transaktion | Tests und Abhängigkeiten selbst gebaut (`dq`) statt eingebaut wie bei dbt | mehr Modelle und Tests dazukommen |
| **Prüfungen als Schranke vor dem Mart** | fehlerhafte Rohdaten überschreiben nie einen korrekten Mart | bei einem Fehlalarm bleibt der Mart einen Tag alt | Grenzwerte zu oft falsch anschlagen |
| **Azure SQL serverless** | pausiert bei Nichtnutzung und kostet dann nur Speicher | erster Zugriff dauert länger (Retries nötig) | regelmäßig tagsüber Abfragen laufen |
| **Managed Identity** statt Schlüssel | keine Passwörter zu verwalten oder zu verlieren | Rollen müssen sauber vergeben werden | – |

## Sicherheit und Datenschutz

- **Anmeldung ohne Schlüssel:** Function App (zu Data Lake, Key Vault, Data Factory) und Data Factory (zu Data Lake,
  Datenbank) nutzen Managed Identities; das Speicherkonto der Function App erlaubt keine Zugriffsschlüssel.
- **API-Schlüssel** (WooCommerce, Google) liegen im Key Vault und werden über Key-Vault-Referenzen gelesen.
- **Datensparsamkeit:** Zahlungsdaten, Klick-IDs, Straße und Telefonnummer werden schon bei der Extraktion
  weggelassen.
- **Pseudonymisierung:** Im Mart erscheinen Kunden nur als Nummer, ohne E-Mail, Name oder Adresse.
- **Öffentliches Repository:** keine Zugangsdaten im Code; `.env` und Terraform-State sind ausgeschlossen.

## Betrieb und Monitoring

| Frage | Wo die Antwort steht |
|---|---|
| Lief die Extraktion heute? | Application Insights (Logs der Function; Alarm *Failure Anomalies*) |
| Welche Pipeline, welcher Schritt ist gescheitert? | Data Factory → Überwachen |
| Wie viele Zeilen wurden geladen? | Function-Log (Anzahl pro Quelle), Data Factory (Zeilen pro Kopierschritt), `dq.row_count_history` |
| Sind die Daten vollständig und stimmig? | `dq.check_results` – Ergebnis jeder Prüfung mit Data-Factory-Lauf-ID |
| Wie lade ich einen Tag erneut? | [daily_run_guide.md](docs/daily_run_guide.md) – manueller Start mit `load_date` |
| Wie kommen Rechnungen (DHL, Betriebskosten) in den Mart? | [invoice_costs_guide.md](docs/invoice_costs_guide.md) – vom PDF bis in den Mart |
| Wer merkt einen Fehlschlag? | E-Mail-Alarm (Azure Monitor, stündlich), sobald ein Lauf von `pl_daily_load` fehlschlägt – auch durch eine Prüfung mit `error` |

## Bekannte Grenzen

Bewusst offen gelegt – sie sind Teil der [Roadmap](#roadmap):

- **Keine automatisierten Tests für den Python-Code** – die Daten selbst werden bei jedem Lauf geprüft.
- **Conversion-Rate pro Kanal nur ungefähr:** Bestellungen ohne Herkunft landen auf *Unassigned*, GA4
  zählt dieselben Besuche als Direct oder Organic Search. Die Rate gesamt ist verlässlich.
- **ROAS ist ein Mindestwert:** Bestellungen über *Cross-network* (Performance Max außerhalb der Suche) tragen keine
  Kampagnen-ID.
- **Keine Wiederholungen bei API-Fehlern** in Python (nur Timeouts) – ein kurzer Fehler der Quelle lässt den ganzen
  Lauf scheitern.
- **Raw-Laden ist nicht atomar:** Tabelle leeren und neu laden sind getrennte Schritte.
- **Deployment manuell**, kein CI/CD.
- **Terraform** verwaltet nur Key Vault und Rollen, der State liegt lokal.
- **Kosten nicht gemessen:** das Budget von rund 10 €/Monat ist ein Zielwert.

## Technologien

**Umgesetzt:** Python · Azure Functions (Flex Consumption) · Azure Data Lake Storage Gen2 · Azure Data Factory ·
Azure SQL Database (serverless) · Azure Key Vault · Application Insights · Terraform · Streamlit

**Geplant:** Claude API · Docker, Azure Container Apps · GitHub Actions

## Struktur

| Ordner | Inhalt | Anleitung |
|---|---|---|
| `function_app/` | Azure Function (Python): Timer, Extraktion pro Quelle (`extract/`), Start von Data Factory | [function_app_guide.md](docs/function_app_guide.md) |
| `adf/` | Data-Factory-Pipelines, Datasets, verknüpfte Dienste als JSON (Git-Integration) | [pipeline_guide.md](docs/pipeline_guide.md) |
| `sql/` | SQL in Ausführungsreihenfolge: Schemas (`01`), Raw (`02`), Staging (`03`), Mart-Tabellen (`04`), Mart-Ladeprozedur (`05`), Datenqualitätsprüfungen (`06`) | [table_design.md](docs/table_design.md) |
| `infra/` | Terraform: Key Vault, Rollen der Managed Identities | [terraform_guide.md](docs/terraform_guide.md) |
| `docs/` | Anleitungen, Datenwörterbuch, [Projektlog](docs/project_log.md) | [daily_run_guide.md](docs/daily_run_guide.md) |

Zugangsdaten stehen lokal in `.env` (nicht im Repository); `.env.example` ist die Vorlage.

## Roadmap

**Phase 1 – Konzeption:** ✅ abgeschlossen

**Phase 2 – Umsetzung**

- ✅ Tägliche Ladestrecke bis Raw und Staging automatisiert in Azure (2026-12-06)
- ✅ Key Vault, Managed Identity, Speicherkonto ohne Zugriffsschlüssel, Terraform (2026-12-06/07)
- ✅ Mart Stufe 1 (Verkäufe): Tabellen, Ladeprozedur, Datenwörterbuch (2026-12-07)
- ✅ Datenqualitätsprüfungen und Mart-Laden automatisch in `pl_daily_load` (2026-12-08)
- ✅ E-Mail-Alarm bei fehlgeschlagener Pipeline, per Terraform (2026-12-08)
- ✅ Web-Traffic und Werbekosten im Mart: Conversion-Rate und ROAS (2026-12-08)
- ✅ Mart Stufe 2 (Kosten): Einkaufspreise aus WooCommerce, DHL-Versandkosten aus den Monatsrechnungen (2026-12-11)
- ✅ Retouren aus den WooCommerce-Erstattungen (2026-12-17)
- ✅ Search-Console-Summen, Betriebskosten und Landingpages im Mart (2026-12-19)
- ✅ Kauf-Funnel und E-Mail-Funnel im Mart (2026-12-25)
- ✅ Täglicher Bestand pro Produkt und Variante im Mart (2026-12-25)
- ✅ Laden einmal pro Woche statt täglich, etwa 85 % weniger Kosten (2026-12-27)
- ✅ Fünf Dashboards in Streamlit, Design vorher in Power BI getestet ([App](app/README.md), 2026-12-25)
- ⏳ KI-Agenten in derselben App: Analytics-Agent gebaut, Claude API noch nicht verbunden ([Plan](docs/agent_platform_plan.md))

**Danach – Zuverlässigkeit und Betrieb**

- Wiederholungen mit Wartezeit bei API-Fehlern
- Automatisierte Tests für den Python-Code
- Terraform für alle Ressourcen, State in Azure
- CI/CD mit GitHub Actions
- Gemessene Monatskosten pro Dienst
