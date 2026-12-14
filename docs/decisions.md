# Decisions

Every rule in loci, with its reason. Change a rule here first, in the same commit as the code.

Each decision has one status:

- **Agreed**: confirmed by the owner.
- **Proposed**: new, and standing until the owner confirms or changes it.

Every decision below was agreed on Dec 14, 2026. Decisions that began in Elm give its number, for tracing.

## Architecture

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 1 | loci has three layers: a **kernel** in code, a **catalog** of vocabulary in data, and **bindings** the host registers | Use cases are still arriving. Mechanics change rarely, vocabulary often, and what things point at differs per host | Agreed |
| 2 | The kernel and engine name nothing from any domain. A CI gate bans domain words from `src/loci/` | A kernel that says "shelf" has already chosen a host | Agreed |
| 3 | loci is a library. The engine is a facade of commands and queries; storage, bindings and the clock are ports. No HTTP, no UI | So any host (Elm's API, a CLI, another app) can drive it, and tests can run without a database | Agreed |
| 4 | Layers import downwards only: kernel, catalog, ports, engine, stores. A CI gate checks it | Keeps the kernel from coming to depend on a store or a catalog | Agreed |
| 5 | Every record carries `scope`: the arrangement it belongs to, such as one user's own, a household's or a community's. Scope is not who owns the resource; resources belong to the host | People will share arrangements (a household collection, a community survey) while each keeps their own. A single owner per row cannot say that | Agreed |
| 5a | A scope is closed: a place, its parent, its placements, their things and all their attributes share one scope, and the engine refuses any write that would cross scopes. The only link out of a scope is a thing's pointer to a resource | Each scope tells its own story; sharing is a new arrangement, never a reference into someone else's | Agreed |
| 5b | The host controls the transaction. The engine works inside a unit of work the host opens, and one unit may span several scopes | One event can change two arrangements at once, such as a loan changing both the lender's and the borrower's | Agreed |
| 6 | Records are immutable values. Attr and Usage are append-only | "What was true then" becomes a date comparison, and history cannot be lost by an update | Agreed (Elm 9, 11) |

## Things

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 7 | A thing is a required pointer (`ref_kind`, `ref_id`), unique per scope. One thing per resource | Placements need one target. Two handles for one resource would split its history | Agreed (Elm 5) |
| 8 | A thing stores nothing about its resource: no title, kind, size or type. Those are read through the binding | Copies drift | Agreed (Elm 6, 7) |
| 9 | `ref_kind` is an open string, registered by a binding, not an enum | Each host points at different things | Agreed |
| 9a | `(ref_kind, ref_id)` names a resource the same way from every scope. Things in different scopes that point at one resource point at it identically | So a household's thing and its member's own thing are known to be the same receipt, and usage across scopes can be related | Agreed |
| 9b | A binding answers each lookup with the resource, **missing** (it no longer exists) or **unavailable** (it exists, but this scope or actor may not reach it). Reads tolerate both and show them as such | Resources live in other people's storage once arrangements are shared; access can be withdrawn | Agreed |

## Places

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 10 | The term is **place** | Closer to the meaning than "space" | Agreed (Elm 1) |
| 11 | Three kinds, fixed in code: `collection`, `context`, `location`. The kind decides the mechanics | The code branches on them; everything else is data | Agreed (Elm 2) |
| 12 | A place also has a **type**: a catalog name that declares its kind. The core catalog has one neutral type per kind, named after it | Domains name their places differently; the kind alone cannot carry that, and adding a type later would need a migration | Agreed |
| 13 | A child has its parent's kind, so each kind forms its own forest. There is no root place | One root could not hold all three kinds. A host's home screen is a view of the top-level places, not a place | Agreed (Elm 3) |
| 14 | A type may limit where it appears: `top_level`, and the `children` types it accepts | Lets a catalog say "a room goes in a home" without code | Agreed |
| 15 | A collection stays descriptive: it passes nothing down and has no states. If membership changes what a thing means, the place is a context | Keeps grouping and meaning apart | Agreed (Elm 21) |
| 16 | A place may be a thing (`thing_id`) | A container that is also an object moves with its contents | Agreed (Elm 4) |
| 17 | `layout` is a free hint, checked against the type's `layouts`. The kernel never reads it | How a place is drawn is the host's concern. A list view is a view mode, not a layout | Agreed (replaces Elm's fixed `desk`/`shelf`) |
| 18 | Deleting is for mistakes; closing (`closed_at`) is for endings. Any kind may close. A non-empty place is deleted only when confirmed, and a confirmed delete first logs `removed` for each current placement | Endings keep history; mistakes should leave none | Agreed (Elm 15) |
| 19 | Every walk up or down the tree is capped at 50 levels. Writes refuse cycles, and reads never rely on that | An uncapped recursive read over a cycle never ends | Agreed |

## Placements and states

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 20 | A placement is an interval, `placed_at` to `ended_at`. Placing again later is a new row | Separate stays stay separate | Agreed (Elm 8) |
| 21 | At most one current placement per thing and place, and at most one current location per thing | A thing cannot be on two shelves | Agreed |
| 22 | `position` is an opaque map of presentation hints. The kernel never reads it | Geometry belongs to the host's drawing, not to meaning | Agreed (replaces Elm's fixed x/y/w/h/slot columns) |
| 23 | States come from named state sets in the catalog. An explicit pick beats a default: a place uses the nearest `state_set` attribute up the tree; failing that, the nearest type default up the tree. Collections have no states | States belong to a place's purpose, not its kind. A child inherits its parent's pick (Elm 16), and a place whose type has no default takes its parent's | Agreed (Elm 16); corrected Dec 14, 2026: the first wording let a child's type default override its parent's pick |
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
| 29 | Types, state sets, attribute keys and verbs are catalog data. Only the three kinds, the `state_set` key and the four verbs the engine writes are code | Vocabulary grows without migrations | Agreed (Elm 19) |
| 30 | One YAML file per catalog. Catalogs load in order (`requires`) and only add names; redefining one is an error | A host extends the core and can never quietly change it | Agreed (replaces Elm's `places.yaml` and `attrs.yaml` pair) |
| 31 | The core catalog holds only neutral names: one type per kind, `state_set`, and the verbs. No state sets | Anything more chooses a domain | Agreed |
| 32 | Strict on write: an unknown or deprecated name is refused, naming the closest valid ones. Tolerant on read: old rows always load; a type that is gone reads as its kind's fallback type | Bad data stays out; old data stays readable | Agreed (Elm 20) |
| 33 | Catalog entries are added or deprecated, never renamed or removed | Rows store names | Agreed |
| 34 | Names are `lower_snake_case` | They travel through URLs, SQL and code unchanged | Agreed |

## Usage

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 35 | Usage is append-only and keyed to the resource. `thing_id` and `place_id` are hints with no foreign keys | Things and places can be deleted; the log must never block that | Agreed (Elm 11) |
| 36 | Each usage row freezes its context: place paths, kinds, types, effective attributes, state | Later changes never rewrite the past | Agreed (Elm 12) |
| 37 | `cause_ref` is an opaque pointer to whatever the host recorded for the change that caused a use | Generalizes Elm's `revision_id`; the kernel never reads it | Agreed (generalizes Elm 13) |
| 38 | Verbs and their weights are in the catalog. The engine writes `placed`, `removed`, `moved`, `state_changed` and `carried` itself, in the same transaction as the change | Weights are tuning knobs; hosts add their own verbs | Agreed (Elm 23) |
| 39 | UsageStat is computed from the log as of a moment, never maintained incrementally. It reports `uses` (weighted) and `score` (weighted, decayed with a 90-day half-life), with counts per verb | Nothing to keep in step or repair | Agreed (Elm 14, 23) |
| 40 | Only the user's own actions carry weight. Offers (`proposed`, `dismissed`) are counted, not use | The assistant touching something is not the user caring about it | Agreed (Elm 23) |
| 41 | Actors are a value (`type`, `id`) with types `user`, `assistant`, `system`. Stores flatten it to `<verb>_by_type` and `<verb>_by_id` | One shape in code, plain columns on disk | Agreed (Elm 18) |

## Engine behaviour

Settled while building the engine, then reviewed. 43, 44 and 46 were revised in review.

| # | Decision | Why | Status |
| --- | --- | --- | --- |
| 42 | A place inside a closed place is closed too: it refuses new placements and new child places | Closing a year closes its months | Agreed |
| 43 | A move stays within one kind, ends the old placement and starts a new one. The state carries over when the new place's set has it; otherwise it starts from that set's initial state, unless one is given. Position and overrides do not carry over | Moving a lamp between rooms should not reset it from `in_use` to `stored`. Position and overrides describe the old place. Moving between kinds is a different question: remove and place | Agreed |
| 44 | Moving a place logs `carried`, a verb with weight 0, for every current placement below it, with the new context | Each thing's context changed, so the history records it; the user did nothing to the things, so it is not use. Moving a box of 200 things must not make 200 things more important | Agreed |
| 45 | Renaming a place, changing its layout, or changing a placement's position is not a use: no usage row | Usage records meaningful acts on resources, not housekeeping | Agreed |
| 46 | Changing or ending a place's `state_set` is refused while placements below it hold states the new set lacks, unless confirmed. Confirmed, those placements reset to the new set's initial state, each logged as `state_changed`. `state_set` is set on places only | No placement is left in a state its place does not allow, and nothing changes that the user did not see and confirm | Agreed |
| 47 | A placement override replaces a key entirely; values from different levels never mix | One level answers each key, which keeps resolution explainable | Agreed |
| 48 | A refused command writes nothing, and the unit stays usable | A host can try, catch and carry on in the same unit | Agreed |
| 49 | Hosts may not log the verbs the engine writes. A use may name a resource with no thing in the scope | The engine's verbs mean a layout change happened. A resource can be opened from a search before it is placed | Agreed |
| 50 | Deleting a place deletes its subtree, their placements and their attributes. Things and usage rows stay | A mistake leaves no layout behind, but the resources and the log are not the place's to delete | Agreed |

## Left to the host

loci answers questions about these; the host decides them:

- **Policy enforcement.** Whether a thing may be processed remotely, or must stay local, is the host's gate. It reads a policy attribute from loci (see later additions) and fails closed.
- **Membership and invitations.** Who may act in a scope or view a place.
- **Transactions.** A loan or a sale is the host's record. Its effects in each scope are placements, and its usage rows carry it as `cause_ref`.
- **Sites and addresses** (Elm 17). A location that refers to a real address does so through its `thing_id` or an attribute.
- **Undo.** loci's history is its append-only rows; it keeps no revisions of its own.
- **Focus.** What the user is attending to now is transient host state. loci records `focused` uses and accepts a focus place when logging.

## Later additions

Agreed in direction, not built. Each adds to the model without changing a record. [future-cases.md](future-cases.md) shows the cases that need them.

| Addition | What it adds | Needed for |
| --- | --- | --- |
| Combination rule per key | An attribute definition may order its values and say how they combine: `nearest` (the default, for meaning) or `strictest` (for policy), applied down the tree and across a thing's placements. A missing value counts as the strictest | Processing policy: local only, remote allowed |
| Grants on places | A record granting a person view or action on a place and the places below it, resolved down the tree like a context attribute | Inviting others to view |
| Reads across scopes | Some queries take a set of scopes, such as everywhere a resource is placed that the reader may see | A member seeing their own and their household's arrangements together |
| Stats per member | Usage statistics computed per actor within a shared scope | Importance in shared arrangements |
