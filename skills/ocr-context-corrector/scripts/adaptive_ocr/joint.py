"""Optional cross-check of independent, same-region OCR readings."""
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
import re
import unicodedata

from .routing import as_reading, check_names, collect
from .document import review_document
from .safeguards import changes_meaning, lexicon
from .chinese import HAN, tables, _GUARD

_LATIN = re.compile(r"[A-Za-z]+")
_PRIVATE = re.compile(r"(?:https?://|www\.)\S+|[A-Za-z0-9._+@:/\\-]*[0-9_@:/\\][A-Za-z0-9._+@:/\\-]*")
_SMALL = frozenset("of or for in the to and an on at by is as we".split())
_MAX = 4096


@dataclass(frozen=True)
class JointResult:
    """All offsets refer to the unmodified primary reading."""
    primary: str
    raw: str
    merged: str
    text: str
    readings: dict
    edits: tuple
    disagreements: tuple
    excluded: dict
    failures: dict
    trigger: str
    review: object


def _units(text):
    string = []
    indices = []
    for i,c in enumerate(text):
        unit = unicodedata.normalize("NFKC",c).casefold()
        if len(unit)==1 and (unit.isalnum() or HAN.fullmatch(unit)):
            indices.append(i)
            string.append(unit)
    return ''.join(string), indices


def _matching(a,b):
    """Reject unrelated or badly degraded input. Require stable flanks for a vote."""
    if len(a)<8 or not b or min(len(a),len(b)) < .75*max(len(a),len(b)):
        return None
    if max(len(a),len(b))>_MAX:
        return None
    if a==b:
        return dict(enumerate(range(len(a)))), {}
    triples={a[i:i+3] for i in range(len(a)-2)}
    if sum(b[i:i+3] in triples for i in range(len(b)-2)) < .45*(len(b)-2):
        return None
    matcher=SequenceMatcher(None,a,b,autojunk=False)
    if matcher.ratio()<.82:
        return None
    same={}
    diff={}
    ops=matcher.get_opcodes()
    for k,(tag,i,j,x,y) in enumerate(ops):
        if tag=="equal":
            same.update(zip(range(i,j),range(x,y)))
        elif tag=="replace" and j-i==y-x==1 and 0<k<len(ops)-1:
            left,right=ops[k-1],ops[k+1]
            if (left[0]==right[0]=="equal" and left[2]-left[1]>=3 and right[2]-right[1]>=3):
                diff[i]=b[x]
    return same,diff


def _spans(text,spans):
    out=[]
    for span in spans:
        if (not isinstance(span,(tuple,list)) or len(span)!=2 or
                any(type(i) is not int for i in span) or not 0<=span[0]<span[1]<=len(text)):
            raise ValueError("Use half-open offsets in the primary text")
        out.append(tuple(span))
    return out


def _space_splits(text,a,z,peers,offsets,english):
    """Check spaces only when the peer read the exact same sequence of letters."""
    word=text[a:z]
    if (not 6<=len(word)<=56 or word.casefold() in english or word.isupper()
            or (not word[0].isupper() and not word.islower())):
        return None
    first=offsets.get(a)
    if first is None:
        return None
    votes=defaultdict(list)
    for name,(raw,indices,same) in peers.items():
        origin=same.get(first)
        if origin is None or any(same.get(first+j)!=origin+j for j in range(len(word))):
            continue
        boundaries=[]
        for j in range(1,len(word)):
            gap=raw[indices[origin+j-1]+1:indices[origin+j]]
            if not gap:
                continue
            if not gap.isspace() or len(gap)>2:
                boundaries=[]
                break
            boundaries.append(j)
        if boundaries:
            votes[tuple(boundaries)].append(name)
    splits=[]
    for cuts,names in votes.items():
        if len(cuts)>5:
            continue
        pieces=[word[i:j] for i,j in zip((0,)+cuts,cuts+(len(word),))]
        if any(not (s.lower() in _SMALL or (s.lower() in english and len(s)>=3))
               or s.isupper() for s in pieces):
            continue
        # Two independent engines for lowercase boundaries. One close match
        # can restore missing spaces at unmistakable CamelCase boundaries.
        if len(names)<2 and any(not (word[i-1].islower() and word[i].isupper()) for i in cuts):
            continue
        splits.append((" ".join(pieces),names))
    return splits[0] if len(splits)==1 else None


