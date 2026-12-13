# 31 — Security Posture & Findings Summary (capstone)

Consolidated, cross-referenced summary of the WPSD Palisade security/architecture
study (docs 00–30). Every line here is drawn from a doc where it was verified
against the binaries; this page is synthesis, not new evidence. Framing is
**design observation**, not an attack guide — exposures are described with the
access they require. Labels: `observed` / `inferred` / `open`.

## Executive summary
WPSD Palisade is a Go web control-plane (`wpsd`) + a root helper (`wpsd-helper`)
+ a native C transcoder (`wpsd-vocoder`) on a Raspberry Pi A/B-slot OS. The
security design is **default-deny and owner-centric**: 318 of 399 API operations
are owner-only, adoption is a master gate, writes carry same-origin CSRF, update
images are signify-signed and verified before a slot is written, and the backup
is Argon2id+ChaCha20-Poly1305. The notable weak points are **local/LAN-scoped,
not remote-internet**: an unauthenticated diagnostics surface reachable on the
LAN, and a confused-deputy path where compromising the unprivileged dashboard
yields root through the helper. There is **no telemetry/analytics egress**, no
software AMBE codec (patent avoidance is enforced in the vocoder build), and the
account-action audit trail never leaves the device.

> A dedicated **dependency-CVE + design-weakness** assessment (live OSV lookup,
> reachability-filtered) is in **doc 33 — Vulnerability & CVE Analysis**.

## Findings matrix
| # | Finding | Exposure / access needed | Design read | Doc |
|---|---|---|---|---|
| 1 | `/debug/pprof/*` and class-0 API paths served **unauthenticated**; dashboard binds **all interfaces** (`:`+port) | **LAN** — any host that can reach the dashboard port | Weakest point; pprof exposes runtime/memory profiles with no auth | 19, 26 |
| 2 | **Confused-deputy to root**: the unprivileged (`wpsd:wpsd`) dashboard passes the helper's single per-connection group gate; ~50 privileged Ops behind it | **Local** — dashboard compromise OR membership in group `wpsd` | Trust boundary is per-connection, not per-Op; blast radius = full root | 19, 23, 29 |
| 3 | Helper exec is **argv-only** (`CommandContext`, no `/bin/sh`) | — | Shell injection structurally impossible; signify gate on `os.install`/`layer.install` | 29 |
| 4 | Secrets at rest = **segregation + file perms, not encryption**: `secrets` table cleartext, device Ed25519 key is unencrypted PEM, API tokens sha256-hashed | **Local root / disk image** | Pragmatic; confidentiality relies on the OS, not crypto-at-rest | 19 |
| 5 | **Authorization**: `classify` = 5 tiers; 10 public / 35 authed-read / 25 operator-or-owner / 11 priv-operator / **318 owner-only**; adoption master gate; same-origin CSRF on writes | — | Strong default-deny; most surface is owner-only | 26 |
| 6 | **Supply chain**: 2-level signify Ed25519 chain (root `76eb7023cb9fa420` → release `8fa60a525761be74`); verify **before** inactive-slot write; apt upgrades ride Debian GPG | Remote update path is signed end-to-end | Solid; a forged image is rejected. `open`: no auto failed-boot rollback found | 27 |
| 7 | **Backup**: Argon2id + ChaCha20-Poly1305 AEAD; curated JSON export (settings/profiles/security/secrets/device/modem) — **not** a `device_state` dump | Owner-initiated, passphrase-encrypted | Strong KDF; audit trail (`peoplelog`) stays on-device | 22, 28 |
| 8 | **natcheck default-ON**: auto-opens inbound UPnP IGD + NAT-PMP, but only for D-Star UDP ports | **LAN→router**; own traffic LAN-only | No blanket "open all"; effectively gated by D-Star routing. `open`: exact predicate | 21, 28 |
| 9 | **MQTT** embedded broker allow-all but binds **loopback** `127.0.0.1`; external publisher is opt-in HA discovery | On-box IPC only | Not a LAN exposure | 21 |
| 10 | **Weak-password list** = public Burnett "Top 500" corpus, **uncredited**, first-party in `auth/weak.go`; used for owner password-strength checks, matched word never shown | — | Factually uncredited; corpus is low-copyright, not a clear violation | 20, 28 |

## Privacy & phone-home posture (doc 06, 10, 22)
- **No telemetry/analytics.** All egress is to first-party `*.wpsd.direct` / `*.wpsd.radio` / `*.ham-tak.org` or **opt-in, user-configured** integrations (BrandMeister, TGIF, Telegram, HA…). `observed`.
- **LAN peer discovery (mDNS) stays in RAM** — neighbor data never egresses; find-my-device sends only the device's **own** IPs. `observed`.
- **GeoIP** is inferred server-side from source IP (nil body); the ID-lookup path does send callsign/DMR-ID. `observed`.
- **Audit trail** (`peoplelog`, account/device-admin actions) is per-day JSON in `device_state` SQLite (2000 cap), **not tamper-evident**, read owner/operator-tier; it is **not** carried off-device by backup or diagnostics. `observed`.
- **No embedded agent/prompt-injection instructions** anywhere in binary, guide, i18n, OpenAPI, or unicode (doc 18). `observed`.

## Licensing & update model (doc 06, 11, 27)
- Entitlement/license is a signed token checked against `license.wpsd.radio` / `account.wpsd.radio`; private key stays local, only a CSR egresses for TLS (`api.wpsd.direct/v1/cert`). `observed`.
- OS updates: signify-signed images to the inactive A/B slot; package updates: Debian apt + repo GPG. `observed`.
- **This study documents how these protections work; it does not and will not provide a bypass.**

## Codec / patent posture (doc 03, 30)
- `wpsd-vocoder` implements **IMBE** and **Codec2 3200** in software; **AMBE/AMBE+2 are never in software** — coded only on an external DVSI AMBE-3000 stick. The build physically strips mbelib-neo's AMBE source (`make deps`), so the DVSI patent is avoided by construction. GPL-2.0, source shipped on-device. `observed`. `open`: IMBE patent posture (source silent).

## What is explicitly NOT a problem
- No background telemetry or usage analytics. (doc 10)
- No software AMBE codec shipped (patent-clean). (doc 30)
- Account audit trail does not leave the device. (doc 22, 28)
- MQTT broker is loopback-only. (doc 21)
- Forged OS images are rejected by the signify chain. (doc 27)

## Residual open items
Tracked in **doc 17 (Phase 3/4 residuals)** — all lower-priority targeted
decompiles: class-3 capability-flag name, `/api/setup/*` captive-portal surface,
exact natcheck predicate, backup write-time Argon2id cost params, auto-rollback
confirmation, helper `wifi.join`/`wifi.save` internals (DECOMP_FAIL), vocoder
IMBE patent posture.

## Reading order for a newcomer
Start **00** (overview) → **25** (tech stack) → **02/12** (architecture) →
**26** (authz matrix) → **29** (helper privilege) → **27** (supply chain) →
**10** (egress/privacy) → this page for the consolidated verdict.
