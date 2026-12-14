# Writing a catalog

A catalog is one YAML file. It names the place types, state sets, attribute keys and verbs a host uses. The core catalog (`src/loci/catalogs/core.yaml`) is always loaded first; a host's catalog adds to it.

```python
from loci.catalog import load_catalog

catalog = load_catalog("my_catalog.yaml")  # core, then yours
```

A path may also be a directory containing `catalog.yaml`. Any problem raises `CatalogError` naming the file and the entry; a host should refuse to start.

Two worked examples live in [`examples/`](../examples): `home` (papers and possessions) and `casework` (a legal practice). They are illustrations, not part of loci.

## The file

```yaml
catalog: my_catalog      # required; lower_snake_case
version: 1               # required; bump when you change the file
description: ...
requires: [core]         # catalogs that must load before this one

types: {}
state_sets: {}
attrs: {}
verbs: {}
```

Every entry also accepts `description` and `deprecated: true`. A deprecated entry still reads in old rows but is refused for new writes.

## types

```yaml
types:
  shelf:
    kind: location          # required: collection, context or location
    label: Shelf            # display name
    top_level: false        # may it have no parent? default true
    children: [box]         # types allowed directly inside. Omit: any of the same kind. []: none
    state_set: storage      # default state set for its placements
    layouts: [shelf, list]  # hints a host may draw it with. Omit: any
    layout: shelf           # default hint
```

Checks: children must exist and share the parent's kind; the state set must exist; a collection cannot have a state set; `layout` must be in `layouts`.

The core defines `collection`, `context` and `location`. They are the fallback types when a row's type is gone, so they always exist.

## state_sets

```yaml
state_sets:
  sale:
    states: [for_sale, sold, withdrawn]
    initial: for_sale       # optional; a placement given no state starts here
```

A place uses the nearest `state_set` attribute up the tree; only if there is none, the nearest type default up the tree. An explicit pick always beats a default.

## attrs

```yaml
attrs:
  expense_type:
    type: choice            # text, int, bool, date, choice
    choices: [business, personal]   # required for choice, and only for choice
    multi: false            # may one subject carry several values?
    inherit: true           # default for new rows; read only on location places
    kinds: [context]        # where it may be set. Omit: anywhere
    types: [project]        # further limit to these types. Omit: any
```

Values are stored as canonical text: `2026`, `true`, `2027-01-31`. The type `state_set` is reserved for the core's `state_set` key.

## verbs

```yaml
verbs:
  printed:
    weight: 1.0             # what one use by the user is worth; 0 = counted only
```

The core defines the verbs the engine writes (`placed`, `removed`, `moved`, `state_changed`, `carried`) and common ones (`opened`, `focused`, `edited`, `proposed`, `accepted`, `dismissed`).

## Changing a catalog

- Add names freely.
- To retire a name, set `deprecated: true`. Do not delete or rename it: stored rows refer to it by name.
- A host catalog cannot redefine a name from another catalog. Loading fails if it tries.
