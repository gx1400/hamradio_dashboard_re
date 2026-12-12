# 14 — Frontend Workflows & User Interactions

Task-oriented companion to doc 13. Each workflow lists the **entry point**, the
**user's steps**, what the **UI does**, the **API calls / backend** behind it,
and **guardrails** (validation, confirmations, failure copy). Grounded in carved
UI strings, exported workflow methods (`setupsteps`, `firstboot`, `netsetup`,
`wpsdupdates`, `firmware`, `backup`, `rfremote`, `profilesched`, `auth`) and the
OpenAPI. **observed / inferred** labelled. Nothing executed.

## Navigation model (observed)
The dashboard is organised into top areas the UI copy points at repeatedly:
**Dashboard** (live), **Radio ▸** (per-mode + Modem & Radio, Repeater, APRS,
RF Remote Control), **System ▸** (Security, Updates, Integrations), and a
**Manage** tab (service pause/enable). Roles are **owner / operator / viewer**
(`enums:"owner,operator,viewer"`); some actions are owner-only
("only someone the owner invited can do this").

---

## 1. First run — Guided Setup (unboxing → on air) *(observed: `firstboot`/`setupsteps`)*
**Entry:** fresh flash boots; device raises its own Wi-Fi AP / captive portal at
`172.16.42.1`; user joins from a phone/laptop and the dashboard opens.
**Steps & UI:**
1. **Network** — pick Wi-Fi country, scan, join a network (or stay on Ethernet).
   (`firstboot: WiFi country`; `netsetup.ScanNetworks/Join`.)
2. **Owner password** — set it; it becomes the dashboard + SSH (user `wpsd`) +
   Console password (`firstboot: set the wpsd Linux password`).
3. **Station identity** — callsign; DMR/NXDN IDs are **auto-filled from a callsign
   lookup** (`firstboot: IDs of %s filled in (DMR %d, NXDN %d)`); time zone.
