# Decisions

Every rule in loci, with its reason. Change a rule here first, in the same commit as the code.

Each decision has one status:

- **Agreed**: settled in the design discussion that produced loci, where the model was worked out for Elm. The Elm number is given where there is one, for tracing.
- **Proposed**: new with loci, made to keep the engine general. It stands until the owner confirms or changes it.

## Architecture

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 1 | loci has three layers: a **kernel** in code, a **catalog** of vocabulary in data, and **bindings** the host registers | Use cases are still arriving. Mechanics change rarely, vocabulary often, and what things point at differs per host | Proposed |
| 2 | The kernel and engine name nothing from any domain. A CI gate bans domain words from `src/loci/` | A kernel that says "shelf" has already chosen a host | Proposed |
| 3 | loci is a library. The engine is a facade of commands and queries; storage, bindings and the clock are ports. No HTTP, no UI | So any host (Elm's API, a CLI, another app) can drive it, and tests can run without a database | Proposed |
| 4 | Layers import downwards only: kernel, catalog, ports, engine, stores. A CI gate checks it | Keeps the kernel from coming to depend on a store or a catalog | Proposed |
| 5 | Every record carries `scope`; the engine never reads or writes across scopes | Hosts are multi-user or multi-tenant. Maps to Elm's `owner_id` | Proposed |
| 6 | Records are immutable values. Attr and Usage are append-only | "What was true then" becomes a date comparison, and history cannot be lost by an update | Agreed (Elm 9, 11) |

## Things

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 7 | A thing is a required pointer (`ref_kind`, `ref_id`), unique per scope. One thing per resource | Placements need one target. Two handles for one resource would split its history | Agreed (Elm 5) |
| 8 | A thing stores nothing about its resource: no title, kind, size or type. Those are read through the binding | Copies drift | Agreed (Elm 6, 7) |
| 9 | `ref_kind` is an open string, registered by a binding, not an enum | Each host points at different things | Proposed |

## Places

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 10 | The term is **place** | Closer to the meaning than "space" | Agreed (Elm 1) |
| 11 | Three kinds, fixed in code: `collection`, `context`, `location`. The kind decides the mechanics | The code branches on them; everything else is data | Agreed (Elm 2) |
| 12 | A place also has a **type**: a catalog name that declares its kind. The core catalog has one neutral type per kind, named after it | Domains name their places differently; the kind alone cannot carry that, and adding a type later would need a migration | Proposed |
| 13 | A child has its parent's kind, so each kind forms its own forest. There is no root place | One root could not hold all three kinds. A host's home screen is a view of the top-level places, not a place | Agreed (Elm 3); no-root Proposed |
| 14 | A type may limit where it appears: `top_level`, and the `children` types it accepts | Lets a catalog say "a room goes in a home" without code | Proposed |
| 15 | A collection stays descriptive: it passes nothing down and has no states. If membership changes what a thing means, the place is a context | Keeps grouping and meaning apart | Agreed (Elm 21) |
| 16 | A place may be a thing (`thing_id`) | A container that is also an object moves with its contents | Agreed (Elm 4) |
| 17 | `layout` is a free hint, checked against the type's `layouts`. The kernel never reads it | How a place is drawn is the host's concern. A list view is a view mode, not a layout | Proposed (replaces Elm's fixed `desk`/`shelf`) |
| 18 | Deleting is for mistakes; closing (`closed_at`) is for endings. Any kind may close. A non-empty place is deleted only when confirmed, and a confirmed delete first logs `removed` for each current placement | Endings keep history; mistakes should leave none | Agreed (Elm 15); any kind Proposed |
| 19 | Every walk up or down the tree is capped at 50 levels. Writes refuse cycles, and reads never rely on that | An uncapped recursive read over a cycle never ends | Agreed |

## Placements and states

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 20 | A placement is an interval, `placed_at` to `ended_at`. Placing again later is a new row | Separate stays stay separate | Agreed (Elm 8) |
| 21 | At most one current placement per thing and place, and at most one current location per thing | A thing cannot be on two shelves | Agreed |
| 22 | `position` is an opaque map of presentation hints. The kernel never reads it | Geometry belongs to the host's drawing, not to meaning | Proposed (replaces Elm's fixed x/y/w/h/slot columns) |
| 23 | States come from named state sets in the catalog. A place's set is found by walking up: at each level its `state_set` attribute, then its type's default; first found wins. Collections have no states | States belong to a place's purpose, not its kind | Agreed (Elm 16); type default Proposed |
| 24 | A placement given no state starts in its set's initial state, written on the placement only. Placing never writes outside the placement except its usage row | No hidden side effects. A real change elsewhere is the host's own write | Agreed (Elm 22) |

## Attributes and context

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 25 | One Attr table for places and placements. A placement's attributes are its overrides | One shape, one resolver | Agreed (Elm 9) |
| 26 | Context is resolved on read, nearest first: placement, place, then ancestors. Collections pass nothing; contexts pass all; locations pass only rows marked `inherit` | Nothing copied down, so a move or a change applies at once | Agreed |
| 27 | Conflicts across a thing's placements are shown, never merged | Two contexts can disagree; choosing is the user's call | Agreed (Elm 10) |
| 28 | Values are stored as canonical text and read back through the key's type | One column, portable across stores | Agreed |

## Catalog

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 29 | Types, state sets, attribute keys and verbs are catalog data. Only the three kinds, the `state_set` key and the four verbs the engine writes are code | Vocabulary grows without migrations | Agreed (Elm 19); types and verbs Proposed |
| 30 | One YAML file per catalog. Catalogs load in order (`requires`) and only add names; redefining one is an error | A host extends the core and can never quietly change it | Proposed (replaces Elm's `places.yaml` and `attrs.yaml` pair) |
| 31 | The core catalog holds only neutral names: one type per kind, `state_set`, and the verbs. No state sets | Anything more chooses a domain | Proposed |
| 32 | Strict on write: an unknown or deprecated name is refused, naming the closest valid ones. Tolerant on read: old rows always load; a type that is gone reads as its kind's fallback type | Bad data stays out; old data stays readable | Agreed (Elm 20); fallback Proposed |
| 33 | Catalog entries are added or deprecated, never renamed or removed | Rows store names | Proposed |
| 34 | Names are `lower_snake_case` | They travel through URLs, SQL and code unchanged | Proposed |

## Usage

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 35 | Usage is append-only and keyed to the resource. `thing_id` and `place_id` are hints with no foreign keys | Things and places can be deleted; the log must never block that | Agreed (Elm 11) |
| 36 | Each usage row freezes its context: place paths, kinds, types, effective attributes, state | Later changes never rewrite the past | Agreed (Elm 12) |
| 37 | `cause_ref` is an opaque pointer to whatever the host recorded for the change that caused a use | Generalizes Elm's `revision_id`; the kernel never reads it | Proposed (generalizes Elm 13) |
| 38 | Verbs and their weights are in the catalog. The engine writes `placed`, `removed`, `moved` and `state_changed` itself, in the same transaction as the change | Weights are tuning knobs; hosts add their own verbs | Agreed (Elm 23); catalog home Proposed |
| 39 | UsageStat is computed from the log as of a moment, never maintained incrementally. It reports `uses` (weighted) and `score` (weighted, decayed with a 90-day half-life), with counts per verb | Nothing to keep in step or repair | Agreed (Elm 14, 23) |
| 40 | Only the user's own actions carry weight. Offers (`proposed`, `dismissed`) are counted, not use | The assistant touching something is not the user caring about it | Agreed (Elm 23) |
| 41 | Actors are a value (`type`, `id`) with types `user`, `assistant`, `system`. Stores flatten it to `<verb>_by_type` and `<verb>_by_id` | One shape in code, plain columns on disk | Agreed (Elm 18) |

## Left to the host

These were part of Elm's design and stay with the host, not loci:

- **Privacy tiers.** Which places are private is the host's policy. A host can express it as an attribute in its catalog.
- **Sites and addresses** (Elm 17). A location that refers to a real address does so through its `thing_id` or an attribute.
- **Undo.** Placement changes are not records in the host's revision history; loci's own history is its append-only rows.
- **Focus.** What the user is attending to now is transient host state. loci records `focused` uses and accepts a focus place when logging.
