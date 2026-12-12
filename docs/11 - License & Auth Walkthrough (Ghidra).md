# 11 — License & Auth Walkthrough (Ghidra, decompiled)

A guided tour of two subsystems in `wpsd`, built to be worked **both ways**: open
`wpsd` in the Ghidra **GUI** on the laptop (see `retool/laptop-ghidra-setup.md`)
and follow along; the **headless** decompiled C for each function is in
`hermes-work/re-out/decomp/` (file names below). `wpsd` is a non-PIE ELF, so the
GoReSym addresses here match Ghidra's addresses directly — `Navigation ▸ Go To…`
(`G`) an address to land on the same function in the GUI.

## How to read Go pseudocode (orientation)
Go decompiles noisily: a stack-machine prologue (`register0x…`, `undefined8`
params), goroutine/`defer` wrappers (`.func1`, `deferwrap`, `gowrap`), and
interface calls that show as indirect `(*code)()`. **The signal is in:** function
names (GoReSym/`.gopclntab`), the **call graph** (xrefs), inlined short string
literals (e.g. `"application/json"`, `"POST"`), referenced rodata error strings
(doc 06/07), and the struct/type layouts (doc 09/10). Don't try to read Go
pseudocode line-by-line like C — map the calls and strings.

Ghidra loop: `Window ▸ Defined Strings` → right-click a string → *References* →
jump to the function → `Decompile` pane → rename as you learn → follow
`References ▸ Show References to` (xrefs) to walk the chain.

---

## Part A — Dashboard authentication

**Flow:** login request → verify password → issue session cookie / API token;
every subsequent request passes through a gate; roles = owner vs invited.

| Function | Addr | File (`re-out/decomp/`) | Role |
|---|---|---|---|
| `auth.(*Service).Login` | `0x664500` | `0x664500__auth_Service_Login.c` | entry: look up person, check password, start session |
| `auth.(*Service).CheckPassword` | `0x667af0` | `0x667af0__auth_Service_CheckPassword.c` | **Argon2id** verify (`$argon2id$v=19$…`), lockout |
| `auth.(*Service).NewSession` | `0x669300` | `0x669300__auth_Service_NewSession.c` | create session (cookie), store |
| `auth.(*Service).NewToken` | `0x678020` | `0x678020__auth_Service_NewToken.c` | mint `wpsd_…` API token → `api_tokens` table; full vs read-only |
| `auth.(*Service).Gate` | `0x66b8d0` | `0x66b8d0__auth_Service_Gate.c` | **middleware**: require a valid session/token on protected routes |
| `auth.(*Service).Authorized` | `0x664450` | `0x664450__auth_Service_Authorized.c` | role/permission check |

**What to confirm in the decompile (observed evidence):**
- `CheckPassword` calls the Argon2 routines (the `$argon2id$v=19$m=…,t=…,p=…` format string is in rodata) and returns an `auth.(*LockedError)` after repeated failures → **Argon2id + lockout**.
- `NewToken` builds a `wpsd_`-prefixed token, writes a row to `api_tokens`, and records an `access` level (`full` vs read-only) — the Bearer tokens from doc 07.
- `Gate` is the chokepoint: trace its xrefs (`Show References to`) to see which routes are wrapped. `/debug/pprof` being inside or outside this gate is the open security question from doc 07 — this is the function to read to answer it.
- Owner vs invited: rodata `only someone the owner invited can do this`, `cannot read the owner record … stays adopted and locked until it is reset` (ties auth to device adoption).

**GUI steps:** `G` → `0x667af0` (CheckPassword); in the Decompiler, note the call into the Argon2 block; `Show References to` CheckPassword → you arrive at `Login`; from `Login` follow to `NewSession`/`NewToken`. Then `G` → `0x66b8d0` (Gate) and list its xrefs to map the protected surface.

---

## Part B — License check & phone-home

**Flow:** dashboard/boot triggers a license check → device signs a request to
`license.wpsd.radio` → response entitlement is signature-verified against the
embedded trust key → state persisted → features gated.

