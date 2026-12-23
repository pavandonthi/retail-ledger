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
