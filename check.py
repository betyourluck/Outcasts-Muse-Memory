#!/usr/bin/env python3
"""Memory claim-ledger contradiction checker.

Ledger: claims.jsonl, one JSON object per line (a verification receipt):
  id, subject, predicate, scope, value, valid_at, source, method,
  unverified, supersedes (id or null), review_after (ISO date or null)

Checks (formalised scope only; says nothing about truth).
Before contradiction checks, a preflight pass proves the inputs were
read completely: physical/claim/skipped line counts are printed,
duplicate JSON keys and malformed core claim fields are rejected, and
the auxiliary files (scopes, entrance log, quarantine) must parse.
Exit codes (cron branches on the number, not on output text):
  0 = no problems. Sign.
  1 = content problems (CONTRADICTION, STALE, OVERLAP, PERMISSION_*,
      NO_RECEIPT, GRADE_INVERSION, STALE_COPY, SCOPE_TREE, ENTRANCE,
      QUARANTINE, HOLD_EXPIRED, UNKNOWN_SCOPE, ...).
      Introspection work; still sign. A signature proves "the ledger
      had this content at this time", a different axis from freshness
      or suspected contradiction.
  3 = integrity problems (HASH_CHAIN, BROKEN_CHAIN incl. self/cyclic
      supersedes, DUPLICATE_ID). Do not sign; report.
  2 = input unreadable or malformed (missing ledger, invalid JSON,
      duplicate JSON keys, missing/mistyped core fields, malformed
      auxiliary files). Do not sign; report.
  Green is never shown alone: input denominator, unformalised scope,
  quarantine count and classification changes are always printed
  alongside.
"""
import hashlib, json, sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LEDGER = Path(__file__).with_name("claims.jsonl")
SCOPES = Path(__file__).with_name("scopes.json")
ENTRANCE_LOG = Path(__file__).with_name("entrance_log.jsonl")
QUARANTINE = Path(__file__).with_name("quarantine.jsonl")

def preflight_fail(message):
    print(f"error: preflight: {message}", file=sys.stderr)
    sys.exit(2)

def _object_without_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj

def loads_strict(text):
    return json.loads(text, object_pairs_hook=_object_without_duplicate_keys)

def read_text_or_fail(path, label):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        preflight_fail(f"{label} unreadable: {e}")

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
    # A bare datetime is ambiguous; ledger timestamps carry an offset.
    return parsed.tzinfo is not None

def validate_claim(c, line_number):
    label = f"claims.jsonl line {line_number}"
    if "_line" in c:
        preflight_fail(f"{label}: _line is reserved for the checker")
    for required in ("id", "subject", "predicate", "value", "valid_at"):
        if required not in c:
            preflight_fail(f"{label}: missing key {required!r}")
    for field in ("id", "subject", "predicate"):
        if not isinstance(c[field], str) or not c[field]:
            preflight_fail(f"{label}: {field} must be a non-empty string")
    if not isinstance(c["valid_at"], str) or not valid_valid_at(c["valid_at"]):
        preflight_fail(
            f"{label}: valid_at must be an ISO date or offset datetime")
    if "scope" in c and not isinstance(c["scope"], str):
        preflight_fail(f"{label}: scope must be a string (omit it for '')")
    if "owner" in c and (not isinstance(c["owner"], str) or not c["owner"]):
        preflight_fail(
            f"{label}: owner must be a non-empty string (omit it for 'shared')")
    if "supersedes" in c and c["supersedes"] is not None and (
            not isinstance(c["supersedes"], str) or not c["supersedes"]):
        preflight_fail(f"{label}: supersedes must be a claim id or null")
    if "evidence_grade" in c and c["evidence_grade"] not in (
            "measured", "decision", "inference"):
        preflight_fail(f"{label}: evidence_grade is not a known grade")
    if "verdict" in c and c["verdict"] not in (
            "exception", "contradiction", "scope_coarse"):
        preflight_fail(f"{label}: verdict is not a known verdict")
    for field in ("copies_resolved", "unattended"):
        if field in c and not isinstance(c[field], bool):
            preflight_fail(f"{label}: {field} must be a boolean")
    # Receipt/decision/permission text fields: absence or emptiness is
    # a content problem handled later (NO_RECEIPT and friends), but a
    # non-string value is malformed input, not a judgement call.
    for field in ("source", "method", "granted_by", "target",
                  "expiry_condition", "revoke_method", "restated_by",
                  "effective_condition", "effective_judged_by", "filled_by",
                  "decision_reason", "review_condition", "hold_reason"):
        if field in c and c[field] is not None and not isinstance(c[field], str):
            preflight_fail(f"{label}: {field} must be a string")
    if "unverified" in c and c["unverified"] is not None and not isinstance(
            c["unverified"], (str, bool)):
        preflight_fail(f"{label}: unverified must be a string or boolean")

