# Cloud E-Commerce Analytics

End-to-end Cloud-Datenpipeline auf Microsoft Azure für einen realen Online-Shop für Wohn- und Lifestyleprodukte ([luandla.de](https://luandla.de/)). Shop-, Website- und Suchdaten werden täglich per API abgerufen, in Azure gespeichert, bereinigt und in Power BI ausgewertet.

Portfolio-Projekt im Kurs **Cloud Programming** (IU, DLBSEPCP01_D).

## Ziel

- **Fachlich:** Verkäufe, Website-Traffic und Google-Suche in einem gemeinsamen Datenmodell zusammenführen, um Fragen wie diese zu beantworten: Welche Produkte und Kategorien verkaufen sich? Über welche Kanäle kommen Besucher in den Shop? Mit welchen Suchbegriffen wird der Shop bei Google gefunden?
- **Technisch:** Eine Cloud-Architektur mit Azure-Diensten aufbauen – Datenspeicherung, Orchestrierung, Secret-Management, Monitoring und Infrastructure as Code – im Batch-Betrieb und mit einem Budget von rund 10 € pro Monat.

## Datenquellen

| Quelle | Schnittstelle | Inhalt |
|---|---|---|
| WooCommerce | REST API | Bestellungen, Bestellpositionen, Produkte, Kategorien (Kunden werden aus den Rechnungsdaten der Bestellungen abgeleitet) |
| Google Analytics 4 | GA4 Data API | Tägliche Berichte: Traffic nach Kanal, Events, Landingpages, Seitenaufrufe, Zielgruppe, Google-Ads-Kosten (in GA4 importiert) |
| Google Search Console | Search Console API | Suchleistung pro Tag: Suchanfragen, Seiten, Impressionen, Klicks, Klickrate, Position |

## Technologien

**Umgesetzt:** Python · Azure Functions · Azure Data Lake Storage Gen2 · Azure Data Factory · Azure SQL Database (serverless) · Azure Key Vault · Application Insights (Azure Monitor) · Terraform

**Geplant:** Power BI · GitHub Actions (CI/CD – bisher wird manuell deployt)

## Architektur

![E-Commerce Cloud-Architektur – Batch-Only-Konzept](docs/architecture.png)

Architekturkonzept aus der Konzeptionsphase (Quelle: [docs/architecture_concept.html](docs/architecture_concept.html)).

**Ergänzung in der Umsetzung: Google Search Console API.** Zusätzlich zu WooCommerce und GA4 wird die Search Console als dritte Datenquelle geladen. Sie liefert die Suchleistung der Website in der Google-Suche: Suchanfragen, Seiten, Impressionen, Klicks, Klickrate und durchschnittliche Position pro Tag, Land und Gerät. Damit ergänzt sie die SEO-Sicht, die GA4 allein nicht abdeckt: welche Suchbegriffe Besucher in den Shop bringen. Der Zugriff läuft über dasselbe Google-Cloud-Dienstkonto wie bei GA4, sodass kein zusätzlicher Dienst und keine zusätzlichen Kosten entstehen.

## Struktur

- `function_app/` – Azure Function App (Python, Flex Consumption): läuft täglich um 03:00 UTC per Timer, ruft WooCommerce (Bestellungen inkl. Bestellpositionen, Produkte, Kategorien), GA4 und Google Search Console per API ab (`extract/`), speichert die Rohdaten als JSON im Data Lake (Container `raw`) und startet danach die Data-Factory-Pipeline `pl_daily_load`. API-Schlüssel kommen über Key-Vault-Referenzen, der Zugriff auf Azure läuft über die Managed Identity. Deployment manuell mit `func azure functionapp publish`.
- `adf/` – Azure Data Factory (per Git-Integration aus dem Portal gespeichert): Pipelines, Datasets und verknüpfte Dienste als JSON; `pl_daily_load` startet nacheinander die Pipelines für WooCommerce, GA4 und Search Console, die die JSON-Dateien ins Schema `raw` laden (Full Refresh: Tabelle leeren, neu laden)
- `sql/` – SQL-Skripte für Azure SQL Database, in Ausführungsreihenfolge: Schemas `raw`, `staging`, `mart` (`01`), Raw-Tabellen (`02`), Staging-Views zur Bereinigung, eine View pro Raw-Tabelle (`03`), Mart-Tabellen als Sternschema (`04`) und die Stored Procedure `mart.usp_load_mart`, die den Mart komplett neu lädt (`05`)
- `infra/` – Infrastructure as Code (Terraform, State lokal): Key Vault für die API-Schlüssel und die Rollen der Managed Identity der Function App; die übrigen Ressourcen (Function App, Data Factory, Storage) werden nur gelesen und sollen später übernommen werden
- `docs/` – Anleitungen: täglicher Ablauf und Trigger (`daily_run_guide.md`), Pipeline (`pipeline_guide.md`), Function App (`function_app_guide.md`), Terraform (`terraform_guide.md`), Tabellendesign (`table_design.md`), Datenwörterbuch des Marts ([Deutsch](docs/data_dictionary_de.md) / [English](docs/data_dictionary.md)) und Projektlog
- `.env.example` – Vorlage für die Zugangsdaten; die echten Werte stehen in `.env` (nicht im Repository)

## Datenmodell (Mart)

Sternschema in Azure SQL, Stufe 1 (Verkäufe):

- **Dimensionen:** `dim_date`, `dim_category`, `dim_product`, `dim_customer` (Kunden pseudonymisiert als K00001, K00002 …, keine E-Mail-Adressen oder Namen)
- **Fakten:** `fact_orders` (eine Zeile pro Bestellung), `fact_order_items` (eine Zeile pro Bestellposition)
- Umsatz = netto, ohne Versand, nach Rabatt; als Verkauf zählen nur abgeschlossene Bestellungen

Alle Spalten sind im [Datenwörterbuch](docs/data_dictionary_de.md) beschrieben.

## Status

- Phase 1 (Konzeption): abgeschlossen
- Phase 2 (Umsetzung): in Arbeit
  - ✅ Tägliche Ladestrecke bis zur Raw- und Staging-Schicht läuft automatisiert in Azure (seit 2026-12-06)
  - ✅ Mart Stufe 1 (Verkäufe): Tabellen und Ladeprozedur erstellt und getestet (2026-12-07)
  - ⏳ Mart-Ladeprozedur als letzter Schritt in `pl_daily_load`
  - ⏳ Mart Stufe 2: Einkaufspreise (WooCommerce COGS) und DHL-Versandkosten
  - ⏳ Power BI
  - ⏳ Alarm bei fehlgeschlagener Data-Factory-Pipeline
  - ⏳ CI/CD mit GitHub Actions
