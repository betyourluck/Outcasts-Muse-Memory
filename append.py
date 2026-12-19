#!/usr/bin/env python3
"""Append a claim to the ledger with correct hash-chain fields.
Usage: echo '<json without prev_hash/hash>' | python3 append.py

Entrance rules (scope vocabulary control):
- scope '' (unconditional) or a canonical ID in scopes.json: appended.
- scope is a registered alias: resolved to the canonical ID, appended.
  The ledger only ever stores canonical IDs.
- scope unknown: NOT appended. The claim goes to quarantine.jsonl
  instead, for weekly adjudication (new scope / alias / typo).
  Rejecting outright would push the writer to squeeze the claim into
  a nearby existing scope, making an exception look normal.

Exit codes: 0 = appended, 2 = quarantined (unknown scope, permission or
decision missing required points), 1 = rejected outright (malformed
claim: caller-supplied hash fields, bad verdict / evidence_grade,
duplicate id); nothing is written anywhere. Rejections are explicit
checks, not assert statements, so they hold under python3 -O /
PYTHONOPTIMIZE.
"""
import fcntl, hashlib, json, re, sys
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
LEDGER = HERE / "claims.jsonl"
QUARANTINE = HERE / "quarantine.jsonl"
SCOPES = HERE / "scopes.json"

def head_hash():
    prev = "GENESIS"
    if not LEDGER.exists():
        return prev
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            prev = json.loads(line)["hash"]
    return prev

def reject(msg):
    print(f"rejected: {msg}", file=sys.stderr)
    sys.exit(1)

def _object_without_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj

def loads_strict(text):
    return json.loads(text, object_pairs_hook=_object_without_duplicate_keys)

def valid_valid_at(value):
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None

# Serialize appends: the daily check and the live chat must not race
# the hash chain.
_lock = open(HERE / ".append.lock", "w")
fcntl.flock(_lock, fcntl.LOCK_EX)

try:
    c = loads_strict(sys.stdin.read())
except (json.JSONDecodeError, ValueError) as e:
    reject(f"invalid JSON: {e}")
if not isinstance(c, dict):
    reject("claim must be a JSON object")
if "_line" in c:
    reject("_line is reserved for the checker")
# G1: check.py requires id/subject/predicate/value/valid_at; id is
# assigned here when absent, the other four must come from the caller.
# A claim missing one would make every later check.py run exit 2.
missing_keys = [k for k in ("subject", "predicate", "value", "valid_at")
                if k not in c or c[k] is None or c[k] == ""]
if missing_keys:
    reject(f"missing required keys {missing_keys}")
# G5: key fields must be strings. A non-string subject/owner passes
# json fine but crashes check.py later (unhashable / unsortable key),
# and a crash exits 1 — the same code as "content problems, sign".
for k in ("subject", "predicate", "scope", "owner", "id", "supersedes",
          "valid_at"):
    if k in c and c[k] is not None and not isinstance(c[k], str):
        reject(f"{k} must be a string")
# G6: scope/owner null is not the same as absent. key() defaults only
# apply when the field is missing, so null reaches sorted() and
# crashes check.py against '' / 'shared'. Omit the field instead.
for k in ("scope", "owner"):
    if k in c and c[k] is None:
        reject(f"{k} must be a string, not null (omit it for the default)")
if "copies" in c and not (isinstance(c["copies"], list)
                          and all(isinstance(x, str) for x in c["copies"])):
    reject("copies must be a list of strings")
if "hash" in c or "prev_hash" in c:
    reject("hash fields are computed here")
# Entrance/preflight parity: every claim append.py accepts must pass
# check.py's preflight. The ledger is append-only, so a claim that
# enters here and stops preflight there would stop signing on every
# later run until repaired by hand.
if not valid_valid_at(c["valid_at"]):
    reject("valid_at must be an ISO date or offset datetime")
if "owner" in c and not c["owner"]:
    reject("owner must be a non-empty string (omit it for 'shared')")
if c.get("supersedes") is not None and not c["supersedes"]:
    reject("supersedes must be a claim id or null")
for field in ("copies_resolved", "unattended"):
    if field in c and not isinstance(c[field], bool):
        reject(f"{field} must be a boolean")
for field in ("source", "method", "granted_by", "target",
              "expiry_condition", "revoke_method", "restated_by",
              "effective_condition", "effective_judged_by", "filled_by",
              "decision_reason", "review_condition", "hold_reason"):
    if field in c and c[field] is not None and not isinstance(c[field], str):
        reject(f"{field} must be a string")
if "unverified" in c and c["unverified"] is not None and not isinstance(
        c["unverified"], (str, bool)):
    reject("unverified must be a string or boolean")
