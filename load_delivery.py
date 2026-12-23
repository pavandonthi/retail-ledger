"""Load one verified daily delivery into local PostgreSQL."""

import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path

import psycopg
from dotenv import dotenv_values

from replay import replay

ROOT = Path(__file__).resolve().parent
SCHEMA = ROOT / "postgres" / "raw.sql"


def connect():
    settings = dotenv_values(ROOT / ".env", interpolate=False)
    password = settings.get("RETAIL_POSTGRES_PASSWORD")
    if not password:
        raise ValueError("Set RETAIL_POSTGRES_PASSWORD in the local .env file")
    return psycopg.connect(
        host="127.0.0.1",
        hostaddr="127.0.0.1",
        port=int(settings.get("RETAIL_POSTGRES_PORT") or 55432),
        dbname="retail_ledger",
        user="retail_admin",
        password=password,
        connect_timeout=5,
        autocommit=True,
    )


def copy_payload(connection, path: Path, expected_digest: str) -> None:
    digest = sha256()
    with path.open("rb") as stream, connection.cursor() as cursor:
        with cursor.copy("COPY incoming FROM STDIN WITH (FORMAT CSV, HEADER MATCH)") as copy:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
                copy.write(chunk)
    if digest.hexdigest() != expected_digest:
        raise ValueError("Delivery changed during loading")


def load_day(connection, directory: Path, day: date) -> int:
    batch, = replay(directory, day)
    count = int(batch["row_count"])
    amount = Decimal(batch["signed_gbp"])
    with connection.transaction():
        connection.execute(SCHEMA.read_text(encoding="utf-8"))
        connection.execute(
            """
            INSERT INTO raw.deliveries
                (delivery_date, batch_version, replay_sequence, simulated_received_at,
                 payload_sha256, row_count, signed_gbp)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (day, batch["batch_version"], batch["sequence"], batch["simulated_received_at"],
             batch["sha256"] or None, count, amount),
        )
        if count:
            connection.execute(
                "CREATE TEMP TABLE incoming ON COMMIT DROP AS "
                "SELECT workbook_sha256, sheet_name, excel_row, invoice, stock_code, "
                "description, quantity, invoice_date, price, customer_id, country "
                "FROM raw.invoice_lines WITH NO DATA"
            )
            copy_payload(connection, directory / batch["file"], batch["sha256"])
            observed = connection.execute(
                """
                SELECT count(*), sum(quantity * price), bool_and(invoice_date::date = %s)
                FROM incoming
                """,
                (day,),
            ).fetchone()
            if observed != (count, amount, True):
                raise ValueError(f"Delivery count, signed amount or invoice date mismatch for {day}")
            connection.execute(
                """
                INSERT INTO raw.invoice_lines
                    (workbook_sha256, sheet_name, excel_row, invoice, stock_code,
                     description, quantity, invoice_date, price, customer_id, country)
                SELECT * FROM incoming
                """
            )
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deliveries", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    try:
        with connect() as connection:
            count = load_day(connection, args.deliveries, args.date)
    except psycopg.errors.UniqueViolation:
        parser.exit(1, "Delivery date or source row already loaded. Transaction rolled back.\n")
    except (OSError, ValueError, InvalidOperation, psycopg.Error) as error:
        parser.exit(1, f"Load failed: {error}\n")
    print(f"{args.date}: committed {count:,} invoice lines")


if __name__ == "__main__":
    main()
