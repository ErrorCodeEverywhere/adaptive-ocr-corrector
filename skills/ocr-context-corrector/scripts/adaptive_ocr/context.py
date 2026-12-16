"""Rank OCR words with local cues and optional project feedback."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sqlite3
import sys

from .word_patterns import WordPatterns
from .engine import apply_guard, read_scores
from .ranking import rank_unresolved
from .semantic import LocalE5, rerank
from .passage import confidence, review_text
from .transfer import Transfer, cue_hits
from .titles import TitleIndex, contains, confirmed_rules, distance, substitutions
from .match_fields import DEFAULT_PAIRS, check_keys, require_list, require_text


DEFAULT_DB = Path.home() / ".local" / "share" / "ocr-context-corrector" / "learning.sqlite3"
SEEDS = {
    "HAM": {"cues": ["火腿", "prosciutto", "cured pork"], "variants": ["HOM"]},
    "FAN": {"cues": ["粉丝", "歌迷", "球迷", "影迷", "歌手的饭", "我是他的饭", "我是她的饭",
                     "fan club", "superfan", "fanbase"],
            "variants": ["FUN"], "exclude": ["粉丝汤", "炒粉丝", "粉丝煲", "凉拌粉丝"]},
    "FUN": {"cues": ["乐趣", "好玩", "玩得开心", "have fun", "enjoyment", "having fun"]},
}


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,79}", value):
        raise ValueError("Use a short lowercase project, engine or occurrence id")
    return value


def strings(items, label, *, required=False):
    values = require_list(items, label, empty=not required)
    return sorted({require_text(x, label).strip() for x in values})


def cues(items, required=False):
    values = strings(items, "cues", required=required)
    if any(len(s) < 2 or len(s) > 64 for s in values):
        raise ValueError("Use distinctive cues of 2 to 64 characters")
    return {s.casefold() for s in values}


def context_text(value):
    if not isinstance(value, str):
        raise ValueError("Context must be a string")
    return value.casefold()


def variants(word):
    """Generate one local glyph edit at a time. No chained substitutions."""
    for a, b in DEFAULT_PAIRS:
        for old, new in ((a, b), (b, a)):
            start = word.find(old)
            while start >= 0:
                yield word[:start] + new + word[start + len(old):]
                start = word.find(old, start + 1)


def vocabulary(terms, locales):
    if not isinstance(terms, dict):
        raise ValueError("terms must map words to cues and optional variants")
    entries = {}
    for word, spec in terms.items():
        require_text(word, "word")
        check_keys(spec, {"cues", "variants", "exclude", "aliases"})
        entries[word] = {"cues": sorted(cues(spec.get("cues"), True)),
                         "aliases": sorted(cues(spec.get("aliases", []))),
                         "exclude": sorted(cues(spec.get("exclude", []))),
                         "variants": strings(spec.get("variants", []), "variants")}
    if locales is not None:
        check_keys(locales, {"target", "translation"})
        target, translation = locales.get("target"), locales.get("translation")
        if not isinstance(target, dict) or not isinstance(translation, dict):
            raise ValueError("Provide two localization maps keyed by string id")
        for key in sorted(target.keys() & translation.keys()):
            word = require_text(target[key], "target")
            hints = cues([translation[key]])
            record = entries.setdefault(word, {"cues": [], "variants": []})
            record["cues"] = sorted(hints.union(record["cues"]))
    return entries


def learn_pairs(history):
    # Count distinct target words, not frames or replays of one observation.
    evidence = defaultdict(set)
    for raw, actual, _ in history:
        if not 3 <= len(actual) <= 64 or len(raw) > 64:
            continue
        if any(c.isspace() for c in raw + actual):
            continue
        # Admit a second isolated edit in a longer word, including a dropped letter.
        if distance(raw, actual) > (20 if len(actual) >= 6 else 10):
            continue
        for pair in substitutions(raw, actual):
            evidence[pair].add(actual.casefold())
    return confirmed_rules(evidence)


def forms_for(word, entry, learned):
    forms = {*entry.get("variants", []), *variants(word)}
    if len(word) >= 3:
        for observed, intended in learned:
            for i, glyph in enumerate(word):
                if glyph == intended:
                    forms.add(word[:i] + observed + word[i + 1:])
    return forms - {word}


def build_index(terms, history, learned):
    # Keep direct feedback cues specific to the observed and confirmed forms.
    index = defaultdict(dict)
    for word, entry in terms.items():
        forms = forms_for(word, entry, learned) | {word}
        for form in forms:
            index[form.casefold()][word] = set(entry["cues"])
    votes = defaultdict(list)
    for raw, actual, hints in history:
        key = raw.casefold()
        index[key].setdefault(actual, set()).update(hints)
        index[actual.casefold()].setdefault(actual, set()).update(hints)
        votes[key].append((actual, set(hints)))
    return index, votes


def is_protected(value):
    return any(c.isdigit() or c in r"\/@:=_" for c in value)


def decide(field, index, votes, terms, transfer=None):
    check_keys(field, {"id", "raw", "context", "protected", "ocr_confidence", "char_confidences"})
    key = slug(field.get("id"))
    raw = require_text(field.get("raw"), "raw")
    text = context_text(field.get("context", ""))
    protected = field.get("protected", False)
    if type(protected) is not bool:
        raise ValueError("protected must be boolean")
    result = {"id": key, "raw": raw, "value": raw, "status": "review", "candidates": []}
    if protected or is_protected(raw):
        result["status"] = "protected"
        return result
    form = raw.casefold()
    choices = dict(index.get(form, {}))
    extra = transfer.extra(form, text) if transfer else {}
    for word in sorted(extra):
        choices.setdefault(word, set(terms[word]["cues"]))
    for word, hints in choices.items():
        matches = cue_hits(text, hints)
        blocked = [cue for cue in terms.get(word, {}).get("exclude", []) if contains(text, cue)]
        if transfer:
            blocked.extend(sorted(transfer.equivalent(terms.get(word, {}).get("exclude", ()), text)))
        if blocked:
            matches.clear()
        count = sum(1 for actual, tags in votes.get(form, []) if actual == word and tags & matches)
        if word.casefold() == form:
            basis = "exact"
        elif count:
            basis = "confirmed"
        elif transfer and (word, form) in transfer.explicit:
            basis = "variant"
        elif word in index.get(form, {}):
            basis = "visual"
        else:
            basis = extra[word]
        # A general shape rule cannot displace an existing project spelling.
        if transfer and form in transfer.known and basis not in ("exact", "variant", "confirmed"):
            continue
        if transfer and basis == "learned-span" and form in votes and not count:
            # A competing confirmation for this exact spelling beats a transfer.
            if transfer.targets[form] != {word}:
                continue
        links = set()
        if transfer and not matches and not blocked and basis != "damaged-span":
            matches = transfer.equivalent(hints, text)
            if matches:
                basis = "alias"
            else:
                matches = transfer.corroborate(form, word, text)
                if matches:
                    basis = "project-pattern"
                else:
                    links = transfer.associated(form, word, text)
                    if links:
                        basis = "shared-cues"
        evidence = {"word": word, "matched": sorted(matches), "confirmations": count,
                    "excluded_by": blocked, "basis": basis}
        if links:
            evidence["shared"] = sorted(links)
        if transfer and basis in ("learned-span", "project-pattern"):
            evidence["distinct_terms"] = transfer.by_shape.get(form, {}).get(word, 0)
            evidence["cue_sets"] = len(transfer.repeats.get((form, word), ()))
        result["candidates"].append(evidence)
    ranked = result["candidates"]
    ranked.sort(key=lambda r: (-len(r["matched"]), -r["confirmations"], r["word"]))
    supported = [row["word"] for row in ranked if row["matched"]]
    if not supported:
        supported = [r["word"] for r in ranked if r.get("shared")]
    if len(supported) == 1:
        word = supported[0]
        best = next(r for r in ranked if r["word"] == word)
        result["basis"] = best["basis"]
        if word.casefold() == form:
            result["status"] = "keep"
        else:
            result.update(status="suggestion", value=word)
    elif not supported and any(row["word"].casefold() == form for row in ranked):
        result["status"] = "keep"
    return result


SCHEMA = (
    "CREATE TABLE IF NOT EXISTS profiles (project TEXT PRIMARY KEY, anchors TEXT, terms TEXT)",
    """CREATE TABLE IF NOT EXISTS events (
        project TEXT, id TEXT, raw TEXT, proposed TEXT, actual TEXT, source TEXT, cues TEXT,
        PRIMARY KEY(project,id))""",
)


def _review_fields(db, data, project, save, report, state, semantic, adaptive, closed_catalog):
    """Build a fresh decision for each input, even on an index cache hit."""
    active, index, votes, transfer, title_index = state
    patterns = getattr(transfer, "patterns", None) if adaptive else None
    if "text" in data:
        def lookup(token, neighbors, scores):
            row = decide({"id": "word", "raw": token, "context": neighbors},
                         index, votes, active, transfer)
            if adaptive:
                rank_unresolved(row, neighbors, active, transfer, scores)
            if patterns:
                patterns.suggest(row, neighbors, closed_catalog)
            rerank(row, neighbors, semantic, active, index, transfer)
            if row["status"] == "suggestion" and is_protected(row["value"]):
                row.update(value=token, status="review", basis="protected-target")
            return row

        report["passage"] = review_text(data, lookup, transfer)
        return report
    seen = set()
    report["fields"] = []
    for field in require_list(data.get("fields", []), "fields", empty=True):
        row = decide(field, index, votes, active, transfer)
        scores = None
        if "ocr_confidence" in field or "char_confidences" in field:
            scores = read_scores(row["raw"], field)
        if title_index is not None:
            title_index.review(row, context_text(field.get("context", "")))
        else:
            nearby = context_text(field.get("context", ""))
            if adaptive:
                rank_unresolved(row, nearby, active, transfer, scores)
            if patterns:
                patterns.suggest(row, nearby, closed_catalog)
            rerank(row, nearby, semantic, active, index, transfer)
        if row["status"] == "suggestion" and is_protected(row["value"]):
            row.update(value=row["raw"], status="review", basis="protected-target")
        if scores is not None:
            apply_guard(row, scores)
        row["confidence"] = confidence(row)
        key = row["id"]
        if key in seen:
            raise ValueError("Use a distinct occurrence id for each field")
        seen.add(key)
        report["fields"].append(row)
        if save and row["status"] != "protected":
            earlier = db.execute("SELECT raw FROM events WHERE project=? AND id=?", (project, key)).fetchone()
            if earlier and earlier[0] != row["raw"]:
                raise ValueError("Occurrence id already used for another raw reading")
            db.execute("INSERT OR IGNORE INTO events(project,id,raw,proposed) VALUES(?,?,?,?)",
                       (project, key, row["raw"], row["value"]))
    return report


def process(db, data, project=None, save=False, inspect=False, *, allow_new=False, confirm_only=False, cache=None, semantic=None, adaptive=True, engine=None, before_write=None, closed_catalog=False):
    if type(closed_catalog) is not bool:
        raise ValueError("closed_catalog must be boolean")
    if type(adaptive) is not bool:
        raise ValueError("adaptive must be boolean")
    text_keys = {"text", "phrases", "protected_spans", "min_confidence", "ocr_tokens"}
    check_keys(data, {"project_context", "anchors", "terms", "locales", "fields",
                      "feedback", "titles", "retract"} | text_keys)
    if "text" in data:
        if save or inspect or data.keys() & {"fields", "titles", "feedback", "retract"}:
            raise ValueError("Passages are read only and cannot be mixed with fields or titles")
    elif data.keys() & text_keys:
        raise ValueError("Passage options require text")
    if project is not None:
        slug(project)
    if engine is not None:
        if project is None:
            raise ValueError("An engine requires an explicit project")
        # Both slugs exclude @. Legacy projects are unchanged and disjoint.
        project = project + "@" + slug(engine)

    def header(count):
        info = {"project": project, "scope": mode, "saved": save, "confirmed": count}
        if engine is not None:
            info.update(project=project.split("@", 1)[0], engine=engine)
        return info

    if (save or inspect) and not project:
        raise ValueError("Specify --project for saving or inspection")
    if ("feedback" in data or "retract" in data) and not save:
        raise ValueError("Feedback requires --save and an explicit project")
    if inspect and (save or data):
        raise ValueError("Inspect one project without inputs or edits")
    if save:
        db.execute("BEGIN IMMEDIATE")
        for statement in SCHEMA:
            db.execute(statement)
        if before_write is not None:
            before_write(db)
    else:
        db.execute("BEGIN")
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profiles'").fetchone()
    mode = "explicit" if project else "unscoped"
    # The schema read above establishes the SQLite snapshot before the
    # version check. Keep one entry per Corrector, never a global cache.
    signature = None
    titles = None
    if "titles" in data:
        titles = tuple(require_text(x, "title") for x in require_list(data["titles"], "titles"))
    if cache is not None and project and not inspect and data.keys() <= ({"fields", "titles"} | text_keys):
        version = db.execute("PRAGMA main.data_version").fetchone()[0]
        signature = (project, version, titles)
        if cache.get("signature") == signature:
            if save and not cache["has_profile"]:
                db.execute("INSERT OR IGNORE INTO profiles VALUES(?, '[]', '{}')", (project,))
            report = header(cache["confirmed"])
            return _review_fields(db, data, project, save, report, cache["state"], semantic, adaptive, closed_catalog)
    if not project and exists:
        text = context_text(data.get("project_context", ""))
        matched = [name for name, words in db.execute("SELECT project, anchors FROM profiles")
                   if "@" not in name and any(contains(text, a) for a in json.loads(words))]
        if len(matched) == 1:
            project, mode = matched[0], "inferred"
        elif matched:
            mode = "ambiguous"
    anchors, terms, profile = [], {}, None
    if exists and project:
        profile = db.execute("SELECT anchors, terms FROM profiles WHERE project=?", (project,)).fetchone()
        if profile:
            anchors, terms = map(json.loads, profile)
    if "anchors" in data:
        anchors = sorted(cues(data["anchors"]))
    terms.update(vocabulary(data.get("terms", {}), data.get("locales")))
    if save and (profile is None or data.keys() & {"anchors", "terms", "locales"}):
        db.execute("INSERT OR REPLACE INTO profiles VALUES(?,?,?)",
                   (project, json.dumps(anchors), json.dumps(terms)))
    changed = set()
    for event_id in require_list(data.get("retract", []), "retract", empty=True):
        key = slug(event_id)
        cursor = db.execute(
            "UPDATE events SET actual=NULL,source=NULL,cues=NULL "
            "WHERE project=? AND id=? AND actual IS NOT NULL", (project, key))
        if cursor.rowcount != 1:
            raise ValueError("Retraction requires a confirmed occurrence in this project")
        changed.add(key)
    for label in require_list(data.get("feedback", []), "feedback", empty=True):
        check_keys(label, {"id", "raw", "actual", "source", "cues"})
        key = slug(label.get("id"))
        if key in changed:
            raise ValueError("Only one feedback action per occurrence is allowed per batch")
        changed.add(key)
        raw = require_text(label.get("raw"), "raw")
        source = label.get("source")
        if source not in ("user", "image"):
            raise ValueError("Feedback requires user or clear image confirmation")
        actual = require_text(label.get("actual"), "actual")
        if is_protected(actual) or is_protected(raw):
            raise ValueError("Protected values cannot become training labels")
        hints = sorted(cues(label.get("cues"), True))
        if allow_new:
            db.execute("INSERT OR IGNORE INTO events(project,id,raw,proposed) VALUES(?,?,?,?)",
                       (project, key, raw, raw))
        # Check and update in the same immediate transaction. Two reviewers
        # must not overwrite one another on retry.
        if confirm_only:
            previous = db.execute("SELECT actual FROM events WHERE project=? AND id=? AND raw=?",
                                  (project, key, raw)).fetchone()
            if previous and previous[0] is not None:
                if previous[0] != actual:
                    raise ValueError("Retract the previous confirmation before changing it")
                continue
        cursor = db.execute("UPDATE events SET actual=?, source=?, cues=? WHERE project=? AND id=? AND raw=?",
                            (actual, source, json.dumps(hints), project, key, raw))
        if cursor.rowcount != 1:
            raise ValueError("Feedback must match an existing project, id and raw reading")
    if save and "fields" not in data and titles is None:
        # With no predictions requested, defer index construction to the next read.
        count = db.execute("SELECT count(*) FROM events WHERE project=? AND actual IS NOT NULL",
                           (project,)).fetchone()[0]
        return dict(header(count), fields=[])
    history = []
    if exists and project:
        history = [(raw, actual, json.loads(tags)) for raw, actual, tags in db.execute(
            "SELECT raw,actual,cues FROM events WHERE project=? AND actual IS NOT NULL", (project,))]
    active = {**SEEDS, **terms}
    learned = learn_pairs(history)
    index, votes = ({}, {}) if "titles" in data else build_index(active, history, learned)
    transfer = None if "titles" in data else Transfer(active, history)
    if transfer is not None and history:
        transfer.patterns = WordPatterns(terms, history, transfer)
    title_index = None
    if titles is not None:
        title_index = TitleIndex(titles, history)
    state = (active, index, votes, transfer, title_index)
    report = header(len(history))
    if signature is not None:
        cache.update(signature=signature, state=state, has_profile=profile is not None,
                     confirmed=len(history))
        return _review_fields(db, data, project, save, report, state, semantic, adaptive, closed_catalog)
    if title_index is not None:
        report["title_patterns"] = {
            "marker": title_index.marker,
            "aliases": [{"part": role, "raw": raw, "actual": sorted(actual)}
                        for (role, raw), actual in sorted(title_index.aliases.items())],
            "pairs": [{"observed": a, "intended": b, "distinct_terms": n}
                      for (a, b), n in sorted(title_index.rules.items())],
        }
    if inspect:
        report["anchors"] = anchors
        report["learned_spans"] = [{"observed": a, "intended": b, "distinct_words": n}
                                   for (a, b), n in sorted(transfer.rules.items())]
        report["learned_pairs"] = [{"observed": a, "intended": b, "distinct_words": n}
                                   for (a, b), n in sorted(learned.items())]
        report["terms"] = {word: {"cues": entry["cues"],
                                  "aliases": entry.get("aliases", []),
                                  "exclude": entry.get("exclude", []),
                                  "variants": sorted(forms_for(word, entry, learned) | transfer.variants[word])}
                           for word, entry in active.items()}
        report["feedback"] = []
        if exists:
            report["feedback"] = [
                {"id": key, "raw": raw, "actual": word, "source": source, "cues": json.loads(tags)}
                for key, raw, word, source, tags in db.execute(
                    "SELECT id,raw,actual,source,cues FROM events WHERE project=? AND actual IS NOT NULL",
                    (project,))]
        report["pending"] = []
        if exists:
            report["pending"] = [dict(zip(("id", "raw", "proposed"), row)) for row in db.execute(
                "SELECT id,raw,proposed FROM events WHERE project=? AND actual IS NULL", (project,))]
        return report
    return _review_fields(db, data, project, save, report, state, semantic, adaptive, closed_catalog)


def run(data, path=DEFAULT_DB, project=None, save=False, inspect=False, *, semantic=None, adaptive=True, engine=None):
    if engine is not None:
        if project is None:
            raise ValueError("An engine requires an explicit project")
        slug(engine)
        slug(project)
    path = Path(path)
    if save and isinstance(data, dict) and "text" in data:
        raise ValueError("Passages cannot be saved")
    if save:
        slug(project)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(path)
    elif path.is_file():
        db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    else:
        db = sqlite3.connect(":memory:")
    try:
        with db:
            return process(db, data, project, save, inspect, semantic=semantic, adaptive=adaptive, engine=engine)
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    from . import __version__
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", nargs="?", help="UTF-8 JSON path, or - for standard input")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Private SQLite file")
    parser.add_argument("--project", help="Stable slug for one project")
    persistence = parser.add_mutually_exclusive_group()
    persistence.add_argument("--save", action="store_true", help="Store this project's terms and occurrences")
    persistence.add_argument("--auto", action="store_true", help="Use the local learning preference")
    parser.add_argument("--inspect", action="store_true", help="Show this project's vocabulary and history")
    parser.add_argument("--semantic-model", type=Path, metavar="DIR",
                        help="Optional verified local E5 folder for word and passage review")
    parser.add_argument("--no-adaptive", action="store_true",
                        help="Disable scoring of unresolved spellings for comparison with 0.7.0")
    parser.add_argument("--engine", help="Keep learning separate inside this project, e.g. tesseract-eng")
    parser.add_argument("--self-test", action="store_true",
                        help="Exercise review and feedback in memory without accessing a user database")
    args = parser.parse_args()
    if args.self_test:
        if len(sys.argv) != 2:
            parser.error("--self-test takes no other arguments")
        from .selftest import check_installation
        try:
            report = check_installation()
        except (RuntimeError, sqlite3.Error, ValueError) as exc:
            parser.error(str(exc))
        print(json.dumps(report, sort_keys=True))
        return
    try:
        if args.inspect:
            if args.input:
                parser.error("--inspect takes no input")
            data = {}
        else:
            if not args.input:
                parser.error("Provide a JSON file or -")
            payload = sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes()
            data = json.loads(payload.decode("utf-8-sig"))
        save = args.save
        if (args.auto and args.project and not args.inspect
                and isinstance(data, dict) and "text" not in data):
            pref = args.db.parent / "preferences.json"
            if pref.is_file():
                config = json.loads(pref.read_text(encoding="utf-8-sig"))
                check_keys(config, {"learning"})
                save = config.get("learning") is True
        matcher = LocalE5(args.semantic_model) if args.semantic_model else None
        result = run(data, args.db, args.project, save, args.inspect,
                     semantic=matcher, adaptive=not args.no_adaptive, engine=args.engine)
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
