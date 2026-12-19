import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "agent-kit" / "model"
MANIFEST_PATH = ROOT / "agent-kit" / "manifest.tsv"
PROFILES = ("compose-app", "terraform", "library", "node", "python", "php", "plain")
LANGUAGES = ("nestjs-typescript", "typescript", "python", "php", "none")
KINDS = ("skill", "instruction", "agent", "hook")


def load_model(name):
    with (MODEL_DIR / f"{name}.json").open(encoding="utf-8") as handle:
        return json.load(handle)


def load_manifest():
    rows = []
    with MANIFEST_PATH.open(encoding="utf-8", newline="") as handle:
        for row in csv.reader(handle, delimiter="\t"):
            if not row or row[0].startswith("#"):
                continue
            rows.append({
                "source": row[0],
                "kind": row[1],
                "id": manifest_id(row[1], row[0]),
                "filters": row[3].split(","),
            })
    return rows


def manifest_id(kind, source):
    suffixes = {
        "skill": "",
        "instruction": ".instructions.md",
        "agent": ".agent.md",
        "hook": ".json",
    }
    name = Path(source).name
    suffix = suffixes[kind]
    return name[:-len(suffix)] if suffix else name


def matches_filters(filters, profile, language):
    for token in filters:
        if token == "*" or token == profile or token == f"lang:{language}":
            return True
    return False


def selected_ids(items, profile, language, kinds):
    return {
        kind: sorted(
            item["id"]
            for item in items
            if item["kind"] == kind and matches_filters(item["filters"], profile, language)
        )
        for kind in kinds
    }


def extract_agent_body(raw):
    if not raw.startswith(b"---\n"):
        raise AssertionError("agent file has no opening frontmatter delimiter")
    end = raw.find(b"\n---\n", 4)
    if end < 0:
        raise AssertionError("agent file has no closing frontmatter delimiter")
    return raw[end + 5:]


def frontmatter_value(raw, key):
    text = raw.decode("utf-8")
    for line in text.splitlines():
        if line.startswith(f"{key}:"):
            value = line.split(":", 1)[1].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                return value[1:-1]
            return value
    raise AssertionError(f"frontmatter key {key!r} is missing")
