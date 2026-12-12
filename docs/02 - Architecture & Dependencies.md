# 02 — Architecture & Dependencies

> **See also doc 25 — Technology Stack & Frameworks** for the single consolidated, version-pinned framework/dependency view (frontend Svelte 5 + Vite; backend Go stdlib net/http; pure-Go SQLite).

## The three binaries (all `/opt/wpsd/bin/`, arm64)

| Binary | Size | Language | Build | Runs as |
|---|---|---|---|---|
| `wpsd` | 58 MB | **Go 1.26.1** (gc, CGO_ENABLED=1, trimpath) | git `69cd882`, 2026-12-11 | systemd `wpsd.service`, user `wpsd`, `CAP_NET_BIND_SERVICE` only |
| `wpsd-helper` | 31 MB | **Go 1.26.1** (same build) | same revision | socket-activated `wpsd-helper.socket`→`.service` |
| `wpsd-vocoder` | 414 KB | **native C/C++** (not Go — no build-info) | version string `2026.11.1` | `wpsd-vocoder.service` (see doc 03) |

*Correction to the initial pass:* only `wpsd` and `wpsd-helper` are Go. The vocoder is a native ELF; it was wrongly grouped with the Go binaries at first. **Observed.**

Both Go binaries share main module `wpsd` @ `v0.0.0-20261211221009-69cd882e14a3` and the same VCS revision as `release.json` — one repo, two `cmd/` entrypoints (`wpsd/cmd/wpsd`, `wpsd/cmd/wpsd-helper`). **Observed.**

## `wpsd` dependencies → capabilities

39 modules. Grouped by what they reveal (dep = **observed**; capability = **inferred**, strength noted):

| Capability | Evidence (modules) | Strength |
|---|---|---|
| **HTTP + self-documented API** | `swaggo/swag`, `swaggo/http-swagger/v2`, `swaggo/files/v2`, `go-openapi/{spec,swag,jsonpointer,jsonreference}` | strong — Swagger UI at `/api/docs/`, spec served `/api/docs/doc.json` |
| **Live push to dashboard** | `gorilla/websocket` | strong — WS endpoints incl. `/api/v1/voice/stream`, `/api/v1/live/*` |
| **Internal message bus (MQTT broker + client)** | `mochi-mqtt/server/v2` **+** `eclipse/paho.mqtt.golang` | strong — `wpsd` *hosts* a broker (`/broker/*` strings, "mochi mqtt server started") and also connects as a client; `/api/v1/mqtt/*` (10 ops) |
| **System/service control over D-Bus** | `godbus/dbus/v5` | strong — `org.freedesktop.DBus`, `systemctl unmask`, unit names `dmrgateway.service` etc. |
| **Serial MMDVM modem I/O** | `go.bug.st/serial` | strong — "reading MMDVM %s", `/api/v1/modem/*` |
| **Local database** | `modernc.org/sqlite` (+ `libc/memory/mathutil`) = pure-Go SQLite | strong — SQL strings: `DELETE FROM profiles`, `message LIKE ? ESCAPE`, `pragma journal_mode` |
| **SFTP / SSH** | `pkg/sftp`, `kr/fs`, `golang.org/x/crypto` | strong — backups, SSH key mgmt (`/api/v1/security/ssh/keys`) |
| **System telemetry** | `shirou/gopsutil/v3`, `tklauser/{go-sysconf,numcpus}` | strong — Prometheus metrics `wpsd_cpu_usage_ratio`, `wpsd_uptime_seconds`, `wpsd_power_throttled`, `wpsd_swap_used_bytes` |
| **Image generation** | `golang.org/x/image` | medium — QSL/QSO cards, screen/dashboard graphics |
| **Config parsing** | `BurntSushi/toml`, `gopkg.in/yaml.v2/v3` | strong — `.ini`/TOML gateway configs, YAML internal |
| **JSON perf / schema** | `mailru/easyjson`, `josharian/intern`, `KyleBanks/depth`, `golang.org/x/{tools,mod}` | medium — codegen/runtime support for the API layer |
| **IDs, humanize, bigfft** | `google/uuid`, `rs/xid`, `dustin/go-humanize`, `remyoudompheng/bigfft` | low-medium — misc; bigfft likely pulled via a math dep |

