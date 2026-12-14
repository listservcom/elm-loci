"""The two example domains load over the same core, unchanged. If the kernel had
absorbed either domain's vocabulary, one of these would need code to change."""

from loci.catalog import Catalog
from loci.kernel import PlaceKind


def test_both_domains_load_over_core(home: Catalog, casework: Catalog) -> None:
    for c in (home, casework):
        assert [f.catalog for f in c.files] == ["core", c.files[-1].catalog]
        assert {t.kind for t in c.types.values()} == set(PlaceKind)


def test_domains_share_only_the_core(home: Catalog, casework: Catalog, core: Catalog) -> None:
    shared = home.types.keys() & casework.types.keys()
    assert shared == core.types.keys()
    assert not home.state_sets.keys() & casework.state_sets.keys()
