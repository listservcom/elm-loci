# Concepts

loci answers three questions for a host system: where has a thing been put, what does that say about it, and how much does it matter. This page is the whole model in one read. The reasons behind each rule are in [decisions.md](decisions.md).

## Three layers

| Layer | What it holds | Changes by |
| --- | --- | --- |
| **Kernel** | The records, the three place kinds and their rules, the refusals | Code, rarely |
| **Catalog** | The vocabulary: place types, attribute keys, state sets, verbs | Editing YAML |
| **Bindings** | What things point at, and how to read those resources | The host, at startup |

The kernel names nothing from any domain. A catalog is where a host says "we have shelves, projects and tax years". A binding is where it says "our things point at files and objects, and here is how to look one up". The same kernel can serve a personal library, a legal practice or a warehouse, with a different catalog and bindings.

Bindings, storage, the clock and ids are ports the engine calls; see [engine.md](engine.md). The engine never commits on its own: it works inside a unit of work the host opens, which may span several scopes.

What loci does not decide: who may see or act in a scope, whether a thing may leave the device, loans and sales. The host decides those, asking loci what applies. [future-cases.md](future-cases.md) walks through how sharing, policy and transactions fit.

## The records

| Record | What it is | Not to be confused with |
| --- | --- | --- |
| **Thing** | A handle on one resource the host owns. One per resource | The resource itself |
| **Place** | A nestable container with a kind, a type and a name | An address |
| **Placement** | A thing's stay in a place, from `placed_at` to `ended_at` | The act of placing |
| **Attr** | A key and value on a place or a placement. Append-only | A tag |
| **Usage** | One meaningful use of a resource, with its context frozen. Append-only | An audit log of edits |
| **UsageStat** | How much a resource has been used, as of a moment. Computed, never stored as truth | A counter |

Every record carries a `scope`: the arrangement it belongs to. One user's own things form a scope; so does a household's shared collection, or a community's survey. Scope is not ownership: resources belong to the host, and the same resource can be placed in several scopes, each through its own thing. A scope is closed: its places, placements and attributes never reference another scope's, and the engine refuses writes that would.

### Thing

A thing is a pointer: `ref_kind` and `ref_id`. It stores nothing about what it points at. Titles, sizes and types are read from the host through the binding for that `ref_kind`, so they cannot drift. It exists so that a placement has one target whatever the resource is.

A pointer names its resource the same way from every scope, so things in two scopes that point at one receipt are known to be the same receipt. A binding may answer that a resource is **missing** (gone) or **unavailable** (it exists, but this scope or actor may not reach it); reads show either rather than failing.

The same resource in two places is one thing with two placements, never two things.

### Place

A place has a **kind**, which decides its mechanics, and a **type**, which says what sort of place it is to the people using it. The kind is one of three, fixed in code. The type is any name from the catalog, and the type declares its kind.

| Kind | Question it answers | Its attributes reach | One thing in several at once | States |
| --- | --- | --- | --- | --- |
| `collection` | What belongs together? | Nothing below it | Yes | No |
| `context` | What is this for? | Everything below it | Yes | Yes |
| `location` | Where is it? | Only attributes marked `inherit` | No: at most one location per thing | Yes |

The test for choosing between a collection and a context: if being in the place changes what a thing means or is for, it is a context. A board of things that look alike is a collection; a sale, where being in it means "for sale" and which ends, is a context.

Places nest, and a child has its parent's kind, so each kind forms its own forest. There is no root place. A place may close (`closed_at`): it keeps its history and refuses new placements. Deleting is for mistakes; closing is for endings.

A place may also be a thing (`thing_id`): a container that is itself an object somewhere. Moving that thing moves what is inside.

`layout` is a hint for how a host might draw the place. The kernel stores it and never reads it; the place type lists the hints it accepts.

### Placement

A placement is an interval. While `ended_at` is empty it is current, and the current placements are the layout as it is now. Removing a thing ends its placement; placing it again later starts a new one, so separate stays stay separate.

A placement may carry a **state**, meaningful only in its place: the same thing can be `open` in one context and `filed` in another. It may also carry a `position` (coordinates, a slot), which is presentation and never read for meaning.

### Attr

Attributes are set on places and on placements. An attribute on a placement is an override: it wins over anything inherited. Attr rows are append-only: to change a value, end the current row and add a new one, so what was true on any date can always be answered.

Values are stored as canonical text. The catalog says how to read them (`int`, `bool`, `date`, a choice, text).

### Usage and UsageStat

A usage row records one meaningful use of a resource: it was placed, moved, opened, edited, offered by the assistant, declined by the user. It is keyed to the resource, not the thing, because things can be deleted and resources last. Each row freezes its context at that moment (which places, their paths, their effective attributes, the state), so later renames, moves and deletions never rewrite the past.

A UsageStat is computed from the log as of a moment: a weighted count of uses ever (`uses`) and a weighted count that decays with age (`score`, for ranking). Only the user's own actions carry weight. Nothing is maintained incrementally, so there is nothing to repair.

## Context: how meaning flows down

The effective attributes of a placement are resolved when read, nearest first:

1. The placement's own attributes (its overrides).
2. Its place's attributes, unless the place is a collection.
3. Each ancestor's attributes, nearest first: all of them from a context, only those marked `inherit` from a location.

For a single-valued key, the nearest value wins. Nothing is copied down, so moving a place or changing an attribute changes what everything inside it means, at once.

When a thing has placements in several contexts that disagree (business in one, personal in another), the engine shows both. It never merges them silently.

Every walk up or down the tree stops at 50 levels. Writes refuse cycles, but reads never rely on that.

## States

States belong to a place's purpose, not its kind. The catalog defines named **state sets** (for example `open, under_review, filed`), each with an optional initial state. A place picks a set with the `state_set` attribute, and a type may name a default. An explicit pick beats a default: a place uses the nearest pick up the tree, and only if there is none, the nearest type default. Collections have no states.

A placement given no state starts in its set's initial state. That state is written on the placement only: placing a thing never changes anything outside the placement, apart from the usage row that records it.

## The catalog

The catalog is the open vocabulary, as YAML. The core catalog ships with loci and holds only neutral names: one type per kind (`collection`, `context`, `location`), the reserved `state_set` attribute, and the verbs. A host loads its own catalog on top. See [catalog.md](catalog.md) for the format.

Two rules make the catalog safe to grow:

- **Strict on write, tolerant on read.** A new write with an unknown or deprecated name is refused, with the closest valid names suggested. A row written long ago still reads, even if its type, key or verb has since been deprecated or removed.
- **Add or deprecate; never rename or remove.** Catalogs merge by adding names, and redefining a name is an error.
