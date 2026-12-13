# 28 — OSS License Audit & Security Completeness

Closes three items: (1) an OSS license & attribution audit of the shipped license
tree — and whether the embedded weak-password corpus is credited **anywhere** in
the aggregated license files (the doc-20 open item); (2) a definitive **natcheck**
default-on verdict; (3) the **backup key-derivation function** and its parameters.
House format; every claim **observed / inferred(strength) / open**; no
decompiled-code dumps. Verified against the shipped license files and the `wpsd`
binary (decompile + rodata).

Cross-refs: `20` (weak-password list), `21 §3` (natcheck), `19 §2` (backups at
rest), `27` (supply-chain).

---

## 1. OSS license & attribution audit

### License posture *(observed)*
Three aggregated/representative license sets were examined:

- **Go modules** — `go-modules.txt`: **39** modules, each with its verbatim
  COPYING/LICENSE. Predominantly **MIT** and **ISC**, plus several **Apache-2.0**
  and one **BSD-3-Clause**. All **permissive**. *(observed)*
- **Frontend JS** — `dashboard.md`: **24** bundled deps. **MIT**, **ISC**,
  **OFL-1.1** (fonts, ×11), **0BSD**, **BSD-3-Clause**. All permissive / open-font.
  *(observed)*
- **Vocoder** — `wpsd-vocoder/LICENSE`: **GPLv2**. This is the only **copyleft**
  component (the AMBE/vocoder library, consistent with the mbelib lineage).
  *(observed)*

**Verdict:** permissive-dominant (MIT / ISC / Apache-2.0 / BSD / OFL-1.1 / 0BSD)
with a **single GPLv2 copyleft island (the vocoder)**. No AGPL and no
proprietary-incompatible mixing observed. *(observed / inferred-strong)*
- **GPLv2 obligation** *(inferred)*: shipping the GPLv2 vocoder obliges WPSD to
  offer its corresponding source (GPLv2 §3). The main `wpsd` / `wpsd-helper` Go
  binaries are separate components kept apart from the GPL vocoder (doc 03). The
  aggregated third-party license files are present and reasonably complete.

### Weak-password corpus attribution — doc-20 open item CLOSED *(observed)*
Doc 20 established the embedded common-password blocklist is the public **Burnett
"Top 500 worst passwords"** corpus, with **no credit** near it in the binary, the
user guide, or the extracted `LICENSE*/COPYRIGHT*/NOTICE*` files — leaving open only
whether the **aggregated** license tree credits it.

A targeted search of **both** aggregations — the frontend `dashboard.md` and
`go-modules.txt` — for `burnett | worst | seclists | common.?password |
skullsecurity` returns **nothing**. *(observed)*

So, across the frontend-deps license set **and** the Go-module license set, there is
**no attribution for the password corpus**. This closes the doc-20 caveat: the
aggregated license files do not credit it either. As doc 20 noted, the corpus is a
factual frequency compilation with little/no copyright, and its common
redistributions (e.g. SecLists, MIT) impose only light notice terms — so the
*absence* of a credit is **not a clear legal violation**, but factually **no
attribution is present anywhere in the shipped artifacts examined**. *(observed)*
- **Residual (open, low):** if these two files are the full
  `/opt/wpsd/share/licenses/WPSD-Palisade/` aggregation, the item is fully closed;
  if a broader on-device license directory exists unexpanded, a stray credit there
  still cannot be 100% excluded — but it is now covered across both main sets.

## 2. `natcheck` — default-on verdict *(observed / inferred-strong)*
**It runs by default; inbound port-mapping is effectively gated by D-Star routing
being active.**

- **Always started at boot.** `api.NewServer → (*Server).startRouterCheck (0xbcb8d0)
  → newRouterCheck (0xbcb560) → natcheck.New (0xa70650)`, then a goroutine runs
  `natcheck.Checker.Run`. The start path has **no feature-flag guard** — the checker
  is instantiated and launched unconditionally. *(observed — call graph + decompile)*
- **What Run/Step do.** `Run (0xa70e10)` loops every ~60 s calling `Step (0xa70fa0)`;
  `Step → find (0xa71880)` performs **UPnP IGD** (SSDP `239.255.255.250:1900` →
  SOAP `AddPortMapping`, strings `upnp`, `AddPortMapping`,
  `InternetGatewayDevice`) **and NAT-PMP** (port **5351**, the `0x14e7` default set in
  `natcheck.New`; strings `natpmp`, `NAT-PMP answer too short`). Leases are renewed
  on the loop (60 s / ~1 h / 2 h windows), with permanent-lease fallback on UPnP
  error 725 and conflict handling on 718; `keep (0xa71ca0)` persists held mappings
  and calls `setPorts (0xa737a0)`. These open **inbound** router forwards. *(observed —
  decompile + doc 21 §3)*
