"""Stateless Chinese and mixed OCR review. Coordinates refer to the input."""
from collections import Counter, defaultdict
from functools import lru_cache
from importlib.resources import files
from math import log, ceil
import re

from .engine import read_scores
from .match_fields import check_keys
from .passage import tokenize
from .sentence_first import Reading
from .safeguards import lexicon

HAN = re.compile(r"[\u3400-\u9fff]")
_LATIN = re.compile(r"[A-Za-z]+")
_GROUPS = ("未末", "已己巳", "土士", "日目曰", "人入大", "玉王主", "字宇", "千干于", "在左",
           "模摸横", "型形", "已以", "问间闯", "中申", "理里", "晴清请情睛精", "收改",
           "术木", "法泛", "器嚣", "贝见", "力方万", "问闰", "与写", "考老", "扌才",
           "作做", "他地她", "析折", "识织", "休体", "上土", "因困", "开井", "祉社",
           "科料", "数散", "络洛", "段设", "谈淡", "村材", "可司", "几儿", "微徽",
           "失先", "由甲", "记纪", "面而", "认队", "查査", "错借", "间问", "没设")
_GUARD = frozenset("〇零一二三四五六七八九十百千万亿两正负非不无否未勿莫禁有没能须应需将可且本的了和在是与为及或之对等也都而又被把这那更最第年月日元")
_IDENTIFIER = re.compile(r"(?:https?://|www\.)[^\s，。！？；]+|[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+|"
                         r"[A-Za-z0-9._/\\:+#@-]*[0-9_/@\\:#][A-Za-z0-9._/\\:+#@-]*")
_CAP = re.compile(r"[A-Z]+(?=[A-Z][a-z]|$)|[A-Z]?[a-z]+")
_SHORT = frozenset("to for the of in and at on by a an or as is it".split())


@lru_cache(maxsize=1)
def tables():
    root = files(__package__)
    lex = {}
    for line in root.joinpath("han-terms.txt").read_text("utf8").splitlines():
        w, count = line.split()
        lex[w] = int(count)
    shapes = {s[0]: s[1:] for s in root.joinpath("han-shapes.txt").read_text("utf8").splitlines()}
    for group in _GROUPS:
        for c in group:
            shapes[c] = "".join(dict.fromkeys(group.replace(c, "") + shapes.get(c, "")))
    return lex, shapes


def _segment(text, lex):
    """Maximum log-frequency path, allowing a single unknown character."""
    n = len(text)
    dp = [0.0] + [float("-inf")]*n
    prev = [0]*(n+1)
    for i in range(n):
        for j in range(i+1, min(i+6, n)+1):
            freq = lex.get(text[i:j], 0)
            if j > i+1 and not freq:
                continue
            s = dp[i] + log(max(1, freq)) - 17.9
            if s > dp[j]:
                dp[j], prev[j] = s, i
    parts = []
    while n:
        i = prev[n]
        parts.append((i, n))
        n = i
    return parts[::-1]


def segment_chinese(text):
    """Return dictionary segments of Han runs for inspection. Ignore non-Han spans."""
    lex, _ = tables()
    return tuple(s[a:b] for s in re.findall(r"[\u3400-\u9fff]+", text)
                 for a,b in _segment(s,lex))


def _ngrams(s, i, c):
    for n in (2, 3, 4):
        for j in range(max(0,i+1-n), min(i+1,len(s)-n+1)):
            yield s[j:i]+c+s[i+1:j+n]


def _word(s, i, c, lex, seen):
    best = (0, "", 0, 0)
    for w in _ngrams(s,i,c):
        freq = lex.get(w,0)
        count = seen.get(w,0)
        if freq or count:
            score = log(1+freq) + 2*(len(w)-2) + min(count,3)*2
            best = max(best, (score,w,freq,count))
    return best


def _split_latin(word, english, acronyms):
    """Only split complete lexical units. Lowercase brands and identifiers abstain."""
    if not 6 <= len(word) <= 64 or word.casefold() in english or word.isupper():
        return None
    parts = _CAP.findall(word)
    if not 2 <= len(parts) <= 7 or "".join(parts) != word or not word[0].isupper():
        return None
    if any((s.isupper() and (len(s)<3 or acronyms[s]<2)) or
           (not s.isupper() and (s.lower() not in english or (len(s)<3 and s.lower() not in _SHORT)))
           for s in parts):
        return None
    if not any(len(w)>=4 and not w.isupper() for w in parts):
        return None
    return parts


