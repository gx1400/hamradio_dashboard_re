# 13 — Frontend Features & Design

The WPSD Palisade dashboard (web UI). Sources: embedded SPA asset names, build
metadata, UI copy strings carved from the binary, the OpenAPI the UI consumes,
and the `wpsd/internal` feature packages. The UI is **minified+bundled**, so
feature mapping leans on readable UI strings, asset/chunk names, API paths and
i18n — **observed / inferred** labelled. Nothing executed.

## 1. Stack & delivery (observed)
- **React** (`react-dom`, `createRoot`, `data-reactroot`) + **Redux** (99 refs) —
  a single-page app with client-side routing and a Redux store.
- **Built with Vite** — hashed, code-split assets (`assets/<Name>-<hash>.js|css`),
  with **per-feature chunks** (e.g. `QslCard-*.js`, `TnxCredits-*.js`) lazy-loaded.
- **Embedded in the Go binary** at `embedded/dist/` (Go `embed.FS`) and served by
  the backend — no separate web server, no Node runtime on device. Build stamped
  via `<meta name="wpsd-ui-build" content="<hash>">`.
- **Also served:** Swagger UI (`/api/docs`, "WPSD Palisade API Docs") and
  `/debug/pprof/`.

## 2. Design language (observed fonts/CSS; inferred aesthetic)
- **CSS: tachyons** (92 refs) — an **atomic/functional CSS** system (utility
  classes, no heavy component framework). Plus a `themes` backend package →
  theming/dark mode.
- **Icons: Lucide**.
- **Self-hosted webfonts** (latin + latin-ext, multiple weights):
  **Antonio** (condensed display — headings/branding), **Red Hat Text** &
  **Red Hat Mono**, **IBM Plex Sans** & **IBM Plex Mono**, **Share Tech Mono**.
  The mono + condensed-display pairing gives the characteristic **dark,
  terminal/ham-radio instrument** look (monospace for callsigns/IDs/frequencies,
  condensed display for panel titles).
- **Responsive / mobile-aware:** `<meta name="viewport" width=device-width>`, and
  an explicit "sign in from a phone" setup path. iframe bootstrap via
  `postMessage`.

## 3. Feature areas (observed via UI strings + packages + API)
Grounded in carved UI copy; each maps to a backend package / API path.

1. **Dashboard / Live monitor** — real-time **last-heard**, active calls,
   talkgroups, **voice bars** (`voicebars`), live view (`live`); **CSV export of
   last-heard** (`lastheard: CSV export…`). Tables: `call_stats`, `last_heard`.
2. **Radio configuration (per digital mode):**
   - **DMR** — color code (0–15), talkgroups, **dynamic talkgroups**, beacons,
     **DMRGateway Auto TG Rewrite** rules.
   - **YSF/Fusion** — DG-ID (`/api/v1/ysf/dgid`), FCS rooms toggle.
   - **D-Star** — reflectors, D-Star Gateway, CCS, StarNet.
   - **P25, NXDN, M17** (M17 text **messages**, persisted, optionally via MQTT),
     **POCSAG/DAPNET paging**, AX.25.
   - RF: **simplex/duplex**, RX/TX frequencies, "fit simplex freq", band checks.
3. **Profiles & scheduling** — multiple named config **profiles**, switch on
   demand, and **scheduled** profile changes (`profilesched`).
4. **Modem & firmware** — modem lights, **reset**, **RX/TX level calibration**
   (`modem_calibrate`), **firmware flashing** (CAST, MMDVM_HS, STM32 F446RE/F767ZI),
   per-mode offsets.
5. **WPSD Screen (Nextion/OLED)** — screen file/size, on-screen buttons, DMR
   memory on the CAST screen, per-board screen support (`wpsdscreen`, `nextion`,
   `fbscreen`), voice clips/tap.
6. **Network setup (Guided Setup)** — Wi-Fi join (SSID/passphrase/hidden) &
   Ethernet, **captive-portal AP** at `172.16.42.1`, phone sign-in, NAT check
   (`natcheck`), `manage_wifi` toggle. First-boot wizard (`firstboot`,
   `setupsteps`).
7. **Station & location** — callsign, **location via GeoIP** (`/v1/lookup/geoip`),
   **map opt-in**, IANA **time zone** + clock format, callsign links, temperature
   unit, **APRS** symbol + GPS (MobileGPS/gpsd), station self (`/v1/station/self`).
8. **RF Remote Control** — **PIN-paired** remote control of the hotspot
   (`rfremote`, Radio ▸ RF Remote Control, `/api/v1/rfremote`).
