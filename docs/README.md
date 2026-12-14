# loci documentation

- [concepts.md](concepts.md): the model in one read. Start here.
- [decisions.md](decisions.md): every rule, its reason and its status.
- [catalog.md](catalog.md): how to write a catalog.
- [engine.md](engine.md): how to use the engine: units, commands, queries.
- [future-cases.md](future-cases.md): how privacy, sharing, communities and loans fit the model, and what they will add.

## Code map

```
src/loci/
  kernel/      records, the three place kinds, refusals, reserved names
  catalog/     catalog file schema, merging and checks, write validation
  catalogs/    core.yaml, the neutral catalog that ships with loci
  ports/       what the engine needs from a host: store, bindings, clock, ids
  engine/      units of work, commands and their guards, context resolution, queries
  stores/      memory.py, the in-memory store
examples/      example catalogs from two unrelated domains
scripts/       gates.py: neutrality and layering checks
tests/
```

## Roadmap

Each step lands with its docs and tests.

1. **Done.** Skeleton, CI, gates.
2. **Done.** Concepts and decisions.
3. **Done.** Kernel records and the catalog: schema, merging, write checks, the core catalog, two example catalogs.
4. **Done.** Ports and engine on an in-memory store. `ports/`: `Store` (a unit of work the host opens, which may span scopes; reads by id and by tree), `Binding` (the resource, missing or unavailable; its title), `Clock` and id factory. `engine/`: commands (create, nest, close and delete places; place, move, remove and re-state placements; set and end attributes; log uses) with their ordered guards; context resolution; queries (contents, where a thing is used, everything under a place, things with no placement).
5. **SQLite store.** One contract test suite run against both stores; the benchmark from the design (hundreds of places, tens of thousands of things, half a million usage rows) made repeatable.
6. **Usage statistics.** `uses`, `score` and per-verb and per-context counts, per resource and ranked.
7. **Walkthrough.** A runnable tour over the `home` example, and the same commands over `casework` to show neutrality.
8. **Porting note for Elm.** How scope, actors, `cause_ref`, bindings and the stores map onto Elm's tables and routes.
