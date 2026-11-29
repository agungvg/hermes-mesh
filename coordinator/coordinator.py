"""Hermes Mesh coordinator.

Holds the task queue, assigns tasks to worker nodes, collects results,
enforces the quality gate (via the worker), and re-queues a task when its
worker dies (non-zero exit, timeout, or killed process).

The coordinator never runs inference itself, so it survives even if all
GPU nodes die. Workers run sequentially here (one local process at a time)
to respect the tight RAM on this VM; on Nosana each worker is its own
container and assignments run in parallel.

Usage:
    python3 coordinator/coordinator.py --tasks coordinator/tasks.json \
        --nodes node-1,node-2 --backend stub [--kill-first-attempt]

--kill-first-attempt deliberately SIGKILLs the first attempt's worker
after 1s, to prove the re-queue path end-to-end. It is a demo/testing
flag, never used in production.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MAX_ATTEMPTS = 3
WORKER_TIMEOUT_S = 600


def run_worker(node_id: str, task_file: Path, backend: str,
               out_file: Path, kill_after_s: float | None = None) -> dict:
    """Run one worker subprocess. Returns {"ok": bool, "killed": bool, ...}."""
    cmd = [sys.executable, "-m", "worker.worker",
           "--node-id", node_id, "--task", str(task_file),
           "--backend", backend, "--out", str(out_file)]
    env = dict(os.environ)
    if kill_after_s is not None:
        # Slow the worker down so the SIGKILL lands mid-run (real GPU
        # inference is slow; the stub would otherwise finish in <1s).
        env["HERMES_MESH_WORKER_DELAY_S"] = "3"
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            cwd=str(ROOT), env=env)
    killed = False
    if kill_after_s is not None:
        def _kill():
            time.sleep(kill_after_s)
            if proc.poll() is None:
                proc.send_signal(signal.SIGKILL)
        threading.Thread(target=_kill, daemon=True).start()
    try:
        stdout, _ = proc.communicate(timeout=WORKER_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        proc.kill()
        stdout, _ = proc.communicate()
        return {"ok": False, "killed": False, "timeout": True,
                "output": stdout or ""}
    if proc.returncode == -signal.SIGKILL:
        killed = True
    return {"ok": proc.returncode == 0 and not killed,
            "killed": killed, "timeout": False,
            "exit_code": proc.returncode, "output": stdout or ""}


def main() -> int:
    ap = argparse.ArgumentParser(description="Hermes Mesh coordinator")
    ap.add_argument("--tasks", required=True, help="tasks JSON file")
    ap.add_argument("--nodes", required=True,
                    help="comma-separated node ids, e.g. node-1,node-2")
    ap.add_argument("--backend", default="stub", choices=["stub", "ollama"])
    ap.add_argument("--kill-first-attempt", action="store_true",
                    help="SIGKILL the first attempt's worker (demo the "
                         "re-queue path)")
    ap.add_argument("--results-dir", default=str(ROOT / "results"))
    args = ap.parse_args()

    tasks = json.loads(Path(args.tasks).read_text())
    nodes = [n.strip() for n in args.nodes.split(",") if n.strip()]
    results_dir = Path(args.results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    report = {"tasks": [], "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                       time.gmtime())}
    for task in tasks:
        task_file = ROOT / "tasks" / f"{task['task_id']}.json"
        task_file.parent.mkdir(parents=True, exist_ok=True)
        task_file.write_text(json.dumps(task, indent=2))
        attempts = []
        final = None
        for attempt_no in range(1, MAX_ATTEMPTS + 1):
            node = nodes[(attempt_no - 1) % len(nodes)]
            out_file = results_dir / f"{task['task_id']}-attempt{attempt_no}.json"
            kill = args.kill_first_attempt and attempt_no == 1
            print(f"[coordinator] task {task['task_id']} attempt {attempt_no} "
                  f"-> {node}" + (" (will SIGKILL worker)"
                                  if kill else ""), flush=True)
            res = run_worker(node, task_file, args.backend, out_file,
                             kill_after_s=1.0 if kill else None)
            attempts.append({"attempt": attempt_no, "node": node,
                             "killed": res["killed"],
                             "timeout": res["timeout"],
                             "exit_code": res["exit_code"]})
            if res["ok"]:
                final = json.loads(out_file.read_text())
                print(f"[coordinator] task {task['task_id']} completed on "
                      f"{node} (attempt {attempt_no})", flush=True)
                break
            reason = ("worker killed" if res["killed"]
                      else "worker timed out" if res["timeout"]
                      else f"worker exited {res['exit_code']}")
            print(f"[coordinator] attempt {attempt_no} failed: {reason} — "
                  f"re-queuing", flush=True)
            if res["output"].strip():
                print("--- worker output ---")
                print(res["output"].strip())
                print("--- end worker output ---")
        if final is None:
            print(f"[coordinator] task {task['task_id']} FAILED after "
                  f"{MAX_ATTEMPTS} attempts", flush=True)
        report["tasks"].append({
            "task_id": task["task_id"], "attempts": attempts,
            "summary": final["summary"] if final else None,
            "proof_bundle": final["proof_bundle"] if final else None,
            "status": "completed" if final else "failed",
        })

    report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report_path = results_dir / "coordinator-report.json"
    report_path.write_text(json.dumps(report, indent=2))
    print(f"[coordinator] report -> {report_path}")
    return 0 if all(t["status"] == "completed" for t in report["tasks"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
