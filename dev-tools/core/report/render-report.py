#!/usr/bin/env python3
"""render-report.py — shared acceptance/E2E report renderer .

usage: render-report.py --spec spec.json --cases cases.jsonl [--out report.md]

spec.json (story-owned):
  title, intro, tickets[], env (LOCAL|DEV|TEST), kind (acceptance|e2e|smoke), baseUrl, runAtUtc, seed,
  constants {name: value}, endpoints [str], context {players:[{player,type,role,docs}], concepts:[{term,meaning}],
  workflow:str}, criteria [{ticket, criterion, requires, cases:[ids]}], nonHttp [{ticket, criterion, enforcedBy}]
cases.jsonl (one object per case, written by the story harness):
  id, criterion, scenario, request {method,url,headers,body}, response {status,body,latencyMs},
  verdict (PASS|REVIEW), evidence (what was asserted beyond the status code)

Output follows the artifact standard: title, run metadata, overall result, section 0 context with two diagrams,
section 1 criteria to cases, section 2 results, section 3 full untruncated transcript, final non-HTTP section.
The library version is recorded in the report. Exit 1 when a criterion names a missing case, a case maps to no
criterion, or a verdict is not PASS/REVIEW.
"""
import argparse
import json
import re
import sys

VERSION = "1.0.0"


def fence(obj):
    if obj is None:
        return "_(none)_"
    text = obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False)
    return "```json\n" + text + "\n```"


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def node(prefix, text):
    return prefix + re.sub(r"[^A-Za-z0-9_]", "_", text)


def label(text, limit=60):
    return re.sub(r'["\[\]{}<>|]', "", str(text))[:limit]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--out")
    args = ap.parse_args()
    spec = json.load(open(args.spec, encoding="utf-8"))
    cases = [json.loads(line) for line in open(args.cases, encoding="utf-8") if line.strip()]
    by_id = {c["id"]: c for c in cases}

    problems = []
    mapped = set()
    for crit in spec["criteria"]:
        for cid in crit["cases"]:
            if cid not in by_id:
                problems.append(f"criterion '{crit['criterion']}' names missing case {cid}")
            mapped.add(cid)
    for c in cases:
        if c["id"] not in mapped:
            problems.append(f"orphan case {c['id']} (maps to no criterion)")
        if c.get("verdict") not in ("PASS", "REVIEW"):
            problems.append(f"case {c['id']} has verdict {c.get('verdict')!r}")

    n_pass = sum(1 for c in cases if c.get("verdict") == "PASS")
    ctx = spec.get("context", {})
    out = []
    w = out.append
    w(f"# {spec['title']}\n")
    w(f"{spec['intro']}\n")
    w("## Run metadata\n")
    w(f"- Run (UTC): {spec['runAtUtc']}")
    w(f"- Environment: {spec['env']} ({spec['kind']}); service: {spec['baseUrl']}")
    w(f"- Tickets: {', '.join(spec.get('tickets', []))}")
    w(f"- Seed / data: {spec.get('seed', 'none')}")
    w(f"- Report library: render-report.py {VERSION}")
    w("- Endpoints exercised:")
    for e in spec.get("endpoints", []):
        w(f"  - `{e}`")
    w("- Constants used:")
    for k, v in spec.get("constants", {}).items():
        w(f"  - `{k}` = `{v}`")
    w("")
    tail = f", {len(cases) - n_pass} REVIEW" if n_pass != len(cases) else ""
    w(f"**Result: {n_pass}/{len(cases)} cases PASS{tail}**\n")

    w("## 0. Context\n")
    if ctx.get("players"):
        w("Players taking part in the flow under test:\n")
        w("| player | type | role | documented in |\n| --- | --- | --- | --- |")
        for p in ctx["players"]:
            w(f"| {cell(p['player'])} | {cell(p['type'])} | {cell(p['role'])} | {cell(p.get('docs', ''))} |")
        w("")
    if ctx.get("concepts"):
        w("Concepts and test data:\n")
        w("| term | meaning |\n| --- | --- |")
        for c in ctx["concepts"]:
            w(f"| {cell(c['term'])} | {cell(c['meaning'])} |")
        w("")
    if ctx.get("workflow"):
        w(ctx["workflow"] + "\n")
    w("Flow under test; each case is one request from the harness to the service:\n")
    w("```mermaid\nsequenceDiagram\n    participant H as Harness\n    participant S as Service")
    for c in cases:
        r = c["request"]
        w(f"    H->>S: {label(c['id'], 12)} {r['method']} {label(r['url'].split('?')[0][-40:], 40)}")
        w(f"    S-->>H: {c['response']['status']}")
    w("```\n")
    w("Criteria mapped to cases; every criterion has at least one case:\n")
    w("```mermaid\nflowchart LR")
    for i, crit in enumerate(spec["criteria"]):
        w(f"    K{i}[\"{label(crit['ticket'], 20)} {label(crit['criterion'], 40)}\"]")
        for cid in crit["cases"]:
            w(f"    K{i} --> {node('C_', cid)}[\"{label(cid, 20)}\"]")
    w("```\n")

    w("## 1. Acceptance criteria to cases\n")
    w("| ticket | criterion | what it requires | demonstrated by |\n| --- | --- | --- | --- |")
    for crit in spec["criteria"]:
        shown = ", ".join(crit["cases"]) if crit["cases"] else "see final section"
        w(f"| {cell(crit['ticket'])} | {cell(crit['criterion'])} | {cell(crit['requires'])} | {shown} |")
    w("")

    w("## 2. Results summary\n")
    w("| case | criterion | scenario | HTTP | verdict | evidence |\n| --- | --- | --- | --- | --- | --- |")
    for c in cases:
        w(f"| {c['id']} | {cell(c.get('criterion', ''))} | {cell(c['scenario'])} | {c['response']['status']} | {c['verdict']} | {cell(c.get('evidence', ''))} |")
    w("")

    w("## 3. Full transcript\n")
    for c in cases:
        r, s = c["request"], c["response"]
        w(f"### {c['id']} — {c['scenario']}\n")
        w(f"**Request** `{r['method']} {r['url']}`\n")
        if r.get("headers"):
            w("Headers:\n\n" + fence(r["headers"]) + "\n")
        w("Body:\n\n" + fence(r.get("body")) + "\n")
        w(f"**Response** status `{s['status']}`, latency {s.get('latencyMs', '?')} ms\n")
        w(fence(s.get("body")) + "\n")
        w(f"Verdict: **{c['verdict']}** — {c.get('evidence', '')}\n")

    w("## Non-HTTP criteria\n")
    non = spec.get("nonHttp", [])
    if non:
        w("| ticket | criterion | enforced by |\n| --- | --- | --- |")
        for n in non:
            w(f"| {cell(n['ticket'])} | {cell(n['criterion'])} | {cell(n['enforcedBy'])} |")
    else:
        w("None: every criterion is demonstrated over HTTP.")
    w("")

    text = "\n".join(out)
    if args.out:
        open(args.out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)
    for p in problems:
        print(f"[render-report] PROBLEM: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
