# 29 — wpsd-helper Privileged Operations (the root IPC attack surface)

Deep-dive on the **root** backend `/opt/wpsd/bin/wpsd-helper` — the server side of
the privileged IPC that docs 19 §3 and 23 §3 analysed from strings only. This doc
is built from a **full own-project Ghidra decompile** of the helper binary (arm64
Go, go1.26.1), not the shared `wpsd` project. Every load-bearing claim was read
in the decompiled C; addresses are helper-binary addresses (non-PIE → Ghidra ==
GoReSym). House format: each claim `observed` / `inferred(strength)` / `open`;
short snippets only.

Cross-refs: `07 Security & Auth`, `11 License/Auth Walkthrough`, `19 §3` (helper
IPC boundary), `23 §3` (helper server), `06`/`10` (trust root & egress).

---

## 1. What the helper is — scope & method *(observed)*
- `main.main` @`0x5d8630` (`cmd/wpsd-helper/main.go:63`): refuses to run unless
  **euid == 0** (`log.Fatal` on `wpsd-helper must run as root`), builds a
  `release.Verifier` from the embedded **`release.RootKey()`** (trust root for
  signed updates), registers the authorizer, then serves the socket.
- Two roles in one binary: (a) **boot-time CLI** subcommands dispatched from
  `main.main` by `os.Args` (`import-networks`, `boot-files`, `os-install`,
  `os-tryboot`, `os-trial`, `layer-{mount,trial,install,switch,off,status}`,
  `integrity-scan …`, `modem-reset`, `display`) that run as root at boot and
  `os.Exit`; and (b) the **socket server** (the subject of this doc).
- Pipeline used: GoReSym → `helper.functions.json` (761 `main`/`helper` funcs);
  own Ghidra project at `tmp/wpsd_phase4/agent3/proj`; 68/70 target funcs
  decompiled to `tmp/wpsd_phase4/agent3/decomp/`.

## 2. Trust boundary — one per-connection gate, no per-Op authz *(observed)*
Request lifecycle (`server.go`):
1. `(*Server).handleConn` @`0x5a9520` — on each accepted conn, calls
   `peerCreds` @`0x5ae4f0`: requires a `net.UnixConn` (else `not a Unix socket`),
   then `rawConn.Control` → `GetsockoptUcred` (**SO_PEERCRED**, kernel-supplied,
   unspoofable) and returns the peer **uid**.
2. It then calls the stored authorizer **once** (`self.auth`), passing that uid.
   On error it writes an `Error` response (`refused connection: %v` /
   `malformed request`) and drops the connection — **before any Op is read**.
3. If allowed, it loops: `reader.next` reads one **newline-delimited JSON**
   `Request{ID,Op,Args}` → `(*Server).dispatch` → writes a `Response`
   (`writeMessage`) or, for fd-returning Ops, `writeWithFile` (SCM_RIGHTS).
4. `(*Server).dispatch` @`0x5a9cd0` sets a per-Op context timeout (observed:
   `wifi.join` 240 s, `wifi.connect`/`wifi.reconnect` 180 s, else 60 s) then calls
   `(*Server).run` @`0x5aa280`, which is the **Op routing table**.

**The authorizer is `GroupAuthorizer`** @`0x5a8e40` (+closure `.func1`
@`0x5a9050`), wired in `main`:
- `GroupAuthorizer(name)` resolves the group via `os/user.lookupGroup` + parses
  its GID; returns a closure `func(uid) error`.
- The closure allows iff **uid == 0 (root)** OR the caller's primary GID == the
  group GID OR the group name is in the caller's **supplementary group list**
  (`os/user.LookupId` → `listGroups` → `memequal` loop). Otherwise returns the
  decisive `uid %d is not root and not in group %q`.
- The group is a startup parameter defaulting to the dashboard group; confirmed
  **`wpsd`** by the shipped `wpsd-helper.socket` (`SocketGroup=wpsd`,
  `SocketMode=0660`, doc 23) — the dashboard runs `User=wpsd Group=wpsd`.

> **Net:** the gate is **one coarse uid/group check per connection**. `run` then
> dispatches **every** Op with no further caller check. This is the
> confused-deputy boundary, now confirmed at code level: compromise of the
> `wpsd` dashboard = the full Op surface below, as root. *(observed)*

