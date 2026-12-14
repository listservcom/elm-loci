"""The engine's commands and queries, inside one unit of work.

Get a Unit from `Engine.unit()`. Every method takes the scope it works in and refuses
anything that would reach into another (a record in another scope is not found).
Every command takes the actor doing it as `by`. Commands that change where things are
write their usage row in the same unit, and accept a `cause_ref` for it.

Each command checks its rules in a fixed order, documented on the method, and raises
a Refusal before writing anything. A refused command leaves the unit as it was, so a
host may catch the refusal and carry on in the same unit.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING

from loci.catalog import AttrInput, Catalog
from loci.engine import resolve, tree
from loci.engine.resolve import Effective
from loci.engine.views import PlacementView, ResourceView
from loci.kernel.errors import (
    AlreadyPlaced,
    Closed,
    Cycle,
    InvalidValue,
    KindMismatch,
    LocationConflict,
    NotAllowedHere,
    NotEmpty,
    NotFound,
    ResourceUnavailable,
    StatesWouldChange,
    TooDeep,
)
from loci.kernel.kinds import MAX_DEPTH, RULES, PlaceKind
from loci.kernel.models import (
    Actor,
    Attr,
    Place,
    Placement,
    PlaceSnap,
    Scalar,
    Thing,
    Usage,
    UsageContext,
)
from loci.kernel.vocab import (
    CARRIED,
    KERNEL_VERBS,
    MOVED,
    PLACED,
    REMOVED,
    STATE_CHANGED,
    STATE_SET_KEY,
)
from loci.ports.bindings import Found, Missing
from loci.ports.store import StoreUnit, SubjectKind

if TYPE_CHECKING:
    from loci.engine.engine import Engine


class Unit:
    def __init__(self, engine: "Engine", store_unit: StoreUnit) -> None:
        self._engine = engine
        self._su = store_unit
        self.catalog: Catalog = engine.catalog

    # ==========================================================================
    # Things
    # ==========================================================================

    def ensure_thing(
        self, scope: str, ref_kind: str, ref_id: str, *, by: Actor | None = None
    ) -> Thing:
        """The thing for a resource in this scope, made if there is none yet.

        Refused: an unregistered ref kind; a resource its binding says is missing or
        unavailable to this scope.
        """
        existing = self._su.find_thing(scope, ref_kind, ref_id)
        if existing is not None:
            return existing
        answer = self._engine.bindings.lookup(ref_kind, ref_id, scope=scope, actor=by)
        if isinstance(answer, Missing):
            raise NotFound(f"{ref_kind} {ref_id!r} does not exist")
        if not isinstance(answer, Found):
            raise ResourceUnavailable(
                answer.reason or f"{ref_kind} {ref_id!r} is unavailable to scope {scope!r}"
            )
        thing = Thing(
            id=self._new_id("thing"),
            scope=scope,
            ref_kind=ref_kind,
            ref_id=ref_id,
            created_at=self._now(),
        )
        self._su.save_thing(thing)
        return thing

    # ==========================================================================
    # Places
    # ==========================================================================

    def create_place(
        self,
        scope: str,
        *,
        by: Actor,
        type: str,
        name: str,
        parent_id: str | None = None,
        layout: str | None = None,
        sort: int = 0,
        thing_id: str | None = None,
    ) -> Place:
        """A new place. Its kind comes from its type.

        Checks, in order: the parent exists; the type exists; the parent has the
        same kind and is not closed; the parent's type accepts this type; the type
        accepts the layout; the new place is not deeper than MAX_DEPTH; the name is
        not empty; the thing, if given, exists and is not already a place.
        """
        parent = self._place(scope, parent_id) if parent_id is not None else None
        t = self.catalog.place_type(type)
        if parent is not None:
            self._check_can_hold(parent, t.kind)
        self.catalog.check_parent(type, parent.type if parent else None)
        self.catalog.check_layout(type, layout)
        if parent is not None and tree.depth(self._su, scope, parent) + 1 >= MAX_DEPTH:
            raise TooDeep(f"places nest at most {MAX_DEPTH} deep")
        if not name.strip():
            raise InvalidValue("a place needs a name")
        if thing_id is not None:
            self._thing(scope, thing_id)
            self._check_thing_is_not_a_place(scope, thing_id)
        place = Place(
            id=self._new_id("place"),
            scope=scope,
            parent_id=parent_id,
            kind=t.kind,
            type=type,
            name=name.strip(),
            sort=sort,
            layout=layout if layout is not None else t.layout,
            thing_id=thing_id,
            created_at=self._now(),
            created_by=by,
        )
        self._su.save_place(place)
        return place

    def update_place(
        self,
        scope: str,
        place_id: str,
        *,
        by: Actor,
        name: str | None = None,
        sort: int | None = None,
        layout: str | None = None,
    ) -> Place:
        """Rename, reorder or change the layout hint. Not a use: no usage row, and
        earlier snapshots keep the old name."""
        place = self._place(scope, place_id)
        changes: dict[str, object] = {}
        if name is not None:
            if not name.strip():
                raise InvalidValue("a place needs a name")
            changes["name"] = name.strip()
        if sort is not None:
            changes["sort"] = sort
        if layout is not None:
            self.catalog.check_layout(place.type, layout)
            changes["layout"] = layout
        updated = place.model_copy(update=changes)
        self._su.save_place(updated)
        return updated

    def nest_place(
        self,
        scope: str,
        place_id: str,
        parent_id: str | None,
        *,
        by: Actor,
        cause_ref: str | None = None,
    ) -> Place:
        """Move a place under another (None: to the top level), with everything in it.

        Checks, in order: both exist; the new parent is not the place or below it;
        the kinds match and the new parent is not closed; the types allow it; the moved
        subtree stays within MAX_DEPTH. Logs `carried` for every current placement in
        the moved subtree, with its new context: recorded, but not counted as use.
        """
        place = self._place(scope, place_id)
        parent = self._place(scope, parent_id) if parent_id is not None else None
        if parent is not None and place.id in {p.id for p in tree.chain(self._su, scope, parent)}:
            raise Cycle(f"{place.name!r} cannot go inside itself or a place below it")
        if parent is not None:
            self._check_can_hold(parent, place.kind)
        self.catalog.check_parent(place.type, parent.type if parent else None)
        if parent is not None:
            total = tree.depth(self._su, scope, parent) + 1 + tree.height(self._su, scope, place)
            if total >= MAX_DEPTH:
                raise TooDeep(f"places nest at most {MAX_DEPTH} deep")
        if place.parent_id == parent_id:
            return place
        moved = place.model_copy(update={"parent_id": parent_id})
        self._su.save_place(moved)
        detail: dict[str, Scalar] = {"place": place.id, "from": place.parent_id, "to": parent_id}
        for p in [moved, *(d for d, _ in tree.descendants(self._su, scope, moved))]:
            for pl in self._su.placements_in(scope, p.id):
                self._log(scope, by, CARRIED, pl, cause_ref=cause_ref, detail=detail)
        return moved

    def close_place(self, scope: str, place_id: str, *, by: Actor) -> Place:
        """End a place: it keeps its history and refuses new placements, as does
        everything below it. Closing a closed place changes nothing."""
        place = self._place(scope, place_id)
        if place.closed_at is not None:
            return place
        closed = place.model_copy(update={"closed_at": self._now()})
        self._su.save_place(closed)
        return closed

    def reopen_place(self, scope: str, place_id: str, *, by: Actor) -> Place:
        place = self._place(scope, place_id)
        if place.closed_at is None:
            return place
        reopened = place.model_copy(update={"closed_at": None})
        self._su.save_place(reopened)
        return reopened

    def delete_place(
        self,
        scope: str,
        place_id: str,
        *,
        by: Actor,
        confirm: bool = False,
        cause_ref: str | None = None,
    ) -> list[str]:
        """Delete a place made by mistake, and everything below it.

        A place that holds child places or current placements is refused unless
        `confirm` is set. A confirmed delete first logs `removed` for each current
        placement, then deletes the places, their placements and their attributes.
        Usage rows stay. Returns the ids of the deleted places.
        """
        place = self._place(scope, place_id)
        subtree = [place, *(p for p, _ in tree.descendants(self._su, scope, place))]
        current = [pl for p in subtree for pl in self._su.placements_in(scope, p.id)]
        if (len(subtree) > 1 or current) and not confirm:
            raise NotEmpty(
                f"{place.name!r} holds {len(subtree) - 1} place(s) and "
                f"{len(current)} placement(s); confirm to delete them all"
            )
        detail: dict[str, Scalar] = {"deleted_place": place.id}
        for pl in current:
            self._log(scope, by, REMOVED, pl, cause_ref=cause_ref, detail=detail)
        ids = [p.id for p in subtree]
        self._su.delete_places(scope, ids)
        return ids

    # ==========================================================================
    # Placements
    # ==========================================================================

    def place(
        self,
        scope: str,
        thing_id: str,
        place_id: str,
        *,
        by: Actor,
        state: str | None = None,
        position: Mapping[str, Scalar] | None = None,
        cause_ref: str | None = None,
    ) -> Placement:
        """Put a thing in a place.

        Checks, in order: both exist; the place (or a place above it) is not closed;
        the thing is not the place itself or above it; the state belongs to the
        place's state set (none given: the set's initial state); the thing is not
        already in this place; for a location, the thing is in no other location.
        Logs `placed`.
        """
        thing = self._thing(scope, thing_id)
        place = self._place(scope, place_id)
        state = self._check_can_place(scope, thing, place, state, moving=None)
        placement = Placement(
            id=self._new_id("placement"),
            scope=scope,
            thing_id=thing.id,
            place_id=place.id,
            state=state,
            position=dict(position or {}),
            placed_at=self._now(),
            placed_by=by,
        )
        self._su.save_placement(placement)
        self._log(scope, by, PLACED, placement, cause_ref=cause_ref)
        return placement

    def move(
        self,
        scope: str,
        placement_id: str,
        to_place_id: str,
        *,
        by: Actor,
        state: str | None = None,
        position: Mapping[str, Scalar] | None = None,
        cause_ref: str | None = None,
    ) -> Placement:
        """Move a thing from one place to another of the same kind.

        Ends the current placement and starts a new one, so each stay keeps its own
        history. The state carries over when the new place's set has it; otherwise
        it starts from that set's initial state, unless one is given. Position and
        overrides describe the old place and do not carry over. The checks are those
        of `place`, plus: the kinds match. Logs one `moved`.
        """
        old = self._placement(scope, placement_id)
        thing = self._thing(scope, old.thing_id)
        src = self._place(scope, old.place_id)
        dst = self._place(scope, to_place_id)
        if src.kind is not dst.kind:
            raise KindMismatch(
                f"a move stays within one kind; {src.name!r} is a {src.kind.value} "
                f"and {dst.name!r} a {dst.kind.value}. Remove and place instead"
            )
        if state is None and old.state is not None:
            dst_set = resolve.state_set_of(self._su, self.catalog, scope, dst)
            spec = self.catalog.state_sets.get(dst_set) if dst_set else None
            if spec is not None and old.state in spec.states:
                state = old.state
        state = self._check_can_place(scope, thing, dst, state, moving=old)
        now = self._now()
        self._su.save_placement(old.model_copy(update={"ended_at": now}))
        new = Placement(
            id=self._new_id("placement"),
            scope=scope,
            thing_id=thing.id,
            place_id=dst.id,
            state=state,
            position=dict(position or {}),
            placed_at=now,
            placed_by=by,
        )
        self._su.save_placement(new)
        self._log(
            scope,
            by,
            MOVED,
            new,
            cause_ref=cause_ref,
            detail={"from": src.id, "to": dst.id, "ended": old.id},
        )
        return new

    def set_state(
        self,
        scope: str,
        placement_id: str,
        state: str | None,
        *,
        by: Actor,
        cause_ref: str | None = None,
    ) -> Placement:
        """Change a placement's state. None: back to the set's initial state.
        Logs `state_changed`, unless nothing changed."""
        pl = self._placement(scope, placement_id)
        place = self._place(scope, pl.place_id)
        new_state = self.catalog.resolve_state(
            resolve.state_set_of(self._su, self.catalog, scope, place), state
        )
        if new_state == pl.state:
            return pl
        updated = pl.model_copy(update={"state": new_state})
        self._su.save_placement(updated)
        self._log(
            scope,
            by,
            STATE_CHANGED,
            updated,
            cause_ref=cause_ref,
            detail={"from": pl.state, "to": new_state},
        )
        return updated

    def set_position(
        self, scope: str, placement_id: str, position: Mapping[str, Scalar], *, by: Actor
    ) -> Placement:
        """Replace a placement's position. Presentation only: no usage row."""
        pl = self._placement(scope, placement_id)
        updated = pl.model_copy(update={"position": dict(position)})
        self._su.save_placement(updated)
        return updated

    def remove(
        self, scope: str, placement_id: str, *, by: Actor, cause_ref: str | None = None
    ) -> Placement:
        """End a placement. Its attributes stay with it, as history. Logs `removed`,
        with the context the thing is leaving."""
        pl = self._placement(scope, placement_id)
        self._log(scope, by, REMOVED, pl, cause_ref=cause_ref)
        ended = pl.model_copy(update={"ended_at": self._now()})
        self._su.save_placement(ended)
        return ended

    # ==========================================================================
    # Attributes
    # ==========================================================================

    def set_attr(
        self,
        scope: str,
        subject_kind: SubjectKind,
        subject_id: str,
        key: str,
        value: AttrInput,
        *,
        by: Actor,
        inherit: bool | None = None,
        confirm: bool = False,
    ) -> Attr:
        """Set an attribute on a place, or override one on a current placement.

        The key must be in the catalog and allowed on the place (for a placement,
        the place it is in). A single-valued key replaces its current value: the old
        row is ended, not changed. A multi-valued key gains a value. Setting a value
        that is already current changes nothing. `inherit` defaults from the catalog.

        `state_set` is set on places only. If changing it would leave placements
        below in states the new set lacks, it is refused unless `confirm` is set;
        confirmed, those placements reset to the new set's initial state, each
        logged as `state_changed`.
        """
        place = self._subject_place(scope, subject_kind, subject_id)
        definition, text = self.catalog.check_attr(
            key, value, kind=place.kind, type_name=place.type
        )
        inherit = definition.inherit if inherit is None else inherit
        current = [a for a in self._su.attrs_of(scope, subject_kind, subject_id) if a.key == key]
        for a in current:
            if a.value == text and a.inherit == inherit:
                return a
        resets = self._state_set_resets(
            scope, subject_kind, place, key, (text, inherit), confirm=confirm
        )
        now = self._now()
        for a in current:
            if not definition.multi or a.value == text:
                self._su.save_attr(a.model_copy(update={"ended_at": now}))
        attr = Attr(
            id=self._new_id("attr"),
            scope=scope,
            subject_kind=subject_kind,
            subject_id=subject_id,
            key=key,
            value=text,
            inherit=inherit,
            set_at=now,
            set_by=by,
        )
        self._su.save_attr(attr)
        self._apply_resets(scope, by, resets)
        return attr

    def end_attr(
        self,
        scope: str,
        subject_kind: SubjectKind,
        subject_id: str,
        key: str,
        value: str | None = None,
        *,
        by: Actor,
        confirm: bool = False,
    ) -> list[Attr]:
        """End a key's current values (or one value of a multi-valued key). Ending
        what is not set changes nothing. Keys no longer in the catalog may be ended.
        Ending `state_set` follows the same rule as changing it (see `set_attr`)."""
        place = self._subject_place(scope, subject_kind, subject_id)
        resets = (
            self._state_set_resets(scope, subject_kind, place, key, None, confirm=confirm)
            if any(a.key == key for a in self._su.attrs_of(scope, subject_kind, subject_id))
            else []
        )
        now = self._now()
        ended = []
        for a in self._su.attrs_of(scope, subject_kind, subject_id):
            if a.key == key and (value is None or a.value == value):
                e = a.model_copy(update={"ended_at": now})
                self._su.save_attr(e)
                ended.append(e)
        self._apply_resets(scope, by, resets)
        return ended

    # ==========================================================================
    # Usage
    # ==========================================================================

    def log_use(
        self,
        scope: str,
        verb: str,
        *,
        by: Actor,
        thing_id: str | None = None,
        ref: tuple[str, str] | None = None,
        focus_place_id: str | None = None,
        cause_ref: str | None = None,
        detail: Mapping[str, Scalar] | None = None,
    ) -> Usage:
        """Record a use of a resource, given its thing or its `(ref_kind, ref_id)`.

        The verb must be in the catalog and not one the engine writes itself. The
        resource need not have a thing in this scope (it may be opened from a
        search); if it has, its current placements are frozen into the row, the
        focus place first.
        """
        if verb in KERNEL_VERBS:
            raise NotAllowedHere(f"the engine writes {verb!r} itself")
        self.catalog.verb(verb)
        if thing_id is not None:
            thing: Thing | None = self._thing(scope, thing_id)
            assert thing is not None
            ref_kind, ref_id = thing.ref_kind, thing.ref_id
        elif ref is not None:
            ref_kind, ref_id = ref
            self._engine.bindings.get(ref_kind)
            thing = self._su.find_thing(scope, ref_kind, ref_id)
        else:
            raise InvalidValue("log_use needs a thing_id or a ref")
        if focus_place_id is not None:
            self._place(scope, focus_place_id)
        placements = list(self._su.placements_of(scope, thing.id)) if thing else []
        placements.sort(key=lambda pl: pl.place_id != focus_place_id)
        usage = Usage(
            id=self._new_id("usage"),
            scope=scope,
            ref_kind=ref_kind,
            ref_id=ref_id,
            thing_id=thing.id if thing else None,
            place_id=focus_place_id,
            verb=verb,
            by=by,
            at=self._now(),
            cause_ref=cause_ref,
            context=UsageContext(
                places=self._snaps(scope, placements),
                focus_place_id=focus_place_id,
                detail=dict(detail or {}),
            ),
        )
        self._su.add_usage(usage)
        return usage

    # ==========================================================================
    # Queries
    # ==========================================================================

    def get_thing(self, scope: str, thing_id: str) -> Thing:
        return self._thing(scope, thing_id)

    def get_place(self, scope: str, place_id: str) -> Place:
        return self._place(scope, place_id)

    def get_placement(self, scope: str, placement_id: str) -> Placement:
        pl = self._su.get_placement(scope, placement_id)
        if pl is None:
            raise NotFound(f"placement {placement_id!r} not found")
        return pl

    def describe(self, scope: str, thing_id: str, *, by: Actor | None = None) -> ResourceView:
        """A thing with what its binding says about the resource now. Never refuses
        for a missing or unavailable resource: it says so."""
        thing = self._thing(scope, thing_id)
        answer = self._engine.bindings.lookup(thing.ref_kind, thing.ref_id, scope=scope, actor=by)
        if isinstance(answer, Found):
            return ResourceView(thing=thing, status="found", title=answer.title)
        if isinstance(answer, Missing):
            return ResourceView(thing=thing, status="missing")
        return ResourceView(thing=thing, status="unavailable", reason=answer.reason)

    def top_places(self, scope: str, kind: PlaceKind | None = None) -> list[Place]:
        return [p for p in self._su.child_places(scope, None) if kind is None or p.kind is kind]

    def children(self, scope: str, place_id: str) -> list[Place]:
        self._place(scope, place_id)
        return list(self._su.child_places(scope, place_id))

    def path(self, scope: str, place_id: str) -> list[Place]:
        """From the top down to this place."""
        return tree.path(self._su, scope, self._place(scope, place_id))

    def place_context(self, scope: str, place_id: str) -> Effective:
        """What a placement directly in this place inherits."""
        return resolve.place_context(self._su, scope, self._place(scope, place_id))

    def effective(self, scope: str, placement_id: str) -> Effective:
        return resolve.effective(self._su, scope, self.get_placement(scope, placement_id))

    def state_set(self, scope: str, place_id: str) -> str | None:
        return resolve.state_set_of(self._su, self.catalog, scope, self._place(scope, place_id))

    def contents(self, scope: str, place_id: str) -> list[PlacementView]:
        """The current placements in a place."""
        place = self._place(scope, place_id)
        return [self._view(scope, pl, place) for pl in self._su.placements_in(scope, place.id)]

    def under(self, scope: str, place_id: str) -> list[PlacementView]:
        """The current placements in a place and every place below it."""
        place = self._place(scope, place_id)
        out = []
        for p in [place, *(d for d, _ in tree.descendants(self._su, scope, place))]:
            out += [self._view(scope, pl, p) for pl in self._su.placements_in(scope, p.id)]
        return out

    def where(self, scope: str, thing_id: str) -> list[PlacementView]:
        """Every current placement of a thing, each with its context."""
        thing = self._thing(scope, thing_id)
        return [
            self._view(scope, pl, self._place(scope, pl.place_id))
            for pl in self._su.placements_of(scope, thing.id)
        ]

    def conflicts(self, scope: str, thing_id: str) -> dict[str, dict[str, list[str]]]:
        """Keys whose effective values differ across a thing's current placements:
        key -> {placement id: values}. Shown for the user to settle; never merged."""
        seen: dict[str, dict[str, list[str]]] = {}
        for v in self.where(scope, thing_id):
            for key, values in v.effective.items():
                seen.setdefault(key, {})[v.placement.id] = values
        return {
            key: by_placement
            for key, by_placement in sorted(seen.items())
            if len({tuple(sorted(vals)) for vals in by_placement.values()}) > 1
        }

    def unplaced(self, scope: str) -> list[Thing]:
        """Things with no current placement."""
        placed = {pl.thing_id for pl in self._su.current_placements(scope)}
        return [t for t in self._su.list_things(scope) if t.id not in placed]

    def history(self, scope: str, ref_kind: str, ref_id: str) -> list[Usage]:
        """A resource's usage in this scope, oldest first."""
        return list(self._su.usage_of(scope, ref_kind, ref_id))

    def attr_history(
        self, scope: str, subject_kind: SubjectKind, subject_id: str, key: str | None = None
    ) -> list[Attr]:
        """Every row ever set on a subject, ended ones included, oldest first."""
        rows = self._su.attrs_of(scope, subject_kind, subject_id, current=False)
        return [a for a in rows if key is None or a.key == key]

    # ==========================================================================
    # Guards and helpers
    # ==========================================================================

    def _check_can_hold(self, parent: Place, kind: PlaceKind) -> None:
        if parent.kind is not kind:
            raise KindMismatch(
                f"{parent.name!r} is a {parent.kind.value}; a place inside it must be "
                f"a {parent.kind.value} too, not a {kind.value}"
            )
        closed = tree.closed_by(self._su, parent.scope, parent)
        if closed is not None:
            raise Closed(f"{closed.name!r} is closed")

    def _check_can_place(
        self,
        scope: str,
        thing: Thing,
        place: Place,
        state: str | None,
        *,
        moving: Placement | None,
    ) -> str | None:
        closed = tree.closed_by(self._su, scope, place)
        if closed is not None:
            raise Closed(f"{closed.name!r} is closed")
        as_place = self._su.place_of_thing(scope, thing.id)
        if as_place is not None and as_place.id in {
            p.id for p in tree.chain(self._su, scope, place)
        }:
            raise Cycle(f"{as_place.name!r} cannot go inside itself or a place below it")
        resolved = self.catalog.resolve_state(
            resolve.state_set_of(self._su, self.catalog, scope, place), state
        )
        current = [
            pl
            for pl in self._su.placements_of(scope, thing.id)
            if moving is None or pl.id != moving.id
        ]
        if any(pl.place_id == place.id for pl in current):
            raise AlreadyPlaced(f"it is already in {place.name!r}")
        if not RULES[place.kind].many_per_thing:
            for pl in current:
                other = self._su.get_place(scope, pl.place_id)
                if other is not None and other.kind is place.kind:
                    raise LocationConflict(
                        f"it is already in {other.name!r}; a thing is in one "
                        f"{place.kind.value} at a time, so move it instead"
                    )
        return resolved

    def _state_set_resets(
        self,
        scope: str,
        subject_kind: SubjectKind,
        place: Place,
        key: str,
        new_pick: tuple[str, bool] | None,
        *,
        confirm: bool,
    ) -> list[tuple[Placement, str | None]]:
        """For a change to `state_set` on `place`: the placements below it whose state
        the new set lacks, each with the state it would reset to. Refuses unless
        confirmed. Any other key: nothing."""
        if key != STATE_SET_KEY:
            return []
        if subject_kind != "place":
            raise NotAllowedHere(f"{STATE_SET_KEY!r} is set on places, not placements")
        suppose = (place.id, *new_pick) if new_pick else (place.id, None, True)
        resets: list[tuple[Placement, str | None]] = []
        for p in [place, *(d for d, _ in tree.descendants(self._su, scope, place))]:
            new_set = resolve.state_set_of(self._su, self.catalog, scope, p, suppose=suppose)
            spec = self.catalog.state_sets.get(new_set) if new_set else None
            for pl in self._su.placements_in(scope, p.id):
                if pl.state is not None and (spec is None or pl.state not in spec.states):
                    resets.append((pl, spec.initial if spec else None))
        if resets and not confirm:
            raise StatesWouldChange(
                f"{len(resets)} placement(s) under {place.name!r} hold states the new set "
                "does not have; confirm to reset them to its initial state"
            )
        return resets

    def _apply_resets(
        self, scope: str, by: Actor, resets: list[tuple[Placement, str | None]]
    ) -> None:
        for pl, state in resets:
            updated = pl.model_copy(update={"state": state})
            self._su.save_placement(updated)
            self._log(
                scope,
                by,
                STATE_CHANGED,
                updated,
                cause_ref=None,
                detail={"from": pl.state, "to": state, "because": STATE_SET_KEY},
            )

    def _check_thing_is_not_a_place(self, scope: str, thing_id: str) -> None:
        existing = self._su.place_of_thing(scope, thing_id)
        if existing is not None:
            raise NotAllowedHere(f"that thing is already the place {existing.name!r}")

    def _subject_place(self, scope: str, subject_kind: SubjectKind, subject_id: str) -> Place:
        if subject_kind == "place":
            return self._place(scope, subject_id)
        pl = self._placement(scope, subject_id)
        return self._place(scope, pl.place_id)

    def _log(
        self,
        scope: str,
        by: Actor,
        verb: str,
        placement: Placement,
        *,
        cause_ref: str | None,
        detail: Mapping[str, Scalar] | None = None,
    ) -> Usage:
        """A usage row for a change the engine made. The changed placement is the
        focus; the thing's other current placements follow."""
        thing = self._thing(scope, placement.thing_id)
        others = [pl for pl in self._su.placements_of(scope, thing.id) if pl.id != placement.id]
        usage = Usage(
            id=self._new_id("usage"),
            scope=scope,
            ref_kind=thing.ref_kind,
            ref_id=thing.ref_id,
            thing_id=thing.id,
            place_id=placement.place_id,
            verb=verb,
            by=by,
            at=self._now(),
            cause_ref=cause_ref,
            context=UsageContext(
                places=self._snaps(scope, [placement, *others]),
                focus_place_id=placement.place_id,
                detail=dict(detail or {}),
            ),
        )
        self._su.add_usage(usage)
        return usage

    def _snaps(self, scope: str, placements: Sequence[Placement]) -> list[PlaceSnap]:
        snaps = (resolve.snapshot(self._su, scope, pl) for pl in placements)
        return [s for s in snaps if s is not None]

    def _view(self, scope: str, pl: Placement, place: Place) -> PlacementView:
        return PlacementView(
            placement=pl,
            thing=self._thing(scope, pl.thing_id),
            place=place,
            path=[p.name for p in tree.path(self._su, scope, place)],
            effective=resolve.effective(self._su, scope, pl, place),
        )

    def _thing(self, scope: str, thing_id: str) -> Thing:
        t = self._su.get_thing(scope, thing_id)
        if t is None:
            raise NotFound(f"thing {thing_id!r} not found")
        return t

    def _place(self, scope: str, place_id: str) -> Place:
        p = self._su.get_place(scope, place_id)
        if p is None:
            raise NotFound(f"place {place_id!r} not found")
        return p

    def _placement(self, scope: str, placement_id: str) -> Placement:
        """A current placement; an ended one is history and cannot be changed."""
        pl = self.get_placement(scope, placement_id)
        if pl.ended_at is not None:
            raise NotFound(f"placement {placement_id!r} has ended")
        return pl

    def _now(self) -> datetime:
        return self._engine.clock.now()

    def _new_id(self, prefix: str) -> str:
        return self._engine.ids.new(prefix)
