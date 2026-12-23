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
                db.execute("""
                    INSERT INTO canonical_invoice_lines
                    SELECT 'fixture', 'First', line, invoice, code, NULL, NULL,
                           'France', units, price, '2010-12-03'
                    FROM (VALUES
                        (5, '001', '00123A', '2', '1.235'),
                        (6, '002', '00123A', '-1', '0'),
                        (7, 'C003', 'AMAZONFEE', '-1', '10'),
                        (8, '004', 'BANK CHARGES', '1', '5'),
                        (9, 'A005', 'B', '1', '-5'),
                        (10, '006', 'UNKNOWN', '1', '1'),
                        (11, '007', 'POST', '1', '2'),
                        (12, 'C008', '00123A', '1', '2'),
                        (13, '009', '00123A', '-1', '2'),
                        (14, '010', 'm', '1', '2')
                    ) AS fixture(line, invoice, code, units, price)
                """)
                db.execute("""
                    UPDATE canonical_invoice_lines
                    SET customer_id = CASE
                        WHEN excel_row IN (5, 6) THEN '0007'
                        WHEN excel_row = 7 THEN 'unknown'
                        WHEN excel_row = 8 THEN '  '
                    END
                """)
                db.execute("UPDATE canonical_invoice_lines SET invoice_date = '2010-12-05' WHERE excel_row = 5")
                db.execute("""
                    UPDATE canonical_invoice_lines
                    SET description = CASE excel_row
                            WHEN 5 THEN 'New label' WHEN 6 THEN 'Old label'
                            WHEN 12 THEN 'Other label' ELSE '  ' END,
                        country = CASE WHEN excel_row = 5 THEN 'Belgium' ELSE 'France' END,
                        invoice_date = CASE WHEN excel_row = 13 THEN '2010-12-05 14:00'
                                            ELSE invoice_date END
                """)
                self.assertEqual(build(schema), 0)
                self.assertEqual(db.execute("""
                    SELECT p.description, c.country, d.display_label, d.excel_row
                    FROM stg_postings p
                    JOIN dim_product d USING (stock_code)
                    JOIN dim_country c USING (country)
                    WHERE p.customer_id = '0007' ORDER BY p.excel_row
                """).fetchall(), [
                    ("New label", "Belgium", "New label", 5),
                    ("Old label", "France", "New label", 5),
                ])
                self.assertEqual(db.execute("""
                    SELECT display_label, uses_stock_code FROM dim_product WHERE stock_code = 'POST'
                """).fetchone(), ("POST", True))
                self.assertEqual(db.execute("""
                    SELECT customer_key, is_unknown FROM dim_customer ORDER BY customer_key
                """).fetchall(), [("customer:0007", False), ("customer:unknown", False), ("unknown", True)])
                self.assertEqual(db.execute("""
                    SELECT count(*), bool_and(is_weekend) FILTER (WHERE calendar_date = '2010-12-04')
                    FROM dim_date
                """).fetchone(), (3, True))
                self.assertEqual(db.execute("""
                    SELECT count(*), count(*) FILTER (WHERE c.is_unknown),
                           sum(p.signed_gbp) = (SELECT sum(signed_gbp) FROM stg_postings)
                    FROM stg_postings p
                    JOIN dim_date d ON d.calendar_date = p.invoice_date::date
                    JOIN dim_customer c ON c.customer_key =
                        coalesce('customer:' || nullif(trim(p.customer_id), ''), 'unknown')
                """).fetchone(), (11, 8, True))
                postings = db.execute("""
                    SELECT excel_row, posting_type, code_category, is_cancellation
                    FROM stg_postings ORDER BY excel_row
                """).fetchall()
                self.assertEqual(postings, [
                    (2, "cancellation", "unclassified", True),
                    (5, "sale", "merchandise", False),
                    (6, "negative_stock_movement", "merchandise", False),
                    (7, "cancellation", "fee", True),
                    (8, "fee", "fee", False),
                    (9, "administrative_adjustment", "administrative_adjustment", False),
                    (10, "unclassified", "unclassified", False),
                    (11, "postage", "postage", False),
                    (12, "cancellation", "merchandise", True),
                    (13, "unclassified", "merchandise", False),
                    (14, "manual", "manual", False),
                ])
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
