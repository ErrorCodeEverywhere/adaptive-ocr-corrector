"""Find visually plausible catalog entries. Never edit the source text."""

import argparse
import json
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path


DEFAULT_PAIRS = [
    ["O", "0"], ["o", "0"], ["I", "1"], ["l", "1"], ["I", "l"],
    ["S", "5"], ["B", "8"], ["Z", "2"], ["rn", "m"], ["cl", "d"],
    ["vv", "w"], ["木几", "机"], ["纟充", "统"], ["亻本", "体"],
]


def require_list(value, label, *, empty=False):
    if not isinstance(value, list) or (not empty and not value):
        raise ValueError(f"{label} must be a list" + ("" if empty else " with entries"))
    return value


def check_keys(obj, allowed):
    if not isinstance(obj, dict) or obj.keys() - allowed:
        raise ValueError("Expected an object with keys from " + ", ".join(sorted(allowed)))


def require_text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise ValueError(f"{label} must be a nonblank string of up to 256 characters")
    return value


def make_rules(pairs):
    rules = defaultdict(set)
    for pair in require_list(pairs, "pairs", empty=True):
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("Each pair must contain two strings")
        a, b = (require_text(s, "pair member") for s in pair)
        if a == b:
            raise ValueError("Pair members must differ")
        rules[a[0]].add((a, b))
        rules[b[0]].add((b, a))
    return rules


def lookup_text(text, join_han):
    """Optionally drop ASCII spaces between adjacent Han ideographs in OCR only."""
    if not join_han:
        return text

    def han(char):
        return unicodedata.name(char, "").startswith("CJK UNIFIED IDEOGRAPH-")

    result = []
    spaces = ""
    for char in text:
        if char == " ":
            spaces += char
            continue
        if spaces and not (result and han(result[-1]) and han(char)):
            result.append(spaces)
        result.append(char)
        spaces = ""
    return "".join(result) + spaces


def plausible(raw, target, rules, budget):
    """Align literal spans and whole glyph pairs. Never edit a replacement again."""
    pending = [(0, 0, budget)]
    seen = set()
    while pending:
        i, j, left = pending.pop()
        if (i, j, left) in seen:
            continue
        seen.add((i, j, left))
        if raw[i:] == target[j:]:
            return True
        if not left or i == len(raw) or j == len(target):
            continue
        if raw[i] == target[j]:
            pending.append((i + 1, j + 1, left))
        for a, b in rules.get(raw[i], ()):
            if raw.startswith(a, i) and target.startswith(b, j):
                pending.append((i + len(a), j + len(b), left - 1))
    return False


def match(data):
    check_keys(data, {"catalog", "fields", "pairs", "max_edits", "join_han"})
    join_han = data.get("join_han", False)
    if not isinstance(join_han, bool):
        raise ValueError("join_han must be true or false")
    catalog = {require_text(s, "catalog entry")
               for s in require_list(data.get("catalog"), "catalog")}
    rules = make_rules(data.get("pairs", DEFAULT_PAIRS))
    budget = data.get("max_edits", 1)
    if type(budget) is not int or budget not in (0, 1, 2, 3):
        raise ValueError("max_edits must be 0, 1, 2 or 3")
    results = []
    ids = set()
    for field in require_list(data.get("fields"), "fields"):
        check_keys(field, {"id", "raw", "reads"})
        key = require_text(field.get("id"), "id")
        if key in ids:
            raise ValueError("Duplicate field id")
        ids.add(key)
        raw = require_text(field.get("raw"), "raw")
        reads = require_list(field.get("reads", []), "reads", empty=True)
        evidence = []
        shared = None
        for value in [raw, *reads]:
            require_text(value, "reading")
            key_text = lookup_text(value, join_han)
            hits = {value} if value in catalog else {
                item for item in catalog if plausible(key_text, item, rules, budget)
            }
            shared = hits if shared is None else shared & hits
            row = {"text": value, "candidates": sorted(hits)}
            if value not in catalog and key_text != value:
                row["lookup"] = key_text
            evidence.append(row)
        if all(not row["candidates"] for row in evidence):
            status = "unmatched"
        elif not shared:
            status = "conflict"
        elif len(shared) > 1:
            status = "ambiguous"
        elif all(row["text"] == raw for row in evidence) and raw in catalog:
            status = "exact"
        else:
            status = "suggestion"
        results.append({"id": key, "raw": raw, "status": status,
                        "candidates": sorted(shared), "evidence": evidence})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from . import __version__
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON with catalog and fields")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
        results = match(data)
        sys.stdout.buffer.write((json.dumps(results, ensure_ascii=False, indent=2) + "\n").encode())
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
