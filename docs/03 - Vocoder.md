# 03 — The Vocoder (`wpsd-vocoder`)

**Question: what is the vocoder and what is it based on? — Answered (static).**

## What it is
`/opt/wpsd/bin/wpsd-vocoder` — a **native C/C++** ELF (414 KB, arm64, PIE, stripped, dynamically linked against only `libc.so.6` + `libm.so.6`). **Not** a Go binary (no Go build-info; confirmed by `inspect_go_binary`). Internal version string `wpsd-vocoder 2026.11.1`. **Observed.**

Runs as its own systemd service (`wpsd-vocoder.service`). CLI usage string:
```
Usage: wpsd-vocoder [--listen ADDRESS] [--port PORT] [--debug]
```
→ it is a **network server** (listens on an address/port); other WPSD processes connect to it to encode/decode digital-voice frames. **Observed** (usage string) + **inferred** (role as a shared vocoding service, analogous to AMBEserver/md380-emu).

## What it's based on
From `/opt/wpsd/share/licenses/` the vocoder bundles **`codec2`, `mbelib-neo`, `pffft`** (and `mbelib-neo` itself references PFFFT). Because the binary dynamically links only libc/libm, those codec libraries are **statically linked in**. **Observed** (license dirs + dynamic-link list) → **strong inference** on static linking.

Codec markers in the binary strings (**observed**):
- `Codec2 3200` — **Codec 2** at 3200 bps → **M17** digital voice.
- `IMBE FEC` — **IMBE** (Improvement Multi-Band Excitation) → **P25** voice, decoded in software via mbelib-neo.
- AMBE handling (see below) → **AMBE+2** for DMR / System Fusion / NXDN, and **AMBE** for D-Star.

## Hardware stick + software fallback
Strings show it supports a **hardware AMBE dongle** (e.g. DVstick/ThumbDV) *and* falls back to software:
- `AMBE stick %s: %s %s at %u baud; D-Star and AMBE+2 are coded on it` — uses the hardware chip when present.
- `AMBE stick %s handed back; voice is coded in software` — releases the stick and vocodes in software.
- `AMBE stick %s: %s; D-Star and AMBE+2 stop until it is back` / `no AMBE chip answers` — handles unplug/no-chip.

**Interpretation (strong inference):** the proprietary AMBE/AMBE+2 codecs (DMR/YSF/NXDN/D-Star) run on a hardware dongle if one is attached; otherwise WPSD vocodes them in software. Codec 2 (M17) and IMBE (P25) are always software. This matches the license set: `mbelib-neo` is the clean-room MBE decoder used for AMBE/IMBE, `codec2` for M17, `pffft` the FFT backend. **Observed markers; inferred mapping.**

The web layer exposes this at `/api/v1/ambe/stick` and `ambe.*` schemas (`ambe.Info`, `ambe.Status`, `ambe.StickStatus`, `ambe.TestResult`), and an "air test" feature (`/api/v1/airtest/*`) — consistent with a vocoder self-test.

## Open
- Exact wire protocol between `wpsd`/gateways and `wpsd-vocoder` (TCP framing, which port by default) — needs decompilation or runtime observation. **Open.**
- Whether software AMBE+2 decode (not just decode) is actually enabled, and any licensing gate around it — **open**.


## Wire protocol (Phase 1, observed)
CLI/usage strings resolve the earlier open question:
- `--listen ADDRESS  address to listen on (default 127.0.0.1)`
- `--port PORT       UDP port to listen on (default 3334)`
- `%s listening on %s port %s`; frame-based: `%s: bad frame length %u`,
  `%s: frame not completed in time`.

So `wpsd-vocoder` is a **localhost UDP server on port 3334** (loopback by
default), speaking a length-framed packet protocol — analogous to AMBEServer but
UDP. Gateways/`MMDVM-Host` send voice frames to it for software (or hardware-stick)
vocoding. Only `libc`/`libm` are dynamically linked; codec2/mbelib-neo/pffft are
static. **Observed.**
