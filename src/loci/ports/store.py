"""The storage port.

A store keeps records and nothing else: it knows no rules. The engine checks every
rule before it writes, so a store only has to save, fetch and delete faithfully.

The host owns the transaction. It opens a unit with `Store.begin()`, the engine works
inside it, and the unit commits or rolls back as one. A unit may touch any number of
scopes, so one event that changes two arrangements (a loan changes the lender's and
the borrower's) is all or nothing.

Every read takes a scope and returns only that scope's rows. That is how the engine
keeps scopes closed: a record in another scope is simply not found.

Records are values. `save_*` inserts a row or replaces the row with the same id.
Attr rows are replaced only to end them (set `ended_at`); they are never otherwise
changed. Usage rows are only ever added.
"""

from collections.abc import Sequence
from typing import Literal, Protocol

from loci.kernel.models import Attr, Place, Placement, Thing, Usage

SubjectKind = Literal["place", "placement"]


class StoreUnit(Protocol):
    """One unit of work. Use as a context manager through `Engine.unit()`."""

    # -- things --
    def get_thing(self, scope: str, thing_id: str) -> Thing | None: ...
    def find_thing(self, scope: str, ref_kind: str, ref_id: str) -> Thing | None: ...
    def list_things(self, scope: str) -> Sequence[Thing]: ...
    def save_thing(self, thing: Thing) -> None: ...

    # -- places --
    def get_place(self, scope: str, place_id: str) -> Place | None: ...
    def child_places(self, scope: str, parent_id: str | None) -> Sequence[Place]: ...
    def place_of_thing(self, scope: str, thing_id: str) -> Place | None: ...
    def save_place(self, place: Place) -> None: ...
    def delete_places(self, scope: str, place_ids: Sequence[str]) -> None:
        """Delete these places, every placement in them, and every Attr row whose
        subject is one of them or one of those placements. Usage rows stay."""
        ...

    # -- placements --
    def get_placement(self, scope: str, placement_id: str) -> Placement | None: ...
    def placements_in(
        self, scope: str, place_id: str, *, current: bool = True
    ) -> Sequence[Placement]: ...
    def placements_of(
        self, scope: str, thing_id: str, *, current: bool = True
    ) -> Sequence[Placement]: ...
    def current_placements(self, scope: str) -> Sequence[Placement]: ...
    def save_placement(self, placement: Placement) -> None: ...

    # -- attributes --
    def attrs_of(
        self, scope: str, subject_kind: SubjectKind, subject_id: str, *, current: bool = True
    ) -> Sequence[Attr]:
        """Ordered by `set_at`, oldest first."""
        ...

    def save_attr(self, attr: Attr) -> None: ...

    # -- usage --
    def add_usage(self, usage: Usage) -> None: ...
    def usage_of(self, scope: str, ref_kind: str, ref_id: str) -> Sequence[Usage]:
        """Ordered by `at`, oldest first."""
        ...

    # -- the unit --
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class Store(Protocol):
    def begin(self) -> StoreUnit: ...
