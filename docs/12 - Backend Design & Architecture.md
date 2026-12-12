# 12 — Backend Design & Architecture

How the WPSD Palisade backend is built. Sources: GoReSym package/function
decomposition (89 `wpsd/internal/*` packages), the carved OpenAPI (399 ops),
decompiled handlers (`re-out/decomp/`), SQLite/table strings, and rootfs layout.
**observed / inferred** labels throughout. Nothing executed.

## 1. Shape of the system (observed)
A **single statically-linked Go binary** — `/opt/wpsd/bin/wpsd` (Go 1.26.1,
arm64, non-PIE) — is the whole control plane. It is not a microservice stack; it
is a **monolith with four jobs**:
1. **HTTP API server** — REST `/api/v1` (stdlib `net/http` `ServeMux`, Go-1.22
   pattern routing; no third-party web framework).
2. **Web server for the embedded SPA** — the React dashboard is compiled into the
   binary (`embedded/dist/…` via Go `embed.FS`) and served directly (see doc 13).
   It also serves Swagger UI at `/api/docs` and Go `/debug/pprof/`.
3. **Config manager** — the DB is the source of truth; it **generates** the
   classic MMDVM `.ini` files that the radio processes consume.
4. **Process supervisor** — it starts/stops/watches the MMDVM gateway processes
   via systemd (dbus) and a watchdog.

A second **privileged helper** (`helper` package, 125 funcs; the `wpsd-helper`
service) performs root-only actions (writing system files, network, systemd) so
the main server can run less privileged — a split-privilege design.

## 2. Package decomposition (observed — GoReSym)
89 internal packages; the big ones by function count, grouped by concern:

| Concern | Packages |
|---|---|
| **HTTP/API** | `api` (2262 fns — all handlers), `signin`, `loginscreen`, `admin`, `security`, `auth` (212), `outbound`, `jsonout`, `pagefilters`, `answer` |
| **Config & profiles** | `configstore` (284), `config`, `profilesched` (112), `customhosts`, `hostlists`, `storetypes` — profiles live in DB tables below |
| **Radio / modem** | `firmware` (274), `modem_calibrate` (197), `modem` (124), `cast` (124), `modemreset`, `ambe` (58), `vocoder` (8), `mmdvminfo`, `dmrgateway` (87), `xmode`, `radiocheck`, `freqclash`, `idclash`, `bmcheck`, `relink`, `talk`, `tgnames` |
| **Services / supervision** | `manage` (198), `services`, `procmon`, `watchdog`, `livewire`, `serialport` |
| **Display / screen** | `display` (68), `wpsdscreen` (61), `nextion`, `nextioncmd`, `fbscreen`, `voicebars`, `voiceclips`, `voicetap`, `themes`, `qrcode` |
| **Network / setup** | `netsetup` (210), `natcheck`, `gps`, `rfremote`, `broker` (60, MQTT), `mqtt` (211) |
| **Updates / integrity / licensing** | `wpsdupdates` (102), `updates`, `pull`, `hostfiles` (136), `release`, `integrity`, `licensehdr`, `license`, `terms`, `firstboot`, `bootcheck`, `version` |
| **Telemetry / integrations / discovery** | `diagnostics` (58), `integrations` (118), `discovery` (92), `direct` (82), `alerts`, `live` (48), `peoplelog`, `rollcall` (68), `support`, `airtest` |
| **Backup / logs / state** | `backup` (85), `autobackup` (78), `logarchive` (123), `devstate` |
| **Platform / helper** | `helper` (125), `platform`, `system` (74), `servertime`, `timeinfo`, `tzname`, `tlscert`, `setupsteps`, `guide` |

## 3. Data model (observed — SQLite)
Config and state persist in SQLite (the data partition `wpsd/` DB). Key tables:
- **Profiles:** `profiles`, `profile_values`, `profile_services` (which services
  are enabled per profile), `profile_custom`, `profile_prefs`. WPSD supports
  **multiple named config profiles** with **scheduled switching** (`profilesched`;
  UI: "Profile switched", `profile-schedule`).
- **Config:** `config_values` (`service_id, section, key, value`), `custom_settings`,
  `custom_hosts`, `service_metadata`. These feed `.ini` generation (§4).
- **Radios/CAT:** `rigs`, `rig_values` (`SELECT id FROM rigs ORDER BY name` — rig
  control memories).
