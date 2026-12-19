#!/usr/bin/env python3
"""Grounding report: measure the ledger system itself, not talk about it.

Every number here is read from the actual files at run time. The point
is to keep discussion anchored: claims about the system must be
checkable against these measurements, and unmeasured areas are shown
as unmeasured, not as zero problems.
"""
import json, subprocess, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent

def load_jsonl(name):
    p = HERE / name
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]

def main():
    claims = load_jsonl("claims.jsonl")
    # Same active rule as check.py: only a valid supersedes (target
    # exists, subject/predicate/scope/owner match) inactivates a claim.
    by_id = {c["id"]: c for c in claims}
    def key(c):
        return (c["subject"], c["predicate"], c.get("scope", ""),
                c.get("owner", "shared"))
    superseded = {c["supersedes"] for c in claims
                  if c.get("supersedes") in by_id
                  and key(by_id[c["supersedes"]]) == key(c)}
    active = [c for c in claims if c["id"] not in superseded]
    quarantine = load_jsonl("quarantine.jsonl")
    entrance = load_jsonl("entrance_log.jsonl")
    signatures = load_jsonl("signatures.jsonl")

    check = subprocess.run([sys.executable, str(HERE / "check.py")],
                           capture_output=True, text=True)
    warnings = [l for l in check.stdout.splitlines()
                if ": " in l and not l.startswith(
                    ("preflight:", "claims=", "context:", "OK:"))]

    verify = subprocess.run([sys.executable, str(HERE / "sign.py"), "verify"],
                            capture_output=True, text=True)

    memory_md = Path.home() / "MEMORY.md"
    bullets = sum(1 for l in memory_md.read_text(encoding="utf-8").splitlines()
                  if l.strip().startswith("- ")) if memory_md.exists() else 0

    permissions = [c for c in active if c.get("predicate", "").startswith("permission")]
    tombstones = [c for c in active if c.get("value") in
                  ("withdrawn", "declined_by_user", "deleted_by_user")]
    verdicts = [c for c in claims if c.get("verdict")]
    class_changes = [c for c in claims if c.get("predicate") == "classification_change"]
    leak = [c for c in active if c.get("predicate") == "leak_rate_first_measurement"]

    print(f"# Grounding report {date.today().isoformat()}")
    print()
    print(f"- claims: {len(claims)} total, {len(active)} active, "
          f"{len(claims) - len(active)} superseded")
    print(f"- unformalised: MEMORY.md {bullets} bullets (not checked)")
    print(f"- quarantine: {len(quarantine)}")
    print(f"- entrance log entries: {len(entrance)} "
          f"(claims added total {sum(e.get('claims_added', 0) for e in entrance)})")
    print(f"- signatures: {len(signatures)}, verify: "
          f"{'OK' if verify.returncode == 0 else 'FAILED'}")
    # G7: warnings are counted from stdout, but a crashed checker
    # (exit 2) prints nothing there — "0 warnings" would be a lie.
    # The exit code is part of the measurement.
    print(f"- check exit code: {check.returncode} "
          f"(0 clean / 1 content / 3 integrity / 2 unreadable or crash)")
    if check.returncode == 2:
        print(f"  - CHECKER FAILED: {check.stderr.strip() or 'no stderr'}")
    print(f"- check warnings now: {len(warnings)}")
    for w in warnings:
        print(f"  - {w}")
    print(f"- permissions active: {len(permissions)} "
          f"(freshness: {[c.get('last_restated_at') for c in permissions]})")
    print(f"- tombstones active: {len(tombstones)}")
    print(f"- verdicts recorded: {len(verdicts)}")
    print(f"- classification changes recorded: {len(class_changes)}")
    if leak:
        print(f"- leak rate (latest claim {leak[-1]['id']}): {leak[-1]['value']}")
    else:
        print("- leak rate: UNMEASURED")
    print()
    print("Unmeasured / not grounded by this report:")
    print("- whether entrance discipline catches claims at save time "
          "(only leak sampling estimates this, monthly)")
    print("- whether adjudications were correct (only verdict re-labelling "
          "samples this, monthly)")
    print("- natural-language memory outside MEMORY.md bullets")

if __name__ == "__main__":
    main()
