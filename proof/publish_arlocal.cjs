// Publish a Hermes Mesh proof bundle to an Arweave-compatible gateway
// (local ArLocal testnet). Creates a THROWAWAY test wallet, funds it via
// the gateway's /mint endpoint (ArLocal only — free test tokens), signs a
// REAL Arweave v2 transaction with the `arweave` npm package, and POSTs it.
//
// ArLocal (like mainnet) validates a full signed transaction — an unsigned
// POST to /tx is rejected with 400. There is no shortcut: signing is
// required, which is why this script exists instead of a raw HTTP POST.
//
// Usage:
//   node proof/publish_arlocal.cjs --bundle proof-bundles/demo-vault-001.json \
//       --gateway http://localhost:1984
// Requires the `arweave` npm package to be resolvable, e.g.:
//   NODE_PATH=/path/to/node_modules node proof/publish_arlocal.cjs ...
// or `npm install arweave` in this directory.
// Prints one JSON line: {"published": true, "tx_id": ..., "network": "arlocal"}
// or {"published": false, "reason": ...}. Exit 0 only when published.
const Arweave = require('arweave');
const fs = require('fs');

function arg(name) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : null;
}

async function main() {
  const bundlePath = arg('--bundle');
  const gateway = (arg('--gateway') || process.env.ARWEAVE_GATEWAY ||
    'http://localhost:1984').replace(/\/$/, '');
  if (!bundlePath) {
    console.log(JSON.stringify({ published: false, reason: 'missing --bundle' }));
    process.exit(1);
  }
  const url = new URL(gateway);
  const arweave = Arweave.init({
    host: url.hostname,
    port: Number(url.port || (url.protocol === 'https:' ? 443 : 80)),
    protocol: url.protocol.replace(':', ''),
    timeout: 30000,
    logging: false,
  });

  const key = await arweave.wallets.generate();
  const address = await arweave.wallets.getAddress(key);
  // Fund the throwaway test wallet (ArLocal /mint — free test tokens only).
  await fetch(`${gateway}/mint/${address}/1000000000000`);

  const bundle = JSON.parse(fs.readFileSync(bundlePath, 'utf8'));
  const tx = await arweave.createTransaction(
    { data: JSON.stringify(bundle) }, key);
  tx.addTag('App-Name', 'Hermes-Mesh');
  tx.addTag('Schema', 'hermes-mesh/proof-bundle@v1');
  tx.addTag('Task', bundle.task_id || '');
  await arweave.transactions.sign(tx, key);
  const res = await arweave.transactions.post(tx);
  if (res.status !== 200 && res.status !== 202) {
    console.log(JSON.stringify({
      published: false, reason: `gateway HTTP ${res.status}`,
    }));
    process.exit(1);
  }
  console.log(JSON.stringify({
    published: true, tx_id: tx.id, network: 'arlocal', gateway,
  }));
}

main().catch((e) => {
  console.log(JSON.stringify({
    published: false, reason: String((e && e.message) || e),
  }));
  process.exit(1);
});
