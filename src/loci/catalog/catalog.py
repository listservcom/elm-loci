"""The merged catalog: one vocabulary built from several catalog files.

Files merge in order and only add: a name defined in two files is an error, so a
host's catalog can extend the core but never quietly change it. After merging, the
checks that span files run; any failure raises CatalogError and the host should not
start.

At run time the catalog answers two kinds of question, and treats them differently:

- Writes are strict. An unknown or deprecated name is refused (UnknownName, with the
  closest valid names), and values must fit their attribute's type.
- Reads are tolerant. Rows written under an older catalog must still load, so a
  deprecated name reads normally, and a place type that is gone entirely reads as
  its kind's fallback type (the one named after the kind).
"""

import difflib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from loci.catalog.schema import (
    AttrDef,
    CatalogFile,
    Entry,
    PlaceTypeDef,
    StateSetDef,
    ValueType,
    VerbDef,
)
from loci.kernel.errors import CatalogError, InvalidValue, NotAllowedHere, UnknownName
from loci.kernel.kinds import RULES, PlaceKind
from loci.kernel.vocab import KERNEL_VERBS, STATE_SET_KEY

AttrInput = str | int | bool | date


@dataclass(frozen=True)
class Origin:
    """Which catalog file an entry came from, for error messages and docs."""

    catalog: str
    version: int


