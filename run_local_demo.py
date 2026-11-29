"""Local end-to-end demo of Hermes Mesh v1.

Runs the coordinator with 2 simulated Nosana nodes (node-1, node-2) over
the demo vault task, deliberately SIGKILLs the first attempt's worker to
prove the re-queue path, then verifies the resulting proof bundle by
re-running its PoCs, and (if ARWEAVE_GATEWAY is set, e.g. local ArLocal)
publishes the bundle and records the TX id.

Usage:
    python3 run_local_demo.py [--no-kill] [--publish]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent  # this file lives at repo root
sys.path.insert(0, str(ROOT))

from proof import arweave_client  # noqa: E402


def run(cmd: list[str], label: str) -> subprocess.CompletedProcess:
    print(f"\n=== {label} ===", flush=True)
    proc = subprocess.run(cmd, cwd=str(ROOT), text=True)
    return proc


def main() -> int:
    ap = argparse.ArgumentParser(description="Hermes Mesh local end-to-end demo")
    ap.add_argument("--no-kill", action="store_true",
                    help="do not SIGKILL the first attempt")
    ap.add_argument("--publish", action="store_true",
                    help="publish the bundle via ARWEAVE_GATEWAY if set")
    args = ap.parse_args()

    coord_cmd = [sys.executable, "coordinator/coordinator.py",
                 "--tasks", "coordinator/tasks.json",
                 "--nodes", "node-1,node-2", "--backend", "stub"]
    if not args.no_kill:
        coord_cmd.append("--kill-first-attempt")
    proc = run(coord_cmd, "1. COORDINATOR (2 nodes, first attempt killed)")
    if proc.returncode != 0:
        print("coordinator failed")
        return 1

    report = json.loads((ROOT / "results" / "coordinator-report.json").read_text())
    task_report = report["tasks"][0]
    print("\n=== 2. COORDINATOR REPORT ===")
    print(json.dumps(task_report, indent=2))
    bundle_path = task_report["proof_bundle"]

    proc = run([sys.executable, "proof/verify.py", "--bundle", bundle_path],
               "3. VERIFY PROOF BUNDLE (re-run PoCs from bundle alone)")
    if proc.returncode != 0:
        print("verification failed")
        return 1

    if args.publish:
        print("\n=== 4. PUBLISH BUNDLE ===")
        res = arweave_client.publish(bundle_path)
        print(json.dumps(res, indent=2))
        if res.get("published"):
            bundle = json.loads(Path(bundle_path).read_text())
            bundle["arweave_tx_id"] = res["tx_id"]
            bundle["arweave_network"] = res["network"]
            Path(bundle_path).write_text(json.dumps(bundle, indent=2))
            print(f"bundle updated with tx id {res['tx_id']} "
                  f"({res['network']})")
    else:
        print("\n=== 4. PUBLISH SKIPPED ===")
        print("run with --publish (and ARWEAVE_GATEWAY set) to publish the "
              "bundle; without a gateway the bundle stays local only.")

    print("\n=== DEMO COMPLETE ===")
    print(f"task {task_report['task_id']}: {task_report['status']}, "
          f"summary {task_report['summary']}")
    print(f"proof bundle: {bundle_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
