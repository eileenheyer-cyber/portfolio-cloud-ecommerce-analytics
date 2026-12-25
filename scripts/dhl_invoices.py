"""DHL invoices (PDF) -> one CSV, one row per parcel or flat fee -> Data Lake raw/dhl/.

Runs on the Mac: the PDFs (address, IBAN) never leave it, only the lines below.
Usage:  scripts/.venv/bin/python scripts/dhl_invoices.py [--no-upload]
"""

import csv
import pathlib
import re
import subprocess
import sys
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

import pypdf

# ---------- Settings ----------

REPO = pathlib.Path(__file__).resolve().parent.parent
OUT_FILE = REPO / "data" / "dhl" / "dhl_parcels.csv"         # local copy, gitignored
STORAGE_ACCOUNT = "stluandlalake"
LAKE_PATH = "dhl/dhl_parcels.csv"                            # in container raw
COLUMNS = ["invoice_number", "dropoff_date", "product", "is_parcel", "net_amount", "vat_amount"]
VAT_RATES = {"C1": 0.19}                                    # "C1 - voller Steuersatz 19 %"; unknown code -> stop

AMOUNT = r"\d{1,3}(?:\.\d{3})*,\d{2}"                        # German format, e.g. 1.234,56
LINE_END = re.compile(rf"({AMOUNT})\s+({AMOUNT})\s*$")      # unit price + total price
PARCEL_PRODUCTS = ("DHL PAKET", "DHL RETOURE Online")       # base products = 1 parcel each
NOISE = re.compile(r"^(Anzahl|\d+\s*$|Einlieferungs|datum|Blatt-Nr|ICR-Nr|Produkt / Service|Kz\.|"
                   r"Einzelpreis|Gesamtpreis|in EUR|\s*in kg|Rechnung|Seite|Kundennummer|"
                   r"\d{10}\s*$|\d{2}\.\d{2}\.\d{4}\s*$)")       # table headers and page headers


# ---------- Helpers ----------

