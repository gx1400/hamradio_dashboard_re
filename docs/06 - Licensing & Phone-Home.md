# 06 — Licensing, Entitlement & Phone-Home

Derek's priority question. Decompiler-free static analysis (Go symbol table +
rodata strings + on-disk layout + systemd units). No binary was executed.
Confidence: **observed** = literal string/symbol/unit in the artifact;
**inferred** = reasoned from those; **open** = needs disassembly/runtime.

## TL;DR
- **WPSD Palisade itself is licensed.** The OS runs under a signed **entitlement**
  bound to a per-device key, in one of four states `licensed | trial | pending | none`.
  Without a valid entitlement or an active free period, the string is explicit:
  *"this device's license doesn't let it run WPSD Palisade"* and *"this device has been disabled"*. **Observed.**
- **It phones home hourly.** The entitlement is short-lived and *"renews within the hour"* against `license.wpsd.radio` / `account.wpsd.radio`; state is cached in SQLite with a `checked_at` timestamp. **Observed + inferred.**
- **Verification is cryptographic, offline-capable.** Entitlements, the release/layer index, and host-file indexes are **signature-verified** (Ed25519 + RSA-PSS, X.509 certs with a validity window, OpenBSD **signify**-style files) against **embedded trust keys**, with a **revocation** list for both "license keys" and "release keys". **Observed.**
- **Device identity = an Ed25519 "wpsd.direct key"** the device generates and stores; the entitlement is issued *to that key*. Mismatch → *"issued for another device key"*. **Observed.**

## What is gated
| Feature | Evidence | Confidence |
|---|---|---|
| **Running WPSD Palisade at all** | `this device's license doesn't let it run WPSD Palisade`; `release.Entitlement`; license state enum `licensed,trial,pending,none`; `wpsd-os-trial.service`; `helper.OSTrial`, `helper.LayerTrial` | observed (gating), inferred (scope = whole OS) |
| **Free period / trial** | `## Free period`, `free period ends`, `Your license, or the free period, lets…`, `TrialFrom/TrialEnded/TrialNew`, `recordTrial`, `trialWindow` | observed |
| **Custom Settings** | `custom_settings` table column `state TEXT NOT NULL DEFAULT 'trial'`; `customTrial`; `/api/v1/custom-settings` | observed (trial-gated) |
| **wpsd.direct remote-access suite** | hosts `api/find/plan/proxy/backup/ssh/zip/reflect.wpsd.direct`; `startDirect`, `directName`, `direct/key`, `direct/tls-cert` | observed (exists), inferred (account/license-gated) |
| **WPSD Live** | `live.wpsd.radio`, `WPSD Live knows this device by another key` | observed |
| **Monitoring integration token** | `handleIntegrationsMonitoringToken`; Grafana/Prometheus strings | observed (exists), inferred (gated) |
| **Beta/branch access** | `branchLicense` | inferred |

The embedded license terms text (served by `licenseTerms` / `/api/v1/license/terms`)
explicitly forbids removing, disabling or bypassing the license check and the
signatures, and references *"copyright and as trade secrets."* **Observed.**

## How the license is stored
On-disk, under the persistent data partition (`/data/wpsd`, whose layer is
mounted at `/opt/wpsd/etc` by `wpsd-helper layer-mount`). **Observed** paths/strings:

- **SQLite config DB** — the authoritative store. Relevant tables (from SQL in the binary):
  - **`secrets`** `(network, scope, data, state, detail, checked_at)` — caches
    entitlement/license state and integration tokens. `state` ∈ licensed/trial/pending/none;
    `checked_at` = last phone-home. Query: `SELECT data, state, detail, checked_at FROM secrets WHERE network = ? AND scope = ?`.
  - **`api_tokens`** — the dashboard Bearer tokens (`wpsd_…`), created by `auth.Service.NewToken`.
  - plus `config_values`, `profile_values`, `profiles`, `custom_settings`, `custom_hosts`, `callsign_lookups`, `call_stats`, `snapshots`.
- **Device key & cert:** `direct/key` (the Ed25519 **device key** — *"the saved key is not an Ed25519 key"*), `direct/tls-cert` (its issued TLS cert).
- **Trial/OS state:** `/var/lib/wpsd-helper/os-trial.json` (gates `wpsd-os-trial.service`), `state.json`, `ended.json`.
- **Revocation & signatures:** `revocation.json`, `*.sig` (e.g. `ssh.console.key.index.json.sig`), `/hostfile-checksums.sig`.
- **Embedded trust anchors:** the **release/license public keys are compiled into the `wpsd` binary** (Go `release.PublicKey` constants); exact bytes need disassembly to dump. **Observed** (type present) / **open** (byte values).

