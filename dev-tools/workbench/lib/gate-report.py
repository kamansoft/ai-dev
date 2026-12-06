#!/usr/bin/env python3
"""gate-report - judge the CHANGED functions of a story against the ub-mode quality gates.

Runs with the workbench's tool Python (/opt/ub/py-musl), so crapper's own parser decides where each
function starts and ends. Only functions whose lines intersect the diff against --base (or that live
in a new, untracked file) are judged; everything else in a touched file is listed as an observation
and never fails the gate (scope rule: code unrelated to the story is not touched).

Inputs:  the repository (cwd), .metrics/crap.edn, .metrics/dry.edn, .metrics/mutate/**.edn
Output:  Markdown on stdout; exit 0 when every changed function passes, 1 otherwise, 2 on usage errors.

Usage: gate-report.py --base <rev> [--crap-max 10] [--dry-min 0.8] [--src DIR] [--title T] [FILE...]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ir2mermaid import Keyword, read_edn  # noqa: E402

from crapper.discover import language_of  # noqa: E402
from crapper.languages import functions_in_file  # noqa: E402

K = Keyword
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
TEST_NAME = re.compile(r"(\.(test|spec)\.[cm]?[jt]sx?$)|(^test_.*\.py$)|(_test\.(py|go)$)")
TEST_DIRS = {"test", "tests", "spec", "specs", "__tests__", "node_modules", "target", "dist", "vendor"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def changed_lines(base: str, files: list[str]) -> dict[str, set[int] | None]:
    """file -> changed line numbers in the working tree; None means the whole file is new."""
    out: dict[str, set[int] | None] = {}
    diff = git("diff", "-U0", "--no-color", "--diff-filter=AM", base, "--", *files)
    current = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = None if line.endswith("/dev/null") else line[6:]
            if current:
                out.setdefault(current, set())
        elif current and (m := HUNK.match(line)):
            start, count = int(m.group(1)), int(m.group(2) or "1")
            out[current].update(range(start, start + max(count, 1)))  # type: ignore[union-attr]
    for f in git("ls-files", "--others", "--exclude-standard", "--", *files).splitlines():
        out[f] = None
    return out


def is_source(path: str, src: str | None) -> bool:
    p = Path(path)
    if src and not (path == src or path.startswith(src.rstrip("/") + "/")):
        return False
    if TEST_NAME.search(p.name) or TEST_DIRS.intersection(p.parts[:-1]):
        return False
    return language_of(Path(path)) is not None


@dataclass
class Row:
    path: str
    name: str
    namespace: str
    start: int
    end: int
    cc: int
    coverage: float | None = None
    crap: float | None = None
    killed: int = 0
    survived: int = 0
    uncovered: int = 0
    dups: list[str] = field(default_factory=list)


def load_crap(metrics: Path) -> dict[tuple[str, str], tuple[float | None, float | None]]:
    f = metrics / "crap.edn"
    if not f.is_file():
        return {}
    return {(str(e.get(K("namespace"))), str(e.get(K("name")))): (e.get(K("coverage")), e.get(K("crap")))
            for e in read_edn(f.read_text()).get(K("entries"), [])}


def load_mutation(metrics: Path) -> list[dict]:
    forms = []
    root = metrics / "mutate"
    for f in sorted(root.glob("**/*.edn")) if root.is_dir() else []:
        forms.extend(read_edn(f.read_text()).get(K("forms"), []))
    return forms


def load_dups(metrics: Path) -> list[dict]:
    f = metrics / "dry.edn"
    return read_edn(f.read_text()).get(K("candidates"), []) if f.is_file() else []


def overlaps(a0: int, a1: int, b0: int, b1: int) -> bool:
    return a0 <= b1 and b0 <= a1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--crap-max", type=float, default=10.0)
    ap.add_argument("--dry-min", type=float, default=0.8)
    ap.add_argument("--src")
    ap.add_argument("--metrics", default=".metrics")
    ap.add_argument("--title", default="Quality gates")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args(argv)
    root = Path.cwd()
    metrics = root / a.metrics

    changes = {f: lines for f, lines in changed_lines(a.base, a.files).items() if is_source(f, a.src)}
    crap, forms, dups = load_crap(metrics), load_mutation(metrics), load_dups(metrics)

    judged: list[Row] = []
    observed: list[Row] = []
    for path, lines in sorted(changes.items()):
        source = (root / path).read_text(encoding="utf-8", errors="replace")
        for fn in functions_in_file(language_of(Path(path)), source, path, str(root)):
            row = Row(path, fn.name, fn.namespace, fn.start_line, fn.end_line, fn.complexity)
            row.coverage, row.crap = crap.get((fn.namespace, fn.name), (None, None))
            for form in forms:
                if str(form.get(K("file"))) == path and overlaps(fn.start_line, fn.end_line,
                                                                  form.get(K("line"), 0), form.get(K("end-line"), 0)):
                    row.killed += form.get(K("killed"), 0)
                    row.survived += form.get(K("survived"), 0)
                    row.uncovered += form.get(K("uncovered"), 0)
            for d in dups:
                score = float(d.get(K("score"), 0))
                if score < a.dry_min:
                    continue
                for side, other in ((K("left"), K("right")), (K("right"), K("left"))):
                    s, o = d[side], d[other]
                    if str(s.get(K("file"))) == path and overlaps(fn.start_line, fn.end_line,
                                                                   s.get(K("start-line"), 0), s.get(K("end-line"), 0)):
                        row.dups.append(f"{score:.2f} with `{o.get(K('file'))}:{o.get(K('start-line'))}-{o.get(K('end-line'))}`")
            changed = lines is None or any(fn.start_line <= n <= fn.end_line for n in lines)
            (judged if changed else observed).append(row)

    def fails(r: Row) -> list[str]:
        out = []
        if r.crap is None:
            out.append("no CRAP score (run ub.sh crap)")
        elif r.crap >= a.crap_max:
            out.append(f"CRAP {r.crap:.1f} ≥ {a.crap_max:g}")
        if r.survived:
            out.append(f"{r.survived} surviving mutant(s)")
        if r.uncovered:
            out.append(f"{r.uncovered} uncovered mutant(s)")
        if r.dups:
            out.append(f"{len(r.dups)} duplicate(s) ≥ {a.dry_min:g}")
        return out

    def fmt(v, spec):
        return "n/a" if v is None else format(v, spec)

    bad = [r for r in judged if fails(r)]
    print(f"# {a.title}\n")
    print(f"Base `{a.base}`; thresholds: CRAP < {a.crap_max:g}, duplication < {a.dry_min:g}, "
          "mutation: 0 survived and 0 uncovered in changed functions.\n")
    print(f"**Result: {'FAIL' if bad else 'PASS'}** - {len(judged)} changed function(s), {len(bad)} failing.\n")
    print("## Changed functions\n")
    if judged:
        print("| File | Function | Lines | CC | Cov % | CRAP | Mutants k/s/u | Duplicates | Verdict |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for r in judged:
            verdict = "; ".join(fails(r)) or "pass"
            print(f"| `{r.path}` | `{r.name}` | {r.start}-{r.end} | {r.cc} | {fmt(r.coverage, '.1f')} | {fmt(r.crap, '.1f')} | "
                  f"{r.killed}/{r.survived}/{r.uncovered} | {'<br/>'.join(r.dups) or '-'} | {verdict} |")
    else:
        print("No changed source functions.")
    old = [r for r in observed if fails(r) and not (r.crap is None and not r.survived and not r.uncovered and not r.dups)]
    if old:
        print("\n## Observations in unchanged functions of touched files (not part of the gate; do not fix in this story)\n")
        print("| File | Function | Lines | CRAP | Mutants k/s/u | Duplicates |")
        print("| --- | --- | --- | --- | --- | --- |")
        for r in old:
            print(f"| `{r.path}` | `{r.name}` | {r.start}-{r.end} | {fmt(r.crap, '.1f')} | {r.killed}/{r.survived}/{r.uncovered} | "
                  f"{'<br/>'.join(r.dups) or '-'} |")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
