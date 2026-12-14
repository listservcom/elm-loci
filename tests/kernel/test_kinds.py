import pytest

from loci.kernel import RULES, PlaceKind, attr_passes


def test_every_kind_has_rules() -> None:
    assert set(RULES) == set(PlaceKind)


@pytest.mark.parametrize("depth", [0, 1, 5])
@pytest.mark.parametrize("inherit", [True, False])
def test_collection_passes_nothing_even_to_its_own_members(depth: int, inherit: bool) -> None:
    assert not attr_passes(PlaceKind.COLLECTION, depth=depth, inherit=inherit)


@pytest.mark.parametrize("depth", [0, 1, 5])
@pytest.mark.parametrize("inherit", [True, False])
def test_context_passes_everything(depth: int, inherit: bool) -> None:
    assert attr_passes(PlaceKind.CONTEXT, depth=depth, inherit=inherit)


def test_location_passes_only_marked_attributes_below_itself() -> None:
    assert attr_passes(PlaceKind.LOCATION, depth=0, inherit=False)  # its own placements
    assert attr_passes(PlaceKind.LOCATION, depth=1, inherit=True)
    assert not attr_passes(PlaceKind.LOCATION, depth=1, inherit=False)


def test_only_locations_hold_a_thing_once() -> None:
    assert not RULES[PlaceKind.LOCATION].many_per_thing
    assert RULES[PlaceKind.CONTEXT].many_per_thing
    assert RULES[PlaceKind.COLLECTION].many_per_thing


def test_collections_have_no_states() -> None:
    assert not RULES[PlaceKind.COLLECTION].has_states