`/debug/pprof/*` strings → **pprof profiling is compiled in** (observed). `CGO_ENABLED=1` but SQLite is the pure-Go port, so cgo is used for something else — **open** (candidates: OLED/framebuffer or wiringPi GPIO; see doc 05).

## `wpsd-helper` dependencies → role

18 modules — a strict subset of `wpsd`. **Present:** serial, dbus, paho MQTT **client** (no broker), gorilla/websocket, x/crypto, x/image, modernc sqlite, toml, go-humanize, bigfft. **Absent vs `wpsd`:** all swaggo/go-openapi (no web/API), `mochi` broker, `pkg/sftp`, `gopsutil`, yaml, x/tools/mod, easyjson.

**Inference (strong):** `wpsd-helper` is a **socket-activated worker** with no web surface. It holds the serial + D-Bus + crypto + sqlite capabilities needed to touch hardware and the system, and talks to `wpsd` over the MQTT bus and/or websocket. The source dir `helper/` (34 `.go` refs) and `modem`/`modem_calibrate`/`firmware` packages suggest its jobs include modem reset/detect, calibration, and firmware flashing.

**Caveat / open:** `wpsd` *also* links serial and dbus, so the capability split is not clean-cut from deps alone. The exact division of labor (which process actually opens the serial port at runtime, what commands cross the socket) needs Phase 1 decompilation. The systemd design (`wpsd` unprivileged + `CAP_NET_BIND_SERVICE`; `wpsd-helper` socket-activated) is the strongest evidence that helper does the privileged work. **Inferred.**

## Inferred architecture (to be confirmed in Phase 1)
```
         serial (MMDVM modem)        D-Bus (systemd / NetworkManager)
                  │                            │
   [MMDVM-Host, *Gateway C++]            [wpsd-helper]  ── privileged worker
                  │                        │   │
                  └──── MQTT bus (mochi broker inside wpsd) ────┐
                                      │                         │
   browser ◄── HTTP/WS/Swagger ── [ wpsd ] ── SQLite (profiles, logs, people)
                                      │
                             [wpsd-vocoder] (TCP, software/HW AMBE)
```
Lines are inferred data paths; only the process list, deps, and systemd units are observed.


## Handler & package map (from pclntab source filenames)

All 109 handlers are `api/*.go` in **one Go package** inside `wpsd` — the whole
REST/dashboard tier is a single package, one file per feature (no microservices).
This is an independent corroboration of the carved OpenAPI spec (pclntab vs
`embed`-ed doc). **Observed** (filenames) / **inferred** (grouping & purpose).

Internal package layout (from pclntab dir prefixes): `cmd/{wpsd,wpsd-helper}`,
`api/`, `configstore/`, `helper/`, `modem/`, `modem_calibrate/`, `firmware/`,
`manage/`, `lib/`, `types/`.

Feature groups (handler stems):
- Onboarding: firstboot, firstbootids, firstopen, setupstatus, setupsteps, terms, signin, accountreset, geolocate, clock
- Modem/RF: modempresence, modemreset, modemreport, modemlights, displaymodem, dmrhardware, dmrbeacons, calibration, levelsetup, freqclash, freqhold, radiochecks, repeater, relink
- Firmware flashing: firmware, firmwarefit, firmwarekept, castfw, nextion
- Display/screen: displayoled, displaytemp, statusdisplay, wpsdscreen, screenfb, loginscreens, nextionbuttons, themes, hardwaretheme, dashmodes
- Vocoder/AMBE: ambestick, stickhost, airtest, answer
- Config/profiles/modes: profiles, profilefirst, profilekeep, profilelist, profileschedule, customsettings, customhosts, settingsview, pagefilters, dialplan, dgid, crossmode, xmode
- Backup/restore/integrity: backup, autobackup, restorefit, control_backup, integrity, integrityrepair, bootcheck
- Logs/support/diag: errorlog, logdetail, faults, console, summary, support, supportanswers, supportfiles, supporttickets, pprof
- Networking/remote: direct, discovery, discoverylogins, outbound, pull, rfremote
- Ham features: rollcall, rollcallplans, people, alerts, cues, qsl, talk, tgnames, guide
- Licensing: license, direct, terms, bmcheck
- Control/infra: control, control_api, control_backup, switched, autostart, reset, updates, wpsdupdates, manifest, router, server, middleware, web, apidocs_page

