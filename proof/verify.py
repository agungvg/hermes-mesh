"""Verify a Hermes Mesh proof bundle by re-running its PoCs.

For each candidate the verifier re-runs the recorded Foundry PoC test in
the demo directory and checks the outcome matches the bundle:
  - PROVEN candidates must have a PoC that exits 0.
  - REJECTED candidates must have a PoC that exits non-zero.
It also recomputes the task hash from the embedded task JSON.

Usage:
    python3 proof/verify.py --bundle proof-bundles/demo-vault-001.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify a proof bundle")
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--demo-dir", default=str(ROOT / "demo"))
    args = ap.parse_args()

    bundle = json.loads(Path(args.bundle).read_text())
    print(f"bundle: {args.bundle}")
    print(f"schema: {bundle.get('schema_version')}")
    print(f"task: {bundle.get('task_id')}  node: {bundle.get('node_id')}")
    model = bundle.get("model", {})
    print(f"model: {model.get('name')} (real_inference="
          f"{model.get('real_inference')})")
    print(f"arweave_tx_id: {bundle.get('arweave_tx_id')} "
          f"({bundle.get('arweave_network') or 'not uploaded'})")

    ok = True
    expected_hash = hashlib.sha256(
        json.dumps(bundle["task"], sort_keys=True).encode()).hexdigest()
    if expected_hash != bundle["task_hash"]:
        print("FAIL: task_hash mismatch — bundle was tampered with")
        ok = False
    else:
        print("task_hash: OK")

    for cand in bundle["candidates"]:
        proc = subprocess.run(
            ["forge", "test", "--match-test", cand["poc_test"], "-vv"],
            cwd=args.demo_dir, capture_output=True, text=True, timeout=300)
        passed = proc.returncode == 0
        expected = cand["gate"]["status"] == "PROVEN"
        verdict = "OK" if passed == expected else "MISMATCH"
        if passed != expected:
            ok = False
        print(f"{cand['id']} [{cand['gate']['status']}] "
              f"poc={cand['poc_test']} exit={proc.returncode} "
              f"expected_pass={expected} -> {verdict}")

    print("VERIFIED" if ok else "VERIFICATION FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
