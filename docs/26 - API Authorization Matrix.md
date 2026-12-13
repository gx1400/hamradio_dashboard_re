# 26 — API Authorization Matrix

**Question: for every dashboard API route, what access tier does the central gate
enforce, and which routes are reachable with no authentication? — Answered.**

Method: decompiled the real gate (`auth.classify` @ `0x66b1a0`, `auth.(*Service).Gate`
@ `0x66b8d0` + closure `.func1` @ `0x66b980`, `auth.operateRoute` @ `0x66ae30`) from
the `wpsd` arm64 binary, resolved every path/role/error literal and the three decision
slices directly out of `.rodata`/`.data`, then **re-implemented `classify` in Python and
ran all 399 OpenAPI operations through it** (`scripts/classify.py`). The result is the
exact class the shipped binary assigns each route. Labels: **observed** = read from the
binary; **inferred** = logic deduced from decompiled control flow; **open** = not fully
pinned. No decompiled-code dumps (house rule); short literals only.

Cross-refs: `04 - API Surface`, `07 - Security & Auth Observations`, `19 - Security
Deep-Dives` (pprof). This doc supersedes the auth-tier sketch in 07/19 and **corrects one
error in doc 19** (see §6).

---

## 1. The gate in one picture *(observed)*

Every HTTP request hits the **single** server mux, wrapped by `loggingMiddleware` →
`auth.(*Service).Gate`. `Gate` builds a closure (`.func1`) that:

1. On a state-changing method, enforces **same-origin** (`auth.sameOrigin` @ `0x66c5c0`);
   failure ⇒ `403 cross_origin` *"requests from other sites are refused"*.
2. Calls `classify(request)` → an **integer class 0–4**.
3. Enforces that class (adoption, session/login, role, token scope), else serves it.

`classify` is a **path-prefix + method** router (it never looks at the user). The
**class → requirement** mapping lives in `Gate.func1`. Enforcement verbs decompiled:
`Adopted` (`0x666400`), `PrivateDashboard` (`0x666570`), `checkToken` (`0x678dd0`),
`LoginOnly` (`0x6798b0`), `denyWhy` (`0x66c750`), `retryAfter` (`0x664160`).

## 2. The five classes `classify` returns *(observed — literals resolved from binary)*

`classify` returns, in this exact order (first match wins):

| Class | Condition (resolved from binary) | Returned for |
|---|---|---|
| **0** | path shorter than 5, **or not under `/api/`**, or `/api/v1/auth/*`, or exactly `/api/v1/status` | public, no auth |
| **2** | `operateRoute(req)` true (see §3) | operator routes |
| **3** | path is the `/api/v1/profiles/schedule` subtree — **except** `/api/v1/profiles/schedule/net` | scheduler |
| **4** | **any non-GET/HEAD method** reaching here; or a `slice_4` sensitive-system read; or the default | privileged writes + sensitive |
| **1** | GET/HEAD on a `slice_11` subtree; or GET `/api/v1/config/{service}` (single segment) | authenticated reads |
| **4** | fall-through default | everything else |

Decision data read straight out of the binary:
- 5-byte prefix test = **`/api/`** (`0xf2f254`); 13-byte public prefix = **`/api/v1/auth/`**
  (`0xf3d7f1`); 14-byte public exact = **`/api/v1/status`**.
- `slice_11` (class 1, GET/HEAD) `@0x3761220` = **`/api/v1/system`, `/api/v1/mqtt/`,
  `/api/v1/voice/stream`, `/api/v1/services`, `/api/v1/modem/board`,
  `/api/v1/modem/firmware`, `/api/v1/modem/boards`, `/api/v1/preferences`,
  `/api/v1/dashboard/`, `/api/v1/themes`, `/api/docs/`** (subtree match at `/` boundary).
- `slice_4` (class 4 even for reads) `@0x3761240` = **`/api/v1/system/{details,processes,clock,metrics}`**
  — carved out of the `/api/v1/system` subtree as owner-only.
- `config` prefix (`0xf41f14`) = **`/api/v1/config/`**; a single-segment service name ⇒ class 1,
  any deeper path (`/current`, `/snapshots`, …) ⇒ class 4.
- schedule literals: `/api/v1/profiles/schedule` (`0xf551f8`), excluded `/api/v1/profiles/schedule/net` (`0xf5d031`).

## 3. `operateRoute` — the operator (class 2) route set *(observed)*

`operateRoute` returns true (⇒ class 2) for `slice_6 @0x3761200`:
**`/api/v1/manage`, `/api/v1/manage/*`, `/api/v1/radio/restart`, `/api/v1/network/signin`,
`/api/v1/rollcall`, `/api/v1/rollcall/*`**, plus **GET/HEAD `/api/v1/profiles`** and
**POST `/api/v1/profiles/{id}/switch`**. Two explicit carve-outs return false (so they fall
to owner-only): **`/api/v1/rollcall/reminders/*`** (`0xf5a1b9`) and
**`/api/v1/rollcall/net-first`** (`0xf57eb0`).

## 4. Class → required tier (how `Gate.func1` enforces it) *(observed/inferred)*

