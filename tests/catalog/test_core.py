"""The core catalog: neutral, complete, and the base every host builds on."""

from loci.catalog import Catalog, ValueType
from loci.kernel import KERNEL_VERBS, STATE_SET_KEY, PlaceKind


def test_core_has_one_neutral_type_per_kind(core: Catalog) -> None:
    assert {n: t.kind for n, t in core.types.items()} == {k.value: k for k in PlaceKind}


def test_core_defines_no_states(core: Catalog) -> None:
    assert core.state_sets == {}
    assert all(t.state_set is None for t in core.types.values())


def test_core_defines_the_reserved_attribute(core: Catalog) -> None:
    a = core.attrs[STATE_SET_KEY]
    assert a.type is ValueType.STATE_SET
    assert a.kinds is not None and PlaceKind.COLLECTION not in a.kinds


def test_core_defines_every_verb_the_engine_writes(core: Catalog) -> None:
    assert core.verbs.keys() >= KERNEL_VERBS


def test_offers_are_counted_not_used(core: Catalog) -> None:
    assert core.weight("proposed") == 0
    assert core.weight("dismissed") == 0
    assert core.weight("edited") > core.weight("opened") > 0
