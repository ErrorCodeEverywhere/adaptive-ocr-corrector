"""Exploratory diagnostics. Never modify a reading or the primary score."""
from html.parser import HTMLParser
import json,sys,re,collections
from pathlib import Path
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p))
from score39 import read,save,norm,numeric,dist,MODES,GROUPS
class GridParser(HTMLParser):
    allowed={'table','tr','thead','tbody','tfoot','td','th','caption','colgroup','col','br'}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[];self.opens=0;self.ends=0;self.invalid=False
    def handle_data(self,data):self.parts.append(data)
    def handle_starttag(self,tag,attrs):
        if tag not in self.allowed:self.invalid=True
        if tag=='table':self.opens+=1
    def handle_endtag(self,tag):
        if tag not in self.allowed:self.invalid=True
        if tag=='table':self.ends+=1
    def handle_comment(self,data):self.invalid=True
def plain(s):
    if '<table' not in s.lower() or '</table>' not in s.lower():return s,0
    parser=GridParser()
    parser.feed(s);parser.close()
    if parser.invalid or parser.opens!=1 or parser.ends!=1:return s,0
    return ''.join(parser.parts),1
def family(x):
    return ('merged' if int(x['id'].split('-')[1])%2 else 'simple') if x['group']=='grid' else x['group']
def diagnostic(x,r):
    t=r['text'];a=norm(x['ref']);b=norm(t)
    s,matched=plain(t) if x['group']=='grid' else (t,0)
    s=norm(s)
    bad=int(a!=b);review=int(r['review']);n=numeric(a);m=numeric(s)
    return dict(images=1,n=len(a),strict=dist(a,b),html=matched,visible=dist(a,s),visible_exact=int(a==s),
                digits_n=len(n),digits=dist(n,m),digits_exact=int(n==m),
                raw_changed=int(r['raw']!=r['text']),single_only=int(r['warnings']==['single-region']),
                error_no_review=bad*(1-review),review_wrong=bad*review,review_right=(1-bad)*review,
                truncated=int(any(c['finish']=='length' for c in r['calls'])),
                flagged=int('check-numeric-dash' in r['warnings']),
                markup_preview=int('table-format-preview' in r['warnings']),
                math_preview=int('math-cell-preview' in r['warnings']))
def main():
    out=collections.defaultdict(collections.Counter)
    for h,x in read('answers.json').items():
        f=p/'pred'/(h+'.json')
        if not f.exists() and '--partial' in sys.argv:continue
        for k,r in read(str(f)).items():
            details=diagnostic(x,r)
            for g in set(['all',x['group'],family(x)]+(['prose'] if x['group'] in GROUPS[:3] else [])):
                for scale in (x['scale'],'all'):
                    out[g,str(scale),k].update(details)
    rows=[dict(group=g,scale=s,mode=m,**v) for (g,s,m),v in sorted(out.items())]
    prefix='partial-' if '--partial' in sys.argv else ''
    save(prefix+'diagnostic.csv',rows)
    for r in rows:
        if r['group']=='grid' and r['scale']=='all':
            print(r['mode'],r['images'],r['html'],r['strict'],r['visible'],r['digits'],r['digits_exact'])
if __name__=='__main__':main()
