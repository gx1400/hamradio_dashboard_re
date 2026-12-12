# 08 — Case Study: License-Enforcement Architecture & RE Tradeoffs

A **learning** doc: using WPSD Palisade as a real-world example to understand how
software-protection systems are architected, the tradeoffs behind each choice,
and how those choices map to a Ghidra/static reverse-engineering workflow. This
is defensive/architectural study — understanding *how and why*, not defeating it.
"**Observed**" = seen in WPSD's binary; otherwise general principle.

## 1. Protection patterns and their tradeoffs

Each design decision is a point on a security ↔ usability ↔ maintainability curve.

| Pattern (WPSD choice, observed) | Buys | Costs / tradeoff |
|---|---|---|
| Short-lived entitlement + ~hourly phone-home (vs. perpetual offline key) | Real-time revocation, anti-sharing, telemetry | Needs connectivity; privacy; vendor-server outage risk → must add a grace window |
| Device-bound key (Ed25519 from hardware IDs) | License can't be copied to another device | HW change breaks license; the device key becomes an extraction target |
| Asymmetric signatures + embedded **public** key (vs. symmetric/HMAC secret) | Reading the binary can't forge licenses (no private key present) | One logical trust anchor → swapping the embedded key is the obvious attack; must be paired with more checks |
| Signed supply chain: entitlement, OS layers, host-file index, console-key index each signed | No single chokepoint; one defeated check doesn't cascade | Key-management complexity; more code; more legitimate-breakage paths |
| Revocation lists (license *and* release keys) | Kill compromised keys without new firmware | Only effective if devices receive the list (distribution problem) |
| Integrity self-check/repair + signed A/B layers | Tamper detection + auto-revert; safe atomic updates | Complexity; reliability features doing double duty as anti-tamper |
| Graceful trial degradation (`customTrial` harness) | Features expire cleanly, not hard crashes | More state; the harness itself is attack surface |

**Meta-point — attacker economics:** no scheme is unbreakable. The goal is to make
attacker cost (skill × time × fragility across updates) exceed the benefit.
Defense-in-depth is an economics play, not a perfection claim.

Two principles this example teaches:
- **Kerckhoffs's principle:** security must rest on the secrecy of the *key*, not
  the algorithm. WPSD stays sound even though the whole binary is readable, because
  forging needs the private key. This is *why* asymmetric crypto beats "secret sauce."
- **Single chokepoint vs. distributed checks:** a lone `if licenseValid()` is a
  one-instruction defeat; chaining independent signed checks and inlining them
  turns a 5-minute patch into a project. WPSD leans distributed.

## 2. The reverse-engineering side (Ghidra)

Defender choices map directly to analyst effort.

- **Core Ghidra loop:** strings → xrefs to a string of interest → the function
  using it → decompile to C-like pseudocode → read control flow → rename/annotate
  → pivot via more xrefs. To *understand* a protection you read the verification
  routine and ask: one function or many? what does it gate? what happens on failure?
- **Ghidra gives:** disassembly (linear + function graph), a decompiler, xrefs,
  struct/type reconstruction, symbol recovery, scripting (headless + Python/Java).
- **Why Go binaries are a distinct challenge** (developer's easy-deploy choice =
  analyst's pain):
  - one big statically-linked blob (no shared-lib triage);
  - goroutines + interface/method-table dispatch → many **indirect/computed calls**
    the decompiler can't resolve statically;
  - non-C calling convention + large runtime;
  - usually stripped of `.symtab` — **but `.gopclntab` survives** and holds every
    function name (this is what mapped WPSD's `handleLicense*`, `release.Entitlement`
    with no decompiler). **GoReSym** / **redress** parse `pclntab`/`moduledata` to
    re-inject names and types into Ghidra — the biggest QoL win for Go RE.
- **Static vs. dynamic:** static = safe, full coverage, but you reason about
  unobserved code; dynamic (Frida/gdb/emulation) = real values, instantly resolves
  indirect calls, but you must *run* it — and WPSD phones home, so you'd
  network-isolate/sandbox. Mature workflow alternates: static to map, dynamic to confirm.
- **Anti-analysis a system *could* add (WPSD mostly doesn't — itself a choice):**
  string/control-flow obfuscation, packing, anti-debug, white-box crypto,
  time-bombs, and deliberately inlining/duplicating checks so there's no single
  target. Each raises analyst cost *and* the developer's own debug/breakage cost;
  heavy obfuscation also clashes with shipping GPL components openly. WPSD's bet:
  clean architecture + key secrecy + distributed signed checks, not obfuscation.

## 3. A concrete, legitimate Ghidra exercise
With the `retool/` container (Ghidra + GoReSym) up, a good first exercise is to
**locate** (not modify) the verification routine:
1. Import `extracted/wpsd`; run GoReSym and load the symbols into Ghidra.
2. Jump to the `release`-package verify function
   (`func([]byte,[]byte,release.PublicKey,…) (*release.Entitlement,error)`).
3. Decompile it; read how it checks signature, device key, seq, expiry.
4. Follow its **xrefs** to see how many independent call sites exist and what each
   gates — directly visualizing the single-chokepoint-vs-distributed tradeoff.

This drills the full static-RE loop on a real, well-architected binary without
touching protection. Dynamic follow-up (in an isolated sandbox) would be to
observe the same function's arguments at runtime to resolve what static analysis
left as indirect calls.

## Related docs
- `06 - Licensing & Phone-Home.md` — WPSD's actual licensing mechanism + tamper-resistance analysis.
- `07 - Security & Auth Observations.md` — broader auth/security posture.
- `../retool/README.md` — the RE-toolbox container (binutils-aarch64, radare2, GoReSym, redress, optional Ghidra).
