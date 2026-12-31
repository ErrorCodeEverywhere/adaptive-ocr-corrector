"""Conservative, read-only English checks on one frozen text snapshot."""
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
import builtins
import keyword
import re

from .document import _inflected
from .passage import tokenize
from .safeguards import changes_meaning, lexicon


@dataclass(frozen=True)
class Finding:
    start: int
    end: int
    raw: str
    proposed: str
    status: str
    reason: str
    evidence: tuple = ()


@dataclass(frozen=True)
class EnglishResult:
    raw: str
    text: str
    findings: tuple
    masks: int = 0


# Cue sets are local to the sentence. They never certify a real-word swap.
_CUES = {
    "package": "module import directory installed installer package packages",
    "import": "from module statement statements package loader name",
    "filename": "path directory file extension relative absolute suffix",
    "path": "directory file absolute relative folder link",
    "variable": "scope local global name value token",
    "single": "one once token multiple instance character string",
    "event": "loop callback handler handlers event queue",
    "loop": "event running asyncio current iterator iteration",
    "process": "processes parent child subprocess thread executing",
    "thread": "threads lock event running start process main",
    "string": "characters format value bytes unicode text",
    "value": "argument attribute parameter returns default key",
    "integer": "positive value int negative number float",
    "exception": "raise raises error handler caught failed",
    "regular": "expression expressions pattern match",
    "argument": "name value list specified package parameter keyword function optional arguments positional passed accepts",
    "callback": "function callable called invoke registered error return result",
    "error": "exception raise raises callback message occurred handling errors",
    "empty": "list string set directory queue sequence return returns",
    "timeout": "seconds wait expires block parameter optional positive blocking",
    "block": "timeout blocking parameter queue true false",
    "false": "boolean bool flag default true parameter block",
    "true": "boolean bool flag default false parameter block",
    "open": "file mode stream read write close",
    "file": "directory path read write open filesystem",
    "filesystem": "path file directory attribute folder disk",
    "stream": "output input file read write binary text",
    "format": "string template formatting value specification",
    "encoding": "text file bytes unicode decode errors",
    "compression": "compressed archive zip method algorithm",
    "function": "returns arguments callable parameter calls",
    "method": "class instance object returns call",
    "return": "value function result exception",
    "object": "instance class method attribute",
    "module": "import package library provides",
    "default": "optional parameter value argument option",
    "model": "training models language predict data",
    "sample": "data analysis size population samples",
    "results": "analysis study experiment showed indicate",
    "temperature": "heat thermal measured air surface",
    "pressure": "temperature air gas measured volume",
    "given": "value parameter specified file argument",
    "fan": "singer artist band celebrity concert fans",
    "ham": "pork cured sandwich smoked sliced",
}
_DEFAULT = {k: frozenset(v.split()) for k,v in _CUES.items()}
_EXCEPTIONS = frozenset(n for n in dir(builtins) if n.endswith(("Error", "Warning", "Exception")))
_REALS = {"fun":"fan", "hom":"ham", "fake":"false"}
_KEEP = frozenset(dir(builtins)) | frozenset(keyword.kwlist) | frozenset(
    "asyncio enum dataclass traceback configparser pathlib csv json regex html http sqlite "
    "numpy pandas pytest struct gzip xml urllib pytest kwargs argv stderr stdin stdout".split())
_PAIRS = ("rn m", "cl d", "vv w", "n m", "i l", "c e", "q g", "a o", "u v",
          "b h", "f l", "v w", "t f", "s e", "r m", "o e", "h n", "s z", "l t", "a e")
_PAIRS = tuple((a,b) for pair in _PAIRS for x,y in [pair.split()] for a,b in ((x,y),(y,x)))
_WORD = re.compile(r"[A-Za-z]{2,42}")
_BREAK = re.compile(r"[.!?;:\t]| {2,}|\n\s*\n")
_LITERAL = re.compile(r"\x60[^\x60\n]*\x60|https?://\S+|\S+@\S+|\b[\w-]+(?:\.[\w-]+)+\b")


def _alternates(word):
    for a,b in _PAIRS:
        pos = word.find(a)
        while pos != -1:
            yield word[:pos]+b+word[pos+len(a):]
            pos = word.find(a,pos+1)
    for i,c in enumerate(word):
        yield word[:i]+c+word[i:]
        if i and word[i-1] == c:
            yield word[:i]+word[i+1:]


def _context_terms(extra):
    data = dict(_DEFAULT)
    if extra is not None:
        if not isinstance(extra, dict):
            raise ValueError("Expected a mapping of English words to cue lists")
        for word, cues in extra.items():
            if (not isinstance(word,str) or not _WORD.fullmatch(word)
                    or not isinstance(cues, (tuple,list,set,frozenset)) or not cues
                    or any(not isinstance(c,str) or not _WORD.fullmatch(c) for c in cues)):
                raise ValueError("Use English words with nonempty lists of cue words")
            data[word.lower()] = frozenset(c.lower() for c in cues)
    return data


def _segments(text, spans):
    protected = list(spans)
    protected.extend(m.span() for m in _LITERAL.finditer(text))
    seq = []
    for t in tokenize(text,protected):
        blocked = t.blocked or not _WORD.fullmatch(t.value)
        if blocked or (seq and _BREAK.search(text[seq[-1].end:t.start])):
            if seq:
                yield seq
                seq = []
        if not blocked:
            seq.append(t)
    if seq:
        yield seq


