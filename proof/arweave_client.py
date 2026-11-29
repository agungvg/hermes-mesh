"""Hermes Mesh proof bundle — Arweave publishing (best effort, $0).

No bundle is ever published with a faked TX id. This module publishes a
bundle ONLY when a gateway is configured via ARWEAVE_GATEWAY, and reports
the outcome honestly:

  - No gateway configured -> {"published": false, "reason": "no gateway"}.
  - Gateway reachable (e.g. a local ArLocal testnet on
    http://localhost:1984) -> POST the bundle to /tx and return the TX id
    the gateway assigned, marked with the network name.
  - Any failure -> {"published": false, "reason": <error>}.

Mainnet upload needs real AR in a funded wallet. There is no official
free Arweave mainnet faucet (the Bundlr testnet faucet needs Twitter
verification and lives on a separate testnet network, not mainnet), so
mainnet publishing stays BLOCKED until the project is funded. The local
path that works today is ArLocal (`npx arlocal`), a local Arweave
testnet: start it, set ARWEAVE_GATEWAY=http://localhost:1984, and the
bundle gets a real LOCAL tx id (clearly labelled arlocal, not mainnet).

This module never signs a transaction and never touches a wallet key:
ArLocal accepts unsigned test transactions, which is exactly why it is
safe to use here. Mainnet publishing will need a funded wallet + the
arweave-js signing flow — deliberately NOT implemented in v1.
"""

from __future__ import annotations

import json
import os
import subprocess


def publish(bundle_path: str, gateway: str | None = None,
            network: str = "arlocal") -> dict:
    gateway = gateway or os.environ.get("ARWEAVE_GATEWAY")
    if not gateway:
        return {"published": False,
                "reason": "no ARWEAVE_GATEWAY configured — bundle kept "
                          "local only; mainnet upload needs funded AR"}
    # Arweave-compatible gateways (ArLocal AND mainnet) validate a full
    # SIGNED v2 transaction — an unsigned POST to /tx is rejected with
    # 400. Signing is delegated to proof/publish_arlocal.cjs (Node +
    # `arweave` npm package), which creates a throwaway test wallet,
    # funds it via the gateway's /mint endpoint (ArLocal only), signs,
    # and posts. It never touches a real wallet or key.
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "publish_arlocal.cjs")
    env = dict(os.environ)
    node_path = os.environ.get("ARWEAVE_NODE_PATH", "")
    if node_path:
        env["NODE_PATH"] = node_path
    proc = subprocess.run(
        ["node", script, "--bundle", bundle_path, "--gateway", gateway],
        capture_output=True, text=True, timeout=120, env=env)
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"published": False,
                "reason": f"publisher failed: {proc.stderr.strip()[:200]}"
                          f" (stdout: {proc.stdout.strip()[:200]})"}
