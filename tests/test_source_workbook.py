from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from openpyxl import Workbook

import source_workbook


class SourceRowsTest(TestCase):
    def setUp(self):
        workbook = Workbook()
        first = workbook.active
        first.title, second_name = source_workbook.SHEET_ROWS
        second = workbook.create_sheet(second_name)
        for sheet in (first, second):
            sheet.append(source_workbook.HEADERS)
        self.stamp = datetime(2010, 12, 1, 8, 26)
        line = ["000123", "00123A", None, 2, self.stamp, 1.235, None, "United Kingdom"]
        first.append(line)
        first.append([])
        first.append(line)
        second.append(["C000123", 123, "Synthetic item", -1, self.stamp, 1.235, "0009", "France"])
        member = BytesIO()
        workbook.save(member)
        workbook.close()
        self.workbook_bytes = member.getvalue()
        archive_buffer = BytesIO()
        with ZipFile(archive_buffer, "w") as archive:
            archive.writestr(source_workbook.WORKBOOK_NAME, self.workbook_bytes)
        self.archive_bytes = archive_buffer.getvalue()

    def test_streams_both_sheets_and_preserves_source_locations(self):
        workbook_hash = sha256(self.workbook_bytes).hexdigest()
        with (
            patch.object(Path, "open", return_value=BytesIO(self.archive_bytes)),
            patch.object(source_workbook, "ARCHIVE_SHA256", sha256(self.archive_bytes).hexdigest()),
            patch.object(source_workbook, "WORKBOOK_SHA256", workbook_hash),
        ):
            rows = list(source_workbook.iter_source_rows(Path("synthetic.zip")))

        self.assertEqual(
            [(row.sheet_name, row.excel_row) for row in rows],
            [("Year 2009-2010", 2), ("Year 2009-2010", 4), ("Year 2010-2011", 2)],
        )
        self.assertTrue(all(row.workbook_sha256 == workbook_hash for row in rows))
        first, repeated, credit = rows
        self.assertEqual((first.invoice, first.stock_code), ("000123", "00123A"))
        self.assertEqual((first.description, first.customer_id), (None, None))
        self.assertEqual((first.invoice_date, first.price), (self.stamp, Decimal("1.235")))
        self.assertEqual(repeated.price, first.price)
        self.assertEqual((credit.invoice, credit.stock_code, credit.customer_id), ("C000123", "123", "0009"))
        self.assertEqual(credit.quantity, -1)

    def test_rejects_modified_archive_before_opening_zip(self):
        with (
            patch.object(Path, "open", return_value=BytesIO(self.archive_bytes + b"changed")),
            patch.object(source_workbook, "ZipFile") as open_zip,
            self.assertRaisesRegex(ValueError, "Archive SHA-256 mismatch"),
        ):
            next(source_workbook.iter_source_rows(Path("modified.zip")))
        open_zip.assert_not_called()