4. **Modem** — auto-detect; if unknown, choose it ("Modem %q isn't one WPSD
   Palisade knows; choose it in Radio ▸ Modem"; `detectModemAtFirstBoot`).
5. **License / claim** — a **claim code from the WPSD account** is sent with the
   license check (`firstboot: a claim code from the WPSD account`); terms are
   offered and agreed.
**Guardrails:** callsign/ID format rules; modem-mismatch and under-voltage
warnings; settings written atomically via `configstore` (if the store is
unavailable, station/modem settings are skipped and reported).

## 2. Sign in & monitor *(observed)*
**Entry:** `http://<name>.local/`. **Steps:** enter **Owner password** →
Dashboard. **UI/API:** live **last-heard** (by mode, RF vs network), active calls,
talk time, voice bars; CSV export. `/api/v1/dashboard/modes`, `/v1/nets/live`,
websocket for live updates. **Guardrail:** failed logins lock out; password
change ends all logins and revokes API tokens.

## 3. Claim & name the device (wpsd.direct) *(observed: `direct`)*
The device registers a `wpsd.direct` name and is reachable as `<name>.local`.
UI offers **"Keep it: bookmark it, or scan the [QR] code to keep it on your
phone"**, and an **adopt** flow ("to adopt the device and set up your station").
Backing calls are the signed `direct` register/report (doc 10).

## 4. Configure a mode / network — e.g. DMR *(observed)*
**Entry:** Radio ▸ DMR. **Steps:** choose network/master (BrandMeister/TGIF/
FreeDMR…), enter the network's credentials, set color code, talkgroups, dynamic
TGs, beacons. **Add your own reflector/host:** Radio settings write to
`custom_hosts` ("your own reflectors are added there"). **API/backend:**
`config_values` rows → `configstore` **regenerates** `MMDVM-Host.ini` /
`DMRGateway.ini` and restarts the affected service (`services: restart …`).
**Guardrails (inline validation copy):** color code must be 0–15; TGs in range;
"DMR connected straight to a master with no address; set the network in Radio ▸
DMR"; duplex/beacon and satellite-sub-band refusals; hand-edits to the `.ini`
files are rejected ("Use the dashboard instead").

## 5. Profiles — save, switch, schedule *(observed: `profiles`/`profilesched`)*
- **Unsaved changes** show as "changed, not saved to it"; the user can
  **save**, **save-as** a new profile, or **discard**.
- **Switch:** pick a profile → services restart as needed
  ("switched to %q in %d ms; restarted/started/stopped …").
- **Schedule:** build time-based plans (`NetPlans`/`NetsDue`/`FireNow`), with
  **dismiss / go-back** for a fired change; integrates with Roll Call nets.

## 6. Software update *(observed: `wpsdupdates`)*
**Entry:** System ▸ Updates (or an offered banner). **Steps:**
1. **Check** → shows newest available (`/api/v1/wpsd-updates/newest`).
2. **Agree to terms** if offered (`/api/v1/license/terms/agree`).
3. **Install** → a **backup is taken first** (held backups), then
   "installing %s (%d of %d)", then **"Restart the device now?"**
   (`/api/v1/updates/install`, `/api/v1/updates/restart`; or POST
   `/api/v1/wpsd-updates/action` with `install|cancel|dismiss|seen`).
4. Device **restarts into the new release** (A/B slot).
**Guardrails:** owner-only; tester channel requires an entitlement that includes
it; "the install didn't start; System ▸ Updates shows why"; cancel/dismiss
supported; only an installed (not live-booted) WPSD can update.

## 7. Modem firmware update *(observed: `firmware`)*
**Entry:** Radio ▸ Modem (firmware section). **Steps:** Check → Identify modem →
Flash (CAST mainboard / STK500 / Cortex-M) → progress → done.
**Guardrails:** "Check that the Modem is seated or plugged in, and that the Modem
chosen matches it"; **under-voltage refusal** ("power supply or cable is too weak
to update the modem safely"); recovery if the stick's bootloader stalls;
`/api/v1/firmware-update`.

## 8. Backup & restore *(observed: `backup`/`autobackup`)*
- **Manual backup:** download an encrypted Station File (includes SSH keys);
  passphrase ≥ 8 chars.
- **Restore:** upload the file + passphrase ("wrong passphrase, or the file is
  damaged"); the **backup's owner password does not override the device's**
  ("the Station File's owner password is the login, not the backup's"); can also
  restore from the boot partition.
- **Auto-backup:** schedule off-device backups to a remote; prunes old ones
  (`ProbeRemote`/`Send`/`Keep`).

## 9. Users, roles & API tokens *(observed: `auth`)*
- **Invite:** owner invites a person with a role **owner/operator/viewer**
  (`auth.InviteAcceptRequest`); capacity **~20 people+invites**
  ("remove someone first"); name collisions blocked
  ("someone already signs in with that name, or has an invite for it").
- **API tokens:** create a named token (name ≤ 40 chars) → `Authorization: Bearer
  wpsd_…`; **all tokens are revoked when the owner password changes**.

## 10. Security — password, reset, SSH, console *(observed: `auth`/`security`)*
- **Change owner password** (dashboard + SSH + Console); revokes tokens/logins.
- **Forgot it:** reset using a **code from the WPSD account**
  (`/api/v1/auth/password-check`; "that reset code isn't right, or it was used…";
  the server is told the code was used).
- **SSH** is off by default — "turn it on in System ▸ Security"; the **web
  Console** (dmesg/log viewer) "needs SSH on".

## 11. RF Remote Control *(observed: `rfremote`)*
**Entry:** Radio ▸ RF Remote Control. **Steps:** enable → a **PIN** is generated
(`EnsurePIN`/`RandomPIN`, or set your own). Over the air, the owner sends
PIN-prefixed group codes to control the hotspot (drop DMR IDs / M17 dests, switch
things). **Simulate** lets you test a code in the UI. `/api/v1/rfremote/listen`,
`/api/v1/rfremote/list`. **Guardrail:** PIN required; code/PIN problems reported.

## 12. Integrations & monitoring *(observed: `integrations`)*
**Entry:** System ▸ Integrations ("Monitoring is off; turn it on in System ▸
Integrations"). **Steps:** add Discord/Telegram/ntfy/Gotify/generic-webhook/MQTT,
filter by callsign/talkgroup, test. Auth per provider (doc 10). Optional Grafana
monitoring token.

## 13. Location, map & APRS/GPS *(observed)*
**Entry:** station/location settings. **Steps:** set location (GeoIP via
`/v1/lookup/geoip`), opt in to the public map (lat/long only then), set APRS
symbol + APRS-IS passcode, enable GPS (USB receiver via gpsd).
**Guardrail:** APRS-IS passcode must match the callsign or nothing is forwarded.

## 14. Support ticket *(observed: `support`)*
System support view: summary of board/modem/frequencies is attached, answers to
common checks shown (`/api/v1/support/summary|answers|tickets|ask`).
**Guardrail:** "only an installed WPSD can send support messages".

## 15. Recovery & device reset *(observed: `netsetup`/`auth`)*
- **Lost Wi-Fi:** the device raises a **recovery network** (WPA2, the owner's
  recovery passphrase); join it and open `http://<ip>/`, sign in with the owner
  password, fix networking.
- **Device reset (destructive):** releases ownership — removes owner password &
  logins, turns off WPSD Live sharing, clears the terms agreement. **Confirm by
  typing** the device name or station callsign ("type the device's name or the
  station callsign to erase everything").

## 16. Themes *(observed: `themes`)*
Pick/clone a theme ("a built-in theme can't be changed or deleted; make a copy").
The editor warns on low contrast ("colors are too faint to read (less than
4.5:1)") — an accessibility guardrail.

## 17. Set up a Crossing (cross-mode) *(observed: `ambe`/`xmode`)*
**Entry:** Radio ▸ Crossings. **Steps:** (if the pairing needs transcoding) plug in
an **AMBE stick** → the dashboard detects it (`handleAMBEStick`/`…Rescan`/`…Test`;
"no AMBE chip answers" if absent) → on the grid, map a source mode to a target
mode's network with talkgroup ranges / DG-IDs → apply. **Backend:** `applyCrossMode`
→ `configstore` writes the cross-mode config and (re)starts `mmdvm-crossmode.service`;
the `ambe` vocoder server bridges the audio. **Guardrail:** transcoding crossings
refuse to run without a working AMBE stick; your own modes keep working. (doc 16 §1)

## 18. Turn on Owner Alerts *(observed: `alerts`)*
**Entry:** **account.wpsd.radio** ▸ Alerts (not the device; also surfaced under
System ▸ Integrations ▸ Monitoring). **Steps:** pick which alert **kinds** (service
failed, link down, modem silent), set **quiet hours** and where they go (email /
phone-web push / Discord / Slack), optionally a heartbeat ("alive"). **Backend:**
the device's `alerts.Watcher` reports faults via the **signed `direct` client** to
WPSD servers (`/v1/alerts/{alive,events,inventory,stopping}`); **WPSD servers**
deliver the messages, so you're alerted even if the device goes offline. **Guardrail:**
everything off until turned on. (doc 16 §3)

## 19. Restrict who can use it — Access Control *(observed: `cleanAllowList`/`SelfOnly`)*
**Entry:** Radio ▸ Access Control (Advanced; search finds it in Basic). **Steps:**
choose **Private use** (only your IDs — MMDVM `SelfOnly`), optionally **also let in**
extra IDs/callsigns (an allow-list, normalised by `cleanAllowList`), or add **devices
for other people**. **Backend:** `configstore` writes `SelfOnly=1` under each
enabled mode's `MMDVM-Host.ini` section; the allow-list goes to
`dstargateway.ini [Access Control] WhiteList` for D-Star and is enforced in
software (`channelAllowed`) for the other modes; blocks use D-Star/DAPNET
`BlackList`. Applied on the next service (re)start. (doc 16 §4)

## Cross-references
`13 - Frontend Features & Design`, `12 - Backend Design & Architecture`,
`04 - API Surface`/`endpoints.md`, `10 - External API Calls & Data Egress`,
`07 - Security & Auth Observations`.


---
> **Correction (doc 23 / FE-1):** The dashboard SPA is **Svelte 5 + Vite**, *not*
> React/Redux. (Verified: 4,953 `svelte-*` scoped classes + Vite markers, 0 Redux
> in the inflated bundle. The React/Redux in the image is only the bundled
> **Swagger-UI** API-doc viewer.) State = Svelte signals + singleton stores; live
> data = SSE `GET /api/v1/mqtt/stream` (16 named events) + owner-only WebSockets
> `/api/v1/console` and `/api/v1/talk/call`; PWA manifest but **no service worker**.
> Treat any "React/Redux" statements below as superseded.
