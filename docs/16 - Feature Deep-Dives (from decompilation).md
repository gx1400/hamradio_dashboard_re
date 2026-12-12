# 16 — Feature Deep-Dives (from decompilation)

Closes the gaps from doc 15 by confirming each feature in the binary. Method:
GoReSym package/type maps + Ghidra decompilation of the handler/service functions
(`re-out/decomp/`, 111 targets) + rodata endpoints/strings, cross-checked against
the embedded User Guide. **observed / inferred** labelled. No decompiled code is
reproduced here (function names, addresses, types, endpoints and short strings
only), per repo policy.

---

## 1. Crossings (cross-mode) *(pkg `ambe`, `xmode`, `vocoder`, `cast`)*
**What:** bridge a radio in one mode onto another mode's network — any of
D-Star/DMR/YSF/P25/NXDN/M17 to any other. Some pairings need **hardware
transcoding via an AMBE stick** (DVMEGA DVstick 30 / `MMDVM_HS_AMBE`); others are
transcode-free.
**Architecture:** `ambe.(*Manager)` runs a local **vocoder server**
(`serve`/`toClients`/`fromClients`/`poke`) that owns the AMBE chip; `ambe.(*Watcher)`
scans for the stick (`Scan`/`Rescan`/`Status`, "no AMBE chip answers"). The API
layer wires it up: `handleAMBEStick`/`…Rescan`/`…Test`, `applyCrossMode`,
`crossModeSaving`, `stickVocoderConn`, `dialCrossings`. Cross-mode routing runs as
the `mmdvm-crossmode.service` (seen in service strings), configured by
`configstore` from the grid of mappings.
**Workflow:** plug in stick (if needed) → Crossings grid → map mode↔mode with
talkgroup ranges / DG-IDs → apply → configstore writes the cross-mode config and
(re)starts the service. **Confidence: high** (handlers + ambe server + service all
present).

## 2. Roll Call *(pkg `rollcall`)*
**What:** a **shared directory of on-air nets** maintained by WPSD license owners;
shows when each net meets in your timezone, where it's bridged per mode, and
whether your device can join as configured; plus check-in.
**Architecture:** `rollcall.(*Checker)` is a state machine
(`Run`/`Tick`/`Join`/`Leave`/`Public`/`HandlePublic`/`readDue`/`save`/`Kick`/`Current`/`End`).
Types: `CheckIn{net,name,target,reach,at,start,end,until,link,held}`, `Session`,
`Public{net,name,mode,until}`, `Directory`, `Reminder`, `Link`/`LinkReq`,
`Reach`, `Target`; request body `checkinBody{net,target,until:end|leave,replace,
pause_others}`. API: `/api/v1/rollcall`, `/rollcall/net-first`, `/rollcall/overlaps`,
`/rollcall/reminders`; `startRollCall`, `rollcallWarm`.
**Data flow / egress:** the directory is **WPSD-hosted**; check-ins, "net-first",
favorites and reminder registrations are **sent to WPSD** (new egress; see doc 10
update). Local check-in can **pause other modes** during a net (`pause_others`) and
ties into the profile scheduler. **Confidence: high.**

## 3. Owner Alerts *(pkg `alerts`)* — NEW EGRESS CHANNEL
**What:** device-health alerts (service failed, link down, modem silent) delivered
by **email / phone-web push / Discord or Slack**, with quiet hours.
**Architecture:** `alerts.(*Watcher)` monitors inventory and faults
(`check`/`alive`/`current`/`inventory`/`Queued`/`SetConfig`; `M17Message`,
`SignedIn`, `Restarted`, `Rollback`, `Stopping`). API builders `alertFaults`,
`alertLinks`, `alertModemSilent`, `alertServices`. Config `alerts.Config{on,
kinds[],link_wait,skip_links[],alive,inventory}`; `alerts.Event{id,kind,key,
state,at,detail}`.
**Data flow / egress (observed endpoints):** the device POSTs to **WPSD server
paths** `/v1/alerts/alive` (heartbeat), `/v1/alerts/events`, `/v1/alerts/inventory`,
`/v1/alerts/stopping`, `/v1/alerts/bad` — *not* `/api/v1` (those are the device's
own API). **WPSD servers then fan out** to email/push/Discord/Slack, and apply
quiet hours; alerts are **configured at `account.wpsd.radio`**. Because alerts
originate server-side, you're notified even when the device is offline (missed
heartbeat).
**Transport (confirmed):** `alerts.(*Watcher).send` POSTs via its injected
`alerts.Deps.Call func(ctx, method, path, reqBody, respPtr) (int, error)` — the
signature of the **signed `direct` client's `call`** method. So alert POSTs ride
the same channel as register/report, carrying the `X-WPSD-Key/Signature/Nonce/
Time` headers (doc 10). `Deps` injects only data accessors (`Services`, `Links`,
`Faults`, `ModemSilent`, `Now`, `devstate.Store`) — no home-network data.
**Confidence: high.**

