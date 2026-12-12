# Release baselines (decompile-based changelog)

Version-stable fingerprints of each analysed WPSD release and the tooling to diff
them. See `docs/24 - Release Baseline & Decompile-Based Changelog Procedure.md`.

Published here (readable subset): `manifest.json`, `wpsd_packages.txt`,
`thirdparty_packages.txt`, `endpoints.txt`, `asset_inventory.txt`,
`egress_hosts_canonical.txt`, and `scripts/` (`baseline_snapshot.py`,
`baseline_diff.py`). The full 16k-symbol function inventories are kept on the
author's durable store, not committed (no raw vendor internals), and are the diff
keys used to generate each changelog.
