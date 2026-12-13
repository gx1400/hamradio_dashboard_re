# 22 — Security Deep-Dives (Phase 2 / wave 3)

Verified results for backlog items BE-7, BE-8, BE-10 (doc 17), produced by parallel
investigators and re-checked against the binary before publishing. House format; no
decompiled-code dumps.

## 1. Discovery egress + GeoIP — no neighbor data leaves; geo is first-party *(observed/inferred)*
**Discovery (confirms doc 10, not refuted):** the only cloud senders are
`direct.(*Client).report` → `POST /v1/report` and `.register` → `POST /v1/register`
(both via the signed `direct` client to `https://api.wpsd.direct`). Payloads:
- report = `name, addresses, https_port, http_port, version, adopted,
  cert{name,not_before,not_after,issuer,sha256,trusted}`; register = `id, version`.
- **No neighbor/peer/mDNS field.** `addresses` is the **device's own** LAN
  addresses. The `discovery` package (Avahi/D-Bus) is LAN-local — `Publish` /
  `discoveryLocal` have no network-egress edges; discovered peers are served only
  to the local dashboard and persisted locally.
- `diagnostics` is a **separate opt-in** self-telemetry channel (system info +
  **coarsened own position** via `roundPosition`); carries no neighbor data.

**GeoIP:** `api.(*Server).handleGeolocate` (`api/geolocate.go`) → `lookupLocation`
does `GET https://api.wpsd.direct/v1/lookup/geoip` through the **same WPSD
backend** (8 s timeout) — **no third-party geocoder**. The **request body is nil**:
no IP, coordinates, callsign, or DMR ID is sent; the backend infers from the
connection's source IP. Response `geoLocation{lat, lon, city, country}` goes only
to the local dashboard. *(Separate: `/v1/lookup/ids` **does** send callsign/DMR IDs
to the same backend — folded into doc 10.)*

## 2. Audio / vocoder — software vs hardware, and the voice features *(observed/inferred)*
**Vocoder path (narrows doc 03):**
- **M17 (Codec 2) and P25 (IMBE) are always done in software** — codec2 +
  mbelib-neo in the native `wpsd-vocoder` helper (UDP 3334).
- **D-Star (AMBE) and DMR/YSF-DN/NXDN (AMBE+2) require the external AMBE hardware
  stick** (DVstick 30); the guide states four times that this voice is coded "only
  while an AMBE stick codes voice," and `wpsd-vocoder` itself says *"D-Star and
  AMBE+2 stop until it is back."* Go side: `vocoder.(*Client)` → `wpsd-vocoder`;
  `ambe.(*Manager/Watcher)` own the stick.

**Voice features** (all ride MMDVM-Host's loopback taps — `[Voice Tap]` 3337 RX
mirror, `[Voice Input]` 3338 TX inject):
- **`answer` + `voiceclips`** — on-air responder spelling *"This is <call>, device
  ID …, IP address …"* and the RF-Remote PIN prompt. Clips are **pre-encoded
  per-codec `.bin` frames embedded in the Go binary** (`clips/{dstar,dmr,ysfdn,
  imbe,m17}/…`), so **no vocoder/stick is needed**; injected to 3338, out on air +
  network. Gated by `answer_on_air`; answers only local-radio calls.
- **`voicetap` → `voicebars`** — "Now Heard" bars (level/spectrum/waterfall) +
  "Listen" (decoded PCM to the **signed-in browser only**; routes
  `/api/v1/voice/stream`, `/voice/listen`). Decoding uses the vocoder, so AMBE
  modes need the stick. **No Internet egress** (public visitors get no audio).
  Confirmed types `voicebars.{Service,stream,packet,Source,Reading,vocPool,
  vocoder}`.
- **`live.(*voiceSender)`** — a second tap subscriber forwarding call audio to
  **WPSD Live**: the one **opt-in off-device** audio egress (Guided Setup step 5)
  → doc 10.
- **`talk`** — browser-mic → vocoder/stick encode → 3338 → network/air.

**Egress:** nothing unexpected — on-air announcements are intended RF/network;
Listen/bars are LAN-authenticated only; WPSD-Live is opt-in.

