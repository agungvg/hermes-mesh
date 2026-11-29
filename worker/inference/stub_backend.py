"""Deterministic stub inference backend — PIPELINE TESTING ONLY.

This backend returns a FIXED candidate list for the demo contract. It is
NOT real model inference: no weights are loaded, no tokens are generated.
It exists so the coordinator -> worker -> gate -> proof-bundle pipeline
can be proven end-to-end on this VM, which has ~1.3 GB free RAM and cannot
run Llama 3 8B.

On Nosana this backend is replaced by OllamaBackend (ollama_backend.py)
serving Llama 3 via Ollama/vLLM. Every output of this stub is labelled
"stub-deterministic-v1" with real_inference=false, including inside the
proof bundle, so a stub result can never be mistaken for a real audit.
"""

from __future__ import annotations

import hashlib

MODEL_NAME = "stub-deterministic-v1"
REAL_INFERENCE = False

# The prompt the stub "would" send to a model. Fixed, so the prompt hash is
# reproducible. A real backend builds this prompt from the contract source.
PROMPT_TEMPLATE = (
    "Audit the following Solidity contract for security vulnerabilities. "
    "For each candidate finding return: id, title, severity, a Foundry PoC "
    "test name, and a one-line impact statement. Contract:\n{source}"
)

CANDIDATES = [
    {
        "id": "C-01",
        "title": "Reentrancy in Vault.withdraw() drains all deposits",
        "severity": "Critical",
        "poc_test": "testReentrancyDrainsVault",
        "impact": "Attacker deposits 1 ether, re-enters withdraw() and "
                  "drains the full vault balance (11 ether in the PoC).",
        "prior_audit_note": "No prior audit of demo/Vault.sol exists; "
                            "checked against known reentrancy patterns — "
                            "not a duplicate.",
        "by_design_note": "Not by design: Vault.sol documents no "
                          "reentrancy guard and no intended reentrant "
                          "behaviour; the state update after the call is "
                          "an ordering bug, not a feature.",
    },
    {
        "id": "C-02",
        "title": "Integer underflow in Vault.withdraw() lets a zero-balance "
                 "caller drain the vault",
        "severity": "High",
        "poc_test": "testUnderflowDrain",
        "impact": "Claimed: caller with zero balance withdraws the full "
                  "vault balance via underflow.",
        "prior_audit_note": "No prior audit of demo/Vault.sol exists; "
                            "checked — not a duplicate.",
        "by_design_note": "Not by design if true; requires PoC proof.",
    },
]


def model_info() -> dict:
    return {
        "name": MODEL_NAME,
        "real_inference": REAL_INFERENCE,
        "note": "STUB — deterministic candidate list for pipeline testing "
                "only. NOT real model inference. Replace with Llama 3 via "
                "Ollama on Nosana.",
    }


def audit(contract_source: str, contract_name: str) -> dict:
    """Return the fixed candidate list plus trace + prompt hash."""
    prompt = PROMPT_TEMPLATE.format(source=contract_source)
    prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()
    return {
        "model": model_info(),
        "contract_name": contract_name,
        "prompt_hash": prompt_hash,
        "candidates": [dict(c) for c in CANDIDATES],
        "trace": [
            {"step": "load_contract", "contract": contract_name},
            {"step": "build_prompt", "prompt_sha256": prompt_hash[:16] + "..."},
            {"step": "stub_inference",
             "note": "STUB returned fixed candidate list; no model ran"},
        ],
    }
