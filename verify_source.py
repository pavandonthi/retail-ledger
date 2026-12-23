"""Verify the pinned UCI Online Retail II archive without extracting it."""

import argparse
from hashlib import file_digest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ARCHIVE_SHA256 = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
WORKBOOK_SHA256 = "bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980"
WORKBOOK_NAME = "online_retail_II.xlsx"
HEADERS = (
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
)
SHEET_ROWS = {"Year 2009-2010": 525_461, "Year 2010-2011": 541_910}


def verify(archive_path: Path) -> None:
    with archive_path.open("rb") as source:
        archive_hash = file_digest(source, "sha256").hexdigest()
        if archive_hash != ARCHIVE_SHA256:
            raise ValueError(f"Archive SHA-256 mismatch: {archive_hash}")

        source.seek(0)
        with ZipFile(source) as archive:
            if archive.namelist() != [WORKBOOK_NAME]:
                raise ValueError(f"Expected a single archive member named {WORKBOOK_NAME}")
            workbook_bytes = BytesIO(archive.read(WORKBOOK_NAME))

    workbook_hash = file_digest(workbook_bytes, "sha256").hexdigest()
    if workbook_hash != WORKBOOK_SHA256:
        raise ValueError(f"Workbook SHA-256 mismatch: {workbook_hash}")
    workbook_bytes.seek(0)

    from openpyxl import load_workbook

    workbook = load_workbook(workbook_bytes, read_only=True, data_only=True)
    try:
        if workbook.sheetnames != list(SHEET_ROWS):
            raise ValueError(f"Unexpected worksheets: {workbook.sheetnames}")
        for sheet in workbook:
            rows = sheet.values
            header = next(rows, ())
            if header != HEADERS:
                raise ValueError(f"{sheet.title}: unexpected headers: {header}")
            observed = sum(1 for row in rows if any(value is not None for value in row))
            if observed != SHEET_ROWS[sheet.title]:
                raise ValueError(f"{sheet.title}: unexpected row count: {observed}")
            print(f"{sheet.title}: {observed:,} rows, headers verified")
    finally:
        workbook.close()
    print(f"Archive SHA-256:  {archive_hash}")
    print(f"Workbook SHA-256: {workbook_hash}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="Local UCI ZIP path")
    args = parser.parse_args()
    try:
        verify(args.archive)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"Source verification failed: {error}\n")


if __name__ == "__main__":
    main()