## 4. Access Control (who may key up) *(api `cleanAllowList`/`channelAllowed`, `configstore`)*
**What:** restrict who can use the hotspot over the air. Radio › Access Control
(Advanced).
**Exact config mapping** (verified against the generated INIs on the data
partition, `wpsd/etc/config/`):
- **Private use → `SelfOnly=1`** written under **each enabled mode's section** of
  `MMDVM-Host.ini`: `[D-Star]`, `[DMR]`, `[System Fusion]`, `[P25]`, `[NXDN]`,
  `[M17]` (firmware-enforced — only the configured ID/callsign keys up).
- **Also let in (allow-list)** — extra IDs/callsigns, normalised by
  `api.cleanAllowList`. For **D-Star** it is written to
  `dstargateway.ini [Access Control] WhiteList=`. For modes with **no** gateway
  whitelist (DMR/YSF/P25/NXDN/M17 — confirmed absent in those gateways' INIs),
  WPSD enforces it **in software** via `api.channelAllowed` against the cleaned
  list, letting named stations through while `SelfOnly` is on.
- **Block** — `dstargateway.ini [Access Control] BlackList=` (D-Star callsigns)
  and `DAPNETGateway.ini [General] BlackList=` (paging RICs).
- (DMR *routing*, not access, uses `DMRGateway.ini TGRewrite*`.)
All written by `configstore`; applied on the next service (re)start.
**Confidence: high** — `SelfOnly` sections and the D-Star/DAPNET whitelist/
blacklist keys observed directly in the generated INIs; the software allow-list
(`channelAllowed`) for the other modes is inferred-strong.

## 5. Custom Settings (raw override + auto-rollback) *(pkg `configstore`)*
**What:** add raw lines to a radio program's INI that have no dashboard field,
applied **safely with automatic rollback**.
**Architecture:** `configstore.CustomSetting{CustomSpec, State, Reason, GoodOp,
GoodValue, Created, Updated, LastOK}` — the `State` + `GoodOp`/`GoodValue`/`LastOK`
fields are the **rollback memory**: the last-known-good op/value and when it last
worked. `configstore.(*Store).CustomSettings`, `CustomSetting.Same` (dedupe). API:
`handleCustomSetting(s)`, `…Get`, `registerCustomSettingRoutes`,
`/api/v1/custom-settings` (+ CSV view of the whole file).
**Workflow:** add/change a setting → it's tried → if the service won't start, it
**rolls back to the last good value by itself** and records a `Reason`.
**Confidence: high.**

## 6. DMR Dial Plan *(api `dial*`, pkg `dmrgateway`)*
**What:** one radio codeplug reaches every DMR network via a **leading per-network
digit**; dialing shortcuts; exportable radio contacts.
**Architecture:** `applyDialPlan` → `dialGateway`/`dialXLX`/`dialNets`/`dialCrossings`
build the plan and `writeDialFile` emits **DMRGateway** config (`dmrgateway.Plan.dial`);
`dialContacts` exports radio contacts; `dialChecks` validates; `takeDialSnapshot`/
`restoreDialSnapshot` give **snapshot + rollback**. API: `handleDialPlan`,
`/…/try`, `/…/contacts`. **Confidence: high.**

## 7. Reflector Relink *(pkg `relink`)*
**What:** gateways resolve their startup reflector/room/static-TG **only at start**;
if a target was missing from the (cleaned) host lists then, it never links. Relink
watches and **reconnects it when it returns**.
**Architecture:** `relink.(*Relinker)` (`Check`/`Lookup`/`relink`/`waitFor`/`present`/
`Targets`/`Note`); `Settings{relink, quiet_minutes, gone_days}`; `Target{service,
section,key,value,kind,label}`. API `handleRelink`, `relinkState`. **Confidence: high.**

## 8. Logs *(pkg `logarchive`)*
**What:** live **log Viewer** + **Archive** (retention) per program.
**Architecture:** `logarchive.(*Archive)` **follows the journal** (`follow`/`onEntry`
→ the `entries` table, doc 12), `Save`/`refreshStats`/`Reschedule`; `Handler`
(`handleSave`/`handleSettings`/`handleStatus`). API `/api/v1/logs/{entries,detail,
stream,counts,sources,status,save,download,settings}` — a left list of per-program
logs + "Everything". **Confidence: high.**

## 9. Backup Preview & Migration *(pkg `backup`, `configstore`)*
**What:** inspect a **Pi-Star / WPSD-Classic / WPSD** backup before restoring or
buying, and migrate its settings.
**Architecture:** `backup.Peek` + `readPiStar5`/`piStar5`/`piStarDMRNetworks`/
`piStarTimeZone` **parse legacy configs** (observed keys: `dhcpcd.conf`,
`dstarrepeater`, `classic_profiles`, `device_name_file`, `hostname`, `login`,
Wi-Fi). `configstore.(*Store).Preview`/`ImportProfile`/`ImportIfEmpty`/
`MigrateAPRSIdentity`/`MigrateAPRSSSIDs`; `api.(*restorer).preview`, `migrateConfig`,
`handleLivePreview`, `configstore.(*Handler).handlePreview`. Accepts
`WPSD_Config_*.zip`, `Pi-Star_Config_*.zip`, `pistar-backup-*.tar.gz(.enc)`
(prompts for passphrase). Preview shows **carry / adjust / keep-for-later / drop**
per setting before anything is written. **Confidence: high.**

## 10. Repeater mode *(api `*Repeater*`, pkg `configstore`/`hostfiles`)*
**What:** a WPSD device with a **repeater modem** (MMDVM repeater firmware) becomes
a repeater automatically — **no switch**; detected from the modem's firmware.
**Architecture:** `configstore.onRepeaterModem`, `api.repeaterDefaults`,
`refreshRepeater`, `writeRepeaterFiles`, `hostfiles.LookupRepeater`/`parseRepeater`.
Repeater-specific ID, timers, levels, radio link and access are written to the
MMDVM config. **Confidence: high.**

## 11. Modem Calibration & Level Setup *(pkg `modem_calibrate`)*
**What:** guided calibration — **per-mode offsets** and **RX/TX levels** —
separate from firmware flashing.
**Architecture:** `modem_calibrate.(*Engine)` (`Start`/`Run`/`Auto`/`Tune`/`Apply`/
`Clear`/`Stop`/`Snapshot`/`Subscribe`), streamed to the UI. API
`/api/v1/calibration/{start,stop,tune,auto,apply,clear,stream}`;
`saveCalibrationToRig`, `restoreAfterCalibration` (restores radio state after).
**Confidence: high.**

## 12. Device Reset — three levels *(api `deviceReset`, pkg `auth`)*
**What (corrects doc 14 §15):** `System › Device Reset` offers **three levels**:
**(1) give up ownership**, **(2) start radio settings over**, **(3) erase
everything back to the shipped image**. A pre-diff shows what goes and what stays.
**Architecture:** `api.deviceReset.handle` (**verifies the owner password**;
"wrong password"), `resetInfo` (reads `/opt/wpsd/share/config-templates`, shows
callsign/what-stays). Ownership release clears owner password, logins, WPSD-Live
sharing and the terms agreement. A file trigger `wpsd-reset-radio.txt` exists for
the headless path; full wipe requires typing the device name/callsign. Account-side
password reset: `auth.(*Service).AccountReset`/`ResetPassword`/`handleResetCode`
(`ResetCodeHash`). **Confidence: high.**

## 13. Guided Setup — 7 steps + pre-boot config *(pkg `setupsteps`, `firstboot`)*
**What (corrects doc 14 §1):** the wizard is **7 steps**: 1 Station · 2 Modem ·
3 **Display** · 4 Digital Voice · 5 **WPSD Live** · 6 **Review & Apply** ·
7 Calibrate (optional).
**Architecture:** `firstBootEarly`/`firstBootLate`, `startSetupSteps`;
`setupsteps.(*Recorder)` (`Start`/`Mark`/`Payload`/`SetPath`/`Test`) persists a
`report{before,path,steps:map,test_result}` so progress survives reloads.
**Pre-boot (headless) setup:** drop a TOML on the card — `firstboot.{Station,Modem,
Account,Radio,Keep,Owner,Backup,Pending}`; `Station{callsign,dmr_id,nxdn_id,lat,lon,
location}`, `Modem{board,port}`, `Account{claim}` (WPSD-account claim code). The
device applies it on first boot without a keyboard. **Confidence: high.**

## 14. Command line — `wpsd` *(pkg `main`)*
**What:** a CLI mirroring dashboard actions for scripts/automation.
**Architecture (confirmed):** `main.main` → `main.parseFlags`/`main.checkArgs`
dispatches **15 subcommands** (`main.<name>Cmd`): **`backup`, `cw`, `hostfiles`,
`link`, `unlink`, `live`, `mode`, `password`, `profile`, `qrm`, `seventyThree`
(73), `status`, `summary`, `update`, `version`**. Commands run through
`main.cliEnv` which calls the **local device API** (`cliEnv.api`, `deviceInfo`,
`showLinks`, `printJSON`) — i.e. each command does exactly what the matching
dashboard button does. `backup` streams with `-c` to stdout (`backupRun.make/
inspect/restore/send`); `profile` takes `--update`/`--save-as`/`--discard`;
destructive commands require `-y` when non-interactive (`askTerminal`/`isTerminal`).
**Confidence: high.**

## Coverage result
Gaps 1–15 from doc 15 are now confirmed in the binary and documented here;
corrections applied for Device Reset (3 levels) and Guided Setup (7 steps). The
new **Owner Alerts** and **Roll Call** egress channels are added to doc 10.

## Cross-references
`10 - External API Calls & Data Egress`, `12 - Backend Design & Architecture`,
`13 - Frontend Features & Design`, `14 - Frontend Workflows & User Interactions`,
`15 - Documentation Coverage & Gap Analysis`.
