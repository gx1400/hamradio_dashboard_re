# 27 — Supply-Chain & Update Integrity (A/B slots, trust chain)

How a WPSD Palisade device fetches and validates OS/package updates, the Ed25519
(signify) trust chain, the A/B root-slot mechanics, where signature verification
sits relative to writing/activating the inactive slot, and what stops a forged
update. House format; every claim labelled **observed / inferred(strength) / open**;
no decompiled-code dumps (short illustrative references only). Verified against the
`wpsd` binary, the shipped shell scripts, and the image partitions.

Cross-refs: `11` (license/verify walkthrough), `19 §3–5` (helper IPC, trust root,
integrity monitor), `21 §3` (natcheck), `06`/`10` (licensing/egress).

---

## 1. Root of trust — a 2-level signify (Ed25519) key chain *(observed, high)*
- **Scheme:** OpenBSD **signify** (`wpsd/internal/release/signify.go`). Public keys
  and signatures are base64 with a 10-byte header = 2-byte algo id (`"Ed"` =
  Ed25519) + 8-byte `KeyNum`, then a 32-byte public key / 64-byte signature.
  `ParsePublicKey`/`ParseSignature`; `KeyNum.String` = 8-byte id in hex. *(observed
  — doc 19 §4; confirmed by decoding the shipped key)*
- **Embedded root key** = the immutable anchor. `release.RootKey` is a public key
  **compiled into the `wpsd` binary** (`untrusted comment: WPSD Palisade root
  key`), **KeyNum `76eb7023cb9fa420`**. It changes only by shipping a new WPSD
  release. *(observed)*
- **On-disk release key** = rotatable signing key.
  `/usr/lib/wpsd/integrity/keys/wpsd-release-1.pub` (`WPSD Palisade release key 1`,
  **KeyNum `8fa60a525761be74`**) is itself accompanied by
  `wpsd-release-1.pub.sig`. That `.sig`:
  - its comment is literally `verify with wpsd-root.pub`, and
  - its signature `KeyNum` is **`76eb7023cb9fa420`** — i.e. the embedded root key.
  *(observed — KeyNum match computed from the shipped files)*
- **Chaining / why it matters:** embedded **root key → signs → on-disk release
  key → signs → the actual artifacts** (update index, host-file lists, modem
  firmware index, integrity manifest, license entitlements). The root key stays
  offline and baked-in; the release key can be **rotated or revoked** without
  reflashing the root — the vendor just ships a new `wpsd-release-N.pub` + `.sig`
  signed by root. Rotation/revocation are first-class: `RevokeOlderKeys`,
  `Revocation` (`revocation.json`), `Ended` (`ended.json`), and purpose-scoped
  keys (`EntitlementKey`, `HostfileKey`). *(observed — doc 19 §4)*

## 2. `release.Verify` — what a signature check actually enforces *(observed)*
`release.Verify` (`0x3bd7f0`) takes a message, a signature, and the accepted set of
`release.KeyNum` values, and:
1. parses the signature header — algorithm must be Ed25519, else
   `unsupported signify algorithm %q`;
2. the signature's `KeyNum` **must be one of the accepted release keys**, else
   `signed by a different key` / `signed by an unknown release key`
   (error template `%w (key %s, signature by %s)`);
3. Ed25519-verifies the message bytes against that key.
So a signature is trusted only if it is both a valid Ed25519 signature **and** made
by a currently-accepted release key that chains to the embedded root. *(observed —
decompile + rodata)*

## 3. The signed update index *(observed)*
`release.ParseIndex` validates a **signed** update index (format v1): `seq`,
`expires`, `channel`, `arch`, and per entry `{url, size, sha256, rollout}`. Bad
entries → `index: os[%d] %s: bad url, size, sha256 or rollout`; a signature that
names no accepted key → `the firmware index's signature names no release key`;
`checking the release's signature`; content checks via `release.verifyData` /
`verifyChecksum` / `verifyVersionf`. So the **index is signed, and each payload is
pinned by SHA-256 inside that signed index.** *(observed — symbols + rodata)*

## 4. Two distinct update subsystems *(observed / inferred-strong)*
WPSD has **two** update paths, and only one uses the signify chain:

