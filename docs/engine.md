# Using the engine

The engine is one object a host builds at startup. Everything happens inside a unit of work.

```python
from loci.catalog import load_catalog
from loci.engine import Engine
from loci.kernel import Actor, ActorType
from loci.ports import Bindings, DictBinding
from loci.stores import MemoryStore

engine = Engine(
    load_catalog("my_catalog.yaml"),
    MemoryStore(),
    Bindings([DictBinding("file", {"f1": "Hotel receipt"})]),
)
user = Actor(type=ActorType.USER, id="ann")

with engine.unit() as u:
    trip = u.create_place("ann", by=user, type="project", name="Trip")
    u.set_attr("ann", "place", trip.id, "expense_type", "business", by=user)
    receipt = u.ensure_thing("ann", "file", "f1")
    pl = u.place("ann", receipt.id, trip.id, by=user)
    u.effective("ann", pl.id)  # {"expense_type": ["business"]}
```

A unit commits when its block ends and rolls back if anything inside raises. One unit may work in several scopes. A refused command raises before writing anything, so a host may catch the refusal and carry on in the same unit.

Every method takes the scope first. A record in another scope is not found. Every command takes the actor as `by`.

## What the host provides

| Port | What it does | Shipped |
| --- | --- | --- |
| `Store` | Keeps records inside units of work | `MemoryStore` (tests, prototypes). SQLite is next |
| `Bindings` | Looks up resources: found, missing or unavailable | `DictBinding` (tests, prototypes) |
| `Clock` | The time | `SystemClock`, `ManualClock` |
| `Ids` | New record ids | `UuidIds`, `SequentialIds` |

## Commands

Each command checks its rules in the order listed and raises a `Refusal` (with a stable `code`) at the first that fails.

| Command | Checks, in order | Logs |
| --- | --- | --- |
| `ensure_thing(scope, ref_kind, ref_id)` | Returns the existing thing if there is one. Otherwise: ref kind registered; resource found (missing: `not_found`; unavailable: `unavailable`) | Nothing |
| `create_place(scope, type=, name=, parent_id=, layout=, thing_id=)` | Parent exists; type exists and is not deprecated; parent has the same kind and is not closed; parent's type accepts this type; layout allowed; depth; name; thing exists and is not already a place | Nothing |
| `update_place(scope, id, name=, sort=, layout=)` | Name not empty; layout allowed | Nothing: renaming is not a use |
| `nest_place(scope, id, parent_id)` | Not into itself or below; kinds match; parent not closed; types allow it; depth | `carried` (weight 0) for every current placement in the subtree |
| `close_place`, `reopen_place` | None | Nothing |
| `delete_place(scope, id, confirm=)` | Not holding places or placements, unless confirmed | `removed` for each current placement, before deleting |
| `place(scope, thing_id, place_id, state=, position=)` | Not closed (here or above); not a container into itself; state in the place's set; not already here; for a location, in no other location | `placed` |
| `move(scope, placement_id, to_place_id, state=, position=)` | Same kind; then as `place`. Keeps the state if the new set has it | `moved`, with `from` and `to` |
| `set_state(scope, placement_id, state)` | State in the set (None: the initial state) | `state_changed`, unless unchanged |
| `set_position(scope, placement_id, position)` | None | Nothing: presentation only |
| `remove(scope, placement_id)` | Placement is current | `removed`, with the context it leaves |
| `set_attr(scope, subject_kind, subject_id, key, value, inherit=, confirm=)` | Key registered and not deprecated; allowed on the place's kind and type; value fits. For `state_set`: places only, and `states_would_change` unless confirmed when placements below would be stranded | Nothing, except `state_changed` for each placement a confirmed `state_set` change resets |
| `end_attr(scope, subject_kind, subject_id, key, value=, confirm=)` | Subject exists. Ending `state_set` follows the same rule as changing it | As `set_attr` |
| `log_use(scope, verb, thing_id= or ref=, focus_place_id=, cause_ref=, detail=)` | Not a verb the engine writes; verb registered; thing or ref kind known; focus place exists | The given verb |

Commands that log also take `cause_ref`, the host's pointer to whatever caused the change.

## Queries

| Query | Returns |
| --- | --- |
| `get_thing`, `get_place`, `get_placement` | The record, or `not_found` |
| `describe(scope, thing_id)` | The thing and what its binding says now: found with a title, missing or unavailable |
| `top_places(scope, kind=)`, `children`, `path` | The trees. There is no root |
| `place_context(scope, place_id)` | What a placement directly in this place inherits |
| `effective(scope, placement_id)` | A placement's effective attributes, overrides applied |
| `state_set(scope, place_id)` | The state set placements here use |
| `contents(scope, place_id)` | Current placements in a place, each with its path and context |
| `under(scope, place_id)` | Current placements in a place and everywhere below it |
| `where(scope, thing_id)` | Every current placement of a thing, each with its context |
| `conflicts(scope, thing_id)` | Keys whose values differ across a thing's placements |
| `unplaced(scope)` | Things with no current placement |
| `history(scope, ref_kind, ref_id)` | The resource's usage in this scope |
| `attr_history(scope, subject_kind, subject_id, key=)` | Every attribute row ever set, ended ones included |

## Not yet

Usage statistics (step 6), the SQLite store (step 5), and the later additions listed in [decisions.md](decisions.md#later-additions).
