# 30 — `wpsd-vocoder` (Codec, Patent Posture, Invocation)

Deep-dive on the `wpsd-vocoder` component of the WPSD Palisade image. Narrows and
corrects the earlier sketches in **doc 03 (The Vocoder)** and **doc 22 §2 (Audio /
vocoder)** — in particular it closes doc 03's *open* question on the wire protocol
and default port.

Primary evidence: the shipped C source tree (`/opt/wpsd/share/sources/
wpsd-vocoder.tar.gz`, staged at `agent4_inputs/src/wpsd-vocoder/`), the read-only
ELF `extracted/wpsd-vocoder`, the `wpsd` decompile/function map, and the image's
systemd units + CrossMode config. Every claim is labelled **observed /
inferred(confidence) / open**. No binary was executed; source was read, not built.

---

## 0. One-paragraph answer

`wpsd-vocoder` is a small **native C11** UDP service that answers G4KLX
MMDVM-Transcoder's "Transcoder protocol" so **MMDVM-CrossMode** can convert
between D-Star, DMR, NXDN, YSF, P25, M17 and FM audio. It implements **IMBE**
(P25 / YSF-VW) and **Codec2 3200** (M17) **in software** (statically linked
mbelib-neo and codec2), and does **not** implement **AMBE / AMBE+2** at all — those
DVSI-patented codecs are performed **only on an external DVSI AMBE-3000 USB stick**
(e.g. DVstick 30) when one is present, and are refused in software otherwise. It is
GPL-2.0-or-later by Chip Cuccio (W0CHP), runs as an unprivileged `wpsd`-user systemd
service on loopback UDP **127.0.0.1:3334**, and is driven both by MMDVM-CrossMode
and by the `wpsd` Go dashboard (stick hand-over, "Listen"/"Talk" audio).

---

## 1. Identity & shape *(observed)*

- `/opt/wpsd/bin/wpsd-vocoder`: **ELF 64-bit arm64, PIE, stripped**, dynamically
  linked; `readelf -d` shows **only** `libc.so.6` and `libm.so.6` as NEEDED — i.e.
  the audio codecs are statically linked in, not external shared libs. **414 KB**
  (413 776 bytes).
- Internal version string: `wpsd-vocoder 2026.11.1` (from `GET_VERSION` /
  `--version`). Note this **lags the image tag 2026.12.27** — the component is
  versioned independently (`VERSION ?= 2026.11.1` in the Makefile). **observed.**
- Not a Go binary (no Go build-info) — consistent with doc 03. The `wpsd` and
  `wpsd-helper` siblings are Go; this one is hand-written C.
- Source tree: 20 files, ~184 KB. `src/` (main, protocol, session, formats, fec,
  stick, log), `tools/` (synth + `wpsd-vocoder-test`), `tests/`, `Makefile`,
  `LICENSE`, `README.WPSD.md`. Single-threaded `ppoll()` event loop
  (`src/main.c`). **observed.**

---

## 2. Which codec(s) / algorithms — and software vs hardware

### 2.1 Software codecs (compiled & shipped here) *(observed)*

| Air codec | Protocol use | Implementation | Upstream (pinned) |
|---|---|---|---|
| **IMBE 7200×4400** | P25 Phase 1, YSF VW | **software** | mbelib-neo `v2.6.8` (`imbe7200x4400*.c`, `imbe7100x4400.c`) |
| **Codec2 3200** | M17 | **software** | codec2 `1.2.0` (`drowe67/codec2`) |

