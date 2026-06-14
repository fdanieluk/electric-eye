# Group roles are declared in config, not inferred from names

## Context

CONTEXT.md defines a **Group** as the single storage concept — "every Room, Floor,
and Tag *is* a Group playing a declared role" — and states a Role is "declared on the
Group, **not inferred from its name**." The code did the opposite: `devices.toml
[groups]` was a flat `name = [ids]` map with no role, and the web UI hardcoded
`FLOOR_GROUPS = ["parter","pietro"]` / `TAG_GROUPS` and guessed each group's role from
its name.

That inference was the root cause of a real bug: floors and rooms were rendered by two
near-duplicate card functions, and only the room one grew an expand-to-devices toggle —
so floors couldn't be drilled into. Adding or renaming a group also meant editing
JavaScript constants, not just config.

## Decision

Each `[groups]` entry declares its role inline:

```toml
[groups]
salon  = { role = "room",  devices = [9, 10, 11] }
parter = { role = "floor", devices = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] }
rolety = { role = "tag",   devices = [0, 1, 2, 3, 4, 5, 6, 7, 8, 12, ...] }
```

Valid roles are `room` | `floor` | `tag`; a missing role (or a legacy bare-list entry)
defaults to `room`. `config.py` exposes `load_group_roles()` alongside `load_groups()`;
`GET /api/groups` returns `{name: {role, devices}}`; the frontend reads the role instead
of guessing. Storage stays **TOML**.

## Considered Options

- **Parallel `[group_roles]` map** — keep `[groups]` untouched, add a sibling
  `name = "floor"` map. Lowest churn, but role lives *adjacent to* the group, not *on*
  it, which is weaker against the CONTEXT.md wording and lets a role reference a
  non-existent group. Rejected for fidelity.
- **Nested `[groups.<name>]` tables** — most explicit per group, but 3+ lines each and
  the longest file. Rejected as verbose for ~15 small groups.
- **Move config to SQLite / a database** — considered at length. Rejected: this config
  is small, slow-changing, and hand-authored in an editor with git diffs; a DB removes
  that workflow for no scale benefit. Databases are reserved for telemetry
  (VictoriaMetrics, see the Observability plan) and an optional command-audit log.

## Consequences

- Role is data: adding, renaming, or re-roling a group is a `devices.toml` edit with no
  code change. The frontend's `floorCard`/`roomCard` pair collapses into one
  `groupCard`, so floors now expand to their devices — the bug is fixed structurally.
- `load_groups()` keeps its `{name: [ids]}` shape, so the group control paths in
  `cli.py`/`web.py` are untouched; only `/api/groups` composes role + membership.
- Shutter *kind* detection (`SHUTTER_GROUPS` → which devices are shutters) stays
  name-based. It is a separate concern from Role and is deferred to the device-type /
  Device-supertype work; it is not part of this decision.
- Prerequisite for letting a Room contain Devices of any kind (a Blind *and* its Unit),
  since the Room is now a first-class, role-tagged Group.
