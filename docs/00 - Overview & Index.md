# WPSD Palisade — Reverse-Engineering Notes

Study of the WPSD **Palisade** hotspot/repeater-controller OS image, to understand how the software works. Legally-held image, **static analysis only** (nothing is executed).

## Image under study

| Fact | Value | Confidence |
|---|---|---|
| File | `WPSD-Palisade-2026.12.27-arm64.img.xz` | observed |
| Source | `https://updates.wpsd.radio/images/2026.12.27/` | observed |
| SHA256 (.xz) | `f81d3c69df53abcd4adf37e859d4495150b3de8cfa4bfd1b06827139cd0a93b0` (confirmed by Derek) | observed |
| Decompressed | 4.77 GiB raw disk, DOS/MBR, 4 partitions | observed |
| Release | version `2026.12.27`, built 2026-12-11T23:26Z; WPSD-Core `69cd882`, Image-Gen `2188101` (`wpsd/etc/release.json`) | observed |
| Platform | Raspberry Pi (BCM2710/2711/2712 — Pi 2 … Pi 5/CM5), 64-bit ARM | observed |
| Author | Chip Cuccio (W0CHP), https://wpsd.radio | observed |

Partition layout: 1 = FAT32 boot (256M, Pi firmware + kernel), 2 = ext4 rootfs slot A (2G), 3 = ext4 rootfs slot B (2G, empty — **A/B update design**), 4 = ext4 data (512M, config + offline guide).

## Where the files live (persistence)

| Location | Backing | Persistent? |
|---|---|---|
| `/opt/data/work/downloads/wpsd-2026.12.27/` | Unraid user share **`hermes-work`** (shfs, array) | **Yes** — survives container rebuild |
| `/opt/data/vault/Homelab/WPSD/` (these docs) | Obsidian share (shfs, Syncthing) | **Yes** |
| `/opt/data/cache/*`, `/tmp/*` | container overlay root | **No — volatile** |

All deliverables are on `hermes-work` and the vault. The volatile overlay only ever held shell scratch and tool-capture logs.

### Artifacts on `hermes-work` (`/opt/data/work/downloads/wpsd-2026.12.27/`)
- `WPSD-Palisade-2026.12.27-arm64.img[.xz]` — image + compressed original
- `parts/{0.fat,1.img,2.img,3.img}` — extracted partitions
- `rootfs-listing.txt`, `data-partition-listing.txt` — full file inventories
- `extracted/` — the three binaries, `go-modules.txt`, `dashboard.md`, and:
  - `apidoc/api_doc_0x1410c40.json` — **full OpenAPI 2.0 spec** carved from `wpsd`
  - `apidoc/api_doc_0x36ec080.json` — JSON Schema (settings/config), 61 defs
  - `apidoc/endpoints.md` — human-readable endpoint inventory (399 ops)
  - `handlers.txt` — 109 API handler source filenames
  - `routes-from-strings.txt` — route strings from the binary
- `scripts/carve_gzip.py` — gzip-member carver used on `wpsd`

## Question tracker

| # | Question | Status | Doc |
|---|---|---|---|
| 1 | What is the `wpsd` binary doing? | **Answered** (web tier; handler/pkg map; privilege model) | 02, 04 |
| 2 | What tasks does `wpsd-helper` perform? | **Answered** (root helper, socket RPC, typed cmd set) | 02, 07 |
| 3 | What is the vocoder / what is it based on? | **Answered** (native, codec2/IMBE/AMBE, UDP 3334) | 03 |
| 4 | What can be extracted from the Go binaries? | **Answered** (metadata, API spec, handler map, strings) | 01, 02 |
| 5 | What functions does the Swagger API include? | **Answered** (399 ops, full spec carved) | 04 |
| 6 | Which files to decompile for more? | **Answered** (plan) | 05 |
| 7 | Licensing: gated features, storage, verify, phone-home | **Answered** (static) | 06 |
| 8 | Auth & cybersecurity observations | **Answered** (static) | 07 |

## Phase note
REA's Ghidra provider is **not installed** in this environment (no Java/Ghidra on
the gateway side). Phase 1 was done **decompiler-free** via the intact Go symbol
table (`.gopclntab`) + rodata strings + on-disk layout + systemd units. A
`retool/` container (Dockerfile + compose) is prepared to add arm64 disassembly,
GoReSym/redress, and optional Ghidra for deeper confirmation — see `retool/README.md`.
Items still needing disassembly are listed per-doc under "Open".

## Doc set
- `01 - Methodology.md`
- `02 - Architecture & Dependencies.md`
- `03 - Vocoder.md`
- `04 - API Surface.md`
- `05 - Open Questions & Phase 1 Plan.md`
- `06 - Licensing & Phone-Home.md`
- `07 - Security & Auth Observations.md`
- `../retool/` — RE-toolbox container (Dockerfile, compose, README)