## 3. Argument handling — decode vs. decode-and-validate *(observed)*
Two helpers in `server.go`:
- `decodeArgs` @`0x5ae3e0` — just `json.Unmarshal(body, &args)`; empty body = OK,
  decode error → `Error{bad request}`. **No semantic validation.**
- `decodeValid` @`0x5ae350` — calls `decodeArgs` then, if ok, invokes the value's
  `validate()` through a `validator` interface. Ops routed via `decodeValid` get
  their `Args.validate()` enforced server-side.

So for each Op, `run` does one of: (a) `decodeValid` (decode **+** validate), (b)
`decodeArgs` then an explicit `XArgs.validate()` call (observed for `ap.up`,
`wifi.join`, `ap.beside.up`), (c) `decodeArgs` with **no** validate (observed for
`wifi.scan`), or (d) no args (status/action Ops). Validation is **input shaping,
not authorization** — it never checks the caller.

## 4. Execution & side-effect model — how actions reach root *(observed)*
Four distinct effect channels; **none uses a shell**, so classic shell/command
injection is structurally absent — exposure is argument-level only:
- **`os/exec.CommandContext(ctx, name, args…)`** with explicit argv +
  `CombinedOutput`, via wrappers `runCmd` @`0x577840` (30 s ctx),
  `execRunner` @`0x57ab60` (firewall), `execOutput` @`0x5987a0`, `linkCommand`
  @`0x579230`. Binaries invoked (from rodata, argv-style, confirmed `--flag`
  tokens, no `sh -c`): `chpasswd`, `usermod`/`gpasswd`, `apt-get`/`apt-mark`/
  `dpkg[-query]`, `rpi-eeprom*`, `iptables` (AP NAT: `WPSD-AP-FWD`, `--dport`,
  `FORWARD`, `REJECT`), `e2label`, `resize2fs`, `mount`/`umount`, `dd`, etc.
- **systemd over D-Bus** — `ControlService` @`0x5b4280` calls
  `org.freedesktop.systemd1.Manager.{StartUnit,StopUnit,RestartUnit,
  EnableUnitFiles,DisableUnitFiles}` (+ `Reload`). (The `systemctl`/`try-restart`
  strings belong to boot/repair paths, not this Op.)
- **NetworkManager over D-Bus** — the `nm` type (connections, checkpoints,
  activate/deactivate, Wi-Fi scan/join).
- **Direct file writes** — `writeFile`/`writeFileAtomic`/`writeSysfs`,
  `authorized_keys` writer (`ssh.go`), `/etc/sudoers.d/010_rpi-passwd`
  (`SyncSudo`/`syncSudoGroup`), boot config, update staging, SCM_RIGHTS fd pass
  (`OpenScreen` → `fileFromRights`).

## 5. The signature gate — only OS/layer image installs *(observed)*
Two Ops verify a cryptographic signature in addition to the group gate; all
others have **only** the group gate.
- **`os.install`** → `OSInstall` → `osUpdater.verifiedIndex` @`0x5959b0` then
  `osUpdater.verify` @`0x595730`:
  - reads `index.json` + `index.sig` from the update dir; `release.ParseSignature`
    → `Signature.KeyHint` (fail-closed: `the signature names no key`);
  - loads the matching public key from the update **keys dir**
    (`…/keys/<hint>…`, rodata `/opt/wpsd/etc/update/keys`); builds the
    `release.Verifier` whose root is the embedded **`release.RootKey`**
    (`untrusted comment: WPSD Palisade root key public key` — signify/minisign
    Ed25519, doc 19 §4);
  - `Verifier.Index` verifies the signed index, then `verify` recomputes each
    file's **SHA-256** and compares to the signed entry (`hashFile`). Mismatch →
    hard error, nothing applied.
- **`layer.install`** → `LayerInstall` → `layerUpdater.verify` @`0x582840` — same
  signed-index + per-file-hash pattern for overlay layers.
