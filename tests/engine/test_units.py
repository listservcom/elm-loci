"""Units of work, closed scopes and binding answers."""

import pytest

from loci.engine import Engine
from loci.kernel import Actor, ActorType, NotFound, ResourceUnavailable, UnknownName
from loci.stores import ConflictError

from .conftest import ANN, S

CARL = Actor(type=ActorType.USER, id="carl")


def test_a_unit_commits_when_its_block_ends(engine: Engine) -> None:
    with engine.unit() as u:
        p = u.create_place(S, by=ANN, type="project", name="P")
    with engine.unit() as u:
        assert u.get_place(S, p.id).name == "P"


def test_a_unit_rolls_back_everything_if_anything_raises(engine: Engine) -> None:
    with pytest.raises(RuntimeError), engine.unit() as u:
        u.create_place(S, by=ANN, type="project", name="P")
        raise RuntimeError("host failed later in the same unit")
    with engine.unit() as u:
        assert u.top_places(S) == []


def test_a_refusal_writes_nothing_and_the_unit_can_carry_on(engine: Engine) -> None:
    with engine.unit() as u:
        p = u.create_place(S, by=ANN, type="project", name="P")
        with pytest.raises(UnknownName):
            u.create_place(S, by=ANN, type="nope", name="X", parent_id=p.id)
        u.create_place(S, by=ANN, type="project", name="Q")
    with engine.unit() as u:
        assert [x.name for x in u.top_places(S)] == ["P", "Q"]


def test_overlapping_units_do_not_lose_writes(engine: Engine) -> None:
    first = engine.unit()
    u1 = first.__enter__()
    with engine.unit() as u2:
        u2.create_place(S, by=ANN, type="project", name="From u2")
    u1.create_place(S, by=ANN, type="project", name="From u1")
    with pytest.raises(ConflictError):
        first.__exit__(None, None, None)


def test_one_unit_can_change_two_scopes_together(engine: Engine) -> None:
    """A loan: the lender's and the borrower's arrangements change as one."""
    carl, ann = "carl", "ann"
    with engine.unit() as u:
        garage = u.create_place(carl, by=CARL, type="home", name="Carl's home")
        hall = u.create_place(ann, by=ANN, type="home", name="Ann's home")
        lent = u.place(carl, u.ensure_thing(carl, "object", "lamp").id, garage.id, by=CARL)
    with engine.unit() as u:
        u.set_state(carl, lent.id, "lent", by=CARL, cause_ref="loan_1")
        borrowed = u.place(
            ann,
            u.ensure_thing(ann, "object", "lamp").id,
            hall.id,
            by=ANN,
            state="in_use",
            cause_ref="loan_1",
        )
    with engine.unit() as u:
        assert u.get_placement(carl, lent.id).state == "lent"
        assert u.get_placement(ann, borrowed.id).state == "in_use"
        # the same resource, named the same way from both scopes
        assert {x.cause_ref for x in u.history(carl, "object", "lamp")} >= {"loan_1"}
        assert u.history(ann, "object", "lamp")[0].cause_ref == "loan_1"


def test_scopes_are_closed(engine: Engine) -> None:
    with engine.unit() as u:
        mine = u.create_place("ann", by=ANN, type="project", name="Mine")
        theirs = u.ensure_thing("bob", "file", "r1")
        with pytest.raises(NotFound):
            u.place("ann", theirs.id, mine.id, by=ANN)
        with pytest.raises(NotFound):
            u.create_place("bob", by=ANN, type="project", name="X", parent_id=mine.id)
        with pytest.raises(NotFound):
            u.get_place("bob", mine.id)


def test_one_thing_per_resource_per_scope(engine: Engine) -> None:
    with engine.unit() as u:
        a = u.ensure_thing("ann", "file", "r1")
        assert u.ensure_thing("ann", "file", "r1") == a
        b = u.ensure_thing("household", "file", "r1")
        assert b.id != a.id and (b.ref_kind, b.ref_id) == (a.ref_kind, a.ref_id)


def test_bindings_answer_missing_or_unavailable(engine: Engine, files) -> None:  # type: ignore[no-untyped-def]
    with engine.unit() as u:
        with pytest.raises(NotFound):
            u.ensure_thing(S, "file", "no_such_file")
        with pytest.raises(ResourceUnavailable):
            u.ensure_thing("household", "file", "r3")  # hidden from the household
        lease = u.ensure_thing(S, "file", "r3")
        assert u.describe(S, lease.id).title == "Lease"
        files.titles.pop("r3")  # the host deletes the file
        assert u.describe(S, lease.id).status == "missing"
        files.titles["r3"] = "Lease"
        files.hidden[S] = {"r3"}  # access withdrawn
        view = u.describe(S, lease.id)
        assert view.status == "unavailable" and view.title is None
