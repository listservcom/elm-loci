"""Decision 48: a refused command writes nothing.

One scene, then every refusal the engine can raise, each checked against a full copy
of the store's tables taken just before. If any command ever writes before it
checks, this fails.
"""

from collections.abc import Callable
from typing import Any

import pytest

from loci.engine import Unit
from loci.kernel import Refusal
from loci.stores import MemoryUnit

from .conftest import ANN, S

Ids = dict[str, str]


@pytest.fixture
def scene(u: Unit) -> Ids:
    home = u.create_place(S, by=ANN, type="home", name="Home")
    study = u.create_place(S, by=ANN, type="room", name="Study", parent_id=home.id)
    attic = u.create_place(S, by=ANN, type="room", name="Attic", parent_id=home.id)
    crate = u.ensure_thing(S, "object", "crate")
    box = u.create_place(S, by=ANN, type="box", name="Crate", parent_id=study.id, thing_id=crate.id)
    trip = u.create_place(S, by=ANN, type="project", name="Trip")
    sub = u.create_place(S, by=ANN, type="project", name="Leg 1", parent_id=trip.id)
    closed = u.create_place(S, by=ANN, type="project", name="2025")
    u.close_place(S, closed.id, by=ANN)
    lamp = u.ensure_thing(S, "object", "lamp")
    receipt = u.ensure_thing(S, "file", "r1")
    lamp_pl = u.place(S, lamp.id, study.id, by=ANN)
    trip_pl = u.place(S, receipt.id, sub.id, by=ANN, state="under_review")
    u.set_attr(S, "place", trip.id, "state_set", "workflow", by=ANN)
    sale = u.create_place(S, by=ANN, type="project", name="Clear-out")
    u.set_attr(S, "place", sale.id, "state_set", "sale", by=ANN)
    u.place(S, receipt.id, sale.id, by=ANN)  # for_sale; ending the pick would strand it
    return {
        "home": home.id,
        "study": study.id,
        "attic": attic.id,
        "box": box.id,
        "trip": trip.id,
        "sub": sub.id,
        "sale": sale.id,
        "closed": closed.id,
        "crate": crate.id,
        "lamp": lamp.id,
        "receipt": receipt.id,
        "lamp_pl": lamp_pl.id,
        "trip_pl": trip_pl.id,
    }


REFUSALS: dict[str, Callable[[Unit, Ids], Any]] = {
    "missing resource": lambda u, i: u.ensure_thing(S, "file", "nope"),
    "unavailable resource": lambda u, i: u.ensure_thing("household", "file", "r3"),
    "unknown ref kind": lambda u, i: u.ensure_thing(S, "fiel", "r1"),
    "unknown type": lambda u, i: u.create_place(S, by=ANN, type="shelve", name="X"),
    "kind mismatch": lambda u, i: u.create_place(
        S, by=ANN, type="project", name="X", parent_id=i["home"]
    ),
    "child type": lambda u, i: u.create_place(S, by=ANN, type="box", name="X", parent_id=i["home"]),
    "not top level": lambda u, i: u.create_place(S, by=ANN, type="room", name="X"),
    "closed parent": lambda u, i: u.create_place(
        S, by=ANN, type="project", name="X", parent_id=i["closed"]
    ),
    "bad layout": lambda u, i: u.create_place(S, by=ANN, type="project", name="X", layout="no"),
    "empty name": lambda u, i: u.create_place(S, by=ANN, type="project", name=" "),
    "thing already a place": lambda u, i: u.create_place(
        S, by=ANN, type="box", name="X", parent_id=i["attic"], thing_id=i["crate"]
    ),
    "rename empty": lambda u, i: u.update_place(S, i["trip"], by=ANN, name=""),
    "nest cycle": lambda u, i: u.nest_place(S, i["trip"], i["sub"], by=ANN),
    "nest kind": lambda u, i: u.nest_place(S, i["sub"], i["home"], by=ANN),
    "nest into closed": lambda u, i: u.nest_place(S, i["sub"], i["closed"], by=ANN),
    "nest type": lambda u, i: u.nest_place(S, i["study"], None, by=ANN),
    "delete not empty": lambda u, i: u.delete_place(S, i["home"], by=ANN),
    "place closed": lambda u, i: u.place(S, i["receipt"], i["closed"], by=ANN),
    "place into itself": lambda u, i: u.place(S, i["crate"], i["box"], by=ANN),
    "bad state": lambda u, i: u.place(S, i["receipt"], i["trip"], by=ANN, state="sold"),
    "already placed": lambda u, i: u.place(S, i["receipt"], i["sub"], by=ANN),
    "second location": lambda u, i: u.place(S, i["lamp"], i["attic"], by=ANN),
    "move across kinds": lambda u, i: u.move(S, i["lamp_pl"], i["trip"], by=ANN),
    "move into closed": lambda u, i: u.move(S, i["trip_pl"], i["closed"], by=ANN),
    "set bad state": lambda u, i: u.set_state(S, i["trip_pl"], "sold", by=ANN),
    "unknown attr": lambda u, i: u.set_attr(S, "place", i["trip"], "nope", "x", by=ANN),
    "attr wrong kind": lambda u, i: u.set_attr(S, "place", i["home"], "tax_year", 2026, by=ANN),
    "attr bad value": lambda u, i: u.set_attr(S, "place", i["trip"], "tax_year", "x", by=ANN),
    "state set change": lambda u, i: u.set_attr(S, "place", i["trip"], "state_set", "sale", by=ANN),
    "state set end": lambda u, i: u.end_attr(S, "place", i["sale"], "state_set", by=ANN),
    "state set on placement": lambda u, i: u.set_attr(
        S, "placement", i["trip_pl"], "state_set", "sale", by=ANN
    ),
    "log engine verb": lambda u, i: u.log_use(S, "placed", by=ANN, thing_id=i["lamp"]),
    "log unknown verb": lambda u, i: u.log_use(S, "opend", by=ANN, thing_id=i["lamp"]),
    "log unknown focus": lambda u, i: u.log_use(
        S, "opened", by=ANN, thing_id=i["lamp"], focus_place_id="nope"
    ),
    "other scope": lambda u, i: u.place("bob", i["lamp"], i["attic"], by=ANN),
}


def _tables(u: Unit) -> tuple[object, ...]:
    su = u._su
    assert isinstance(su, MemoryUnit)
    t = su._t
    return (dict(t.things), dict(t.places), dict(t.placements), dict(t.attrs), list(t.usage))


@pytest.mark.parametrize("name", list(REFUSALS))
def test_a_refusal_writes_nothing(u: Unit, scene: Ids, name: str) -> None:
    before = _tables(u)
    with pytest.raises(Refusal):
        REFUSALS[name](u, scene)
    assert _tables(u) == before