- **The gate is the port set, not a toggle.** The checker only maps the ports in its
  port list. `newRouterCheck` wires the checker with callbacks (the 4th supplies a
  bool/enabled flag and the port set) that feed from the **D-Star routing config**;
  the default port slice plus `setPorts` drive it. **No standalone user "enable
  UPnP/NAT-PMP" string exists in the binary.** With no D-Star ports there is nothing
  to forward. *(observed no-toggle; port-source = D-Star inferred-strong)*
- **Verdict:** default-on (the checker always runs) and it **will open inbound
  forwards automatically, with no dedicated opt-in prompt**, as soon as D-Star
  routing supplies ports — but it is **not** a blanket "forward everything on boot";
  it forwards only the D-Star UDP ports it is told to map. *(inferred-strong)*
- **Open:** the exact predicate that makes the port list non-empty (which D-Star
  networks/modes enable it) and whether any setting disables the checker outright;
  the enable-callback source was not fully traced.

## 3. Backup KDF *(observed)*
**KDF = Argon2id; AEAD = ChaCha20-Poly1305; 256-bit key; per-backup salt.**

- **Algorithm = Argon2id.** `backup.aead (0x944f70)` first checks the backup
  header's algorithm field **literally equals `"argon2id"`** (8-byte compare), then
  calls `golang.org/x/crypto/argon2.deriveKey` with **mode `2`** — and in x/crypto
  mode 2 **is Argon2id** (`argon2.IDKey`, seen in rodata). *(observed — decompile:
  algo string compare + `deriveKey(2,…)`)*
- **Parameters (accepted range).** From the decompile and the rodata validation
  string `Argon2 parameters out of range: %s (memory 8-256 MiB, 1-10 passes, 1-4
  lanes)`:
  - **passes/time:** 1–10 (checked `!=0 && <0x0b`)
  - **memory:** 8–256 MiB (checked `!=0 && <0x40001` KiB; `0x40000`=262144 KiB=256 MiB)
  - **lanes/parallelism:** 1–4 (checked non-zero)
  - **output key length:** **32 bytes** (literal `0x20`). *(observed)*
- **Salt & self-describing header.** The salt is caller-supplied and stored in the
  backup envelope as a JSON field (`json:"salt"`); the KDF params (algo/time/memory/
  lanes) are read from the same header struct — so each sealed backup carries its own
  KDF description. *(observed — `aead` reads params from the header struct; `json:"salt"`)*
- **AEAD.** The 32-byte Argon2id key feeds **ChaCha20-Poly1305**
  (`golang.org/x/crypto/chacha20poly1305`); `backup.manifestAD (0x944de0)` supplies
  associated data (binds the archive manifest/version into the tag). Sealed backups
  are the `*.tar.gz.enc` artifacts (doc 19 §2). A passphrase is required
  (`that backup is sealed with a passphrase: give it with -p`; auto-backups refuse to
  run with `no passphrase set for automatic backups`). *(observed)*
- **autobackup.NewKey / New.** `autobackup.NewKey (0x969fa0)` generates an **Ed25519**
  device key encoded as a space-grouped recovery string; `autobackup.New (0x96da50)`
  just wires the Runner's deps/state (loads `autobackup-status` from devstate). The
  Ed25519 device key belongs to the automatic/remote-backup runner — **the archive
  encryption itself is the Argon2id + ChaCha20-Poly1305 passphrase seal above**, not
  an Ed25519 operation. *(observed)*
- **No scrypt/PBKDF2/bcrypt for backups** — the only scrypt/pbkdf2 strings in the
  binary are Go FIPS-mode notices and glued rodata noise; no `x/crypto/scrypt` or
  bcrypt code is present. *(observed)*
- **Open:** the exact **default** cost parameters chosen *on write* (the specific
  time/memory/lanes) are not emitted as literals in `aead`/`NewKey` — they come from
  the writer / `AutoBackupSettings`; only the accepted **range** is observed.

## Confidence & open items
- License posture (permissive + GPLv2 vocoder): **high** (shipped license files).
- Weak-password corpus has **no attribution** in either aggregation: **high** →
  doc-20 caveat **closed** (low residual on an unexpanded broader license dir).
- natcheck **default-on**, port-mapping **gated by D-Star ports**: **high** (start
  path unconditional) / **inferred-strong** (port source = D-Star; open: exact predicate).
- Backup KDF **Argon2id** (mode 2), ranges 1–10 / 8–256 MiB / 1–4, 32-byte key,
  ChaCha20-Poly1305, per-backup salt: **high** (decompile + rodata). Default write
  cost params: **open**.
