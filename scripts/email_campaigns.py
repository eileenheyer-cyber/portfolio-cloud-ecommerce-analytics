"""MailPoet newsletter totals (sent, tracked, opened, clicked) -> one CSV -> Data Lake raw/email/.

Runs on the Mac. Reads data/email/email_stats.csv, filled in by hand from the MailPoet
statistics page (one line per newsletter, totals only: no subscriber data, BR-PRV-01).
Visits and orders per newsletter come from GA4 and WooCommerce, not from this file (D134).
Usage:  scripts/.venv/bin/python scripts/email_campaigns.py [--no-upload]
"""

import csv
import pathlib
import subprocess
import sys
from datetime import datetime

# ---------- Settings ----------

REPO = pathlib.Path(__file__).resolve().parent.parent
FOLDER = REPO / "data" / "email"                             # local only, gitignored
STATS_FILE = FOLDER / "email_stats.csv"                      # filled in by hand from MailPoet
OUT_FILE = FOLDER / "email_campaigns.csv"
STORAGE_ACCOUNT = "stluandlalake"
LAKE_PATH = "email/email_campaigns.csv"                      # in container raw

COLUMNS = ["campaign", "send_date", "sent", "tracked", "opened", "clicked"]   # tracked = sent minus "not tracked"; same in the stats file and the output


# ---------- Helpers ----------

def read_csv(path):
    # Comma or semicolon (German Excel), with or without BOM
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    delimiter = ";" if lines[0].count(";") > lines[0].count(",") else ","
    return list(csv.DictReader(lines, delimiter=delimiter))


def to_count(text, name):
    count = int((text or "").strip().replace(".", ""))       # "1.234" (German Excel) -> 1234
    if count < 0:
        raise ValueError(f"{name} must not be negative")
    return count


def to_date(text):
    text = text.strip()
    return datetime.strptime(text, "%d.%m.%Y" if "." in text else "%Y-%m-%d").date()


# ---------- Stats -> campaign rows ----------

def read_stats(records):
    rows, seen = [], set()
    for number, r in enumerate(records, start=2):            # line 1 is the header
        campaign = (r["campaign"] or "").strip().lower()
        if not campaign:
            continue                                         # empty line
        try:
            if campaign in seen:
                raise ValueError(f"campaign '{campaign}' is listed twice")
            seen.add(campaign)
            send_date = to_date(r["send_date"])
            sent, tracked, opened, clicked = (to_count(r[c], c) for c in COLUMNS[2:])
            if sent == 0:
                raise ValueError("sent is 0")
            if max(tracked, opened, clicked) > sent:
                raise ValueError(f"tracked ({tracked}), opened ({opened}) or clicked ({clicked}) is more than sent ({sent})")
        except (ValueError, KeyError) as error:
            raise ValueError(f"{STATS_FILE.name}, line {number}: {error}") from None
        if clicked > opened:
            print(f"note: {campaign} has more clicks than opens (images blocked, open not counted)")
        rows.append([campaign, send_date.isoformat(), sent, tracked, opened, clicked])
    return rows


# ---------- Main ----------

def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    if not STATS_FILE.exists():
        STATS_FILE.write_text(";".join(COLUMNS) + "\n", encoding="utf-8-sig")
        print(f"created empty {STATS_FILE.relative_to(REPO)}: fill it in, then run again")
        return

    rows = read_stats(read_csv(STATS_FILE))
    with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(rows)

    print(f"{len(rows)} newsletters, {sum(r[2] for r in rows)} sent, "
          f"{sum(r[5] for r in rows)} clicked -> {OUT_FILE}")

    if "--no-upload" in sys.argv:
        return
    subprocess.run(["az", "storage", "blob", "upload", "--auth-mode", "login",
                    "--account-name", STORAGE_ACCOUNT, "--container-name", "raw",
                    "--name", LAKE_PATH, "--file", str(OUT_FILE), "--overwrite", "--no-progress",
                    "--only-show-errors", "--output", "none"], check=True)
    print(f"uploaded to raw/{LAKE_PATH}")


if __name__ == "__main__":
    main()
