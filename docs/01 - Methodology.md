# 01 — Methodology

## Principles
- **Static only.** No binary from the image is executed. Evidence comes from file layout, embedded metadata, carved assets, and (Phase 1) disassembly.
- **Confidence labels** on every claim:
  - **Observed** — directly read from the artifact (file bytes, parsed metadata, carved spec).
  - **Inferred** — reasoned from observed evidence (e.g. a dependency implies a capability). Strength noted.
  - **Unknown / open** — not yet established; listed in doc 05.
- Untrusted-data hygiene: extracted partitions/binaries kept in their own dirs; helper scripts kept in a separate `scripts/` dir and run with `python3 -I` so a planted module can't be imported.

## Tools used (Phase 0)
| Tool | Use |
|---|---|
| `7z` | list/extract MBR partitions and ext4/FAT contents without mounting |
| `fdisk -l` | partition table |
| `file` | ELF identification (arch, PIE, interpreter, stripped) |
| `strings` + `grep` | route strings, codec markers, source filenames, metrics names |
| REA `inspect_go_binary` | Go compiler version, **module dependency list**, build settings, VCS revision — no disassembler, no execution |
| `scripts/carve_gzip.py` | scan ELF for gzip members, decompress, keep OpenAPI/Swagger JSON |
| Python `json` | parse carved OpenAPI spec, tabulate endpoints |

## What Go binaries leak (general)
Even `-trimpath`-stripped Go binaries expose, from the binary alone:
1. **Build info** (`inspect_go_binary`): exact Go version, main module + path, all dependency modules & versions, build flags, **VCS revision/time** (observed here: git `69cd882e14a3`, matches `release.json`).
2. **`embed`-ed assets**: static files compiled in (here, the OpenAPI spec `embedded/api.json.gz` and Swagger-UI `dist/*`). Recoverable by carving gzip/zip members.
3. **Source filenames** via `pclntab` panic/line metadata: 109 `api/*.go` handler files and internal package names (`configstore`, `helper`, `modem`, `modem_calibrate`, `firmware`, `manage`, `types`, `lib`) — reveals code structure even though `-trimpath` removed absolute paths.
4. **Prometheus metric names, SQL fragments, route literals, log strings** in rodata.

Phase 1 adds Ghidra (via REA `open_binary`) for actual function logic. Go pseudocode is messy (goroutines, interface dispatch); conclusions there will be corroborated with strings/pclntab/the carved route table, and labeled inferred.

## Reproduce
```
# partitions already at parts/; binaries at extracted/
python3 -I scripts/carve_gzip.py extracted/wpsd extracted/apidoc   # re-carve OpenAPI
strings -n 6 extracted/wpsd | grep -oE 'api/[a-z0-9_]+\.go' | sort -u   # handler files
```
