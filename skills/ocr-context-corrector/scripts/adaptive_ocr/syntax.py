"""Bounded Python syntax checks. Source strings are never evaluated or imported."""
import ast
from dataclasses import dataclass
import io
import re
import tokenize
import warnings

from .english import Finding
from .passage import tokenize as words


@dataclass(frozen=True)
class PythonResult:
    raw: str
    text: str
    status: str
    findings: tuple
    error_line: int = 0
    message: str = ""


_HEADER = re.compile(r"^\s*(?:async\s+)?(?:class|def|if|elif|else|for|while|with|try|except|finally)\b")
_PAIRS = {"(":")","[":"]","{":"}"}
_FULL = str.maketrans("（）：，＝［］｛｝", "():,=[]{}")


def _parse(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        try:
            return ast.parse(text, mode="exec"), None
        except SyntaxError as exc:
            return None, exc
        except (ValueError, OverflowError, RecursionError):
            return None, None


def _tokens(text, offsets):
    blocked = []
    stack = []
    issues = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in (tokenize.ENCODING, tokenize.ENDMARKER, tokenize.DEDENT):
                continue
            i,j = tok.start
            k,l = tok.end
            a = offsets[i-1]+j
            if tok.type in (tokenize.STRING,tokenize.COMMENT) or tokenize.tok_name[tok.type].startswith("FSTRING"):
                blocked.append((a,offsets[k-1]+l))
            elif tok.type == tokenize.ERRORTOKEN and tok.string in ("'", '"'):
                return None
            elif tok.type == tokenize.OP:
                if tok.string in _PAIRS:
                    stack.append((tok.string,a))
                elif tok.string in _PAIRS.values() and stack:
                    opening,_ = stack.pop()
                    if tok.string != _PAIRS[opening]:
                        issues.append((a,a+1,_PAIRS[opening],"mismatched-bracket"))
    except tokenize.TokenError as exc:
        if "multi-line statement" not in str(exc):
            return None
    except (IndentationError, SyntaxError):
        return None
    return blocked,stack,issues


def review_python(text, *, protected_spans=()):
    """Suggest at most one unique punctuation edit that repairs the entire snippet.

    A parse is not evidence of intended behavior. Keep valid snippets unchanged,
    including subtraction, strings, comments, names and numeric values.
    """
    if not isinstance(text,str):
        raise ValueError("Supply Python source text")
    spans = list(protected_spans)
    if len(text)>32768 or text.count("\n")>400 or "\x00" in text:
        return PythonResult(text,text,"skipped",(),message="Input limit or NUL")
    if spans:
        list(words(text,spans))  # Validate offsets without sending text elsewhere.
    # Limit parser depth and pathological expression chains in untrusted OCR.
    if sum(text.count(c) for c in "([{+-*/|&^%") > 512:
        return PythonResult(text,text,"skipped",(),message="Expression limit")
    tree,err = _parse(text)
    if tree is not None:
        return PythonResult(text,text,"parsed",())
    if err is None:
        return PythonResult(text,text,"skipped",(),message="Parser limit")
    line = err.lineno or 0
    untouched = PythonResult(text,text,"review",(),line,err.msg)
    if not line:
        return untouched
    lines = text.split("\n")
    offsets = [0]
    for row in lines:
        offsets.append(offsets[-1]+len(row)+1)
    if line > len(lines):
        return untouched
    scan = _tokens(text,offsets)
    if scan is None:
        return untouched
    blocked,stack,issues = scan
    if isinstance(err, IndentationError):
        if line<2 or "expected an indented block" not in err.msg:
            return untouched
        prev, current = lines[line-2:line]
        indent = len(prev)-len(prev.lstrip())
        pos = offsets[line-1]
        if (not _HEADER.match(prev) or not prev.rstrip().endswith(":") or
                "\t" in prev+current or not current.strip()
                or len(current)-len(current.lstrip()) != indent
                or any(i <= pos <= j for i,j in spans+blocked)):
            return untouched
        candidate = text[:pos]+"    "+text[pos:]
        if _parse(candidate)[0] is None:
            return untouched
        fix = Finding(pos,pos,"","    ","suggestion","missing-block-indent")
        return PythonResult(text,candidate,"suggestion",(fix,),line,err.msg)
    start = offsets[line-1]
    row = lines[line-1].rstrip()
    end = start+len(row)
    if "unmatched" in err.msg and err.offset:
        i = err.offset-1
        if 0 < i < len(row) and row[i] in ")]}" and row[:i].rstrip().endswith(row[i]):
            issues.append((start+i,start+i+1,"","duplicate-closer"))
    if _HEADER.match(row) and not row.endswith(":") and "#" not in row:
        if row.endswith(";"):
            issues.append((end-1,end,":","header-delimiter"))
        elif "expected ':'" in err.msg or (line<len(lines) and
                len(lines[line])-len(lines[line].lstrip()) > len(row)-len(row.lstrip())):
            issues.append((end,end,":","missing-colon"))
    if len(stack)==1 and not text.rstrip().endswith("\\"):
        pos = len(text.rstrip())
        opening, location = stack[0]
        tail = text[location:pos]
        if "#" not in tail:
            closing = _PAIRS[opening]
            if "\n" in tail:
                before = text[:location].split("\n")[-1]
                indent = before[:len(before)-len(before.lstrip())]
                continuation = tail.split("\n")[1:]
                if any(line.strip() and not line.startswith(indent+" ") for line in continuation):
                    return untouched
                closing = ("\r\n" if "\r\n" in tail else "\n")+indent+closing
            issues.append((pos,pos,closing,"missing-bracket"))
    for pos,c in enumerate(row,start):
        if c.translate(_FULL)!=c:
            issues.append((pos,pos+1,c.translate(_FULL),"fullwidth-symbol"))
    if len(issues)>10:
        return untouched
    fixes = {}
    for a,b,value,reason in issues:
        if any(i<=a<j for i,j in blocked) or any(i<=a<=j for i,j in spans):
            continue
        candidate = text[:a]+value+text[b:]
        if _parse(candidate)[0] is None:
            continue
        fixes[candidate] = Finding(a,b,text[a:b],value,"suggestion",reason)
    if len(fixes)!=1:
        return untouched
    candidate,finding = next(iter(fixes.items()))
    return PythonResult(text,candidate,"suggestion",(finding,),line,err.msg)