### Notable discoveries
- **`screenfb`** = direct Linux **framebuffer** drawing → likely the reason `CGO_ENABLED=1` (TFT/OLED). *(inferred, medium-strong; narrows open Q3.)*
- **`pprof`** is a deliberate API handler, not just Go's default mux → `/debug/pprof` is wired in; should be auth-gated (Phase 1 security check).
- **`integrity` + `integrityrepair`** = the OS self-checks and **repairs its own config/files** (matches the "WPSD files repair" guide screens). *(inferred.)*
- **`discovery` + `discoverylogins`** = LAN discovery of other hotspots **plus credential handling** → a credential path to examine in Phase 1.
- **`control` / `control_api` / `control_backup`** = a distinct "control" subsystem; prime candidate for the **bridge to `wpsd-helper`** (privileged side). *(inferred, open Q1/Q2.)*
- **`middleware`** = single chokepoint for auth (Bearer/cookie), CORS, logging → first file to read in Phase 1 for the security model.
- **`switched`** = A/B rootfs **slot-switch** handler, tying the web tier to the dual-rootfs update design.
- **`bmcheck`** = Brandmeister account/hotspot self-check; **`qsl`** = QSL-card generation (explains the `x/image` dep); **`answer`** = likely parrot/echo-test responder.
- **`outbound` + `pull` + `direct`** = outbound calls to WPSD infrastructure (host-file/update pull, `wpsd.direct` remote access) → the main network-trust surface.

**Limits:** filenames give the feature map and code structure only — not logic,
auth enforcement, parameters, or which handlers call the helper (Phase 1).
`-trimpath` stripped absolute paths, so these are module-relative.


## Privilege boundary & internal packages (Phase 1, decompiler-free)

**The `wpsd` → `wpsd-helper` bridge is a unix socket** `/run/wpsd/helper.sock`
(`root:wpsd`, mode 0660). The unprivileged `wpsd` (group `wpsd`) sends typed RPC
requests; root `wpsd-helper` executes them. Helper is hardened
(`NoNewPrivileges`, `ProtectHome=read-only`, `PrivateTmp`). This closes open
Q1/Q2. **Observed** (systemd units + `helper.(*Client).call`).

Privileged RPC surface (typed arg structs, each with `validate()`): `APArgs`
(Wi-Fi AP), `ClockArgs`, `ConsoleKeyArgs`, `GPSDArgs`, `HostnameArgs`,
`ImportArgs`, `IntegrityScanArgs`/`IntegrityRepairArgs`, `JoinArgs`, `LayerArgs`,
`OSInstallArgs`, `PasswordArgs`, `PowerArgs`, `PriorityArgs`, `ProfileArgs`,
`RegDomainArgs`, `ResetRequest`. Helper CLI verbs: `os-trial`, `layer-mount`.
**Observed.**

`wpsd` internal packages (from pclntab): `api, auth, signin, license, licensehdr,
release, configstore, config, storetypes, services, modem, modemreset,
modem_calibrate(xmode), firmware, cast, nextion, display, fbscreen, wpsdscreen,
themes, ambe, livewire, mqtt, netsetup, outbound, rfremote, gps, qrcode,
integrity, firstboot, devstate, platform, version, timeinfo, tzname, helper`.
Notably **`fbscreen`** (framebuffer) confirms the `CGO_ENABLED=1` reason — direct
TFT/OLED drawing (open Q3 largely resolved). **Observed/inferred.**

The A/B update design is explicit on disk: OS "layer" releases live at
`/data/wpsd/layers`, mounted to `/opt/wpsd/etc` by `wpsd-helper layer-mount`;
`wpsd-helper os-trial` trials a freshly installed OS then keeps or rolls back
(state in `/var/lib/wpsd-helper/os-trial.json`). **Observed.**
