import csv
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from build_deliveries import write_deliveries
from source_workbook import SourceRow


class DeliveryTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output = Path(folder.name) / "daily"
        self.sale = SourceRow(
            "fixture", "First", 2, "001", "012A", "Cup, small", 3,
            datetime(2010, 12, 3, 23, 59), Decimal("1.235"), None, "France",
        )

    def test_revisited_date_keeps_both_sheets_and_calendar_gap(self):
        later = replace(self.sale, excel_row=3, invoice_date=datetime(2010, 12, 5))
        credit = replace(self.sale, sheet_name="Second", invoice="C001", quantity=-1)
        write_deliveries(iter([self.sale, later, credit]), self.output)
        with (self.output / "manifest.csv").open(newline="", encoding="utf-8") as stream:
            first, gap, last = csv.DictReader(stream)
        self.assertEqual(first["date"], "2010-12-03")
        self.assertEqual((first["row_count"], first["signed_gbp"]), ("2", "2.470"))
        self.assertEqual(list(gap.values()), ["2010-12-04", "", "0", "0", ""])
        self.assertEqual(last["date"], "2010-12-05")
        payload = self.output / first["file"]
        self.assertEqual(first["sha256"], sha256(payload.read_bytes()).hexdigest())
        with payload.open(newline="", encoding="utf-8") as stream:
            sale, reversal = csv.DictReader(stream)
        self.assertEqual((sale["sheet_name"], reversal["sheet_name"]), ("First", "Second"))
        self.assertEqual((sale["invoice"], sale["description"]), ("001", "Cup, small"))
        self.assertEqual(reversal["excel_row"], "2")
        with self.assertRaises(FileExistsError):
            write_deliveries([later], self.output)
        self.assertEqual(first["sha256"], sha256(payload.read_bytes()).hexdigest())

    def test_interrupted_stream_can_be_retried(self):
        def interrupted():
            yield self.sale
            raise RuntimeError("interrupted")

        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            write_deliveries(interrupted(), self.output)
        self.assertFalse(self.output.exists())
        write_deliveries([self.sale], self.output)
        self.assertTrue((self.output / "manifest.csv").is_file())
