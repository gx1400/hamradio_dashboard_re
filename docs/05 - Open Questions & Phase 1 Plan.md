# 05 — Open Questions & Phase 1 Plan

## Open questions after Phase 0
1. **Serial/D-Bus ownership** — both `wpsd` and `wpsd-helper` link serial + dbus. Which process actually opens the MMDVM serial port and issues `systemctl`/NetworkManager calls at runtime? (Deps can't decide this.)
2. **`wpsd-helper` command surface** — exact list of privileged operations it performs and how `wpsd` invokes them (MQTT topics? unix socket framing? the `wpsd-helper.socket` protocol).
3. **`CGO_ENABLED=1` usage** — SQLite is pure-Go, so what needs cgo? Candidates: OLED/framebuffer draw, wiringPi GPIO (`/opt/wpsd/lib/libwiringPi*.so`). Confirm by symbol/import analysis.
4. **Vocoder wire protocol** — default port, TCP framing, how gateways hand AMBE/IMBE/Codec2 frames to `wpsd-vocoder`.
5. **MQTT bus topology** — topics, who publishes/subscribes, whether MMDVM-Display or the gateways are clients.
6. **Licensing/entitlement** — what `wpsd.direct` / `license.wpsd.radio` gate, and how the entitlement key is validated (`entitlement: bad key`).
7. **SQLite schema** — tables behind `profiles`, `people`, alerts, logs; location of the DB file on the data partition at runtime.
8. **Second carved JSON Schema** (`api_doc_0x36ec080.json`) — confirm it is the settings schema and how it maps to `/api/v1/config`.

## Phase 1 — decompilation targets (REA / Ghidra, static)
Priority order; each Go import into Ghidra takes several minutes.

| Target | Tool route | Answers |
|---|---|---|
| `extracted/wpsd` | `open_binary` → `binary_overview`, search `api/router.go`/`server.go` funcs, trace HTTP handlers | Q1, Q3, Q5, Q6, Q7 — real handler logic, serial/dbus calls, cgo imports, license checks, SQL |
| `extracted/wpsd-helper` | `open_binary` → enumerate entrypoints + socket/MQTT handlers | Q1, Q2 — the privileged task catalog |
| `extracted/wpsd-vocoder` | `open_binary` (native, cleaner than Go) → listen/accept + codec calls | Q4 — protocol + codec wiring |

Supporting (no decompiler needed):
- **`extracted/apidoc/api_doc_0x36ec080.json`** — parse to confirm settings schema (Q8).
- **`opt/wpsd/share/sources/*.diff`** vs upstream MMDVM projects — explains the C++ gateway/cross-mode binaries without decompiling them.
- **`opt/wpsd/share/licenses/WPSD-Palisade/{go-modules.txt,dashboard.md}`** — dependency ground-truth (already captured) and dashboard front-end libraries.
- Carve the **Swagger-UI `dist/*`** and any embedded front-end bundle from `wpsd` if the dashboard JS itself is of interest.

## Notes for Phase 1
- Go pseudocode is noisy; corroborate with `pclntab` function names, the carved route table, and rodata strings. Label decompiler-derived claims **inferred**.
- Nothing here requires executing the binaries. If runtime observation is ever wanted (Frida/gdb/running the vocoder), that needs Derek's explicit go first and a chosen sandbox — **not** on the production hotspot.
- Keep appending findings to docs 02–04 and marking the question tracker in `00` as items close.