| Function | Addr | File | Role |
|---|---|---|---|
| `api.(*Server).handleLicenseCheck` | `0xb8d4b0` | `0xb8d4b0__api_Server_handleLicenseCheck.c` | HTTP handler: trigger a check / return state |
| `api.(*Server).handleLicenseCheckout` | `0xb8ef20` | `…handleLicenseCheckout.c` | start purchase/claim via `account.wpsd.radio` |
| `release.ParseEntitlement` | `0x3b6910` | `0x3b6910__release_ParseEntitlement.c` | parse a signed entitlement statement |
| `release.(*Verifier).Entitlement` | `0x3b80f0` | `…Verifier_Entitlement.c` | **verify** entitlement signature + device/seq/expiry |
| `release.(*Verifier).EntitlementKey` | `0x3b6dc0` | `…Verifier_EntitlementKey.c` | select/verify the signing key |
| `release.(*Verifier).Revocation` / `Ended` | `0x3b7550` / `0x3b75e0` | `…` | check revocation list / end-of-life |
| `api.(*Server).licenseChanged` | `0xb8b610` | `0xb8b610__api_Server_licenseChanged.c` | react to a new state (persist, restart services) |
| `api.(*Server).licenseDisabled` | `0xb8d1e0` | `…licenseDisabled.c` | the "disabled" gate (locks the device) |
| `api.(*Server).branchLicense` | `0xc0fab0` | `…branchLicense.c` | gate beta/branch access |

**What to confirm in the decompile (observed evidence):**
- The outbound request is signed, not bearer: the `direct` client's signer
  (`direct.(*Client).Sign` `0x718370`, `SignedRaw` `0x7182a0`) produces the
  `X-WPSD-Signature`; headers `X-WPSD-Key`/`-Nonce`/`-Time`/`-License` are set in
  `direct.(*Client).sendLimit` `0x718c40` (doc 10).
- `Verifier.Entitlement` is where the Ed25519/RSA-PSS + X.509/CRL checks live
  (rodata: `signed by a revoked license key`, `the entitlement is for another
  device`, `%s: its time %s is outside its certificate`). Read its callees to see
  the crypto path; the **trust public key is an embedded `release.PublicKey`
  constant** (doc 06 open item: dump its bytes via the data the function loads).
- `ParseEntitlement` → handles the `enums:"licensed,trial,pending,none"` state and
  the `trial_from`/`trial_ended` fields (doc 06).
- `licenseChanged` (small, 89 lines) persists the new state and kicks dependent
  services; `licenseDisabled` is the hard gate — rodata `this device is disabled
  by its license; only the notice, support and network setup are available`.

**GUI steps:** `G` → `0xb8d4b0` (handleLicenseCheck); follow calls to
`ParseEntitlement` (`0x3b6910`) and `Verifier.Entitlement` (`0x3b80f0`). In
`Verifier.Entitlement`, open the Decompiler and look at the callees doing the
signature math; use `Show References to` on the embedded key data to see every
check that trusts it (the single-chokepoint-vs-distributed lesson from doc 08 §1,
now on real code). Then `G` → `0xb8d1e0` (licenseDisabled) to see what a failed
license actually blocks.

---

## Why both ways
This is the intended learning setup: you drive the **Ghidra GUI** interactively
(graph view, decompiler, xref navigation) while the **headless** `.c` files give
the same functions as text for diffing/searching and for the agent to reason over.
Same binary, same addresses, two lenses.

## Cross-references
- Licensing mechanism & tamper-resistance: `06 - Licensing & Phone-Home`.
- Auth/security posture & concerns: `07 - Security & Auth Observations`.
- Function→address index: `09 - License & Auth Function Index`.
- External calls / data egress: `10 - External API Calls & Data Egress`.
- RE method & tradeoffs: `08 - Case Study`.
- Decompiled sources: `hermes-work/re-out/decomp/*.c` (+ `_index.tsv`); reusable
  Ghidra project `re-out/wpsd-ghidra-proj.tar.gz`.
