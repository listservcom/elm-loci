"""Repository gates. Run: python scripts/gates.py  (exit 1 on any failure)

neutral   loci's code names nothing from any domain. Domain words (domain_words.txt)
          may appear only in catalogs, examples, tests and docs.
layers    each part of loci imports only the parts below it:
              kernel  <-  catalog  <-  engine  <-  stores
          so the kernel can never come to depend on a catalog or a store.
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "loci"

# Which loci packages each package may import. Anything not listed may import none.
ALLOWED: dict[str, set[str]] = {
    "kernel": {"kernel"},
    "catalog": {"kernel", "catalog"},
    "catalogs": set(),
    "ports": {"kernel", "catalog", "ports"},
    "engine": {"kernel", "catalog", "ports", "engine"},
    "stores": {"kernel", "catalog", "ports", "engine", "stores"},
}


def domain_words() -> list[str]:
    lines = (ROOT / "scripts" / "domain_words.txt").read_text().splitlines()
    return [w.strip().lower() for w in lines if w.strip() and not w.startswith("#")]


def check_neutral() -> list[str]:
    words = domain_words()
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, words)) + r")s?\b", re.IGNORECASE)
    out = []
    for path in sorted(SRC.rglob("*.py")):
        for n, line in enumerate(path.read_text().splitlines(), 1):
            for m in pattern.finditer(line):
                out.append(f"{path.relative_to(ROOT)}:{n}: domain word {m.group(0)!r}")
    return out


def check_layers() -> list[str]:
    out = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC)
        if len(rel.parts) < 2:
            continue  # loci/__init__.py may re-export anything
        package = rel.parts[0]
        allowed = ALLOWED.get(package)
        if allowed is None:
            out.append(f"{path.relative_to(ROOT)}: package {package!r} is not in ALLOWED")
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            for name in names:
                parts = name.split(".")
                if parts[0] == "loci" and len(parts) > 1 and parts[1] not in allowed:
                    out.append(
                        f"{path.relative_to(ROOT)}:{node.lineno}: {package} may not import {name}"
                    )
    return out


def main() -> int:
    failed = False
    for name, check in (("neutral", check_neutral), ("layers", check_layers)):
        problems = check()
        print(f"{name}: {'ok' if not problems else f'{len(problems)} problem(s)'}")
        for p in problems:
            print("  " + p)
        failed |= bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
