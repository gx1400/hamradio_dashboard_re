# 23 — Security Deep-Dives (Phase 2 / wave 4 — final)

Verified results for BE-9, FE-1, and the BE-2b follow-up (doc 17), produced by
parallel investigators and re-checked against the binaries before publishing. One
result **corrects published docs 13/14**. House format; no decompiled-code dumps.

## 1. Hardware screens (BE-9) *(observed/inferred)*
Supported displays, across six Go packages:
- **OLED** 0.96″/1.3″ over **I2C** (`/dev/i2c-0|1`, SSD1306-class; pkg `display`).
- **Nextion** serial HMI over **UART** (`/dev/ttyAMA0` or `/dev/serial/by-id` USB,
  baud from `[Nextion] Speed`; pkg `nextion`), or tunnelled through the MMDVM
  modem serial (`ModemPort`).
- **Framebuffer "Palisade Screen"** — HDMI / DSI (Pi Touch) / SPI panels (pkg
  `wpsdscreen`→`fbscreen`, `/dev/fbN`, kind enum HDMI/DSI/SPI/DPI; SPI models
  MZ61581, ILI9340/HX8357D Adafruit PiTFT; touch via evdev).
- **DVMEGA CAST / EuroNode** (NanoPi-NEO) with its own screen fed over local/LAN
  **UDP** (pkg `cast`).

**Screen-file formats:** Nextion `.tft.gz` layouts embedded as
`screens/<WxH>_NX####{K,T}0##.tft.gz`, pushed via `/api/v1/display/nextion/
files|load`; CAST screens are **signed `.hex.sig` firmware** keyed `F024/J024/T024`
(`firmware.ParseCASTScreen`/`UploadCASTScreen`). The doc-16 ASCII "art" format is
confirmed: rows where only `#` draws and `.` is blank, every row equal width
(errors `art has %q; only # and . draw`, `art row %d is %d wide`) → a rectangular
mono bitmap; live Nextion text uses the `xstr …,"%s"` op.
**Egress: none** — all rendering is local (UART/I2C/framebuffer/local-UDP); only
the authenticated dashboard API carries control, and signed CAST firmware is
downloaded. *(Open: SSD1306-vs-SH1106 chip family; CAST UDP bind/port; legacy C
MMDVM-Display-over-MQTT vs the Go path.)*

## 2. Dashboard SPA (FE-1) — **corrects docs 13/14** *(observed)*
**Framework = Svelte 5 + Vite, NOT React/Redux.** Verified directly: the inflated
dashboard bundle carries **4,953 `svelte-*` scoped classes + Vite markers and 0
Redux**. The React/Redux present in the image belongs only to the **separate,
bundled Swagger-UI** API-doc viewer — docs 13/14's "React/Redux" description was
wrong and is corrected here.
- **Routes** (flat client map): `/` (dashboard), `/manage`, `/welcome`,
  `/history`, `/stats`, `/roll-call`, `/radio` (+ station-identity, station-modem,
  calibration, guided-setup, crossings, per-mode dmr/ysf/dstar/p25/nxdn/m17),
  `/system` (+ display, log-archive, security, support, watchdog), `/preferences`
  (+ /time), `/join`; lazy chunks terminal/QslCard/eggs/toast/TnxCredits.
- **State:** Svelte signals + singleton stores (no Redux). Live-data store
  `{calls (Map, cap 500 FIFO), mode, services, error, now, lost}` + connection
  `{state, status}`.
- **Validation** (client-side light; server authoritative): DMR ID `^\d{7,9}$`,
  suffix `^[A-Za-z0-9]{0,4}$`, name `^[A-Za-z0-9][A-Za-z0-9._-]{1,31}$`;
  frequencies carried as integer `rx_hz`/`tx_hz`. Password strength is checked
  **server-side** (doc 20); the client only confirms match.
- **Live-data protocol:** primary **SSE `GET /api/v1/mqtt/stream`** with 16 named
  events (`lastheard, link, mode, status, config, profile, rfremote, custom, cast,
  rollcall, freqclash, prefs, direct, dialplan, pageheld, m17message`); reconnect
  backoff 500 ms–10 s; feature SSE streams for voice/levels/calibration/logs.
  **Owner-only WebSockets:** `/api/v1/console` (TTY; resize JSON; close codes
  4000/4001/4002) and `/api/v1/talk/call` (JSON start/started/refused/ended +
  8 kHz s16le PCM).
