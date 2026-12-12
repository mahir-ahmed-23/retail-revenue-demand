"""Extract only the fields needed to audit the two time partitions of UCI Online Retail II."""

import csv
import hashlib
import io
import sys
import zipfile
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data/raw/online_retail_II.zip"
SHA256 = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"


def extract():
    if not ARCHIVE.exists():
        from urllib.request import urlopen

        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(URL, timeout=120) as resp:
            raw = resp.read()
        if hashlib.sha256(raw).hexdigest() != SHA256:
            sys.exit(
                "The archive hash has changed. Review the new release before importing."
            )
        ARCHIVE.write_bytes(raw)
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        sys.exit("Archive checksum mismatch")
    with zipfile.ZipFile(ARCHIVE) as z:
        book = openpyxl.load_workbook(
            io.BytesIO(z.read("online_retail_II.xlsx")), read_only=True, data_only=True
        )
    path = ARCHIVE.with_name("lines.csv")
    part = path.with_suffix(".part")
    try:
        with part.open("w", encoding="utf8", newline="") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(
                ["sheet", "invoice", "sku", "product", "qty", "day", "price", "country"]
            )
            for i, sheet in enumerate(book, 1):
                rows = sheet.iter_rows(values_only=True)
                if tuple(next(rows)) != (
                    "Invoice",
                    "StockCode",
                    "Description",
                    "Quantity",
                    "InvoiceDate",
                    "Price",
                    "Customer ID",
                    "Country",
                ):
                    raise ValueError("Unexpected upstream table header")
                for inv, sku, desc, qty, dt, price, _, country in rows:
                    out.writerow(
                        (i, inv, sku, desc, qty, dt.date().isoformat(), price, country)
                    )
                print("Read", sheet.title, flush=True)
        part.replace(path)
    finally:
        book.close()
        part.unlink(missing_ok=True)


if __name__ == "__main__":
    extract()
