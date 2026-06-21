# electric-eye — Master Plan

> **Domain model & vocabulary:** see [`CONTEXT.md`](CONTEXT.md) — Device (supertype),
> Blind (Shutter / Tilt blind), Unit, Group (Room / Floor / Tag roles), Supervisor,
> Gateway, Last-seen. Architectural decisions live in [`docs/adr/`](docs/adr/).

---

## Blinds (Mobilus Cosmo GTW)

### Bugs
- [ ] Room/group slider doesn't update individual device sliders after a command — stays stale until page reload
- [ ] Device types not visible on room/group cards — only on individual device rows
- [ ] `deviceKind` returns `'blind'` for the **tilt** kind — backwards under the agreed vocabulary (`Blind` = family; tilt kind = "Tilt blind"). Rename the kind label.

### Core changes needed — type-7 tilt blinds (COSMO_CZR)
The entire command model for type-7 differs from type-1/3. The existing `_map_percent_for_type` / `control_many_varied` approach was designed for a wrong mental model and must be replaced.

- [x] **Add tilt endpoint** `POST /api/devices/{id}/tilt` with body `{tilt: 0–100}` — sends `X%` to type-7 only; reject on type-1/3
- [x] **Guard `/set` (position)** — blocks with 400 on type-7 devices/groups, pointing to `/tilt` instead
- [x] **Group tilt** `POST /api/groups/{name}/tilt` — skip type-1/3 devices in mixed groups
- [x] **CLI** `ee blinds tilt <device> <value>` for type-7 devices (steps: 0, 30-100 by 10, matching the web UI)
- [x] **Remove/replace** `_map_percent_for_type` and the mixed-type `_control_many` path — deleted, along with the now-unused `control_many_varied`
- [ ] **State parsing** — `DOWN:X$` for type-7 means tilt=X (direction field is informational only, not a position); `parse_blind_value` already handles this correctly but callers should not treat `direction` as a position indicator

### Todo
- [x] **Group roles in config** — each `[groups]` entry declares its role (`room` | `floor` | `tag`) via an inline table in `devices.toml`; frontend reads the role instead of guessing from hardcoded JS lists. See [ADR-0002](docs/adr/0002-group-roles-declared-in-config.md). (A Room *holding Devices of any kind* — Blinds + its Unit — is still pending under Gap 2.)
- [ ] **Last-seen health** — there is **no** per-Blind reachability from the gateway (see Protocol research). Health = *last-seen age* derived from each event's `inserttime`; flag Devices past a threshold. Note the signal differs by kind: for Units/Gateway it's last successful poll (true liveness), for an individual Blind it's last activity (large age is normal).
- [x] Type-7 tilt blind percentage mapping — **resolved via live testing + HA integration source.** See Protocol research below. Core changes to API/CLI still needed (see Bugs).
- [ ] README: setup instructions (docker compose, env vars, devices.toml)

### Later
- [ ] Scheduling — open/close at sunrise/sunset or specific times
- [ ] Scene support — e.g. "movie mode" = salon 80%, antresola 100%
- [ ] Wind rule — auto-close shutters (rolety) only, leave tilt blinds; needs wind data source + scheduler
- [ ] iOS app (SwiftUI, direct MQTT/WebSocket to gateway)

### Protocol research
- **Resolved — no reachability signal.** `current_state` returns a list of *events*, each `{device_id, value, event_number, inserttime, …}` — the last-known event per device. There is **no** `reachable`/`online`/`rssi` field. Blinds emit events only on command, so `inserttime` = "last commanded", not "alive now". Polling Blinds on a heartbeat adds nothing.
- **Note — native places/groups.** `devices_list` carries `assigned_place_ids` and `assigned_group_ids`: the gateway has its *own* rooms/groups, parallel to our `[groups]`. Consider reusing them when wiring Rooms.
- **Resolved — type-7 (COSMO_CZR) command model.** Confirmed via live testing on Salon Kominek devices (IDs 9, 10, 11) + `zpieslak/mobilus-client-home-assistant` source (`cover.py`, `const.py`):
  - **Type 1/3 (SENSO/CMR, roller shutters):** `X%` = position (0=open, 100=closed); UP/DOWN/STOP = movement direction. No tilt.
  - **Type 7 (COSMO_CZR, tilt blinds):** `X%` = **tilt** command (NOT position). Position only moves via UP/DOWN/STOP — there is no percentage-based position command.
  - **Tilt range (type 7):** `0$`–`29$` = fully closed; `30$` = first visible slat opening; `100$` = fully open. Intermediate values give visible gradations (only 3–4 perceptually distinct steps in practice).
  - **Direction matters for tilt:** `DOWN:X$` = slats open at X; `UP:X$` = slats always fully closed regardless of X. The gateway always appends last-known tilt to any command reply (e.g. sending `UP` yields state `UP:50$`).
  - **State format:** `DOWN:X$` (direction:tilt) — `parse_blind_value()` already handles this; `direction` field is informational, not a position.
