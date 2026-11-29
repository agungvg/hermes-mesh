# Hermes Mesh — a verifiable, decentralized agent swarm for security audits

AI audit agents that run on decentralized GPUs (Nosana), prove their work on
permanent storage (Arweave), and can be re-checked by anyone — no single API
provider can kill the swarm.

Built for the **Decentralize AI Hackathon by HackerNoon** (Round 2, Nov 2026 –
Feb 2027). Blog post: Hermes Mesh on HackerNoon (draft submitted for
publication). Project idea draft:
[`../DRAFT-IDEA.md`](../DRAFT-IDEA.md).

## The problem

Today's AI agent swarms for code security run on centralized inference
chains. One provider rate-limits, one API key dies, one VM restarts — and
the whole swarm dies mid-audit, with its work lost and its findings
unverifiable.

I run this daily in practice: my Hermes multi-agent system routes through
11 fallback providers and still loses workers to whole-chain exhaustion —
every provider failing at once inside one long turn, session dead, progress
lost. There is no proof a finding was really produced by the run that
claims it.

Hermes Mesh fixes the two failures together:

1. **Compute fragility** — move workers off a single centralized chain onto
   Nosana's decentralized GPU marketplace.
2. **Verifiability** — every completed audit writes a signed, replayable
   proof bundle to Arweave, permanently. A finding without a runnable PoC +
   trace is not a finding.

## Strategy

Three layers, each independently replaceable:

**a) Coordinator (lightweight, stays local)**
Holds the queue of contracts/repos to audit, assigns tasks, collects
results, enforces the quality gate: no submission without a runnable
Foundry PoC + prior-audit duplicate check + docs "by design" check.
It never runs inference itself, so it survives even if all GPU nodes die.

**b) Worker nodes (on Nosana)**
Each worker is a container: Hermes worker + open-model inference
(Llama 3 via vLLM/Ollama) + Foundry toolchain. A worker pulls one task,
audits, runs its own PoC test on a fork, and returns finding + PoC test
output + full tool-call trace. Nodes are stateless: if one dies, the
coordinator re-queues the task to another node.

**c) Proof layer (on Arweave)**
Every finished task publishes a manifest to Arweave: task hash, model +
version, prompt hash, tool-call trace, PoC test log, result. The
manifest's Arweave TX id goes into the human-readable report, so anyone
can fetch it, re-run the PoC, and confirm or refute the finding
permanently.

## Stack

- **Compute:** Nosana decentralized GPU marketplace — Simple deployment
  strategy, 1 replica, timeout-capped, stopped when idle
- **Storage / provenance:** Arweave — permanent manifests, PoC logs,
  model/dataset provenance records
- **Models:** Llama 3 (open, via vLLM/Ollama) — no closed API in the
  critical path
- **Verification:** Foundry (`forge test`) — every finding must ship a
  runnable PoC; mocks-only is not submittable
- **Orchestration:** Hermes coordinator (Python) — queue, assignment,
  re-queue on node death, quality gate
- **Packaging:** Docker containers per worker

## Architecture

```
[Queue / Coordinator — local, lightweight]
        | assign task, collect + gate result
        v
[Nosana Node 1]  [Nosana Node 2]  [Nosana Node 3]
 Hermes worker + Llama 3 + Foundry (each stateless, 1 replica)
        | finding + PoC log + trace
        v
[Proof bundle -> Arweave TX id]
        |
        v
[Report: finding + TX id + replay instructions]
```

## Done criteria (Round 2)

1. Coordinator + 2 Nosana workers running a real audit end-to-end.
2. At least 3 proof bundles live on Arweave, each re-runnable from its TX id.
3. Demo: audit of a known test contract, with one proven finding + one
   correctly rejected false positive, both with PoC output.
4. HackerNoon post documenting the architecture, the Nosana usage, and
   the Arweave TX ids.

## Status

- 2026-11-29: idea draft written; HackerNoon blog draft created via
  decentralizeai.tech Blog It (GPT-OSS 120B) and submitted for publication.
- Nosana $70 compute credit claim filed.
- Build starts after the Solana hackathon (1–5 Dec 2026, FlashMarkets).

## License

MIT
