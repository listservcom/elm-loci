"""Attributes, inheritance by kind, overrides, conflicts and state sets."""

import pytest

from loci.engine import Unit
from loci.kernel import NotAllowedHere, StatesWouldChange, UnknownName

from .conftest import ANN, S


def test_a_context_passes_everything_down(u: Unit) -> None:
    taxes = u.create_place(S, by=ANN, type="project", name="Taxes")
    trip = u.create_place(S, by=ANN, type="project", name="Trip", parent_id=taxes.id)
    u.set_attr(S, "place", taxes.id, "expense_type", "business", by=ANN)
    u.set_attr(S, "place", taxes.id, "tax_year", 2026, by=ANN)
    r = u.ensure_thing(S, "file", "r1")
    pl = u.place(S, r.id, trip.id, by=ANN)
    assert u.effective(S, pl.id) == {"expense_type": ["business"], "tax_year": ["2026"]}


def test_the_nearest_level_wins(u: Unit) -> None:
    taxes = u.create_place(S, by=ANN, type="project", name="Taxes")
    trip = u.create_place(S, by=ANN, type="project", name="Trip", parent_id=taxes.id)
    u.set_attr(S, "place", taxes.id, "expense_type", "business", by=ANN)
    u.set_attr(S, "place", trip.id, "expense_type", "personal", by=ANN)
    assert u.place_context(S, trip.id) == {"expense_type": ["personal"]}


def test_a_placement_override_wins_over_everything(u: Unit) -> None:
    taxes = u.create_place(S, by=ANN, type="project", name="Taxes")
    u.set_attr(S, "place", taxes.id, "expense_type", "business", by=ANN)
    pl = u.place(S, u.ensure_thing(S, "file", "r2").id, taxes.id, by=ANN)
    u.set_attr(S, "placement", pl.id, "expense_type", "personal", by=ANN)
    assert u.effective(S, pl.id)["expense_type"] == ["personal"]
    u.end_attr(S, "placement", pl.id, "expense_type", by=ANN)
    assert u.effective(S, pl.id)["expense_type"] == ["business"]


def test_a_location_passes_only_marked_attributes(u: Unit) -> None:
    home = u.create_place(S, by=ANN, type="home", name="Home")
    room = u.create_place(S, by=ANN, type="room", name="Study", parent_id=home.id)
    shelf = u.create_place(S, by=ANN, type="shelf", name="Shelf", parent_id=room.id)
    u.set_attr(S, "place", room.id, "climate_controlled", True, by=ANN)  # inherit by default
    u.set_attr(S, "place", room.id, "shelf_label", "Study wall", by=ANN)  # inherit: false
    u.set_attr(S, "place", shelf.id, "shelf_label", "Top", by=ANN)
    assert u.place_context(S, shelf.id) == {
        "climate_controlled": ["true"],
        "shelf_label": ["Top"],  # its own: depth 0 always applies
    }
    u.end_attr(S, "place", shelf.id, "shelf_label", by=ANN)
    assert "shelf_label" not in u.place_context(S, shelf.id)  # the room's does not pass


def test_a_collection_passes_nothing_even_to_its_members(u: Unit) -> None:
    board = u.create_place(S, by=ANN, type="board", name="Ideas")
    u.set_attr(S, "place", board.id, "topic", "travel", by=ANN)
    pl = u.place(S, u.ensure_thing(S, "file", "r1").id, board.id, by=ANN)
    assert u.effective(S, pl.id) == {}


def test_single_values_replace_and_keep_history(u: Unit, clock) -> None:  # type: ignore[no-untyped-def]
    p = u.create_place(S, by=ANN, type="project", name="P")
    u.set_attr(S, "place", p.id, "tax_year", 2025, by=ANN)
    clock.advance(days=1)
    u.set_attr(S, "place", p.id, "tax_year", 2026, by=ANN)
    rows = u.attr_history(S, "place", p.id, "tax_year")
    assert [(a.value, a.ended_at is None) for a in rows] == [("2025", False), ("2026", True)]
    assert u.place_context(S, p.id) == {"tax_year": ["2026"]}
    # setting what is already set changes nothing
    assert u.set_attr(S, "place", p.id, "tax_year", "2026", by=ANN).id == rows[-1].id


def test_multi_valued_keys_collect_values(u: Unit) -> None:
    p = u.create_place(S, by=ANN, type="project", name="P")
    u.set_attr(S, "place", p.id, "topic", "travel", by=ANN)
    u.set_attr(S, "place", p.id, "topic", "work", by=ANN)
    assert u.place_context(S, p.id) == {"topic": ["travel", "work"]}
    u.end_attr(S, "place", p.id, "topic", "travel", by=ANN)
    assert u.place_context(S, p.id) == {"topic": ["work"]}


def test_attribute_refusals(u: Unit) -> None:
    home = u.create_place(S, by=ANN, type="home", name="Home")
    with pytest.raises(NotAllowedHere, match="context"):
        u.set_attr(S, "place", home.id, "expense_type", "business", by=ANN)
    with pytest.raises(UnknownName) as e:
        u.set_attr(S, "place", home.id, "climate_controled", True, by=ANN)
    assert e.value.close == ("climate_controlled",)