9. **CAT / Rigs** — radio (rig) control memories (`rigs` table).
10. **Backup & restore** — manual + **auto backups** to SD, backup to stdout/pipe,
    **restore from file or boot partition** (`backup`, `autobackup`).
11. **Updates** — release **channels** (stable / **tester**), actions
    `install|cancel|dismiss|seen`, "WPSD stopped to restart into the new release",
    change-log/notes (`wpsdupdates`).
12. **Security & users** — **owner + up to 20 invited** users, Argon2id password,
    **owner password reset via a WPSD-account code**, API tokens (revoked on
    password change), SSH key management (OS-managed; `/system/security`).
13. **Integrations** — configure **Discord / Telegram / ntfy / Gotify / generic
    webhook / MQTT (Home Assistant)** notifications, filtered by callsign/talkgroup
    (`integrations`; see doc 10).
14. **Support** — in-dashboard **support tickets** (`/v1/support/list`; "only an
    installed WPSD can reach WPSD support").
15. **Testing / beta** — opt-in **tester program** (`/v1/testing/asks`,
    `/v1/testing/list`).
16. **QSL cards & credits** — **QSL card** generator (`QslCard` chunk) and a
    **thanks/credits** page (`TnxCredits` chunk).
17. **Diagnostics & alerts** — opt-in diagnostics report (doc 10), `alerts`,
    frequency-/ID-clash checks (`freqclash`/`idclash`), air test (`airtest`).
18. **Guide** — in-app help guide (localized; the large `guide/i18n` tree on the
    data partition).
19. **Crossings (cross-mode)** — bridge a radio in one mode onto another mode's
    network (any of D-Star/DMR/YSF/P25/NXDN/M17 ↔ any other). Some pairings need an
    **AMBE transcoding stick** (DVMEGA DVstick 30); others are transcode-free.
    Grid UI with talkgroup ranges and DG-IDs. (`ambe` vocoder server + `xmode`;
    `mmdvm-crossmode.service`.) Deep dive: doc 16 §1.
20. **Owner Alerts** — device-health notifications (service failed, link down,
    modem silent) delivered by **email / phone-web push / Discord / Slack** with
    quiet hours. Configured at `account.wpsd.radio`; sent from WPSD's servers so
    you're told even when the device is offline. (`alerts`.) Deep dive: doc 16 §3.
21. **Access Control** — who may key up the hotspot over the air: **private use**
    (MMDVM `SelfOnly`), an **allow-list** of extra IDs ("also let in"), and devices
    for other people. Radio ▸ Access Control (Advanced). Deep dive: doc 16 §4.

> The dashboard also has a **Basic/Advanced view toggle** that hides Advanced
> pages (search still finds them). Further feature areas confirmed in the binary
> — Roll Call, Custom Settings, DMR Dial Plan, Reflector Relink, Logs, backup
> Preview/migration, Repeater, Modem Calibration, the `wpsd` CLI — are detailed in
> **doc 16**.

## 4. Localization (observed)
Backend `guide` + an `X-WPSD-Locale` header and the massive `i18n/` guide tree
indicate a **multi-language** UI/help system.

## 5. Design assessment (inferred)
- **Modern SPA over a classic appliance:** a React/Redux/Vite dashboard embedded
  in and served by the Go binary gives a single signed artifact with no on-device
  Node — clean for an updatable appliance.
- **Atomic CSS (tachyons) + lazy-loaded feature chunks** keeps the bundle lean on
  a Raspberry Pi and the first paint fast.
- **Instrument aesthetic** (mono + condensed display, dark theme) suits a
  radio-control surface where callsigns, frequencies and IDs dominate.
- **Breadth is the story:** the feature set spans every MMDVM mode plus firmware,
  screen, network, backup, users, integrations, QSL and support — the dashboard,
  not the CLI, is the product.

## Cross-references
`04 - API Surface`/`endpoints.md`, `12 - Backend Design & Architecture`,
`10 - External API Calls & Data Egress`, `07 - Security & Auth Observations`.


---
> **Correction (doc 23 / FE-1):** The dashboard SPA is **Svelte 5 + Vite**, *not*
> React/Redux. (Verified: 4,953 `svelte-*` scoped classes + Vite markers, 0 Redux
> in the inflated bundle. The React/Redux in the image is only the bundled
> **Swagger-UI** API-doc viewer.) State = Svelte signals + singleton stores; live
> data = SSE `GET /api/v1/mqtt/stream` (16 named events) + owner-only WebSockets
> `/api/v1/console` and `/api/v1/talk/call`; PWA manifest but **no service worker**.
> Treat any "React/Redux" statements below as superseded.
