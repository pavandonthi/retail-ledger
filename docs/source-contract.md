# Source contract

Retail Ledger uses Daqing Chen's [Online Retail II dataset](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, 2012, CC BY 4.0. Obtain the [original UCI archive](https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip) once and keep it outside the checkout. The verifier takes an explicit local path and reads the workbook without extracting a copy.

| File | Expected SHA-256 |
| --- | --- |
| UCI ZIP | `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb` |
| `online_retail_II.xlsx` | `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980` |

| Worksheet | Physical data rows |
| --- | ---: |
| `Year 2009-2010` | 525,461 |
| `Year 2010-2011` | 541,910 |

The first Excel row has the same eight headers in both sheets, in the order shown below. Row counts exclude that header and include overlap and repeated lines.

| Header | Interpretation |
| --- | --- |
| Invoice | Text identifier at invoice grain. A C prefix indicates a cancellation. Multiple lines can share one invoice. |
| StockCode | Text identifier. Preserve alphanumeric codes and operational codes such as postage. |
| Description | Nullable text as observed on that line. Descriptions can vary for the same code. |
| Quantity | Signed whole units. Negative and unusually large quantities are valid source observations. |
| InvoiceDate | Recorded invoice timestamp. The workbook supplies no timezone. Use the date as recorded for replay partitioning. |
| Price | Recorded sterling unit price. Preserve zero and negative values and fractional pennies. Extend quantity times price in exact decimal arithmetic. |
| Customer ID | Nullable identifier. Unknown customers remain in posting totals and cannot establish a customer-level match. |
| Country | Country as recorded on the transaction. |

The archive represents a fixed historical snapshot. A source line is identified by the workbook fingerprint, worksheet and Excel row number. Invoice and stock code alone do not identify a line. Eight recorded dates in December 2010 occur on both sheets. Keep all physical rows at intake so overlapping occurrences can be reconciled downstream. Cancellation lines carry no original invoice link or evidence of a physical return.

Verify the cached source before generating replay deliveries. Run the following from the checkout after creating the virtual environment.

```powershell
uv --no-config pip install --default-index https://pypi.org/simple --python .venv/Scripts/python.exe openpyxl==3.1.5
.\.venv\Scripts\python.exe verify_source.py --archive 'C:/path/to/online-retail-ii.zip'
```

The check compares archive bytes before opening the ZIP, then validates the workbook fingerprint, worksheet names, exact ordered headers and physical data-row counts. A changed input requires explicit review before updating the contract.

The Python reader, `source_workbook.iter_source_rows`, yields typed records in worksheet order. Each record carries the workbook fingerprint, exact sheet name and one-based Excel row number. Blank rows leave gaps in the row numbers and repeated lines remain separate. The reader keeps the compressed workbook in memory and streams its worksheet rows without collecting the records.

## Reconcile the December 2010 overlap

After loading the deliveries for 1–9 December 2010, install the views from PowerShell.

```powershell
Get-Content -Raw postgres/sheet_overlap.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U retail_admin -d retail_ledger
```

The two worksheets share eight active dates. Within this window, the first occurrence of an exact invoice line on one sheet pairs with the first on the other sheet, the second with the second, and so on. Excel row number determines occurrence order. Matching uses all eight source fields within one workbook, including matching nulls.

For this snapshot we treat paired entries as copies of the same posting. This is an assumption because the retailer supplied no line ID. `staging.canonical_invoice_lines` keeps the first sheet's copy and every surplus occurrence. All original rows remain in `raw.invoice_lines`. The audit view shows the Excel row numbers on each sheet. A missing row number indicates an unmatched occurrence.

```sql
SELECT delivery_date,
       count(*) FILTER (WHERE first_sheet_row IS NOT NULL AND second_sheet_row IS NOT NULL) AS pairs,
       count(*) FILTER (WHERE first_sheet_row IS NULL OR second_sheet_row IS NULL) AS unmatched,
       sum(signed_gbp) FILTER (WHERE first_sheet_row IS NOT NULL AND second_sheet_row IS NOT NULL) AS excluded_gbp
FROM staging.sheet_overlap
GROUP BY delivery_date
ORDER BY delivery_date;
```

With the full window loaded, 45,046 raw lines reconcile to 22,523 pairs and zero unmatched occurrences. Keeping one side of each pair excludes £377,488.45 from the raw signed total. The 22,523 retained lines include 321 repeat occurrences that a global DISTINCT would discard.

## Posting classification

The dbt view `staging.stg_postings` adds a stock-code category, a cancellation flag and a posting type to each staged line. The code lookup in `models/posting_codes.sql` covers reviewed exceptions such as postage, commissions, manual entries and the night light sold under DCGS0076. Gift voucher codes have a separate pattern. Five digits followed by optional letters are treated as likely merchandise. Other unfamiliar codes stay unclassified for review.

Invalid fields take priority, followed by C-prefixed cancellations and A-prefixed administrative adjustments. A cancelled fee therefore keeps its fee category. The cancellation flag alone cannot establish a physical return.

For merchandise, positive units at a positive price are sales. Negative units at zero price are flagged as stock movements. Other zero-price lines remain visible separately. Unexplained signs stay unclassified. The reconciliation test compares each source key and signed amount before and after classification.
