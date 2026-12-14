#!/usr/bin/env python3
"""Sign / verify the ledger head hash (BoundaryAttest-style attribution).

sign:   appends {signed_at, head_hash, claim_count, signer} to
        signatures.jsonl, with an ssh-keygen Ed25519 signature over the
        canonical JSON of those fields (namespace muse-memory-ledger).
verify: checks every signature in signatures.jsonl against
        keys/ledger_signing_key.pub, and that the latest signed
        head_hash is an ancestor of (or equal to) the current head,
        i.e. the ledger was only appended to since signing.
"""
import hashlib, json, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
LEDGER = HERE / "claims.jsonl"
SIGS = HERE / "signatures.jsonl"
KEY = HERE / "keys" / "ledger_signing_key"
PUB = HERE / "keys" / "ledger_signing_key.pub"
NS = "muse-memory-ledger"

def claims():
    out = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(json.loads(line))
    return out

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode()

def sign():
    cs = claims()
    scopes_path = HERE / "scopes.json"
    record = {
        "signed_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "head_hash": cs[-1]["hash"],
        "claim_count": len(cs),
        "scopes_hash": hashlib.sha256(scopes_path.read_bytes()).hexdigest()
                       if scopes_path.exists() else None,
        "signer": "muse-vm",
    }
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(canonical(record)); path = f.name
    subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(KEY), "-n", NS, path],
                   check=True, capture_output=True)
    record["signature"] = Path(path + ".sig").read_text(encoding="utf-8")
    Path(path).unlink(); Path(path + ".sig").unlink()
    with SIGS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f'signed head={record["head_hash"][:16]}... claims={record["claim_count"]}')

def verify():
    if not SIGS.exists():
        print("SIGNATURE: no signatures yet"); return 1
    cs = claims()
    hashes = [c["hash"] for c in cs]
    allowed = HERE / "keys" / "allowed_signers"
    allowed.write_text(f'muse-vm {PUB.read_text(encoding="utf-8").strip()}\n', encoding="utf-8")
    ok = True
    records = [json.loads(l) for l in SIGS.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in records:
        body = {k: r[k] for k in r if k != "signature"}
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(canonical(body)); path = f.name
        Path(path + ".sig").write_text(r["signature"], encoding="utf-8")
        res = subprocess.run(
            ["ssh-keygen", "-Y", "verify", "-f", str(allowed), "-I", "muse-vm",
             "-n", NS, "-s", path + ".sig"],
            stdin=open(path, "rb"), capture_output=True)
        Path(path).unlink(); Path(path + ".sig").unlink()
        if res.returncode != 0:
            print(f'SIGNATURE: invalid signature at {r["signed_at"]}'); ok = False
        if r.get("scopes_hash") and (HERE / "scopes.json").exists():
            current = hashlib.sha256((HERE / "scopes.json").read_bytes()).hexdigest()
            if current != r["scopes_hash"] and r is records[-1]:
                print("SIGNATURE: scopes.json changed since latest signing "
                      "(re-sign after reviewing the scope tree)"); ok = False
        if r["head_hash"] not in hashes:
            print(f'SIGNATURE: signed head {r["head_hash"][:16]}... not in ledger '
                  f'(history rewritten since {r["signed_at"]})'); ok = False
    if ok:
        last = records[-1]
        print(f'signatures OK: {len(records)} record(s), latest {last["signed_at"]} '
              f'head={last["head_hash"][:16]}... claims={last["claim_count"]}/{len(cs)}')
    return 0 if ok else 1

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    sys.exit(sign() or 0 if cmd == "sign" else verify())
