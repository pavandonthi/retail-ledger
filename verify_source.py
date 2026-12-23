"""Verify the pinned UCI Online Retail II archive without extracting it."""

import argparse
from pathlib import Path

from source_workbook import (
    ARCHIVE_SHA256,
    SHEET_ROWS,
    WORKBOOK_SHA256,
    iter_worksheet_rows,
    open_source_workbook,
)


def verify(archive_path: Path) -> None:
    with open_source_workbook(archive_path) as workbook:
        for sheet in workbook:
            observed = sum(1 for _ in iter_worksheet_rows(sheet))
            if observed != SHEET_ROWS[sheet.title]:
                raise ValueError(f"{sheet.title}: unexpected row count: {observed}")
            print(f"{sheet.title}: {observed:,} rows, headers verified")
    print(f"Archive SHA-256:  {ARCHIVE_SHA256}")
    print(f"Workbook SHA-256: {WORKBOOK_SHA256}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="Local UCI ZIP path")
    args = parser.parse_args()
    try:
        verify(args.archive)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"Source verification failed: {error}\n")


if __name__ == "__main__":
    main()
