# 07 — Security & Auth Observations

Decompiler-free static analysis (Go symbol table + rodata strings + systemd
units). **observed / inferred / open** labels as elsewhere. Nothing executed.
Overall: a **well-engineered security posture** with modern primitives and a
clean privilege boundary; the items under "Notes & potential concerns" are
mostly *worth confirming*, not demonstrated vulnerabilities.

## Authentication & accounts
- **Multi-user with an owner + invited "people".** `auth.Service`: `Login`,
  `NewSession`, `NewToken`, `CheckPassword`, `Authorized`, `Gate`, `HasPeople`,
  `CreateInvite`/`AcceptInvite`/`CancelInvite`, `Adopt`/`Adopted`, `AccountReset`,
  `EndSession`, `EndOtherSessions`. Handlers: `handleLogin/Logout/ResetCode/
  OwnPassword/PasswordCheck/People/Person/Invite/Adopt/State`. `ownerZone` +
  *"only someone the owner invited can do this"* → **role split: owner vs invited user.** **Observed.**
- **Password hashing: Argon2id** (`$argon2id$v=19$m=…,t=…,p=…$salt$hash`, `argon2.block`). Modern/strong. **Observed.**
- **Weak-password denylist:** `passwords/common.txt` is embedded; the `monkey/mickey/mounta1n/…` strings are that denylist (rejects common passwords), **not** credentials. **Observed.**
- **Account lockout:** `auth.(*LockedError)` → lockout after failed attempts. **Observed.**
- **Sessions:** cookie-based (`startSession`, `NewSession`, `auth.session`, `signin.session`, Go `cookiejar`), `SameSite` set (Lax/Strict strings present), `EndOtherSessions` (revoke all other logins). **Observed.**
- **API tokens:** `NewToken` → `api_tokens` table; **named**, with **full vs read-only** access (`read_only_token`, UI `access === 'full' ? … : 'read only'`), presented as `Authorization: Bearer wpsd_…`. **Observed.**
- **Reset flow goes through WPSD servers:** `handleResetCode`, `wrongCode`, `{code,new_password}`, *"tell the license server the reset code was used"* → account recovery is mediated by `license.wpsd.radio`/`account.wpsd.radio`. **Observed.**
- **Device adoption window:** `handleAdopt`, *"adoption is closed; restart the device to open it for an hour"* → ownership can be claimed only in a 1-hour post-boot/reset window. **Observed.**

## Transport & web hardening (observed)
- **HTTPS with redirect** (`redirectToHTTPS`, `https_port`); TLS 1.3 stack, X25519, modern ciphers; a **FIPS-140 mode** is compiled in.
- **Device TLS cert is auto-issued** via an ACME-style flow from `*.wpsd.direct` (`certificate order refused (HTTP %d)`, `a test (staging) certificate`).
- **Content-Security-Policy** present; **WebSocket Origin is checked** (`request origin not allowed by Upgrader.CheckOrigin`).
- Dashboard also reachable as `http://wpsd.local/` (mDNS) and, during setup, a captive portal at `172.16.42.1` with DNS steering.

## Privilege boundary (observed — a strong design)
- Two-tier: unprivileged **`wpsd`** (user `wpsd`, only `CAP_NET_BIND_SERVICE`) talks to **root `wpsd-helper`** over a **unix socket `/run/wpsd/helper.sock`** (`SocketUser=root`, `SocketGroup=wpsd`, `SocketMode=0660`). This answers Q1/Q2: the web tier never has root; it asks the helper. *"services: starting and stopping services through wpsd-helper."*
- **Helper is hardened:** `NoNewPrivileges=yes`, `ProtectHome=read-only`, `PrivateTmp=yes`, narrow `ReadWritePaths=-/home/wpsd`.
- **Typed, validated RPC** rather than shell strings. Each privileged op is a typed arg struct with its own `validate()`: `APArgs` (Wi-Fi AP), `ClockArgs`, `ConsoleKeyArgs`, `GPSDArgs`, `HostnameArgs`, `ImportArgs`, `IntegrityScanArgs`/`IntegrityRepairArgs`, `JoinArgs`, `LayerArgs`, `OSInstallArgs`, `PasswordArgs`, `PowerArgs`, `PriorityArgs`, `ProfileArgs`, `RegDomainArgs`, `ResetRequest`. Helper CLI verbs seen: `os-trial`, `layer-mount`. **Observed.**
- **Dashboard↔Linux password sync:** `syncLinuxPassword`/`LinuxPasswordSet` push the dashboard password to the Linux `wpsd` user via `PasswordArgs` → one credential governs web **and** SSH/console. **Observed.**

## Secrets & key material (observed)
- SQLite **`secrets`** table `(network, scope, data, state, detail, checked_at)` holds integration tokens (BrandMeister, TGIF, FreeDMR, APRS, Telegram, Discord, gotify, ntfy, Grafana) and license state. Key files are chmod-private (*"make %s private"*).
- Device identity key `direct/key` (Ed25519) + `direct/tls-cert`; signed indexes (`ssh.console.key.index.json.sig`), `revocation.json`.