def _read_input(document, spans):
    """Yield (source, fields) per block. Each field retains character offsets."""
    if isinstance(document, str):
        # Validate even empty text and retain exact protection boundaries.
        if spans:
            list(tokenize(document, spans))
        fields=[]
        for m in re.finditer(r"\S+", document):
            fields.append((m.start(), m.end(), {}, None))
        yield document, fields
        return
    if spans:
        raise ValueError("Use protected fields with structured input")
    if not isinstance(document, (list,tuple)):
        raise ValueError("Expected text or a list of token blocks")
    for block in document:
        if not isinstance(block, (list,tuple)):
            raise ValueError("Expected a token block")
        fields=[]; values=[]; start=0
        for f in block:
            check_keys(f, {"raw","ocr_confidence","char_confidences","protected","end","line_break"})
            raw=f.get("raw")
            if not isinstance(raw,str) or not raw or any(c.isspace() for c in raw) or len(raw)>256:
                raise ValueError("Expected one nonempty token of at most 256 characters")
            if any(type(f.get(k,False)) is not bool for k in ("protected","end","line_break")):
                raise ValueError("Boundary flags must be boolean")
            fields.append((start,start+len(raw),f,read_scores(raw,f)))
            values.extend((raw,"\t" if f.get("end") else "\n" if f.get("line_break") else " "))
            start+=len(raw)+1
        yield "".join(values), fields