def load():
    if not LEDGER.exists():
        print(f"error: ledger not found: {LEDGER}", file=sys.stderr)
        sys.exit(2)
    claims = []
    stats = {"physical_lines": 0, "claim_lines": 0,
             "skipped_blank": 0, "skipped_comments": 0}
    text = read_text_or_fail(LEDGER, "claims.jsonl")
    for n, raw_line in enumerate(text.splitlines(), 1):
        stats["physical_lines"] += 1
        line = raw_line.strip()
        if not line:
            stats["skipped_blank"] += 1
            continue
        if line.startswith("#"):
            # Header comments are part of the format. A comment after
            # claims have started is indistinguishable from a claim
            # that was commented out, so it stops the check instead
            # of being silently skipped.
            if claims:
                preflight_fail(
                    f"claims.jsonl line {n}: comment after claims started; "
                    "refusing to skip it silently")
            stats["skipped_comments"] += 1
            continue
        try:
            c = loads_strict(line)
        except (json.JSONDecodeError, ValueError) as e:
            preflight_fail(f"claims.jsonl line {n}: invalid JSON: {e}")
        if not isinstance(c, dict):
            preflight_fail(f"claims.jsonl line {n}: not a JSON object")
        validate_claim(c, n)
        c["_line"] = n
        claims.append(c)
        stats["claim_lines"] += 1
    return claims, stats

def key(c):
    # owner: which individual/shelf the claim belongs to ('shared' default).
    # Orthogonal to scope: same subject/predicate/scope under different
    # owners is a shelf difference, not a contradiction.
    return (c["subject"], c["predicate"], c.get("scope", ""),
            c.get("owner", "shared"))

def load_scopes():
    if not SCOPES.exists():
        return {}, "missing(0)"
    try:
        registry = loads_strict(read_text_or_fail(SCOPES, "scopes.json"))
    except (json.JSONDecodeError, ValueError) as e:
        preflight_fail(f"scopes.json: invalid JSON: {e}")
    if not isinstance(registry, dict):
        preflight_fail("scopes.json: root must be a JSON object")
    scopes = registry.get("scopes", {})
    aliases = registry.get("aliases", {})
    if not isinstance(scopes, dict) or not all(
            isinstance(k, str) and (v is None or isinstance(v, str))
            for k, v in scopes.items()):
        preflight_fail("scopes.json: scopes must map strings to strings/null")
    if not isinstance(aliases, dict) or not all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in aliases.items()):
        preflight_fail("scopes.json: aliases must map strings to strings")
    return scopes, f"loaded({len(scopes)})"

def load_jsonl_aux(path, label):
    if not path.exists():
        return [], "missing(0)"
    entries = []
    blank = 0
    text = read_text_or_fail(path, label)
    for n, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            blank += 1
            continue
        try:
            entry = loads_strict(line)
        except (json.JSONDecodeError, ValueError) as e:
            preflight_fail(f"{label} line {n}: invalid JSON: {e}")
        if not isinstance(entry, dict):
            preflight_fail(f"{label} line {n}: not a JSON object")
        entries.append(entry)
    return entries, f"loaded({len(entries)},blank={blank})"

def ancestors(scope, parents):
    """scope itself plus every ancestor up to '' (cycle-safe)."""
    seen, cur = [], scope
    while cur not in seen:
        seen.append(cur)
        if cur == "":
            break
        cur = parents.get(cur, "")
    return seen

