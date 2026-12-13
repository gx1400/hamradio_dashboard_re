# 32 — MMDVM Upstream Patches (WPSD modifications over open source)

The MMDVM digital-voice stack (MMDVMHost, the mode gateways, the cross-mode
transcoder, the OLED display driver, the vocoder libraries) is **open source**,
almost all of it **GPL-2.0** by Jonathan Naylor **G4KLX**, the **M17 Project**,
and others. WPSD builds its own patched forks of these on top of pinned upstream
commits. For GPL compliance, the image ships WPSD's modifications as unified
**`.diff` files** in **`/opt/wpsd/share/sources/`**, together with a manifest
(`SOURCES.tsv`) naming the upstream repo, exact base commit, and build command
for each component.

This doc catalogs those patches. The `.diff` files themselves are published,
unmodified-as-shipped, in this repo under **[`mmdvm-patches/`](../mmdvm-patches/)**
(linked per-row below). They are redistributed here under the same GPL terms as
their upstreams — see `mmdvm-patches/README.md`. `observed` throughout: every
figure below is computed from the actual shipped diff; provenance is quoted
verbatim from `SOURCES.tsv`.

> This is open-source GPL source that the vendor already distributes on every
> device. Nothing here is decompiled, proprietary, or a bypass — it is the
> vendor's own published source delta, re-hosted for study.

## Provenance (from `SOURCES.tsv`)
| Component | Upstream repo | Base commit | Build | Patch |
|---|---|---|---|---|
| MMDVM-Host | github.com/g4klx/MMDVM-Host | `84afb182` | `make` | [MMDVM-Host.diff](../mmdvm-patches/MMDVM-Host.diff) |
| MMDVM-CrossMode | github.com/g4klx/MMDVM-CrossMode | `afdbbea2` | `make` | [MMDVM-CrossMode.diff](../mmdvm-patches/MMDVM-CrossMode.diff) |
| DMRGateway | github.com/g4klx/DMRGateway | `dba831cc` | `make` | [DMRGateway.diff](../mmdvm-patches/DMRGateway.diff) |
| YSFClients | github.com/g4klx/YSFClients | `b709e418` | `make` | [YSFClients.diff](../mmdvm-patches/YSFClients.diff) |
| P25Clients | github.com/g4klx/P25Clients | `9893f49d` | `make` | [P25Clients.diff](../mmdvm-patches/P25Clients.diff) |
| NXDNClients | github.com/g4klx/NXDNClients | `4286c0a8` | `make` | [NXDNClients.diff](../mmdvm-patches/NXDNClients.diff) |
| M17Gateway | github.com/M17-Project/M17Gateway | `fffe8050` | `make` | [M17Gateway.diff](../mmdvm-patches/M17Gateway.diff) |
| DStarGateway | github.com/g4klx/DStarGateway | `03b16eaa` | `make USE_GPSD=1` | [DStarGateway.diff](../mmdvm-patches/DStarGateway.diff) |
| DAPNETGateway | github.com/g4klx/DAPNETGateway | `d4ecd403` | `make` | [DAPNETGateway.diff](../mmdvm-patches/DAPNETGateway.diff) |
| APRSGateway | github.com/g4klx/APRSGateway | `1421dbee` | `make` | [APRSGateway.diff](../mmdvm-patches/APRSGateway.diff) |
| Display-Driver | github.com/g4klx/Display-Driver | `478ba911` | `make … -DUSE_OLED …` | [Display-Driver.diff](../mmdvm-patches/Display-Driver.diff) |
| mbelib-neo | github.com/arancormonk/mbelib-neo | `75544c96` | into wpsd-vocoder | [mbelib-neo.diff](../mmdvm-patches/mbelib-neo.diff) |

Also shipped in `/opt/wpsd/share/sources/` but **not patched** (clean upstream,
or shipped as a full tarball): `pffft` (`80b9c013`), `codec2` (`06d4c11e`),
`WiringPi` v3.20 (`31f49ecd`), `ArduiPi_OLED` (tarball), and `wpsd-vocoder`
(first-party, full source tarball — see **doc 30**).

