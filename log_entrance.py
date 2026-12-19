#!/usr/bin/env python3
"""Entrance log: leave a trace each time a record is closed.
Usage: python3 log_entrance.py <claims_added> [note]
The point is not the check itself but the trace: if monthly sampling
finds leaks while the log says 0 every time, the entrance is ritual-only.
"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

try:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 0
except ValueError:
    print("rejected: claims_added must be a non-negative integer",
          file=sys.stderr)
    sys.exit(1)
# check.py preflight stops (exit 2, no signing) on a negative
# claims_added. This script is the only writer, so refuse it here
# instead of leaving a line that stops every later check.
if n < 0:
    print("rejected: claims_added must be a non-negative integer",
          file=sys.stderr)
    sys.exit(1)
note = sys.argv[2] if len(sys.argv) > 2 else ""
record = {
    "logged_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    "claims_added": n,
    "note": note,
}
with (Path(__file__).parent / "entrance_log.jsonl").open("a", encoding="utf-8") as f:
    f.write(json.dumps(record, ensure_ascii=False) + "\n")
print(f"entrance log: claims_added={n}")
