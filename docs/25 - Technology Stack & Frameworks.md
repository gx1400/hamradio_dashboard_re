# 25 — Technology Stack & Frameworks

Single consolidated view of WPSD Palisade's frameworks and dependency stack, with
exact versions from the binary's Go build info. Supersedes the framework notes
scattered across docs 02 / 12 / 13 / 14 / 23. *(observed unless noted)*

## At a glance
| Layer | Choice |
|---|---|
| **Frontend framework** | **Svelte 5 + Vite** (compiled to static assets, `go:embed`-ded) |
| **Backend language** | **Go 1.26.1** (arm64), single static binary `wpsd` |
| **Backend web layer** | **Go standard-library `net/http`** (Go 1.22 `ServeMux` pattern routing) + a thin custom `api.(*Server)` and middleware — **no web framework** (no chi/gin/echo/fiber) |
| **Data store** | **SQLite** via pure-Go **`modernc.org/sqlite`** (CGo-free); `wpsd-config.db`, `wpsd-data.db` |
| **Live data** | Server-Sent Events (`/api/v1/mqtt/stream`) + `gorilla/websocket` (console, talk) |
| **Messaging** | embedded MQTT broker (`mochi-mqtt`) + MQTT client (`paho`) |
| **Privileged ops** | root `wpsd-helper` over a unix socket (separate Go binary) |
| **Build** | main module `wpsd v0.0.0-20261211221009-69cd882e14a3` (commit `69cd882e14a3`, 2026-12-11); ELF build-id `ca476761…` |

## Frontend — a framework (Svelte), not React
- **Svelte 5 + Vite**: the inflated dashboard bundle has 4,953 `svelte-*` scoped
  classes + Vite markers and **0 Redux**; state is Svelte signals + singleton
  stores. (doc 23 §2 — this **corrected** docs 13/14, which had said React/Redux.)
- Shipped as static assets embedded in the Go binary under `embedded/dist/`;
  fonts Geist / IBM Plex / Red Hat / Atkinson Hyperlegible / Montserrat.
- Live data over **SSE** (16 named events) + owner-only **WebSockets**
  (`/api/v1/console`, `/api/v1/talk/call`). **PWA** manifest but **no service
  worker** (no offline caching).
- The **only** React/Redux in the image is the vendored **Swagger-UI** viewer for
  `/api/docs` — not part of the dashboard.

## Backend — Go stdlib, deliberately framework-light
- HTTP served by stdlib `net/http`; routing is `ServeMux` method+path patterns
  registered in `api.(*Server).registerRoutes`; auth/logging are custom
  middleware (`auth.Gate`), not a framework. This is the "stdlib-first" Go style,
  the opposite of a batteries-included framework like FastAPI/Django.
- Persistence is **pure-Go SQLite** (`modernc.org/sqlite`) — no CGo, no libsqlite3
  system dependency; segregated tables (`secrets`, `device_state`, config) per
  doc 19.
- OS/hardware integration is direct: D-Bus (`godbus`) to systemd/NetworkManager/
  Avahi, `go.bug.st/serial` to the modem/Nextion, `gopsutil` for process metrics,
  and the privileged `wpsd-helper` for root actions.

## Dependency stack (exact versions, from Go build info)
Toolchain **go1.26.1**. Third-party modules:

| Purpose | Module | Version |
|---|---|---|
| WebSocket (console/talk) | `github.com/gorilla/websocket` | v1.5.3 |
| Swagger UI + spec gen | `github.com/swaggo/http-swagger/v2` | v2.0.2 |
| | `github.com/swaggo/files/v2` | v2.0.0 |
| | `github.com/swaggo/swag` | v1.16.6 |
| | `github.com/KyleBanks/depth` | v1.2.1 |
| OpenAPI model | `github.com/go-openapi/spec` | v0.20.6 |
| | `github.com/go-openapi/swag` | v0.19.15 |
| | `github.com/go-openapi/jsonpointer` | v0.19.5 |
| | `github.com/go-openapi/jsonreference` | v0.20.0 |
| SQLite (pure-Go) | `modernc.org/sqlite` | v1.56.0 |
| | `modernc.org/libc` | v1.74.4 |
| | `modernc.org/memory` | v1.11.0 |
| | `modernc.org/mathutil` | v1.7.1 |
| | `github.com/remyoudompheng/bigfft` | (20230129) |
| MQTT broker (embedded) | `github.com/mochi-mqtt/server/v2` | v2.7.9 |
| MQTT client | `github.com/eclipse/paho.mqtt.golang` | v1.5.1 |
| D-Bus (systemd/NM/Avahi) | `github.com/godbus/dbus/v5` | v5.2.2 |
| Process/system metrics | `github.com/shirou/gopsutil/v3` | v3.24.5 |
| | `github.com/tklauser/go-sysconf` | v0.3.12 |
| | `github.com/tklauser/numcpus` | v0.6.1 |
| Serial (modem/Nextion) | `go.bug.st/serial` | v1.8.0 |
| SFTP (device migration) | `github.com/pkg/sftp` | v1.13.10 |
| | `github.com/kr/fs` | v0.1.0 |
| Crypto (argon2, ssh, …) | `golang.org/x/crypto` | v0.55.0 |
| Low-level syscalls (SO_PEERCRED) | `golang.org/x/sys` | v0.47.0 |
| Config: TOML / YAML | `github.com/BurntSushi/toml` | v1.6.0 |
| | `gopkg.in/yaml.v3` | v3.0.1 |
| | `gopkg.in/yaml.v2` | v2.4.0 |
| Fast JSON | `github.com/mailru/easyjson` | v0.7.6 |
| | `github.com/josharian/intern` | v1.0.0 |
| IDs | `github.com/google/uuid` | v1.6.0 |
| | `github.com/rs/xid` | v1.4.0 |
| Formatting | `github.com/dustin/go-humanize` | v1.0.1 |
| Text / image / net / sync / mod / tools | `golang.org/x/text` v0.41.0 · `x/image` v0.38.0 · `x/net` v0.57.0 · `x/sync` v0.22.0 · `x/mod` v0.38.0 · `x/tools` v0.48.0 | |

Licensing/supply chain: all are permissive OSS (BSD/MIT/Apache-class); worth a
quick security glance on any version bump at release time (see doc 24 diff:
`thirdparty_packages.txt`).

## Cross-references
`02 - Architecture & Dependencies`, `12 - Backend Design`, `13`/`14` (frontend),
`19`/`23` (security of these components), `24` (baseline — `thirdparty_packages.txt`
is the per-release dependency diff key).
