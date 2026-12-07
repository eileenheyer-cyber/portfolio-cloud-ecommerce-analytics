# Cloud E-Commerce Analytics

🇬🇧 [English version](README_en.md)

End-to-end Cloud-Datenpipeline auf Microsoft Azure für einen realen Online-Shop für Wohn- und Lifestyleprodukte
([luandla.de](https://luandla.de/)). Shop-, Website- und Suchdaten werden jede Nacht automatisch per API abgerufen,
im Data Lake gespeichert, in Azure SQL bereinigt und zu einem Sternschema für Power BI aufbereitet.

Portfolio-Projekt im Kurs **Cloud Programming** (IU, DLBSEPCP01_D).

**Auf einen Blick**

- Läuft seit 2026-12-06 täglich automatisch in Azure – ohne manuellen Schritt
- 3 Datenquellen, 10 JSON-Dateien pro Lauf, 13 Raw-Tabellen, 6 Mart-Tabellen
- Ein Lauf dauert rund 7 Minuten (Extraktion ca. 40 s, Laden ca. 6 min)
- Keine Passwörter oder Schlüssel im Code: Managed Identity und Key Vault

## Ziel

- **Fachlich:** Verkäufe, Website-Traffic und Google-Suche in einem gemeinsamen Datenmodell zusammenführen: Welche
  Produkte und Kategorien verkaufen sich? Über welche Kanäle kommen Besucher in den Shop? Mit welchen Suchbegriffen
  wird der Shop bei Google gefunden?
- **Technisch:** Eine Cloud-Architektur mit Azure-Diensten aufbauen – Datenspeicherung, Orchestrierung,
  Secret-Management, Monitoring und Infrastructure as Code – im Batch-Betrieb und mit einem Budget von rund 10 € pro
  Monat (Zielwert, noch nicht gemessen).

## Datenquellen

| Quelle | Schnittstelle | Inhalt |
|---|---|---|
| WooCommerce | REST API | Bestellungen, Bestellpositionen, Produkte, Kategorien (Kunden werden aus den Rechnungsdaten der Bestellungen abgeleitet) |
| Google Analytics 4 | GA4 Data API | Tägliche Berichte: Traffic nach Kanal, Events, Landingpages, Seitenaufrufe, Zielgruppe, Google-Ads-Kosten (in GA4 importiert) |
| Google Search Console | Search Console API | Suchleistung pro Tag: Suchanfragen, Seiten, Impressionen, Klicks, Klickrate, Position |

Die Search Console war im Konzept nicht vorgesehen und wurde in der Umsetzung ergänzt: Sie zeigt, mit welchen
Suchbegriffen Besucher in den Shop kommen – das deckt GA4 allein nicht ab. Sie nutzt dasselbe Google-Dienstkonto wie
GA4, also ohne zusätzlichen Dienst und ohne zusätzliche Kosten.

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
        DL[(Data Lake Gen2<br/>JSON-Dateien)]
        ADF[Data Factory<br/>pl_daily_load]
        subgraph SQL[Azure SQL Database]
            RAW[raw<br/>Tabellen]
            STG[staging<br/>Views]
            MART[mart<br/>Sternschema]
        end
        AI[Application Insights]
    end

    PBI[Power BI<br/>geplant]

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
    MART --> PBI
    FN -. Logs .-> AI
```

Das ursprüngliche Architekturkonzept aus Phase 1 liegt unter [docs/architecture.png](docs/architecture.png)
([Quelle](docs/architecture_concept.html)).

## Täglicher Ablauf

1. **03:00 UTC** – Der Timer startet die Function App (`daily_extract`).
2. **Extraktion** – Die Function liest WooCommerce, GA4 und Search Console per API und speichert die Antworten als
   JSON im Data Lake (`raw/<quelle>/<name>_<datum>.json`). Fällt eine Quelle aus, stoppt der Lauf und Data Factory
   wird nicht gestartet.
3. **Laden** – Die Function startet die Data-Factory-Pipeline `pl_daily_load`. Diese ruft nacheinander die Pipelines
   für WooCommerce, GA4 und Search Console auf; jede leert ihre Raw-Tabellen und lädt die Dateien des Tages neu.
4. **Bereinigen** – Die Staging-Views (Typen, leere Werte, Namen) werden beim Lesen berechnet, es muss nichts geladen
   werden.
5. **Mart** – Die Stored Procedure `mart.usp_load_mart` lädt das Sternschema komplett neu, in einer Transaktion.
   *Derzeit manuell; als letzter Schritt in `pl_daily_load` geplant.*

Details: [docs/daily_run_guide.md](docs/daily_run_guide.md)

## Datenmodell (Mart)

Sternschema in Azure SQL, Stufe 1 (Verkäufe):

| Tabelle | Eine Zeile = |
|---|---|
| `dim_date` | ein Kalendertag |
| `dim_category` | eine Produktkategorie (Haupt- und Unterkategorie) |
| `dim_product` | ein Produkt, mit Hauptkategorie |
| `dim_customer` | ein Kunde, pseudonymisiert als K00001, K00002 … |
| `fact_orders` | eine Bestellung |
| `fact_order_items` | eine Bestellposition |

Alle Spalten sind im Datenwörterbuch beschrieben: [Deutsch](docs/data_dictionary_de.md) ·
[English](docs/data_dictionary.md)

## Designentscheidungen

| Entscheidung | Warum |
|---|---|
| **Full Refresh statt inkrementell** – jeder Lauf lädt alle Daten neu | Kleine Datenmengen (39 Bestellungen, 67 Produkte); einfach, und ein wiederholter Lauf liefert dasselbe Ergebnis. Bei größeren Datenmengen wäre inkrementelles Laden der nächste Schritt. |
| **Rohdaten zuerst als Datei im Data Lake** | Jeder Tag ist als JSON erhalten; Tabellen lassen sich jederzeit aus den Dateien neu laden. |
| **Staging als Views, Mart als Tabellen** | Bereinigung ohne zusätzlichen Speicher; Power BI liest schnelle, fertige Tabellen. |
| **Mart in einer Transaktion** | Power BI sieht nie eine halb geladene Tabelle; bei einem Fehler bleibt der alte Stand. |
| **Wiederholungen beim ersten Kopierschritt** (2 × nach 60 s) | Die serverlose Datenbank pausiert bei Nichtnutzung, um Kosten zu sparen; der erste Zugriff weckt sie auf. |
| **Keine Schlüssel im Code** | Function App (zu Data Lake, Key Vault, Data Factory) und Data Factory (zu Data Lake, Datenbank) melden sich per Managed Identity an; API-Schlüssel liegen im Key Vault; das Speicherkonto der Function App erlaubt keine Zugriffsschlüssel. |
| **Datensparsamkeit** | Zahlungsdaten, Klick-IDs, Straße und Telefonnummer werden schon bei der Extraktion weggelassen; im Mart erscheinen Kunden nur als Nummer, ohne E-Mail, Name oder Adresse. |
| **Semantische Schicht: Geschäftsregeln an einem Ort** | Alle Geschäftsregeln – z. B. was als Verkauf zählt, wie der Umsatz berechnet wird, wer ein Kunde ist, welche Hauptkategorie ein Produkt bekommt – werden einmal in der Mart-Ladeprozedur angewendet und mit Regel-IDs (`BR-…`) im Datenwörterbuch dokumentiert. Power BI und ein späterer KI-Agent nutzen dieselben Definitionen, statt sie pro Bericht neu zu berechnen. Ein semantisches Modell in Power BI (Measures) ist geplant. |

## Technologien

**Umgesetzt:** Python · Azure Functions (Flex Consumption) · Azure Data Lake Storage Gen2 · Azure Data Factory ·
Azure SQL Database (serverless) · Azure Key Vault · Application Insights (Azure Monitor) · Terraform

**Geplant:** Power BI · GitHub Actions (bisher wird manuell deployt)

## Struktur

| Ordner | Inhalt | Anleitung |
|---|---|---|
| `function_app/` | Azure Function (Python): Timer, Extraktion pro Quelle (`extract/`), Start von Data Factory | [function_app_guide.md](docs/function_app_guide.md) |
| `adf/` | Data-Factory-Pipelines, Datasets und verknüpfte Dienste als JSON (per Git-Integration aus dem Portal) | [pipeline_guide.md](docs/pipeline_guide.md) |
| `sql/` | SQL-Skripte in Ausführungsreihenfolge: Schemas (`01`), Raw-Tabellen (`02`), Staging-Views (`03`), Mart-Tabellen (`04`), Mart-Ladeprozedur (`05`) | [table_design.md](docs/table_design.md) |
| `infra/` | Terraform: Key Vault und Rollen der Managed Identities; die übrigen Ressourcen werden bisher nur gelesen | [terraform_guide.md](docs/terraform_guide.md) |
| `docs/` | Anleitungen, Datenwörterbuch, [Projektlog](docs/project_log.md) | [daily_run_guide.md](docs/daily_run_guide.md) |

Zugangsdaten stehen lokal in `.env` (nicht im Repository); `.env.example` ist die Vorlage.

## Roadmap

- **Phase 1 – Konzeption:** ✅ abgeschlossen
- **Phase 2 – Umsetzung:**
  - ✅ Tägliche Ladestrecke bis Raw und Staging läuft automatisiert in Azure (seit 2026-12-06)
  - ✅ Key Vault, Managed Identity, Speicherkonto ohne Zugriffsschlüssel, Terraform
  - ✅ Mart Stufe 1 (Verkäufe): Tabellen, Ladeprozedur, Datenwörterbuch (2026-12-07)
  - ⏳ Mart-Ladeprozedur als letzter Schritt in `pl_daily_load`
  - ⏳ E-Mail-Alarm, wenn `pl_daily_load` fehlschlägt
  - ⏳ Mart Stufe 2 (Kosten): Einkaufspreise aus WooCommerce, DHL-Versandkosten aus den Monatsrechnungen
  - ⏳ Power BI-Bericht
- **Danach:**
  - Terraform übernimmt alle Ressourcen, State in Azure statt lokal
  - CI/CD mit GitHub Actions
  - Wöchentlicher statt täglicher Lauf, sobald die Testphase vorbei ist
  - Gemessene Monatskosten pro Dienst