- [ ] Document full MQTT message flow (connect, subscribe, publish, login handshake, command/response)
- [ ] Understand what the Mobilus Dom mobile app does differently (same commands? polling frequency? reconnect behaviour?)

---

## AC (Vivax / Midea LAN)

Status: **implemented & tested live** — `electric_eye/ac.py` (async msmart-ng wrapper), CLI `ee ac`, web `/api/ac`. Verified against unit `net_ac_0E3E`.

### How we connected
- Protocol confirmed via **Wireshark ARP MITM** — Wireshark identified traffic as `GDMideaAirCo` (Midea LAN). **Not Tuya** — msmart-ng, not tinytuya.
- Discovery: `uv run msmart-ng discover -d <ip>` — auth via built-in cloud credentials, no account needed.
- token + key are per-device and stable → store in `devices.toml` (gitignored). The local session key is renegotiated on each connect.
- **One TCP client at a time:** the unit refuses back-to-back connections, so the client disconnects after every op and retries transient timeouts. Send multiple settings in a single `apply()` rather than chaining calls.

### Known devices
| Key | Name | IP | Device ID | MAC |
|---|---|---|---|---|
| unit1 | net_ac_0E3E | 192.168.68.61 | 152832117775694 | bc:04:35:23:0e:3e |

`.60` (MAC `c0:84:ff:7e:96:ea`) is likely a second AC — discover it to add. Rename `unit1` to the room once known.

### What this unit can do (queried live)
Target temp **16–30 °C**. Sensors read back: indoor temp, **outdoor temp** (bonus), plus mode/fan/swing/target, `filter_alert`, `error_code`, `defrost`.

**Wired into `ee ac` + `/api/ac`:**
- power on/off
- mode: auto, cool, dry, heat, fan_only
- target temperature
- fan: silent, low, medium, high, auto, max — or custom 1–100
- swing: off, horizontal, vertical, both

**Supported by the unit, reachable via `ACClient.apply(unit, <prop>=…)` but no dedicated command yet:**
- toggles: turbo, eco, freeze_protection, sleep, purifier, follow_me, cascade, beep
- per-axis swing angles (horizontal/vertical, 5 steps each)
- display on/off — via `toggle_display()` only (no `apply()` setter)

**NOT supported on this unit:** indoor **humidity** (no sensor), **energy / power** stats, aux heat, rate-select.

### Commands
```
ee ac list                  # configured units
ee ac status <unit>         # full state (JSON)
ee ac capabilities <unit>   # what the unit supports
ee ac on|off <unit>
ee ac set  <unit> <temp>    # target °C
ee ac fan  <unit> <silent|low|medium|high|auto|max|1-100>
ee ac mode <unit> <auto|cool|dry|heat|fan_only>
ee ac swing <unit> <off|vertical|horizontal|both>
```
Web mirror: `GET /api/ac`, `GET /api/ac/{unit}`, `…/{unit}/capabilities`, `POST …/{unit}/on|off`, `POST …/{unit}/set` `{temperature, mode, fan_speed, swing}`.

### Config (`devices.toml`, gitignored)
```toml
[ac.unit1]
name  = "net_ac_0E3E"
ip    = "192.168.68.61"
id    = 152832117775694
token = "a8b1…c39"   # from: uv run msmart-ng discover -d <ip>
key   = "b350…edb"
```

### Todo
- [ ] Discover remaining units (`.60` + others from TP-Link app); rename keys to rooms
- [x] Wire the Climate tab in the web UI (built in the working tree — `renderClimate` / `doAcAction` / `loadClimate`)
- [ ] ~~Serialize web control per unit (per-`asyncio.Lock`)~~ — **superseded by the Supervisor** ([ADR-0001](docs/adr/0001-supervisor-owns-all-device-connections.md)). An in-process lock can't serialize the web container against the poller container; the Unit's one-TCP-client limit is per-Unit hardware. The Supervisor owns the connection and serializes reads+writes; the web app stops talking to Units directly.

---

## Cameras (Dahua — bypass NVR)

### Later
- [ ] Discover cameras on local network (may be on a separate PoE subnet behind the NVR)
- [ ] Talk to cameras directly via Dahua HTTP API (digest auth, CGI endpoints)
- [ ] Live RTSP stream viewing
- [ ] Motion detection events
- [ ] Own recording/storage

---

## Observability — Metrics & Grafana

Goal: poll all Devices and graph history in Grafana — AC temperature, indoor + outdoor (headline; no humidity on this hardware) plus blind positions / last-seen.