| Class | Enforcement (decompiled) | Tier label |
|---|---|---|
| **0** | served immediately — no adoption, no login. (Same-origin still applies to writes.) | **public-no-auth** |
| **1** | requires **device Adopted**; if the **private-dashboard** flag is ON *and* no session ⇒ `401 login_required` *"log in to see this device"*; otherwise served. | **authenticated\*** (public read when dashboard is public — the default; session required when private-dashboard is enabled) |
| **2** | Adopted + a valid session (`401 login_required`), then role must be **owner OR operator** (else `403 owner_only`). | **operator-or-owner** |
| **3** | Adopted + session, then **owner OR a user carrying the privileged-operator capability flag** (else `403 owner_only`). | **owner / privileged-operator** |
| **4** | Adopted + session, then **role == owner** only (else `403 owner_only` *"only the owner can do this"*). | **owner-only** |

*Role strings resolved from the binary:* `owner` (`0xf2f24f`), `operator` (`0x726f74617265706f`).
*(class-3 capability flag = a boolean on the invited-user record, offset `0x188` in the `Who`
struct; its exact name is **inferred** as a "full operator" grant — **open**.)*

**Cross-cutting controls on top of the class (observed):**
- **Adoption is the master gate.** Classes 1–4 all require `Adopted`; **only class-0 paths work
  before a device is adopted** — which is how `/api/v1/auth/adopt` + `/auth/login` bootstrap.
