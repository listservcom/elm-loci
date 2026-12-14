"""Merging catalog files, and the checks that span them."""

from pathlib import Path
from textwrap import dedent

import pytest
import yaml

from loci.catalog import CatalogFile, core_path, dump_file, load_catalog, read_file
from loci.kernel import CatalogError


def write(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / f"{name}.yaml"
    p.write_text(dedent(body))
    return p


def test_a_host_catalog_adds_to_core(tmp_path: Path) -> None:
    p = write(
        tmp_path,
        "mine",
        """
        catalog: mine
        version: 1
        requires: [core]
        types:
          tray: {kind: location}
    """,
    )
    c = load_catalog(p)
    assert {"tray", "location", "context"} <= c.types.keys()
    assert c.origin[("types", "tray")].catalog == "mine"
    assert c.origin[("types", "location")].catalog == "core"


def test_redefining_a_name_is_refused(tmp_path: Path) -> None:
    p = write(
        tmp_path,
        "mine",
        """
        catalog: mine
        version: 1
        verbs:
          opened: {weight: 9}
    """,
    )
    with pytest.raises(CatalogError, match="defined in both 'core' and 'mine'"):
        load_catalog(p)


def test_requires_must_be_loaded_first(tmp_path: Path) -> None:
    a = write(tmp_path, "a", "catalog: a\nversion: 1\nrequires: [b]\n")
    b = write(tmp_path, "b", "catalog: b\nversion: 1\n")
    with pytest.raises(CatalogError, match="requires"):
        load_catalog(a, b)
    load_catalog(b, a)


def test_core_is_required_without_include_core(tmp_path: Path) -> None:
    p = write(tmp_path, "mine", "catalog: mine\nversion: 1\n")
    with pytest.raises(CatalogError) as e:
        load_catalog(p, include_core=False)
    msg = str(e.value)
    assert "types.collection must exist" in msg
    assert "attrs.state_set must exist" in msg
    assert "verbs the engine writes are missing" in msg


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ("types:\n  t: {kind: context, state_set: nope}", "unknown state set 'nope'"),
        (
            "state_sets:\n  s: {states: [a]}\ntypes:\n  t: {kind: collection, state_set: s}",
            "a collection has no states",
        ),
        ("types:\n  t: {kind: context, children: [location]}", "must share their parent's kind"),
        ("types:\n  t: {kind: context, children: [ghost]}", "unknown child type 'ghost'"),
        ("attrs:\n  a: {type: text, kinds: [location], types: [context]}", "exclude"),
        ("attrs:\n  a: {type: state_set}", "reserved"),
    ],
)
def test_cross_file_checks(tmp_path: Path, body: str, error: str) -> None:
    p = write(tmp_path, "mine", "catalog: mine\nversion: 1\n" + body + "\n")
    with pytest.raises(CatalogError, match=error):
        load_catalog(p)


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ("types:\n  Bad-Name: {kind: context}", "pattern"),
        ("types:\n  t: {kind: folder}", "kind"),
        ("state_sets:\n  s: {states: [a, a]}", "repeat"),
        ("state_sets:\n  s: {states: [a], initial: b}", "initial"),
        ("attrs:\n  a: {type: choice}", "choices"),
        ("attrs:\n  a: {type: int, choices: [x]}", "only for type choice"),
        ("types:\n  t: {kind: context, layouts: [a], layout: b}", "layout"),
        ("verbs:\n  v: {weight: -1}", r"greater than or equal"),
        ("surprise: 1", "Extra inputs"),
    ],
)
def test_single_file_checks(tmp_path: Path, body: str, error: str) -> None:
    p = write(tmp_path, "mine", "catalog: mine\nversion: 1\n" + body + "\n")
    with pytest.raises(CatalogError, match=error):
        load_catalog(p)


def test_bad_yaml_names_the_file(tmp_path: Path) -> None:
    p = write(tmp_path, "mine", "catalog: [unclosed\n")
    with pytest.raises(CatalogError, match=r"mine\.yaml"):
        load_catalog(p)


@pytest.mark.parametrize("name", ["core", "home", "casework"])
def test_files_round_trip(name: str) -> None:
    """Load, dump, load again: nothing is lost or invented."""
    examples = Path(__file__).resolve().parents[2] / "examples"
    f = read_file(core_path() if name == "core" else examples / name)
    assert CatalogFile.model_validate(yaml.safe_load(dump_file(f))) == f
