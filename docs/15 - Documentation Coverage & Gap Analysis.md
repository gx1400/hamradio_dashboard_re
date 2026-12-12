# 15 — Documentation Coverage & Gap Analysis

Comparison of our reverse-engineering docs against the device's **own embedded
User Guide** — the vendor's authoritative feature inventory — to find features
the guide documents that our docs **miss or cover only partially**.

**Source:** the embedded Sphinx HTML guide at
`wpsd/etc/guide/<hash>/` (build commit `a30d0f82…`, published 2026-12-11,
**51,533 files** incl. ~47k `i18n/` translations across ~34 locales + per-field
`help/<locale>/` snippets). English content = **~60 topic pages** under
`dashboard / modes / radio / system / reference / troubleshooting`. Pages are
gzipped HTML; read locally, not shipped in the public repo. This is a coverage
gap in **our** docs — the features themselves are real (documented by WPSD).

## Coverage matrix
| Guide area | Our coverage |
|---|---|
| Dashboard / Now-Last Heard, live | doc 13/14 — **partial** (missing: PWA install, tour, side panel, top-bar notices) |
| Digital modes DMR/YSF/D-Star/P25/NXDN/M17/POCSAG/APRS | doc 13/14 — **covered** |
| **Crossings** (cross-mode bridging) | **GAP** |
| Profiles + Schedule | doc 14 — **covered** |
| **Roll Call** (net directory/check-in) | **GAP** (only mentioned in passing) |
| Updates (WPSD releases) | doc 14 — **partial** (OS-updates stream not split out) |
| Modem firmware | doc 14 — covered; **calibration/level-setup** GAP |
| Backup & Restore | doc 14 — covered; **Preview Backup** + **Migration** GAP |
| People / Roles / tokens | doc 14 — covered; **audit ("who did what")** GAP |
| Security & Keys | doc 7/14 — **covered** |
| Integrations / MQTT / Monitoring | doc 10/14 — **covered** |
| RF Remote Control | doc 14 — **covered** |
| Support / diagnostics | doc 10/14 — **covered** |
| Host files / licensing / "What this device sends" | doc 6/10 — **covered** (guide corroborates) |
| Displays (Nextion/HDMI/DSI/SPI) | doc 13 — **partial** |
| **Access Control** (who may use it on air) | **GAP** |
| **Custom Settings** (raw override + auto-rollback) | **GAP** |
| **DMR Dial Plan** / **DMRGateway Rewrite Rules** | **GAP** |
| **Reflector Relink** | **GAP** |
| **Logs** (viewer + archive) | **GAP** |
| **Repeater mode** | **partial** (duplex only) |
| **Command Line (`wpsd`)** | **GAP** (CLI parity only mentioned) |
| Owner **Alerts** | **GAP** |
| Device **Reset — three levels** | **partial** (had it as one destructive reset) |
| Power (restart/shutdown) | **GAP** (minor) |

## Gaps — features to add (with accurate descriptions)
Prioritised; each cites the guide page.

### Major (net-new features)
1. **Crossings — cross-mode bridging** (`modes/crossings`). Any mode can reach any
   other (DMR↔D-Star↔YSF↔P25↔NXDN↔M17). Some crossings need an **AMBE stick**
   (e.g. DVMEGA DVstick 30) for transcoding; others are transcode-free. UI is a
   grid with talkgroup ranges and DG-IDs. Backends: `ambe`, `xmode`, `vocoder`,
   `cast`. → add to doc 13/14.
2. **Roll Call** (`rollcall`). A shared **directory of on-air nets** maintained by
   license owners: when each net meets *in your time zone*, where it's bridged on
   every mode, and whether your device can join as configured. Check-in from the
   dashboard; nets added/edited from the dashboard or `account.wpsd.radio`; feeds
   the profile scheduler. Has a "what it sends" privacy note. → new feature section.
3. **Owner Alerts** (`system/alerts`). Device-health alerts via **email / phone or
   web push / Discord or Slack**, with **quiet hours**. Configured at
   **account.wpsd.radio** (not on the device) and **sent from WPSD's servers**, so
   you're notified even when the device is offline. → add to doc 10 (egress) + feature.
4. **Access Control** (`radio/access_control`). Who may key up the hotspot over the
   air — private use, additional allow-listed IDs, "devices for other people".
   Radio › Access Control (Advanced). → security/feature doc.
