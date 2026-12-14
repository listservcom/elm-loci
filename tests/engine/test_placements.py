"""Placing, moving, re-stating and removing things, and the rules that refuse them."""

import pytest

from loci.engine import Unit
from loci.kernel import (
    AlreadyPlaced,
    Closed,
    Cycle,
    KindMismatch,
    LocationConflict,
    NotAllowedHere,
    NotFound,
    UnknownName,
)

from .conftest import ANN, S


@pytest.fixture
def home(u: Unit) -> dict[str, str]:
    h = u.create_place(S, by=ANN, type="home", name="Home")
    study = u.create_place(S, by=ANN, type="room", name="Study", parent_id=h.id)
    attic = u.create_place(S, by=ANN, type="room", name="Attic", parent_id=h.id)
    shelf = u.create_place(S, by=ANN, type="shelf", name="Shelf", parent_id=study.id)
    return {"home": h.id, "study": study.id, "attic": attic.id, "shelf": shelf.id}


def test_placing_gives_the_initial_state(u: Unit, home: dict[str, str]) -> None:
    lamp = u.ensure_thing(S, "object", "lamp")
    pl = u.place(S, lamp.id, home["shelf"], by=ANN)
    assert pl.state == "stored"  # the home's storage set, found up the tree
    assert u.contents(S, home["shelf"])[0].path == ["Home", "Study", "Shelf"]


def test_a_thing_is_in_one_location_at_a_time(u: Unit, home: dict[str, str]) -> None:
    lamp = u.ensure_thing(S, "object", "lamp")
    pl = u.place(S, lamp.id, home["shelf"], by=ANN)
    with pytest.raises(LocationConflict, match="move it instead"):
        u.place(S, lamp.id, home["attic"], by=ANN)
    moved = u.move(S, pl.id, home["attic"], by=ANN)
    assert [v.place.name for v in u.where(S, lamp.id)] == ["Attic"]
    assert u.get_placement(S, pl.id).ended_at is not None
    assert moved.id != pl.id  # each stay is its own row


def test_a_thing_can_be_in_several_contexts(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="Trip")
    b = u.create_place(S, by=ANN, type="tax_year", name="2026")
    r = u.ensure_thing(S, "file", "r1")
    u.place(S, r.id, a.id, by=ANN)
    u.place(S, r.id, b.id, by=ANN)
    assert len(u.where(S, r.id)) == 2
    with pytest.raises(AlreadyPlaced):
        u.place(S, r.id, a.id, by=ANN)


def test_states_must_come_from_the_places_set(u: Unit) -> None:
    p = u.create_place(S, by=ANN, type="project", name="Trip")
    r = u.ensure_thing(S, "file", "r1")
    with pytest.raises(UnknownName, match="for_sale"):
        u.place(S, r.id, p.id, by=ANN, state="for_sale")
    pl = u.place(S, r.id, p.id, by=ANN, state="under_review")
    assert u.set_state(S, pl.id, "filed", by=ANN).state == "filed"
    assert u.set_state(S, pl.id, None, by=ANN).state == "open"  # back to initial


def test_collections_take_no_state(u: Unit) -> None:
    board = u.create_place(S, by=ANN, type="board", name="Ideas")
    r = u.ensure_thing(S, "file", "r1")
    assert u.place(S, r.id, board.id, by=ANN).state is None
    with pytest.raises(NotAllowedHere, match="no states"):
        u.place(S, u.ensure_thing(S, "file", "r2").id, board.id, by=ANN, state="open")


def test_closed_places_refuse_new_placements_below_them(u: Unit) -> None:
    year = u.create_place(S, by=ANN, type="project", name="2025")
    q1 = u.create_place(S, by=ANN, type="project", name="Q1", parent_id=year.id)
    r = u.ensure_thing(S, "file", "r1")
    u.place(S, r.id, q1.id, by=ANN)
    u.close_place(S, year.id, by=ANN)
    with pytest.raises(Closed, match="2025"):
        u.place(S, u.ensure_thing(S, "file", "r2").id, q1.id, by=ANN)
    assert len(u.contents(S, q1.id)) == 1  # existing placements stay


def test_a_container_cannot_go_inside_itself(u: Unit, home: dict[str, str]) -> None:
    crate = u.ensure_thing(S, "object", "crate")
    box = u.create_place(
        S, by=ANN, type="box", name="Crate", parent_id=home["shelf"], thing_id=crate.id
    )
    with pytest.raises(Cycle):
        u.place(S, crate.id, box.id, by=ANN)
    u.place(S, crate.id, home["shelf"], by=ANN)  # it can sit on the shelf it is under


def test_moves_stay_within_one_kind(u: Unit, home: dict[str, str]) -> None:
    trip = u.create_place(S, by=ANN, type="project", name="Trip")
    lamp = u.ensure_thing(S, "object", "lamp")
    pl = u.place(S, lamp.id, home["shelf"], by=ANN)
    with pytest.raises(KindMismatch):
        u.move(S, pl.id, trip.id, by=ANN)


def test_removing_ends_the_stay_and_placing_again_starts_a_new_one(u: Unit) -> None:
    p = u.create_place(S, by=ANN, type="project", name="Trip")
    r = u.ensure_thing(S, "file", "r1")
    first = u.place(S, r.id, p.id, by=ANN)
    u.remove(S, first.id, by=ANN)
    assert u.unplaced(S) == [r]
    second = u.place(S, r.id, p.id, by=ANN)
    assert second.id != first.id
    with pytest.raises(NotFound, match="ended"):
        u.set_state(S, first.id, "filed", by=ANN)


def test_position_is_kept_and_never_logged(u: Unit) -> None:
    p = u.create_place(S, by=ANN, type="project", name="Trip")
    r = u.ensure_thing(S, "file", "r1")
    pl = u.place(S, r.id, p.id, by=ANN, position={"x": 0.1, "y": 0.2})
    before = len(u.history(S, "file", "r1"))
    assert u.set_position(S, pl.id, {"x": 0.5}, by=ANN).position == {"x": 0.5}
    assert len(u.history(S, "file", "r1")) == before


def test_under_lists_everything_below_a_place(u: Unit, home: dict[str, str]) -> None:
    lamp = u.ensure_thing(S, "object", "lamp")
    crate = u.ensure_thing(S, "object", "crate")
    u.place(S, lamp.id, home["shelf"], by=ANN)
    u.place(S, crate.id, home["attic"], by=ANN)
    assert {v.thing.ref_id for v in u.under(S, home["home"])} == {"lamp", "crate"}
    assert {v.thing.ref_id for v in u.under(S, home["study"])} == {"lamp"}


def test_a_move_keeps_the_state_when_the_new_place_has_it(u: Unit, home: dict[str, str]) -> None:
    lamp = u.ensure_thing(S, "object", "lamp")
    pl = u.place(S, lamp.id, home["shelf"], by=ANN, state="in_use")
    assert u.move(S, pl.id, home["attic"], by=ANN).state == "in_use"


def test_a_move_starts_over_when_the_new_place_lacks_the_state(u: Unit) -> None:
    trip = u.create_place(S, by=ANN, type="project", name="Trip")
    sale = u.create_place(S, by=ANN, type="project", name="Clear-out")
    u.set_attr(S, "place", sale.id, "state_set", "sale", by=ANN)
    r = u.ensure_thing(S, "file", "r1")
    pl = u.place(S, r.id, trip.id, by=ANN, state="under_review")
    assert u.move(S, pl.id, sale.id, by=ANN).state == "for_sale"