| Path | Package | What | Trust |
|---|---|---|---|
| **WPSD OS-image / layer** | `wpsd/internal/wpsdupdates` | Full OS-image and "layer" updates from `updates.wpsd.radio`, written to the inactive A/B slot | **signify** index + per-file SHA-256 (§2–3) |
| **Debian security** | `wpsd/internal/updates` | `apt` unattended security upgrades on the running rootfs (`updates: installing %d security updates (automatic)`) | **Debian apt/GPG** (not WPSD signify) |

- `updates.Updater.Install` (`0xa1cf70`) dispatches through a deps interface to the
  helper; `helper.Client.InstallUpdates` (`0x7fde40`) sends helper verb
  **`updates.install`** with an `UpdateInstallArgs` payload — the apt path.
  *(observed — verb string `updates.install`)*
- `wpsdupdates.Updater.InstallNow` (`0xa26670`) / `maybeInstall` (`0xa2bc30`)
  handle update kind **`"os"`** (and layer), call `downloadBundle`, `BackupPass`,
  and expose a `RepairOffer`. Guards seen: `no update is ready to install`,
  `an update is already in progress`, `not enough space: the update needs %d MB,
  %d MB is free`, `forced too recently; the next forced update is allowed %s`,
  `updates: WPSD Palisade %s: catching up after a missed window`. *(observed)*

## 5. End-to-end OS-update flow *(observed / inferred)*
1. **Check** — poll `updates.wpsd.radio`; `ParseIndex` verifies the index signature
   against an accepted release key and reads `{url,size,sha256,rollout}`. *(observed)*
2. **Pre-flight** — free-space check; `BackupPass` takes a backup first (ties to the
   backup subsystem, doc 28 §3). *(observed)*
3. **Download** — `downloadBundle` fetches the bundle; `verifyChecksum` matches the
   **SHA-256 from the signed index** → payload integrity is bound to the signature.
   *(observed)*
4. **Install** — handed to the **root `wpsd-helper`** (`os.install` / `layer.install`,
   doc 19 §3), which writes the **inactive** slot (`wpsd/internal/helper/osslot.go`).
   *(observed — helper osslot.go + doc 19)*
5. **Activate + reboot** — switch the boot slot (see §6), reboot into it. *(inferred-strong)*

**Where verification sits vs. writing/activating:** signature + manifest checks run
**before** any bytes reach the inactive slot — client-side at download
(`release.Verify` on the index, `verifyChecksum` on the payload). Crucially,
doc 19 §3 (helper server analysis) found that **OS/layer installs carry a signature
*second gate* inside the root helper**: the helper re-verifies before it writes and
activates the slot. So an unverified payload is rejected both before download-accept
and before slot write/activate. *(observed that OS/layer installs have a helper-side
signature gate; exact ordering inferred-strong)*

## 6. A/B slot mechanics *(observed — shipped scripts + image partitions)*
Image = 4 partitions: **p1** boot FAT (label `BOOT`), **p2** rootfs **`WPSD_A`**,
**p3** rootfs **`WPSD_B`**, **p4** data. *(observed — `parts/`, README)*

- **Root selection by label+partition+cmdline.** Kernel cmdline:
  `root=/dev/disk/by-slot/system wpsd.slot=a panic=10`. The shipped udev rule
  `etc/udev/rules.d/99-wpsd-root.rules` points `/dev/disk/by-slot/system` at the
  slot whose **FS label** (`WPSD_A`/`WPSD_B`), **partition number** (a=2, b=3),
  **and** `wpsd.slot=` env all match — **and only on the boot medium**
  (`RPI_ONBOOTDEV`). The rule is also copied into the initramfs (hook
  `etc/initramfs-tools/hooks/wpsd-root`), which mounts root. The rule's own comment
  notes an update cut short can leave the idle partition mislabeled, which the
  partition-number match guards against. *(observed — rule text)*
- **Boot firmware per slot.** `config.txt` sets `os_prefix=slot_a/`, so the Pi
  firmware loads kernel/initramfs/dtb/overlays from
  `/boot/firmware/slot_<a|b>/`; the FAT ships `slot_a/` and `slot_b/` trees, each
  with its own cmdline. *(observed — FAT listing + config.txt)*
