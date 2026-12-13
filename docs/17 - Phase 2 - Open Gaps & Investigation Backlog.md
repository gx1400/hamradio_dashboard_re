# 17 — Phase 2: Open Gaps & Investigation Backlog

Work items for the remaining frontend/backend gaps (from the review in doc 15/16
+ the route/interface audit). Each is sized for one investigator and must land as
documentation **in the house format** (observed / inferred / open, confidence
noted, no decompiled-code dumps — names/addresses/types/strings/short snippets
only; cross-ref sibling docs). Status: ☐ open · ◐ in progress · ☑ done.

## Interface-disclosure audit (completed — see "Findings" below)
Device routes vs the carved Swagger (334 paths): the spec is comprehensive
(admin/power, admin/reset, secrets, direct/cert, watchdog, voice, mqtt all
documented). **Not in Swagger:** `/debug/pprof/*` (Go profiling; dedicated
`registerPprof`), and minor helpers `/mqtt/weak`, `/rollcall/overlaps`.
Non-API interfaces not user-disclosed: the `wpsd-helper` privileged IPC and dbus
(internal). CLI/SSH/RF-remote are disclosed in the guide (CLI has `73`/`qrm`).

## Backend work items
| ID | Gap | Scope / key targets (already decompiled) | Lands in |
|----|-----|------------------------------------------|----------|
| **BE-1** | **pprof + secrets-at-rest** | Is `/debug/pprof` behind `auth.Gate`? (`api.registerRoutes`, `registerPprof`, `auth.Gate`). How are the device Ed25519 key + API tokens stored (AEAD/KDF — what key unlocks them)? (`configstore.Open`, `devstate`, `secrets` table) | doc 07 + new §|
| **BE-2** | **Privileged `wpsd-helper` IPC** | Root-helper interface + authz boundary: what ops it exposes, how the web server calls it, trust model (`helper.NewClient`/`call`/`OSInstall`/`LayerInstall`/`InstallUpdates`/`ResetRequest`; `/var/lib/wpsd-helper/`) | doc 12 + 07 |
| **BE-3** | **Signed supply chain** | `integrity.Monitor` (`Run`/`CheckNow`/`SendReport`/`HashFindings` — what it hashes, when, and that it **reports findings to WPSD**); license trust root (`release.RootKey`/`ParsePublicKey`/`ParseSignature`/`EntitlementGen`); `channelAllowed` logic | doc 06 + 16 |
| **BE-4** | **TLS cert / ACME** | `direct` cert flow (`loadCert`/`installCert`/`handleCert`/`orderCert`/`pollCert`, `tlscert`): real ACME vs WPSD-internal CA, which host, challenge type | doc 10 |
| **BE-5** | **MQTT** | Embedded `broker` (mochi hooks: OnConnect/OnPublish/ACL) + `mqtt` client + Home Assistant discovery/entities | doc 16 + 10 |
| **BE-6** | **Network / NAT** | `netsetup` Wi-Fi/recovery state machine; `natcheck` (`Run`/`add`/`save` — does it UPnP-map ports? any egress?) | doc 12/16 |
| **BE-7** | **Discovery egress + GeoIP** | Definitive pass: does any mDNS neighbor data leave? (`discovery.Publish`/`avahiBrowser`, `direct.report`). GeoIP provider for `/v1/lookup/geoip` (WPSD vs 3rd-party) | doc 10 |
| **BE-8** | **Audio / announcements** | `vocoder` codec (software AMBE? which), `voicetap`/`voiceclips`/`voicebars`/`answer` | doc 03 + 16 |
| **BE-9** | **Screens** | `wpsdscreen`/`nextion`/`fbscreen`/`display` rendering + i2c/uart transport | doc 16 |
| **BE-10** | **Supervision + audit** | `watchdog`/`procmon`/`pull` service supervision; `peoplelog` "who did what" audit trail | doc 12/16 |

## Frontend work items
| ID | Gap | Scope | Lands in |
|----|-----|-------|----------|
| **FE-1** | **SPA bundle** | Beautify the embedded React/Redux JS (`embedded/dist/assets/*.js`); recover the client **route table**, Redux **store shape**, client-side **validation**, the **WebSocket live-data protocol**, and the **PWA/service worker** | doc 13/14 + new |