def main():
    # Preflight: every input the checker will rely on must parse and
    # be counted before any contradiction judgement is made. A green
    # result over a partially-read input is the failure this prevents.
    claims, ledger_stats = load()
    parents, scopes_status = load_scopes()
    entrance_entries, entrance_status = load_jsonl_aux(
        ENTRANCE_LOG, "entrance_log.jsonl")
    for n, entry in enumerate(entrance_entries, 1):
        added = entry.get("claims_added", 0)
        if not isinstance(added, int) or isinstance(added, bool) or added < 0:
            preflight_fail(
                f"entrance_log.jsonl entry {n}: claims_added must be a "
                "non-negative integer")
    quarantine_entries, quarantine_status = load_jsonl_aux(
        QUARANTINE, "quarantine.jsonl")
    problems = []

    # Hash chain: each claim carries prev_hash and hash =
    # sha256(canonical JSON of the claim without the hash field).
    prev = "GENESIS"
    for c in claims:
        if c.get("prev_hash") != prev:
            problems.append(("HASH_CHAIN", f'{c["id"]} prev_hash mismatch'))
        body = {k: v for k, v in c.items() if k not in ("hash", "_line")}
        digest = hashlib.sha256(json.dumps(
            body, ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest()
        if c.get("hash") != digest:
            problems.append(("HASH_CHAIN", f'{c["id"]} hash mismatch (tampered or unhashed)'))
        prev = c.get("hash", prev)

    seen_ids = set()
    for c in claims:
        if c["id"] in seen_ids:
            problems.append(("DUPLICATE_ID", f'{c["id"]} appears more than once'))
        seen_ids.add(c["id"])
    by_id = {c["id"]: c for c in claims}
    # Only valid supersedes inactivate a claim: a broken reference
    # (missing target or key mismatch) must not hide the target from
    # contradiction checks.
    superseded = {c["supersedes"] for c in claims
                  if c.get("supersedes") in by_id
                  and key(by_id[c["supersedes"]]) == key(c)}

    for c in claims:
        sup = c.get("supersedes")
        if sup:
            if sup not in by_id:
                problems.append(("BROKEN_CHAIN", f'{c["id"]} supersedes missing {sup}'))
            elif key(by_id[sup]) != key(c):
                problems.append(("BROKEN_CHAIN",
                    f'{c["id"]} supersedes {sup} but subject/predicate/scope/owner differ'))
        for field in ("source", "method", "unverified"):
            if field not in c or c[field] is None or c[field] == "":
                problems.append(("NO_RECEIPT", f'{c["id"]} missing {field}'))

    # Self/cyclic supersedes: claims in a cycle all vanish from active.
    # Report each cycle once, naming only its actual members.
    reported_cycles = set()
    for c in claims:
        path, cur = [], c["id"]
        while cur in by_id and by_id[cur].get("supersedes"):
            if cur in path:
                cycle = frozenset(path[path.index(cur):])
                if cycle not in reported_cycles:
                    reported_cycles.add(cycle)
                    problems.append(("BROKEN_CHAIN",
                        f'supersedes cycle among {sorted(cycle)}'))
                break
            path.append(cur)
            cur = by_id[cur]["supersedes"]

    active = [c for c in claims if c["id"] not in superseded]
    groups = {}
    for c in active:
        groups.setdefault(key(c), []).append(c)
    for (subj, pred, scope, owner), cs in sorted(groups.items()):
        values = {json.dumps(c["value"], ensure_ascii=False, sort_keys=True) for c in cs}
        if len(values) > 1:
            detail = "; ".join(f'{c["id"]}={c["value"]!r} @{c["valid_at"]} via {c.get("source", "?")}' for c in cs)
            label = f"{subj}.{pred}" + (f"[{scope}]" if scope else "") + (f"@{owner}" if owner != "shared" else "")
            problems.append(("CONTRADICTION", f"{label}: {detail}"))

    # Evidence-grade inversion: a claim superseding a higher-grade claim
    # with a lower grade (inference overwriting measurement) is flagged.
    grade_rank = {"measured": 3, "decision": 2, "inference": 1}
    for c in claims:
        sup = c.get("supersedes")
        if sup and sup in by_id:
            g_new = grade_rank.get(c.get("evidence_grade", ""), 0)
            g_old = grade_rank.get(by_id[sup].get("evidence_grade", ""), 0)
            if g_new and g_old and g_new < g_old:
                problems.append(("GRADE_INVERSION",
                    f'{c["id"]} ({c["evidence_grade"]}) supersedes '
                    f'{sup} ({by_id[sup]["evidence_grade"]}); '
                    f'lower-grade evidence overwriting higher-grade'))

    # Copies: a claim may list where its value is copied (cron bodies,
    # templates, docs). When a claim is superseded, its copies must be
    # re-pointed or replaced by a reference; a superseded claim whose
    # copies were never declared resolved is a stale-copy warning.
    # The ledger being right does not help if the executed place reads
    # an old copy.
    successors_by_id = {}
    for x in claims:
        if x.get("supersedes"):
            successors_by_id.setdefault(x["supersedes"], []).append(x)
    def descendants(cid):
        seen = set()
        stack = [(x, True) for x in successors_by_id.get(cid, [])]
        while stack:
            x, direct = stack.pop()
            if x["id"] in seen:
                continue
            seen.add(x["id"])
            yield x, direct
            stack.extend((y, False)
                         for y in successors_by_id.get(x["id"], []))
    def copies_shape_ok(v):
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    for c in claims:
        if "copies" in c and not copies_shape_ok(c["copies"]):
            problems.append(("COPIES_SHAPE",
                f'{c["id"]} copies must be a list of strings: '
                f'{c["copies"]!r}'))
    for c in claims:
        if c["id"] in superseded and c.get("copies") and copies_shape_ok(c["copies"]):
            # A resolution declared further down the chain also counts,
            # but only if it names every copy this claim listed; a
            # descendant resolving a different (smaller) copy set must
            # not silently clear this claim's copies. A direct
            # successor's bare copies_resolved still counts, as before.
            resolved = any(
                x.get("copies_resolved")
                and (direct
                     or (copies_shape_ok(x.get("copies"))
                         and set(c["copies"]) <= set(x["copies"])))
                for x, direct in descendants(c["id"]))
            if not resolved:
                problems.append(("STALE_COPY",
                    f'{c["id"]} superseded but copies not declared resolved: '
                    f'{c["copies"]}'))

    for c in active:
        scope = c.get("scope", "")
        if scope and scope not in parents:
            problems.append(("UNKNOWN_SCOPE",
                f'{c["id"]} scope {scope!r} not in scopes.json'))
    by_pair = {}
    for c in active:
        by_pair.setdefault((c["subject"], c["predicate"], c.get("owner", "shared")), []).append(c)
    for (subj, pred, owner), cs in sorted(by_pair.items()):
        for i, a in enumerate(cs):
            for b in cs[i + 1:]:
                sa, sb = a.get("scope", ""), b.get("scope", "")
                if sa == sb:
                    continue  # same key: CONTRADICTION check covers it
                va = json.dumps(a["value"], ensure_ascii=False, sort_keys=True)
                vb = json.dumps(b["value"], ensure_ascii=False, sort_keys=True)
                if va == vb:
                    continue
                if sa in ancestors(sb, parents) or sb in ancestors(sa, parents):
                    problems.append(("OVERLAP",
                        f"{subj}.{pred}: {a['id']}={a['value']!r}[{sa or 'unconditional'}] vs "
                        f"{b['id']}={b['value']!r}[{sb or 'unconditional'}] "
                        f"(exception or contradiction?)"))

    # Verdict calibration: adjudication claims carry verdict in
    # {exception, contradiction, scope_coarse}. If scope_coarse piles up
    # on one scope branch, the tree cut is wrong there.
    coarse = {}
    for c in claims:
        if c.get("verdict") == "scope_coarse":
            coarse[c.get("scope", "")] = coarse.get(c.get("scope", ""), 0) + 1
    for scope, n in sorted(coarse.items()):
        if n >= 3:
            problems.append(("SCOPE_TREE",
                f"scope {scope or 'unconditional'!r}: {n} scope_coarse verdicts, "
                f"tree cut is a re-cut candidate"))

    # Entrance log: each record-closing leaves {claims_added: N}. A long
    # run of zeros while corrections happen means the entrance died.
    # (Parsing happened in preflight; malformed lines exit 2 there.)
    recent = entrance_entries[-30:]
    if len(recent) >= 10 and all(e.get("claims_added", 0) == 0 for e in recent):
        problems.append(("ENTRANCE",
            f"last {len(recent)} entrance log entries all claim 0 added; "
            f"entrance may be ritual-only"))

    if quarantine_entries:
        problems.append(("QUARANTINE",
            f"{len(quarantine_entries)} claim(s) awaiting scope adjudication "
            f"in quarantine.jsonl"))

    # Ledger dates (review_after, hold_until, last_restated_at) are
    # JST calendar dates. Pin "today" to Asia/Tokyo so the verdict
    # does not depend on the caller's TZ environment: the same ledger
    # must not be exit 0 under UTC and exit 1 under JST.
    today_date = datetime.now(ZoneInfo("Asia/Tokyo")).date()
    today = today_date.isoformat()
    for c in active:
        # Permission freshness: a fully-specified permission lives
        # longest in the ledger. If the grantor has not restated it in
        # 90 days, it drops to "ask again", not to prohibition.
        if c.get("predicate", "").startswith("permission"):
            for field in ("granted_by", "target", "expiry_condition",
                          "revoke_method", "last_restated_at",
                          "restated_by", "effective_condition"):
                if field not in c or c[field] is None or c[field] == "":
                    problems.append(("PERMISSION_INCOMPLETE",
                        f'{c["id"]} permission missing {field}; '
                        f'freshness/seven-point check cannot pass silently'))
            # Freshness is restored only by the grantor restating it.
            # An agent reading the old permission back does not count:
            # restated_by must name the grantor, not the agent.
            rb = c.get("restated_by")
            if rb and c.get("granted_by") and rb != c["granted_by"]:
                problems.append(("PERMISSION_STALE",
                    f'{c["id"]} {c["subject"]}.{c["predicate"]} restated_by '
                    f'{rb!r} is not the grantor {c["granted_by"]!r}; '
                    f'freshness not restored, re-ask the grantor'))
            lr = c.get("last_restated_at")
            if lr:
                try:
                    age = (today_date - date.fromisoformat(lr)).days
                except (ValueError, TypeError):
                    problems.append(("NO_RECEIPT",
                        f'{c["id"]} last_restated_at {lr!r} is not an ISO date'))
                    age = None
                if age is not None and age > 90:
                    # Two kinds: permissions used in conversation are
                    # re-asked just before next use (sleeping until then,
                    # no daily ritual warning); permissions embedded in
                    # unattended runs cannot be re-asked at use time, so
                    # staleness stops them.
                    if c.get("unattended"):
                        problems.append(("PERMISSION_STALE_STOP",
                            f'{c["id"]} {c["subject"]}.{c["predicate"]} last restated '
                            f'{lr} ({age} days ago), unattended: stop until re-asked'))
                    else:
                        problems.append(("PERMISSION_STALE",
                            f'{c["id"]} {c["subject"]}.{c["predicate"]} last restated '
                            f'{lr} ({age} days ago); re-ask just before next use'))
        # Contradiction held deliberately: hold_reason + hold_until.
        # When the hold expires the contradiction must be revisited,
        # not silently kept.
        hu = c.get("hold_until")
        if hu:
            try:
                hu = date.fromisoformat(hu).isoformat()
            except (ValueError, TypeError):
                problems.append(("NO_RECEIPT",
                    f'{c["id"]} hold_until {hu!r} is not an ISO date'))
                hu = None
        if hu and hu < today:
            problems.append(("HOLD_EXPIRED",
                f'{c["id"]} {c["subject"]}.{c["predicate"]} hold expired {hu} '
                f'(reason was: {c.get("hold_reason", "?")}); adjudicate or re-hold'))
        ra = c.get("review_after")
        if ra:
            try:
                ra = date.fromisoformat(ra).isoformat()
            except (ValueError, TypeError):
                problems.append(("NO_RECEIPT",
                    f'{c["id"]} review_after {ra!r} is not an ISO date'))
                ra = None
        if ra and ra < today:
            problems.append(("STALE", f'{c["id"]} {c["subject"]}.{c["predicate"]} review_after {ra} passed'))

    # Green is never shown alone: always print the unformalised scope,
    # quarantine count and recent classification changes alongside, so
    # "no contradiction" is not read as "correct".
    memory_md = Path.home() / "MEMORY.md"
    if memory_md.exists():
        try:
            bullets = sum(
                1 for l in memory_md.read_text(encoding="utf-8").splitlines()
                if l.strip().startswith("- "))
        except (OSError, UnicodeDecodeError):
            bullets = "unreadable"
    else:
        bullets = "missing"
    qn = len(quarantine_entries)
    class_changes = [c for c in claims
                     if c.get("predicate") == "classification_change"]
    print(f"preflight: ledger_lines={ledger_stats['physical_lines']} "
          f"claim_lines={ledger_stats['claim_lines']} "
          f"skipped_blank={ledger_stats['skipped_blank']} "
          f"skipped_comments={ledger_stats['skipped_comments']} "
          f"scopes={scopes_status} entrance_log={entrance_status} "
          f"quarantine={quarantine_status}")
    print(f"claims={len(claims)} active={len(active)} superseded={len(superseded)}")
    print(f"context: formalised={len(active)} active claims; "
          f"unformalised=MEMORY.md {bullets} bullets (not checked); "
          f"quarantine={qn}; classification_changes={len(class_changes)}"
          + (f" latest={class_changes[-1]['id']}@{class_changes[-1]['valid_at']}"
             if class_changes else ""))
    if not problems:
        print("OK: no contradiction within formalised scope "
              "(not a claim that the memory is correct)")
        return 0
    for kind, msg in problems:
        print(f"{kind}: {msg}")
    if any(k in ("HASH_CHAIN", "BROKEN_CHAIN", "DUPLICATE_ID")
           for k, _ in problems):
        return 3
    return 1

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        # A crash must not exit 1: cron reads 1 as "content problems,
        # sign anyway". Exit 2 = ledger unreadable / checker died,
        # do not sign, report.
        print(f"CHECKER_CRASH: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)
