"""Loading catalogs from YAML.

    load_catalog()                         the core catalog alone
    load_catalog("my_catalog.yaml")       core, then the host's catalog
    load_catalog(a, b, include_core=False) exactly these files, in this order

A path may be a YAML file or a directory that contains `catalog.yaml`. Every failure is a
CatalogError naming the file.
"""

from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from loci.catalog.catalog import Catalog
from loci.catalog.schema import CatalogFile
from loci.kernel.errors import CatalogError

CORE = "core"


def core_path() -> Path:
    return Path(str(files("loci.catalogs").joinpath("core.yaml")))


def read_file(path: str | Path) -> CatalogFile:
    p = Path(path)
    if p.is_dir():
        p = p / "catalog.yaml"
    try:
        raw: Any = yaml.safe_load(p.read_text(encoding="utf-8"))
    except OSError as e:
        raise CatalogError(f"{p}: cannot read: {e}") from e
    except yaml.YAMLError as e:
        raise CatalogError(f"{p}: not valid YAML: {e}") from e
    try:
        return CatalogFile.model_validate(raw)
    except ValidationError as e:
        raise CatalogError(f"{p}: {e}") from e


def load_catalog(*paths: str | Path, include_core: bool = True) -> Catalog:
    loaded = [read_file(p) for p in paths]
    if include_core and not any(f.catalog == CORE for f in loaded):
        loaded.insert(0, read_file(core_path()))
    return Catalog(loaded)


def dump_file(f: CatalogFile) -> str:
    """Write a catalog file back as YAML. Defaults are left out, so a file loaded
    and dumped reads the same as the one written by hand."""
    data = f.model_dump(mode="json", exclude_defaults=True)
    data.setdefault("version", f.version)
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