def load_env():
    # Read KEY=value lines of the repo's .env (no extra package needed)
    env = {}
    for line in (REPO / ".env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip('"')
    return env


def to_decimal(text):
    return float(text.replace(".", "").replace(",", "."))   # "1.234,56" -> 1234.56


def to_iso(text):
    return datetime.strptime(text, "%d.%m.%Y").strftime("%Y-%m-%d")


def header_value(lines, label):
    # Value after "label:" - same line, or the label block layout of Deutsche Post invoices
    for i, line in enumerate(lines):
        if line.startswith(label + ":"):
            value = line.split(":", 1)[1].strip()
            if value:
                return value
            block = lines[i:i + 6]                          # labels first, then values
            labels = [entry for entry in block if entry.endswith(":")]
            return block[len(labels) + labels.index(label + ":")].strip()
    raise ValueError(f"'{label}' not found")


# ---------- Parse one invoice ----------

def parse_invoice(path):
    text = "\n".join(page.extract_text() for page in pypdf.PdfReader(path).pages)
    lines = [line.rstrip() for line in text.splitlines()]

    invoice_number = header_value(lines, "Rechnungsnummer")
    invoice_date = to_iso(header_value(lines, "Rechnungsdatum"))
    total_line = next(
        line for line in lines if line.startswith("Rechnungsbetrag (ohne Umsatzsteuer)")
    )
    invoice_total = to_decimal(re.findall(AMOUNT, total_line)[0])
    vat_lines = [line for line in lines if line.startswith("Umsatzsteuer (")]   # one per VAT code
    invoice_vat = round(sum(to_decimal(re.findall(AMOUNT, line)[-1]) for line in vat_lines), 2)

    rows = []
    in_detail = in_summary = False
    dropoff = None
    buffer = ""
    for line in lines:
        # Sections: summary (only for the flat fee) and the detail lists of shipments
        if line.startswith("ZUSAMMENFASSUNG"):
            in_summary = True
            continue
        if line.startswith("Rechnungsbetrag (ohne Umsatzsteuer):"):
            in_summary = False
        if line.startswith("Aufträge "):                     # "aktueller" / "vorherige Zeiträume"
            in_detail, dropoff, icr, buffer = True, None, None, ""
            continue
        if line.startswith("Summe ("):
            in_detail = False
            continue

        # Flat fee: only in the summary, no drop-off date -> invoice date (BR-CST-07/09)
        if in_summary:
            m = re.match(rf"^(Monatspauschale.+?)\s+(\d+)\s+([A-Z]\d)\s+({AMOUNT})$", line)
            if m:
                rows.append([invoice_number, invoice_date, invoice_date, None, m[1],
                             int(m[2]), to_decimal(m[4]) / int(m[2]), to_decimal(m[4]), 0, m[3]])
            continue

        if not in_detail or NOISE.match(line):
            continue

        # Detail line, can wrap over several lines (international parcels)
        buffer = f"{buffer} {line}".strip()
        end = LINE_END.search(buffer)
        if not end:
            if buffer.count(" ") > 25:
                raise ValueError(f"{path.name}: cannot read line '{buffer[:60]}'")
            continue

        rest = buffer[:end.start()].strip()
        buffer = ""
        m = re.match(r"^(\d{2}\.\d{2}\.\d{4})\s+", rest)    # drop-off date, only on a parcel's first line
        if m:
            dropoff, icr = to_iso(m[1]), None
            rest = rest[m.end():]
        m = re.match(r"^(\d{3})\s+", rest)                  # ICR number (not on return labels)
        if m:
            icr, rest = m[1], rest[m.end():]                # surcharge lines keep the parcel's date + ICR

        # Quantity + VAT code: "<qty> ST C1" (domestic) or "[zone] C1 <qty> [weight]" (international)
        domestic = re.search(r"\s(\d+)\s+ST\s+([A-Z]\d)$", rest)
        m = domestic or re.search(r"\s([A-Z]\d)\s+(\d+)(?:\s+[\d,]+)?$", rest)
        if not m or dropoff is None:
            raise ValueError(f"{path.name}: unexpected line '{rest}'")
        quantity, vat_code = (int(m[1]), m[2]) if domestic else (int(m[2]), m[1])
        item = rest[:m.start()].strip()
        item = item if domestic else re.sub(r"\s+\d+$", "", item)   # drop zone number

        is_parcel = int(item.startswith(PARCEL_PRODUCTS))
        rows.append([invoice_number, invoice_date, dropoff, icr, item, quantity,
                     to_decimal(end[1]), to_decimal(end[2]), is_parcel, vat_code])

    # VAT per line: rate from the code, exact to 4 decimals (round to cents only in sums)
    for r in rows:
        if r[9] not in VAT_RATES:
            raise ValueError(f"{path.name}: unknown VAT code {r[9]} on '{r[4]}'")
        rate = VAT_RATES[r[9]]
        vat = round(r[7] * rate, 4)
        r += [rate, vat, round(r[7] + vat, 4)]

    # Control: VAT of the lines, rounded once like DHL (1,995 -> 2,00), must match the invoice VAT
    line_vat = Decimal(str(round(sum(r[11] for r in rows), 4))).quantize(Decimal("0.01"), ROUND_HALF_UP)
    if float(line_vat) != invoice_vat:
        raise ValueError(f"{path.name}: line VAT {line_vat} != invoice VAT {invoice_vat}")

    # Control: lines must add up to the invoice total (net)
    line_sum = round(sum(r[7] for r in rows), 2)
    if line_sum != invoice_total:
        raise ValueError(f"{path.name}: lines {line_sum} != invoice total {invoice_total}")

    # Control: parcels must match DHL's own "Anzahl Sendungen" in the detail lists
    detail_counts = re.findall(r"Anzahl Sendungen\nAnzahl Services\n(\d+)", text)
    parcels = sum(r[5] for r in rows if r[8])
    if detail_counts and parcels != sum(int(c) for c in detail_counts):
        raise ValueError(f"{path.name}: {parcels} parcels != DHL count {detail_counts}")

    return rows


# ---------- Invoice lines -> one row per parcel ----------

def to_parcels(rows):
    parcels, group, group_key = [], [], None
    for r in rows:
        if r[4].startswith("Monatspauschale"):              # flat fee: own row, not a parcel
            parcels.append([r[0], r[2], r[4], False, r[7], r[11]])
        elif r[8]:                                          # parcel line: quantity 2 -> 2 rows
            group = [[r[0], r[2], r[4], True, r[6], round(r[6] * r[10], 4)] for _ in range(r[5])]
            group_key = (r[2], r[3])                        # drop-off date + ICR of these parcels
            parcels += group
        elif (r[2], r[3]) != group_key:                     # late charge, parcel on an earlier invoice: own row
            parcels.append([r[0], r[2], r[4], False, r[7], r[11]])
        else:                                               # surcharge: add to each parcel above
            if r[5] != len(group):
                raise ValueError(f"{r[0]}: '{r[4]}' quantity {r[5]} != {len(group)} parcels")
            for p in group:
                p[4] = round(p[4] + r[6], 2)
                p[5] = round(p[5] + r[6] * r[10], 4)
    return parcels


# ---------- Main ----------

def main():
    folder = pathlib.Path(load_env()["DHL_INVOICE_DIR"])
    rows, seen = [], set()
    for pdf in sorted(folder.rglob("*.pdf")):          # also year/quarter subfolders
        invoice_rows = parse_invoice(pdf)
        if invoice_rows[0][0] in seen:                      # same invoice saved twice
            print(f"skipped duplicate {pdf.name}")
            continue
        seen.add(invoice_rows[0][0])
        rows += to_parcels(invoice_rows)

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    net, vat = sum(r[4] for r in rows), sum(r[5] for r in rows)
    print(f"{len(seen)} invoices, {len(rows)} rows, net {net:.2f} + VAT {vat:.2f} = {net + vat:.2f} EUR -> {OUT_FILE}")

    if "--no-upload" in sys.argv:
        return
    subprocess.run(["az", "storage", "blob", "upload", "--auth-mode", "login",
                    "--account-name", STORAGE_ACCOUNT, "--container-name", "raw",
                    "--name", LAKE_PATH, "--file", str(OUT_FILE), "--overwrite", "--no-progress", "--only-show-errors", "--output", "none"],
                   check=True)
    print(f"uploaded to raw/{LAKE_PATH}")


if __name__ == "__main__":
    main()
