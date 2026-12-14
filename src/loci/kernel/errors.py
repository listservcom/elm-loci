"""Refusals.

Every write the engine refuses raises a subclass of `Refusal` with a stable `code`,
so a host can map it to its own error shape (an HTTP status, a message to the user)
without parsing text. Messages name the offending value and, where it helps, the
closest valid ones.

`CatalogError` is different: it means the catalog itself is wrong, and a host should
refuse to start.
"""

from collections.abc import Iterable, Sequence


class LociError(Exception):
    """Base for everything loci raises on purpose."""


class CatalogError(LociError):
    """A catalog file is invalid, or catalogs conflict. Fix the files; do not catch this."""


class Refusal(LociError):
    """A write that breaks a rule. Nothing was written."""

    code: str = "refused"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UnknownName(Refusal):
    """A type, attribute key, state, state set or verb that the catalog does not define,
    or one it has deprecated, used in a new write."""

    code = "unknown_name"

    def __init__(
        self, what: str, name: str, close: Sequence[str] = (), *, deprecated: bool = False
    ) -> None:
        self.what, self.name, self.close = what, name, tuple(close)
        if deprecated:
            msg = f"{what} {name!r} is deprecated and refused for new writes"
        else:
            msg = f"unknown {what} {name!r}"
        if self.close:
            msg += f"; did you mean {_or_list(self.close)}?"
        super().__init__(msg)


class InvalidValue(Refusal):
    """A value that does not fit its attribute's type or choices."""

    code = "invalid_value"


class NotAllowedHere(Refusal):
    """A known name used somewhere it is not allowed: an attribute on the wrong kind
    or type of place, a state on a place with no states, a child type the parent
    does not accept."""

    code = "not_allowed_here"


class KindMismatch(Refusal):
    """A child place whose kind differs from its parent's."""

    code = "kind_mismatch"


class Cycle(Refusal):
    """Nesting a place inside itself or one of its descendants."""

    code = "cycle"


class TooDeep(Refusal):
    """Nesting past MAX_DEPTH."""

    code = "too_deep"


class Closed(Refusal):
    """Placing into a closed place."""

    code = "closed"


class AlreadyPlaced(Refusal):
    """A second current placement of the same thing in the same place."""

    code = "already_placed"


class LocationConflict(Refusal):
    """A thing already in another location. Move it instead."""

    code = "location_conflict"


class NotEmpty(Refusal):
    """Deleting a place that still holds placements or child places, without confirming."""

    code = "not_empty"


class ResourceUnavailable(Refusal):
    """A resource that exists but that this scope or actor may not reach."""

    code = "unavailable"


class StatesWouldChange(Refusal):
    """Changing a place's state set would leave placements below it in states the
    new set does not have. Confirm to reset them to the new set's initial state."""

    code = "states_would_change"


class NotFound(Refusal):
    """A referenced thing, place, placement or resource that does not exist. A record
    in another scope is not found: scopes are closed."""

    code = "not_found"


def _or_list(items: Iterable[str]) -> str:
    quoted = [repr(i) for i in items]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " or " + quoted[-1]
