"""Walking the place tree. Every walk is capped at MAX_DEPTH and remembers what it has
seen, so a cycle in stored data (which writes refuse, but a read never assumes) ends
the walk instead of hanging it.

Depth counts from the top: a top-level place has depth 0. A chain from a place to the
top holds at most MAX_DEPTH places, so the deepest place has depth MAX_DEPTH - 1.
"""

from collections import deque

from loci.kernel.kinds import MAX_DEPTH
from loci.kernel.models import Place
from loci.ports.store import StoreUnit


def chain(su: StoreUnit, scope: str, place: Place) -> list[Place]:
    """The place, then its parent, and so on to the top. Nearest first."""
    out = [place]
    seen = {place.id}
    current = place
    while current.parent_id is not None and len(out) < MAX_DEPTH:
        parent = su.get_place(scope, current.parent_id)
        if parent is None or parent.id in seen:
            break
        out.append(parent)
        seen.add(parent.id)
        current = parent
    return out


def depth(su: StoreUnit, scope: str, place: Place) -> int:
    return len(chain(su, scope, place)) - 1


def path(su: StoreUnit, scope: str, place: Place) -> list[Place]:
    """From the top down to this place."""
    return list(reversed(chain(su, scope, place)))


def descendants(su: StoreUnit, scope: str, place: Place) -> list[tuple[Place, int]]:
    """Every place below this one, breadth first, with its distance below it."""
    out: list[tuple[Place, int]] = []
    seen = {place.id}
    queue: deque[tuple[Place, int]] = deque([(place, 0)])
    while queue:
        current, d = queue.popleft()
        if d + 1 >= MAX_DEPTH:
            continue
        for child in su.child_places(scope, current.id):
            if child.id in seen:
                continue
            seen.add(child.id)
            out.append((child, d + 1))
            queue.append((child, d + 1))
    return out


def height(su: StoreUnit, scope: str, place: Place) -> int:
    """How many levels lie below this place (0: none)."""
    return max((d for _, d in descendants(su, scope, place)), default=0)


def closed_by(su: StoreUnit, scope: str, place: Place) -> Place | None:
    """The nearest closed place among this place and its ancestors, if any. A place
    inside a closed place is closed too."""
    for p in chain(su, scope, place):
        if p.closed_at is not None:
            return p
    return None
