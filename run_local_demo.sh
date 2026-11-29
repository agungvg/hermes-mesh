#!/bin/bash
# Hermes Mesh v1 — local end-to-end demo.
# Coordinator + 2 simulated Nosana nodes, first worker attempt is
# deliberately killed to prove re-queueing, then the proof bundle is
# verified by re-running its PoCs. Pass --publish to also publish the
# bundle when ARWEAVE_GATEWAY is set (e.g. local ArLocal on :1984).
set -e
cd "$(dirname "$0")"
exec python3 run_local_demo.py "$@"