## Diffstat (computed from the shipped diffs)
| Patch | Files | New files | +added | −removed | Hunks | What it changes |
|---|---:|---:|---:|---:|---:|---|
| MMDVM-Host.diff | 47 | 17 | 6615 | 73 | 245 | Large feature layer on MMDVMHost: adds a full **M17** mode (`M17CRC/Control/Convolution/LSF/Network/Utils`), front-panel **`Lights`**, `Conf`/`Defines` options, host wiring. Near-zero deletions = additive. |
| MMDVM-CrossMode.diff | 22 | 5 | 3179 | 214 | 172 | The cross-mode **transcoder bridge**: adds **MQTT** (`MQTTConnection`), `MetaData`, `ReflectorLinks`, `schema.json`, `Transcoder`/`TranscoderDefines`, `Version`. This is the client that drives `wpsd-vocoder` on UDP 3334 (doc 30). |
| Display-Driver.diff | 25 | 0 | 1761 | 375 | 128 | OLED/HD44780/PCF8574 display driver with MQTT + WiringPi/ArduiPi integration and WPSD theming. |
| M17Gateway.diff | 17 | 3 | 810 | 320 | 62 | M17 reflector-gateway changes (config, networking, WPSD integration). |
| DStarGateway.diff | 9 | 0 | 64 | 14 | 11 | D-Star gateway build/config wiring (`USE_GPSD=1`). |
| YSFClients.diff | 9 | 0 | 35 | 29 | 17 | YSF gateway/parrot config + integration tweaks. |
| DMRGateway.diff | 7 | 0 | 31 | 10 | 12 | DMR network routing/config integration. |
| NXDNClients.diff | 6 | 0 | 19 | 17 | 10 | NXDN gateway config/integration. |
| P25Clients.diff | 4 | 0 | 14 | 13 | 7 | P25 gateway config/integration. |
| APRSGateway.diff | 1 | 0 | 1 | 1 | 1 | One-line build/path tweak. |
| DAPNETGateway.diff | 1 | 0 | 1 | 1 | 1 | One-line build/path tweak. |
| mbelib-neo.diff | — | 0 | 0 | 16869 | 36 | **Deletion-only**: strips mbelib-neo's **AMBE codec (`src/ambe`) and TETRA** source before build — the patent-avoidance mechanism (doc 30). No code added. |

## Notable observations
- **MMDVM-Host and MMDVM-CrossMode are the substantive forks** (≈6.6k and ≈3.2k
  added lines). The rest of the gateways are light integration/config deltas.
- **M17 is a first-class add** in both MMDVMHost and CrossMode (whole M17 source
  files are new), consistent with WPSD exposing M17 as a supported mode.
- **MQTT threads through the stack** (CrossMode, Display-Driver) — the on-box
  `127.0.0.1` MQTT bus (doc 21) is how these C++ components talk to the Go
  dashboard, not a bolt-on.
- **The mbelib-neo patch is purely subtractive** — it removes the patented AMBE
  and TETRA codecs rather than adding anything, matching the vocoder's
  "no AMBE in software" posture (doc 30). Patent avoidance is enforced in the
  build, visible as a shipped diff.

## Reproduce
For any row: `git clone <repo>`, `git checkout <commit>`, `git apply
mmdvm-patches/<name>.diff`, then build with the listed command. The diffs apply
against the exact pinned commit in the provenance table.

## Licensing
These patches are derivative works of their GPL-2.0 upstreams and are therefore
GPL-2.0 themselves. Each component's upstream `LICENCE`/`LICENSE` ships under
`/opt/wpsd/share/licenses/<component>/`. Copyright of the upstream code is held by
G4KLX / the M17 Project / respective authors; the WPSD modifications are by Chip
Cuccio (W0CHP). Re-hosted here under GPL-2.0 for study and reproducibility.
