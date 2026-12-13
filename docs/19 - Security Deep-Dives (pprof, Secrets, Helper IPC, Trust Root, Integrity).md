# 19 — Security Deep-Dives (Phase 2 / wave 1)

Verified results for backlog items BE-1, BE-2, BE-3 (doc 17), produced by parallel
investigators and **re-verified by direct decompilation** before publishing. House
format; no decompiled-code dumps.

## 1. `/debug/pprof` is served UNAUTHENTICATED — finding *(observed, high)*
Go's `net/http/pprof` is compiled in and mounted by `registerPprof` onto the
**single** server mux; `api.(*Server).Start` wraps that mux with
`loggingMiddleware` + `auth.(*Service).Gate` (no separate listener, no loopback
bind). The gate's decision (`auth.(*Service).Gate.func1` @ `0x66b980`) calls
`auth.classify` @ `0x66b1a0`:
- `classify` first checks a **5-byte `/api/` prefix**; **any path not under
  `/api/` returns class 0** (as do explicit public API paths `/api/v1/status`
  and `/api/v1/auth/*`). *(Corrected: the class-0 API prefix string at rodata
  `0xf3d7f1` is `/api/v1/auth/`, NOT `/api/v1/live/` as first written — verified
  by byte-read; `GET /live` is in fact owner-only. See doc 26 for the full
  399-route authorization matrix.)*
- `Gate.func1` line 212: **`classify()==0` → serve the request with no auth**
  (`goto` the serve label). Classes 1–4 are the authed tiers (adoption / session /
  owner); their failures return `401/403` via `FUN_0066c750`.
- `/debug/pprof/*` is **not** under `/api/` ⇒ class 0 ⇒ **served without
  authentication**.

**Impact.** Any client that can reach the dashboard HTTP port (LAN by default)
can pull `/debug/pprof/{heap,goroutine,allocs,cmdline,profile,trace}` —
memory/goroutine dumps (may expose in-memory secrets, tokens, paths) and
CPU/trace profiling (resource-exhaustion DoS). It is also **undocumented** (not in
Swagger or the guide — doc 17). *Corrects BE-1's tentative "gated" reading.*
**Open:** confirm `Start`'s listen interface (all-interfaces vs scoped) and any
front proxy; recommended fix = require owner-auth on `/debug/` or bind pprof to
loopback.

## 2. Secrets at rest — segregation, not encryption *(observed/inferred)*
**`secrets` table** (created by `configstore.Open`): columns
`network, scope, data, state, detail, checked_at`. It stores **outside-network
credentials** (BrandMeister/TGIF/FreeDMR passwords, SystemX 64-hex API key, DAPNET
login, APRS-IS passcode) as **cleartext `TEXT`**. `SetSecret` is a plain `INSERT`
— no seal/KDF/AEAD. Its purpose is **segregation**: kept apart from settings/
metadata so exports/renders can't carry a secret (`withoutSecrets`/
`withoutSecretCustom` redaction). *(observed — DDL + `SetSecret` decompiled)*

**Correction to earlier docs:** the device Ed25519 key and the dashboard API
tokens are **not** rows in `secrets`:
- **Device key** — `direct` package; a file under `/system/keys` in **OpenSSH
  private-key (PEM)** form (`direct.loadKey` / `newKeyLocked`; rodata
  `OPENSSH PRIVATE KEY`, `secrets.json`, `wpsd-device`). No passphrase ⇒
  **unencrypted at rest**. *(observed strings; file-write path inferred)*
- **API tokens** — `auth` package token file (`auth.secretFile`); `auth.tokenKey`
  + a `sha256=` literal ⇒ stored **hashed**, not cleartext; presented by clients
  as `Authorization: Bearer`. *(inferred-strong)*

At-rest protection across all three = **filesystem permissions + segregation/
redaction**, not application-layer encryption. The binary's AEAD/KDF/nacl strings
belong to TLS, the Argon2 login path, and passphrase-encrypted **backups**
(`*.tar.gz.enc`) — not the secrets store. *(observed/inferred)*

## 3. `wpsd-helper` privileged IPC — confused-deputy boundary *(observed/inferred)*
The web server (`wpsd`, unprivileged) is the **client**; a separate **root**
binary `/opt/wpsd/bin/wpsd-helper` is the server.
- **Transport:** `helper.(*Client).call` dials a **unix socket
  `/run/wpsd/helper.sock`**, newline-delimited JSON; envelope
  `Request{ID,Op,Args}` / `Response{ID,OK,Result,Error,file}`. Verbs e.g.
  `os.install`, `layer.install`, `updates.install`. Privileged device/screen
  handles pass back via **SCM_RIGHTS fd-passing** (`file *os.File`,
  `fileFromRights`/`OpenScreen`). *(observed)*
- **Operations (125 funcs):** NetworkManager/Wi-Fi, **systemd `ControlUnit`
  (arbitrary unit + action)**, OS/layer/update/integrity installs, SSH + password
  credentials, **factory `Reset`**, hardware/screen, backup. *(observed)*
