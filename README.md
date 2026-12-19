# Muse Memory — claim ledger

> Green is never shown alone.

An AI agent's long-term memory will contradict itself. Old facts and new
facts both stay on file, and one day the agent believes both. This is a
ledger that catches that mechanically.

Hard claims — numbers, states, deadlines, permissions — are stored as
structured records at save time and checked for contradictions. Soft
memory (preferences, context) stays in natural language, where it belongs.

The checker guarantees exactly one thing: **no contradiction within the
formalised scope.** It does not guarantee the memory is true, and it says
so every time it runs. Every green result is printed next to its input denominator and what was
*not* checked: unformalised notes, quarantined claims, classification
changes. A leak you never measure looks like 0%.

## The shape of it

```
append.py   the only door in. Validates, quarantines, hash-chains.
check.py    input preflight, then contradiction checker. Exit codes
            are the API.
sign.py     Ed25519 signature over the ledger head. Proves what the
            ledger contained, and when. Nothing else.
ground.py   grounding report: measured numbers, plus an explicit
            list of what is unmeasured.
```

Python 3 standard library only. No `requirements.txt`, no pip installs.
The one external tool is `ssh-keygen`, for signing.

## Exit codes are the contract

`check.py` speaks in numbers, so a cron job can branch without parsing
prose:

| code | meaning | sign? |
|---|---|---|
| 0 | no problems | yes, quietly |
| 1 | content problems — contradiction, stale, overlap, permission freshness | yes, and adjudicate |
| 3 | integrity problems — hash chain, broken supersedes, duplicate ID | **no. Report.** |
| 2 | input unreadable or malformed / checker crash | **no. Report.** |

A signature proves *"the ledger had this content at this time."*
Freshness and contradiction are separate axes, so content problems still
get signed. Integrity problems never do. A crash exits 2, never 1 —
because 1 means "sign anyway," and a crash that signs is the one failure
this design exists to prevent.

`append.py`: 0 = appended, 2 = quarantined, 1 = rejected outright
(caller-supplied hash fields, bad enum, duplicate ID; nothing written).
Rejections are explicit checks, not `assert`, so they hold under
`python3 -O`.

## What gets refused at the door

- **Unknown scope** → quarantine. Scopes live in a registry
  (`scopes.json`, see `scopes.example.json`) as a tree with aliases.
  A claim whose applicability condition nobody has declared does not
  silently become unconditional.
- **Permission claims** need seven points: `granted_by`, `target`,
  `expiry_condition`, `revoke_method`, `last_restated_at`,
  `restated_by`, `effective_condition`. Freshness counts only when
  `restated_by` is the grantor. Missing any → quarantine. A permission
  whose
  conditions can't be written down is not a permission yet; it's the
  atmosphere of the moment.
- **Decision claims** need `decision_reason` and `review_condition`.
  A decision without a reason and a revisit trigger is just a mood
  with a timestamp.
- **Anything check.py preflight would reject** → rejected at the door:
  duplicate JSON keys, malformed `valid_at`, empty `owner` /
  `supersedes`, non-boolean `copies_resolved` / `unattended`,
  non-string receipt fields, a list-valued `unverified`, or a
  caller-supplied `_line`. The ledger is append-only, so a claim that
  entered here and stopped preflight there would stop signing on every
  later run. Null scope/owner is not absent, either.

## Design notes

- **Formalise at save time.** Translating natural language into claims
  after the fact shifts what is being checked. The translation is where
  the ambiguity lives, so it happens once, consciously, at the door.
- **Count what was read.** Before contradiction checks, `check.py`
  counts physical lines, claim lines, and skipped blank/comment lines,
  and prints that denominator with the result.
  A comment after claims have started, a duplicate JSON key, a malformed
  core field, or a malformed auxiliary file stops the check with exit 2
  instead of being silently skipped or overwritten.
- **Append-only.** Old claims leave the active set via supersede,
  tombstone, or staleness review. History is never rewritten; the hash
  chain and signature exist to make rewriting detectable.
- **Permission freshness.** A permission not restated for 90 days is not
  revoked — it drops to "ask again just before use" (conversational) or
  stops (unattended). Permissions should be the annoying part. That is
  what makes them safe.
- **Leak rate is measured, not assumed.** Sample the natural-language
  notes, count the hard claims that should be in the ledger and aren't.
  First measurement here: ~73% leaked. That number is the honest
  headline; the green check is not.
- **Classification is a claim too.** Changing the scope tree, the owner
  axis, or the verdict labels is recorded in the ledger itself, with
  dissent noted. The checker cannot see the power that built its
  categories, so the categories leave a paper trail.

## Claim format

One JSON object per line in `claims.jsonl`. Lines starting with `#` are
header comments only; a comment after claims have started is rejected,
because it is indistinguishable from a commented-out claim. Duplicate
JSON keys are rejected rather than silently overwritten. Fields: `id`, `subject`, `predicate`, `scope`, `owner`,
`value`, `valid_at`, `source`, `method`, `unverified`, `supersedes`,
`review_after`, `review_condition`, `evidence_grade`
(measured / decision / inference), `verdict`, `hold_reason`,
`hold_until`, `copies`, `prev_hash`, `hash` (SHA-256 of canonical JSON
without `hash`).

Permission claims additionally carry the seven points above;
`filled_by` defaults to `muse`, `effective_judged_by` records who
judges the effective condition.

## Files

- `append.py` — entrance. File-locked, assigns IDs, links the chain.
- `check.py` — input preflight (denominator, duplicate keys, core-field
  and auxiliary-file shape), then contradiction, staleness, overlap,
  grade inversion, stale copies, permission freshness, quarantine and
  entrance-log checks.
- `sign.py` — sign / verify (ssh-keygen, namespace
  `muse-memory-ledger`).
- `ground.py` — measured numbers from files at run time, unmeasured
  scope stated, check exit code reported — never "warnings: 0" over a
  crashed checker.
- `log_entrance.py` — entrance log: hard claims seen vs. formalised.
- `test_check.py` / `test_append.py` / `test_misc.py` — 73 tests.
  Skipped tests count as skipped, never as passed. `test_append.py`
  needs POSIX (`fcntl`); on Windows it prints `NOT RUN` and exits 2.
- `scopes.example.json` — example scope registry. Copy to
  `scopes.json`.

## Data files (not in this repository)

`claims.jsonl`, `signatures.jsonl`, `quarantine.jsonl`,
`entrance_log.jsonl`, and the signing key under `keys/` are runtime
data and are intentionally not published. This repository contains
code only. The memory itself stays home.
