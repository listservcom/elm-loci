"""Write checks: strict on new writes, tolerant on reading old rows."""

from datetime import date
from pathlib import Path
from textwrap import dedent

import pytest

from loci.catalog import Catalog, load_catalog
from loci.kernel import InvalidValue, NotAllowedHere, PlaceKind, UnknownName


def test_unknown_names_are_refused_with_close_matches(home: Catalog) -> None:
    with pytest.raises(UnknownName) as e:
        home.attr("expence_type")
    assert e.value.close == ("expense_type",)
    assert e.value.code == "unknown_name"
    with pytest.raises(UnknownName, match="shelf"):
        home.place_type("shelve")


@pytest.mark.parametrize(
    ("key", "given", "stored"),
    [
        ("tax_year", 2026, "2026"),
        ("tax_year", "2026", "2026"),
        ("climate_controlled", True, "true"),
        ("climate_controlled", "false", "false"),
        ("expense_type", "business", "business"),
        ("shelf_label", "Top", "Top"),
    ],
)
def test_values_are_stored_as_canonical_text(
    home: Catalog, key: str, given: object, stored: str
) -> None:
    _, text = home.check_attr(key, given)  # type: ignore[arg-type]
    assert text == stored


def test_values_read_back_as_python(home: Catalog, casework: Catalog) -> None:
    assert home.read_value("tax_year", "2026") == 2026
    assert home.read_value("climate_controlled", "true") is True
    assert casework.read_value("deadline", "2027-01-31") == date(2027, 1, 31)
    assert home.read_value("no_longer_defined", "x") == "x"


@pytest.mark.parametrize(
    ("key", "value", "error"),
    [
        ("tax_year", "twenty", InvalidValue),
        ("tax_year", True, InvalidValue),
        ("climate_controlled", "yes", InvalidValue),
        ("expense_type", "busines", UnknownName),
        ("shelf_label", "  ", InvalidValue),
        ("state_set", "nope", UnknownName),
    ],
)
def test_bad_values_are_refused(home: Catalog, key: str, value: object, error: type) -> None:
    with pytest.raises(error):
        home.check_attr(key, value)  # type: ignore[arg-type]


def test_attributes_are_limited_to_their_kinds(home: Catalog) -> None:
    home.check_attr("expense_type", "business", kind=PlaceKind.CONTEXT)
    with pytest.raises(NotAllowedHere, match="context"):
        home.check_attr("expense_type", "business", kind=PlaceKind.LOCATION)
    with pytest.raises(NotAllowedHere):
        home.check_attr("state_set", "sale", kind=PlaceKind.COLLECTION)


def test_place_checks(home: Catalog) -> None:
    home.check_place("home", parent_type=None, layout=None)
    home.check_place("shelf", parent_type="room", layout="shelf")
    with pytest.raises(NotAllowedHere, match="top level"):
        home.check_place("room", parent_type=None, layout=None)
    with pytest.raises(NotAllowedHere, match="accepts children"):
        home.check_place("room", parent_type="box", layout=None)
    with pytest.raises(UnknownName, match="layout"):
        home.check_place("shelf", parent_type="room", layout="desk")
    # a type with no children list accepts any type of its kind
    home.check_place("location", parent_type="location", layout="anything")


def test_states_come_from_the_set(home: Catalog) -> None:
    assert home.resolve_state("sale", None) == "for_sale"  # initial state
    assert home.resolve_state("sale", "sold") == "sold"
    assert home.resolve_state(None, None) is None
    with pytest.raises(UnknownName, match="sold") as e:
        home.resolve_state("sale", "sould")
    assert e.value.close == ("sold",)
    with pytest.raises(NotAllowedHere, match="no states"):
        home.resolve_state(None, "open")


def test_deprecated_names_read_but_refuse_new_writes(tmp_path: Path) -> None:
    p = tmp_path / "mine.yaml"
    p.write_text(
        dedent("""
        catalog: mine
        version: 1
        types:
          old_tray: {kind: location, deprecated: true}
          tray: {kind: location}
        attrs:
          old_key: {type: text, deprecated: true}
    """)
    )
    c = load_catalog(p)
    with pytest.raises(UnknownName, match="deprecated"):
        c.place_type("old_tray")
    with pytest.raises(UnknownName, match="deprecated"):
        c.check_attr("old_key", "x")
    assert c.place_type_for_read("old_tray", PlaceKind.LOCATION).deprecated
    # close matches never suggest a deprecated name
    with pytest.raises(UnknownName) as e:
        c.place_type("old_tra")
    assert "old_tray" not in e.value.close


def test_a_type_that_is_gone_reads_as_its_kinds_fallback(core: Catalog) -> None:
    t = core.place_type_for_read("type_from_an_older_catalog", PlaceKind.LOCATION)
    assert t is core.types["location"]
