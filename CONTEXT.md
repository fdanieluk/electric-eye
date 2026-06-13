# electric-eye

Home-automation control plane for one household: Mobilus blinds, Vivax/Midea air
conditioners, and (planned) Dahua cameras, exposed through a CLI and a localhost
web app. This glossary fixes the words we use for the things in that house.

## Language

### Devices

**Device**:
The supertype — anything the system controls or polls: a Blind, a Unit, or
(planned) a Camera. Note: the code/API currently uses "device" narrowly to mean a
Blind (`/api/devices`, `load_devices`); that is legacy scope, not the canonical
meaning.
_Avoid_: thing, endpoint, gadget

### Collections

**Group**:
A named set of Devices that act together. The single storage concept — every Room,
Floor, and Tag *is* a Group playing a declared role.
_Avoid_: collection, set

**Room**:
A Group that maps to one physical room. May contain Devices of any kind — its
Blinds, its Unit, a future Camera — not just Blinds.
_Avoid_: zone, area

**Floor**:
A Group spanning a whole storey (`parter` = ground, `piętro` = upper).
_Avoid_: level, storey

**Tag**:
A Group that cuts across Rooms to gather Devices of one kind (e.g. all Shutters).
_Avoid_: label, category

**Role**:
Which of Room / Floor / Tag a Group is. Declared on the Group, not inferred from
its name.

### Blinds

**Blind**:
A window covering on the Mobilus gateway; the family term. Realized as either a
Shutter or a Tilt blind. (The bare word means the *family*, never the tilt kind.)
_Avoid_: shade, cover

**Shutter**:
A roller Blind (gateway types 1 and 3, Polish *roleta*) that only travels up/down.
_Avoid_: roller, roller blind

**Tilt blind**:
A Blind whose slats tilt (gateway type 7, Polish *żaluzja*).
_Avoid_: venetian, lamella; and never bare "blind" for this kind

### Services

**Supervisor**:
The single service that owns every live Device connection. It polls Device state on
a cadence, caches the last-known values, and serializes all user commands behind
itself. No other process — not the web app, not a metrics scrape — ever connects to
a Device directly.
_Avoid_: poller, broker, daemon, agent

**Gateway**:
The Mobilus Cosmo hub the Blinds connect through (one per household, on the LAN).
Units have no gateway — they're reached directly over the LAN.
_Avoid_: hub, bridge, controller

**Last-seen**:
Time since the Supervisor last had fresh state for a Device — the single health
signal. Beware it means two things: for a Unit or the Gateway (both actively
polled) it's the last *successful poll*, i.e. real reachability; for an individual
Blind it's the last event timestamp, i.e. last *activity* (the gateway reports no
per-Blind liveness), so a large age is normal, not a fault.
_Avoid_: reachability (the gateway does not report it), online, heartbeat

### Climate

**Unit**:
A Device that is an air conditioner. A distinct kind of Device from a Blind —
reached directly over the LAN (no Gateway), different protocol, controlled and
displayed separately.
_Avoid_: AC device, climate device
