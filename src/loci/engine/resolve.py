"""Context: what a place and a placement mean, resolved when read.

Nothing is copied down the tree. A placement's effective attributes are worked out
from the current rows each time:

    1. the placement's own attributes (its overrides) win outright;
    2. then its place, then each ancestor, nearest first. A key is taken from the
       nearest level whose rows for it apply there (kinds.attr_passes): collections
       pass nothing, contexts pass everything, locations pass rows marked `inherit`.

A key's value is a list: one item for a single-valued key, any number for a
multi-valued one. All of a key's values come from one level; levels never mix.
"""

from collections import defaultdict

from loci.catalog import Catalog
from loci.engine import tree
from loci.kernel.kinds import RULES, attr_passes
from loci.kernel.models import Attr, Place, Placement, PlaceSnap
from loci.kernel.vocab import STATE_SET_KEY
from loci.ports.store import StoreUnit

Effective = dict[str, list[str]]


def _by_key(rows: list[Attr]) -> dict[str, list[Attr]]:
    grouped: dict[str, list[Attr]] = defaultdict(list)
    for a in rows:
        grouped[a.key].append(a)
    return grouped


def place_context(su: StoreUnit, scope: str, place: Place) -> Effective:
    """What a placement directly in `place` inherits, before its own overrides."""
    out: Effective = {}
    for d, p in enumerate(tree.chain(su, scope, place)):
        for key, rows in _by_key(list(su.attrs_of(scope, "place", p.id))).items():
            if key in out:
                continue
            values = [a.value for a in rows if attr_passes(p.kind, depth=d, inherit=a.inherit)]
            if values:
                out[key] = values
    return out


def effective(
    su: StoreUnit, scope: str, placement: Placement, place: Place | None = None
) -> Effective:
    """A placement's effective attributes: its place's context, then its overrides."""
    place = place or su.get_place(scope, placement.place_id)
    out = place_context(su, scope, place) if place is not None else {}
    for key, rows in _by_key(list(su.attrs_of(scope, "placement", placement.id))).items():
        out[key] = [a.value for a in rows]
    return dict(sorted(out.items()))


def state_set_of(
    su: StoreUnit,
    catalog: Catalog,
    scope: str,
    place: Place,
    *,
    suppose: tuple[str, str | None, bool] | None = None,
) -> str | None:
    """The state set for placements in `place`.

    An explicit pick beats a default. First, the nearest `state_set` attribute that
    applies, walking up from the place: a child inherits its parent's pick. Failing
    that, the nearest type default up the tree, so a place whose type has no default
    takes its parent's. A kind without states (a collection) has none.

    `suppose` answers "what if": (place id, the pick it would have or None, its
    inherit flag) stands in for that place's current pick.
    """
    if not RULES[place.kind].has_states:
        return None
    levels = tree.chain(su, scope, place)
    for d, p in enumerate(levels):
        if suppose is not None and suppose[0] == p.id:
            _, value, inherit = suppose
            picks = [] if value is None else [(value, inherit)]
        else:
            rows = su.attrs_of(scope, "place", p.id)
            picks = [(a.value, a.inherit) for a in rows if a.key == STATE_SET_KEY]
        picked = [v for v, inh in picks if attr_passes(p.kind, depth=d, inherit=inh)]
        if picked:
            return picked[-1]
    for p in levels:
        default = catalog.place_type_for_read(p.type, p.kind).state_set
        if default is not None:
            return default
    return None


def snapshot(su: StoreUnit, scope: str, placement: Placement) -> PlaceSnap | None:
    """The placement's place and meaning as they are now, to freeze in a usage row."""
    place = su.get_place(scope, placement.place_id)
    if place is None:
        return None
    return PlaceSnap(
        id=place.id,
        name=place.name,
        kind=place.kind,
        type=place.type,
        path=[p.name for p in tree.path(su, scope, place)],
        attrs=effective(su, scope, placement, place),
        state=placement.state,
    )
