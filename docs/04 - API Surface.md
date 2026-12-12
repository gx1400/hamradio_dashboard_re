# 04 — API Surface (Swagger / OpenAPI)

**Question: what functions does the Swagger API include? — Answered.**

## How it's served & recovered
- The API is **self-documented with Swagger** (`swaggo`): Swagger-UI assets (`dist/swagger-ui-bundle.js`, `dist/swagger-ui.css`, `dist/oauth2-redirect.html`) are `embed`-ed in `wpsd` and served at `/api/docs/index.html`; the spec at `/api/docs/doc.json`. **Observed.**
- The spec ships inside the binary as `embedded/api.json.gz`. I carved it out → `extracted/apidoc/api_doc_0x1410c40.json` (1.14 MB). **Observed.**
- A second carved file `api_doc_0x36ec080.json` is a **JSON Schema** (61 definitions) — the settings/config schema used to validate preferences/profiles. **Observed** (nature) / **inferred** (purpose).

## Spec facts (observed)
| | |
|---|---|
| Format | OpenAPI **2.0** (Swagger) |
| Title / version | **WPSD Palisade API** v1.0 |
| basePath | `/api/v1` |
| Paths | **334** |
| Operations | **399** (GET 164, POST 148, PUT 63, DELETE 20, PATCH 4) |
| Schemas (`definitions`) | 495 |
| Top-level tags | core, services, system |
| Auth | **`BearerAuth`** — API token from *System > Security* sent as `Authorization: Bearer wpsd_...`; otherwise the dashboard **login cookie** is used |

Full human-readable list: `extracted/apidoc/endpoints.md`. Handler source files (109): `extracted/handlers.txt`.

## Functional map (operations grouped by operation-tag)
*Observed from the spec. Counts are operations, not paths.*

| Area | Ops | What it covers |
|---|---|---|
| config | 37 | read/write device configuration (gateways, modes, settings) |
| admin | 31 | host settings, power (`/system/power`), name, privileged admin ops |
| system | 31 | system info, power, console, reset, services supervision |
| profiles | 28 | config profiles: list/create/schedule/keep/first (SQLite-backed) |
| backup | 17 | auto + manual backup, restore-fit |
| manage | 16 | management operations (updates, control) |
| integrations | 15 | 3rd-party integrations (APRS, DAPNET, callsign lookup, etc.) |
| modem | 15 | MMDVM modem detect/boards/report/reset/presence/lights |
| network | 15 | Wi-Fi/Ethernet, addresses, DNS, captive-portal setup |
| support | 15 | support tickets, answers, files, diagnostics bundle |
| levels | 11 | audio/RF level setup (`/levels/start`, `/levels/touch`) |
| logs | 11 | error log, log detail, pruning |
| security | 11 | SSH keys, recovery codes, sign-in, access control |
| display | 10 | OLED/Nextion screens, brightness, layouts |
| mqtt | 10 | MQTT broker status/clients/messages |
| rollcall | 9 | roll-call / net logging |
| cast | 9 | "CAST" screen-firmware / presets |
| auth (+Auth) | 9 | login, reset code, PIN, terms |
| calibration | 8 | modem calibration (auto/manual, offsets) |
| dashboard | 8 | dashboard state/badges/tour |
| people | 7 | people/alerts directory (SQLite-backed) |
| services | 7 | start/stop/restart gateway systemd units |
| custom-settings | 7 | custom INI overrides, custom hosts |
| dmrgateway | 6 | DMR gateway specifics (TG whitelists, rewrite) |
| hostfiles | 6 | host/talkgroup file management |
| rfremote | 5 | RF remote control |
| hosts / hostlists | 6 | host lists |
| talkgroups / tgnames | 10 | talkgroup names/lists |
| airtest | 4 | vocoder "air test" self-check |
| aprs | 4 | APRS SSIDs/config |
| diagnostics | 4 | diagnostics |
| watchdog | 4 | watchdog settings |
| preferences | 4 | UI preferences/page filters |
| direct | 3 | `wpsd.direct` remote-access key |
| live | 5 | live dashboard / voice stream (WebSocket) |
| stats | 2 | statistics |

Plus license/entitlement endpoints (`/license/*`, `/v1/license/extend`) tied to `license.wpsd.radio` and the `wpsd.direct` service. **Observed** route strings.

## Notable non-`/api/v1` endpoints (observed)
- `/api/setup/session`, `/api/setup/handoff` — first-boot **captive-portal** setup (with embedded DNS on `[::1]:53`).
- `/api/docs/{index.html,doc.json,wpsd.css}` — Swagger UI.
- `/debug/pprof/*` — Go pprof profiling.
- `/api/v1/voice/stream`, `/api/v1/live/*` — WebSocket live data/voice.

## Open
- Operation-level request/response schema detail is in the carved spec but not yet summarized here; `endpoints.md` has summaries. Deep per-endpoint behavior (side effects, which call the helper) → Phase 1.
