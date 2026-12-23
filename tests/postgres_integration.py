"""Integration checks against the local warehouse, rolled back after each test."""

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from build_deliveries import write_deliveries
from load_delivery import SCHEMA, connect, load_day
from source_workbook import SourceRow


class LoadTests(TestCase):
    def setUp(self):
        self.db = self.enterContext(connect())
        self.enterContext(self.db.transaction(force_rollback=True))
        self.db.execute(SCHEMA.read_text(encoding="utf-8"))
        folder = self.enterContext(TemporaryDirectory())
        self.directory = Path(folder) / "daily"
        stamp = datetime(2099, 1, 2, 12)
        self.day = stamp.date()
        self.row = SourceRow(
            "fixture", "First", 2, "001", "012A", None, -2, stamp,
            Decimal("1.235"), None, "France",
        )
        write_deliveries([self.row], self.directory)
        self.manifest = self.directory / "manifest.csv"

    def assert_empty(self):
        for table in ("raw.invoice_lines", "raw.deliveries"):
            result = self.db.execute(
                f"SELECT count(*) FROM {table} WHERE delivery_date = %s", (self.day,)
            ).fetchone()
            self.assertEqual(result, (0,))

    def test_signed_amount_and_nulls(self):
        self.assertEqual(load_day(self.db, self.directory, self.day), 1)
        result = self.db.execute(
            "SELECT invoice, description, customer_id, price * quantity "
            "FROM raw.invoice_lines WHERE delivery_date = %s", (self.day,)
        ).fetchone()
        self.assertEqual(result, ("001", None, None, Decimal("-2.470")))

    def test_invalid_controls_leave_no_rows(self):
        with self.manifest.open(newline="") as stream:
            header, original = csv.reader(stream)
        for column, value in [(2, "2"), (3, "2.470"), (4, "0" * 64)]:
            with self.subTest(field=header[column]):
                entry = original.copy()
                entry[column] = value
                with self.manifest.open("w", newline="") as stream:
                    csv.writer(stream).writerows([header, entry])
                with self.assertRaises(ValueError):
                    load_day(self.db, self.directory, self.day)
                self.assert_empty()

    def test_interruption_during_copy_rolls_back_and_allows_retry(self):
        from psycopg import Copy

        write = Copy.write

        def interrupt(copy, data):
            write(copy, data)
            raise InterruptedError("simulated interruption")

        with patch.object(Copy, "write", interrupt), self.assertRaises(InterruptedError):
            load_day(self.db, self.directory, self.day)
        self.assert_empty()
        self.assertEqual(load_day(self.db, self.directory, self.day), 1)
