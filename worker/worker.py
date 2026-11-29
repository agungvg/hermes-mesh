"""Hermes Mesh worker node.

One task in, one audited result + proof bundle out. Stateless: all state
lives in the proof bundle, so if this process dies the coordinator can
re-queue the same task to another node with nothing lost.

Pipeline per task:
  1. Load the contract source.
  2. Run the inference backend (stub locally; Ollama/Llama 3 on Nosana)
     -> candidate findings.
  3. For each candidate, run its Foundry PoC test (forge test --match-test)
     and capture the full output.
  4. Apply the quality gate (coordinator/gate.py).
  5. Build + save the proof bundle (proof/manifest.py).

Usage:
    python3 worker/worker.py --node-id node-1 --task tasks/demo-task.json \
        --backend stub --out results/node-1.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from coordinator import gate  # noqa: E402
from proof import manifest  # noqa: E402
from worker.inference import get_backend  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_poc(demo_dir: Path, poc_test: str, timeout: int = 300) -> dict:
    """Run one Foundry PoC test; return exit code + captured output."""
    cmd = ["forge", "test", "--match-test", poc_test, "-vv"]
    started = time.time()
    proc = subprocess.run(
        cmd, cwd=str(demo_dir), capture_output=True, text=True,
        timeout=timeout,
    )
    output = (proc.stdout + proc.stderr).strip()
    return {
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "passed": proc.returncode == 0,
        "duration_s": round(time.time() - started, 2),
        "output": output,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Hermes Mesh worker node")
    ap.add_argument("--node-id", required=True)
    ap.add_argument("--task", required=True, help="task JSON file")
    ap.add_argument("--backend", default="stub", choices=["stub", "ollama"])
    ap.add_argument("--out", required=True, help="result JSON file")
    ap.add_argument("--bundles-dir", default=str(ROOT / "proof-bundles"))
    args = ap.parse_args()

    task = json.loads(Path(args.task).read_text())
    demo_dir = ROOT / task["demo_dir"]
    contract_path = demo_dir / task["contract"]
    source = contract_path.read_text()
    # Test hook: HERMES_MESH_WORKER_DELAY_S simulates a slow node (slow
    # inference on a real GPU node). The coordinator uses it so its
    # SIGKILL demo lands mid-run instead of racing a sub-second worker.
    delay = float(os.environ.get("HERMES_MESH_WORKER_DELAY_S", "0"))
    if delay:
        time.sleep(delay)
    trace = [{"step": "worker_start", "node": args.node_id,
              "task": task["task_id"], "backend": args.backend}]

    backend = get_backend(args.backend)
    audit = backend.audit(source, task["contract"])
    trace.extend(audit["trace"])

    results = []
    for cand in audit["candidates"]:
        poc = run_poc(demo_dir, cand["poc_test"])
        trace.append({"step": "poc_run", "candidate": cand["id"],
                      "test": cand["poc_test"], "exit_code": poc["exit_code"]})
        verdict = gate.evaluate(cand, poc)
        trace.append({"step": "gate", "candidate": cand["id"],
                      "status": verdict["status"]})
        results.append({
            "id": cand["id"],
            "title": cand["title"],
            "severity": cand["severity"],
            "impact": cand["impact"],
            "prior_audit_note": cand["prior_audit_note"],
            "by_design_note": cand["by_design_note"],
            "poc_test": cand["poc_test"],
            "poc": poc,
            "gate": verdict,
        })

    bundle = manifest.build_bundle(
        task=task,
        contract_path=str(contract_path),
        contract_sha256=sha256_file(contract_path),
        model=audit["model"],
        prompt_hash=audit["prompt_hash"],
        trace=trace,
        candidates=results,
        node_id=args.node_id,
    )
    bundles_dir = Path(args.bundles_dir)
    bundles_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = bundles_dir / f"{task['task_id']}.json"
    bundle_path.write_text(json.dumps(bundle, indent=2))

    proven = sum(1 for r in results if r["gate"]["status"] == "PROVEN")
    rejected = len(results) - proven
    result = {
        "task_id": task["task_id"],
        "node_id": args.node_id,
        "backend": args.backend,
        "model": audit["model"],
        "candidates": results,
        "summary": {"proven": proven, "rejected": rejected},
        "proof_bundle": str(bundle_path),
        "trace": trace,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(f"[{args.node_id}] task {task['task_id']}: "
          f"{proven} PROVEN, {rejected} REJECTED -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
