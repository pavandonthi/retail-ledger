"""Read the pinned UCI workbook and stream typed rows with their source location."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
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


@dataclass(frozen=True, slots=True)
class SourceRow:
    workbook_sha256: str
    sheet_name: str
    excel_row: int
    invoice: str
    stock_code: str
    description: str | None
    quantity: int
    invoice_date: datetime
    price: Decimal
    customer_id: str | None
    country: str


@contextmanager
def open_source_workbook(archive_path: Path):
    """Check both fingerprints before opening the workbook in read-only mode."""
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
        yield workbook
    finally:
        workbook.close()


def iter_worksheet_rows(sheet):
    """Yield physical row numbers and values, skipping entirely blank rows."""
    rows = sheet.values
    header = next(rows, ())
    if header != HEADERS:
        raise ValueError(f"{sheet.title}: unexpected headers: {header}")
    for excel_row, values in enumerate(rows, start=2):
        if any(value is not None for value in values):
            yield excel_row, values


def iter_source_rows(archive_path: Path) -> Iterator[SourceRow]:
    """Yield every populated row from both sheets in workbook order."""
    with open_source_workbook(archive_path) as workbook:
        for sheet in workbook:
            for excel_row, values in iter_worksheet_rows(sheet):
                invoice, stock_code, description, quantity, stamp, price, customer, country = values
                yield SourceRow(
                    workbook_sha256=WORKBOOK_SHA256,
                    sheet_name=sheet.title,
                    excel_row=excel_row,
                    invoice=str(invoice),
                    stock_code=str(stock_code),
                    description=description,
                    quantity=quantity,
                    invoice_date=stamp,
                    price=Decimal(str(price)),
                    customer_id=str(customer) if customer is not None else None,
                    country=country,
                )
