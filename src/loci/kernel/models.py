"""The records.

Five stored records and one derived one:

    Thing      a handle on a resource the host owns
    Place      a nestable container with a kind and a type
    Placement  a thing's stay in a place, over a period of time
    Attr       a key and value on a place or a placement (append-only)
    Usage      one meaningful use of a resource, with its context frozen (append-only)
    UsageStat  derived from Usage on read; never stored as a source of truth

All records are immutable values. A change is a new value (`model_copy(update=...)`),
and the append-only records change only by ending a row and adding another, so
"what was true then" is always a date comparison.

Every record carries `scope`: the partition it belongs to (a user, an account, a
tenant). The engine never reads or writes across scopes.

Records hold ids, not objects. Resolving a place's path, a placement's effective
attributes or a resource's title is the engine's job, never a field stored here.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from loci.kernel.kinds import PlaceKind
from loci.kernel.vocab import ActorType

# A JSON scalar: what presentation hints are made of.
Scalar = str | int | float | bool | None


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Actor(Record):
    """Who did something. Stores flatten it to `<verb>_by_type` and `<verb>_by_id`."""

    type: ActorType
    id: str


class Thing(Record):
    """A handle on one resource.

    The resource (a file, an object, a record) belongs to the host and stays
    there. A thing exists so that placements have one target, whatever the resource
    is, and it stores nothing about the resource: title, size and type are read from
    the host through its binding, so they cannot drift.

    One thing per resource: (scope, ref_kind, ref_id) is unique. The same resource in
    two places is one thing with two placements.
    """

    id: str
    scope: str
    ref_kind: str  # registered by a binding: what sort of resource this points at
    ref_id: str  # the resource's id in the host
    created_at: datetime


class Place(Record):
    """A container things are placed in.

    `kind` is the mechanic (how meaning flows down). `type` is the catalog name that
    says what sort of place this is to the people using it; every type declares its
    kind. A child has its parent's kind, so each kind forms its own forest; there is
    no single root.
    """

    id: str
    scope: str
    parent_id: str | None = None  # None: top level
    kind: PlaceKind
    type: str  # a place type from the catalog
    name: str
    sort: int = 0  # order among siblings

    # How a host draws it. A hint the kernel stores and never reads; the place type
    # lists the hints it accepts.
    layout: str | None = None

    # A place that is also a thing: a container that is itself an object, placed
    # somewhere, and a location for what is in it. Moving the thing moves its contents.
    thing_id: str | None = None

    created_at: datetime
    created_by: Actor
    # Deleting is for mistakes; closing is for endings. A closed place keeps its
    # history and refuses new placements.
    closed_at: datetime | None = None


class Placement(Record):
    """A thing's stay in a place: from `placed_at` until `ended_at`.

    Current placements (ended_at is None) are the layout as it is now. Placing the
    same thing in the same place again later is a new row, so separate stays stay
    separate. Overrides of inherited attributes are Attr rows whose subject is the
    placement; they are not stored here.
    """

    id: str
    scope: str
    thing_id: str
    place_id: str

    # Meaningful only in this place: one thing can be "open" in one context and
    # "filed" in another. Drawn from the place's state set.
    state: str | None = None

    # Where it sits when drawn (coordinates, a slot, a stack). Presentation only:
    # the kernel stores it and never reads it for meaning.
    position: dict[str, Scalar] = Field(default_factory=dict)

    placed_at: datetime
    placed_by: Actor
    ended_at: datetime | None = None


class Attr(Record):
    """One attribute value on a place or a placement. Append-only.

    To change a value, end the current row and add a new one. A multi-valued key has
    one row per value. On a placement, attributes are overrides: they win over
    everything inherited.

    `inherit` is read only on location places, which pass down just the attributes
    marked to inherit (physical facts that hold for everything inside). The
    catalog supplies the default per key.
    """

    id: str
    scope: str
    subject_kind: Literal["place", "placement"]
    subject_id: str
    key: str  # an attribute key from the catalog
    value: str  # canonical text; the catalog says how to read it
    inherit: bool = True

    set_at: datetime
    set_by: Actor
    ended_at: datetime | None = None


class PlaceSnap(Record):
    """One place as it was at the moment of a use. Never updated."""

    id: str
    name: str
    kind: PlaceKind
    type: str
    path: list[str]  # names from the top down, ending with this place
    attrs: dict[str, list[str]] = Field(default_factory=dict)  # effective, at that moment
    state: str | None = None  # the placement's state in this place, if any


class UsageContext(Record):
    """The context of a use, frozen when it is logged."""

    places: list[PlaceSnap] = Field(default_factory=list)  # current placements, focus first
    focus_place_id: str | None = None
    detail: dict[str, Scalar] = Field(default_factory=dict)  # verb-specific, e.g. from/to


class Usage(Record):
    """One meaningful use of a resource. Append-only, never edited.

    Keyed to the resource, not the thing: a thing can be deleted, the resource is the
    lasting identity. `thing_id` and `place_id` are hints with no foreign keys, so
    deleting either never blocks on the log; the snapshot says what they were.

    `cause_ref` points at whatever the host recorded for the change that caused this
    use, if anything (a revision, a commit, an event). The kernel never reads it.
    """

    id: str
    scope: str
    ref_kind: str
    ref_id: str
    thing_id: str | None = None
    place_id: str | None = None

    verb: str  # a verb from the catalog
    by: Actor
    at: datetime
    cause_ref: str | None = None
    context: UsageContext = Field(default_factory=UsageContext)


class UsageStat(Record):
    """How much a resource has been used, as of a moment. Computed from Usage, never
    maintained incrementally, so there is nothing to repair: compute it again.

    `uses` is the weighted count over all time. `score` is the same weights decayed
    by age, for ranking. Only the user's own actions carry weight; other actors'
    uses still appear in `verb_counts`.
    """

    scope: str
    ref_kind: str
    ref_id: str
    as_of: datetime
    first_at: datetime
    last_at: datetime
    uses: float
    score: float
    current_placements: int
    verb_counts: dict[str, int] = Field(default_factory=dict)
    # How often it was used in each context, keyed "key=value".
    contexts: dict[str, int] = Field(default_factory=dict)
