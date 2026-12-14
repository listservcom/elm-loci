"""The engine: one object a host builds at startup.

    engine = Engine(catalog, store, bindings)
    with engine.unit() as u:
        place = u.create_place(scope, by=user, type="...", name="...")
        u.place(scope, thing.id, place.id, by=user)

A unit commits when its block ends and rolls back if anything inside raises. The host
decides how much goes in one unit, and one unit may work in several scopes.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from loci.catalog import Catalog
from loci.engine.unit import Unit
from loci.ports.bindings import Bindings
from loci.ports.clock import Clock, Ids, SystemClock, UuidIds
from loci.ports.store import Store


class Engine:
    def __init__(
        self,
        catalog: Catalog,
        store: Store,
        bindings: Bindings,
        *,
        clock: Clock | None = None,
        ids: Ids | None = None,
    ) -> None:
        self.catalog = catalog
        self.store = store
        self.bindings = bindings
        self.clock: Clock = clock or SystemClock()
        self.ids: Ids = ids or UuidIds()

    @contextmanager
    def unit(self) -> Iterator[Unit]:
        su = self.store.begin()
        try:
            yield Unit(self, su)
        except BaseException:
            su.rollback()
            raise
        su.commit()