- **Same-origin / CSRF**: every non-GET/HEAD request is origin-checked regardless of class.
- **Lockout**: failed logins ⇒ `429 locked` + `Retry-After` (`auth.retryAfter`).
- **API-token scopes** (`checkToken`): a **read-only** token is refused on writes and on
  secret-bearing settings files (`403 read_only_token` *"this API token can only read, and
  not settings files with passwords in them"*); **LoginOnly** routes reject tokens entirely
  (`403 login_only` *"API tokens can't do this; log in to the dashboard"*); a bad/expired
  token ⇒ `401 bad_token`. Token-vs-session is **orthogonal** to the path class.

## 5. Headline answers (observed)

**Reachable with NO authentication (class 0) — 10 `/api/v1` ops + non-API surface:**
- `POST /auth/adopt`, `GET|POST /auth/invite`, `POST /auth/login`, `POST /auth/logout`,
  `POST /auth/password`, `POST /auth/password-check`, `POST /auth/reset-code`,
  `GET /auth/state`, `GET /status`.
- **Everything NOT under `/api/` is class 0 too** — most notably **`/debug/pprof/*`**
  (unauthenticated heap/goroutine/profile dumps; confirmed, see doc 19), the Svelte SPA and
  static assets. The captive-portal `/api/setup/*` surface starts with `/api/` so it is *not*
  class-0 here; it is served by the separate first-boot setup path (**inferred/open** — not on
  this mux's `/api/v1` surface).

**Operator-or-owner (class 2) — 25 ops:** the entire `/manage/*` tree (mode/DMR/CW/paging/
link/TG search), `/radio/restart`, `/network/signin*`, the `/rollcall/*` tree (checkin,
favorites, nets) **except** reminders + net-first, and `GET /profiles` + `POST
/profiles/{id}/switch`.

**Owner / privileged-operator (class 3) — 11 ops:** the `/profiles/schedule` subtree
(schedule CRUD, fire, keep/putback/skip, missed) — **except** `POST /profiles/schedule/net`
which falls to owner-only.

**Authenticated reads (class 1) — 35 ops** (served without login on a public dashboard, login
required when private-dashboard is on): `/dashboard/*`, `/mqtt/*` reads + `/mqtt/stream`,
`/voice/stream`, `GET /services[/{id}]`, `GET /system` + most `/system/*` reads,
`GET /modem/{board,boards,firmware}`, `GET /preferences`, `GET /themes`,
`GET /config/{service}`, `/api/docs/*`.

**Owner-only (class 4) — 318 ops:** everything else, including **all state-changing
(POST/PUT/PATCH/DELETE) writes by default**, all of `/security/*`, `/secrets*`, `/admin/*`,
`/backup/*`, `/firmware-update*`, `/updates*`, `/license/*`, `/integrations/*`, `/people/*`,
`/logs/*`, and the four sensitive system reads `/system/{details,processes,clock,metrics}`.

## 6. Cross-check vs OpenAPI & corrections

- All **399** operations in `baseline/v2026.12.27/endpoints.txt` are accounted for
  (10/35/25/11/318 across classes 0/1/2/3/4). The tier for every row is **observed** (derived
  by executing the decompiled `classify` logic), not guessed.
- **Correction to doc 19 §1:** doc 19 listed the 13-byte public prefix as `/api/v1/live/`.
  The byte string at `0xf3d7f1` is **`/api/v1/auth/`** (verified). There is **no** `/live`
  public carve-out; `GET /live` is class 4 (owner), and live *data* is visible unauthenticated
  only via the class-1 `/dashboard/*`, `/mqtt/stream`, `/voice/stream` reads on a public
  dashboard. The pprof conclusion in doc 19 (non-`/api/` ⇒ class 0 ⇒ unauthenticated) is
  **confirmed**.
- **Inferred cells (not individually byte-verified):** the exact name/meaning of the class-3
  capability flag (offset `0x188`); whether `/api/setup/*` is gated by a different middleware
  (believed separate first-boot server) — both **open**. The handler-package column is
  **observed** for the 14 packages whose `RegisterRoutes` were decompiled (auth, services,
  mqtt, configstore, dmrgateway, rollcall, direct, hostfiles, manage, admin, modem, netsetup
  — e.g. `manage` owns `/secrets*`, `mqtt` owns `/stats*`) and **inferred by prefix** for the
  rest.

## 7. Notable observations

- **Writes are owner-only by construction.** Because `classify` returns class 4 for *any*
  non-GET/HEAD that is not an explicit operator/scheduler route, invited non-owner users can
  change almost nothing — the operator role only unlocks the `/manage`, `/rollcall`,
  `/radio/restart`, `/network/signin`, and profile-switch actions.
- **`/system` read split:** general telemetry (`cpu`, `disk`, `memory`, `network`,
  `temperature`, `host`, `integrity`, …) is class 1, but `details`, `processes`, `clock`,
  `metrics` are owner-only even to read (`slice_4`).
- **Default-public dashboard:** on a device where the owner has not enabled
  *private-dashboard*, all class-1 telemetry (incl. live MQTT/voice streams) is readable by
  anyone on the LAN who can reach the port. Enabling private-dashboard upgrades class-1 to
  session-required. *(observed from `PrivateDashboard` branch)*.

---

## Appendix — full per-route matrix (399 operations)

Class legend: **0** public-no-auth · **1** authenticated\* · **2** operator/owner ·
**3** owner/priv-operator · **4** owner-only. Paths are relative to basePath `/api/v1`.
Generated by `scripts/classify.py` from the decompiled gate.

| Method | Path (`/api/v1`+) | Pkg | Class | Tier | Rule (evidence) |
|---|---|---|---|---|---|
| GET | `/admin/host` | admin | 4 | owner-only | default (owner) |
| POST | `/admin/hostname` | admin | 4 | owner-only | write method default (owner) |
| POST | `/admin/power` | admin | 4 | owner-only | write method default (owner) |
| GET | `/admin/reset` | admin | 4 | owner-only | default (owner) |
| POST | `/admin/reset` | admin | 4 | owner-only | write method default (owner) |
| GET | `/airtest` | airtest | 4 | owner-only | default (owner) |
| POST | `/airtest/skip` | airtest | 4 | owner-only | write method default (owner) |
| POST | `/airtest/start` | airtest | 4 | owner-only | write method default (owner) |
| POST | `/airtest/stop` | airtest | 4 | owner-only | write method default (owner) |
| GET | `/ambe/stick` | modem | 4 | owner-only | default (owner) |
| POST | `/ambe/stick/rescan` | modem | 4 | owner-only | write method default (owner) |
| POST | `/ambe/stick/test` | modem | 4 | owner-only | write method default (owner) |
| GET | `/aprs/ssids` | aprs | 4 | owner-only | default (owner) |
| POST | `/auth/adopt` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| GET | `/auth/invite` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/auth/invite` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/auth/login` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/auth/logout` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/auth/password` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/auth/password-check` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/auth/reset-code` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| GET | `/auth/state` | auth | 0 | public-no-auth | /api/v1/auth/* (public) |
| POST | `/backup` | backup | 4 | owner-only | write method default (owner) |
| GET | `/backup/auto` | backup | 4 | owner-only | default (owner) |
| PUT | `/backup/auto` | backup | 4 | owner-only | write method default (owner) |
| DELETE | `/backup/auto/files/{name}` | backup | 4 | owner-only | write method default (owner) |
| GET | `/backup/auto/files/{name}` | backup | 4 | owner-only | default (owner) |
| POST | `/backup/auto/files/{name}/inspect` | backup | 4 | owner-only | write method default (owner) |
| POST | `/backup/auto/key` | backup | 4 | owner-only | write method default (owner) |
| POST | `/backup/auto/now` | backup | 4 | owner-only | write method default (owner) |
| POST | `/backup/auto/passphrase` | backup | 4 | owner-only | write method default (owner) |
| POST | `/backup/auto/probe` | backup | 4 | owner-only | write method default (owner) |
| GET | `/bmcheck` | bmcheck | 4 | owner-only | default (owner) |
| PUT | `/bmcheck` | bmcheck | 4 | owner-only | write method default (owner) |
| GET | `/calibration` | modem | 4 | owner-only | default (owner) |
| POST | `/calibration/apply` | modem | 4 | owner-only | write method default (owner) |
| POST | `/calibration/auto` | modem | 4 | owner-only | write method default (owner) |
| POST | `/calibration/clear` | modem | 4 | owner-only | write method default (owner) |
| POST | `/calibration/start` | modem | 4 | owner-only | write method default (owner) |
| POST | `/calibration/stop` | modem | 4 | owner-only | write method default (owner) |
| GET | `/calibration/stream` | modem | 4 | owner-only | default (owner) |
| POST | `/calibration/tune` | modem | 4 | owner-only | write method default (owner) |
| GET | `/cast` | cast | 4 | owner-only | default (owner) |
| GET | `/cast/firmware` | cast | 4 | owner-only | default (owner) |
| POST | `/cast/firmware/{target}` | cast | 4 | owner-only | write method default (owner) |
| PUT | `/cast/memories` | cast | 4 | owner-only | write method default (owner) |
| POST | `/cast/memories/use` | cast | 4 | owner-only | write method default (owner) |
| PUT | `/cast/presets/{mode}` | cast | 4 | owner-only | write method default (owner) |
| PUT | `/cast/radio` | cast | 4 | owner-only | write method default (owner) |
| PUT | `/cast/settings` | cast | 4 | owner-only | write method default (owner) |
| PUT | `/cast/suffix` | cast | 4 | owner-only | write method default (owner) |
| GET | `/config/{service}` | configstore | 1 | authenticated* | config/{service} read (authenticated) |
| PATCH | `/config/{service}` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/config/{service}/current` | configstore | 4 | owner-only | default (owner) |
| POST | `/config/{service}/preview` | configstore | 4 | owner-only | write method default (owner) |
| POST | `/config/{service}/revert/{id}` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/config/{service}/snapshots` | configstore | 4 | owner-only | default (owner) |
| DELETE | `/config/{service}/snapshots/{id}` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/console` | console | 4 | owner-only | default (owner) |
| GET | `/console/status` | console | 4 | owner-only | default (owner) |
| GET | `/custom-settings` | configstore | 4 | owner-only | default (owner) |
| PUT | `/custom-settings/off` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/custom-settings/{service}` | configstore | 4 | owner-only | default (owner) |
| PUT | `/custom-settings/{service}` | configstore | 4 | owner-only | write method default (owner) |
| POST | `/custom-settings/{service}/check` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/custom-settings/{service}/file` | configstore | 4 | owner-only | default (owner) |
| POST | `/custom-settings/{service}/retry` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/dashboard/live` | dashboard | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/dashboard/modes` | dashboard | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/dashboard/net` | dashboard | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/dashboard/setup` | dashboard | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/diagnostics/send` | diagnostics | 4 | owner-only | write method default (owner) |
| GET | `/diagnostics/settings` | diagnostics | 4 | owner-only | default (owner) |
| PUT | `/diagnostics/settings` | diagnostics | 4 | owner-only | write method default (owner) |
| GET | `/diagnostics/status` | diagnostics | 4 | owner-only | default (owner) |
| GET | `/direct` | direct | 4 | owner-only | default (owner) |
| PUT | `/direct` | direct | 4 | owner-only | write method default (owner) |
| GET | `/direct/cert` | direct | 4 | owner-only | default (owner) |
| GET | `/display/detected` | display | 4 | owner-only | default (owner) |
| GET | `/display/nextion` | display | 4 | owner-only | default (owner) |
| GET | `/display/nextion/buttons` | display | 4 | owner-only | default (owner) |
| PUT | `/display/nextion/buttons` | display | 4 | owner-only | write method default (owner) |
| POST | `/display/nextion/check` | display | 4 | owner-only | write method default (owner) |
| DELETE | `/display/nextion/files` | display | 4 | owner-only | write method default (owner) |
| POST | `/display/nextion/files` | display | 4 | owner-only | write method default (owner) |
| POST | `/display/nextion/load` | display | 4 | owner-only | write method default (owner) |
| POST | `/display/nextion/stop` | display | 4 | owner-only | write method default (owner) |
| PUT | `/display/oled-brightness` | display | 4 | owner-only | write method default (owner) |
| GET | `/display/wpsd-screen` | display | 4 | owner-only | default (owner) |
| PUT | `/display/wpsd-screen` | display | 4 | owner-only | write method default (owner) |
| GET | `/dmrgateway/custom-network/auto-rewrite` | dmrgateway | 4 | owner-only | default (owner) |
| PUT | `/dmrgateway/custom-network/auto-rewrite` | dmrgateway | 4 | owner-only | write method default (owner) |
| GET | `/dmrgateway/custom-networks` | dmrgateway | 4 | owner-only | default (owner) |
| POST | `/dmrgateway/custom-networks` | dmrgateway | 4 | owner-only | write method default (owner) |
| DELETE | `/dmrgateway/custom-networks/{id}` | dmrgateway | 4 | owner-only | write method default (owner) |
| PUT | `/dmrgateway/custom-networks/{id}/digit` | dmrgateway | 4 | owner-only | write method default (owner) |
| GET | `/faults` | faults | 4 | owner-only | default (owner) |
| GET | `/firmware-update` | firmware-update | 4 | owner-only | default (owner) |
| POST | `/firmware-update` | firmware-update | 4 | owner-only | write method default (owner) |
| POST | `/firmware-update/cancel` | firmware-update | 4 | owner-only | write method default (owner) |
| POST | `/firmware-update/continue` | firmware-update | 4 | owner-only | write method default (owner) |
| GET | `/firmware-update/kept/{id}` | firmware-update | 4 | owner-only | default (owner) |
| POST | `/firmware-update/put-back` | firmware-update | 4 | owner-only | write method default (owner) |
| GET | `/firstopen` | firstopen | 4 | owner-only | default (owner) |
| POST | `/firstopen/done` | firstopen | 4 | owner-only | write method default (owner) |
| GET | `/geolocate` | geolocate | 4 | owner-only | default (owner) |
| GET | `/gps` | gps | 4 | owner-only | default (owner) |
| PUT | `/gps` | gps | 4 | owner-only | write method default (owner) |
| POST | `/gps/detect` | gps | 4 | owner-only | write method default (owner) |
| GET | `/hostfiles/ids` | hostfiles | 4 | owner-only | default (owner) |
| GET | `/hostfiles/names` | hostfiles | 4 | owner-only | default (owner) |
| GET | `/hostfiles/settings` | hostfiles | 4 | owner-only | default (owner) |
| PUT | `/hostfiles/settings` | hostfiles | 4 | owner-only | write method default (owner) |
| GET | `/hostfiles/status` | hostfiles | 4 | owner-only | default (owner) |
| POST | `/hostfiles/update` | hostfiles | 4 | owner-only | write method default (owner) |
| GET | `/hostlists/{kind}` | hostfiles | 4 | owner-only | default (owner) |
| GET | `/hosts/custom` | hostfiles | 4 | owner-only | default (owner) |
| POST | `/hosts/custom` | hostfiles | 4 | owner-only | write method default (owner) |
| POST | `/hosts/custom/check` | hostfiles | 4 | owner-only | write method default (owner) |
| DELETE | `/hosts/custom/{mode}/{id}` | hostfiles | 4 | owner-only | write method default (owner) |
| PUT | `/hosts/custom/{mode}/{id}` | hostfiles | 4 | owner-only | write method default (owner) |
| GET | `/integrations` | integrations | 4 | owner-only | default (owner) |
| PUT | `/integrations/activity` | integrations | 4 | owner-only | write method default (owner) |
| POST | `/integrations/activity/places` | integrations | 4 | owner-only | write method default (owner) |
| DELETE | `/integrations/activity/places/{id}` | integrations | 4 | owner-only | write method default (owner) |
| PUT | `/integrations/activity/places/{id}` | integrations | 4 | owner-only | write method default (owner) |
| POST | `/integrations/activity/places/{id}/test` | integrations | 4 | owner-only | write method default (owner) |
| POST | `/integrations/activity/test` | integrations | 4 | owner-only | write method default (owner) |
| GET | `/integrations/grafana` | integrations | 4 | owner-only | default (owner) |
| PUT | `/integrations/heartbeat` | integrations | 4 | owner-only | write method default (owner) |
| POST | `/integrations/heartbeat/test` | integrations | 4 | owner-only | write method default (owner) |
| PUT | `/integrations/monitoring` | integrations | 4 | owner-only | write method default (owner) |
| POST | `/integrations/monitoring/token` | integrations | 4 | owner-only | write method default (owner) |
| PUT | `/integrations/mqtt` | integrations | 4 | owner-only | write method default (owner) |
| POST | `/integrations/mqtt/test` | integrations | 4 | owner-only | write method default (owner) |
| GET | `/levels` | modem | 4 | owner-only | default (owner) |
| POST | `/levels/put-back` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/receive` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/save` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/start` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/stop` | modem | 4 | owner-only | write method default (owner) |
| GET | `/levels/stream` | modem | 4 | owner-only | default (owner) |
| POST | `/levels/touch` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/transmit` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/tx/start` | modem | 4 | owner-only | write method default (owner) |
| POST | `/levels/tx/stop` | modem | 4 | owner-only | write method default (owner) |
| GET | `/license` | license | 4 | owner-only | default (owner) |
| POST | `/license/check` | license | 4 | owner-only | write method default (owner) |
| DELETE | `/license/checkout` | license | 4 | owner-only | write method default (owner) |
| POST | `/license/checkout` | license | 4 | owner-only | write method default (owner) |
| POST | `/license/claim` | license | 4 | owner-only | write method default (owner) |
| POST | `/license/extend` | license | 4 | owner-only | write method default (owner) |
| GET | `/license/portal-link` | license | 4 | owner-only | default (owner) |
| GET | `/license/store` | license | 4 | owner-only | default (owner) |
| PUT | `/license/store` | license | 4 | owner-only | write method default (owner) |
| GET | `/license/terms` | license | 4 | owner-only | default (owner) |
| POST | `/license/terms/agree` | license | 4 | owner-only | write method default (owner) |
| GET | `/license/terms/text` | license | 4 | owner-only | default (owner) |
| GET | `/live` | live | 4 | owner-only | default (owner) |
| PUT | `/live` | live | 4 | owner-only | write method default (owner) |
| POST | `/live/badge` | live | 4 | owner-only | write method default (owner) |
| GET | `/live/preview` | live | 4 | owner-only | default (owner) |
| GET | `/logs/counts` | logs | 4 | owner-only | default (owner) |
| GET | `/logs/detail` | logs | 4 | owner-only | default (owner) |
| PUT | `/logs/detail` | logs | 4 | owner-only | write method default (owner) |
| GET | `/logs/download` | logs | 4 | owner-only | default (owner) |
| GET | `/logs/entries` | logs | 4 | owner-only | default (owner) |
| POST | `/logs/save` | logs | 4 | owner-only | write method default (owner) |
| GET | `/logs/settings` | logs | 4 | owner-only | default (owner) |
| PUT | `/logs/settings` | logs | 4 | owner-only | write method default (owner) |
| GET | `/logs/sources` | logs | 4 | owner-only | default (owner) |
| GET | `/logs/status` | logs | 4 | owner-only | default (owner) |
| GET | `/logs/stream` | logs | 4 | owner-only | default (owner) |
| GET | `/manage` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/cw` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/dmr` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/mode` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/modes` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/paging/dapnet` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/paging/page` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| PUT | `/manage/paging/pagers` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| GET | `/manage/{id}` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/{id}/link` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| GET | `/manage/{network}/batch` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| GET | `/manage/{network}/search` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/manage/{network}/tg` | manage | 2 | operator/owner | operateRoute (operator/owner) |
| GET | `/modem/board` | modem | 1 | authenticated* | slice_11 (authenticated read) |
| PUT | `/modem/board` | modem | 4 | owner-only | write method default (owner) |
| GET | `/modem/boards` | modem | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/modem/detect` | modem | 4 | owner-only | write method default (owner) |
| GET | `/modem/firmware` | modem | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/modem/info` | modem | 4 | owner-only | default (owner) |
| GET | `/modem/lights` | modem | 4 | owner-only | default (owner) |
| PUT | `/modem/lights` | modem | 4 | owner-only | write method default (owner) |
| GET | `/modem/ports` | modem | 4 | owner-only | default (owner) |
| GET | `/modem/reset` | modem | 4 | owner-only | default (owner) |
| POST | `/modem/reset` | modem | 4 | owner-only | write method default (owner) |
| GET | `/mqtt/activity` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/history` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/history/export` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/mqtt/history/purge` | mqtt | 4 | owner-only | write method default (owner) |
| GET | `/mqtt/lastheard` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/latest` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/links` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/mode` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/status` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/mqtt/stream` | mqtt | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/network/import` | netsetup | 4 | owner-only | write method default (owner) |
| PUT | `/network/order` | netsetup | 4 | owner-only | write method default (owner) |
| GET | `/network/region` | netsetup | 4 | owner-only | default (owner) |
| PUT | `/network/region` | netsetup | 4 | owner-only | write method default (owner) |
| GET | `/network/saved` | netsetup | 4 | owner-only | default (owner) |
| POST | `/network/saved` | netsetup | 4 | owner-only | write method default (owner) |
| DELETE | `/network/saved/{uuid}` | netsetup | 4 | owner-only | write method default (owner) |
| POST | `/network/saved/{uuid}/connect` | netsetup | 4 | owner-only | write method default (owner) |
| GET | `/network/scan` | netsetup | 4 | owner-only | default (owner) |
| GET | `/network/settings` | netsetup | 4 | owner-only | default (owner) |
| PUT | `/network/settings` | netsetup | 4 | owner-only | write method default (owner) |
| GET | `/network/signin` | netsetup | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/network/signin/check` | netsetup | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/network/signin/open` | netsetup | 2 | operator/owner | operateRoute (operator/owner) |
| GET | `/network/status` | netsetup | 4 | owner-only | default (owner) |
| GET | `/outbound` | outbound | 4 | owner-only | default (owner) |
| PUT | `/outbound` | outbound | 4 | owner-only | write method default (owner) |
| GET | `/people` | auth | 4 | owner-only | default (owner) |
| POST | `/people` | auth | 4 | owner-only | write method default (owner) |
| DELETE | `/people/invites/{id}` | auth | 4 | owner-only | write method default (owner) |
| GET | `/people/log` | auth | 4 | owner-only | default (owner) |
| DELETE | `/people/{login}` | auth | 4 | owner-only | write method default (owner) |
| PUT | `/people/{login}` | auth | 4 | owner-only | write method default (owner) |
| POST | `/people/{login}/signout` | auth | 4 | owner-only | write method default (owner) |
| GET | `/preferences` | configstore | 1 | authenticated* | slice_11 (authenticated read) |
| PATCH | `/preferences` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/profiles` | profiles | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/profiles` | profiles | 4 | owner-only | write method default (owner) |
| POST | `/profiles/import` | profiles | 4 | owner-only | write method default (owner) |
| POST | `/profiles/keep` | profiles | 4 | owner-only | write method default (owner) |
| GET | `/profiles/schedule` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/fire` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/fire/back` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/missed/again` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/missed/dismiss` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/net` | profiles | 4 | owner-only | write method default (owner) |
| DELETE | `/profiles/schedule/{id}` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| PUT | `/profiles/schedule/{id}` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/{id}/keep` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/{id}/putback` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/schedule/{id}/skip` | profiles | 3 | owner/priv-operator | profiles/schedule family |
| POST | `/profiles/undo` | profiles | 4 | owner-only | write method default (owner) |
| DELETE | `/profiles/{id}` | profiles | 4 | owner-only | write method default (owner) |
| PATCH | `/profiles/{id}` | profiles | 4 | owner-only | write method default (owner) |
| PUT | `/profiles/{id}` | profiles | 4 | owner-only | write method default (owner) |
| GET | `/profiles/{id}/diff` | profiles | 4 | owner-only | default (owner) |
| POST | `/profiles/{id}/duplicate` | profiles | 4 | owner-only | write method default (owner) |
| GET | `/profiles/{id}/export` | profiles | 4 | owner-only | default (owner) |
| POST | `/profiles/{id}/switch` | profiles | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/pull/read` | pull | 4 | owner-only | write method default (owner) |
| GET | `/radio/checks` | radio | 4 | owner-only | default (owner) |
| POST | `/radio/checks` | radio | 4 | owner-only | write method default (owner) |
| POST | `/radio/checks/fix` | radio | 4 | owner-only | write method default (owner) |
| GET | `/radio/dialplan` | radio | 4 | owner-only | default (owner) |
| PUT | `/radio/dialplan` | radio | 4 | owner-only | write method default (owner) |
| GET | `/radio/dialplan/contacts.csv` | radio | 4 | owner-only | default (owner) |
| POST | `/radio/dialplan/try` | radio | 4 | owner-only | write method default (owner) |
| GET | `/radio/dstar/router` | radio | 4 | owner-only | default (owner) |
| PUT | `/radio/dstar/router` | radio | 4 | owner-only | write method default (owner) |
| GET | `/radio/freqclash` | radio | 4 | owner-only | default (owner) |
| POST | `/radio/freqclash/hold` | radio | 4 | owner-only | write method default (owner) |
| POST | `/radio/freqclash/ok` | radio | 4 | owner-only | write method default (owner) |
| POST | `/radio/freqclash/resume` | radio | 4 | owner-only | write method default (owner) |
| GET | `/radio/pocsag/filters` | radio | 4 | owner-only | default (owner) |
| PUT | `/radio/pocsag/filters` | radio | 4 | owner-only | write method default (owner) |
| GET | `/radio/relink` | radio | 4 | owner-only | default (owner) |
| PUT | `/radio/relink` | radio | 4 | owner-only | write method default (owner) |
| POST | `/radio/restart` | radio | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/restore/inspect` | restore | 4 | owner-only | write method default (owner) |
| GET | `/restore/last` | restore | 4 | owner-only | default (owner) |
| POST | `/restore/reviewed` | restore | 4 | owner-only | write method default (owner) |
| POST | `/restore/seen` | restore | 4 | owner-only | write method default (owner) |
| POST | `/restore/waiting` | restore | 4 | owner-only | write method default (owner) |
| POST | `/restore/{id}` | restore | 4 | owner-only | write method default (owner) |
| GET | `/rfremote` | rfremote | 4 | owner-only | default (owner) |
| PUT | `/rfremote` | rfremote | 4 | owner-only | write method default (owner) |
| PUT | `/rfremote/listen` | rfremote | 4 | owner-only | write method default (owner) |
| PUT | `/rfremote/pin` | rfremote | 4 | owner-only | write method default (owner) |
| POST | `/rfremote/try` | rfremote | 4 | owner-only | write method default (owner) |
| GET | `/rigs` | rigs | 4 | owner-only | default (owner) |
| POST | `/rigs` | rigs | 4 | owner-only | write method default (owner) |
| DELETE | `/rigs/{id}` | rigs | 4 | owner-only | write method default (owner) |
| PATCH | `/rigs/{id}` | rigs | 4 | owner-only | write method default (owner) |
| GET | `/rollcall` | rollcall | 2 | operator/owner | operateRoute (operator/owner) |
| DELETE | `/rollcall/checkin` | rollcall | 2 | operator/owner | operateRoute (operator/owner) |
| GET | `/rollcall/checkin` | rollcall | 2 | operator/owner | operateRoute (operator/owner) |
| POST | `/rollcall/checkin` | rollcall | 2 | operator/owner | operateRoute (operator/owner) |
| PUT | `/rollcall/favorites/{id}` | rollcall | 2 | operator/owner | operateRoute (operator/owner) |
| PUT | `/rollcall/net-first` | rollcall | 4 | owner-only | write method default (owner) |
| GET | `/rollcall/nets/{id}` | rollcall | 2 | operator/owner | operateRoute (operator/owner) |
| DELETE | `/rollcall/reminders/{id}` | rollcall | 4 | owner-only | write method default (owner) |
| PUT | `/rollcall/reminders/{id}` | rollcall | 4 | owner-only | write method default (owner) |
| GET | `/secrets` | manage | 4 | owner-only | default (owner) |
| DELETE | `/secrets/{network}` | manage | 4 | owner-only | write method default (owner) |
| PUT | `/secrets/{network}` | manage | 4 | owner-only | write method default (owner) |
| GET | `/security` | auth | 4 | owner-only | default (owner) |
| PUT | `/security/account-reset` | auth | 4 | owner-only | write method default (owner) |
| POST | `/security/password` | auth | 4 | owner-only | write method default (owner) |
| PUT | `/security/private-dashboard` | auth | 4 | owner-only | write method default (owner) |
| PUT | `/security/recovery` | auth | 4 | owner-only | write method default (owner) |
| PUT | `/security/ssh` | auth | 4 | owner-only | write method default (owner) |
| DELETE | `/security/ssh/keys` | auth | 4 | owner-only | write method default (owner) |
| POST | `/security/ssh/keys` | auth | 4 | owner-only | write method default (owner) |
| GET | `/security/tokens` | auth | 4 | owner-only | default (owner) |
| POST | `/security/tokens` | auth | 4 | owner-only | write method default (owner) |
| DELETE | `/security/tokens/{id}` | auth | 4 | owner-only | write method default (owner) |
| GET | `/services` | services | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/services/{id}` | services | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/services/{id}/disable` | services | 4 | owner-only | write method default (owner) |
| POST | `/services/{id}/enable` | services | 4 | owner-only | write method default (owner) |
| POST | `/services/{id}/restart` | services | 4 | owner-only | write method default (owner) |
| POST | `/services/{id}/start` | services | 4 | owner-only | write method default (owner) |
| POST | `/services/{id}/stop` | services | 4 | owner-only | write method default (owner) |
| DELETE | `/settings-view/hint` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/settings-view/hint` | configstore | 4 | owner-only | default (owner) |
| GET | `/settings/shipped` | configstore | 4 | owner-only | default (owner) |
| GET | `/snapshot-settings` | configstore | 4 | owner-only | default (owner) |
| PUT | `/snapshot-settings` | configstore | 4 | owner-only | write method default (owner) |
| GET | `/stats` | mqtt | 4 | owner-only | default (owner) |
| GET | `/stats/export` | mqtt | 4 | owner-only | default (owner) |
| GET | `/status` | status | 0 | public-no-auth | /api/v1/status (public) |
| POST | `/support` | support | 4 | owner-only | write method default (owner) |
| POST | `/support/answered` | support | 4 | owner-only | write method default (owner) |
| GET | `/support/answers` | support | 4 | owner-only | default (owner) |
| GET | `/support/summary` | support | 4 | owner-only | default (owner) |
| POST | `/support/summary` | support | 4 | owner-only | write method default (owner) |
| GET | `/support/tickets` | support | 4 | owner-only | default (owner) |
| GET | `/support/tickets/{number}` | support | 4 | owner-only | default (owner) |
| POST | `/support/tickets/{number}/reply` | support | 4 | owner-only | write method default (owner) |
| GET | `/system` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/clock` | admin | 4 | owner-only | slice_4 sensitive-system (owner) |
| GET | `/system/cpu` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/details` | admin | 4 | owner-only | slice_4 sensitive-system (owner) |
| GET | `/system/discovery` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| PUT | `/system/discovery` | admin | 4 | owner-only | write method default (owner) |
| GET | `/system/disk` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/host` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/integrity` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/system/integrity/check` | admin | 4 | owner-only | write method default (owner) |
| POST | `/system/integrity/notice` | admin | 4 | owner-only | write method default (owner) |
| GET | `/system/integrity/repair` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/system/integrity/repair` | admin | 4 | owner-only | write method default (owner) |
| GET | `/system/licenses/{path}` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/memory` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/metrics` | admin | 4 | owner-only | slice_4 sensitive-system (owner) |
| GET | `/system/network` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/open-source` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/power` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/system/processes` | admin | 4 | owner-only | slice_4 sensitive-system (owner) |
| GET | `/system/processes/settings` | admin | 4 | owner-only | slice_4 sensitive-system (owner) |
| PUT | `/system/processes/settings` | admin | 4 | owner-only | write method default (owner) |
| GET | `/system/temperature` | admin | 1 | authenticated* | slice_11 (authenticated read) |
| GET | `/talk` | manage | 4 | owner-only | default (owner) |
| GET | `/talk/call` | manage | 4 | owner-only | default (owner) |
| POST | `/talk/operator` | manage | 4 | owner-only | write method default (owner) |
| GET | `/testing` | testing | 4 | owner-only | default (owner) |
| GET | `/testing/ask` | testing | 4 | owner-only | default (owner) |
| POST | `/testing/ask/later` | testing | 4 | owner-only | write method default (owner) |
| POST | `/testing/ask/send` | testing | 4 | owner-only | write method default (owner) |
| POST | `/testing/feedback` | testing | 4 | owner-only | write method default (owner) |
| GET | `/testing/reports/{id}` | testing | 4 | owner-only | default (owner) |
| POST | `/testing/reports/{id}/reply` | testing | 4 | owner-only | write method default (owner) |
| GET | `/tgnames/listed` | tgnames | 4 | owner-only | default (owner) |
| GET | `/tgnames/mine` | tgnames | 4 | owner-only | default (owner) |
| PUT | `/tgnames/mine` | tgnames | 4 | owner-only | write method default (owner) |
| GET | `/tgnames/network` | tgnames | 4 | owner-only | default (owner) |
| POST | `/tgnames/parse` | tgnames | 4 | owner-only | write method default (owner) |
| GET | `/themes` | themes | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/themes` | themes | 4 | owner-only | write method default (owner) |
| DELETE | `/themes/{id}` | themes | 4 | owner-only | write method default (owner) |
| PUT | `/themes/{id}` | themes | 4 | owner-only | write method default (owner) |
| GET | `/updates` | updates | 4 | owner-only | default (owner) |
| POST | `/updates/check` | updates | 4 | owner-only | write method default (owner) |
| POST | `/updates/clean` | updates | 4 | owner-only | write method default (owner) |
| POST | `/updates/install` | updates | 4 | owner-only | write method default (owner) |
| POST | `/updates/restart` | updates | 4 | owner-only | write method default (owner) |
| PUT | `/updates/settings` | updates | 4 | owner-only | write method default (owner) |
| PUT | `/updates/zone` | updates | 4 | owner-only | write method default (owner) |
| GET | `/voice/listen` | voice | 4 | owner-only | default (owner) |
| GET | `/voice/stream` | voice | 1 | authenticated* | slice_11 (authenticated read) |
| POST | `/watchdog/reset/{service}` | watchdog | 4 | owner-only | write method default (owner) |
| GET | `/watchdog/settings` | watchdog | 4 | owner-only | default (owner) |
| PUT | `/watchdog/settings` | watchdog | 4 | owner-only | write method default (owner) |
| GET | `/watchdog/status` | watchdog | 4 | owner-only | default (owner) |
| GET | `/wpsd-updates` | wpsd-updates | 4 | owner-only | default (owner) |
| POST | `/wpsd-updates/action` | wpsd-updates | 4 | owner-only | write method default (owner) |
| POST | `/wpsd-updates/check` | wpsd-updates | 4 | owner-only | write method default (owner) |
| GET | `/wpsd-updates/newest` | wpsd-updates | 4 | owner-only | default (owner) |
| PUT | `/wpsd-updates/settings` | wpsd-updates | 4 | owner-only | write method default (owner) |
| GET | `/ysf/dgid` | ysf | 4 | owner-only | default (owner) |
| PUT | `/ysf/dgid` | ysf | 4 | owner-only | write method default (owner) |

