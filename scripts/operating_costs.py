"""Operating costs (software, packaging, equipment, other) -> one CSV -> Data Lake raw/costs/.

Runs on the Mac. Reads the accounting agent's register (never the PDFs, never writes to it)
and a short list of costs without an invoice. Only checked invoices are used.
Not loaded, because the mart already has them: goods (COGS), DHL, ads, payment fees.
Usage:  scripts/.venv/bin/python scripts/operating_costs.py [--no-upload]
"""

import csv
import pathlib
import subprocess
import sys
from datetime import date, datetime

# ---------- Settings ----------

REPO = pathlib.Path(__file__).resolve().parent.parent
REGISTER = pathlib.Path.home() / "Desktop" / "luandla" / "01_Finanzen" / "Register" / "Register_Export.csv"
FOLDER = REPO / "data" / "costs"                             # local only, gitignored
MANUAL_FILE = FOLDER / "manual_costs.csv"                    # costs without an invoice, filled in by hand
RULES_FILE = FOLDER / "cost_rules.csv"                       # per supplier: category, months to spread
EXCLUDED_FILE = FOLDER / "excluded_costs.csv"                # register documents that must not count, with the reason
OUT_FILE = FOLDER / "operating_costs.csv"
STORAGE_ACCOUNT = "stluandlalake"
LAKE_PATH = "costs/operating_costs.csv"                      # in container raw

COLUMNS = ["document_id", "invoice_date", "supplier", "invoice_number", "category",
           "net_amount", "vat_amount", "spread_months"]
MANUAL_COLUMNS = ["date", "supplier", "category", "net", "vat", "spread_months", "note"]
RULES_COLUMNS = ["supplier", "category", "spread_months"]
EXCLUDED_COLUMNS = ["document_id", "reason"]

CATEGORIES = ("software", "packaging", "equipment", "other")
REGISTER_FOLDERS = {"Software_Dienstleistungen": "software", "Verpackung": "packaging", "Sonstiges": "other"}
ALREADY_IN_MART = ("google", "paypal", "stripe", "mollie", "klarna", "woopayments")   # ads, payment fees
TOLERANCE = 0.02                                             # net + VAT vs. gross, in EUR


# ---------- Helpers ----------

def to_amount(text):
    # "1.234,56" or "1234.56" -> 1234.56
    text = text.strip()
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    return round(float(text), 2)


def to_months(text):
    months = int(text or 1)
    if not 1 <= months <= 12:
        raise ValueError(f"spread_months must be 1 to 12, not {months}")
    return months


def to_category(text):
    category = text.strip().lower()
    if category not in CATEGORIES:
        raise ValueError(f"category '{text}' is not one of {', '.join(CATEGORIES)}")
    return category


def read_csv(path):
    # Comma or semicolon (German Excel), with or without BOM
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    delimiter = ";" if lines[0].count(";") > lines[0].count(",") else ","
    return list(csv.DictReader(lines, delimiter=delimiter))


def create_if_missing(path, columns):
    if not path.exists():
        path.write_text(";".join(columns) + "\n", encoding="utf-8-sig")
        print(f"created empty {path.relative_to(REPO)}")


# ---------- Register -> cost rows ----------

