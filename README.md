# Hermes Mesh — a verifiable, decentralized agent swarm for security audits

AI audit agents that run on decentralized GPUs (Nosana), prove their work on
permanent storage (Arweave), and can be re-checked by anyone — no single API
provider can kill the swarm.

Built for the **Decentralize AI Hackathon by HackerNoon** (Round 2, Nov 2026 –
Feb 2027). HackerNoon story
[submitted for editorial review](https://app.hackernoon.com/articles/6b0b8ac7b00c1829be5e45e3)
(2026-11-29; review averages ~3 business days — publication is the official
entry). Idea draft: [`../DRAFT-IDEA.md`](../DRAFT-IDEA.md).

## Status (v1, 2026-11-29)

**Proven working locally, end-to-end, $0 spent:**
- Coordinator + 2 simulated Nosana nodes audit the demo contract.
- First worker attempt is SIGKILLed; the coordinator re-queues the task to
  the second node and it completes — node-death recovery works.
- Quality gate: 1 finding PROVEN (reentrancy, Foundry PoC passes),
  1 candidate REJECTED (claimed underflow, PoC fails — false positive).
- Proof bundle written per task and **verified** by re-running its PoCs
  from the bundle alone (`proof/verify.py` → `VERIFIED`).
- **Local Arweave publish proven:** the bundle was published to a local
  ArLocal testnet (real signed v2 transaction, mined in block 1) and
  fetched back — TX `Ek6ghuQaoO0EXVsphuIYgNgPJAdglXVZfK360xq2kqM`
  (network `arlocal`, NOT mainnet). Data round-trips exactly, task hash
  matches the local file.

**Not yet proven (blockers, see below):** real Llama 3 inference on a
Nosana GPU, Docker image build, Arweave mainnet upload.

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

## Architecture

```
[Queue / Coordinator — local, lightweight]
        | assign task, collect + gate result, re-queue on node death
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

Three layers, each independently replaceable:

**a) Coordinator** (`coordinator/coordinator.py`, Python stdlib only)
Holds the queue, assigns tasks to workers, collects results, re-queues on
worker death (non-zero exit, timeout, or kill). Never runs inference
itself, so it survives even if all GPU nodes die.

**b) Worker nodes** (`worker/worker.py` + `worker/inference/`)
Each worker is a container: Hermes worker + open-model inference
(Llama 3 via Ollama) + Foundry toolchain. A worker pulls one task,
audits, runs its own PoC test, and returns finding + PoC test output +
full tool-call trace. Nodes are stateless: if one dies, the coordinator
re-queues the task to another node.
- `inference/ollama_backend.py` — the REAL backend: talks to an
  Ollama-compatible API (`OLLAMA_HOST`, model `llama3:8b` by default).
- `inference/stub_backend.py` — deterministic stub for local testing.
  Clearly labelled `stub-deterministic-v1`, `real_inference=false`,
  in code, logs, and proof bundles. Never presented as real inference.

**c) Proof layer** (`proof/`)
Every finished task gets a bundle (`hermes-mesh/proof-bundle@v1`):
task hash, model + version, prompt hash, tool-call trace, PoC test log,
and gate verdict per candidate. `proof/verify.py` re-runs every PoC from
the bundle alone and checks the outcomes match. `proof/arweave_client.py`
publishes a bundle to a configured Arweave gateway and records the TX id
— it never fakes one: without a gateway the bundle stays local-only with
`arweave_tx_id: null`.

**Quality gate** (`coordinator/gate.py`): a candidate is PROVEN only when
its Foundry PoC test exits 0 AND a prior-audit/duplicate note AND a docs
"by design" note AND an impact statement are all present. Anything else
is REJECTED with the failing checks listed as the reason. One status per
candidate; proof attached to every proven claim.

## Demo

`demo/` is a deliberately vulnerable vault (`Vault.sol`):
`withdraw()` makes the external call before updating balances.

- **C-01 PROVEN — reentrancy drains the vault.** PoC
  `testReentrancyDrainsVault`: victim deposits 10 ether, attacker deposits
  1 ether, re-enters `withdraw()` and drains all 11 ether. Test passes.
- **C-02 REJECTED — claimed integer underflow.** PoC
  `testUnderflowDrain`: a zero-balance caller tries to drain the vault.
  Test fails (`nothing to withdraw`) — Solidity 0.8 checked math + the
  `require()` block the claimed underflow. False positive, correctly
  rejected.

## Run it locally

Requirements: Python 3.10+ (stdlib only, no pip deps) and Foundry
(`forge` on PATH). No Docker, no GPU, no model download needed — the
local demo uses the stub backend.

```bash
# Full end-to-end demo: coordinator + 2 nodes, first worker killed on
# purpose to prove re-queueing, then bundle verification.
./run_local_demo.sh

# Just the Foundry PoCs:
cd demo && forge test -vv
#   [PASS] testReentrancyDrainsVault
#   [FAIL: nothing to withdraw] testUnderflowDrain   <- expected: C-02 is a false positive

# Verify a proof bundle by re-running its PoCs:
python3 proof/verify.py --bundle proof-bundles/demo-vault-001.json
#   task_hash: OK
#   C-01 [PROVEN] poc=testReentrancyDrainsVault exit=0 -> OK
#   C-02 [REJECTED] poc=testUnderflowDrain exit=1 -> OK
#   VERIFIED

# Publish a bundle to a LOCAL Arweave testnet (ArLocal):
#   npm install arlocal   (once; needs the `arweave` npm package too)
#   node node_modules/arlocal/bin/index.js --port 1984   (another terminal)
#   ARWEAVE_GATEWAY=http://localhost:1984 \
#     ARWEAVE_NODE_PATH=~/workspace/tools/arlocal/node_modules ./run_local_demo.sh --publish
#   (npx arlocal was very slow to download on the build VM — prefer a
#   direct npm install. A working install is kept at
#   ~/workspace/tools/arlocal. Demo local TX: Ek6ghuQaoO0EXVsphuIYgNgPJAdglXVZfK360xq2kqM)
```

Real-inference run (Nosana node, once credits arrive):

```bash
export OLLAMA_HOST=http://localhost:11434 HERMES_MESH_MODEL=llama3:8b
python3 coordinator/coordinator.py --tasks coordinator/tasks.json \
    --nodes nosana-1,nosana-2 --backend ollama
```

Docker (Nosana deployment): `worker/Dockerfile` — Foundry + Python 3 +
worker code, `ENTRYPOINT python3 worker/worker.py`, Ollama sidecar
expected on the node. Could NOT be built on the build VM (no Docker
daemon: `dockerd` fails with `iptables ... Permission denied (you must be
root)`). Build it on a host with a running daemon or let Nosana build it.

## Proof bundles

`proof-bundles/demo-vault-001.json` — produced by the local demo run
(2026-11-29): 1 PROVEN / 1 REJECTED, verified with `proof/verify.py`,
and published to local ArLocal testnet as TX
`Ek6ghuQaoO0EXVsphuIYgNgPJAdglXVZfK360xq2kqM` (network `arlocal` —
recorded in the local bundle file; the on-chain copy itself predates
the TX id, the usual chicken-and-egg). Fetched back from the gateway
and byte-identical in content (task hash matches).

## Blockers

1. **Nosana $70 credits — claim submitted, awaiting email.**
   Claim filed 2026-11-29 ("SUBMISSION RECEIVED — our team will review
   your submission and email next steps"). Until the credit-access email
   arrives, no Nosana deployment and no real Llama 3 run is possible.
   Next step when it lands: deploy 1 worker (Simple strategy, 1 replica,
   timeout-capped, stop when idle), verify Llama 3 inference + Foundry
   PoC inside the container, then re-run the demo with `--backend ollama`.
2. **Arweave mainnet upload — needs funded AR.**
   There is no official free Arweave mainnet faucet (the Bundlr testnet
   faucet needs Twitter verification and lives on a separate testnet
   network, not mainnet). Mainnet publishing stays blocked until the
   project is funded. Free local path PROVEN: ArLocal (`npm install
   arlocal`, `node node_modules/arlocal/bin/index.js --port 1984`) gives
   a real local TX id labelled `arlocal`, not mainnet — the client
   supports it via `ARWEAVE_GATEWAY` (needs the `arweave` npm package
   resolvable, e.g. `ARWEAVE_NODE_PATH=<install>/node_modules`). Note:
   ArLocal validates a full signed v2 transaction, so publishing goes
   through `proof/publish_arlocal.cjs`, which creates a throwaway test
   wallet and funds it via ArLocal's free `/mint` endpoint — no real
   keys, no real AR. Demo TX (local only):
   `Ek6ghuQaoO0EXVsphuIYgNgPJAdglXVZfK360xq2kqM`.

## License

MIT