## Notes & potential concerns
Ordered by interest; most are **worth confirming** with the RE-toolbox, not proven.
1. **`pprof` is wired into the API** (`api/pprof.go`, `/debug/pprof/*`). If it is not behind the auth middleware it is an info-leak/DoS surface. Confirm it sits inside `Gate`/owner-zone. **Open.**
2. **Integration secrets may be stored in plaintext** in the SQLite `secrets` table (no at-rest encryption string observed near it). If so, filesystem access or an exported/off-box **backup** (SFTP to `backup.direct`, or a `WPSD_Backup_*.zip`) would expose every linked-network token. **Inferred/Open — verify.**
3. **Web = SSH/console credential coupling** (`syncLinuxPassword`). A weak dashboard password weakens shell access too. Mitigated by Argon2id + denylist + lockout, but single-factor.
4. **Supply-chain trust is the crown jewel.** The device fetches and applies **signed** OS/layer updates and host-file indexes from `updates.wpsd.radio`. Compromise of WPSD's signing keys ⇒ code execution on every device. Mitigated by Ed25519/RSA-PSS signatures + a revocation list for both license and release keys, and A/B rollback. **Observed design; residual risk noted.**
5. **RF remote commands:** `remote_commands_on`, `rfremote` (listen), `freq-clash-echo` → actions triggerable over the air if enabled. Attack surface when on. **Observed (feature); impact open.**
6. **LAN device discovery with stored logins:** `discovery` + `discoverylogins` aggregate credentials for other hotspots on the network. **Observed; handling open.**
7. **1-hour adoption window** after boot/reset lets anyone on the LAN claim an un-owned device. Default-closed; needs a restart to open. **Observed.**
8. **Setup captive portal is unauthenticated** (expected for first boot) at `172.16.42.1` with DNS steering; a window before the owner is set. **Observed.**
9. **Outbound fan-out:** the device talks to many third parties (Telegram, Discord webhooks, ntfy, gotify, hampager.de, brandmeister/tgif/freestar networks) — each a data-egress path configured by the user. **Observed.**

## Good-hygiene findings (observed)
Argon2id + weak-password denylist + lockout; owner/invited roles; read-only vs
full API tokens; session revocation; TLS 1.3 + CSP + WebSocket-origin checks;
FIPS-140 build; a small, typed, validated root-helper RPC behind a 0660 socket
with `NoNewPrivileges`/`ProtectHome`; and an end-to-end signed update/trust chain
with revocation. This is above the bar for typical hobbyist hotspot firmware.

## Open (RE-toolbox / disassembly)
- Is `/debug/pprof` auth-gated? Trace the middleware chain in `api/middleware.go` + `auth.Gate`.
- Are `secrets.data` values encrypted at rest, and are they included in backups?
- The RF-remote command set and its authorization.
- Reset-code/adoption exact protocol with the WPSD servers.


---
## Update — Phase 2 deep-dives (see doc 19)
- **`/debug/pprof` is served UNAUTHENTICATED.** The auth gate (`auth.Gate` →
  `classify`) only gates `/api/` paths; non-`/api/` paths (incl. `/debug/pprof/*`)
  are class 0 = served without auth. Any client reaching the dashboard port can
  pull heap/goroutine/profile/trace. Undocumented (doc 17). *Resolves the prior
  open pprof question — verdict: exposed.* Fix: gate `/debug/` or bind to loopback.
- **Secrets at rest = segregation, not encryption.** The `secrets` SQLite table
  holds outside-network creds as **cleartext**; the device **Ed25519 key** is an
  **unencrypted OpenSSH-PEM file** under `/system/keys`; **API tokens** are stored
  **hashed** (`auth.tokenKey`+sha256). (Corrects the earlier assumption that the
  key/tokens live in the `secrets` table.)
- **`wpsd-helper` = confused-deputy root surface.** Unix socket
  `/run/wpsd/helper.sock`, no app-layer auth, root server gated only by
  `SO_PEERCRED` uid — a `wpsd` compromise ⇒ root. Full detail: doc 19 §3.


### Audit trail — `peoplelog` (see doc 22 §3)
WPSD keeps a who-did-what log of account/device-admin actions
(`Entry{at,who,token,kind,target,prev,role,detail,ok,from}`), stored as per-day
JSON blobs in the `device_state` SQLite table and read via `handleLog` under the
authenticated people routes (owner / full-operator). **Not tamper-evident** — no
hash/chain/signature; plain mutable rows, wiped by `Clear` on reset. Useful for
owner visibility, not forensic proof against a local privileged actor.


### wpsd-helper authorization — confirmed (see doc 23 §3)
Peer auth is **`SO_PEERCRED`** (`helper.peerCreds`→`GetsockoptUcred`, unspoofable).
Authz is a single gate (`GroupAuthorizer`): allow iff **uid==0 OR member of one
Unix group** (string `uid %d is not root and not in group %q`; group inferred
`wpsd`). **No per-Op authorization** — passing the gate grants all ~60 root ops;
only OS/layer installs have a second (signature) check. Net: a compromise of the
dashboard process (in that group) ⇒ full root. Confused-deputy, confirmed.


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