## How it is secured / verified
Data types and crypto routines present (**observed** symbols/strings):
- `release.Entitlement`, `release.Revocation`, `release.PublicKey`, `release.State`; JSON tags `entitlement`, `revocation`, `revoked`, `revoked_keys`, `trial_from`, `trial_ended`.
- Verification function shapes (Go type strings in the binary):
  - `func([]uint8, []uint8, release.PublicKey, string, *release.State) (*release.Entitlement, error)` — verify (data, signature, pubkey) → entitlement.
  - same returning `*release.Revocation` — verify a revocation list.
  - `func(io.Reader, interface{}, []pkix.RevokedCertificate, time.Time, time.Time) ([]uint8, error)` — sign/build with validity window + CRL.
- Primitives: **Ed25519** and **RSA-PSS** (`Ed25519`, `-RSAPS`); **X.509 + CRL** (`crypto/x509.(*Certificate).CheckSignatureFrom`, `CheckCRLSignature`, `pkix.(*CertificateList).HasExpired`, `pkix.RevokedCertificate`); OpenBSD **signify** format (`not a signify file: %d bytes, want %d`).
- Enforcement error strings: `signed by a revoked license key`, `signed by a revoked release key`, `the index's signature names no release key`, `%w: %q isn't an entitlement key`, `the entitlement is for another device`, `%s: bad device, seq or issued`, `entitlement: bad seq, issued or expires`, `this device's license was issued for another device key (it renews within the hour)`, `%s: its time %s is outside its certificate`.

**Model (inferred, strong):** each entitlement is a signed object containing
`{device-key, seq, issued, expires}`, signed by a WPSD **license key**, which in
turn chains to an embedded trusted **release key**; both key classes can be
revoked via a signed revocation list. The device verifies offline against the
embedded trust anchors and the local cert's validity window, so brief network
loss is tolerated — but the short `expires` forces an hourly re-check.

