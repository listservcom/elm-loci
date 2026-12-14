"""An in-memory store. For tests, examples and prototypes; nothing is persisted.

A unit works on its own copy of the tables (records are immutable, so the copy is
shallow and cheap) and swaps it in on commit. Units are not meant to overlap: if the
store changed after a unit began, committing that unit raises `ConflictError` rather
than losing the other unit's writes.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from loci.kernel.errors import LociError
from loci.kernel.models import Attr, Place, Placement, Thing, Usage
from loci.ports.store import SubjectKind


class ConflictError(LociError):
    """The store changed while this unit was open."""


@dataclass
class _Tables:
    things: dict[str, Thing] = field(default_factory=dict)
    places: dict[str, Place] = field(default_factory=dict)
    placements: dict[str, Placement] = field(default_factory=dict)
    attrs: dict[str, Attr] = field(default_factory=dict)
    usage: list[Usage] = field(default_factory=list)

    def copy(self) -> "_Tables":
        return _Tables(
            dict(self.things),
            dict(self.places),
            dict(self.placements),
            dict(self.attrs),
            list(self.usage),
        )


class MemoryStore:
    def __init__(self) -> None:
        self._tables = _Tables()
        self._version = 0

    def begin(self) -> "MemoryUnit":
        return MemoryUnit(self, self._tables.copy(), self._version)

    def _commit(self, tables: _Tables, base_version: int) -> None:
        if base_version != self._version:
            raise ConflictError("the store changed after this unit began")
        self._tables = tables
        self._version += 1


class MemoryUnit:
    def __init__(self, store: MemoryStore, tables: _Tables, version: int) -> None:
        self._store = store
        self._t = tables
        self._version = version
        self._open = True

    # -- things --

    def get_thing(self, scope: str, thing_id: str) -> Thing | None:
        t = self._t.things.get(thing_id)
        return t if t is not None and t.scope == scope else None

    def find_thing(self, scope: str, ref_kind: str, ref_id: str) -> Thing | None:
        for t in self._t.things.values():
            if t.scope == scope and t.ref_kind == ref_kind and t.ref_id == ref_id:
                return t
        return None

    def list_things(self, scope: str) -> Sequence[Thing]:
        return [t for t in self._t.things.values() if t.scope == scope]

    def save_thing(self, thing: Thing) -> None:
        self._t.things[thing.id] = thing

    # -- places --

    def get_place(self, scope: str, place_id: str) -> Place | None:
        p = self._t.places.get(place_id)
        return p if p is not None and p.scope == scope else None

    def child_places(self, scope: str, parent_id: str | None) -> Sequence[Place]:
        out = [p for p in self._t.places.values() if p.scope == scope and p.parent_id == parent_id]
        return sorted(out, key=lambda p: (p.sort, p.name, p.id))

    def place_of_thing(self, scope: str, thing_id: str) -> Place | None:
        for p in self._t.places.values():
            if p.scope == scope and p.thing_id == thing_id:
                return p
        return None

    def save_place(self, place: Place) -> None:
        self._t.places[place.id] = place

    def delete_places(self, scope: str, place_ids: Sequence[str]) -> None:
        doomed = {i for i in place_ids if self.get_place(scope, i) is not None}
        gone_placements = {
            pl.id
            for pl in self._t.placements.values()
            if pl.scope == scope and pl.place_id in doomed
        }
        for i in doomed:
            del self._t.places[i]
        for i in gone_placements:
            del self._t.placements[i]
        self._t.attrs = {
            k: a
            for k, a in self._t.attrs.items()
            if not (
                a.scope == scope
                and (
                    (a.subject_kind == "place" and a.subject_id in doomed)
                    or (a.subject_kind == "placement" and a.subject_id in gone_placements)
                )
            )
        }

    # -- placements --

    def get_placement(self, scope: str, placement_id: str) -> Placement | None:
        pl = self._t.placements.get(placement_id)
        return pl if pl is not None and pl.scope == scope else None

    def placements_in(
        self, scope: str, place_id: str, *, current: bool = True
    ) -> Sequence[Placement]:
        return self._placements(scope, current, lambda pl: pl.place_id == place_id)

    def placements_of(
        self, scope: str, thing_id: str, *, current: bool = True
    ) -> Sequence[Placement]:
        return self._placements(scope, current, lambda pl: pl.thing_id == thing_id)

    def current_placements(self, scope: str) -> Sequence[Placement]:
        return self._placements(scope, True, lambda pl: True)

    def _placements(
        self, scope: str, current: bool, keep: Callable[[Placement], bool]
    ) -> list[Placement]:
        out = [
            pl
            for pl in self._t.placements.values()
            if pl.scope == scope and keep(pl) and (not current or pl.ended_at is None)
        ]
        return sorted(out, key=lambda pl: (pl.placed_at, pl.id))

    def save_placement(self, placement: Placement) -> None:
        self._t.placements[placement.id] = placement

    # -- attributes --

    def attrs_of(
        self, scope: str, subject_kind: SubjectKind, subject_id: str, *, current: bool = True
    ) -> Sequence[Attr]:
        out = [
            a
            for a in self._t.attrs.values()
            if a.scope == scope
            and a.subject_kind == subject_kind
            and a.subject_id == subject_id
            and (not current or a.ended_at is None)
        ]
        return sorted(out, key=lambda a: (a.set_at, a.id))

    def save_attr(self, attr: Attr) -> None:
        self._t.attrs[attr.id] = attr

    # -- usage --

    def add_usage(self, usage: Usage) -> None:
        self._t.usage.append(usage)

    def usage_of(self, scope: str, ref_kind: str, ref_id: str) -> Sequence[Usage]:
        out = [
            u
            for u in self._t.usage
            if u.scope == scope and u.ref_kind == ref_kind and u.ref_id == ref_id
        ]
        return sorted(out, key=lambda u: u.at)

    # -- the unit --

    def commit(self) -> None:
        self._check_open()
        self._store._commit(self._t, self._version)
        self._open = False

    def rollback(self) -> None:
        self._open = False

    def _check_open(self) -> None:
        if not self._open:
            raise LociError("this unit is already committed or rolled back")
