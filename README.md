# Retail Sales and Returns Warehouse

Retail Ledger is a local data warehouse project built around the UCI Online Retail II workbook. It will replay historical daily deliveries into PostgreSQL and use dbt to reconcile recorded transactions with credits attributed to earlier purchases.

The [source contract](docs/source-contract.md) records the UCI attribution, workbook schema and local verification command. The workbook and replay files live outside Git.

Create a local environment with an installed Python 3.12 interpreter.

```powershell
uv venv --python 3.12 --no-python-downloads .venv
.\.venv\Scripts\python.exe --version
```

## Build daily deliveries

After following the [source setup](docs/source-contract.md), choose a new output directory outside the checkout.

```powershell
.\.venv\Scripts\python.exe build_deliveries.py --archive C:/data/online-retail-ii.zip --output C:/data/retail-daily
```

Each populated invoice date gets one UTF-8 CSV with the original sheet and row references. Dates shared by both sheets include both sets of rows. The calendar in `manifest.csv` records each file's SHA-256, data row count and signed GBP amount. Dates without activity have zero totals and blank file and checksum fields.

The directory appears after the complete workbook has been processed. Existing deliveries are protected from overwrites.

## Replay a day or an inclusive range

```powershell
.\.venv\Scripts\python.exe replay.py --deliveries C:/data/retail-daily --date 2010-12-03
.\.venv\Scripts\python.exe replay.py --deliveries C:/data/retail-daily --date 2010-12-03 --through 2010-12-05
```

The command checks the calendar and each selected file's SHA-256 before printing a CSV schedule. It carries forward the manifest totals. The example range includes 4 December, an empty day with no file. A missing file for a populated day stops the replay.

Sequence numbers start at 1 on the first day of the full manifest, including empty days. The initial deliveries use batch version 1. Simulated receipt is midnight UTC the next day. Invoice timestamps keep their original values. Running the same dates again reads the existing deliveries and produces the same schedule.

## Local PostgreSQL

Run these commands from the checkout in a shell with Docker Compose v2. Create a local `.env` file with `RETAIL_POSTGRES_PASSWORD` set to a unique, randomly generated password. Git ignores this file. To use a different local port, set `RETAIL_POSTGRES_PORT` there too.

```sh
docker compose up -d --wait postgres
docker compose exec postgres psql -U retail_admin -d retail_ledger -c '\dn'
```

The service binds to 127.0.0.1 on port 55432 by default. The health check connects over TCP and checks for the raw, staging and marts schemas. The image runs the initialization SQL only when the data volume is empty. The initial password also belongs to that volume.

Use `docker compose down` to stop the service and keep the data. To reset this project's local database, run `docker compose down --volumes` and then start it again. Resetting deletes all database contents in the Compose volume.

## Load one delivery

Start the local database and use the same checkout and virtual environment as above. The loader reads the password and optional host port from the checkout's ignored `.env`.

```powershell
uv --no-config pip install --default-index https://pypi.org/simple --python .venv/Scripts/python.exe "psycopg[binary]==3.3.11" python-dotenv==1.2.4
.\.venv\Scripts\python.exe load_delivery.py --deliveries C:/data/retail-daily --date 2010-12-03
```

The loader creates the raw tables on first use, including on an existing PostgreSQL volume. Each date runs in one transaction. PostgreSQL receives the CSV through COPY into a temporary table. The loader checks the bytes sent against the manifest checksum and verifies row count, signed GBP and invoice dates before committing. Empty days get a delivery record with zero lines. Replaying the same date with matching payload checksum, version, sequence, simulated receipt time and totals skips the insert. Changed metadata or a different payload for an existing date raises a conflict. The workbook fingerprint, sheet name and Excel row together identify a source line across deliveries.

The loader records each completed attempt in `raw.delivery_attempts` as `loaded`, `skipped`, `conflict` or `failed`. A savepoint lets PostgreSQL roll back invalid input while retaining the outcome and error type. A lost database connection or process termination before commit can leave no attempt record. Existing deliveries remain valid without a historical attempt entry.

Run the database integration tests with the service running. Each test rolls back its fixture data.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p postgres_integration.py -v
```

## Build the staging view

Run this after installing the [overlap views](docs/source-contract.md#reconcile-the-december-2010-overlap) and setting up the loader environment.

```powershell
uv --no-config pip install --default-index https://pypi.org/simple --python .venv/Scripts/python.exe dbt-core==1.11.17 dbt-postgres==1.10.2
.\.venv\Scripts\python.exe run_dbt.py
```

The runner uses a temporary profile based on `profiles.yml.example` and passes the local database password from `.env` through a dbt secret environment variable. The build reads the loaded canonical lines and creates `staging.stg_invoice_lines`. It checks row counts, signed GBP totals and missing line amounts. Treat a failed build as a stop signal before using the view downstream.

PostgreSQL already enforces types at ingestion. The model preserves the input values as text alongside the parsed fields, error flags and source coordinates. An isolated fixture exercises malformed text that the raw tables would reject.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p dbt_integration.py
```

The fixture expects a clean build followed by two dbt test failures for invalid input. The Python test checks the failure names and affected rows, then removes its temporary schema.

## Reporting dimensions

Running `python run_dbt.py` builds four views in the marts schema.
The date dimension covers every day from the first posting to the last,
including days with no activity. Weeks start on Monday.

The customer dimension keeps IDs as text so leading zeros survive.
Use the dbt macro `{{ customer_key('p.customer_id') }}` to join postings.
Known keys start with `customer:`. Missing and blank IDs share one
`unknown` member so reports retain their amounts. This shared key cannot
identify a buyer or link a credit to an earlier purchase.

Join `dim_product` on the exact stock code, including administrative codes.
The display label uses the latest nonblank description across loaded postings,
falling back to the code when none exists. Ties use workbook checksum, sheet
name and Excel row in ascending order. The selected row and timestamp are
recorded so the label can be traced. Use the original posting description
when reporting what appeared on an invoice.

Join `dim_country` on the country recorded on each posting. A customer can
appear in several countries, so assigning one country to a customer would
misstate earlier transactions.
