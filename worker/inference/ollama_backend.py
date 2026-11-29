"""Ollama-compatible inference backend — the REAL backend for Nosana.

Talks to an Ollama server (or any Ollama-compatible API, e.g. vLLM in
Ollama-compat mode) over HTTP. NOT exercised in the local demo: this VM has
~1.3 GB free RAM and cannot serve Llama 3 8B, and no Ollama server runs
here. On a Nosana node, set:

    OLLAMA_HOST=http://localhost:11434
    HERMES_MESH_MODEL=llama3:8b

and run the worker with --backend ollama.

The model is asked for JSON candidates; the response is parsed strictly —
a candidate without a poc_test name is dropped, never invented.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request

PROMPT_TEMPLATE = (
    "Audit the following Solidity contract for security vulnerabilities. "
    "Reply with ONLY a JSON array. Each element: "
    '{"id": "C-NN", "title": "...", "severity": "Critical|High|Medium|Low", '
    '"poc_test": "testCamelCaseName", "impact": "one line", '
    '"prior_audit_note": "...", "by_design_note": "..."}. '
    "Only list findings you can name a Foundry PoC test for. Contract:\n{source}"
)


def model_info() -> dict:
    return {
        "name": os.environ.get("HERMES_MESH_MODEL", "llama3:8b"),
        "real_inference": True,
        "backend": "ollama",
        "host": os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
    }


def audit(contract_source: str, contract_name: str) -> dict:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    model = os.environ.get("HERMES_MESH_MODEL", "llama3:8b")
    prompt = PROMPT_TEMPLATE.format(source=contract_source)
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()

    body = json.dumps(
        {"model": model, "prompt": prompt, "stream": False}
    ).encode()
    req = urllib.request.Request(
        host.rstrip("/") + "/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.build_opener().open(req, timeout=600) as resp:
        raw = json.load(resp)["response"]

    candidates = _parse_candidates(raw)
    return {
        "model": model_info(),
        "contract_name": contract_name,
        "prompt_hash": prompt_hash,
        "candidates": candidates,
        "trace": [
            {"step": "load_contract", "contract": contract_name},
            {"step": "build_prompt", "prompt_sha256": prompt_hash[:16] + "..."},
            {"step": "ollama_generate", "model": model, "host": host},
            {"step": "parse_candidates", "kept": len(candidates)},
        ],
    }


def _parse_candidates(raw: str) -> list:
    """Parse the model's JSON array; drop anything malformed or untestable."""
    try:
        data = json.loads(raw[raw.index("["): raw.rindex("]") + 1])
    except (ValueError, IndexError):
        return []
    required = ("id", "title", "severity", "poc_test", "impact",
                "prior_audit_note", "by_design_note")
    out = []
    for c in data:
        if not isinstance(c, dict):
            continue
        if not all(c.get(k) for k in required):
            continue
        out.append({k: c[k] for k in required})
    return out