5. **Custom Settings** (`radio/custom_settings`). User-added raw lines in a radio
   program's INI that have no dashboard field, applied safely with **automatic
   rollback if they break the service**. Distinct from Custom Hosts. → doc 12/14.

### Moderate
6. **DMR Dial Plan** (`radio/dial_plan`) — one codeplug reaches every network via a
   leading per-network digit; dialing shortcuts; exportable radio contacts; ties to
   DMRGateway rules.
7. **DMRGateway Rewrite Rules** (`reference/dmr_rewrite_rules`) — user-editable
   rewrite rules beyond the automatic TG-rewrite.
8. **Reflector Relink** (`radio/relink`) — auto-reconnect to startup reflectors/
   rooms/static TGs that were absent (dropped from host lists) when gateways started.
9. **Logs** (`system/logs`) — live **Viewer** + **Archive** (retention) per program;
   backend `logarchive`.
10. **Preview Your Backup** (`preview`) — inspect a WPSD/Pi-Star/WPSD-Classic backup
    (incl. encrypted, prompts for passphrase) to see what a restore would carry,
    before buying a license or writing a card; backend `backup.Peek`.
11. **Moving / Migration** (`moving`, `install`) — the Pi-Star / WPSD-Classic →
    Palisade path (backup old → preview → write card with **WPSD Card Maker** →
    bring settings across).
12. **Command Line — `wpsd`** (`reference/command_line`) — full CLI mirroring
    dashboard actions (profile switch, link a reflector, nightly backup) for scripts;
    includes a WPSD-Classic command mapping.
13. **Repeater mode** (`radio/repeater`) — auto-detected from **repeater modem
    firmware** (no switch); repeater-specific ID, timers, levels, radio link, access.
14. **Modem Calibration / Level Setup** (`radio/calibration`, `radio/level_setup`) —
    guided per-mode offset + RX/TX level calibration wizard (separate from flashing).
15. **Device Reset — three levels** (`system/device_reset`) — give up ownership /
    reset radio settings / full wipe-to-image, each showing a pre-diff of what goes
    and stays. *(Correct doc 14 §15, which treated reset as a single action.)*

### Minor / corrections
16. **Guided Setup is 7 explicit steps** (`guided_setup`): 1 Station · 2 Modem ·
    3 **Display** · 4 Digital Voice · 5 **WPSD Live** · 6 **Review & Apply** ·
    7 Calibrate (optional). *(Correct doc 14 §1 — it missed Display, WPSD Live,
    Review & Apply, Calibrate.)*
17. **OS updates vs WPSD releases** (`system/updates`) — two distinct update streams.
18. **People — "Who did what"** (`system/people`) — a per-user **audit trail**.
19. **Dashboard** (`dashboard`) — **Install as an app (PWA)**, a guided **tour**, the
    side panel, and the **top-bar notice** system.
20. **Power** (`system/power`) — Reboot / Power off from the dashboard.

## Cross-cutting findings from the guide
- **Basic vs Advanced view mode** — the dashboard hides "Advanced" pages in Basic
  mode (search still finds them). Not previously documented; affects every workflow.
  → note in doc 13/14.
- **Some features live on `account.wpsd.radio`**, not the device: Owner Alerts
  setup, Roll Call net editing, license/account management. → relevant to doc 10/12.
- The guide's own **"What This Device Sends"** page (`system/device_sends`, "four
  groups, everything optional") independently **corroborates doc 10's** egress
  analysis — useful external validation that our findings match the vendor's
  disclosure.

## Suggested next pass
Fold gaps 1–5 (Crossings, Roll Call, Alerts, Access Control, Custom Settings) into
docs 13/14 and the egress doc; apply corrections 15–16; the rest are short
additions. All are documentable from the guide pages already extracted locally.

## Cross-references
`13 - Frontend Features & Design`, `14 - Frontend Workflows & User Interactions`,
`10 - External API Calls & Data Egress`, `12 - Backend Design & Architecture`.


---
## Update — gaps resolved
Gaps 1–15 were turned into decompile targets and confirmed in the binary; see
**`16 - Feature Deep-Dives (from decompilation)`**. Corrections applied:
Device Reset = three levels; Guided Setup = seven steps. New egress channels
(Owner Alerts, Roll Call) added to doc 10.