def _plausible(text,pos,target,english):
    c=text[pos]
    if HAN.fullmatch(c) and HAN.fullmatch(target):
        if target in _GUARD or c in _GUARD:
            return False
        lex,shapes=tables()
        near = c in shapes.get(target,"") or target in shapes.get(c,"")
        l=text[pos-1:pos] if pos else ""
        r=text[pos+1:pos+2]
        def support(ch):
            return max(lex.get(w,0) for w in [l+ch,ch+r] if len(w)==2) if l or r else 0
        old, new = support(c), support(target)
        return ((near and new >= max(100, 5*old))
                or (not old and new >= 1000))
    if not (_LATIN.fullmatch(c) and _LATIN.fullmatch(target)):
        return False
    i=j=pos
    while i>0 and _LATIN.fullmatch(text[i-1]):
        i-=1
    while j<len(text) and _LATIN.fullmatch(text[j]):
        j+=1
    raw=text[i:j]
    fixed=text[i:pos]+target+text[pos+1:j]
    return (4<=len(raw)<=40 and (raw.islower() or raw.istitle())
            and raw.lower() not in english and fixed.lower() in english
            and not changes_meaning(raw.lower(),fixed.lower()))


def _apply(text,edits,protected):
    merged=[]
    last=0
    for e in edits:
        merged.extend([text[last:e["start"]],e["text"]])
        last=e["end"]
    merged.append(text[last:])
    def shifted(pos):
        return pos+sum(len(e["text"])-(e["end"]-e["start"]) for e in edits if e["end"]<=pos)
    return "".join(merged),[(shifted(a),shifted(z)) for a,z in protected]


def review_joint(readings, *, primary, protected_spans=(), **options):
    """Cross-check existing readings of one crop. Options go to review_document."""
    check_names(readings, primary)
    sources={k:as_reading(v) for k,v in readings.items()}
    main=sources[primary]
    text=main.text
    spans=_spans(text,protected_spans)
    locks=spans+[m.span() for m in _PRIVATE.finditer(text)]
    def locked(a,z):
        return any(a<end and start<z for start,end in locks)
    base,indices=_units(text)
    offsets={v:i for i,v in enumerate(indices)}
    peers={}; votes=defaultdict(lambda:defaultdict(list));excluded={}
    for key in sorted(sources):
        if key==primary:
            continue
        raw=sources[key].text
        units,other=_units(raw)
        align=_matching(base,units)
        if align is None:
            excluded[key]="oversize" if max(len(base),len(units))>_MAX else "unaligned"
            continue
        same,diff=align
        peers[key]=(raw,other,same)
        for i,char in diff.items():
            votes[i][char].append(key)
    edits=[]
    if peers:
        english=lexicon()
        for m in _LATIN.finditer(text):
            a,z=m.span()
            if locked(a,z):
                continue
            split=_space_splits(text,a,z,peers,offsets,english)
            if split:
                edits.append(dict(start=a,end=z,raw=m.group(),text=split[0],
                                  basis="spacing",support=split[1]))
        for i,choices in sorted(votes.items()):
            pos=indices[i]
            if locked(pos,pos+1) or len(choices)!=1 or (main.confidence is not None and main.confidence>=.99):
                continue
            target,support=next(iter(choices.items()))
            if (len(support)<2 or len(support)*2<=len(peers) or
                    not _plausible(text,pos,target,english)):
                continue
            edits.append(dict(start=pos,end=pos+1,raw=text[pos],
                              text=target.upper() if text[pos].isupper() else target,
                              basis="consensus",support=support))
    edits.sort(key=lambda e:e["start"])
    unique=[e for i,e in enumerate(edits) if (not i or edits[i-1]["end"]<=e["start"])
            and (i+1==len(edits) or e["end"]<=edits[i+1]["start"])]
    accepted = {e["start"] for e in unique}
    disagreements = []
    for i, choices in sorted(votes.items()):
        pos=indices[i]
        if pos in accepted or locked(pos,pos+1):
            continue
        # Keep the raw character on a tie, and report disputes for review.
        alternatives = {c: tuple(names) for c,names in choices.items()
                        if c.isalpha() and len(names)>=2}
        if alternatives:
            disagreements.append(dict(start=pos,raw=text[pos],alternatives=alternatives))
    merged,shifted=_apply(text,unique,spans)
    report=review_document(merged,protected_spans=shifted,**options)
    return JointResult(primary,text,merged,report.text,sources,tuple(unique),tuple(disagreements),excluded,{},"provided",report)


def recognize_joint(image, engines, *, primary, strategy="selective", **options):
    """Run caller-provided local engine callbacks, then return an audited preview."""
    from dataclasses import replace
    readings,failures,reason=collect(image,engines,primary=primary,strategy=strategy)
    result=review_joint(readings,primary=primary,**options)
    return replace(result, failures=failures, trigger=reason or "primary-only")