- **PWA:** installable manifest (`/manifest.webmanifest`, server-generated,
  `use-credentials`) + theme-color, but **no service worker** → no offline caching;
  resilience comes from the connection monitor + SSE reconnect.

## 3. `wpsd-helper` SERVER (BE-2b) — confirms & refines doc 19 §3 *(observed/inferred)*
Analysis of the separate root binary `/opt/wpsd/bin/wpsd-helper` (arm64 Go, strings
on a copy; not executed):
- **Peer authentication = `SO_PEERCRED`** (`helper.peerCreds` →
  `unix.GetsockoptUcred` → `*unix.Ucred`) — kernel-provided, **unspoofable**.
  Confirms wave-1's inferred uid gate.
- **Authorization = one uniform gate** (`helper.GroupAuthorizer`): decisive string
  `uid %d is not root and not in group %q` ⇒ allow iff **uid == 0 (root) OR the
  caller is a member of one specific Unix group** (group literal not recoverable
  from strings — inferred `wpsd`, medium). Fail-closed (`authorizer malfunction`);
  rejections logged `bad request from uid %d`. So the boundary is **not
  any-local-uid and not root-only** — it is *root-or-the-dashboard-group*.
- **No per-Op authorization:** once a connection passes the gate, dispatch routes
  to ~60 root `SystemBackend` ops (OS A/B install, overlay layers, APT updates,
  `ControlService` of arbitrary systemd units, Power, factory Reset, SSH keys,
  `SetUserPassword`, full Wi-Fi/NetworkManager, modem/screen/clock/hostname/GPS,
  integrity, backup). Each Op has its own `Args.validate()` — **input validation
  only, not a caller restriction**.
- **Partial mitigation:** `OSInstall`/`LayerInstall` cryptographically verify
  payloads against WPSD release keys (signify-style, `/opt/wpsd/etc/update/keys`).
  The SSH-key / password / service-control / power / reset Ops have **no** such
  second gate.
- **Transport:** systemd socket activation (`LISTEN_PID`/`LISTEN_FDS`,
  `wpsd-helper.socket`), `/run/wpsd/helper.sock`; refuses to run without the
  socket. The socket file mode/owner is set by the `.socket` unit — defense in
  depth only, since the daemon enforces the peer-cred + group check regardless.
- **Net effect (doc 07):** the privilege boundary is a **uid/group gate, not
  per-action authz**. A compromise of the `wpsd` dashboard process — which must be
  in that group to drive the helper — yields **full root**. This confirms doc 19's
  confused-deputy conclusion, now with the exact mechanism.
- **Open:** confirm the group literal; the `.socket`/`.service` unit
  `SocketMode`/`User`/`Group` + service hardening (rootfs unit files not
  extracted); exact wire-Op→method map.

## Backlog complete
**BE-1 … BE-10 and FE-1 are all done** (docs 19, 21, 22, 23). Remaining items are
the small per-topic "open" points noted inline (each needing a targeted central
decompile), not open workstreams.

## Cross-references
`07 - Security & Auth`, `12 - Backend`, `13 - Frontend Features`, `14 - Frontend
Workflows`, `16 - Feature Deep-Dives`, `19`/`21`/`22` (prior deep-dives).


---
## Update — Phase 3 confirmations (pprof interface + helper boundary)
- **pprof is LAN-reachable, not loopback.** `api.(*Server).Start` (decompiled)
  builds its listeners with a **host-empty address** (`":"+port`, serving both
  `http` and `https`; no `127.0.0.1`), i.e. it **binds all interfaces**. Combined
  with doc 19 (pprof on the same mux, served when `classify()==0` = unauthenticated),
  **`/debug/pprof/*` is reachable by any host that can reach the dashboard port on
  the LAN.** *(observed, high)*
- **`wpsd-helper` trust boundary confirmed from the shipped systemd unit**
  (`wpsd-helper.socket`): `SocketUser=root`, `SocketGroup=wpsd`, `SocketMode=0660`
  — the socket is openable by **root and the `wpsd` group only**. The dashboard
  runs as `User=wpsd Group=wpsd` (uid 1000), so it legitimately passes both the
  socket ACL **and** the helper's `GroupAuthorizer` gate (group literal **confirmed
  `wpsd`**, upgrading the earlier inference). Helper hardening observed:
  `NoNewPrivileges=yes`, `ProtectHome=read-only` (rw only `/home/wpsd` for SSH
  keys), `PrivateTmp=yes`, own mount namespace, socket-activated. Net: a compromise
  of the `wpsd` dashboard process = full root via the helper — confused-deputy,
  now fully confirmed. *(observed)*
