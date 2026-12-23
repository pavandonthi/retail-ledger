"""Build a local calendar of daily CSV deliveries from the verified UCI archive."""

import argparse
import csv
from collections import Counter
from collections.abc import Iterable
from dataclasses import fields
from datetime import timedelta
from hashlib import file_digest
from itertools import groupby
from operator import attrgetter
from pathlib import Path
from tempfile import TemporaryDirectory

from source_workbook import SourceRow, iter_source_rows

COLUMNS = [field.name for field in fields(SourceRow)]
row_values = attrgetter(*COLUMNS)


def write_deliveries(rows: Iterable[SourceRow], output: Path) -> None:
    """Publish a complete new directory only after the stream finishes."""
    if output.exists():
        raise FileExistsError(f"Choose a new delivery directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        staging = Path(temp) / "deliveries"
        staging.mkdir()
        counts = Counter()
        amounts = Counter()

        # A date can recur later in the workbook, including on the second sheet.
        for day, group in groupby(rows, key=lambda row: row.invoice_date.date()):
            path = staging / f"{day}.csv"
            with path.open("a", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, quoting=csv.QUOTE_NOTNULL)
                if day not in counts:
                    writer.writerow(COLUMNS)
                for row in group:
                    writer.writerow(row_values(row))
                    counts[day] += 1
                    amounts[day] += row.quantity * row.price

        if not counts:
            raise ValueError("No source records to deliver")

        with (staging / "manifest.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["date", "file", "row_count", "signed_gbp", "sha256"])
            day, last = min(counts), max(counts)
            while day <= last:
                filename = digest = ""
                if counts[day]:
                    filename = f"{day}.csv"
                    with (staging / filename).open("rb") as payload:
                        digest = file_digest(payload, "sha256").hexdigest()
                writer.writerow([day, filename, counts[day], amounts[day], digest])
                day += timedelta(days=1)
        staging.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    write_deliveries(iter_source_rows(args.archive), args.output)


if __name__ == "__main__":
    main()