## Method notes for investigators
- Work from the static artifacts (no Ghidra container — host RAM can't run it in
  parallel): `re-out/wpsd.functions.json` (names→addr), `re-out/wpsd.goresym.json`
  (types), `re-out/decomp/*.c` + `_index.tsv` (196 functions already decompiled),
  `strings` on `extracted/wpsd`, the guide (`guide_out/…`), and the config INIs
  (`cfg_out/wpsd/etc/config`). Full brief: `wpsd_agents/BRIEF.md`.
- If a needed function isn't in `decomp/`, **list it** in the result; it will be
  decompiled centrally (serialized).

## Findings (filled in as items complete)
**Wave 1 complete (BE-1, BE-2, BE-3) → doc 19.** Headlines: `/debug/pprof`
served **unauthenticated**; secrets/key/tokens at rest = segregation + fs-perms
(key unencrypted OpenSSH PEM, tokens hashed), not table encryption; `wpsd-helper`
is a confused-deputy root surface (unix socket, peer-cred uid gate only); trust
root = embedded Ed25519 (signify/minisign, rotatable KeyNum); `integrity` monitor
hashes shipped files and **reports to `api.wpsd.direct/v1/integrity`**.

**New follow-up — BE-2b:** decompile the separate `/opt/wpsd/bin/wpsd-helper`
**server** binary to confirm its peer-cred check + per-op arg validation (the one
inferred piece of BE-2).

**Wave 2 complete (BE-4, BE-5, BE-6) → doc 21.** Headlines: TLS cert is a
**CSR-broker** to `api.wpsd.direct/v1/cert` (no on-device ACME; key stays local);
the embedded MQTT broker is **unauthenticated but loopback-only** (on-box IPC bus,
not LAN-exposed) while the external HA publisher is opt-in; `netsetup` runs the
recovery-AP/portal state machine and **`natcheck` actively opens inbound router
port-forwards** (UPnP IGD + NAT-PMP) for D-Star — LAN-only traffic, but it creates
inbound exposure.

