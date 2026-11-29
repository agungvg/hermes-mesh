"""Hermes Mesh proof bundles.

One bundle per finished task. Schema hermes-mesh/proof-bundle@v1:

  schema_version, task_id, task_hash (sha256 of the task JSON),
  contract (+ sha256), model (name, real_inference flag), prompt_hash,
  node_id, trace (tool-call records), candidates (each with gate verdict
  and the FULL PoC test output), result summary, created_at (UTC).

The bundle is self-contained: verify.py can re-run every PoC from the
bundle alone. On Arweave the bundle JSON is the uploaded data and the
returned TX id goes into the human-readable report. No TX id is ever
faked — if nothing was uploaded, arweave_tx_id is null.
"""

from __future__ import annotations

import hashlib
import json
import time


def build_bundle(task: dict, contract_path: str, contract_sha256: str,
                 model: dict, prompt_hash: str, trace: list,
                 candidates: list, node_id: str) -> dict:
    task_hash = hashlib.sha256(
        json.dumps(task, sort_keys=True).encode()).hexdigest()
    proven = sum(1 for c in candidates
                 if c["gate"]["status"] == "PROVEN")
    return {
        "schema_version": "hermes-mesh/proof-bundle@v1",
        "task_id": task["task_id"],
        "task_hash": task_hash,
        "task": task,
        "contract": {"path": contract_path, "sha256": contract_sha256},
        "model": model,
        "prompt_hash": prompt_hash,
        "node_id": node_id,
        "trace": trace,
        "candidates": candidates,
        "result": {
            "proven": proven,
            "rejected": len(candidates) - proven,
            "total": len(candidates),
        },
        "arweave_tx_id": None,
        "arweave_network": None,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