- **Authorization:** **no app-layer auth in the protocol** — no token/nonce/
  signature/caller-id field in any `helper.*` type. The root server authenticates
  by **peer credentials** — `SO_PEERCRED` uid gate (`unix.GetsockoptUcred`,
  `Geteuid` in the `wpsd-helper` binary), systemd **socket-activated**
  (`wpsd-helper.socket`). It then runs as root unconditionally. Client-side
  `validSSID`/`Validate` are **not** security controls. *(uid-gate inferred-strong
  from the helper binary's symbols)*
- **Assessment:** a **confused-deputy** surface — compromise of the
  internet-facing `wpsd` server yields **full root** through the helper, bounded
  only by the socket's uid/permissions (no per-op authorization; args validated
  only on the client side). Reasonable split-privilege design for an appliance,
  but the web server's attack surface effectively *is* root.
- **Update (BE-2b, doc 23 §3):** server binary analysed — peer auth = `SO_PEERCRED` (confirmed); authz = `GroupAuthorizer` (uid==0 **or** one Unix group; `uid %d is not root and not in group %q`); **no per-Op authz**; only OS/layer installs have a signature second-gate.
- **Open:** the `wpsd-helper` **server binary full decompile** (separate
  binary). Server-side peer-cred check + arg validation should be confirmed by
  decompiling it → follow-up item **BE-2b**.

## 4. License / update trust root — Ed25519 (signify/minisign) *(observed)*
- `release.RootKey` parses an **embedded** public key (`untrusted comment: WPSD
  Palisade root key`); a separate numbered **host-file key** exists.
- `ParsePublicKey`/`ParseSignature`: base64-decode, strip a **10-byte header
  (2-byte algo id + 8-byte `KeyNum`)**, yielding a **32-byte Ed25519 public key /
  64-byte signature** — the signify/minisign scheme. `KeyNum.String` = 8-byte id
  in hex.
- **Rotation/revocation are first-class:** `RevokeOlderKeys`, `Revocation`
  (`revocation.json`), `Ended` (`ended.json`), and purpose-specific keys
  (`EntitlementKey`, `HostfileKey`). `ParseIndex` validates a signed update index
  (format v1; seq/expires; channel/arch; per-entry sha256/url/size/rollout).
- No private-key or forgery material was extracted — mechanism only. Corroborates
  and extends doc 06.

## 5. `integrity` monitor — verifies shipped files, and phones home *(observed)*
- `integrity.(*Monitor).Run` loops (initial check, then ~1 h / 24 h cadence, 60 s
  backoff); `CheckNow` is device-gated ("WPSD's files can only be checked on a
  WPSD device"). On mismatch the UI shows **"Some of WPSD's files on this device
  aren't the ones WPSD shipped"**; repair via `/api/v1/system/integrity/repair|
  notice`; state in `integrity/memory.json`.
- `HashFindings` = canonical-JSON → **SHA-256** of the mismatched-file set;
  `maybeReport` sends only when that digest changed or is >24 h stale.
- **`SendReport` POSTs an `integrity.Report` to the WPSD license server**
  (`api.wpsd.direct`, path `/v1/integrity`; failure literal `license server:
  HTTP %d %s`), via the signed `direct` client *(transport inferred — same `/v1`
  channel as register/report)*. **New egress channel — added to doc 10.**

## 6. `channelAllowed` — software allow-list test *(observed/inferred)*
`api.channelAllowed` @ `0xc11120` (now decompiled) is a **numeric membership
test** (no string literals) — it checks an incoming ID against the
`cleanAllowList`-parsed/validated set, used for Access Control on modes without a
gateway whitelist (doc 16 §4). Exact equality-vs-range semantics: medium-high.

## Status
Backlog BE-1, BE-2, BE-3 → **done** (doc 17). New follow-up **BE-2b** (decompile
the `wpsd-helper` server binary). Egress addition folded into doc 10; secrets-at-
rest correction + pprof finding cross-ref'd into doc 07.

## Cross-references
`06 - Licensing & Phone-Home`, `07 - Security & Auth Observations`,
`10 - External API Calls & Data Egress`, `12 - Backend Design`, `16 §4`, `17`.


---
## Update — Phase 3 confirmations (pprof interface + helper boundary)
- **pprof is LAN-reachable, not loopback.** `api.(*Server).Start` (decompiled)
  builds its listeners with a **host-empty address** (`":"+port`, serving both
  `http` and `https`; no `127.0.0.1`), i.e. it **binds all interfaces**. Combined
  with doc 19 (pprof on the same mux, served when `classify()==0` = unauthenticated),
  **`/debug/pprof/*` is reachable by any host that can reach the dashboard port on
  the LAN.** *(observed, high)*
- **`wpsd-helper` trust boundary confirmed from the shipped systemd unit**
  (`wpsd-helper.socket`): `SocketUser=root`, `SocketGroup=wpsd`, `SocketMode=0660`
  — the socket is openable by **root and the `wpsd` group only**. The dashboard
  runs as `User=wpsd Group=wpsd` (uid 1000), so it legitimately passes both the
  socket ACL **and** the helper's `GroupAuthorizer` gate (group literal **confirmed
  `wpsd`**, upgrading the earlier inference). Helper hardening observed:
  `NoNewPrivileges=yes`, `ProtectHome=read-only` (rw only `/home/wpsd` for SSH
  keys), `PrivateTmp=yes`, own mount namespace, socket-activated. Net: a compromise
  of the `wpsd` dashboard process = full root via the helper — confused-deputy,
  now fully confirmed. *(observed)*