- **`wpsd-slot-sync` (shipped).** Keeps the **running** slot's
  `/boot/firmware/slot_<slot>/` in step with the kernel/initramfs/dtb/overlays apt
  writes to `/boot`, so a kernel update can't leave an old kernel against new
  modules. Driven by kernel/initramfs hooks + an apt hook; copies to `*.new` then
  renames (power-cut safe); no-op outside an A/B boot (no `wpsd.slot` on cmdline,
  as in the build chroot). *(observed)*
- **`wpsd-expand-rootfs` (shipped).** First-boot one-shot that grows the **data**
  partition to fill the card (`parted resizepart 100%` + `resize2fs`), resolving the
  device through the `by-slot` symlink. Re-armed each OS update but only ever
  touches the data partition, never rewrites the slot table under a mounted `/data`.
  *(observed)*

## 7. Rollback behavior *(inferred / open)*
- The A/B layout **inherently supports rollback**: an update writes the *inactive*
  slot and leaves the known-good slot untouched, so the old slot remains bootable.
  *(inferred-strong — from the design)*
- **No automatic failed-boot fallback was observed** in the shipped boot config:
  there is **no `tryboot`/`autoboot.txt`/boot-counter/health-gate** in the FAT
  (`config.txt` only flips `os_prefix`; `panic=10` just reboots). So reverting to
  the previous slot appears to be **manual / re-flash or operator-selected**, not an
  automatic watchdog rollback. *(open — a boot-success confirmation step, if any,
  lives in the helper/os-update code not fully traced here.)*
- Post-boot, the **integrity monitor + RepairOffer** (doc 19 §5) repair individual
  mismatched files against the signed manifest — that is file-level repair, **not**
  a boot-slot rollback. *(observed)*

## 8. Shipped, signed integrity manifest *(observed)*
`/usr/lib/wpsd/integrity/system.json` (26 KB canonical-JSON file→sha256 map) +
`system.json.sig`. `integrity.Monitor` (doc 19 §5) verifies shipped files against
it, repairs via `/api/v1/system/integrity/repair`, and reports mismatches to
`api.wpsd.direct /v1/integrity`. The os-release `system` field is a SHA-256
fingerprint (`5e25452c…`) that *(inferred)* binds the running version to its
manifest. *(observed manifest/sig; version↔manifest binding inferred-medium)*

## 9. Bottom line — what the vendor can push, and what stops a forgery
**Vendor can push** *(observed)*: signify-signed OS-image/layer updates, host-file
lists, modem firmware indices and license entitlements (all chained to the embedded
root); plus Debian `apt` security updates (on Debian's own trust, not signify). The
root `wpsd-helper` can additionally do almost anything on the box (doc 19 §3).

**What stops a malicious/forged update** *(observed/inferred)*:
- **Forgery** — a fake OS/layer update is rejected unless signed by a key in the
  accepted release set that chains to the **embedded** root key. Without the release
  private key an attacker cannot produce a valid index signature
  (`signed by an unknown release key`); payload tampering is caught by the
  signed per-file SHA-256. Checked both at download and (second gate) in the root
  helper before slot write/activate. *(observed)*
- **Downgrade/replay** — index `seq`/`expires` + `RevokeOlderKeys`/`Revocation`/
  `Ended`. *(observed)*
- **Residual risk** *(inferred)*: trust reduces to (a) secrecy of the embedded root
  key, and (b) the **apt/Debian** path, which is outside signify (standard Debian
  archive signing, so only as strong as that). And because a compromise of the
  unprivileged `wpsd` process can drive the root helper (confused-deputy, doc 19 §3),
  the practical boundary is the helper's own signature re-check on OS/layer installs.

## Confidence & open items
- Signify 2-level chain + KeyNum linkage (root `76eb7023…` signs release
  `8fa60a52…`): **high** (computed from shipped keys).
- `release.Verify` key-set + Ed25519 enforcement: **high** (decompile + rodata).
- Signed index + per-file SHA-256 binding: **high**.
- A/B slot selection + boot-firmware + sync/expand scripts: **high** (scripts/image).
- Verify-before-slot-write, with a helper-side second gate: **observed** (helper gate)
  **/ inferred-strong** (exact ordering).
- **Open:** automatic failed-boot rollback (none observed — likely manual/re-flash);
  exact helper-side `os.install` write/activate sequence; whether os-release `system`
  hash is exactly `sha256(system.json)`.
