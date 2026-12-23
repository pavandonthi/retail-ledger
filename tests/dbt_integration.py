"""Exercise dbt in a disposable PostgreSQL schema with synthetic text fields."""
import json
from unittest import TestCase
from uuid import uuid4

from load_delivery import connect
from run_dbt import ROOT, build


class StagingTest(TestCase):
    def test_bad_values_are_traceable_and_fail_reconciliation(self):
        schema = "fixture_" + uuid4().hex
        with connect() as db:
            db.execute(f"CREATE SCHEMA {schema}")
            try:
                db.execute(f"SET search_path TO {schema}")
                db.execute("""
                    CREATE TABLE canonical_invoice_lines (
                        workbook_sha256 text, sheet_name text, excel_row integer,
                        invoice text, stock_code text, description text, customer_id text,
                        country text, quantity text, price text, invoice_date text
                    )
                """)
                db.execute("""
                    INSERT INTO canonical_invoice_lines VALUES
                    ('fixture', 'First', 2, 'C001', '001A', NULL, NULL,
                     'France', '-2', '1.235', '2010-12-03 14:30')
                """)
                self.assertEqual(build(schema), 0)
                db.execute("""
                    INSERT INTO canonical_invoice_lines VALUES
                    ('fixture', 'Second', 3, '002', '001A', NULL, NULL,
                     'France', '2', 'bad', '2010-12-03'),
                    ('fixture', 'Second', 4, '003', '001A', NULL, NULL,
                     'France', '1.5', '0', 'invalid')
                """)
                self.assertEqual(build(schema), 1)
                results = json.loads((ROOT / "target/run_results.json").read_text(encoding="utf-8"))
                failures = {r["unique_id"].split(".")[-1] for r in results["results"]
                            if r["status"] == "fail"}
                self.assertEqual(failures, {"invalid_invoice_fields", "reconcile_invoice_lines"})
                errors = db.execute("""
                    SELECT sheet_name, excel_row, source_price, price_error,
                           quantity_error, timestamp_error
                    FROM stg_invoice_lines WHERE signed_gbp IS NULL ORDER BY excel_row
                """).fetchall()
                self.assertEqual(errors, [
                    ("Second", 3, "bad", True, False, False),
                    ("Second", 4, "0", False, True, True),
                ])
            finally:
                db.execute(f"DROP SCHEMA {schema} CASCADE")