### Headline finding (resolved)
- AC module is **built** (`ac.py`, Midea/`msmart-ng`). But the live unit has **no humidity sensor and no energy stats** — it reports **indoor + outdoor temperature only**. So the original "temp *and* humidity from AC" goal isn't achievable on this hardware; AC telemetry is temperature-only (outdoor temp is an unexpected bonus).

### Phasing (the spine)
- **Phase 1 — blinds.** `current_state` gives position % and UP/DOWN/STOP per Device, plus each event's `inserttime` — **no sensors, no reachability** (see Blinds → Protocol research). Health is *last-seen age* from `inserttime`, not a live probe.
- **Phase 2 — AC.** indoor temp, outdoor temp, target temp, mode, power, fan (no humidity/energy). Backend ready — the Supervisor calls `ACClient.status()`.

### Data store — pick VictoriaMetrics
Dataset is tiny (~25 devices @ 30–60s), so retention/cardinality are non-issues; the choice is ergonomics.
- **VictoriaMetrics** *(recommended)* — Prometheus-compatible, Grafana-native, small footprint, long retention by default. The Supervisor exposes `/metrics`, VM scrapes it.
- **Prometheus** — same model, shorter default retention; drop-in alternative.
- **InfluxDB** — IoT-classic, push + built-in downsampling; heavier.
- **TimescaleDB / Postgres** — only if we also want SQL + a relational audit log of commands; heaviest.

**Hard constraint:** a Grafana query / scrape must **never** trigger a live gateway call. The Supervisor owns cadence and serves last-known cached values.

### Supervisor — sole connection owner (separate container)
See [ADR-0001](docs/adr/0001-supervisor-owns-all-device-connections.md). One long-lived service owns **every** live Device connection (Blinds + Units) — nothing else, not the web app nor a scrape, connects to a Device directly. This makes the hard constraint structural rather than a convention, and gives one cache + one `/metrics` for all Devices. It also serializes the AC's one-client-at-a-time limit across containers (the gateway is MQTT and not known to share that limit; Blinds are folded in for uniformity, not necessity).
- **HTTP surface:** `GET /state` (cached), `POST /command` (serialized), `GET /metrics` (scraped). The web app proxies user actions to these.
- Own service + logs (matches our observability preference); added to docker-compose.
- Cadence split: **AC ~30–60s** (continuous sensors); **blinds slow heartbeat / record-on-command** (position changes only on command; polling adds nothing but refreshes connection-liveness).

### Metric model
- **Fat labels** on every series: `room`, `floor`, `kind`, `name`, `device` directly on each metric (no info-metric join). Justified by tiny cardinality (~25 Devices) and rare Room moves; it's a deliberate deviation from the Prometheus info-metric convention, chosen for join-free queries.
- Per-kind measurements (`blind position` vs `ac indoor/outdoor/target temp`, mode, power, fan); shared across kinds: `last_seen` age.

### Grafana integration
- **Baseline:** standalone Grafana container, linked from the dashboard. Zero coupling.
- **Stretch:** iframe-embed temperature panels into the existing **Climate tab** (already built). Needs `allow_embedding=true` + anonymous read-only org.

### Todo
- [ ] Build the **Supervisor** service: owns Blinds + Unit connections, caches state, exposes `GET /state` / `POST /command` / `GET /metrics`
- [ ] Repoint the web app at the Supervisor's HTTP API (drop direct `BlindsClient` / `ACClient` calls from `web.py`)
- [ ] Phase 1: Supervisor exposes Blinds state + `last_seen` → `/metrics` (fat labels)
- [ ] Add VictoriaMetrics + Grafana to docker-compose; provision datasource + dashboard
- [ ] Phase 2: extend the Supervisor with AC sensors
- [ ] Stretch: embed Climate-tab panels (`allow_embedding`, anon org)

---

## DevOps / Infrastructure

### Decisions made
- **Branch strategy:** trunk-based — short-lived feature branches → PR → main; releases via git tags
- **Registry:** GHCR (`ghcr.io/fdanieluk/electric-eye`)
- **Image tags:** `<git-sha>` on every merge to main; `1.2.3` (semver, no `v` prefix) on tag push; no `latest`
- **Deployment:** manual `docker compose pull && docker compose up -d` on server for now

### Done
- [x] Branch protection on `main`
- [x] Dockerfile (Python 3.13, uv, two-stage sync for layer caching)
- [x] GH Actions workflow (`build-push.yml`) — builds on PR, pushes to GHCR on merge/tag, `workflow_dispatch` for manual runs

### Todo
- [x] Merge `devops/ci-cd` PR and push `v1.0.0` tag to publish first image
- [ ] Add `ruff` to dev dependencies and add lint step to the workflow
- [ ] Decide on deployment automation (Watchtower vs webhook vs manual)