def read_register(records, rules, excluded):
    rows, skipped, seen = [], [], set()

    for r in records:
        parts = r["Vorschlag Ordner"].split("/")             # 01_Finanzen/2025/Q4/Ausgaben/Verpackung
        if len(parts) < 5 or parts[3] != "Ausgaben" or parts[4] not in REGISTER_FOLDERS:
            continue                                         # income, goods, DHL: not an operating cost
        if r["Status"] == "Kein Beleg":
            continue                                         # marked by hand as not an invoice
        if r["Duplikat"] == "ja" and r["Status"] != "Abgelegt":
            continue                                         # duplicate; once checked and filed, it counts

        supplier = r["Partner"].strip()
        name = f"{r['Dokument-ID']} {supplier or '(no supplier)'}"

        if r["Dokument-ID"] in excluded:
            skipped.append(f"{name}: excluded by hand ({excluded[r['Dokument-ID']]})")
            continue
        if any(word in supplier.lower() for word in ALREADY_IN_MART):
            skipped.append(f"{name}: already in the mart (ads or payment fees)")
            continue
        if r["Status"] != "Abgelegt":
            skipped.append(f"{name}: not checked yet (status {r['Status']})")
            continue
        if r["Dokumenttyp"] != "Eingangsrechnung":
            skipped.append(f"{name}: not an invoice ({r['Dokumenttyp']})")
            continue
        if r["Währung"] != "EUR":
            skipped.append(f"{name}: currency {r['Währung']}, EUR needed")
            continue

        try:
            invoice_date = date.fromisoformat(r["Rechnungsdatum"])
            net, gross = to_amount(r["Netto"]), to_amount(r["Brutto"])
            vat = to_amount(r["MwSt"] or "0")
        except ValueError:
            skipped.append(f"{name}: date or amount missing")
            continue
        if not supplier:
            skipped.append(f"{name}: supplier missing")
            continue
        if abs(net + vat - gross) > TOLERANCE:
            skipped.append(f"{name}: net {net} + VAT {vat} is not gross {gross}")
            continue

        number = r["Rechnungsnummer"].strip()
        if number and (supplier, number) in seen:
            skipped.append(f"{name}: invoice {number} is filed twice")
            continue
        seen.add((supplier, number))

        rule = rules.get(supplier.lower(), {})
        category = to_category(rule.get("category") or REGISTER_FOLDERS[parts[4]])
        if category == "software" and not rule:
            print(f"note: no rule for software supplier {supplier}, counted in one month "
                  f"(yearly subscription? add it to {RULES_FILE.name})")
        rows.append([r["Dokument-ID"], invoice_date.isoformat(), supplier, number,
                     category, net, vat, to_months(rule.get("spread_months"))])

    return rows, skipped


# ---------- Costs without an invoice ----------

def read_manual(records):
    rows = []
    for number, r in enumerate(records, start=1):
        if not (r["date"] or "").strip():
            continue                                         # empty line
        try:
            text = r["date"].strip()
            day = datetime.strptime(text, "%d.%m.%Y" if "." in text else "%Y-%m-%d").date()
            rows.append([f"MANUAL-{number:04d}", day.isoformat(), r["supplier"].strip(), "",
                         to_category(r["category"]), to_amount(r["net"]), to_amount(r["vat"] or "0"),
                         to_months(r["spread_months"])])
        except ValueError as error:
            raise ValueError(f"{MANUAL_FILE.name}, entry {number}: {error}") from None
    return rows


# ---------- Main ----------

def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    create_if_missing(MANUAL_FILE, MANUAL_COLUMNS)
    create_if_missing(RULES_FILE, RULES_COLUMNS)
    create_if_missing(EXCLUDED_FILE, EXCLUDED_COLUMNS)

    rules = {r["supplier"].strip().lower(): r for r in read_csv(RULES_FILE)}
    excluded = {r["document_id"].strip(): r["reason"].strip() for r in read_csv(EXCLUDED_FILE)}
    rows, skipped = read_register(read_csv(REGISTER), rules, excluded)
    rows += read_manual(read_csv(MANUAL_FILE))

    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(rows)

    print(f"{len(rows)} costs, net {sum(r[5] for r in rows):.2f} EUR -> {OUT_FILE}")
    if skipped:
        print(f"NOT loaded ({len(skipped)}):")
        for reason in skipped:
            print(f"  - {reason}")

    if "--no-upload" in sys.argv:
        return
    subprocess.run(["az", "storage", "blob", "upload", "--auth-mode", "login",
                    "--account-name", STORAGE_ACCOUNT, "--container-name", "raw",
                    "--name", LAKE_PATH, "--file", str(OUT_FILE), "--overwrite", "--no-progress",
                    "--only-show-errors", "--output", "none"], check=True)
    print(f"uploaded to raw/{LAKE_PATH}")


if __name__ == "__main__":
    main()