## 3. Service supervision + the `peoplelog` audit trail *(observed/inferred)*
**`watchdog` = the real supervisor.** A 30 s loop (`Run`→`tick`) reads settings
(`Settings{enabled, link_stale_minutes, services map[string]bool}`), iterates the
`services.ServiceDef` registry (skips `legacy`), and restarts dead or
RF-link-stale units via `services.(*Manager)` (Start/Stop/Restart over D-Bus) —
which per doc 07/19 actuates through the root **`wpsd-helper`**, not the web tier.
Repeated-failure behaviour is a **circuit breaker**: per-service state
(`consecutiveDown, restartTimes[], breakerTripped`) with a rolling restart window;
once a service is **flapping** the breaker **trips and restarts stop** until reset
via `/api/v1/watchdog/reset` (`ResetBreaker`) or enough healthy ticks. Two restart
kinds (process-crash vs link-stale); `bringBackWithHost` restarts MMDVM-Host with
its `DependsOn` gateways; supervision can be **held** during calibration / firmware
update / `pull` migration. Routes `/api/v1/watchdog/{settings,status,reset}`.
Entirely local; no egress. *(window/threshold constants: open.)*
- **`procmon`** = read-only "System › Processes" sampler (no kill/restart).
- **`pull`** = one-shot old-device migration client (SSH/legacy-web), not a
  supervisor; it is a watchdog `Hold` trigger.

**`peoplelog` — the who-did-what audit trail (security-relevant):**
- **Schema** `peoplelog.Entry`: `at, who, token, kind, target, prev, role, detail,
  ok, from` — timestamp, actor, actor-token, action kind, object, previous value,
  actor role, detail, success flag, origin.
- **Storage:** persisted through the shared **device-state store** — `(*Log).Add`
  buckets entries by **UTC day** and saves them as a **JSON blob in a
  `device_state (key, value, updated_at)` row** in `wpsd-data.db` (DDL confirmed in
  the binary). Per-day bucket capped at **2000** entries; `List` pages 100
  (max 1000), walking day-keys backward; old buckets pruned.
- **Records:** account/admin actions — adopt, login/logout, reset-code, people
  add/remove/rename, invite create/accept/cancel, own-password, session end, and
  co-located tokens (`service.control`, `system.timezone`, `wifi.*`, console/SSH
  key add/remove). *(exhaustive `kind` list: open.)*
- **NOT tamper-evident** — the schema has **no hash/chain/signature/sequence**;
  it's plain JSON appended to a mutable `device_state` row, and `(*Log).Clear`
  wipes it wholesale on ownership release / Device Reset. Good for owner
  visibility, **not** forensic evidence against a local privileged actor (root or
  the `wpsd` user owning `wpsd-data.db` can edit rows undetectably).
- **Off-device:** no evidence it is transmitted; lives in local SQLite, served over
  the authenticated dashboard (`handleLog`, owner / full-operator). *(Open: whether
  the support/diagnostics backup sweeps `device_state` rows; exact read-route gate.)*

## Status
Backlog BE-7, BE-8, BE-10 → **done** (doc 17). Egress additions (WPSD-Live opt-in
audio, `/v1/lookup/ids`, `/v1/lookup/geoip`) folded into doc 10; audit-trail row
added to doc 07.

## Cross-references
`03 - Architecture`, `06`, `07 - Security & Auth`, `10 - Egress`, `12 - Backend`,
`16 - Feature Deep-Dives`, `19`/`21` (prior deep-dives).


---
### Update — Phase 3 (peoplelog egress + read gate, from decompilation)
- **Backup does NOT carry the audit trail (resolved).** `backup.Write` assembles a
  **curated JSON export** — `manifest.json, settings.json, profiles.json,
  security.json, secrets.json, device.json, custom-hosts.json,
  custom-settings.json, modem.json, backup.bin` (passphrase-encrypted via
  `backup.KDF`/`.enc`) — **not a raw `wpsd-data.db` dump**. The `device_state`
  table (which holds `peoplelog`) is therefore **not included**, so the audit trail
  does **not** leave the device via the owner backup. *(observed; residual: exact
  contents of `backup.bin`.)* Support/diagnostics remain system-info only (doc 10).
- **Read gate = the global auth gate (resolved).** `handleLog` reads via
  `auth.(*Service).Log` and streams CSV (`who-did-what.csv`); it has **no extra
  per-handler capability check** — the `denyWhy`/`FUN_0066c750` calls in it are the
  shared HTTP-error writer (here **400** for bad `before`/`limit`/date params, the
  same helper Gate uses for 401/403). Authorization is the global `auth.Gate`/
  `classify` on `/api/v1/people/*` = the **authenticated owner/account tier** (not
  public, not unauthenticated). *(observed; the exact owner-vs-full-operator line
  for this specific read is set by `classify`'s path class — not byte-pinned.)*