class Catalog:
    """The merged, checked vocabulary. Build it with `loci.catalog.load_catalog`."""

    def __init__(self, files: Sequence[CatalogFile]) -> None:
        self.files: tuple[CatalogFile, ...] = tuple(files)
        self.types: dict[str, PlaceTypeDef] = {}
        self.state_sets: dict[str, StateSetDef] = {}
        self.attrs: dict[str, AttrDef] = {}
        self.verbs: dict[str, VerbDef] = {}
        self.origin: dict[tuple[str, str], Origin] = {}
        self._merge()
        self._check()

    # -- building ----------------------------------------------------------------

    def _merge(self) -> None:
        loaded: set[str] = set()
        for f in self.files:
            if f.catalog in loaded:
                raise CatalogError(f"catalog {f.catalog!r} is loaded twice")
            missing = [r for r in f.requires if r not in loaded]
            if missing:
                raise CatalogError(
                    f"catalog {f.catalog!r} requires {missing}, which must be loaded before it"
                )
            loaded.add(f.catalog)
            here = Origin(f.catalog, f.version)
            sections: list[tuple[str, Mapping[str, Entry], dict[str, Entry]]] = [
                ("types", f.types, self.types),  # type: ignore[list-item]
                ("state_sets", f.state_sets, self.state_sets),  # type: ignore[list-item]
                ("attrs", f.attrs, self.attrs),  # type: ignore[list-item]
                ("verbs", f.verbs, self.verbs),  # type: ignore[list-item]
            ]
            for section, entries, merged in sections:
                for name, entry in entries.items():
                    if name in merged:
                        first = self.origin[(section, name)].catalog
                        raise CatalogError(
                            f"{section}.{name} is defined in both {first!r} and "
                            f"{f.catalog!r}; catalogs may add names, never redefine them"
                        )
                    merged[name] = entry
                    self.origin[(section, name)] = here

    def _check(self) -> None:
        problems: list[str] = []
        problems += self._check_types()
        problems += self._check_attrs()
        problems += self._check_kernel_names()
        if problems:
            raise CatalogError("catalog checks failed:\n  - " + "\n  - ".join(problems))

    def _check_types(self) -> list[str]:
        out: list[str] = []
        for kind in PlaceKind:
            fallback = self.types.get(kind.value)
            if fallback is None or fallback.kind is not kind:
                out.append(
                    f"types.{kind.value} must exist with kind {kind.value}: "
                    "it is the fallback for rows whose type is gone"
                )
        for name, t in self.types.items():
            if t.state_set is not None:
                if t.state_set not in self.state_sets:
                    out.append(f"types.{name}: unknown state set {t.state_set!r}")
                if not RULES[t.kind].has_states:
                    out.append(f"types.{name}: a {t.kind.value} has no states")
            for child in t.children or []:
                c = self.types.get(child)
                if c is None:
                    out.append(f"types.{name}: unknown child type {child!r}")
                elif c.kind is not t.kind:
                    out.append(
                        f"types.{name}: child {child!r} is a {c.kind.value}, "
                        f"but children must share their parent's kind ({t.kind.value})"
                    )
        return out

    def _check_attrs(self) -> list[str]:
        out: list[str] = []
        for key, a in self.attrs.items():
            for tname in a.types or []:
                t = self.types.get(tname)
                if t is None:
                    out.append(f"attrs.{key}: unknown type {tname!r}")
                elif a.kinds is not None and t.kind not in a.kinds:
                    out.append(
                        f"attrs.{key}: type {tname!r} is a {t.kind.value}, "
                        f"which its kinds {[k.value for k in a.kinds]} exclude"
                    )
        return out

    def _check_kernel_names(self) -> list[str]:
        out: list[str] = []
        pick = self.attrs.get(STATE_SET_KEY)
        if pick is None or pick.type is not ValueType.STATE_SET:
            out.append(f"attrs.{STATE_SET_KEY} must exist with type state_set")
        elif pick.kinds is None or any(not RULES[k].has_states for k in pick.kinds):
            out.append(f"attrs.{STATE_SET_KEY} must list kinds, and only kinds that have states")
        for key, a in self.attrs.items():
            if a.type is ValueType.STATE_SET and key != STATE_SET_KEY:
                out.append(f"attrs.{key}: type state_set is reserved for {STATE_SET_KEY!r}")
        missing = sorted(KERNEL_VERBS - self.verbs.keys())
        if missing:
            out.append(f"verbs the engine writes are missing: {missing}")
        return out

    # -- lookups -----------------------------------------------------------------

    def place_type(self, name: str) -> PlaceTypeDef:
        """A type for a new write. Unknown or deprecated: refused."""
        return _for_write("place type", self.types, name)

    def place_type_for_read(self, name: str, kind: PlaceKind) -> PlaceTypeDef:
        """A type for reading an existing row. Never refuses: a type that is gone
        reads as its kind's fallback."""
        return self.types.get(name) or self.types[kind.value]

    def state_set(self, name: str) -> StateSetDef:
        return _for_write("state set", self.state_sets, name)

    def attr(self, key: str) -> AttrDef:
        return _for_write("attribute", self.attrs, key)

    def verb(self, name: str) -> VerbDef:
        return _for_write("verb", self.verbs, name)

    def weight(self, verb: str) -> float:
        """A verb's weight for reading the log. Verbs no longer defined weigh 0."""
        v = self.verbs.get(verb)
        return v.weight if v else 0.0

    # -- write checks ------------------------------------------------------------

    def check_place(
        self, type_name: str, *, parent_type: str | None, layout: str | None
    ) -> PlaceTypeDef:
        """Check a new place. Kind agreement and cycles need the tree, so the engine
        checks those; this checks what the catalog alone can say."""
        t = self.place_type(type_name)
        self.check_parent(type_name, parent_type)
        self.check_layout(type_name, layout)
        return t

    def check_parent(self, type_name: str, parent_type: str | None) -> None:
        """May a place of `type_name` sit under a place of `parent_type` (None: the top
        level)? Used for new places and for moves; a deprecated type may still move."""
        t = self.types.get(type_name)
        if parent_type is None:
            if t is not None and not t.top_level:
                raise NotAllowedHere(f"a {type_name!r} cannot be at the top level")
            return
        parent = self.types.get(parent_type)
        if parent is not None and parent.children is not None and type_name not in parent.children:
            raise NotAllowedHere(
                f"a {parent_type!r} accepts children of types {parent.children}, not {type_name!r}"
            )

    def check_layout(self, type_name: str, layout: str | None) -> None:
        t = self.types.get(type_name)
        if layout is None or t is None or t.layouts is None or layout in t.layouts:
            return
        close = difflib.get_close_matches(layout, t.layouts, n=3)
        raise UnknownName(f"layout for {type_name!r}", layout, close)

    def check_attr(
        self,
        key: str,
        value: AttrInput,
        *,
        kind: PlaceKind | None = None,
        type_name: str | None = None,
    ) -> tuple[AttrDef, str]:
        """Check one attribute value for a new write and return it in canonical text.

        `kind` and `type_name` describe the place it is set on, or the place of the
        placement it is set on. Leave them out to check the value alone.
        """
        a = self.attr(key)
        if kind is not None and a.kinds is not None and kind not in a.kinds:
            raise NotAllowedHere(
                f"{key!r} may be set only on {_names(a.kinds)} places, not a {kind.value}"
            )
        if type_name is not None and a.types is not None and type_name not in a.types:
            raise NotAllowedHere(f"{key!r} may be set only on types {a.types}, not {type_name!r}")
        return a, self._canonical(key, a, value)

    def _canonical(self, key: str, a: AttrDef, value: AttrInput) -> str:
        match a.type:
            case ValueType.TEXT:
                if not isinstance(value, str) or not value.strip():
                    raise InvalidValue(f"{key!r} needs non-empty text")
                return value
            case ValueType.INT:
                if isinstance(value, bool):
                    raise InvalidValue(f"{key!r} needs an integer, not a boolean")
                if isinstance(value, int):
                    return str(value)
                if isinstance(value, str) and value.lstrip("-").isdigit():
                    return str(int(value))
                raise InvalidValue(f"{key!r} needs an integer, not {value!r}")
            case ValueType.BOOL:
                if isinstance(value, bool):
                    return "true" if value else "false"
                if value in ("true", "false"):
                    return str(value)
                raise InvalidValue(f"{key!r} needs true or false, not {value!r}")
            case ValueType.DATE:
                if isinstance(value, date):
                    return value.isoformat()
                if isinstance(value, str):
                    try:
                        return date.fromisoformat(value).isoformat()
                    except ValueError:
                        pass
                raise InvalidValue(f"{key!r} needs a date (YYYY-MM-DD), not {value!r}")
            case ValueType.CHOICE:
                choices = a.choices or []
                if value not in choices:
                    close = difflib.get_close_matches(str(value), choices, n=3)
                    raise UnknownName(f"value for {key!r}", str(value), close)
                return str(value)
            case ValueType.STATE_SET:
                if not isinstance(value, str):
                    raise InvalidValue(f"{key!r} needs a state set name")
                self.state_set(value)
                return value

    def resolve_state(self, state_set: str | None, state: str | None) -> str | None:
        """The state a placement should be written with.

        `state_set` is the place's effective set (picked by attribute, else its
        type's). No state given: the set's initial state, which may be None.
        """
        if state_set is None:
            if state is not None:
                raise NotAllowedHere(f"state {state!r} is not allowed: this place has no states")
            return None
        s = self.state_sets.get(state_set)
        if s is None:  # the set was dropped: tolerate on read, refuse states on write
            if state is not None:
                raise UnknownName("state set", state_set)
            return None
        if state is None:
            return s.initial
        if state not in s.states:
            close = difflib.get_close_matches(state, s.states, n=3)
            raise UnknownName(f"state in {state_set!r}", state, close or s.states)
        return state

    # -- reading values ----------------------------------------------------------

    def read_value(self, key: str, text: str) -> str | int | bool | date:
        """Turn a stored canonical value back into a Python value. Never refuses:
        a key no longer defined reads as text."""
        a = self.attrs.get(key)
        if a is None:
            return text
        match a.type:
            case ValueType.INT:
                return int(text)
            case ValueType.BOOL:
                return text == "true"
            case ValueType.DATE:
                return date.fromisoformat(text)
            case _:
                return text


def _for_write[E: Entry](what: str, entries: Mapping[str, E], name: str) -> E:
    e = entries.get(name)
    if e is None:
        live = [n for n, x in entries.items() if not x.deprecated]
        raise UnknownName(what, name, difflib.get_close_matches(name, live, n=3))
    if e.deprecated:
        raise UnknownName(what, name, deprecated=True)
    return e


def _names(kinds: Iterable[PlaceKind]) -> str:
    return "/".join(k.value for k in kinds)
