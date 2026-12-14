"""The few names the kernel itself depends on.

Most vocabulary is data in a catalog. These names are the exception: the engine
writes or reads them directly, so every loaded catalog must define them, and the
catalog loader checks that it does.
"""

from enum import StrEnum
from typing import Final


class ActorType(StrEnum):
    """Who did something. Only the user's own actions count as use (see stats)."""

    USER = "user"  # the person the data belongs to
    ASSISTANT = "assistant"  # an agent acting for the user
    SYSTEM = "system"  # the host itself: imports, migrations, schedules


# The attribute key a place uses to pick its state set. Inherited like any other
# attribute, so a child place uses its parent's set unless it picks its own.
STATE_SET_KEY: Final = "state_set"

# Verbs the engine writes itself, in the same transaction as the change they record.
# A catalog may give them weights but must define all of them.
PLACED: Final = "placed"
REMOVED: Final = "removed"
MOVED: Final = "moved"
STATE_CHANGED: Final = "state_changed"
KERNEL_VERBS: Final = frozenset({PLACED, REMOVED, MOVED, STATE_CHANGED})
