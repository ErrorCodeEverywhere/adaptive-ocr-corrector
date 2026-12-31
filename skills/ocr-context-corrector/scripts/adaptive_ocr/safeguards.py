"""Word integrity checks. No reference text, image quality flags or automatic labels."""
from functools import lru_cache
from importlib.resources import files
import re

ALPHA = re.compile(r"[a-z]{2,40}")
PREFIXES = ("un", "non", "dis", "in", "im", "ir", "il", "mis")
SUFFIXES = ("", "s", "es", "d", "ed", "ing", "er", "est", "ier", "iest", "ies", "ied")
LEADING = ("of", "the", "and", "for", "with", "from", "into", "between", "during", "through")
HYPHENS = "-\u00ad\u2010"


@lru_cache(maxsize=1)
def lexicon():
    return frozenset(files(__package__).joinpath("english.txt").read_text("ascii").splitlines())


def changes_meaning(a, b):
    """Return a reason to abstain when a small edit changes grammatical meaning."""
    if a == b:
        return None
    short, long = sorted((a, b), key=len)
    if any(long == prefix + short for prefix in PREFIXES):
        return "polarity"
    # A common dropped e in a past-tense ending is a spelling error.
    if a.endswith("d") and b == a[:-1] + "ed" and a not in lexicon():
        return None
    stem = 0
    for x, y in zip(a, b):
        if x != y:
            break
        stem += 1
    for n in range(stem, max(2, stem-3), -1):
        endings = ("", "e", "y") + SUFFIXES
        if a[n:] in endings and b[n:] in endings:
            return "inflection"
    return None


def risk_level(verified, rejected):
    if type(verified) is not int or type(rejected) is not int or not 0 <= rejected <= verified:
        raise ValueError("Invalid verified proposal counts")
    if verified < 8:
        return 1.0
    # Increase the margin only for independently checked prior suggestions.
    return 1.0 + min(2.0, max(0.0, (rejected / verified - .05) * 8))


def outcomes(ocr):
    """0.9.0 adapter. Only confirmed, changed readings count, never model guesses."""
    key = ocr.project if ocr.engine is None else ocr.project + "@" + ocr.engine
    return ocr._db.execute(
        "SELECT count(*), coalesce(sum(actual<>proposed),0) FROM events "
        "WHERE project=? AND actual IS NOT NULL AND proposed<>raw", (key,)
    ).fetchone() if ocr._db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'"
    ).fetchone() else (0, 0)


def boundary(fields, i):
    """Never independently rewrite the second half of a hyphenated word."""
    return (i > 0 and fields[i-1][0].endswith(tuple(HYPHENS))
            and fields[i-1][0][:-1].isalpha() and fields[i][0].isalpha())


def block_risk(fields, known, english):
    """Use independent spellings in this segment, never another block in the batch."""
    usable = missing = 0
    for i, (_, word, _) in enumerate(fields):
        if len(word) < 3 or not ALPHA.fullmatch(word) or boundary(fields, i):
            continue
        usable += 1
        missing += word not in known and word not in english
    return missing >= 2 and missing / max(1, usable) >= .10


def split_word(raw, known, english, learned=(), phrases=()):
    """Recover a unique function-word boundary. Preserve all letters and casing."""
    word = raw.casefold()
    if (not raw.isascii() or not raw.isalpha() or len(word) < 5 or word in known
            or word in english or not (raw.islower() or raw.istitle())):
        return None
    explicit = {len(a) for a, b in phrases if a + b == word}
    if len(explicit) == 1:
        cut = next(iter(explicit))
        return raw[:cut] + " " + raw[cut:]
    if explicit:
        return None
    options = []
    for prefix in LEADING:
        if not word.startswith(prefix):
            continue
        rest = word[len(prefix):]
        if len(rest) >= 3 and rest in english and (prefix in learned or rest in known or rest in LEADING or rest in {"this", "that", "how", "what", "where", "why"}):
            options.append(raw[:len(prefix)] + " " + raw[len(prefix):])
    return options[0] if len(options) == 1 else None


def reflow(blocks, readings):
    """Return separate reading-order tokens for explicitly marked line wraps."""
    index = 0
    result = []
    for block in blocks:
        output = []
        for i, field in enumerate(block):
            if index >= len(readings):
                raise ValueError("Missing readings")
            row = readings[index]
            if row.raw != field["raw"]:
                raise ValueError("Readings must align to the original fields")
            if (i and block[i-1].get("line_break") is True and row.basis == "word-boundary"
                    and row.evidence.get("joined") and readings[index-1].status != "protected"):
                output[-1] = row.evidence["joined"]
            else:
                output.extend(row.text.split())
            index += 1
        result.append(output)
    if index != len(readings):
        raise ValueError("Unexpected extra readings")
    return result
