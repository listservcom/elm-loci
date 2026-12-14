"""The bindings port: what things point at.

A thing is a pointer, `(ref_kind, ref_id)`, to a resource the host keeps. For each
ref kind it uses, the host registers a binding that looks a resource up. The answer
is one of three:

    Found        the resource, with a title to show
    Missing      it does not exist (any more)
    Unavailable  it exists, but this scope or actor may not reach it

A pointer names the same resource from every scope, so a binding answers for a
`ref_id` alone; `scope` and `actor` are given so it can decide availability.
"""

import difflib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from loci.kernel.errors import UnknownName
from loci.kernel.models import Actor, Scalar


@dataclass(frozen=True)
class Found:
    title: str
    detail: Mapping[str, Scalar] = field(default_factory=dict)


@dataclass(frozen=True)
class Missing:
    pass


@dataclass(frozen=True)
class Unavailable:
    reason: str = ""


Lookup = Found | Missing | Unavailable


class Binding(Protocol):
    @property
    def ref_kind(self) -> str: ...

    def lookup(self, ref_id: str, *, scope: str, actor: Actor | None) -> Lookup: ...


class Bindings:
    """The registry of bindings, one per ref kind."""

    def __init__(self, bindings: Iterable[Binding] = ()) -> None:
        self._by_kind: dict[str, Binding] = {}
        for b in bindings:
            self.register(b)

    def register(self, binding: Binding) -> None:
        if binding.ref_kind in self._by_kind:
            raise ValueError(f"a binding for ref kind {binding.ref_kind!r} is already registered")
        self._by_kind[binding.ref_kind] = binding

    def get(self, ref_kind: str) -> Binding:
        b = self._by_kind.get(ref_kind)
        if b is None:
            close = difflib.get_close_matches(ref_kind, self._by_kind, n=3)
            raise UnknownName("ref kind", ref_kind, close)
        return b

    def lookup(self, ref_kind: str, ref_id: str, *, scope: str, actor: Actor | None) -> Lookup:
        return self.get(ref_kind).lookup(ref_id, scope=scope, actor=actor)

    @property
    def ref_kinds(self) -> frozenset[str]:
        return frozenset(self._by_kind)


class DictBinding:
    """A binding backed by a dict of titles. For tests, examples and prototypes.

    `hidden` maps a scope to the ref ids it may not reach.
    """

    def __init__(
        self,
        ref_kind: str,
        titles: Mapping[str, str] | None = None,
        hidden: Mapping[str, Iterable[str]] | None = None,
    ) -> None:
        self._ref_kind = ref_kind
        self.titles: dict[str, str] = dict(titles or {})
        self.hidden: dict[str, set[str]] = {s: set(ids) for s, ids in (hidden or {}).items()}

    @property
    def ref_kind(self) -> str:
        return self._ref_kind

    def lookup(self, ref_id: str, *, scope: str, actor: Actor | None) -> Lookup:
        if ref_id not in self.titles:
            return Missing()
        if ref_id in self.hidden.get(scope, ()):
            return Unavailable(f"{self.ref_kind} {ref_id!r} is not shared with scope {scope!r}")
        return Found(self.titles[ref_id])
