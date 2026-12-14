# loci: working rules

loci is a domain-neutral engine for placing things in places. Read
`docs/concepts.md` before changing code, and `docs/decisions.md` before changing a rule.

## Rules

- **Docs first.** A change to a rule or a concept updates `docs/decisions.md` (and
  `docs/concepts.md` if the model changes) in the same commit as the code.
- **The kernel is neutral.** Code under `src/loci/` names nothing from any domain.
  Domain words live only in catalogs, `examples/`, tests and docs.
  `scripts/gates.py` enforces this with `scripts/domain_words.txt`.
- **Layers point down:** kernel <- catalog <- ports <- engine <- stores. The gate
  enforces it.
- **Vocabulary is data.** A new type of place, attribute, state or verb goes in a
  catalog, not in code. Only the three place kinds and the names in
  `kernel/vocab.py` are code.
- **Catalog entries are added or deprecated, never renamed or removed.**
- **Records are immutable values.** Attr and Usage are append-only: end a row and add
  another; never edit one.
- **Every recursive walk is capped** at `MAX_DEPTH`.
- Naming: say `user` and `assistant` for the people and agents involved.

## Checks

    uv run ruff check . && uv run ruff format --check . && uv run mypy \
      && uv run python scripts/gates.py && uv run pytest
