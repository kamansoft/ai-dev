#!/usr/bin/env python3
"""ir2mermaid - render a uml-viewer IR as Mermaid for Markdown documents.

Reads the IR EDN (uml-viewer.main.ir-generator output),
optionally the .metrics snapshots (crapper / mutator), and prints a Mermaid flowchart:

  component view   one box per top-level segment after the policy prefix; one arrow per
                   component pair with the number of bundled module edges
  --component X    one box per module (or sub-package) inside X; neighbours collapsed

Violating edges follow uml-viewer's dependency rule: first segment of each end looked up in
:levels (index 0 = innermost); a :dependency edge from a smaller rank to a larger rank is
violating and drawn red. Foreign (non-prefixed) ends are dropped.

Usage: ir2mermaid.py IR.edn [--metrics DIR] [--component NAME] [--crap-max 10] [--title T]
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

# ---------------------------------------------------------------- EDN reader (subset)
_TOKEN = re.compile(r"""\s*(?:;[^\n]*\n?\s*)*(?:(\#\{|[\[\]{}()])|("(?:\\.|[^"\\])*")|([^\s,\[\]{}()";]+))""")


class Keyword(str):
    """An EDN keyword, kept as its name without the colon."""


def read_edn(text: str):
    text = text.replace(",", " ")
    pos = 0

    def nxt():
        nonlocal pos
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            return None
        pos = m.end()
        return m

    def value(m):
        delim, string, atom = m.groups()
        if delim in ("[", "(", "#{"):
            close = {"[": "]", "(": ")", "#{": "}"}[delim]
            out = []
            while True:
                n = nxt()
                if n is None:
                    raise ValueError("unterminated collection")
                if n.group(1) == close:
                    return out
                out.append(value(n))
        if delim == "{":
            out = {}
            while True:
                k = nxt()
                if k is None:
                    raise ValueError("unterminated map")
                if k.group(1) == "}":
                    return out
                key = value(k)
                out[key] = value(nxt())
        if string is not None:
            return bytes(string[1:-1], "utf-8").decode("unicode_escape")
        if atom.startswith(":"):
            return Keyword(atom[1:])
        if atom in ("nil",):
            return None
        if atom in ("true", "false"):
            return atom == "true"
        try:
            return int(atom)
        except ValueError:
            try:
                return float(atom)
            except ValueError:
                return atom

    m = nxt()
    return value(m)


# ---------------------------------------------------------------- model
def segments(cid: str, prefix: str, project: set[str] | None = None) -> list[str] | None:
    """Segments of a project id, policy prefix removed; None for foreign ids.

    The generator usually strips the prefix already, so a project id is recognised by the
    :classes entry that carries a :file, not by its spelling.
    """
    if project is not None and cid not in project:
        return None
    parts = cid.split(".")
    if prefix and parts[0] == prefix and len(parts) > 1:
        parts = parts[1:]
    return parts or None


def rank_of(levels) -> dict[str, int]:
    return {str(seg): i for i, group in enumerate(levels or []) for seg in group}


def load_metrics(directory: Path | None):
    crap: dict[str, list[float]] = defaultdict(list)
    mut: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    if not directory:
        return crap, mut
    crap_file = directory / "crap.edn"
    if crap_file.is_file():
        for e in read_edn(crap_file.read_text()).get(Keyword("entries"), []):
            score = e.get(Keyword("crap"))
            if score is not None:
                crap[str(e.get(Keyword("namespace")))].append(float(score))
    for f in sorted((directory / "mutate").glob("**/*.edn")) if (directory / "mutate").is_dir() else []:
        snap = read_edn(f.read_text())
        ns = str(snap.get(Keyword("namespace")))
        for form in snap.get(Keyword("forms"), []):
            k = mut[ns]
            k[0] += form.get(Keyword("killed"), 0)
            k[1] += form.get(Keyword("survived"), 0)
            k[2] += form.get(Keyword("uncovered"), 0)
    return crap, mut


def owner(ns: str, prefix: str) -> list[str] | None:
    """Namespaces like app.x.y.Class belong to module app.x.y; return its segments."""
    return segments(ns, prefix) if ns else None


def node_id(name: str) -> str:
    return "n_" + re.sub(r"[^A-Za-z0-9_]", "_", name)


def label_metrics(names: list[str], crap, mut, prefix: str, depth: int, crap_max: float) -> str:
    scores, k, s, u = [], 0, 0, 0
    for ns, vals in crap.items():
        segs = owner(ns, prefix)
        if segs and segs[:depth] == names:
            scores.extend(vals)
    for ns, (a, b, c) in mut.items():
        segs = owner(ns, prefix)
        if segs and segs[:depth] == names:
            k, s, u = k + a, s + b, u + c
    bits = []
    if scores:
        over = sum(1 for v in scores if v >= crap_max)
        bits.append(f"CRAP μ {statistics.mean(scores):.1f} max {max(scores):.0f} ({over} ≥ {crap_max:g})")
    if k + s + u:
        bits.append(f"mut {k}/{s}/{u} k/s/u")
    return "<br/>" + "<br/>".join(bits) if bits else ""


def render(ir: dict, metrics: Path | None, component: str | None, crap_max: float, title: str | None) -> str:
    prefix = str(ir.get(Keyword("prefix")) or "")
    ranks = rank_of(ir.get(Keyword("levels")))
    edges = ir.get(Keyword("edges"), [])
    project = {str(c.get(Keyword("id"))) for c in ir.get(Keyword("classes"), []) if c.get(Keyword("file"))}
    crap, mut = load_metrics(metrics)

    def key(cid: str):
        segs = segments(cid, prefix, project)
        if not segs:
            return None
        if component is None:
            return (segs[0],)
        path = component.split(".")
        if segs[: len(path)] != path:
            return ("@" + segs[0],)  # outside the drilled component, collapsed to its top segment
        return tuple(segs[: len(path) + 1]) if len(segs) > len(path) else (*path, "(module)")

    pair_count: Counter = Counter()
    pair_bad: Counter = Counter()
    nodes: set = set()
    for e in edges:
        f, t, kind = str(e.get(Keyword("from"))), str(e.get(Keyword("to"))), str(e.get(Keyword("kind")))
        kf, kt = key(f), key(t)
        if not kf or not kt or kf == kt:
            continue
        if component is not None and kf[0].startswith("@") and kt[0].startswith("@"):
            continue
        nodes.update([kf, kt])
        pair_count[(kf, kt)] += 1
        sf, st = segments(f, prefix, project)[0], segments(t, prefix, project)[0]
        if kind == "dependency" and sf in ranks and st in ranks and ranks[sf] < ranks[st]:
            pair_bad[(kf, kt)] += 1

    out = ["```mermaid", "flowchart TB"]
    if title:
        out.insert(1, '---\ntitle: "' + title.replace('"', "'") + '"\n---')
    for n in sorted(nodes):
        if n[0].startswith("@"):
            name, shape = n[0][1:], ("([", "])")
            label = f"{name}"
        else:
            name = ".".join(n)
            depth = len([p for p in n if p != "(module)"])
            r = ranks.get(n[0])
            lvl = f" · L{r}" if r is not None else ""
            shown = (f"{n[-2]} (module)" if n[-1] == "(module)" else n[-1]) if component else n[0]
            label = f"{shown}{lvl}" + label_metrics(
                [p for p in n if p != "(module)"], crap, mut, prefix, depth, crap_max)
            shape = ("[", "]")
        out.append(f'    {node_id(".".join(n))}{shape[0]}"{label}"{shape[1]}')
    red = []
    for i, ((a, b), c) in enumerate(sorted(pair_count.items())):
        bad = pair_bad[(a, b)]
        text = f"{c}" + (f" · {bad} violating" if bad else "")
        out.append(f'    {node_id(".".join(a))} -->|"{text}"| {node_id(".".join(b))}')
        if bad:
            red.append(str(i))
    if red:
        out.append(f"    linkStyle {','.join(red)} stroke:#d00,stroke-width:2px,color:#d00")
    out.append("```")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ir")
    ap.add_argument("--metrics", type=Path)
    ap.add_argument("--component")
    ap.add_argument("--crap-max", type=float, default=10.0)
    ap.add_argument("--title")
    a = ap.parse_args(argv)
    ir = read_edn(Path(a.ir).read_text())
    print(render(ir, a.metrics, a.component, a.crap_max, a.title))
    return 0


if __name__ == "__main__":
    sys.exit(main())
