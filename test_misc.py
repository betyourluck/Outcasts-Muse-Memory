#!/usr/bin/env python3
"""Tests for sign.py, ground.py, log_entrance.py. Run: python3 test_misc.py

Each test builds a throwaway ledger dir and runs the scripts as
subprocesses. sign.py needs ssh-keygen; without it those tests report
NOT RUN and the rest still run.
"""
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
TESTS = []
def test(fn):
    TESTS.append(fn)
    return fn

def hashed(c):
    body = {k: v for k, v in c.items() if k != "hash"}
    return hashlib.sha256(json.dumps(
        body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()

class Dir:
    def __enter__(self):
        self._td = tempfile.TemporaryDirectory()
        self.dir = Path(self._td.name)
        for name in ("append.py", "check.py", "sign.py", "ground.py",
                     "log_entrance.py"):
            shutil.copy(HERE / name, self.dir / name)
        (self.dir / "scopes.json").write_text(
            json.dumps({"scopes": {}, "aliases": {}}), encoding="utf-8")
        c = {"id": "c001", "subject": "s", "predicate": "p", "scope": "",
             "owner": "shared", "value": 1, "valid_at": "2026-12-15",
             "source": "t", "method": "t", "unverified": "none",
             "supersedes": None, "prev_hash": "GENESIS"}
        c["hash"] = hashed(c)
        (self.dir / "claims.jsonl").write_text(
            json.dumps(c, ensure_ascii=False) + "\n", encoding="utf-8")
        return self
    def __exit__(self, *exc):
        self._td.cleanup()
    def run(self, *args):
        r = subprocess.run([sys.executable, *args], cwd=self.dir,
                           capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

@test
def log_entrance_appends_record():
    with Dir() as d:
        code, out = d.run("log_entrance.py", "3", "note")
        assert code == 0, (code, out)
        rows = [json.loads(l) for l in
                (d.dir / "entrance_log.jsonl").read_text(encoding="utf-8").splitlines()]
        assert rows[0]["claims_added"] == 3 and rows[0]["note"] == "note", rows

@test
def log_entrance_rejects_negative():
    # A negative claims_added stops check.py preflight (exit 2) on
    # every later run; the only writer must refuse it at the door.
    with Dir() as d:
        code, out = d.run("log_entrance.py", "-1")
        assert code == 1 and "non-negative" in out, (code, out)
        assert not (d.dir / "entrance_log.jsonl").exists(), out
        code, out = d.run("log_entrance.py", "three")
        assert code == 1 and "non-negative" in out, (code, out)
        assert not (d.dir / "entrance_log.jsonl").exists(), out

@test
def data_contract_yaml_parses():
    # The contract is the source of truth for nouns/types/exit codes;
    # a stray quote once made v9 unreadable as YAML.
    contract = HERE / "data_contract.yaml"
    if not contract.exists():
        raise SkipTest("no data_contract.yaml beside the tests")
    try:
        import yaml
    except ImportError:
        raise SkipTest("no PyYAML")
    parsed = yaml.safe_load(contract.read_text(encoding="utf-8"))
    assert parsed["meta"]["version"] >= 9, parsed.get("meta")

@test
def ground_reports_check_exit_code():
    with Dir() as d:
        code, out = d.run("ground.py")
        assert code == 0 and "check exit code: 0" in out, (code, out)
        # The preflight denominator line is not a warning.
        assert "check warnings now: 0" in out, out
        assert "Unmeasured" in out, out

@test
def ground_survives_broken_ledger():
    with Dir() as d:
        (d.dir / "claims.jsonl").write_text('{"id":"c001"}\n', encoding="utf-8")
        code, out = d.run("ground.py")
        assert "check exit code: 2" in out and "CHECKER FAILED" in out, out

@test
def sign_and_verify_roundtrip():
    if not shutil.which("ssh-keygen"):
        raise SkipTest("no ssh-keygen")
    with Dir() as d:
        (d.dir / "keys").mkdir()
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "",
                        "-f", str(d.dir / "keys" / "ledger_signing_key")],
                       check=True, capture_output=True)
        code, out = d.run("sign.py", "sign")
        assert code == 0 and "signed head=" in out, (code, out)
        code, out = d.run("sign.py", "verify")
        assert code == 0 and "signatures OK" in out, (code, out)

@test
def verify_catches_rewritten_history():
    if not shutil.which("ssh-keygen"):
        raise SkipTest("no ssh-keygen")
    with Dir() as d:
        (d.dir / "keys").mkdir()
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "",
                        "-f", str(d.dir / "keys" / "ledger_signing_key")],
                       check=True, capture_output=True)
        d.run("sign.py", "sign")
        # rewrite the claim value and re-lay the hash
        c = json.loads((d.dir / "claims.jsonl").read_text(encoding="utf-8"))
        c["value"] = 999
        c["hash"] = hashed(c)
        (d.dir / "claims.jsonl").write_text(
            json.dumps(c, ensure_ascii=False) + "\n", encoding="utf-8")
        code, out = d.run("sign.py", "verify")
        assert code == 1 and "history rewritten" in out, (code, out)

class SkipTest(Exception):
    pass

def main():
    failed = skipped = 0
    for fn in TESTS:
        try:
            fn()
            print(f"ok   {fn.__name__}")
        except SkipTest as e:
            skipped += 1
            print(f"SKIP {fn.__name__}: {e}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}\n{e}")
        except Exception as e:
            failed += 1
            print(f"FAIL {fn.__name__}\n{type(e).__name__}: {e}")
    print(f"{len(TESTS) - failed - skipped}/{len(TESTS)} passed"
          + (f", {skipped} skipped" if skipped else ""))
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
