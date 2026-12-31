"""Paired scores. Original crops are the unit for interval resampling."""
import csv,collections,math,statistics,unicodedata as ud,hashlib,sys,json,random,re
from pathlib import Path
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p))
from distance import dist

MODES=('glm','qwen','pad','prior','current')
GROUPS=('paper','r','http','dual','grid')
SCALES=(100,75,50)
SYMBOLS='−±×µ°%≤²–+=≥³≈αβγ'
def read(name):return json.loads((p/name).read_bytes())
def norm(t):return ''.join(ud.normalize('NFC',t).split())
def alpha(t):return ''.join(c for c in ud.normalize('NFKC',t).casefold() if c.isascii() and c.isalnum())
def symbols(t):return ''.join(c for c in norm(t) if ud.category(c)[0] in 'PS')
def numeric(t):return ''.join(c for c in t if c in '0123456789')
def positions(a,b,d):
    # Banded exact Levenshtein alignment. Prefer an equal diagonal, then
    # substitution, deletion, insertion on ties when tracing from the end.
    if d==0:
        assert a==b
        return set(),collections.Counter()
    m,n=len(a),len(b);limit=m+n+1
    if not n:return set(range(m)),collections.Counter()
    matrix=[list(range(n+1))]
    for i,x in enumerate(a,1):
        prev=matrix[-1];row=[limit]*(n+1)
        row[0]=i
        for j in range(max(1,i-d),min(n,i+d)+1):
            row[j]=min(row[j-1]+1,prev[j]+1,prev[j-1]+(x!=b[j-1]))
        matrix.append(row)
    assert matrix[-1][-1]==d
    wrong=set();extra=collections.Counter()
    i,j=m,n
    while i or j:
        val=matrix[i][j]
        if i and j and val==matrix[i-1][j-1]+(a[i-1]!=b[j-1]):
            if a[i-1]!=b[j-1]:wrong.add(i-1)
            i-=1;j-=1
        elif i and val==matrix[i-1][j]+1:
            i-=1;wrong.add(i)
        else:
            assert j and val==matrix[i][j-1]+1
            j-=1;extra[i,b[j]]+=1
    assert d==len(wrong)+sum(extra.values())
    return wrong,extra

def score(h,meta):
    pred=read('pred/'+h+'.json')
    ref=meta['ref'];group=meta['group'];target=norm(ref)
    scores={};align={};cache={}
    for k in MODES:
        r=pred[k];s=r['text'];t=norm(s)
        row=dict(group=group,id=meta['id'],scale=meta['scale'],sha=h,mode=k,decision=r.get('decision',k),
                 images=1,calls=len(r['calls']),fail=int(bool(r.get('error')) or any(x['error'] for x in r.get('regions',[]))),
                 empty=int(not t),review=int(r['review']),raw=dist(target,norm(r['raw'])))
        for label,f in [('strict',norm),('alpha',alpha),('symbol',symbols),('digits',numeric)]:
            a,b=f(ref),f(s)
            row[label+'_n']=len(a);row[label]=0 if a==b else dist(a,b)
            row[label+'_exact']=int(a==b)
        row['review_wrong']=int(bool(row['strict']) and r['review'])
        row['unflagged']=int(bool(row['strict']) and not r['review'])
        if t not in cache:cache[t]=positions(target,t,row['strict'])
        align[k]=cache[t]
        row['timed']=int('seconds' in r)
        row['seconds']=r.get('seconds',0)
        row['ordered']=row['reversed']=row['unknown']=0
        if group=='dual':
            left,right=map(alpha,meta['parts'][-3:-1])
            f=alpha(s);right=right[:12]
            if f.count(left)!=1 or f.count(right)!=1:row['unknown']=1
            elif f.index(left)<f.index(right):row['ordered']=1
            else:row['reversed']=1
        scores[k]=row
    now,insert=align['current'];current=scores['current']['strict']
    for k,row in scores.items():
        bad,extras=align[k]
        row.update(better=int(current<row['strict']),worse=int(current>row['strict']),
                   lost_exact=int(row['strict']==0 and current>0),gained_exact=int(row['strict']>0 and current==0),
                   initially_correct=len(target)-len(bad),new_wrong=len(now-bad),fixed=len(bad-now),
                   new_insert=sum((insert-extras).values()),removed_insert=sum((extras-insert).values()))
        assert current==row['strict']+row['new_wrong']-row['fixed']+row['new_insert']-row['removed_insert']
    return list(scores.values())

def save(name,rows):
    with (p/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def summary(rows):
    output=[]
    for g in ('all','prose',*GROUPS):
        subset=[r for r in rows if g in ('all',r['group']) or (g=='prose' and r['group'] in GROUPS[:3])]
        for scale in ('all',*SCALES):
            for mode in MODES:
                rr=[r for r in subset if scale in ('all',r['scale']) and mode==r['mode']]
                if not rr:continue
                t=dict(group=g,scale=scale,mode=mode)
                for key in list(rr[0])[6:]:t[key]=round(sum(x[key] for x in rr),6)
                times=sorted(x['seconds'] for x in rr if x['timed'])
                t['median_ms']=round(statistics.median(times)*1000,2) if times else 0
                t['p95_ms']=round(times[math.ceil(.95*len(times))-1]*1000,2) if times else 0
                for k in ('strict','alpha','symbol','digits'):
                    t[k+'_acc']=round((1-t[k]/t[k+'_n'])*100,6) if t[k+'_n'] else None
                t['new_wrong_rate']=round(100*t['new_wrong']/t['initially_correct'],6) if t['initially_correct'] else None
                output.append(t)
    return output
def bootstrap(rows):
    import numpy as np
    random=np.random.default_rng(390215)
    results=[]
    for name,groups in [('all',GROUPS),('prose',GROUPS[:3])]+[(g,[g]) for g in GROUPS]:
        cum=np.zeros((3000,6),dtype=np.int64)
        for g in groups:
            data=collections.defaultdict(lambda:[0]*6)
            for r in rows:
                if r['group']!=g:continue
                x=data[r['id']];x[MODES.index(r['mode'])]+=r['strict']
                if r['mode']=='current':x[5]+=r['strict_n']
            assert len(data)==100
            arr=np.array([data[k] for k in sorted(data)])
            cum+=arr[random.integers(0,100,size=(3000,100))].sum(axis=1)
        for j,k in enumerate(MODES[:-1]):
            delta=(cum[:,j]-cum[:,4])*100/cum[:,5]
            lo,hi=np.percentile(delta,[2.5,97.5])
            results.append(dict(group=name,against=k,low_pp=round(float(lo),5),high_pp=round(float(hi),5)))
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Do not disable assertions')
    lock=read('lock.json')
    assert hashlib.sha256((p/'answers.json').read_bytes()).hexdigest()==lock['ref']
    refs=read('answers.json')
    rows=[r for h,meta in refs.items() if (p/'pred'/(h+'.json')).exists() for r in score(h,meta)]
    prefix='partial-' if '--partial' in sys.argv else ''
    if not prefix:
        assert len(rows)==7500
        save('intervals.csv',bootstrap(rows))
    save(prefix+'detail.csv',rows);s=summary(rows);save(prefix+'summary.csv',s)
    print('scored',len(rows))
    for r in s:
        if r['group']=='all' and r['scale']=='all':print(*[r[x] for x in 'mode images strict strict_acc alpha_acc strict_exact timed seconds fail'.split()])
