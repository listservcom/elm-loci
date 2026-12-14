"""The usage log: what the engine writes, what the host logs, and frozen context."""

import pytest

from loci.engine import Unit
from loci.kernel import InvalidValue, NotAllowedHere, UnknownName

from .conftest import ANN, ASSISTANT, S


def test_every_layout_change_logs_its_verb(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    b = u.create_place(S, by=ANN, type="project", name="B")
    r = u.ensure_thing(S, "file", "r1")
    pl = u.place(S, r.id, a.id, by=ANN)
    pl = u.set_state(S, pl.id, "filed", by=ANN)
    pl = u.move(S, pl.id, b.id, by=ANN)
    u.remove(S, pl.id, by=ANN)
    log = u.history(S, "file", "r1")
    assert [x.verb for x in log] == ["placed", "state_changed", "moved", "removed"]
    assert log[1].context.detail == {"from": "open", "to": "filed"}
    assert log[2].context.detail["from"] == a.id
    assert log[3].context.places[0].name == "B"  # the context it left


def test_unchanged_state_logs_nothing(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    pl = u.place(S, u.ensure_thing(S, "file", "r1").id, a.id, by=ANN)
    u.set_state(S, pl.id, "open", by=ANN)
    assert len(u.history(S, "file", "r1")) == 1


def test_snapshots_never_change_afterwards(u: Unit) -> None:
    p = u.create_place(S, by=ANN, type="project", name="Taxes")
    u.set_attr(S, "place", p.id, "expense_type", "business", by=ANN)
    u.place(S, u.ensure_thing(S, "file", "r1").id, p.id, by=ANN)
    u.update_place(S, p.id, by=ANN, name="Old taxes")
    u.set_attr(S, "place", p.id, "expense_type", "personal", by=ANN)
    snap = u.history(S, "file", "r1")[0].context.places[0]
    assert snap.name == "Taxes"
    assert snap.path == ["Taxes"]
    assert snap.attrs == {"expense_type": ["business"]}
    assert snap.state == "open"


def test_a_snapshot_holds_every_current_placement_focus_first(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    b = u.create_place(S, by=ANN, type="project", name="B")
    r = u.ensure_thing(S, "file", "r1")
    u.place(S, r.id, a.id, by=ANN)
    u.place(S, r.id, b.id, by=ANN)
    used = u.log_use(S, "opened", by=ANN, thing_id=r.id, focus_place_id=b.id)
    assert [snap.name for snap in used.context.places] == ["B", "A"]
    assert used.place_id == b.id


def test_moving_a_place_logs_carried_for_everything_inside(u: Unit) -> None:
    a = u.create_place(S, by=ANN, type="project", name="A")
    inner = u.create_place(S, by=ANN, type="project", name="Inner", parent_id=a.id)
    b = u.create_place(S, by=ANN, type="project", name="B")
    u.place(S, u.ensure_thing(S, "file", "r1").id, inner.id, by=ANN)
    u.nest_place(S, a.id, b.id, by=ANN, cause_ref="event_7")
    last = u.history(S, "file", "r1")[-1]
    assert last.verb == "carried"  # recorded, but the user did nothing to the thing
    assert u.catalog.weight("carried") == 0
    assert last.context.places[0].path == ["B", "A", "Inner"]
    assert last.cause_ref == "event_7"


def test_hosts_log_uses_by_thing_or_by_ref(u: Unit) -> None:
    r = u.ensure_thing(S, "file", "r1")
    u.log_use(S, "opened", by=ANN, thing_id=r.id)
    # a resource with no thing in this scope can still be used, e.g. from a search
    u.log_use(S, "proposed", by=ASSISTANT, ref=("file", "r2"), detail={"offer": "file it"})
    assert u.history(S, "file", "r2")[0].thing_id is None
    with pytest.raises(InvalidValue):
        u.log_use(S, "opened", by=ANN)


@pytest.mark.parametrize(("verb", "error"), [("placed", NotAllowedHere), ("opend", UnknownName)])
def test_log_use_refusals(u: Unit, verb: str, error: type) -> None:
    with pytest.raises(error):
        u.log_use(S, verb, by=ANN, ref=("file", "r1"))


def test_unregistered_ref_kinds_are_refused(u: Unit) -> None:
    with pytest.raises(UnknownName, match="ref kind"):
        u.log_use(S, "opened", by=ANN, ref=("fiel", "r1"))
