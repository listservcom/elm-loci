"""Place kinds: the three mechanics.

A kind says how a place behaves, not what it is. Everything a person would call a
"type" of place is a place *type* in the catalog,
and every type declares one of these kinds. The code branches on kinds, so they are
an enum here; types are data.

    collection  What belongs together?  Passes nothing down. No states.
    context     What is this for?       Passes every attribute down.
    location    Where is it?            Passes only attributes marked `inherit`.
                                        A thing is in at most one location at a time.

Any place may be closed (an ending, as opposed to a deletion); closing is not a
kind rule. The rules live in one table, RULES, so no other module needs an `if kind == ...`.
"""

from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict


class PlaceKind(StrEnum):
    COLLECTION = "collection"
    CONTEXT = "context"
    LOCATION = "location"


class Passes(StrEnum):
    """Which of a place's attributes reach the places and placements below it."""

    NONE = "none"  # nothing passes
    ALL = "all"  # every attribute passes
    MARKED = "marked"  # only attribute rows with inherit=True pass


class KindRules(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    passes: Passes
    # May one thing be in several places of this kind at the same time?
    many_per_thing: bool
    # May placements in a place of this kind carry a state?
    has_states: bool


RULES: Final[dict[PlaceKind, KindRules]] = {
    PlaceKind.COLLECTION: KindRules(passes=Passes.NONE, many_per_thing=True, has_states=False),
    PlaceKind.CONTEXT: KindRules(passes=Passes.ALL, many_per_thing=True, has_states=True),
    PlaceKind.LOCATION: KindRules(passes=Passes.MARKED, many_per_thing=False, has_states=True),
}

# Every walk up or down the place tree stops here. Writes refuse to nest deeper, and
# reads never rely on that: a recursive read without a cap never ends on a cycle.
MAX_DEPTH: Final = 50


def attr_passes(kind: PlaceKind, *, depth: int, inherit: bool) -> bool:
    """Does an attribute set on a place of `kind` apply at `depth` below it?

    depth 0 is the place itself (or a placement directly in it). A collection's
    attributes describe the collection only and never apply to its members.
    """
    rules = RULES[kind]
    if rules.passes is Passes.NONE:
        return False
    if depth == 0 or rules.passes is Passes.ALL:
        return True
    return inherit
