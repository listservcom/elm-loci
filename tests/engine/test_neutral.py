"""The same engine, unchanged, on an unrelated domain's catalog."""

from pathlib import Path

from loci.catalog import load_catalog
from loci.engine import Engine
from loci.kernel import Actor, ActorType
from loci.ports import Bindings, DictBinding
from loci.stores import MemoryStore

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
CLERK = Actor(type=ActorType.USER, id="clerk")


def test_casework_runs_on_the_same_engine() -> None:
    engine = Engine(
        load_catalog(EXAMPLES / "casework"),
        MemoryStore(),
        Bindings([DictBinding("filing", {"f1": "Motion to dismiss"})]),
    )
    s = "firm"
    with engine.unit() as u:
        matter = u.create_place(s, by=CLERK, type="matter", name="Smith v. Jones")
        u.set_attr(s, "place", matter.id, "jurisdiction", "federal", by=CLERK)
        u.set_attr(s, "place", matter.id, "deadline", "2027-01-31", by=CLERK)
        phase = u.create_place(s, by=CLERK, type="phase", name="Discovery", parent_id=matter.id)
        archive = u.create_place(s, by=CLERK, type="archive", name="Main archive")
        cabinet = u.create_place(s, by=CLERK, type="cabinet", name="C-4", parent_id=archive.id)
        motion = u.ensure_thing(s, "filing", "f1")
        pl = u.place(s, motion.id, phase.id, by=CLERK)
        u.place(s, motion.id, cabinet.id, by=CLERK)
        assert pl.state == "draft"
        assert u.effective(s, pl.id) == {"deadline": ["2027-01-31"], "jurisdiction": ["federal"]}
        assert {v.placement.state for v in u.where(s, motion.id)} == {"draft", "held"}
