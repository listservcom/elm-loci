"""The shape of a catalog file.

A catalog is the open vocabulary: which types of place exist, which attributes and
states they may carry, and which verbs the usage log records. It is data, so a host
can grow it without a migration or a code change.

One catalog is one YAML file:

    catalog: my_catalog        # its name; other catalogs may require it
    version: 1
    requires: [core]           # catalogs that must be loaded first
    types: {...}               # place types
    state_sets: {...}
    attrs: {...}               # attribute keys
    verbs: {...}

These models check one file on its own. Checks that span files (a type naming a
state set from another catalog, every kind having a fallback type) run when the
files are merged; see catalog.py.

Names are lower_snake_case everywhere, so they travel safely through URLs, SQL and
code. Entries are never renamed or removed once used: deprecate them instead.
"""

from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from loci.kernel.kinds import PlaceKind

Name = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]


class Entry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    description: str = ""
    # Still valid for reading existing rows; refused for new writes.
    deprecated: bool = False


class PlaceTypeDef(Entry):
    """A sort of place, named the way the people using it would name it.

    `kind` decides the mechanics. The rest constrains where the type may appear and
    what its placements may carry.
    """

    kind: PlaceKind
    label: str = ""  # display name; defaults to the type name
    # May a place of this type sit at the top level, with no parent?
    top_level: bool = True
    # Types allowed as direct children. None: any type of the same kind. []: none.
    children: list[Name] | None = None
    # The state set its placements use unless the place or an ancestor picks another
    # with the `state_set` attribute. None: no states unless picked.
    state_set: Name | None = None
    # Presentation hints a host may use to draw it. None: any. The kernel never
    # reads these; it only checks a place's layout is one of them.
    layouts: list[Name] | None = None
    layout: Name | None = None  # the default hint for new places of this type

    @model_validator(mode="after")
    def _layout_is_listed(self) -> Self:
        if self.layout is not None and self.layouts is not None and self.layout not in self.layouts:
            raise ValueError(f"layout {self.layout!r} is not one of layouts {self.layouts}")
        return self


class StateSetDef(Entry):
    """A named list of states a placement may be in, chosen by a place's purpose."""

    states: list[Name] = Field(min_length=1)
    # What a placement starts as when no state is given. Written on the placement only.
    initial: Name | None = None

    @model_validator(mode="after")
    def _states_ok(self) -> Self:
        if len(set(self.states)) != len(self.states):
            raise ValueError(f"states repeat: {self.states}")
        if self.initial is not None and self.initial not in self.states:
            raise ValueError(f"initial {self.initial!r} is not one of {self.states}")
        return self


class ValueType(StrEnum):
    TEXT = "text"
    INT = "int"
    BOOL = "bool"
    DATE = "date"  # ISO 8601 calendar date
    CHOICE = "choice"  # one of `choices`
    STATE_SET = "state_set"  # the name of a state set in the catalog


class AttrDef(Entry):
    """An attribute key: what its values are and where it may be set."""

    type: ValueType
    choices: list[Name] | None = None  # required for, and only for, type: choice
    multi: bool = False  # may a subject carry several values at once?
    # Default for new rows. Only location places look at it (see kinds.Passes).
    inherit: bool = True
    # Where it may be set. None: anywhere. Both lists apply when both are given.
    kinds: list[PlaceKind] | None = None
    types: list[Name] | None = None

    @model_validator(mode="after")
    def _choices_match_type(self) -> Self:
        if self.type is ValueType.CHOICE:
            if not self.choices:
                raise ValueError("type choice needs a non-empty choices list")
            if len(set(self.choices)) != len(self.choices):
                raise ValueError(f"choices repeat: {self.choices}")
        elif self.choices is not None:
            raise ValueError(f"choices are only for type choice, not {self.type.value}")
        return self


class VerbDef(Entry):
    """Something done with a resource that the usage log records."""

    # What one use by the user is worth when computing importance. 0: counted, but
    # not use (an offer made, an offer declined).
    weight: float = Field(default=0.0, ge=0)


class CatalogFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    catalog: Name
    version: int = Field(ge=1)
    description: str = ""
    requires: list[Name] = Field(default_factory=list)
    types: dict[Name, PlaceTypeDef] = Field(default_factory=dict)
    state_sets: dict[Name, StateSetDef] = Field(default_factory=dict)
    attrs: dict[Name, AttrDef] = Field(default_factory=dict)
    verbs: dict[Name, VerbDef] = Field(default_factory=dict)
