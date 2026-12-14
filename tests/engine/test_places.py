"""Creating, nesting, closing and deleting places."""

import pytest

from loci.catalog import load_catalog
from loci.engine import Engine, Unit
from loci.kernel import (
    MAX_DEPTH,
    Closed,
    Cycle,
    InvalidValue,
    KindMismatch,
    NotAllowedHere,
    NotEmpty,
    PlaceKind,
    TooDeep,
    UnknownName,
)
from loci.ports import Bindings
from loci.stores import MemoryStore

from .conftest import ANN, S


def test_kind_and_layout_come_from_the_type(u: Unit) -> None:
    home = u.create_place(S, by=ANN, type="home", name="Home")
    room = u.create_place(S, by=ANN, type="room", name="Study", parent_id=home.id)
    shelf = u.create_place(S, by=ANN, type="shelf", name="Top shelf", parent_id=room.id)
    assert (home.kind, shelf.kind) == (PlaceKind.LOCATION, PlaceKind.LOCATION)
    assert shelf.layout == "shelf"
    assert [p.name for p in u.path(S, shelf.id)] == ["Home", "Study", "Top shelf"]


def test_there_is_no_root_only_top_level_places_by_kind(u: Unit) -> None:
    u.create_place(S, by=ANN, type="home", name="Home")
    u.create_place(S, by=ANN, type="project", name="Taxes")
    u.create_place(S, by=ANN, type="board", name="Ideas")
    assert len(u.top_places(S)) == 3
    assert [p.name for p in u.top_places(S, PlaceKind.CONTEXT)] == ["Taxes"]


@pytest.mark.parametrize(
    ("type_", "parent", "error"),
    [
        ("room", None, NotAllowedHere),  # not top level
        ("project", "home", KindMismatch),  # a context inside a location
        ("box", "home", NotAllowedHere),  # a home accepts rooms only
        ("shelve", None, UnknownName),
    ],
)
def test_create_refusals(u: Unit, type_: str, parent: str | None, error: type) -> None:
    parents = {"home": u.create_place(S, by=ANN, type="home", name="Home").id}
    with pytest.raises(error):
        u.create_place(S, by=ANN, type=type_, name="X", parent_id=parents.get(parent or ""))


def test_layout_must_be_one_the_type_accepts(u: Unit) -> None:
    with pytest.raises(UnknownName, match="layout"):
        u.create_place(S, by=ANN, type="project", name="P", layout="shelf")


def test_names_are_required(u: Unit) -> None:
    with pytest.raises(InvalidValue):
        u.create_place(S, by=ANN, type="project", name="  ")


def test_nesting_is_capped() -> None:
    engine = Engine(load_catalog(), MemoryStore(), Bindings())
    with engine.unit() as u:
        parent: str | None = None
        for i in range(MAX_DEPTH):
            parent = u.create_place(S, by=ANN, type="context", name=f"L{i}", parent_id=parent).id
        with pytest.raises(TooDeep):
            u.create_place(S, by=ANN, type="context", name="too deep", parent_id=parent)


def test_nest_refuses_cycles(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    b = u.create_place(S, by=ANN, type="project", name="B", parent_id=a.id)
    with pytest.raises(Cycle):
        u.nest_place(S, a.id, b.id, by=ANN)
    with pytest.raises(Cycle):
        u.nest_place(S, a.id, a.id, by=ANN)


def test_nest_moves_the_subtree_and_checks_types(u: Unit) -> None:
    home = u.create_place(S, by=ANN, type="home", name="Home")
    study = u.create_place(S, by=ANN, type="room", name="Study", parent_id=home.id)
    attic = u.create_place(S, by=ANN, type="room", name="Attic", parent_id=home.id)
    shelf = u.create_place(S, by=ANN, type="shelf", name="Shelf", parent_id=study.id)
    u.nest_place(S, shelf.id, attic.id, by=ANN)
    assert [p.name for p in u.path(S, shelf.id)] == ["Home", "Attic", "Shelf"]
    with pytest.raises(NotAllowedHere):
        u.nest_place(S, study.id, None, by=ANN)  # rooms are never top level


def test_closing_refuses_new_children_and_reopen_undoes_it(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    u.close_place(S, a.id, by=ANN)
    with pytest.raises(Closed):
        u.create_place(S, by=ANN, type="project", name="B", parent_id=a.id)
    u.reopen_place(S, a.id, by=ANN)
    u.create_place(S, by=ANN, type="project", name="B", parent_id=a.id)


def test_update_renames_and_checks_layout(u: Unit) -> None:
    p = u.create_place(S, by=ANN, type="project", name="Draft")
    assert u.update_place(S, p.id, by=ANN, name="Final", layout="list").name == "Final"
    with pytest.raises(UnknownName):
        u.update_place(S, p.id, by=ANN, layout="shelf")


def test_delete_refuses_non_empty_places_unless_confirmed(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    b = u.create_place(S, by=ANN, type="project", name="B", parent_id=a.id)
    thing = u.ensure_thing(S, "file", "r1")
    u.place(S, thing.id, b.id, by=ANN)
    u.set_attr(S, "place", b.id, "tax_year", 2026, by=ANN)
    with pytest.raises(NotEmpty, match="1 place"):
        u.delete_place(S, a.id, by=ANN)
    assert u.delete_place(S, a.id, by=ANN, confirm=True) == [a.id, b.id]
    assert u.top_places(S) == []
    assert u.unplaced(S) == [thing]
    # the log keeps the removal, with the context as it was
    last = u.history(S, "file", "r1")[-1]
    assert last.verb == "removed"
    assert last.context.places[0].attrs == {"tax_year": ["2026"]}


def test_an_empty_place_deletes_without_confirming(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    assert u.delete_place(S, a.id, by=ANN) == [a.id]


def test_a_place_can_be_a_thing(u: Unit) -> None:
    home = u.create_place(S, by=ANN, type="home", name="Home")
    room = u.create_place(S, by=ANN, type="room", name="Study", parent_id=home.id)
    crate = u.ensure_thing(S, "object", "crate")
    box = u.create_place(S, by=ANN, type="box", name="Crate", parent_id=room.id, thing_id=crate.id)
    assert box.thing_id == crate.id
    with pytest.raises(NotAllowedHere, match="already the place"):
        u.create_place(S, by=ANN, type="box", name="Again", parent_id=room.id, thing_id=crate.id)