- **Operating log:** `call_stats`, `last_heard`, `callsign_lookups`, `links`
  (QSO/last-heard history; CSV export).
- **System state:** `device_state`, `render_state`, `snapshots` (config
  snapshots/backups), `entries` (a journal-log mirror: ts/priority/unit/message),
  `stats_meta`, `meta`, **`secrets`** (tokens/keys — the device key, API tokens).

**Design point:** the DB is authoritative; INI files are disposable generated
artifacts. `configstore` rewrites them (observed strings: `configstore: MMDVMHost
[%s] %s %q rewritten as %d Hz`, `dmrgateway custom network rules written (Auto TG
Rewrite)`, `write station settings`, `write the reflector defaults`).

## 4. Config generation & the radio stack (observed/inferred)
WPSD orchestrates the standard **MMDVM suite** — separate processes, not part of
the Go binary. From the DB it generates the classic INIs (present on the data
partition: `MMDVM-Host.ini`, `DMRGateway.ini`, and ~12 more) and manages the
services: **MMDVMHost** plus per-mode gateways (DMR via `dmrgateway`, YSF, P25,
NXDN, M17, DG-ID, D-Star gateway, APRS/`MobileGPS`/gpsd, POCSAG/DAPNET). The Go
server supervises them via **systemd over dbus**
(`org.freedesktop.systemd1.Manager.EnableUnitFiles`), coordinates **exclusive
modem port access** (`stopping mmdvmhost for exclusive port access`), and a
`watchdog` restarts crashers (`watchdog: %s crashed again; checking it without its
custom settings`). `procmon` monitors; `firmware`/`cast`/`modem_calibrate` handle
the modem hardware (STM32 F446RE/F767ZI `.elf`, MMDVM_HS, CAST, Nextion screens).

## 5. API surface & auth (observed)
- **Router:** stdlib `net/http` `ServeMux` with method+path patterns. ~399
  operations (GET 164 / POST 148 / PUT 63 / DELETE 20 / PATCH 4) across tags
  **core / services / system** (doc 04, `endpoints.md`).
- **Auth:** `auth.(*Service).Gate` middleware gates protected routes; identity is
  a **session cookie** or **`Authorization: Bearer wpsd_…` API token** (doc 07/11).
  Passwords are **Argon2id**; change-password revokes all tokens. Roles =
  **owner + up to 20 invited users**. Setup/login flow: `/api/setup/state`,
  `/api/setup/login`.
- **Secret hygiene:** redaction regexes for `password|passwd|passphrase|secret|
  token|authkey|apikey|api_key|dashboardtoken` in logs/exports.
- **Geolocation:** resolved via `/v1/lookup/geoip` (answers doc 10's open item —
  a GeoIP lookup endpoint, WPSD-side; not a third-party geocoder).

> **Resolves doc 07 open question:** `/debug/pprof/` **is** compiled in and served
> (`<title>/debug/pprof/</title>`). Whether it sits inside or outside `auth.Gate`
> is the remaining check — trace `Gate`'s xrefs (doc 11, Part A). Treat pprof as
> sensitive; it should be gated or bound to loopback.

## 6. External communication & trust (cross-ref)
Egress, payloads, auth and the WPSD `X-WPSD-*` signed-request scheme are in
**doc 10**; licensing/phone-home and the signed supply chain in **doc 06**;
host-file fetch auth in **doc 10 §Host-file download auth**. Updates use an **A/B
slot** design (`slot_a`/`slot_b`, doc 02) with signature-verified images and the
`integrity` package.

## 7. Design assessment (inferred)
- **Monolith + generated-config + supervisor** is a clean fit for a single-board
  appliance: one binary to ship/sign/update, DB as source of truth, and the
  battle-tested MMDVM processes left intact underneath a modern control plane.
- **Split privilege** (`helper`) limits the attack surface of the web-facing server.
- **Trade-off:** `api` is a 2262-function god-package — most logic funnels through
  one HTTP layer; the signed-request scheme and `Gate` are the security chokepoints
  (single-chokepoint pattern from doc 08).

## Cross-references
`02 - Architecture & Dependencies`, `04 - API Surface`/`endpoints.md`,
`06 - Licensing & Phone-Home`, `07 - Security & Auth Observations`,
`09 - Function Index`, `10 - External API Calls & Data Egress`,
`11 - License & Auth Walkthrough`, `13 - Frontend Features & Design`.
