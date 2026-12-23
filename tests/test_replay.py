import csv
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from replay import replay


class ReplayTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.start = date(2010, 12, 3)
        self.gap = date(2010, 12, 4)
        self.end = date(2010, 12, 5)
        self.manifest = self.directory / "manifest.csv"
        with self.manifest.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["date", "file", "row_count", "signed_gbp", "sha256"])
            for day in (self.start, self.gap, self.end):
                if day == self.gap:
                    writer.writerow([day, "", 0, "0", ""])
                    continue
                path = self.directory / f"{day}.csv"
                payload = f"invoice_date,price\n{day},1.235\n".encode()
                path.write_bytes(payload)
                writer.writerow([day, path.name, 1, "1.235", sha256(payload).hexdigest()])

    def test_single_day_matches_inclusive_range_on_retry(self):
        batches = replay(self.directory, self.start, self.end)
        self.assertEqual(batches, replay(self.directory, self.start, self.end))
        self.assertEqual([batches[-1]], replay(self.directory, self.end))
        self.assertEqual([row["sequence"] for row in batches], [1, 2, 3])
        self.assertEqual(batches[1]["file"], "")
        self.assertEqual(batches[2]["simulated_received_at"], "2010-12-06T00:00:00+00:00")
        self.assertEqual(batches[2]["signed_gbp"], "1.235")
        self.assertEqual(batches[2]["batch_version"], 1)

    def test_corrupt_or_missing_payload_fails_only_affected_windows(self):
        path = self.directory / f"{self.end}.csv"
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            replay(self.directory, self.start, self.end)
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            replay(self.directory, self.end)
        self.assertEqual(len(replay(self.directory, self.start)), 1)

    def test_rejects_reversed_and_out_of_bounds_ranges(self):
        with self.assertRaisesRegex(ValueError, "End date"):
            replay(self.directory, self.end, self.start)
        with self.assertRaisesRegex(ValueError, "outside"):
            replay(self.directory, date(2010, 12, 2), self.start)

    def test_missing_manifest_day_is_not_an_empty_delivery(self):
        lines = self.manifest.read_text(encoding="utf-8").splitlines()
        self.manifest.write_text("\n".join(lines[:2] + lines[3:]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Expected 2010-12-04"):
            replay(self.directory, self.start, self.end)
