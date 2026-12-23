"""Select verified daily deliveries for historical replay."""

import argparse
import csv
import sys
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import file_digest
from pathlib import Path

FIELDS = ["date", "file", "row_count", "signed_gbp", "sha256"]
DAY = timedelta(days=1)


def replay(directory: Path, start: date, end: date | None = None) -> list[dict]:
    """Validate the entire requested window before returning any batches."""
    end = end or start
    if end < start:
        raise ValueError("End date must be on or after the start date")

    batches = []
    previous = None
    with (directory / "manifest.csv").open(encoding="utf-8", newline="") as stream:
        manifest = csv.DictReader(stream)
        if manifest.fieldnames != FIELDS:
            raise ValueError("Unexpected manifest header")
        for sequence, entry in enumerate(manifest, start=1):
            if None in entry or None in entry.values():
                raise ValueError(f"Malformed manifest row {manifest.line_num}")
            day = date.fromisoformat(entry["date"])
            if previous is not None and day != previous + DAY:
                raise ValueError(f"Expected {previous + DAY} in the manifest, found {day}")
            previous = day
            if start <= day <= end:
                verify_delivery(directory, day, entry)
                receipt = datetime.combine(day + DAY, time.min, tzinfo=UTC)
                batches.append({
                    **entry,
                    "sequence": sequence,
                    "batch_version": 1,
                    "simulated_received_at": receipt.isoformat(),
                })

    if len(batches) != (end - start).days + 1:
        raise ValueError("Requested dates fall outside the delivery calendar")
    return batches


def verify_delivery(directory: Path, day: date, entry: dict[str, str]) -> None:
    count = int(entry["row_count"])
    amount = Decimal(entry["signed_gbp"])
    if count < 0 or not amount.is_finite():
        raise ValueError(f"Invalid manifest totals for {day}")
    path = directory / f"{day}.csv"
    if count == 0:
        if entry["file"] or entry["sha256"] or amount or path.exists():
            raise ValueError(f"Inconsistent empty delivery for {day}")
        return
    if entry["file"] != path.name:
        raise ValueError(f"Unexpected delivery filename for {day}")
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
            raise ValueError(f"Checksum mismatch for {day}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deliveries", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True, help="First invoice date")
    parser.add_argument("--through", type=date.fromisoformat, help="Last invoice date, inclusive")
    args = parser.parse_args()
    try:
        batches = replay(args.deliveries, args.date, args.through)
    except (OSError, ValueError, InvalidOperation, csv.Error) as error:
        parser.exit(1, f"Replay failed: {error}\n")

    writer = csv.DictWriter(sys.stdout, fieldnames=list(batches[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(batches)


if __name__ == "__main__":
    main()
