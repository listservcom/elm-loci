"""An engine over the home example, an in-memory store and readable ids.

Ann is the user. Her scope is "ann". Resources are files and objects, kept by a
pretend host in two DictBindings.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from loci.catalog import load_catalog
from loci.engine import Engine, Unit
from loci.kernel import Actor, ActorType
from loci.ports import Bindings, DictBinding, ManualClock, SequentialIds
from loci.stores import MemoryStore

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
ANN = Actor(type=ActorType.USER, id="ann")
ASSISTANT = Actor(type=ActorType.ASSISTANT, id="assistant")
S = "ann"


@pytest.fixture
def clock() -> ManualClock:
    return ManualClock(datetime(2026, 12, 14, 9, tzinfo=UTC))


@pytest.fixture
def files() -> DictBinding:
    return DictBinding(
        "file",
        {"r1": "Hotel receipt", "r2": "Lunch receipt", "r3": "Lease"},
        hidden={"household": {"r3"}},
    )


@pytest.fixture
def objects() -> DictBinding:
    return DictBinding("object", {"lamp": "Desk lamp", "crate": "Wooden crate"})


@pytest.fixture
def engine(clock: ManualClock, files: DictBinding, objects: DictBinding) -> Engine:
    return Engine(
        load_catalog(EXAMPLES / "home"),
        MemoryStore(),
        Bindings([files, objects]),
        clock=clock,
        ids=SequentialIds(),
    )


@pytest.fixture
def u(engine: Engine) -> Iterator[Unit]:
    """One open unit for a test. Committed at the end if the test did not raise."""
    with engine.unit() as unit:
        yield unit
