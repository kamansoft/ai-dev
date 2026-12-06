#!/usr/bin/env python3
"""Rewrite relative './x.js' import specifiers to './x' in .ts files under a directory (in place).

uml-viewer's TypeScript scanner does not map NodeNext '.js' specifiers to '.ts' sources; the
harness runs this on a temporary copy only, never on the repository.
"""
import pathlib, re, sys
SPEC = re.compile(r"""((?:from|import)\s*\(?\s*['"]\.[^'"]*?)\.js(['"])""")
root = pathlib.Path(sys.argv[1])
n = 0
for f in root.rglob("*.ts"):
    if "node_modules" in f.parts:
        continue
    t = f.read_text(encoding="utf-8")
    u = SPEC.sub(r"\1\2", t)
    if u != t:
        f.write_text(u, encoding="utf-8"); n += 1
print(f"rewrote specifiers in {n} files", file=sys.stderr)
