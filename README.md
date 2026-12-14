# loci

An engine for placing things in places.

loci models four ideas and the rules between them:

- **Things**: handles that point at resources a host system owns (documents, objects, records).
- **Places**: nestable containers that things are placed in. A place's kind decides how its meaning flows to what is inside it.
- **Placements**: a thing's stay in a place, over a period of time, with a state local to that place.
- **Usage**: an append-only log of meaningful uses, each with a frozen snapshot of its context, from which importance is computed.

It is a library, not an application. It has no HTTP layer, no UI, and no knowledge of any particular domain. A host system plugs in its storage and tells loci what its things point at; everything domain-specific (which kinds of places exist, what attributes and states they carry) is data in a catalog.

loci is being built as the place-and-thing engine for Elm, a local document library, but nothing in it depends on Elm.

## Install

The distribution is `elm-loci`; the import is `loci`:

```sh
pip install elm-loci
```

```python
import loci
```

## Status

Early. The concepts and decisions are documented; the kernel, the catalog and the engine (commands, context resolution, queries) run on an in-memory store. A SQLite store and usage statistics come next. See [the roadmap](docs/README.md#roadmap).

## Start here

- [docs/concepts.md](docs/concepts.md): the model in one read.
- [docs/decisions.md](docs/decisions.md): every decision, with its reason.
- [docs/catalog.md](docs/catalog.md): how to write a catalog.
- [docs/engine.md](docs/engine.md): how to use the engine.

## Development

```sh
uv sync
uv run pytest
uv run ruff check .
uv run mypy
uv run python scripts/gates.py
```
