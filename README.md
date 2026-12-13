# Ham Radio Dashboard — Reverse-Engineering Study

Documentation from a **static reverse-engineering study** of the firmware image
for a commercial amateur-radio digital-voice **hotspot/repeater dashboard**
(WPSD Palisade). The goal is to understand **how the system is architected and
what trade-offs it makes** — its backend design, web dashboard, licensing /
"phone-home" mechanism, external network calls, and data-collection/privacy
behavior — as a learning exercise in security research and Ghidra workflow.

## Scope & ethics
- **Static analysis only** of a **legally obtained** firmware image. Nothing was
  executed; binaries were read, never run.
- **Understanding, not circumvention.** This project documents *how* protections
  (license signing, update integrity) work and the design trade-offs behind them.
  It does **not** provide, and will not accept, a crack, bypass, or patch recipe.
- **No vendor code is published here.** This repository contains **only original
  analysis writing**. It intentionally excludes:
  - the vendor firmware image and the extracted `wpsd` binary,
  - full decompiler (Ghidra) output / decompiled source,
  - the carved vendor API specification and embedded assets.
  Short illustrative snippets (a few lines of pseudocode, a struct shape, a
  config line, observed strings) appear where they aid understanding. Function
  **names and addresses** are listed so other researchers can reproduce the
  findings in their **own** Ghidra against their **own** copy of the image.
- **One deliberate exception — [`mmdvm-patches/`](mmdvm-patches/).** The MMDVM
  radio stack (MMDVMHost, the mode gateways, the cross-mode transcoder, the OLED
  driver, the codec libs) is **open source, GPL-2.0**. WPSD ships its source
  modifications as `.diff` files on-device (`/opt/wpsd/share/sources/`) for GPL
  compliance. Those GPL diffs are re-hosted, unmodified, in `mmdvm-patches/` with
  provenance and licensing — GPL explicitly permits redistributing source. This
  is **not** vendor proprietary code and is distinct from the exclusions above;
  see `docs/32 - MMDVM Upstream Patches.md`.
- **Not affiliated** with the vendor. All trademarks belong to their owners. The
  underlying MMDVM radio stack is largely open source (GPL); this study concerns
  the proprietary control-plane layered on top.

## How findings are labeled
Claims are tagged **observed** (seen directly in strings/types/decompilation),
**inferred** (reasoned from evidence, confidence noted), or **open** (not yet
confirmed). References like `re-out/decomp/…` point to the author's local
analysis workspace and are **not** included in this repo.