def test_conflicts_across_placements_are_shown_not_merged(u: Unit) -> None:
    work = u.create_place(S, by=ANN, type="project", name="Work")
    life = u.create_place(S, by=ANN, type="project", name="Life")
    u.set_attr(S, "place", work.id, "expense_type", "business", by=ANN)
    u.set_attr(S, "place", life.id, "expense_type", "personal", by=ANN)
    u.set_attr(S, "place", work.id, "tax_year", 2026, by=ANN)
    u.set_attr(S, "place", life.id, "tax_year", 2026, by=ANN)
    r = u.ensure_thing(S, "file", "r1")
    a = u.place(S, r.id, work.id, by=ANN)
    b = u.place(S, r.id, life.id, by=ANN)
    assert u.conflicts(S, r.id) == {"expense_type": {a.id: ["business"], b.id: ["personal"]}}


def test_moving_a_place_changes_what_its_contents_mean(u: Unit) -> None:
    biz = u.create_place(S, by=ANN, type="project", name="Business")
    home = u.create_place(S, by=ANN, type="project", name="Household")
    u.set_attr(S, "place", biz.id, "expense_type", "business", by=ANN)
    u.set_attr(S, "place", home.id, "expense_type", "personal", by=ANN)
    trip = u.create_place(S, by=ANN, type="project", name="Trip", parent_id=biz.id)
    pl = u.place(S, u.ensure_thing(S, "file", "r1").id, trip.id, by=ANN)
    u.nest_place(S, trip.id, home.id, by=ANN)
    assert u.effective(S, pl.id)["expense_type"] == ["personal"]


class TestStateSets:
    def test_a_types_default_set_reaches_down_the_tree(self, u: Unit) -> None:
        home = u.create_place(S, by=ANN, type="home", name="Home")
        room = u.create_place(S, by=ANN, type="room", name="Study", parent_id=home.id)
        assert u.state_set(S, room.id) == "storage"

    def test_a_picked_set_wins_over_the_type_default(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="Clear-out")
        u.set_attr(S, "place", p.id, "state_set", "sale", by=ANN)
        child = u.create_place(S, by=ANN, type="project", name="Furniture", parent_id=p.id)
        assert u.state_set(S, child.id) == "sale"
        lamp = u.ensure_thing(S, "object", "lamp")
        assert u.place(S, lamp.id, child.id, by=ANN).state == "for_sale"

    def test_any_pick_beats_any_type_default(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="P")
        u.set_attr(S, "place", p.id, "state_set", "storage", by=ANN)
        s = u.create_place(S, by=ANN, type="sale", name="Yard sale", parent_id=p.id)
        # the sale type's own default is only a default; the parent's pick is explicit
        assert u.state_set(S, s.id) == "storage"
        u.set_attr(S, "place", s.id, "state_set", "sale", by=ANN)
        assert u.state_set(S, s.id) == "sale"

    def test_unknown_set_names_are_refused(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="P")
        with pytest.raises(UnknownName):
            u.set_attr(S, "place", p.id, "state_set", "sales", by=ANN)


class TestChangingAStateSet:
    def test_is_refused_while_placements_hold_states_the_new_set_lacks(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="P")
        child = u.create_place(S, by=ANN, type="project", name="Child", parent_id=p.id)
        u.set_attr(S, "place", p.id, "state_set", "workflow", by=ANN)
        u.place(S, u.ensure_thing(S, "file", "r1").id, child.id, by=ANN)
        with pytest.raises(StatesWouldChange, match="1 placement"):
            u.set_attr(S, "place", p.id, "state_set", "sale", by=ANN)
        assert u.state_set(S, child.id) == "workflow"  # nothing written

    def test_confirmed_resets_states_and_logs_each(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="P")
        pl = u.place(S, u.ensure_thing(S, "file", "r1").id, p.id, by=ANN, state="filed")
        u.set_attr(S, "place", p.id, "state_set", "sale", by=ANN, confirm=True)
        assert u.get_placement(S, pl.id).state == "for_sale"
        last = u.history(S, "file", "r1")[-1]
        assert last.verb == "state_changed"
        assert last.context.detail == {"from": "filed", "to": "for_sale", "because": "state_set"}

    def test_ending_a_pick_follows_the_same_rule(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="P")
        u.set_attr(S, "place", p.id, "state_set", "sale", by=ANN)
        pl = u.place(S, u.ensure_thing(S, "file", "r1").id, p.id, by=ANN)
        with pytest.raises(StatesWouldChange):
            u.end_attr(S, "place", p.id, "state_set", by=ANN)  # back to workflow
        u.end_attr(S, "place", p.id, "state_set", by=ANN, confirm=True)
        assert u.get_placement(S, pl.id).state == "open"

    def test_needs_no_confirmation_when_every_state_survives(self, u: Unit) -> None:
        home = u.create_place(S, by=ANN, type="home", name="Home")
        u.place(S, u.ensure_thing(S, "object", "lamp").id, home.id, by=ANN)  # stored
        u.set_attr(S, "place", home.id, "state_set", "storage", by=ANN)

    def test_is_set_on_places_not_placements(self, u: Unit) -> None:
        p = u.create_place(S, by=ANN, type="project", name="P")
        pl = u.place(S, u.ensure_thing(S, "file", "r1").id, p.id, by=ANN)
        with pytest.raises(NotAllowedHere, match="places, not placements"):
            u.set_attr(S, "placement", pl.id, "state_set", "sale", by=ANN)
