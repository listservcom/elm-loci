"""The kernel: the records, the three place kinds and the refusals.

Fixed in code and domain-neutral. Nothing here knows what any particular host keeps,
and it imports nothing from the rest of loci.
"""

from loci.kernel.errors import (
    AlreadyPlaced,
    CatalogError,
    Closed,
    Cycle,
    InvalidValue,
    KindMismatch,
    LocationConflict,
    LociError,
    NotAllowedHere,
    NotEmpty,
    NotFound,
    Refusal,
    ResourceUnavailable,
    TooDeep,
    UnknownName,
)
from loci.kernel.kinds import MAX_DEPTH, RULES, KindRules, Passes, PlaceKind, attr_passes
from loci.kernel.models import (
    Actor,
    Attr,
    Place,
    Placement,
    PlaceSnap,
    Scalar,
    Thing,
    Usage,
    UsageContext,
    UsageStat,
)
from loci.kernel.vocab import KERNEL_VERBS, STATE_SET_KEY, ActorType

__all__ = [
    "KERNEL_VERBS",
    "MAX_DEPTH",
    "RULES",
    "STATE_SET_KEY",
    "Actor",
    "ActorType",
    "AlreadyPlaced",
    "Attr",
    "CatalogError",
    "Closed",
    "Cycle",
    "InvalidValue",
    "KindMismatch",
    "KindRules",
    "LocationConflict",
    "LociError",
    "NotAllowedHere",
    "NotEmpty",
    "NotFound",
    "Passes",
    "Place",
    "PlaceKind",
    "PlaceSnap",
    "Placement",
    "Refusal",
    "ResourceUnavailable",
    "Scalar",
    "Thing",
    "TooDeep",
    "UnknownName",
    "Usage",
    "UsageContext",
    "UsageStat",
    "attr_passes",
]