`src/session.c` calls mbelib-neo directly for IMBE
(`mbe_processImbe7200x4400Frame`, `mbe_encodeImbe4400ParmsShort`) and libcodec2
for M17 (`codec2_create(CODEC2_MODE_3200)`, `codec2_encode/decode`). PFFFT
(mbelib-neo's pinned FFT fork) is linked for the IMBE analysis path. These are
**statically linked** (`libmbe-neo.a`, `libcodec2.a`, `libwpsdvocoder.a` in the
Makefile; `-Wl,--gc-sections` keeps only used functions). **observed.**

### 2.2 Hardware-only codecs (NOT in software) *(observed)*

- **AMBE 3600×2400** (D-Star) and **AMBE+2 3600×2450** (DMR, NXDN, and YSF-DN
  carried in DMR's frame) are coded **exclusively on an external AMBE stick** — a
  **DVSI AMBE-3000** on a USB serial port (`src/stick.h` names the DVMEGA DVstick
  30 as the reference). `src/stick.c` speaks **DVSI's own packet protocol**
  (`0x61` start, control/channel/speech packet types, `RATEP` rate config) over
  `termios` serial at a given baud. **observed.**
- With no stick (or one gone "lost"), any mode pair that would need AMBE/AMBE+2
  is refused with **NAK `0x06`** (codec failure). Binary strings confirm:
  *"AMBE stick %s: %s; D-Star and AMBE+2 stop until it is back"* and *"ambe: no
  stick codes voice; the crossings that need one wait for it"*. **observed.**

### 2.3 FEC-only / repack routes (no vocoder at all) *(observed)*

Pairs within a family are re-framed in software without decoding to PCM — these
are **error-correction / bit-layout transforms, not codecs**: D-Star↔D-Star and
DMR/NXDN↔DMR/NXDN (Golay (23,12)/(24,12) correct & rebuild — `src/fec.c`,
`src/formats.c`), DMR/NXDN↔YSF-DN (49 parameter bits repacked), IMBE↔IMBE-FEC
(P25 Golay/Hamming FEC), and same-mode echo. Only genuinely cross-family pairs go
through the decode→8 kHz PCM→encode "vocoder" route. **observed.**

### 2.4 Bottom line

> It is a **hybrid**: a *soft* transcoder for the royalty-friendly codecs (IMBE via
> mbelib-neo, Codec2 via libcodec2) **plus FEC repacking**, that **bridges to a
> DVSI hardware chip** for the patented AMBE family. It is **not** a soft AMBE
> implementation and **not** a thin DVSI-dongle shim — it is both, by design.
> **observed.**

---

## 3. Patent / licensing posture

### 3.1 Deliberate avoidance of the AMBE patent *(observed)*

AMBE/AMBE+2 are DVSI-patented; the project's design explicitly keeps them out of
software. The README states it plainly:

> *"AMBE (D-Star) and AMBE+2 (DMR, NXDN, YSF DN) are coded only on an AMBE stick
> (below), never in software: no AMBE codec is compiled or shipped."* —
> `README.WPSD.md:7-8`

This is **enforced in the build**, not just documented. `make deps` fetches
mbelib-neo but then **deletes its AMBE codec and TETRA decoder** before anything
compiles:

> `rm -rf $(MBELIB_DIR)/src/ambe $(MBELIB_DIR)/src/internal/ambe*.h …` and the
> matching `src/tetra` removal — `Makefile:210-217`; comment at 26-27: *"This
> build's own copy of mbelib-neo, its AMBE codec removed."*

The capability reply confirms it at runtime: `GET_CAPABILITIES` returns
`{ HAS_SOFTWARE_VOCODER(3), CAP_IMBE | CAP_CODEC2_3200, 0x00 }` — i.e. it
advertises **IMBE and Codec2 only**, never AMBE (`src/protocol.c:76`). The leading
byte reuses the hardware's chip-count field (0/1/2) plus `3` = "software vocoder
present". **observed.**

### 3.2 Reliance on an external licensed device *(observed/inferred)*

AMBE capability is supplied by the user's **own DVSI AMBE-3000 hardware** — the
patented codec runs on silicon DVSI sells, so WPSD ships no patented code. The
`wpsd` dashboard side (`internal/ambe`) only *finds* the USB stick and hands its
`/dev/...` path + baud to the vocoder via `STICK_OPEN` (§4). **observed** that the
mechanism is hardware-delegation; **inferred(high)** that this is the specific
design choice to stay clear of the AMBE patent (the README/Makefile comments make
the intent explicit).

### 3.3 License & attribution *(observed)*

- **GPL-2.0-or-later.** `LICENSE` is the GPLv2 text; every source file carries
  `SPDX-License-Identifier: GPL-2.0-or-later`; `README.WPSD.md:14-15` and
  `Makefile:1-2`: *"Copyright (C) 2026 by Chip Cuccio, W0CHP. Licensed under the
  GNU General Public License, version 2 or later."*
- **GPL source-availability is satisfied on-device:** the rootfs ships both the
  license and the corresponding source —
  `/opt/wpsd/share/licenses/wpsd-vocoder/LICENSE` (18 092 B) and
  `/opt/wpsd/share/sources/wpsd-vocoder.tar.gz` (44 230 B). Dependencies are
  pinned to upstream commits (mbelib-neo `arancormonk` fork `v2.6.8`, PFFFT fork,
  codec2 `drowe67` `1.2.0`) so the build is reproducible from named sources.
  **observed.**
- **Codec2** is David Rowe's open, royalty-free codec — no patent concern.
  **observed/inferred(high).**

### 3.4 IMBE patent — unaddressed *(open)*

The source addresses the **AMBE** patent explicitly but says nothing about
**IMBE**, which has its own DVSI/patent history (now largely expired, ~2017+). Here
IMBE is done in software via mbelib-neo (an open reimplementation). Whether that is
relied upon as patent-expired, or simply treated as acceptable, is **not stated in
the shipped source** — flagged **open**. (Not a WPSD-specific risk assessment; just
noting the source is silent.)

---

## 4. How the main dashboard invokes it

### 4.1 Process & privilege *(observed)*

Runs as its **own systemd service**, `wpsd-vocoder.service`:

```
ExecStart=/opt/wpsd/bin/wpsd-vocoder --listen 127.0.0.1 --port 3334
User=wpsd  Group=wpsd
NoNewPrivileges=true  ProtectSystem=strict  ProtectHome=true  PrivateTmp=true
Nice=-10  Restart=on-failure
```

So it is **unprivileged** (`wpsd` user, no caps, hardened sandbox), **not root**,
and **not** started by `wpsd` as a child — systemd owns its lifecycle. It binds
**loopback UDP 127.0.0.1:3334 only** (IPv6 also supported; default bind is
`127.0.0.1`, `AF_UNSPEC`+`AI_PASSIVE`, `SOCK_DGRAM` — `src/main.c:122-158`,
`180-181`). **observed.**

### 4.2 Two client subsystems on 3334 *(observed)*

**(a) MMDVM-CrossMode** — the primary client, its own service
`mmdvm-crossmode.service` (also `User=wpsd`, `After=/Wants=wpsd-vocoder.service`).
Its config `MMDVM-CrossMode.ini` `[Transcoder]` section:

```
Protocol=udp   RemoteAddress=127.0.0.1  RemotePort=3334
               LocalAddress=127.0.0.1   LocalPort=3335
```

This matches the README's documented CrossMode defaults exactly. CrossMode issues
`GET_VERSION`→`GET_CAPABILITIES`→`SET_MODE`→stream of `DATA` to transcode voice
between modes. **observed.**

**(b) The `wpsd` Go dashboard** — talks to the same UDP endpoint via
`internal/vocoder.(*Client)` (`vocoder.Dial`, `Client.Open/Release/Status/SelfTest`
in `wpsd/internal/vocoder/client.go`; config field `vocoderAddr`). Two roles,
confirmed by the function map + decompiled call sites:
  - **AMBE stick hand-over:** `internal/ambe.(*Watcher)/(*Manager)` scan USB and
    identify the DVSI stick; `api.(*Server).stickVocoderConn` / `dialVocoder` /
    `dropStickVocoder` then send **`STICK_OPEN`** (speed + `/dev/...` path) so the
    *vocoder* opens the serial device itself. Routes `/api/v1/ambe/stick/{rescan,
    test}` drive rescans/self-tests (`STICK_TEST`). **observed.**
  - **Dashboard audio:** `internal/voicebars` (the "Now Heard" bars + browser
    "Listen", routes `/api/v1/voice/stream`, `/voice/listen`) and
    `internal/talk.(*Vocoder)` (browser-mic "Talk") each dial the vocoder to
    decode/encode PCM. AMBE modes in these features therefore also need the stick.
    **observed** (corroborates doc 22 §2).

### 4.3 Wire format *(observed — closes doc 03's open item)*

UDP datagram = **one or more frames**. Each frame:

```
0xE1 | len(LSB) | len(MSB) | type | payload…
       └── len = whole frame incl. these 4 header bytes; 4 ≤ len ≤ 512 ──┘
```

Replies go back to the datagram's source address/port; **each peer (addr+port)
keeps its own mode + vocoder state** (`struct peer`, `MAX_PEERS = 16`, LRU
eviction — `src/main.c:30-120`). A frame must complete within **30 ms** or it is
NAK'd and dropped (`FRAME_TIMEOUT_MS`, `src/protocol.c:265-275`).

Command/type bytes (`src/protocol.h`): `0x00` GET_VERSION, `0x01`
GET_CAPABILITIES, `0x02` SET_MODE, `0x03` ACK, `0x04` NAK, `0x05` DATA, and WPSD's
own stick-control set `0x10` STICK_OPEN, `0x11` STICK_CLOSE, `0x12` STICK_STATUS,
`0x13` STICK_TEST. NAK reasons mirror the DVSI hardware (`0x00` unknown cmd, `0x02`
bad mode, `0x03` no mode, `0x04` bad data/length, `0x06` codec failure).
**observed.**

`STICK_OPEN` path handling validates input: the path must start with `/dev/` and
must not contain `..`, else `NAK 0x04` (`src/protocol.c:122-125`) — a small but
real guard, given the dashboard supplies the device path. **observed.**

---

## 5. Inputs / outputs & dependencies *(observed)*

**Inputs**
- UDP control/DATA frames on `127.0.0.1:3334` (from CrossMode and `wpsd`).
- Optional **USB-serial AMBE stick** (DVSI AMBE-3000), opened at the `/dev/tty…`
  path + baud handed over via `STICK_OPEN` (`open(O_RDWR|O_NOCTTY|O_NONBLOCK|
  O_CLOEXEC)` + `termios`, `src/stick.c`).
- CLI: `--listen`, `--port`, `--debug`, `--version`, `--help`.

**Outputs**
- UDP reply datagrams (transcoded DATA, ACK/NAK, version/caps, stick status/test).
- Serial writes to the AMBE stick (DVSI packets).
- Log lines to **stderr → journal** (`SyslogIdentifier=wpsd-vocoder`). **Writes no
  files** (README:153; confirmed — no file-open calls beyond the serial device).

**Mode / frame table** (`src/session.h`, `src/formats.h`; 20 ms per frame):

| Mode | id | bytes | codec path |
|---|---|---|---|
| D-Star | 0x01 | 9 | AMBE → **stick only** |
| DMR/NXDN | 0x02 | 9 | AMBE+2 → **stick only** |
| YSF DN | 0x03 | 13 | AMBE+2 (via DMR frame) → **stick only** |
| IMBE | 0x04 | 11 | **software** (mbelib-neo) |
| IMBE FEC | 0x05 | 18 | **software** (mbelib-neo + Golay/Hamming) |
| Codec2 3200 | 0x06 | 8 | **software** (libcodec2) |
| PCM | 0xFF | 320 | 160×s16le @ 8 kHz |

All 49 input/output mode pairs are accepted; AMBE-needing pairs NAK `0x06` with no
stick. (Scaling detail: Codec2 PCM is multiplied by 8 in / divided by 6 out, to
match the level DVSI chips use — `src/session.c:262-311`.)

**Dependencies**
- Dynamic: `libc`, `libm` only.
- Static: mbelib-neo `v2.6.8` (+PFFFT fork) for IMBE; codec2 `1.2.0` for Codec2
  3200 — both built from pinned commits, **AMBE & TETRA sources stripped**.
- Toolchain/platform: C11 + POSIX (`getaddrinfo`, `ppoll`, `termios`,
  `clock_gettime`); builds on Debian arm64/armhf and x86-64 (NEON/SSE where
  available, portable C on armhf). SIGTERM/SIGINT clean shutdown. **observed.**

**Size/shape**: ~414 KB stripped ELF; source ~184 KB / 20 files; single process,
single UDP socket, up to 16 concurrent peer states; `-O2` release build. Test
harness (`wpsd-vocoder-test`, `make check` under ASan/UBSan) ships in source but
the hardened image installs only the two programs. **observed.**

---

## 6. Claims flagged OPEN

- **§3.4 IMBE patent posture** — the shipped source addresses only the AMBE patent;
  it is silent on IMBE (implemented in software via mbelib-neo). Whether this relies
  on IMBE-patent expiry is not stated in-tree. **open.**
- **Runtime behaviour not verified** — binary never executed per the legal/safety
  rules; all behaviour above is read from source + confirmed by matching binary
  strings/symbols and the systemd/config files, not from a live capture. The 30 ms
  timeout, per-peer eviction, and scaling constants are **observed in source** but
  **not runtime-confirmed**. **open (low residual risk).**

---

### Cross-references
- **doc 03 — The Vocoder**: this doc closes its *open* wire-protocol/port item
  (UDP, 0xE1 framing, default 3334) and confirms its "native C, libc+libm only".
- **doc 22 §2 — Audio / vocoder**: confirms and details the software-vs-hardware
  split, the UDP 3334 path, and the `vocoder.Client` / `ambe.Manager` wiring.