- **`updates.install`** (APT) is **not** release-key signed by the helper — it
  shells `apt-get` and relies on APT's own repo GPG signing plus a hard-coded
  keep/allow package regex (`bootloader|raspberrypi-kernel|rpi-eeprom|firmware-.*|
  u-boot.*|libc6|systemd|…`). `Kind` is restricted to `{security,other}`.
  *(observed; apt repo-signing is APT's, inferred-strong)*
- The SSH-key, password, service-control, power, reset, hostname, network, screen,
  GPS, backup Ops have **no signature second gate** — group membership is the only
  control. *(observed)*

## 6. Per-Op table

Columns: **Op** (wire string, newline-JSON `Op` field) → **backend handler** →
**action / privileged effect** → **input validation** → **extra gate**. Wire
names marked ✓ were decoded directly from the `run` switch (byte-compares);
the rest are inferred-strong from the 1:1 client/`SystemBackend` method pairing
and the uniform `<area>.<verb>` scheme. Every Op below is reachable by **any
caller that passes the §2 group gate**; "priv" is implicitly root.

| Op (wire) | Handler | Action / effect | Input validation | Extra gate |
|---|---|---|---|---|
| `ping` ✓ | — | returns version string | none (no args) | — |
| `os.status` ✓ | OSStatus | read A/B slot state | none | — |
| `os.install` ✓ | OSInstall @`0x5980b0` | write OS image to inactive slot | `OSInstallArgs.validate` @`0x593f60`: `release.ParseVersion` + channel must have no path-traversal chars (`IndexAny`) | **SIGNATURE** (signed index + per-file SHA-256, §5) |
| `os.tryboot` ✓ | OSTryBoot | arm tryboot / commit slot | none | — |
| `layer.install` ✓ | LayerInstall @`0x587690` | unpack overlay layer image | `LayerArgs.validate` @`0x581030` | **SIGNATURE** (§5) |
| `layer.status` ✓ / `layer.switch` ✓ | LayerStatus / LayerSwitch | read / switch active layer | decode-only / `decodeValid` | — |
| `updates.check` ✓ / `updates.clean` ✓ | CheckUpdates / CleanUpdates | `apt-get update`, prune | none | — |
| `updates.install` ✓ | InstallUpdates @`0x5b8eb0` | `apt-get` install security/other pkgs | `UpdateInstallArgs.validate` @`0x5b4b30`: `Kind ∈ {security,other}` | APT repo GPG (not release key) |
| `account.password` ✓ | SetUserPassword @`0x56c620` | `exec(chpasswd)`, `wpsd:<pw>` via **stdin**; user hard-coded **`wpsd`** | `PasswordArgs.validate` @`0x56c340` | — |
| `service.control` ✓ | ControlService @`0x5b4280` | systemd D-Bus start/stop/restart/enable/disable of a unit | `ServiceArgs.validate` @`0x5b3fe0`: Action ∈ {start,stop,restart,enable,disable}; **Unit regex-checked but any unit name allowed** | license gate on start/enable/restart (`licensedAction` @`0x587770`) |
| `system.power` ✓ | Power @`0x598540` | reboot / poweroff | `PowerArgs.validate` @`0x598410` | — |
| `system.reset` ✓ | RequestReset @`0x5a6e50` (→ `PerformReset` @`0x5a3fd0` at boot) | **factory reset**: wipe config/SSH, re-template, erase | `ResetRequest.validate` @`0x5a3d10`: Level ∈ {erase,radio,release}, SSH ∈ {"",on,off,keep} | — |
| `system.hostname` ✓ | SetHostname @`0x57d450` | `hostnamectl` / write `/etc/hosts` | `HostnameArgs.validate` @`0x57d310`: RFC-1123 regex | — |
| `system.clock` ✓ | SetClock @`0x578c70` | set RTC / `fake-hwclock` | `ClockArgs.validate` | — |
| `system.timezone` ✓ | SetTimezone @`0x5b27e0` | `timedatectl set-timezone` | `TimezoneArgs.validate`: must be a tz name | — |
| `ssh.set` ✓ | SetSSH @`0x5af210` | enable/disable sshd, write `disablessh.txt` | `SSHSetArgs.validate` | — |
| `ssh.status` ✓ | SSHStatus | read sshd enabled + key list | none | — |
| `ssh.keys.add` ✓ | AddSSHKeys @`0x5afd00` | append to `~wpsd/.ssh/authorized_keys` (≤ N keys) | `SSHKeysArgs.validate` + `acceptableKey` @`0x5b0d60`: parseable, **no ssh-dss**, **RSA ≥ 2048** | — |
| `ssh.keys.remove` ✓ | RemoveSSHKey @`0x5b0890` | remove an authorized key | `SSHKeyRemoveArgs.validate` | — |
| `ssh.console.key` ✓ | SetConsoleKey | set web-console key | `ConsoleKeyArgs.validate` | — |
| `gpsd.set` ✓ | SetGPSD @`0x57c850` | write gpsd config | `GPSDArgs.validate` | — |
| `wifi.scan` ✓ | Scan @`0x56d480` | NM Wi-Fi scan | **decode-only, no validate** | — |
| `wifi.join` ✓ | Join @`0x56e2c0` | NM: add+activate a Wi-Fi profile | `JoinArgs.validate` @`0x5b2d40` (SSID/PSK via `validSSID`/`validPassphrase`) | — |
| `wifi.save` ✓ | SaveNetwork @`0x5991a0` | persist a Wi-Fi profile | `SaveArgs.validate` | — |
| `wifi.connect` ✓ | Connect | activate saved profile | `ProfileArgs.validate` | — |
| `wifi.forget` ✓ | Forget | delete saved profile | `ProfileArgs.validate` | — |
| `wifi.import` ✓ | ImportProfile @`0x59a910` | import NM profile data | `ImportArgs.validate` | — |
| `wifi.details`✓/`wifi.status`✓/`wifi.saved`✓ | Details/Status/Saved | read Wi-Fi state | none | — |
| `wifi.priorities` ✓ | SetPriorities | reorder autoconnect | `PriorityArgs.validate` | — |
| `wifi.reset` ✓ / `wifi.recover` ✓ | ResetWiFi / RecoverWiFi | reload brcmfmac driver, USB re-bind | decode-only | — |
| `wifi.standby` ✓ | WiFiStandby | radio power-save toggle | decode-only | — |
| `regdomain.set` ✓ | SetRegDomain | `iw reg set` (2-letter, `^[A-Z]{2}$`) | `RegDomainArgs.validate` | — |
| `ap.up`✓/`ap.down`✓ | APUp/APDown | bring hostapd AP up/down, iptables NAT | `APArgs.validate` @`0x5b2c00` (explicit) | — |
| `ap.beside.up`✓/`ap.beside.down`✓ | BesideUp/BesideDown | concurrent AP+client | `APArgs.validate` (explicit) | — |
| `screen.open` ✓ | OpenScreen @`0x5a7580` | open `/dev/fbN`/`/dev/i2c`/evdev, return **fd via SCM_RIGHTS** | `ScreenOpenArgs.validate` | — |
| `screen.spi` ✓ | SetSPIScreen | write SPI panel config/overlay | `ScreenSPIArgs.validate` | — |
| `screen.light` ✓ | SetScreenLight | write backlight sysfs | `ScreenLightArgs.validate` | — |
| `screen.console` ✓ | ScreenConsole | framebuffer console toggle | `ScreenConsoleArgs.validate` | — |
| `serial.latency` ✓ | SetSerialLatency | write serial latency sysfs | `SerialLatencyArgs.validate` | — |
| `cast.reset` ✓ / `modem.reset` ✓ | ResetCAST / ResetModem | reset CAST/MMDVM modem | decode-only | — |
| `console.reload` ✓ | ReloadConsole | reload web-console service | none | — |
| `usbstick.reset` ✓ / `usbstick.replug` ✓ | ResetUSBStick / ReplugUSBStick | USB authorized/port power cycle | `USBResetArgs.validate` | — |
| `backup.export` ✓ | ExportBackup @`0x571dd0` | build encrypted backup tarball (passphrase) | `SaveArgs`-style | — |
| `integrity.scan` ✓ | IntegrityScan | hash shipped files | `IntegrityScanArgs.validate` | — |
| `integrity.repair` ✓ | IntegrityRepair | restore mismatched shipped files from slot/layer | `IntegrityRepairArgs.validate` | — |

(Status/`-Status` read Ops — `OSStatus`, `SSHStatus`, `LayerStatus`,
`UpdateStatus`, `IntegrityRepairStatus`, `Version`, `Details`, `Saved` — are
read-only and unvalidated.)

## 7. Input-validation specifics (verified) *(observed)*
- `validSSID` @`0x5b3440`: length 1–32, rejects embedded NUL; no charset beyond
  that (safe because exec is argv, not shell).
- `validPassphrase` @`0x5b35c0`, `validUUID` @`0x5b3910`: format/length checks.
- `acceptableKey` @`0x5b0d60`: SSH key must parse; **ssh-dss rejected**;
  **RSA < 2048 bits rejected**.
- `OSInstallArgs.validate`: `release.ParseVersion` must succeed and `Channel`
  must contain no path-separator/traversal chars (`strings.IndexAny`). Combined
  with the §5 signature+hash check, the attacker cannot point an OS install at an
  arbitrary unsigned payload or traverse out of the update dir.
- `ServiceArgs.validate`: Action restricted to five verbs; Unit name validated by
  a regexp (charset/`.service`-style), **but not restricted to a WPSD allow-list**
  → any existing systemd unit can be started/stopped/restarted/enabled/disabled.
- `HostnameArgs.validate`, `TimezoneArgs.validate`, `RegDomainArgs` (`^[A-Z]{2}$`):
  regex/enum-shaped.

## 8. Risk assessment (for doc 07) *(observed/inferred)*
- **Boundary = coarse group gate, zero per-Op authz** (observed). The dashboard
  process is *in* group `wpsd`, so an RCE/SSRF in the internet-facing `wpsd` web
  server reaches **every** Op in §6 as root. Confirms the confused-deputy finding
  (docs 19/23) at the code level.
- **No shell anywhere** (observed): command injection via metacharacters is
  structurally prevented (argv `os/exec` + D-Bus). The residual exec risk is
  *which value* lands in an argv slot, and the validators above are the only
  guard; they are reasonable (NUL/charset/enum/regex) and SSID/hostname/channel
  are all shaped.
- **Highest-value Ops behind only the group gate** (observed): `account.password`
  (set the `wpsd` login password → persistence), `ssh.keys.add` (plant an
  authorized_key → persistence), `service.control` (stop the firewall / enable an
  attacker-staged unit), `system.reset` (destructive factory wipe),
  `system.power` (DoS), `backup.export` (data exfil of an encrypted blob).
- **Image installs are the one strong control** (observed): `os.install` /
  `layer.install` are signify-signed-index + per-file-SHA-256 against the embedded
  `release.RootKey`, so even a gated caller cannot install an arbitrary OS/layer
  image. `updates.install` leans on APT repo GPG + a package keep/allow regex, not
  the release key.
- Net posture unchanged from docs 19/23 but now **precise**: the privilege
  boundary is a uid/group check; hardening that matters would be per-Op
  authorization (e.g. splitting destructive/credential Ops behind an owner-auth
  token or a signed capability), not more input validation.

## 9. Open items
- **Group literal in the daemon flag default** — confirmed `wpsd` from the socket
  unit (doc 23); the in-binary flag default string was not separately dumped.
  *(inferred-strong)*
- **`wifi.join`/`wifi.save` handlers** (`Join`@`0x56e2c0`, `SaveNetwork`@`0x5991a0`)
  returned `DECOMP_FAIL` (decompiler timeout on very large funcs); their
  **validators** (`JoinArgs.validate`, `SaveArgs.validate`) and the dispatch wiring
  were read, so the Op semantics are covered, but the handler bodies were not.
  *(open)*
- A few wire-names (`console.reload`, `ssh.console.key`, `wifi.recover` vs
  `wifi.reset`) are reconstructed from decoded fragments + method pairing rather
  than a single contiguous constant. *(inferred-strong)*
- Exact AP/firewall `iptables` rule set and the full APT keep/allow regex were
  read as rodata, not traced end-to-end. *(open, low value)*

## 10. Reproduce
- GoReSym: `GoReSym -d -p -t …/extracted/wpsd-helper > helper.functions.json`.
- Own Ghidra project + decompile (serialized under the shared `ghidra.lock`):
  `analyzeHeadless …/agent3/proj helper -import …/wpsd-helper -postScript
  DecompByAddr.java` with `scripts/targets.txt`. Project saved for re-decompile
  (`-process -noanalysis`). Decompiled C + `_index.tsv` in
  `tmp/wpsd_phase4/agent3/decomp/` (68 functions).
