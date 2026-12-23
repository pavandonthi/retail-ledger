# Retail Sales and Returns Warehouse

Retail Ledger is a local data warehouse project built around the UCI Online Retail II workbook. It will replay historical daily deliveries into PostgreSQL and use dbt to reconcile recorded transactions with credits attributed to earlier purchases.

The [source contract](docs/source-contract.md) records the UCI attribution, workbook schema and local verification command. The workbook and replay files live outside Git.

Create a local environment with an installed Python 3.12 interpreter.

```powershell
uv venv --python 3.12 --no-python-downloads .venv
.\.venv\Scripts\python.exe --version
```
