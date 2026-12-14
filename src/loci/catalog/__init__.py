"""The catalog: the open vocabulary, as data.

Place types, state sets, attribute keys and verbs. The core catalog ships with loci
and holds only neutral names; a host adds its own catalog on top.
"""

from loci.catalog.catalog import AttrInput, Catalog, Origin
from loci.catalog.loader import core_path, dump_file, load_catalog, read_file
from loci.catalog.schema import (
    AttrDef,
    CatalogFile,
    PlaceTypeDef,
    StateSetDef,
    ValueType,
    VerbDef,
)

__all__ = [
    "AttrDef",
    "AttrInput",
    "Catalog",
    "CatalogFile",
    "Origin",
    "PlaceTypeDef",
    "StateSetDef",
    "ValueType",
    "VerbDef",
    "core_path",
    "dump_file",
    "load_catalog",
    "read_file",
]