## Phone-home: how and where
**Observed** hosts/paths the device contacts:
- **`license.wpsd.radio`** and **`account.wpsd.radio`** — licensing/account. Client paths seen: `/v1/checkout`, `entitlement/other_device`, `account.wpsd.radio/use?…`. Handlers: `handleLicenseCheck`, `handleLicenseCheckout`, `handleLicenseClaim`, `handleLicenseExtend`, `handleLicensePortalLink`, `handleLicenseStore`.
- **`*.wpsd.direct`** (`api`, `find`, `plan`, `proxy`, `backup`, `ssh`, `zip`, `reflect`) — the remote-access/identity service; device registers its `wpsd.direct key` and obtains a TLS cert (`certificate order refused (HTTP %d)`, `a test (staging) certificate` → an ACME-style issuance flow). **Observed + inferred.**
- **`live.wpsd.radio`** — WPSD Live presence (also does a clock-skew check: *"this device's clock is more than 5 minutes off"*).
- **`updates.wpsd.radio` / `wp-updates.wpsd.radio` / `wp-updates.ham-tak.org`** — OS/layer updates and host files, all signature-checked; server can throttle (*"asked this device to wait before downloading again"*).
- **`wp-license.ham-tak.org`** — legacy license host (WPSD descends from a Pi-Star lineage; `ham-tak.org` is the author's domain).

**Cadence / trigger (inferred):** entitlement renewal is hourly (the "renews within
the hour" string + the `checked_at` column); additional checks on boot
(`wpsd-os-trial.service` after `wpsd.service`) and on demand from the License UI
(*"check the network, System > License"*). Exact timer/goroutine interval →
**open** (needs disassembly of `licenseChanged`/`startLicense`).

## Notable discoveries
- **The OS is DRM-gated, not just add-ons.** A Palisade device that fails the
  entitlement check is told it may not run and "has been disabled" — stronger
  than typical hotspot firmware. Trial via `OSTrial`/`LayerTrial` + free period.
- **`wpsd-os-trial.service` runs `wpsd-helper os-trial`**: after a new OS is
  installed it is trialed, then **kept or rolled back** (ties to the A/B rootfs +
  `/data/wpsd/layers`). So licensing and the update/rollback system are linked.
- **The privileged bridge is `/run/wpsd/helper.sock`** (unix socket, `root:wpsd`
  mode 0660): the web tier (group `wpsd`) asks the **root** `wpsd-helper` to do
  privileged work — *"services: starting and stopping services through wpsd-helper"*.
  This also answers open Q1/Q2 (see doc 02). `wpsd-helper` subcommands seen:
  `os-trial`, `layer-mount`, and the default socket server.
- **`customTrial` enforcement harness** (`crashLoop`, `fail`, `restartAndWatch`,
  `retryEach`, `run`; sentinels `SVCKILL`/`SVCSTART`/`SVCRSTRT`): a trial feature
  is run and watched as a `services.ServiceDef`, and stopped when the trial ends.
  The `crashLoop` naming suggests it also detects a flapping trial service.
  Mechanism details → **open** (disassembly).
- **Signed everything:** OS layers, host-file indexes, and an SSH console key
  index (`ssh.console.key.index.json.sig`) are all signature-checked — a coherent
  signed-supply-chain design around the same trust keys.

## Open (needs the RE-toolbox container / disassembly)
- Exact byte values of the embedded release/license public keys.
- Exact renewal interval and retry/backoff in `licenseChanged`/`startLicense`.
- Precise `customTrial` enforcement (does it kill the licensed service, revert
  settings, or crash-loop?).
- Full request/response schema of the `/v1/checkout` phone-home call.
- Which exact hardware IDs derive the device key (`sunxi-sid0/nvmem`, `machine-id`,
  `product_uuid`, `boot_id`, `device-tree/compatible` are all read).


## Tamper-resistance — can the phone-home / signature be replaced?

Feasibility analysis (mechanisms **observed** in the binary/units; per-patch
difficulty **inferred**, no disassembly done). Study of the protection design
only — no bypass was built, and the embedded license terms forbid removing or
circumventing these checks (US: TPM-circumvention territory).

- **Phone-home URL — trivially replaceable, but useless alone.** Hosts
  (`license.wpsd.radio`, etc.) are Go string constants in `.rodata`; repointing
  one means overwriting the string and the length immediate the code loads. A
  redirected server still must return a **validly signed** entitlement, so the
  URL swap achieves nothing without beating the signature.
- **Signature — cannot be forged, only defeated.** Entitlements are Ed25519 /
  RSA-PSS signed against a **public key compiled into `wpsd`**; the private key
  isn't in the binary. The two realistic bypass paths: (1) **patch the verifier**
  (`func([]byte,[]byte,release.PublicKey,…) (*release.Entitlement,error)`) to
  always return valid; (2) **replace the embedded trust public key** with one's
  own and self-sign entitlements. Both feasible on the extracted binary; Ghidra
  locates the function/key, patching is done with a hex editor/`objcopy`.
- **Why a durable bypass is hard — it's a signed supply chain, not one check:**
  - large stripped Go arm64 binary (`.symtab` gone; `pclntab` only);
  - **separate signed objects**: entitlement, OS **layer** releases, OTA
    **updates**, **host-file indexes**, **SSH console-key index** — plus a
    **revocation list** for license *and* release keys. All trust anchors and
    checks must fall, not just the license one;
  - **`integrity` + `integrityrepair`** self-check/repair and **signed A/B
    layer-mount** can detect/revert a tampered binary or refuse a modified layer;
  - the next **OTA update** overwrites a patched binary (and may flag/disable the
    device), so the updater — itself a signed, watched service — must also be
    neutralized.

**Conclusion:** URL replacement is trivial; signature forgery is infeasible;
defeating the check is possible but only meaningful if the whole signed-supply-
chain plus the integrity/update machinery is neutralized — otherwise it reverts
or breaks on the next boot/update.


## Phase 1 tooling LIVE (re_toolbox container)

The `re_toolbox` Komodo stack is deployed on Unraid and verified (agent reaches it
over SSH at 127.0.0.1:2224). GoReSym recovered **16,299 functions / 259k types**
from `wpsd` (Go 1.26.1, main `wpsd/cmd/wpsd`), which **confirms the licensing model
with named, addressable functions** — see `09 - License & Auth Function Index`.

Key confirmations (now *observed* functions, not just inferred):
- `release.Verifier` methods: `Entitlement`, `EntitlementKey`, `HostfileKey`,
  `Revocation`, `Ended`, `RevokeOlderKeys`, `Firmware` — the signature-verification
  surface (entitlement + host-file + firmware + revocation), matching doc 06.
- `release.ParseEntitlement`, `release.EntitlementGen`, `release.checkTerms`,
  `release.Download` — parse/verify/download of signed release objects.
- `licensehdr.Refusal` / `RefusedError` / `WhyIn` — the "why refused" surface.
- `api.(*Server).handleLicenseCheck @ 0xb8d4b0`, `branchLicense @ 0xc0fab0`,
  `customTrials @ 0xb4ea40` — jump targets for the doc-08 §3 Ghidra exercise.

Artifacts on `hermes-work`: `/re-out/wpsd.goresym.json` (full, 142 MB),
`/re-out/wpsd.functions.json` (compact name→address index).
