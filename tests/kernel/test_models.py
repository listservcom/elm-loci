from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from loci.kernel import Actor, ActorType, Attr, Place, PlaceKind, Placement, Thing, Usage

NOW = datetime(2026, 12, 14, tzinfo=UTC)
USER = Actor(type=ActorType.USER, id="u1")


def test_records_are_immutable() -> None:
    t = Thing(id="t1", scope="s", ref_kind="file", ref_id="f1", created_at=NOW)
    with pytest.raises(ValidationError):
        t.ref_id = "f2"  # type: ignore[misc]
    assert t.model_copy(update={"ref_id": "f2"}).ref_id == "f2"


def test_records_refuse_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        Thing(id="t1", scope="s", ref_kind="file", ref_id="f1", created_at=NOW, title="x")  # type: ignore[call-arg]


def test_thing_stores_no_facts_about_its_resource() -> None:
    assert set(Thing.model_fields) == {"id", "scope", "ref_kind", "ref_id", "created_at"}


def test_every_stored_record_has_a_scope() -> None:
    for model in (Thing, Place, Placement, Attr, Usage):
        assert "scope" in model.model_fields, model.__name__


def test_place_kind_is_an_enum_and_type_is_open() -> None:
    p = Place(
        id="p1",
        scope="s",
        kind="context",
        type="anything_the_catalog_names",
        name="P",
        created_at=NOW,
        created_by=USER,
    )
    assert p.kind is PlaceKind.CONTEXT
    with pytest.raises(ValidationError):
        Place(
            id="p2", scope="s", kind="folder", type="x", name="P", created_at=NOW, created_by=USER
        )


def test_position_is_an_opaque_hint() -> None:
    pl = Placement(
        id="pl1",
        scope="s",
        thing_id="t1",
        place_id="p1",
        placed_at=NOW,
        placed_by=USER,
        position={"x": 0.25, "y": 0.5, "slot": 3, "stack": "a"},
    )
    assert pl.position["slot"] == 3
    assert pl.ended_at is None


def test_usage_hints_are_optional_and_context_defaults_empty() -> None:
    u = Usage(id="u1", scope="s", ref_kind="file", ref_id="f1", verb="opened", by=USER, at=NOW)
    assert u.thing_id is None and u.cause_ref is None
    assert u.context.places == []