**Wave 3 complete (BE-7, BE-8, BE-10) → doc 22.** Headlines: no mDNS/neighbor
data egresses (report/register carry only the device's own addresses); GeoIP is
first-party (`/v1/lookup/geoip`, nil body); AMBE voice needs the hardware stick
while M17/P25 vocode in software; voice announcements use binary-embedded clips;
WPSD-Live audio is the one opt-in audio egress; `watchdog` is a circuit-breaker
supervisor acting through `wpsd-helper`; `peoplelog` is a **non-tamper-evident**
JSON audit trail in the `device_state` table.

**Wave 4 complete (BE-9, FE-1, BE-2b) → doc 23.** Headlines: screens render
locally only (no egress); the dashboard SPA is **Svelte 5 + Vite, not React/Redux**
(corrects docs 13/14); live data = SSE `/api/v1/mqtt/stream` + owner WebSockets;
and the `wpsd-helper` trust boundary is confirmed as `SO_PEERCRED` + a uid==root-or-
group gate with **no per-Op authz** (confused-deputy to root).

**ALL BACKLOG ITEMS (BE-1…BE-10, FE-1) COMPLETE.** Remaining work is only the small
per-item "open" points noted inline in docs 19/21/22/23, each needing a targeted
central decompile.


---
## Phase 3 residuals (post-backlog targeted opens)
After BE-1..BE-10 + FE-1, these per-item opens remain. Status: ☑ closed · ◐ advanced · ☐ open.

**Security-relevant**
- ☑ **pprof exposure scope** — `Start` binds all interfaces (`":"+port`); unauth pprof is LAN-reachable (docs 07/19).
- ☑ **helper trust boundary** — socket `root:wpsd 0660`, group literal `wpsd`, dashboard = `wpsd:wpsd`; confused-deputy to root confirmed; hardening noted (doc 23/19).
- ☑ **backup → device_state? NO (resolved).** `backup.Write` exports curated JSON (settings/profiles/security/secrets/device/custom-*/modem + `backup.bin` + manifest), **not** a `wpsd-data.db` dump → `device_state`/`peoplelog` audit trail is **not** in the backup. Residual: contents of `backup.bin`.
- ☑ **peoplelog read gate (resolved).** `handleLog` has no per-handler capability check (its `denyWhy` calls are the 400-error writer); the read rides the global `auth.Gate`/`classify` on `/api/v1/people/*` = authenticated owner/account tier. Residual: owner-vs-full-operator line (classify path class, not byte-pinned).
- ☐ **license/entitlement token byte format** (`release.RootKey` + entitlement struct; format only).

**Feature/behaviour**
- ☐ `natcheck` default-on vs gated by D-Star; TLS `certDue` renewal window + self-signed fallback path; MQTT HA topic/payload map; `broker.New` bind arg (loopback inferred).
- ☐ Screens: OLED chip family (SSD1306/SH1106), CAST UDP bind/port, Go vs legacy C MMDVM-Display render path.
- ☐ Weak-password list exact entry count + variant rules (`handlePasswordCheck`).
- ☐ Recovery passphrase / Wi-Fi PSK storage; `netsetup` phase guards.

**Frontend (FE-1 residuals)**
- ☐ Exact SSE payload field schemas; `manifest.webmanifest` runtime values.

**Not yet analysed**
- ☐ `wpsd-vocoder` native binary (UDP 3334 wire format); A/B update + overlay-layer internals; the 2nd apidoc JSON schema.

**Housekeeping**
- ☐ Expand rootfs `/opt/wpsd/share/licenses/WPSD-Palisade/` (third-party licence audit + doc-20 attribution scope-note).

_Phase-3 decompile pass completed (focused `targets.txt`): #1/#2/#3/#4 closed. Remaining ☐ items are feature/frontend/not-yet-analysed residuals above._


---
## Phase 4 (parallel deep-dives — docs 26–30, all claims verified against the binaries)
- ☑ **API authorization matrix** → doc 26. classify = 5 tiers; 399 ops = 10 public / 35 authed-read / 25 operator-or-owner / 11 privileged-operator / 318 owner-only. Corrects doc 19 (`/api/v1/auth/` not `/api/v1/live/`).
- ☑ **Supply-chain / update integrity** → doc 27. 2-level signify Ed25519 chain (root `76eb7023cb9fa420` → release `8fa60a525761be74`, keynums verified from shipped key+sig); verify-before-slot-write; apt upgrades on Debian GPG not signify.
- ☑ **OSS license audit + completeness** → doc 28. weak-pw corpus uncredited (closes doc-20 item); natcheck default-ON, opens UPnP/NAT-PMP for D-Star ports; backup KDF = Argon2id + ChaCha20-Poly1305 (verified by strings).
- ☑ **wpsd-helper privileged ops** → doc 29. ~50 Ops, single per-connection group gate (confused-deputy at code level), argv-only exec (no `/bin/sh`), signify gate only on os/layer install.
- ☑ **wpsd-vocoder** → doc 30. No AMBE in software (build strips it); IMBE+Codec2 soft; AMBE/AMBE+2 only on external DVSI stick.

### New open items surfaced (lower priority)
- ☐ class-3 privileged-operator capability flag: exact name/meaning (Who-struct offset 0x188) — inferred 'full operator', not byte-named.
- ☐ `/api/setup/*` captive-portal: starts with /api/ so not class-0 on this mux; believed served by a separate first-boot setup path — unconfirmed.
- ☐ natcheck: exact predicate that makes the D-Star port set non-empty, and whether any setting disables the checker entirely.
- ☐ backup WRITE-time Argon2id cost params (time/memory/lanes) — only the accepted range is observed; defaults come from the writer settings.
- ☐ no automatic failed-boot→old-slot rollback found (no tryboot/boot-counter) — appears manual/re-flash (resolved-negative, worth a second look).
- ☐ helper `wifi.join`/`wifi.save` handler bodies hit DECOMP_FAIL (decompiler timeout) — Op semantics covered, internals not.
- ☐ vocoder: IMBE patent posture — shipped source is silent.