## Contents
| Doc | Topic |
|---|---|
| [00 — Overview & Index](docs/00%20-%20Overview%20%26%20Index.md) | Orientation |
| [01 — Methodology](docs/01%20-%20Methodology.md) | Tools & approach (GoReSym, Ghidra headless, carving) |
| [02 — Architecture & Dependencies](docs/02%20-%20Architecture%20%26%20Dependencies.md) | Image layout, partitions, A/B updates |
| [03 — Vocoder](docs/03%20-%20Vocoder.md) | AMBE/vocoder notes |
| [04 — API Surface](docs/04%20-%20API%20Surface.md) | REST API shape (see also `endpoints.md`) |
| [05 — Open Questions & Phase 1 Plan](docs/05%20-%20Open%20Questions%20%26%20Phase%201%20Plan.md) | Research plan |
| [06 — Licensing & Phone-Home](docs/06%20-%20Licensing%20%26%20Phone-Home.md) | License storage, verification, tamper-resistance |
| [07 — Security & Auth Observations](docs/07%20-%20Security%20%26%20Auth%20Observations.md) | Auth model, posture |
| [08 — Case Study: Protection Architecture & RE Trade-offs](docs/08%20-%20Case%20Study%20-%20Protection%20Architecture%20%26%20RE%20Tradeoffs.md) | Design patterns & trade-offs |
| [09 — License & Auth Function Index](docs/09%20-%20License%20%26%20Auth%20Function%20Index%20%28GoReSym%29.md) | Name→address map (symbols, no code) |
| [10 — External API Calls & Data Egress](docs/10%20-%20External%20API%20Calls%20%26%20Data%20Egress.md) | Every external call, payloads, auth, privacy |
| [11 — License & Auth Walkthrough (Ghidra)](docs/11%20-%20License%20%26%20Auth%20Walkthrough%20%28Ghidra%29.md) | Guided Ghidra tour (addresses + steps) |
| [12 — Backend Design & Architecture](docs/12%20-%20Backend%20Design%20%26%20Architecture.md) | Go monolith, data model, supervision |
| [13 — Frontend Features & Design](docs/13%20-%20Frontend%20Features%20%26%20Design.md) | Dashboard stack, design, feature map |
| [14 — Frontend Workflows & User Interactions](docs/14%20-%20Frontend%20Workflows%20%26%20User%20Interactions.md) | Task flows: setup, updates, backup, users, RF remote |
| [15 — Documentation Coverage & Gap Analysis](docs/15%20-%20Documentation%20Coverage%20%26%20Gap%20Analysis.md) | Our docs vs the embedded User Guide; feature gaps |
| [16 — Feature Deep-Dives (from decompilation)](docs/16%20-%20Feature%20Deep-Dives%20%28from%20decompilation%29.md) | Crossings, Roll Call, Alerts, Access Control, Custom Settings, Dial Plan, Relink, Logs, Migration, Repeater, Calibration, Reset |
| [17 — Phase 2: Open Gaps & Investigation Backlog](docs/17%20-%20Phase%202%20-%20Open%20Gaps%20%26%20Investigation%20Backlog.md) | Remaining FE/BE gaps + interface-disclosure audit |
| [18 — Embedded Agent-Instruction & Injection Audit](docs/18%20-%20Embedded%20Agent-Instruction%20%26%20Injection%20Audit.md) | Prompt-injection / hidden-instruction sweep of the package |
| [19 — Security Deep-Dives](docs/19%20-%20Security%20Deep-Dives%20%28pprof%2C%20Secrets%2C%20Helper%20IPC%2C%20Trust%20Root%2C%20Integrity%29.md) | pprof unauth, secrets-at-rest, helper IPC, trust root, integrity |
| [20 — Embedded Weak-Password List](docs/20%20-%20Embedded%20Weak-Password%20List.md) | Storage, use, and public-corpus provenance of the password blocklist |
| [21 — Security Deep-Dives II](docs/21%20-%20Security%20Deep-Dives%20%28TLS%20Issuance%2C%20MQTT%2C%20Network%20%26%20NAT%29.md) | TLS CSR-broker, MQTT roles, netsetup + NAT port-mapping |
| [22 — Security Deep-Dives III](docs/22%20-%20Security%20Deep-Dives%20%28Discovery-GeoIP%2C%20Audio%2C%20Supervision-Audit%29.md) | Discovery/GeoIP egress, audio/vocoder, watchdog + peoplelog audit |
| [23 — Security Deep-Dives IV](docs/23%20-%20Security%20Deep-Dives%20%28Screens%2C%20SPA%20Frontend%2C%20Helper%20Server%29.md) | Screens, Svelte SPA + live protocol, wpsd-helper trust boundary |
| [24 — Release Baseline & Changelog Procedure](docs/24%20-%20Release%20Baseline%20%26%20Decompile-Based%20Changelog%20Procedure.md) | Version fingerprint + repeatable cross-release diff tooling |
| [25 — Technology Stack & Frameworks](docs/25%20-%20Technology%20Stack%20%26%20Frameworks.md) | Consolidated, version-pinned frontend/backend frameworks + dependency stack |

## License
Documentation is licensed **CC BY 4.0**. It describes third-party software but
contains no third-party source or binaries.
