from pathlib import Path

import pytest

from loci.catalog import Catalog, load_catalog

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


@pytest.fixture
def core() -> Catalog:
    return load_catalog()


@pytest.fixture
def home() -> Catalog:
    return load_catalog(EXAMPLES / "home")


@pytest.fixture
def casework() -> Catalog:
    return load_catalog(EXAMPLES / "casework")