def review_chinese(document, *, protected_spans, use_document, model, mode, max_masks):
    lex, shapes = tables()
    english=lexicon()
    source=list(_read_input(document,protected_spans))
    han_runs=[]; latin=[]; edits=defaultdict(list)
    seen=Counter();observed=Counter();acronyms=Counter();support=defaultdict(list)
    blocked=[]; conf=[]
    for b,(text,fields) in enumerate(source):
        ban=bytearray(len(text)); scores={}
        for a,z in protected_spans:
            ban[a:z]=b"\1"*(z-a)
        for m in _IDENTIFIER.finditer(text):
            ban[m.start():m.end()]=b"\1"*len(m.group())
        for start,end,f,values in fields:
            if f.get("protected"):
                ban[start:end]=b"\1"*(end-start)
            if values:
                w,chars=values
                for j in range(start,end):
                    c=chars[j-start] if chars else None
                    levels=[v for v in (w,c) if v is not None]
                    if levels:scores[j]=min(levels)
        blocked.append(ban);conf.append(scores)
        for m in _LATIN.finditer(text):
            a,z=m.span()
            if any(ban[a:z]) or any(scores.get(j,0)>=.90 for j in range(a,z)):continue
            if m.group().isupper() and len(m.group())>=2:acronyms[m.group()]+=1
            latin.append((b,a,z,m.group()))
        run=[]
        for pos,char in enumerate(text):
            if not ban[pos] and HAN.fullmatch(char):
                run.append(pos)
            elif run and (ban[pos] or char not in " \u3000"):
                han_runs.append((b,run));run=[]
        if run:han_runs.append((b,run))
    index=[]
    if not use_document:acronyms.clear()
    for b,locs in han_runs:
        text=source[b][0]
        s="".join(text[i] for i in locs)
        cuts=_segment(s,lex)
        strength=[0]*len(s)
        for a,z in cuts:
            if z-a>=2:
                strength[a:z]=[lex[s[a:z]]]*(z-a)
        index.append((b,locs,s,strength))
        if use_document:
            for i in range(len(s)):
                for n in (2,3,4):
                    if i+n>len(s):break
                    if any(conf[b].get(j,1)<.8 for j in locs[i:i+n]):continue
                    term=s[i:i+n]
                    context=(s[max(0,i-2):i],s[i+n:i+n+2])
                    if context not in support[term] and len(support[term])<4:
                        support[term].append(context)
                        observed[term]+=1
    if use_document:
        seen.update({w:n for w,n in observed.items() if w in lex or n>=2})
    surfaces = Counter(w for _,_,_,w in latin) if use_document else Counter()
    for b,a,z,w in latin:
        # A repeated mixed-case name with an acronym suffix is often one identifier.
        if (surfaces[w] > 1 and w[-2:].isupper()) or (a and source[b][0][a-1] in "_/\\@"):
            continue
        parts=_split_latin(w,english,acronyms)
        if parts:
            edits[b].append(dict(start=a,end=z,raw=w,text=' '.join(parts),basis="latin-boundary"))
    pending=[]
    pairs=defaultdict(lambda: defaultdict(set))
    # Gather independently attested source/target pairs. Never index a suggested word.
    if use_document:
        for _,_,s,strength in index:
            for i,raw in enumerate(s):
                if raw in _GUARD or strength[i] >= 35:
                    continue
                for c in shapes.get(raw,"")[:5]:
                    if c in _GUARD:
                        continue
                    for w in _ngrams(s,i,c):
                        if seen.get(w,0) and lex.get(w,0)>=100:
                            pairs[raw][c].add(w)
    transfer={raw:next(iter(targets)) for raw,targets in pairs.items()
              if len(targets)==1 and len(next(iter(targets.values())))>=2}
    for b,locs,s,strength in index:
        if len(s)<2:continue
        for i,raw in enumerate(s):
            pos=locs[i]
            if raw in _GUARD or conf[b].get(pos,0)>=.90 or strength[i]>=35:
                continue
            own=max((lex.get(w,0) for w in _ngrams(s,i,raw)),default=0)
            if own>=120:continue
            if any(seen.get(w,0)>=2 and len(w)>=3 for w in _ngrams(s,i,raw)):continue
            options=[]
            for j,c in enumerate(shapes.get(raw,"")):
                if c in _GUARD or c==raw:continue
                score,w,freq,n=_word(s,i,c,lex,seen)
                if not w or not freq:continue
                score+=max(0,3-j)*.55
                options.append((score,c,w,freq,n,j))
            options.sort(reverse=True)
            top=options[0] if options else None
            uncommon=lex.get(raw,0)<80
            if top and not own and not strength[i]:
                score,c,w,freq,n,rank=top
                margin=score-options[1][0] if len(options)>1 else score
                doc_ok=n>=2 or (n>=1 and len(w)>=3)
                strong=(rank<3 and uncommon and freq>=1200 and len(w)>=2)
                reuse = transfer.get(raw)==c and rank<5 and freq>=250
                if margin>=2.0 and ((doc_ok and (uncommon or rank<4)) or strong or reuse):
                    reason = "han-document" if doc_ok else "han-transfer" if reuse else "han-visual"
                    edits[b].append(dict(start=pos,end=pos+1,raw=raw,text=c,basis=reason,
                                         term=w,occurrences=n,shape_rank=rank+1))
                    continue
            if model is None or mode=="light" or len(s)<4:continue
            if not (uncommon or top or (not own and lex.get(raw,0)<1000)):continue
            priority=4*int(uncommon)+2*int(not own)+int(not strength[i])
            if top:
                priority+=min(5,top[0]/2)+min(3,top[4])
            pending.append((-priority,b,pos,i,s,own,uncommon))
    limit=max_masks if max_masks is not None else (min(128,ceil(sum(len(s) for _,_,s,_ in index)/16)) if mode=="balanced" else len(pending))
    used=0
    for _,b,pos,i,s,own,uncommon in sorted(pending)[:limit]:
        raw=s[i]
        used+=1
        res=model.predict_char(s[max(0,i-16):i],raw,s[i+1:i+17])
        if not res:continue
        c,weight,base=res
        if c==raw or not HAN.fullmatch(c) or c in _GUARD:continue
        near=c in shapes.get(raw,"") or raw in shapes.get(c,"")
        score,w,freq,n=_word(s,i,c,lex,seen)
        if not freq and n<2:continue
        if own and freq<10*own and not near:continue
        if not (near or n or uncommon or (not own and freq>=100)):continue
        if not near and not uncommon and n<2 and weight<.99:continue
        threshold=.65 if near or n>=2 else .93 if n else .985
        if weight<threshold or (base is not None and weight<max(30*base,.01)):continue
        edits[b].append(dict(start=pos,end=pos+1,raw=raw,text=c,basis="han-context",term=w,
                             occurrences=n,visual=near,weight=round(weight,5),
                             original_weight=round(base,5) if base is not None else None))
    rows=[];blocks=[];rendered=None
    for b,(text,fields) in enumerate(source):
        proposals=sorted(edits[b],key=lambda e:e["start"])
        accepted=[]
        for i,e in enumerate(proposals):
            # Never chain adjacent speculative Han substitutions.
            if e["basis"].startswith("han-"):
                def support_rank(change):
                    if change["basis"]!="han-context":
                        return 3
                    return 2 if change["visual"] else 1 if change["occurrences"]>=2 else 0
                neighbors=proposals[max(0,i-1):i]+proposals[i+1:i+2]
                if any(q["basis"].startswith("han-")
                       and not text[min(e["end"],q["end"]):max(e["start"],q["start"])].strip(" 　")
                       and support_rank(q)>=support_rank(e) for q in neighbors):
                    continue
            accepted.append(e)
        def render(a,z,selected):
            out=[]
            for e in selected:
                out.extend((text[a:e['start']],e['text']))
                a=e['end']
            return "".join(out)+text[a:z]
        current=[];offset=0
        for a,z,f,_ in fields:
            first=offset
            while offset<len(accepted) and accepted[offset]['start']<z:offset+=1
            selected=accepted[first:offset]
            value=render(a,z,selected)
            current.extend(value.split())
            if selected:
                reason=selected[0]["basis"] if len(selected)==1 else "mixed"
                rows.append(Reading(text[a:z],value,"suggestion",reason,dict(block=b,edits=selected)))
            else:
                stop=bool(f.get('protected') or all(blocked[b][a:z]))
                rows.append(Reading(text[a:z],value,"protected" if stop else "review","protected" if stop else "unchanged"))
        blocks.append(tuple(current))
        if isinstance(document,str):rendered=render(0,len(text),accepted)
    return tuple(rows),tuple(blocks),len(seen),rendered,used