def _paragraph_terms(text, spans):
    # A clean longer spelling elsewhere in the paragraph can corroborate
    # a local typo. Never pool observations across a privacy boundary.
    groups = {}
    counts = Counter()
    previous = 0
    for token in tokenize(text, list(spans)+[m.span() for m in _LITERAL.finditer(text)]):
        if token.blocked or re.search(r"\n\s*\n|\t| {2,}", text[previous:token.start]):
            counts = Counter()
        previous = token.end
        if token.blocked or not _WORD.fullmatch(token.value):
            continue
        counts[token.value.lower()] += 1
        groups[token.start] = counts
    return groups


def retry_safe(before, after):
    """Veto losses of protected tokens or a plausible word on a weak reread."""
    split = lambda t: re.findall(r"[\w./:@\\-]+", t.casefold())
    a,b = split(before), split(after)
    if not a or not b:
        return False
    lex = lexicon()
    for op,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if any(any(c.isdigit() or c in r"/\@_:" for c in word) for word in a[i:j]+b[k:l]):
            return False
        if any(w.strip(".") in lex or w.strip(".") in _KEEP for w in a[i:j]):
            return False
    return True


def review_english(text, *, protected_spans=(), terms=None, predictor=None, max_masks=8):
    """Use sentence cues, repeated spellings and optional local masked predictions.

    Only a supported nonword may enter the preview. Real-word alternatives
    remain review questions. All offsets refer to the original text.
    """
    if not isinstance(text,str) or type(max_masks) is not int or max_masks < 0:
        raise ValueError("Supply text and a nonnegative mask budget")
    cues = _context_terms(terms)
    lex = lexicon()
    findings = []
    masks = 0
    protected_spans = tuple(protected_spans)
    paragraphs = _paragraph_terms(text,protected_spans)
    for seq in _segments(text,protected_spans):
        forms = [x.value.lower() for x in seq]
        counts = Counter(forms)
        for i, token in enumerate(seq):
            word = forms[i]
            raw = token.value
            paragraph = paragraphs.get(token.start,{})
            if (raw.endswith(("Error","Warning","Exception")) and raw not in _EXCEPTIONS
                    and {"raise","raises","raised","exception","catch","except"}.intersection(forms[max(0,i-4):i])):
                variants = set(_alternates(word))
                possible = [name for name in _EXCEPTIONS if name.lower() in variants]
                if len(possible)==1:
                    findings.append(Finding(token.start,token.end,raw,possible[0],"review","exception-name"))
                continue
            real = word in lex or word in _KEEP or word in _REALS
            if (word in _KEEP or (real and word not in _REALS)
                    or (not real and (len(word)<4 or len(word)>26 or not raw.islower()
                                     or word in cues or _inflected(word,lex)))):
                continue
            left = forms[max(0,i-8):i]
            right = forms[i+1:i+9]
            nearby = set(left+right)
            if not nearby and len(paragraph)<2:
                continue
            options = {_REALS[word]} if real else set(_alternates(word))
            choices = {}
            for target in sorted(options):
                if changes_meaning(word,target):
                    continue
                evidence = tuple(sorted(nearby.intersection(cues.get(target, ()))))
                if evidence:
                    choices[target] = ("sentence-cue",evidence)
                elif (not real and len(target)>=6 and target in paragraph and
                      (target in cues or target in lex) and paragraph[target] >= paragraph[word]):
                    choices[target] = ("paragraph-spelling",(target,))
                elif not real and target in nearby and (target in lex or target in cues) and len(target)>=5:
                    if counts[target] >= 2 or (counts[word]==1 and len(target)>=6):
                        choices[target] = ("local-spelling",(target,))
            if real:
                if word == "fun" and ({"having","have","much","enjoy","great"} & nearby):
                    continue
                if word == "fake" and not ("boolean" in nearby or "bool" in nearby
                        or ("true" in nearby and {"flag","block","parameter"} & nearby)):
                    continue
            if not real and predictor is not None and masks < max_masks and len(nearby)>=3:
                candidates = {v for v in options if (v in lex or v in cues) and not changes_meaning(word,v)}
                if candidates:
                    masks += 1
                    ranked = dict(predictor.predict(left,right))
                    top = sorted(((ranked.get(v,0),v) for v in candidates),reverse=True)
                    weight, best = top[0]
                    rival = max(ranked.get(word,0), top[1][0] if len(top)>1 else 0)
                    if weight >= .08 and weight > 8*rival and len(best)>=5:
                        choices.setdefault(best, ("masked-context",(round(float(weight),5),)))
            if not choices:
                continue
            if len(choices) > 1:
                findings.append(Finding(token.start,token.end,raw,raw,"review","conflict",tuple(choices)))
                continue
            target,(reason,evidence) = next(iter(choices.items()))
            if raw.isupper():
                target = target.upper()
            elif raw.istitle():
                target = target.title()
            findings.append(Finding(token.start,token.end,raw,target,
                                    "review" if real else "suggestion",reason,evidence))
    parts = []
    end = 0
    for f in findings:
        if f.status == "suggestion":
            parts.extend((text[end:f.start],f.proposed))
            end = f.end
    return EnglishResult(text,"".join(parts)+text[end:],tuple(findings),masks)
