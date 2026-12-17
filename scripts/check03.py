"""Check every packaged file before running scripts that update evidence."""

import hashlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
entries = (root / "SHA256SUMS.txt").read_text().splitlines()
for line in entries:
    expected, name = line.split("  ", 1)
    source = (root / name).resolve()
    if (
        not source.is_relative_to(root)
        or not source.is_file()
        or hashlib.sha256(source.read_bytes()).hexdigest() != expected
    ):
        raise SystemExit("Integrity failure: " + name)
print("Verified", len(entries), "files")
