#!/usr/bin/env python3
"""Tests for check.py. Run: python3 test_check.py

Each test builds a throwaway ledger in a temp dir (claims.jsonl +
scopes.json + check.py copied in) and runs the checker as a subprocess,
asserting exit code and output markers. Hashes are computed the same
way append.py does, so HASH_CHAIN passes unless the test breaks it.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).parent

def claim(cid, subject="s", predicate="p", value=1, supersedes=None, **kw):
    c = {"id": cid, "subject": subject, "predicate": predicate,
         "scope": "", "owner": "shared", "value": value,
         "valid_at": "2026-12-14", "source": "test", "method": "test",
         "unverified": "none", "supersedes": supersedes,
         "review_after": None}
    c.update(kw)
    return c

def chain(claims):
    prev = "GENESIS"
    for c in claims:
        c["prev_hash"] = prev
        body = {k: v for k, v in c.items() if k != "hash"}
        c["hash"] = hashlib.sha256(json.dumps(
            body, ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest()
        prev = c["hash"]
    return claims

def run(claims, scopes=None, raw_lines=None, env=None, aux=None,
        scopes_raw=None):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        shutil.copy(HERE / "check.py", td / "check.py")
        if raw_lines is not None:
            (td / "claims.jsonl").write_text(raw_lines, encoding="utf-8")
        else:
            lines = ["# test ledger"] + [
                json.dumps(c, ensure_ascii=False) for c in chain(claims)]
            (td / "claims.jsonl").write_text(
                "\n".join(lines) + "\n", encoding="utf-8")
        (td / "scopes.json").write_text(
            scopes_raw if scopes_raw is not None else json.dumps(
                {"scopes": scopes or {"": None}, "aliases": {}}),
            encoding="utf-8")
        for name, text in (aux or {}).items():
            (td / name).write_text(text, encoding="utf-8")
        r = subprocess.run([sys.executable, "check.py"], cwd=td,
                           capture_output=True, text=True,
                           env={**os.environ, **(env or {})})
        return r.returncode, r.stdout + r.stderr

TESTS = []
def test(fn):
    TESTS.append(fn)
    return fn

@test
def clean_ledger_is_green():
    code, out = run([claim("c001")])
    assert code == 0 and "OK:" in out, out

@test
def contradiction_exits_1():
    code, out = run([claim("c001", value=1), claim("c002", value=2)])
    assert code == 1 and "CONTRADICTION" in out, out

@test
def superseded_value_is_not_contradiction():
    code, out = run([claim("c001", value=1),
                     claim("c002", value=2, supersedes="c001")])
    assert code == 0 and "CONTRADICTION" not in out, out

@test
def broken_chain_missing_target():
    code, out = run([claim("c001", supersedes="c999")])
    assert code == 3 and "BROKEN_CHAIN" in out, out

@test
def self_supersedes_is_cycle():
    code, out = run([claim("c001", supersedes="c001")])
    assert code == 3 and "cycle" in out, out

@test
def cyclic_supersedes_detected():
    code, out = run([claim("c001", supersedes="c002"),
                     claim("c002", value=2, supersedes="c001")])
    assert code == 3 and "cycle" in out, out

@test
def duplicate_id_exits_3():
    code, out = run([claim("c001"), claim("c001", value=1)])
    assert code == 3 and "DUPLICATE_ID" in out, out

@test
def tampered_value_breaks_hash():
    claims = chain([claim("c001")])
    claims[0]["value"] = 999  # rewrite after hashing
    lines = [json.dumps(c, ensure_ascii=False) for c in claims]
    code, out = run([], raw_lines="\n".join(lines) + "\n")
    assert code == 3 and "HASH_CHAIN" in out, out

@test
def no_receipt_missing_source():
    c = claim("c001"); del c["source"]
    code, out = run([c])
    assert code == 1 and "NO_RECEIPT" in out, out

@test
def unverified_false_is_not_no_receipt():
    code, out = run([claim("c001", unverified=False)])
    assert "NO_RECEIPT" not in out, out

@test
def contradiction_without_source_does_not_crash():
    a = claim("c001", value=1); del a["source"]
    code, out = run([a, claim("c002", value=2)])
    assert code == 1 and "CONTRADICTION" in out and "via ?" in out, out

@test
def overlap_ancestor_scope_warns():
    code, out = run(
        [claim("c001", value=1),
         claim("c002", value=2, scope="heavy")],
        scopes={"": None, "work": "", "heavy": "work"})
    assert code == 1 and "OVERLAP" in out, out

@test
def unknown_scope_warns():
    code, out = run([claim("c001", scope="nope")])
    assert code == 1 and "UNKNOWN_SCOPE" in out, out

@test
def grade_inversion_warns():
    code, out = run([
        claim("c001", evidence_grade="measured"),
        claim("c002", value=2, supersedes="c001",
              evidence_grade="inference")])
    assert "GRADE_INVERSION" in out, out

@test
def stale_copy_warns_until_resolved():
    code, out = run([
        claim("c001", copies=["cron body"]),
        claim("c002", value=2, supersedes="c001")])
    assert "STALE_COPY" in out, out
    code, out = run([
        claim("c001", copies=["cron body"]),
        claim("c002", value=2, supersedes="c001", copies_resolved=True)])
    assert "STALE_COPY" not in out, out

@test
def stale_copy_resolved_by_grandchild():
    # c001 -> c002 (unresolved) -> c003 (resolved, same copies):
    # neither c001 nor c002 should warn.
    code, out = run([
        claim("c001", copies=["cron body"]),
        claim("c002", value=2, supersedes="c001", copies=["cron body"]),
        claim("c003", value=2, supersedes="c002", copies=["cron body"],
              copies_resolved=True)])
    assert "STALE_COPY" not in out, out
    # A descendant resolving a smaller copy set does not clear c001.
    code, out = run([
        claim("c001", copies=["cron body", "template"]),
        claim("c002", value=2, supersedes="c001", copies=["cron body"]),
        claim("c003", value=2, supersedes="c002", copies=["cron body"],
              copies_resolved=True)])
    assert "STALE_COPY: c001" in out, out
    assert "STALE_COPY: c002" not in out, out

@test
def copies_shape_rejects_string_and_dict_list():
    # copies as a bare string: set("body") is a character set, and a
    # grandchild with copies="cron body" would silently clear it.
    code, out = run([
        claim("c001", copies="body"),
        claim("c002", value=2, supersedes="c001", copies=["x"]),
        claim("c003", value=2, supersedes="c002", copies="cron body",
              copies_resolved=True)])
    assert code == 1 and "COPIES_SHAPE" in out, out
    # copies as a list of dicts: set() would raise TypeError and the
    # checker would crash (exit 2) instead of warning.
    code, out = run([
        claim("c001", copies=[{"where": "cron body"}]),
        claim("c002", value=2, supersedes="c001", copies=["cron body"],
              copies_resolved=True)])
    assert code == 1 and "COPIES_SHAPE" in out, out
    # Ancestor dict-list, grandchild proper list resolving: without
    # the shape guard before STALE_COPY this reaches set() on dicts
    # and crashes instead of warning.
    code, out = run([
        claim("c001", copies=[{"where": "cron body"}]),
        claim("c002", value=2, supersedes="c001", copies=["cron body"]),
        claim("c003", value=2, supersedes="c002", copies=["cron body"],
              copies_resolved=True)])
    assert code == 1 and "COPIES_SHAPE" in out, out
    # Direct successor with a proper list still resolves (unchanged).
    code, out = run([
        claim("c001", copies=["cron body"]),
        claim("c002", value=2, supersedes="c001", copies=["cron body"],
              copies_resolved=True)])
    assert "COPIES_SHAPE" not in out and "STALE_COPY" not in out, out

@test
def stale_review_after_warns():
    code, out = run([claim("c001", review_after="2020-01-01")])
    assert "STALE:" in out, out

@test
def stale_uses_jst_date_not_caller_tz():
    # review_after = yesterday in JST is stale even when the caller
    # runs under TZ=UTC (where "today" lags JST by 9 hours, covering
    # the 07:44 JST daily-check window).
    yesterday_jst = (datetime.now(ZoneInfo("Asia/Tokyo")).date()
                     - timedelta(days=1)).isoformat()
    code, out = run([claim("c001", review_after=yesterday_jst)],
                    env={"TZ": "UTC"})
    assert code == 1 and "STALE:" in out, out

@test
def permission_stale_conversational():
    code, out = run([claim(
        "c001", predicate="permission_x",
        last_restated_at="2020-01-01")])
    assert code == 1 and "PERMISSION_STALE:" in out, out

@test
def permission_restated_by_non_grantor_is_stale():
    today_jst = datetime.now(ZoneInfo("Asia/Tokyo")).date().isoformat()
    base = dict(predicate="permission_x", granted_by="master",
                target="notes", expiry_condition="revoked",
                revoke_method="say so", last_restated_at=today_jst,
                effective_condition="always")
    # The agent reading the old permission back does not restore
    # freshness: restated_by must be the grantor.
    code, out = run([claim("c001", restated_by="muse", **base)])
    assert code == 1 and "PERMISSION_STALE:" in out, out
    assert "PERMISSION_INCOMPLETE" not in out, out
    code, out = run([claim("c001", restated_by="master", **base)])
    assert code == 0 and "PERMISSION_STALE" not in out, out

@test
def permission_stale_unattended_exits_1():
    code, out = run([claim(
        "c001", predicate="permission_x",
        last_restated_at="2020-01-01", unattended=True)])
    assert code == 1 and "PERMISSION_STALE_STOP" in out, out

@test
def bad_last_restated_at_does_not_skip_other_checks():
    code, out = run([claim(
        "c001", predicate="permission_x", last_restated_at="not-a-date",
        review_after="2020-01-01", hold_until="2020-01-01",
        hold_reason="test")])
    assert "NO_RECEIPT" in out and "STALE:" in out \
        and "HOLD_EXPIRED" in out, out

@test
def invalid_json_line_exits_2_with_line_number():
    good = json.dumps(chain([claim("c001")])[0], ensure_ascii=False)
    code, out = run([], raw_lines=good + "\nnot json\n")
    assert code == 2 and "line 2" in out, out

@test
def non_object_line_exits_2():
    code, out = run([], raw_lines="[]\n")
    assert code == 2 and "not a JSON object" in out, out

@test
def missing_required_key_exits_2():
    code, out = run([], raw_lines='{"id": "c001"}\n')
    assert code == 2 and "missing key" in out, out

@test
def permission_without_last_restated_at_warns():
    code, out = run([claim("c001", predicate="permission_x")])
    assert "PERMISSION_INCOMPLETE" in out, out

@test
def permission_without_restated_by_warns():
    today_jst = datetime.now(ZoneInfo("Asia/Tokyo")).date().isoformat()
    code, out = run([claim(
        "c001", predicate="permission_x", granted_by="master",
        target="notes", expiry_condition="revoked",
        revoke_method="say so", last_restated_at=today_jst,
        effective_condition="always")])
    assert code == 1 and "PERMISSION_INCOMPLETE" in out, out
    assert "restated_by" in out, out

@test
def broken_supersedes_does_not_hide_contradiction():
    code, out = run([
        claim("c001", value=1),
        claim("c002", value=2),
        claim("c003", subject="other", value=3, supersedes="c001")])
    assert code == 3 and "BROKEN_CHAIN" in out and "CONTRADICTION" in out, out

@test
def cycle_reported_once_with_members_only():
    code, out = run([
        claim("c001", supersedes="c002"),
        claim("c002", value=2, supersedes="c001"),
        claim("c003", subject="other", value=3, supersedes="c001")])
    assert out.count("supersedes cycle") == 1, out
    assert "c003" not in out.split("supersedes cycle")[1].splitlines()[0], out

@test
def bad_review_after_date_warns_not_crashes():
    code, out = run([claim("c001", review_after="not-a-date")])
    assert "NO_RECEIPT" in out, out

@test
def malformed_owner_exits_2_not_1():
    # G5: a malformed claim already in the ledger (non-string owner)
    # must not make check.py die with exit 1; cron reads 1 as
    # "content problems, sign anyway". Preflight now names the field
    # instead of relying on the crash guard.
    code, out = run([claim("c001", owner=["x"])])
    assert code == 2 and "owner must be" in out, (code, out)

@test
def preflight_denominator_counts_skipped_lines():
    good = json.dumps(chain([claim("c001")])[0], ensure_ascii=False)
    code, out = run([], raw_lines="# header\n\n" + good + "\n")
    assert code == 0, out
    assert "preflight: ledger_lines=3 claim_lines=1 skipped_blank=1 " \
        "skipped_comments=1" in out, out
    assert "entrance_log=missing(0)" in out, out
    assert "quarantine=missing(0)" in out, out

@test
def comment_after_claims_exits_2():
    # A commented-out claim must not vanish from the denominator.
    good = json.dumps(chain([claim("c001")])[0], ensure_ascii=False)
    code, out = run([], raw_lines=good + "\n# {\"id\": \"c002\"}\n")
    assert code == 2 and "comment after claims" in out, (code, out)

@test
def duplicate_json_key_exits_2():
    # json.loads would silently keep the second value; the ledger
    # line is ambiguous and must stop in preflight.
    raw = ('{"id": "c001", "subject": "s", "predicate": "p", '
           '"value": 1, "value": 2, "valid_at": "2026-12-14"}\n')
    code, out = run([], raw_lines=raw)
    assert code == 2 and "duplicate JSON key 'value'" in out, (code, out)

@test
def malformed_core_fields_exit_2():
    cases = [
        ({"scope": None}, "scope must be"),
        ({"subject": ""}, "subject must be"),
        ({"valid_at": "not-a-date"}, "valid_at must be"),
        ({"valid_at": "2026-12-14T03:14:00"}, "valid_at must be"),
        ({"evidence_grade": "vibes"}, "evidence_grade"),
        ({"verdict": "whatever"}, "verdict"),
        ({"copies_resolved": "yes"}, "copies_resolved must be"),
        ({"source": ["test"]}, "source must be"),
        ({"_line": 99}, "_line is reserved"),
        ({"owner": ""}, "owner must be"),
        ({"supersedes": ""}, "supersedes must be"),
        ({"unattended": 1}, "unattended must be"),
        ({"unverified": ["x"]}, "unverified must be"),
        ({"predicate": ""}, "predicate must be"),
        ({"method": ["test"]}, "method must be"),
    ]
    for kw, marker in cases:
        code, out = run([claim("c001", **kw)])
        assert code == 2 and marker in out, (kw, code, out)
    code, out = run([claim("")])
    assert code == 2 and "id must be" in out, (code, out)
    # Offset datetimes are part of the existing ledger format.
    code, out = run([claim("c001", valid_at="2026-12-14T03:14+09:00")])
    assert code == 0, out

@test
def malformed_auxiliary_files_exit_2():
    code, out = run([claim("c001")], scopes_raw="{not json")
    assert code == 2 and "scopes.json" in out, (code, out)
    code, out = run([claim("c001")],
                    scopes_raw='{"scopes": {}, "scopes": {}}')
    assert code == 2 and "duplicate JSON key" in out, (code, out)
    code, out = run([claim("c001")],
                    aux={"entrance_log.jsonl": "not json\n"})
    assert code == 2 and "entrance_log.jsonl line 1" in out, (code, out)
    code, out = run([claim("c001")],
                    aux={"entrance_log.jsonl": '{"claims_added": -1}\n'})
    assert code == 2 and "claims_added" in out, (code, out)
    code, out = run([claim("c001")],
                    aux={"quarantine.jsonl": "[]\n"})
    assert code == 2 and "quarantine.jsonl line 1" in out, (code, out)
    code, out = run([claim("c001")], scopes_raw="[]")
    assert code == 2 and "root must be" in out, (code, out)
    code, out = run([claim("c001")],
                    scopes_raw='{"scopes": {"work": 1}, "aliases": {}}')
    assert code == 2 and "scopes must map" in out, (code, out)
    code, out = run([claim("c001")],
                    scopes_raw='{"scopes": {}, "aliases": {"w": 1}}')
    assert code == 2 and "aliases must map" in out, (code, out)
    code, out = run(
        [claim("c001")],
        aux={"entrance_log.jsonl":
             '{"claims_added": 1, "claims_added": 2}\n'})
    assert code == 2 and "duplicate JSON key" in out, (code, out)
    code, out = run(
        [claim("c001")],
        aux={"quarantine.jsonl": '{"reason": "x", "reason": "y"}\n'})
    assert code == 2 and "duplicate JSON key" in out, (code, out)
    code, out = run(
        [claim("c001")],
        aux={"entrance_log.jsonl": '{"claims_added": true}\n'})
    assert code == 2 and "claims_added" in out, (code, out)

@test
def preflight_output_reports_auxiliary_state_and_missing_memory():
    code, out = run(
        [claim("c001")],
        aux={"entrance_log.jsonl": '\n{"claims_added": 1}\n',
             "quarantine.jsonl": "\n\n"},
        env={"HOME": "/nonexistent-memory-ledger-test-home"})
    assert code == 0, (code, out)
    assert "scopes=loaded(1)" in out, out
    assert "entrance_log=loaded(1,blank=1)" in out, out
    assert "quarantine=loaded(0,blank=2)" in out, out
    assert "unformalised=MEMORY.md missing bullets" in out, out

@test
def checker_crash_exits_2_not_1():
    # Guard the top-level except: a crash inside main() must exit 2,
    # never 1 (cron reads 1 as "content problems, sign anyway").
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        source = (HERE / "check.py").read_text(encoding="utf-8")
        source = source.replace(
            "sys.exit(main())",
            "raise RuntimeError('injected crash')", 1)
        (td / "check.py").write_text(source, encoding="utf-8")
        (td / "claims.jsonl").write_text(
            json.dumps(chain([claim("c001")])[0]) + "\n", encoding="utf-8")
        (td / "scopes.json").write_text(
            json.dumps({"scopes": {"": None}, "aliases": {}}),
            encoding="utf-8")
        r = subprocess.run([sys.executable, "check.py"], cwd=td,
                           capture_output=True, text=True)
        out = r.stdout + r.stderr
        assert r.returncode == 2 and "CHECKER_CRASH" in out, (r.returncode, out)

def main():
    failed = 0
    for fn in TESTS:
        try:
            fn()
            print(f"ok   {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}\n{e}")
        except Exception as e:  # a crash is a failure, not the end of the run
            failed += 1
            print(f"FAIL {fn.__name__}\n{type(e).__name__}: {e}")
    print(f"{len(TESTS) - failed}/{len(TESTS)} passed")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
