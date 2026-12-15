"""Optional source-backed project review. Caller-selected files, no inferred writes."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional
import json
import re

from .api import Corrector
from .chinese import _GUARD, _IDENTIFIER, tables
from .document import _cost, review_document
from .safeguards import changes_meaning, lexicon
from .sources import compact, infer_domain, read_sources
from .titles import contains
from .transfer import replace_once

_LATIN = re.compile(r"[A-Za-z]+")
_HAN = re.compile("[一-鿿]+")
_SCHEMA = """CREATE TABLE IF NOT EXISTS project_materials(
    project TEXT NOT NULL, source TEXT NOT NULL, digest TEXT NOT NULL,
    terms TEXT NOT NULL, PRIMARY KEY(project, source))"""


@dataclass(frozen=True)
class ProjectEdit:
    start: int
    end: int
    raw: str
    text: str
    basis: str
    sources: tuple
    cues: tuple


@dataclass(frozen=True)
class ProjectResult:
    raw: str
    text: str
    project: str
    engine: Optional[str]
    domain: str
    project_text: str
    edits: tuple
    conflicts: tuple
    review: object


def _keys(word):
    yield word
    for i in range(len(word)):
        yield word[:i]+word[i+1:]


def _clean_spans(text,protected):
    spans=[]
    for span in protected:
        if (not isinstance(span,(list,tuple)) or len(span)!=2 or
                any(type(n) is not int for n in span) or not 0<=span[0]<span[1]<=len(text)):
            raise ValueError("Use half-open offsets within the original text")
        spans.append(tuple(span))
    # A trailing colon in a field label is punctuation, not part of a path.
    for match in _IDENTIFIER.finditer(text):
        token=match.group()
        if token.endswith(":") and token[:-1].isalpha():
            continue
        spans.append(match.span())
    return sorted(set(spans))


def _segments(text, spans):
    """Exclude protected material from both matching and supporting context."""
    start=0
    for a,b in spans+[(len(text),len(text))]:
        if a>start:
            for region in re.finditer(r"[^\r\n\t。！？!?;；]+",text[start:a]):
                yield start+region.start(),region.group()
        start=max(start,b)


def _windows(part, han_lengths):
    words=list(_LATIN.finditer(part))
    for i,first in enumerate(words):
        end=first.end()
        for j in range(i,min(i+4,len(words))):
            if j>i and part[end:words[j].start()] not in (" ","-"):
                break
            end=words[j].end()
            if 3<=end-first.start()<=64:
                yield first.start(),end
    for run in _HAN.finditer(part):
        for size in han_lengths:
            for i in range(run.start(),run.end()-size+1):
                yield i,i+size


def _shape(raw, target, learned):
    """Require one observed confusion before calling the change a transfer."""
    if abs(len(raw)-len(target))>2:
        return None, False
    if raw==target:
        return 0,False
    for x,y in learned:
        if x in raw and target in replace_once(raw,x,y):
            return 1,True
    return _cost(raw,target),False


class _Terms:
    def __init__(self, sources, history):
        self._source_terms = sources
        self._feedback = history["feedback"]
        self._evidence = None
        self.cues=defaultdict(set)
        self.files=defaultdict(set)
        self.spellings=defaultdict(set)
        self.index=defaultdict(set)
        self.edges=defaultdict(set)
        self.votes=defaultdict(set)
        self.direct=defaultdict(set)
        self.han=set()
        for path,terms in sources.items():
            for term,hints in terms.items():
                self.cues[term].update(hints)
                self.files[term].add(path)
        self.domain=infer_domain(self.cues)
        for r in history['feedback']:
            raw=compact(r['raw'])
            self.votes[raw].add(r['actual'])
            if (raw!=compact(r["actual"]) and (re.fullmatch("[A-Za-z -]{3,48}",r["actual"])
                                                or re.fullmatch("[一-鿿]{2,16}",r["actual"]))):
                self.cues[r['actual']].update(r['cues'])
            self.direct[raw,r['actual']].update(r['cues'])
        self.learned={(r['observed'].casefold(),r['intended'].casefold())
                      for r in history['learned_pairs']+history['learned_spans']
                      if r['distinct_words']>=2}
        for term in self.cues:
            word=compact(term)
            self.spellings[word].add(term)
            if _HAN.fullmatch(word):
                self.han.add(len(word))
            for k in _keys(word):
                self.index[k].add(term)
            if word.isascii() and len(word)>=7:
                self.edges[word[:3]].add(term)
                self.edges[word[-3:]].add(term)
        self.english=lexicon()
        self.multi=any(" " in w or "-" in w for w in self.cues)

    def evidence(self):
        if self._evidence is None:
            from .evidence import ContextEvidence
            self._evidence = ContextEvidence(self._source_terms, self._feedback)
        return self._evidence

    def get(self,raw,left,right):
        word=compact(raw)
        key=word.casefold()
        if not key or len(key)>48:
            return None
        votes=self.votes.get(key,())
        if len(votes)>1 or any(compact(t)==key for t in votes):
            return ("keep",)
        exact=self.spellings.get(key,())
        context=(left[-70:]+" "+right[:70]).casefold()
        if len(exact)>1:
            return ("conflict",tuple(sorted(exact)))
        if exact and raw in exact:
            if key in self.english and not any(c.isupper() for c in raw[1:]):
                return None
            return ("keep",)
        if not exact and not votes and not self.learned:
            if (" " in raw or "-" in raw) and not self.multi:
                return None
            if key in self.english:
                return None
        candidates=set()
        if exact:
            candidates.update(exact)
        else:
            for k in _keys(word):
                candidates.update(self.index.get(k,()))
            if len(word)>=7 and word.isascii():
                for k in (word[:3],word[-3:]):
                    if len(self.edges.get(k,()))<=48:
                        candidates.update(self.edges.get(k,()))
        if votes and not exact:
            candidates.update(votes)
        if not candidates or len(candidates)>128:
            return None
        ranked=[]
        for target in sorted(candidates):
            form=compact(target)
            if votes and target not in votes:
                continue
            if word.isascii()!=form.isascii():
                continue
            if abs(len(word)-len(form))>2:
                continue
            if not self.files.get(target) and not self.direct.get((key,target)):
                continue
            cost,transfer=_shape(word,form,self.learned)
            if cost is None or cost>2:
                continue
            if cost and (" " in raw or "-" in raw) and " " not in target and "-" not in target:
                continue
            if not cost and raw.casefold()==target.casefold() and word in self.english:
                return None
            direct={w for w in self.direct.get((key,target),()) if contains(context,w)}
            cues={w for w in self.cues[target] if contains(context,w)}
            if not self.files.get(target) and not direct:
                continue
            if not cost:
                if raw==target or (raw.casefold()==target.casefold() and not cues):
                    return ("keep",)
                if not cues and not direct:
                    return ("keep",)
                basis="project-spelling"
            elif direct:
                basis="confirmed"
            elif transfer and cues and word not in self.english and not changes_meaning(word,form):
                basis="transferred"
            else:
                if not cues or min(len(word),len(form))<4:
                    continue
                if word.isascii():
                    if (word in self.english or changes_meaning(word,form)
                            or (cost==2 and min(len(word),len(form))<8)):
                        continue
                    # A partial phrase must not consume a neighboring unrelated word.
                    if (" " in raw or "-" in raw) and cost>1:
                        continue
                else:
                    if cost!=1 or len(form)!=len(word):
                        continue
                    i=next(i for i in range(len(word)) if word[i]!=form[i])
                    a,b=word[i],form[i]
                    lex,shape=tables()
                    # For an uncommon four-character label, require either a
                    # visual neighbor or a category touching a unique label.
                    adjacent=any(left.rstrip().endswith(h) or right.lstrip().startswith(h) for h in cues)
                    similar=b in shape.get(a,'') or a in shape.get(b,'')
                    if a in _GUARD or b in _GUARD or word in lex:
                        continue
                    if not similar and (not adjacent or len(word)<4):
                        continue
                basis="project-context"
            score=(100 if direct else 0)+(15 if not cost else 0)+(5 if transfer else 0)+min(len(cues),3)-4*cost
            ranked.append((score,target,basis,tuple(sorted(cues|direct))))
        if not ranked:
            return None
        ranked.sort(reverse=True)
        if len(ranked)>1 and ranked[0][0]-ranked[1][0]<3:
            return ("conflict",tuple(r[1] for r in ranked[:4]))
        _,target,basis,hints=ranked[0]
        return ("edit",target,basis,hints,tuple(sorted(self.files[target])))


def _guard_reason(edit, index):
    """Restrict automatic Latin edits without discarding possible alternatives."""
    raw, target = edit.raw, edit.text
    if not (raw.isascii() and target.isascii()):
        return None
    word, form = compact(raw), compact(target)
    # Repeated corrections are evidence about a particular context, not
    # permission to normalize every occurrence of another valid spelling.
    if word == form:
        return "case-or-boundary"
    if word in index.english or raw.isupper() or any(c.isupper() for c in raw[1:]):
        return "valid-word-or-identifier"
    if changes_meaning(word, form):
        return "meaning-change"
    if not (raw.isalpha() and target.isalpha()):
        return "multiword"
    if edit.basis in ("confirmed", "verified-repeat"):
        return None
    # A partial glossary cannot establish that an unknown name is wrong.
    if form not in index.english:
        return "unconfirmed-name"
    if edit.basis == "project-context" and _cost(word, form) != 1:
        return "weak-context"
    return None


class ProjectContext:
    """Share imported spellings within a project, keep engine feedback independent."""
    def __init__(self, project, db_path=None, *, engine=None):
        self._engine=Corrector(project,db_path,engine=engine)
        self._db=self._engine._db
        self._index=None
        self._stamp=None

    @property
    def project(self):
        return self._engine.project

    @property
    def engine(self):
        return self._engine.engine

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def close(self):
        self._index=None
        self._engine.close()

    def refresh(self,root,files=None):
        """Atomically replace the selected project's source snapshot. No history edits."""
        data=read_sources(root,files)
        with self._db:
            self._db.execute("BEGIN IMMEDIATE")
            self._db.execute(_SCHEMA)
            self._db.execute("DELETE FROM project_materials WHERE project=?",(self.project,))
            self._db.executemany("INSERT INTO project_materials VALUES(?,?,?,?)",
                [(self.project,key,digest,json.dumps(terms,ensure_ascii=False))
                 for key,(digest,terms) in data.items()])
        self._index=None
        return self.describe()

    def forget_sources(self):
        """Remove this project's imported vocabulary only. Does not erase the database."""
        with self._db:
            self._db.execute(_SCHEMA)
            self._db.execute("DELETE FROM project_materials WHERE project=?",(self.project,))
        self._index=None

    def learn(self,raw,correct,*,cues,source,occurrence_id=None):
        key=self._engine.learn(raw,correct,cues=cues,source=source,occurrence_id=occurrence_id)
        self._index=None
        return key

    def keep(self, raw, *, cues, source):
        """Record an explicitly verified English spelling in a specific context."""
        if not isinstance(raw, str) or not re.fullmatch("[A-Za-z]{3,40}",raw):
            raise ValueError("Keep one unprotected English word of 3 to 40 letters")
        return self.learn(raw,raw,cues=cues,source=source)

    def retract(self,occurrence_id):
        self._engine.retract(occurrence_id)
        self._index=None

    def _snapshot(self):
        stamp=(self._db.total_changes,self._db.execute("PRAGMA data_version").fetchone()[0])
        if self._index is None or self._stamp!=stamp:
            exists=self._db.execute("SELECT 1 FROM sqlite_master WHERE name='project_materials' AND type='table'").fetchone()
            data={}
            if exists:
                for name,digest,terms in self._db.execute(
                        "SELECT source,digest,terms FROM project_materials WHERE project=? ORDER BY source",(self.project,)):
                    data[name]=(digest,json.loads(terms))
            history=self._engine.inspect()
            self._index=_Terms({k:v[1] for k,v in data.items()},history)
            self._meta=dict(project=self.project,engine=self.engine,domain=self._index.domain,
                            terms=len(self._index.cues),confirmed=history["confirmed"],
                            sources={k:v[0] for k,v in data.items()})
            self._stamp=stamp
        return self._index

    def describe(self):
        self._snapshot()
        return dict(self._meta,sources=dict(self._meta['sources']))

    def select_reviews(self, records, *, limit=10):
        """Rank a batch of OCR records without writing to storage."""
        from .active import select_reviews
        return select_reviews(self, records, limit=limit)

    def rank_conflicts(self, records, *, limit=10):
        """Prioritize English precision-mode conflicts. No feedback is saved."""
        from .review_queue import rank_conflicts
        return rank_conflicts(self, records, limit=limit)

    def plan_reviews(self, records, *, limit=10):
        """Check precision conflicts first, then fill open slots from active review."""
        from .review_queue import plan_reviews
        return plan_reviews(self, records, limit=limit)

    def confirm(self, item, actual, *, source):
        """Confirm a review item, including a verified decision to keep the raw word."""
        from .active import confirm
        return confirm(self, item, actual, source=source)

    def review(self,text,*,protected_spans=(),active_transfer=False,guarded=False,contextual=False,
               precision=False,**options):
        """Return edits and preview without writing any OCR readings."""
        if not isinstance(text,str):
            raise ValueError("Project review requires text")
        if type(active_transfer) is not bool:
            raise ValueError("active_transfer must be boolean")
        if type(guarded) is not bool:
            raise ValueError("guarded must be boolean")
        if type(precision) is not bool or type(contextual) is not bool:
            raise ValueError("precision and contextual must be boolean")
        contextual = contextual or precision
        if guarded and contextual:
            raise ValueError("guarded cannot be combined with contextual or precision")
        if active_transfer:
            from .active import transfer
        index=self._snapshot()
        explicit=list(protected_spans)
        private=_clean_spans(text,explicit)
        if precision:
            from .precision import check_local
        proposals=[];conflicts=[];locks=[]
        for base,part in _segments(text,private):
            for start,end in _windows(part,index.han):
                raw=part[start:end]
                left, right = part[max(0,start-70):start], part[end:end+70]
                if contextual and _LATIN.fullmatch(raw):
                    evidence = index.evidence()
                    choice = evidence.decide(raw, left, right, active_transfer)
                    if precision:
                        choice = check_local(choice, evidence, raw, left, right)
                else:
                    choice=index.get(raw,left,right)
                    if not choice and active_transfer and (index.votes or index.learned):
                        choice=transfer(index,raw)
                if not choice:continue
                a,b=base+start,base+end
                if choice[0]=='keep':
                    locks.append((a,b))
                elif choice[0]=='conflict':
                    conflict = dict(start=a,end=b,raw=raw,candidates=choice[1])
                    if len(choice)>2:
                        conflict["reason"]=choice[2]
                    conflicts.append(conflict)
                    locks.append((a,b))
                else:
                    _,target,reason,hints,files=choice
                    proposals.append(ProjectEdit(a,b,raw,target,reason,files,hints))
        selected=[]
        for edit in proposals:
            if any(edit.start<b and a<edit.end for a,b in locks):
                continue
            if any(edit.start<other.end and other.start<edit.end for other in proposals if other is not edit):
                conflicts.append(dict(start=edit.start,end=edit.end,raw=edit.raw,candidates=(edit.text,)))
                locks.append((edit.start,edit.end))
                continue
            if guarded or (contextual and not _LATIN.fullmatch(edit.raw)):
                reason = _guard_reason(edit, index)
                if reason:
                    # Lock the original so downstream spelling review cannot
                    # reapply a suggestion that this stage has withheld.
                    conflicts.append(dict(start=edit.start, end=edit.end, raw=edit.raw,
                                          candidates=(edit.text,), reason=reason))
                    locks.append((edit.start, edit.end))
                    continue
            selected.append(edit)
        selected.sort(key=lambda e:e.start)
        shifted=[]
        for a,b in explicit+locks:
            delta=sum(len(e.text)-len(e.raw) for e in selected if e.end<=a)
            shifted.append((a+delta,b+delta))
        parts=[];last=offset=0
        for e in selected:
            parts.extend([text[last:e.start],e.text])
            shifted.append((e.start+offset,e.start+offset+len(e.text)))
            offset+=len(e.text)-len(e.raw)
            last=e.end
        merged=''.join(parts)+text[last:]
        result=review_document(merged,protected_spans=shifted,**options)
        return ProjectResult(text,result.text,self.project,self.engine,index.domain,merged,tuple(selected),
                             tuple(conflicts),result)