# Optional fields: owner (default 'shared'), verdict (adjudication label),
# review_condition (when the claim may be restated; review_after date is
# the inspection bell, the condition is the restatement permit).
if "verdict" in c and c["verdict"] not in (
        "exception", "contradiction", "scope_coarse"):
    reject("verdict must be exception / contradiction / scope_coarse")
# evidence_grade: measured > decision > inference. Adjudication compares
# grades first; recency only breaks ties within the same grade, so a new
# inference cannot silently overwrite an old measurement.
if "evidence_grade" in c and c["evidence_grade"] not in (
        "measured", "decision", "inference"):
    reject("evidence_grade must be measured / decision / inference")
# Permission claims need seven points before they enter the ledger:
# granted_by (who), target (what), expiry_condition (until when / what
# ends it), revoke_method (how it can be withdrawn), last_restated_at
# (freshness: when the grantor last restated it in their own words),
# restated_by (who restated it; freshness counts only when this is the
# grantor, not an agent reading the old permission back),
# effective_condition (from when / on what condition it takes effect;
# "immediate" if unconditional). A permission
# without an expiry condition is not yet a permission; it goes to
# quarantine like an unknown scope. Who filled the four points is part
# of the claim (filled_by), so self-widened scope leaves a trace.
if c.get("predicate", "").startswith("permission"):
    required = ("granted_by", "target", "expiry_condition", "revoke_method",
                "last_restated_at", "restated_by", "effective_condition")
    missing = [k for k in required if not c.get(k)]
    if missing:
        record = {"claim": c, "reason": f"permission missing {missing}",
                  "quarantined_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")}
        with (HERE / "quarantine.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"quarantined: permission claim missing {missing}")
        sys.exit(2)
    c.setdefault("filled_by", "muse")

# Decision claims (evidence_grade=decision) need a reason and a review
# condition. A decision whose reason cannot be written is not wrong; it
# belongs on the ask-again shelf (quarantine), not in the ledger as a
# settled fact. Old decisions are scary not because the value is old
# but because nobody remembers why.
if c.get("evidence_grade") == "decision":
    missing = [k for k in ("decision_reason", "review_condition") if not c.get(k)]
    if missing:
        record = {"claim": c, "reason": f"decision missing {missing}",
                  "quarantined_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")}
        with (HERE / "quarantine.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"quarantined: decision claim missing {missing}")
        sys.exit(2)

existing_ids = set()
for line in (LEDGER.read_text(encoding="utf-8").splitlines()
             if LEDGER.exists() else []):
    line = line.strip()
    if line and not line.startswith("#"):
        existing_ids.add(json.loads(line)["id"])
if not c.get("id"):
    nums = [int(m.group(1)) for i in existing_ids
            if (m := re.fullmatch(r"c(\d+)", i))]
    c["id"] = f"c{max(nums, default=0) + 1:03d}"
if c["id"] in existing_ids:
    reject(f'duplicate claim id {c["id"]}')

if SCOPES.exists():
    try:
        registry = loads_strict(SCOPES.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError,
            ValueError) as e:
        reject(f"scopes.json unreadable or invalid: {e}")
else:
    registry = {}
if not isinstance(registry, dict):
    reject("scopes.json: root must be a JSON object")
canonical = registry.get("scopes", {})
aliases = registry.get("aliases", {})
if not isinstance(canonical, dict) or not all(
        isinstance(k, str) and (v is None or isinstance(v, str))
        for k, v in canonical.items()):
    reject("scopes.json: scopes must map strings to strings/null")
if not isinstance(aliases, dict) or not all(
        isinstance(k, str) and isinstance(v, str)
        for k, v in aliases.items()):
    reject("scopes.json: aliases must map strings to strings")
scope = c.get("scope", "")
if scope in aliases:
    c["scope"] = aliases[scope]
    scope = c["scope"]
if scope and scope not in canonical:
    record = {
        "quarantined_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "reason": f"unknown scope {scope!r}",
        "claim": c,
    }
    with QUARANTINE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f'QUARANTINED {c["id"]}: unknown scope {scope!r} -> quarantine.jsonl '
          f'(adjudicate: new scope / alias / typo)')
    sys.exit(2)

c["prev_hash"] = head_hash()
body = json.dumps(c, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
c["hash"] = hashlib.sha256(body.encode()).hexdigest()
with LEDGER.open("a", encoding="utf-8") as f:
    f.write(json.dumps(c, ensure_ascii=False) + "\n")
print(f'appended {c["id"]} hash={c["hash"][:16]}...')
