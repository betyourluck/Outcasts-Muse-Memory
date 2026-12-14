# Muse Memory — claim ledger

A verification-receipt style claim ledger for an AI agent's long-term memory.
Hard claims (numbers, states, deadlines, permissions/prohibitions) are stored
as structured records and mechanically checked for contradictions. Soft memory
(preferences, context) stays in natural language.

The checker guarantees only "no contradiction within the formalised scope" —
not that the memory is true. Green is never shown alone: the check output
always states what was not checked (unformalised notes, quarantined claims).

## Requirements

Python 3 standard library only — no `requirements.txt`, no pip installs.
The only external tool is `ssh-keygen` (OpenSSH), used by `sign.py` for
Ed25519 signing and verification.

## Files

- `append.py` — the only way claims enter the ledger. Validates scope against
  `scopes.json` (unknown scope → `quarantine.jsonl`), enforces the six
  required points for permission claims and reason/review for decision
  claims, assigns IDs, links the hash chain. File-locked.
  Exit codes: 0 = appended, 2 = quarantined, 1 = rejected outright
  (caller-supplied hash fields, bad verdict / evidence_grade, duplicate
  ID; nothing written). Rejections are explicit checks, not `assert`, so
  they hold under `python3 -O` / `PYTHONOPTIMIZE`.
- `check.py` — contradiction checker. Exit codes: 0 = no problems,
  1 = content problems (contradiction, stale, overlap, permission freshness),
  3 = integrity problems (hash chain, broken supersedes, duplicate ID),
  2 = ledger unreadable.
- `sign.py` — Ed25519 signing (ssh-keygen, namespace `muse-memory-ledger`)
  over the ledger head hash. A signature proves "the ledger had this content
  at this time"; freshness and contradiction are separate axes.
- `ground.py` — grounding report: measured numbers read from files at run
  time, plus an explicit list of what is unmeasured.
- `log_entrance.py` — entrance log for measuring how many hard claims were
  seen vs. formalised (leak rate).
- `test_check.py` — tests for `check.py`. Run `python3 test_check.py`.
- `test_append.py` — tests for `append.py`: hash chain (and that a ledger
  written by `append.py` passes `check.py`), ID assignment, scope aliases
  and quarantine, permission/decision required points, enum validation.
  Run `python3 test_append.py`. Needs a POSIX host (`append.py` uses
  `fcntl`); on Windows it prints `NOT RUN` and exits 2 — use WSL.
  `sign.py`, `ground.py` and `log_entrance.py` have no tests yet.
- `scopes.example.json` — example scope registry. Copy to `scopes.json`.

## Data files (not in this repository)

`claims.jsonl`, `signatures.jsonl`, `quarantine.jsonl`, `entrance_log.jsonl`,
and the signing key under `keys/` are runtime data and are intentionally
not published. This repository contains code only.

## Claim format

One JSON object per line in `claims.jsonl` (lines starting with `#` are
comments). Fields: `id`, `subject`, `predicate`, `scope`, `owner`, `value`,
`valid_at`, `source`, `method`, `unverified`, `supersedes`, `review_after`,
`review_condition`, `evidence_grade` (measured / decision / inference),
`verdict`, `hold_reason`, `hold_until`, `copies`, `prev_hash`, `hash`
(SHA-256 of canonical JSON without `hash`).

Permission claims (predicate starting with `permission`) additionally
require six points: `granted_by`, `target`, `expiry_condition`,
`revoke_method`, `last_restated_at`, `effective_condition`. Missing any
→ quarantine. `filled_by` defaults to `muse` when absent;
`effective_judged_by` records who judges the effective condition.

Decision claims (`evidence_grade` = `decision`) require `decision_reason`
and `review_condition`. Missing → quarantine.

## Design notes

- Formalise at save time. Translating natural language into claims after the
  fact shifts what is being checked.
- The ledger is append-only. Old claims leave the active set via supersede,
  tombstone, or staleness review; history is never rewritten.
- Permission freshness: a permission not restated for 90 days is not revoked —
  it drops to "ask again just before use" (conversational) or stops
  (unattended).
- Leak rate is measured by sampling natural-language notes and counting hard
  claims not in the ledger. Unmeasured leak looks like 0%.
