# The Supervisor is the sole owner of every Device connection

## Context

The AC Units tolerate **one client connection at a time** (verified live: a Unit
refuses back-to-back TCP connects). The Mobilus gateway is MQTT-based (port 8884)
and is *not* known to have this limit. Separately, we want continuous polling for
metrics across all Devices, and a Grafana scrape must never trigger a live Device
call. With the web app and a separate poller container both connecting, the Units'
single-client limit means they collide at the hardware (an in-process lock can't
serialize across containers); and even where there is no hardware limit (Blinds),
having two independent owners and two caches of the same state is needless
duplication.

## Decision

A single long-lived service, the **Supervisor**, owns every live Device
connection. It polls state on a cadence, caches the last-known values, and
serializes all user commands behind itself. The web app never connects to a Device
directly: it reads cached state and submits commands through the Supervisor's HTTP
API (`GET /state`, `POST /command`, `GET /metrics`). A metrics scrape reads only
the cache and never triggers a live Device call.

## Considered Options

- **Web app owns connections, poller reads its cache** — works only while the web
  app is the single connection holder; makes telemetry depend on the web app being
  up, and leaves the web app as the thing that must serialize. Rejected: puts the
  scarce resource behind the wrong service.
- **Accept races, rely on retries** — keep both containers connecting and lean on
  the existing 3×-retry backoff. Rejected: every scrape can stomp a user command;
  contention shows up as latency and log noise.
- **Message queue / shared datastore between web and owner** — decouples the two,
  but adds a broker/store container and makes "what just happened" harder to trace.
  Rejected for now in favour of synchronous HTTP, which the Supervisor already
  needs for `/metrics` and which keeps request logs readable.

## Consequences

- The web app becomes a thin proxy; its current direct `BlindsClient`/`ACClient`
  calls move into the Supervisor.
- The Supervisor is a single point of failure: if it's down, there is no control
  and no fresh state. Acceptable for a single-household system.
- The never-scrape-the-gateway rule is now structural, not a convention — nothing
  but the Supervisor *can* reach a Device.
