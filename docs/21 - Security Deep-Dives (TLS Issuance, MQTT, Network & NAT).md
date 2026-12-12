# 21 — Security Deep-Dives (Phase 2 / wave 2)

Verified results for backlog items BE-4, BE-5, BE-6 (doc 17), produced by parallel
investigators and **re-verified against the binary** before publishing (one
investigator "open item" — the MQTT broker bind — is **resolved** here). House
format; no decompiled-code dumps.

## 1. TLS certificate issuance — CSR broker, not on-device ACME *(observed/inferred)*
The device gets a real TLS cert for its `<name>.wpsd.direct` hostname **without
running ACME itself**:
- **Flow:** `tickCert → orderCert → pollCert → installCert`/`loadCert`, with
  `dropCert`/`certFailed`/`certDue` and the `CertInfo`/`handleCert` status surface.
- The device generates an **ECDSA P-256 key + CSR locally**, then
  `POST /v1/cert {csr}` and polls `GET /v1/cert` against **`api.wpsd.direct`**.
  WPSD's backend brokers issuance from an **external public CA** (Let's
  Encrypt-class). Evidence: **zero ACME strings** in the binary (no
  `acme`/`dns-01`/`http-01`/`tls-alpn`/`lets encrypt`/`zerossl` — confirmed), plus
  `CertInfo` fields `ct_logs` (Certificate-Transparency count), issuer/`root`, and
  a `Staging`/`CertStaging` flag (LE-staging switch), and the response struct
  `{Status, Cert, Error, Staging}`. *(observed strings)*
- **Challenge:** inferred **DNS-01 answered server-side by WPSD** (they own
  `*.wpsd.direct`); no challenge-answering code on the device.
- **Private key stays on the device** (PEM `EC PRIVATE KEY`); only the CSR
  egresses. Stored as `direct/tls-cert` + `direct/tls-key` in the config KV.
- **Fallback:** `tlscert.Store` serves an on-device **self-signed** cert if
  brokered issuance is unavailable.
- **New egress → doc 10:** `api.wpsd.direct` `POST /v1/cert` + `GET /v1/cert`.
- **Open:** exact renewal window (`certDue` thresholds); on-disk path of the
  self-signed fallback.

## 2. MQTT — three roles; embedded broker is unauthenticated but LOOPBACK-only *(observed)*
1. **Embedded broker** (`internal/broker`, mochi-mqtt v2) — a local bus on port
   **1883**. It registers mochi's **allow-all `AllowHook`** (rodata `failed to add
   allow-all auth hook`) and its custom `clientHook` implements **no `OnACLCheck`
   / `OnConnectAuthenticate`** → **no auth, no ACL**. **But it binds loopback
   `127.0.0.1`**, not all-interfaces: there is **no `0.0.0.0` bind literal in the
   binary**, and every shipped companion INI points clients at `127.0.0.1`. So the
   open broker is reachable only by **on-device** processes (MMDVMHost, the
   dashboard) — an on-box IPC bus, **not a LAN exposure**. *(resolves BE-5's main
   open item; bind = loopback, observed-strings + INI corroboration, medium-high —
   residual: the `broker.New` caller's exact arg not decompiled.)*
2. **Dashboard ingest** (`internal/mqtt`, paho) — consumes the local bus into
   SQLite (`wpsd-data.db`) + an in-memory store and serves the browser via
   REST/SSE. **Local-only; no egress.**
3. **External publisher** (`internal/integrations`, paho) — the **opt-in egress**
   path (doc 10): connects to the **user-configured** broker (e.g.
   `homeassistant.local` 1883, or TLS 8883) and publishes Home-Assistant discovery
   + state + Prometheus-style metrics.

**Home-Assistant discovery** (observed): prefix `homeassistant/`; keys
`state_topic`/`json_attributes_topic`/`value_template`/`device_class`/
`state_class`/`availability_topic`/`origin`/`qos`/`retain`; device `WPSD device`;
entities/metrics `wpsd_modem_up`, `wpsd_on_air`, `wpsd_cpu_usage_ratio`,
`wpsd_temperature_celsius`, `wpsd_storage_*`, `wpsd_update_available`, plus
mode/profile sensors. **Open:** exact topic/payload map (`integrations` publish
path).

## 3. Network setup & NAT — `netsetup` state machine; `natcheck` OPENS router ports *(observed)*
**`netsetup`** keeps the device reachable: a long-running `Controller` watches the
Wi-Fi uplink and, on loss or first boot, raises a **recovery AP at `172.16.42.1`**
with a captive portal (DNS `:53` answering every query with the portal IP, HTTP
`:80`). Phases: `idle, joining, joined, standby, recovery, portal, setup, waiting,
wired`; a parallel "beside" sub-machine can raise the setup AP alongside a live
join. Network changes are applied via the root **`wpsd-helper`** over
`/run/wpsd/helper.sock` (no internet egress). A **phone sign-in handoff** (numeric
`handoff_code` + token, with brute-force lockout) reverse-proxies the owner's
browser to the in-box dashboard.

**`natcheck` — it actively opens inbound port-forwards** (not reachability-only):
- **NAT-PMP** (port **5351**, unicast to the gateway) and **UPnP IGD** (SSDP
  `239.255.255.250:1900` → device description → SOAP **`AddPortMapping`** /
  `GetExternalIPAddress`). Confirmed: `*natcheck.igd`, `*natcheck.natpmp`,
  `NATPMPPort`, and the log line `router: %s forwards UDP %v to %s (%s)`.
- Maps **D-Star UDP ports** (DPlus/DExtra/DCS), **2-hour lease** renewed on a ~60 s
  loop, **permanent-lease fallback** on UPnP error 725, conflict/held handling on
  718. Persists `Status` + a `held` record (via / router / client-IP / ports) to
  `devstate.Store`.
- **Egress → doc 10:** **LAN-only — SSDP multicast + unicast to the gateway, no
  STUN, no external calls.** The external IP comes from the router itself. The
  real exposure it **creates** is **inbound port-forwards from the edge router to
  this device** for D-Star routing.
- **Open:** whether port-mapping is **default-on or gated** by enabling D-Star
  reflector networks (no standalone user "enable UPnP" toggle string was found —
  it appears tied to D-Star use); exact `Phase` transition guards; where Wi-Fi
  PSKs / `recovery_passphrase` persist (helper-side `secrets` implied).

## Status
Backlog BE-4, BE-5, BE-6 → **done** (doc 17). Egress additions (`/v1/cert`,
integrations MQTT publisher, natcheck note) folded into doc 10.

## Cross-references
`06 - Licensing & Phone-Home`, `07 - Security & Auth Observations`,
`10 - External API Calls & Data Egress`, `12 - Backend Design`,
`16 - Feature Deep-Dives`, `19 - Security Deep-Dives (wave 1)`.
