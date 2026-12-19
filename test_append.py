#!/usr/bin/env python3
"""Tests for append.py. Run: python3 test_append.py

Each test builds a throwaway ledger in a temp dir (append.py + check.py
copied in, optional claims.jsonl / scopes.json), pipes one claim into
append.py as a subprocess, and asserts exit code, ledger bytes and
quarantine records. append.py takes an fcntl lock, so this needs a POSIX
host (the Muse VM, or WSL/Linux when developing on Windows).
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
SCOPES = {"scopes": {"work": "", "light": "work", "heavy": "work"},
          "aliases": {"軽い作業": "light", "light-work": "light"}}

def claim(**kw):
    c = {"subject": "s", "predicate": "p", "scope": "", "owner": "shared",
         "value": 1, "valid_at": "2026-12-15", "source": "test",
         "method": "test", "unverified": "none", "supersedes": None,
         "review_after": None}
    c.update(kw)
    return c

PERMISSION = {"predicate": "permission.run", "granted_by": "master",
              "target": "cron job", "expiry_condition": "until revoked",
              "revoke_method": "master says stop",
              "last_restated_at": "2026-12-15", "restated_by": "master",
              "effective_condition": "immediate"}

def hashed(c):
    body = {k: v for k, v in c.items() if k != "hash"}
    return hashlib.sha256(json.dumps(
        body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()

def chain(claims):
    prev = "GENESIS"
    for c in claims:
        c["prev_hash"] = prev
        c["hash"] = hashed(c)
        prev = c["hash"]
    return claims

class Ledger:
    """A temp dir holding one ledger. Use as a context manager."""
    def __init__(self, existing=(), scopes=SCOPES):
        self.existing, self.scopes = list(existing), scopes

    def __enter__(self):
        self._td = tempfile.TemporaryDirectory()
        self.dir = Path(self._td.name)
        for name in ("append.py", "check.py"):
            shutil.copy(HERE / name, self.dir / name)
        lines = ["# test ledger"] + [json.dumps(c, ensure_ascii=False)
                                     for c in chain(self.existing)]
        self.ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if self.scopes is not None:
            (self.dir / "scopes.json").write_text(
                json.dumps(self.scopes, ensure_ascii=False), encoding="utf-8")
        return self

    def __exit__(self, *exc):
        self._td.cleanup()

    @property
    def ledger(self):
        return self.dir / "claims.jsonl"

    def append(self, c, optimize=False):
        # optimize=True runs under PYTHONOPTIMIZE=1 (same as python3 -O),
        # which strips assert statements.
        env = {**os.environ, "PYTHONOPTIMIZE": "1"} if optimize else None
        r = subprocess.run([sys.executable, "append.py"], cwd=self.dir,
                           input=json.dumps(c, ensure_ascii=False),
                           capture_output=True, text=True, encoding="utf-8",
                           env=env)
        return r.returncode, r.stdout + r.stderr

    def append_raw(self, text):
        r = subprocess.run([sys.executable, "append.py"], cwd=self.dir,
                           input=text, capture_output=True, text=True,
                           encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def check(self):
        r = subprocess.run([sys.executable, "check.py"], cwd=self.dir,
                           capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def claims(self):
        return [json.loads(l) for l in
                self.ledger.read_text(encoding="utf-8").splitlines()
                if l.strip() and not l.startswith("#")]

    def quarantine(self):
        q = self.dir / "quarantine.jsonl"
        if not q.exists():
            return []
        return [json.loads(l) for l in
                q.read_text(encoding="utf-8").splitlines() if l.strip()]

    def snapshot(self):
        return self.ledger.read_bytes()

TESTS = []
def test(fn):
    TESTS.append(fn)
    return fn

# --- hash chain -----------------------------------------------------------

@test
def first_append_links_to_genesis():
    with Ledger() as L:
        code, out = L.append(claim())
        assert code == 0 and "appended c001" in out, out
        [c] = L.claims()
        assert c["prev_hash"] == "GENESIS", c
        assert c["hash"] == hashed(c), c

@test
def second_append_links_to_previous_hash():
    with Ledger() as L:
        L.append(claim(subject="a"))
        L.append(claim(subject="b"))
        a, b = L.claims()
        assert b["prev_hash"] == a["hash"], (a, b)
        assert b["hash"] == hashed(b), b

@test
def appended_ledger_passes_check():
    # The hash append.py writes must be the hash check.py recomputes.
    with Ledger(existing=[dict(claim(subject="old"), id="c001")]) as L:
        L.append(claim(subject="a", value="日本語の値"))
        L.append(claim(subject="b", scope="light"))
        code, out = L.check()
        assert code == 0 and "OK:" in out, out

# --- IDs ------------------------------------------------------------------

@test
def auto_id_is_max_plus_one():
    existing = [dict(claim(subject="a"), id="c001"),
                dict(claim(subject="b"), id="c007"),
                dict(claim(subject="c"), id="note-x")]
    with Ledger(existing=existing) as L:
        code, out = L.append(claim(subject="d"))
        assert code == 0 and "appended c008" in out, out

@test
def explicit_id_is_kept():
    with Ledger() as L:
        code, out = L.append(claim(id="muse-42"))
        assert code == 0 and L.claims()[0]["id"] == "muse-42", out

@test
def duplicate_id_rejected_ledger_unchanged():
    with Ledger(existing=[dict(claim(), id="c001")]) as L:
        before = L.snapshot()
        code, out = L.append(claim(id="c001", subject="other"))
        assert code == 1 and "duplicate claim id" in out, out
        assert L.snapshot() == before

@test
def caller_supplied_hash_fields_rejected():
    for field in ("hash", "prev_hash"):
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(claim(**{field: "x"}))
            assert code == 1 and "hash fields are computed here" in out, out
            assert L.snapshot() == before

# --- scope vocabulary -----------------------------------------------------

@test
def canonical_scope_appended():
    with Ledger() as L:
        code, out = L.append(claim(scope="heavy"))
        assert code == 0 and L.claims()[0]["scope"] == "heavy", out

@test
def alias_resolved_to_canonical():
    with Ledger() as L:
        code, out = L.append(claim(scope="軽い作業"))
        assert code == 0, out
        assert L.claims()[0]["scope"] == "light", L.claims()

@test
def unknown_scope_quarantined_not_appended():
    with Ledger() as L:
        before = L.snapshot()
        code, out = L.append(claim(scope="weekend"))
        assert code == 2 and "QUARANTINED" in out, out
        assert L.snapshot() == before
        [q] = L.quarantine()
        assert q["reason"] == "unknown scope 'weekend'", q
        assert q["claim"]["subject"] == "s" and q["quarantined_at"], q

@test
def missing_scopes_file_quarantines_any_named_scope():
    with Ledger(scopes=None) as L:
        code, out = L.append(claim(scope="work"))
        assert code == 2 and len(L.quarantine()) == 1, out
        code, out = L.append(claim(scope=""))
        assert code == 0, out

@test
def quarantine_appends_not_overwrites():
    with Ledger() as L:
        L.append(claim(scope="x1"))
        L.append(claim(scope="x2"))
        assert [q["claim"]["scope"] for q in L.quarantine()] == ["x1", "x2"]

# --- permission claims ----------------------------------------------------

@test
def permission_missing_points_quarantined():
    p = {k: v for k, v in PERMISSION.items()
         if k not in ("expiry_condition", "revoke_method")}
    with Ledger() as L:
        before = L.snapshot()
        code, out = L.append(claim(**p))
        assert code == 2 and "quarantined" in out, out
        assert L.snapshot() == before
        [q] = L.quarantine()
        assert "expiry_condition" in q["reason"], q
        assert "revoke_method" in q["reason"], q

@test
def permission_empty_string_counts_as_missing():
    with Ledger() as L:
        code, out = L.append(claim(**dict(PERMISSION, target="")))
        assert code == 2 and "target" in L.quarantine()[0]["reason"], out

@test
def permission_complete_defaults_filled_by_muse():
    with Ledger() as L:
        code, out = L.append(claim(**PERMISSION))
        assert code == 0, out
        assert L.claims()[0]["filled_by"] == "muse", L.claims()

@test
def permission_filled_by_preserved():
    with Ledger() as L:
        code, out = L.append(claim(**dict(PERMISSION, filled_by="master")))
        assert code == 0 and L.claims()[0]["filled_by"] == "master", out

@test
def non_permission_gets_no_filled_by():
    with Ledger() as L:
        L.append(claim())
        assert "filled_by" not in L.claims()[0]

# --- decision claims / enums ----------------------------------------------

@test
def decision_missing_reason_quarantined():
    with Ledger() as L:
        before = L.snapshot()
        code, out = L.append(claim(evidence_grade="decision",
                                   review_condition="next quarter"))
        assert code == 2, out
        assert L.snapshot() == before
        assert "decision_reason" in L.quarantine()[0]["reason"]

@test
def decision_complete_appended():
    with Ledger() as L:
        code, out = L.append(claim(evidence_grade="decision",
                                   decision_reason="master chose it",
                                   review_condition="next quarter"))
        assert code == 0, out

@test
def invalid_enums_rejected_ledger_unchanged():
    for kw, msg in (({"verdict": "maybe"}, "verdict must be"),
                    ({"evidence_grade": "rumor"}, "evidence_grade must be")):
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(claim(**kw))
            assert code == 1 and msg in out, out
            assert L.snapshot() == before and not L.quarantine()

@test
def rejections_hold_under_python_optimize():
    # Entrance checks must not be assert statements: python3 -O or
    # PYTHONOPTIMIZE=1 in the VM environment would silently drop them.
    cases = ((claim(id="c001", subject="other"), "duplicate claim id"),
             (claim(hash="x"), "hash fields are computed here"),
             (claim(prev_hash="x"), "hash fields are computed here"),
             (claim(verdict="maybe"), "verdict must be"),
             (claim(evidence_grade="rumor"), "evidence_grade must be"))
    for c, msg in cases:
        with Ledger(existing=[dict(claim(), id="c001")]) as L:
            before = L.snapshot()
            code, out = L.append(c, optimize=True)
            assert code == 1 and msg in out, (c, code, out)
            assert L.snapshot() == before and not L.quarantine(), c

@test
def missing_required_keys_rejected():
    # G1: a claim missing subject/predicate/value/valid_at must not
    # enter; one such claim makes every later check.py run exit 2.
    for k in ("subject", "predicate", "value", "valid_at"):
        c = claim(); del c[k]
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(c)
            assert code == 1 and "missing required keys" in out, (k, code, out)
            assert L.snapshot() == before and not L.quarantine(), k

@test
def missing_ledger_file_first_append_works():
    # G2: no claims.jsonl yet — first append creates it, genesis-linked.
    with Ledger() as L:
        L.ledger.unlink()
        code, out = L.append(claim())
        assert code == 0, (code, out)
        rows = L.claims()
        assert len(rows) == 1 and rows[0]["prev_hash"] == "GENESIS", rows

@test
def non_string_key_fields_rejected():
    # G5: subject=5 or owner=["x"] used to append with exit 0 and
    # crash check.py later with exit 1 (= "sign anyway" to cron).
    for kw in ({"subject": 5}, {"owner": ["x"]}, {"predicate": 3},
               {"scope": ["work"]}, {"supersedes": 7}):
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(claim(**kw))
            assert code == 1 and "must be a string" in out, (kw, code, out)
            assert L.snapshot() == before and not L.quarantine(), kw

@test
def null_scope_owner_rejected():
    # G6: scope/owner null is not absent; it crashed check.py
    # against '' / 'shared' claims.
    for kw in ({"scope": None}, {"owner": None}):
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(claim(**kw))
            assert code == 1 and "not null" in out, (kw, code, out)
            assert L.snapshot() == before and not L.quarantine(), kw

@test
def copies_shape_rejected_at_entrance():
    # copies must be a list of strings; a bare string would become a
    # character set in check.py, a dict list would crash it.
    for kw in ({"copies": "cron body"},
               {"copies": [{"where": "cron body"}]},
               {"copies": None}):
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(claim(**kw))
            assert code == 1 and "copies must be a list of strings" in out, (kw, code, out)
            assert L.snapshot() == before and not L.quarantine(), kw
    with Ledger() as L:
        code, out = L.append(claim(copies=["cron body"]))
        assert code == 0, (code, out)

@test
def permission_without_restated_by_quarantined():
    p = {k: v for k, v in PERMISSION.items() if k != "restated_by"}
    with Ledger() as L:
        before = L.snapshot()
        code, out = L.append(claim(**p))
        assert code == 2 and "quarantined" in out, (code, out)
        assert "restated_by" in out, out
        assert L.snapshot() == before and L.quarantine(), out

@test
def preflight_rejected_claims_rejected_at_entrance():
    # Neo's PR #12 review: these ten inputs used to append with exit 0
    # and then stop check.py preflight with exit 2 on every later run.
    cases = (
        ({"valid_at": "2026-12-14T03:14:00"}, "valid_at must be"),
        ({"valid_at": "yesterday"}, "valid_at must be"),
        ({"valid_at": "2026-12-14 03:14"}, "valid_at must be"),
        ({"owner": ""}, "owner must be"),
        ({"supersedes": ""}, "supersedes must be"),
        ({"copies_resolved": "yes"}, "copies_resolved must be"),
        ({"unattended": 1}, "unattended must be"),
        ({"source": ["t"]}, "source must be"),
        ({"method": ["t"]}, "method must be"),
        ({"unverified": ["x"]}, "unverified must be"),
        ({"_line": 5}, "_line is reserved"),
    )
    for kw, marker in cases:
        with Ledger() as L:
            before = L.snapshot()
            code, out = L.append(claim(**kw))
            assert code == 1 and marker in out, (kw, code, out)
            assert L.snapshot() == before and not L.quarantine(), kw
    # The offset-datetime form preflight accepts still enters, and the
    # resulting ledger does not stop at preflight.
    with Ledger() as L:
        code, out = L.append(claim(valid_at="2026-12-14T03:14+09:00"))
        assert code == 0, (code, out)
        code, out = L.check()
        assert code == 0 and "preflight:" in out, (code, out)

@test
def duplicate_json_key_rejected_at_entrance():
    with Ledger() as L:
        before = L.snapshot()
        raw = ('{"subject": "s", "predicate": "p", "value": 1, '
               '"value": 2, "valid_at": "2026-12-15"}')
        code, out = L.append_raw(raw)
        assert code == 1 and "duplicate JSON key 'value'" in out, (code, out)
        assert L.snapshot() == before and not L.quarantine()

def main():
    try:
        import fcntl  # noqa: F401
    except ImportError:
        print("NOT RUN: append.py needs fcntl (POSIX). "
              "Run on the Muse VM or under WSL/Linux.")
        return 2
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
