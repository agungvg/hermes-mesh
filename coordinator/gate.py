"""Hermes Mesh quality gate.

A candidate is PROVEN only when ALL of these hold:
  1. poc_passed — its Foundry PoC test exits 0 (the exploit reproduces).
  2. prior_audit_checked — a prior-audit / duplicate note is present.
  3. by_design_checked — a docs "by design" note is present.
  4. impact — a one-line impact statement is present.

Anything else is REJECTED, with the failing checks listed as the reason.
A PROVEN claim is never relayed without its PoC test output attached —
the worker stores the full forge output in the proof bundle.
"""

from __future__ import annotations

GATE_CHECKS = ("poc_passed", "prior_audit_checked", "by_design_checked",
               "impact")


def evaluate(candidate: dict, poc_result: dict) -> dict:
    """Return {"status": "PROVEN"|"REJECTED", "checks": {...}, "reasons": [...]}."""
    checks = {
        "poc_passed": bool(poc_result.get("passed")),
        "prior_audit_checked": bool(candidate.get("prior_audit_note")),
        "by_design_checked": bool(candidate.get("by_design_note")),
        "impact": bool(candidate.get("impact")),
    }
    failed = [k for k, v in checks.items() if not v]
    if failed:
        reasons = []
        if not checks["poc_passed"]:
            reasons.append(
                "PoC test failed (exit "
                f"{poc_result.get('exit_code')}) — exploit does not "
                "reproduce; candidate is a false positive"
            )
        if not checks["prior_audit_checked"]:
            reasons.append("no prior-audit / duplicate check recorded")
        if not checks["by_design_checked"]:
            reasons.append("no docs 'by design' check recorded")
        if not checks["impact"]:
            reasons.append("no impact statement")
        return {"status": "REJECTED", "checks": checks, "reasons": reasons}
    return {"status": "PROVEN", "checks": checks, "reasons": []}
