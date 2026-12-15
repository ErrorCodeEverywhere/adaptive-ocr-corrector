"""Check complete coverage, hashes, untimed cache keys and each policy against a call-by-call replay."""
from pathlib import Path
from types import SimpleNamespace
import sys,hashlib,json,cv2,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run39 import check,p,read,signature,sha,execute,modes,OCRRouter,baseline

class Replay:
    def __init__(self,key):self.key=key
    def read(self,frame,*,mode):
        x=next(self.calls)
        assert (x["sha"],x["mode"],x["engine"])==(signature(frame),mode,self.key)
        return SimpleNamespace(plan=None,raw=x['raw'],text=x['text'],finish_reason=x['finish'],
                               warnings=tuple(x['warnings']),review_required=x['review'])

def verify(partial=False):
    if not __debug__:raise ValueError("Tests require assertions")
    ids=check();lock=read(p/'lock.json')
    assert sha(p/'answers.json')==lock['ref'] and sha(p/'sources.json')==lock['sources']
    a=read(p/'answers.json')
    assert len(ids)==len(a)==1500 and set(a)=={r['h'] for r in ids}
    assert len({x['ref'] for x in a.values()})==500
    pairs=collections.defaultdict(set)
    for h,x in a.items():pairs[x['id']].add(x['scale'])
    assert len(pairs)==500 and all(s=={100,75,50} for s in pairs.values())
    assert collections.Counter((a[x['h']]['group'],a[x['h']]['scale']) for x in ids if x['timed'])=={(g,k):10 for g in ('r','http','paper','dual','grid') for k in (100,75,50)}
    readers={k:Replay(k) for k in ('glm-ocr','qwen3-vl')}
    count=timed=calls=hits=errors=0
    with OCRRouter(readers,strategy="adaptive") as now,baseline.OCRRouter(readers,strategy="adaptive") as old:
        for no,info in enumerate(ids):
            h=info['h'];fn=p/'pred'/(h+'.json')
            if not fn.exists() and partial:continue
            measured=info['timed'];timed+=measured
            path=p/'images'/(h+'.png')
            assert sha(path)==h
            im=cv2.imread(str(path));out=read(fn)
            assert list(out)==modes[no%5:]+modes[:no%5]
            assert im.shape[:2]==(a[h]['height'],a[h]['width'])
            seen={}
            for mode,row in out.items():
                assert ('seconds' in row)==measured
                if measured:assert 0<row['seconds']<500
                for call in row['calls']:
                    key=call['engine'],call['mode'],call['sha']
                    if call['reused']:
                        assert not measured and dict(call,reused=False)==seen[key]
                        hits+=1
                    else:
                        seen[key]=call;calls+=1
                if row.get('error'):
                    assert row['text']=='' and row['review'];errors+=1;continue
                trace=iter(row['calls'])
                for engine in readers.values():engine.calls=trace
                result=execute(mode,im,readers,{'current':now,'prior':old})
                assert not list(trace)
                assert all(row[k]==json.loads(json.dumps(v)) for k,v in result.items()),(h,mode)
            count+=1
    stats=dict(images=count,timed=timed,live_calls=calls,shared_calls=hits,failed=errors)
    if not partial:
        assert count==1500 and timed==150
        (p/'verified.json').write_bytes(json.dumps(stats).encode())
    print(stats)
if __name__=='__main__':verify('--partial' in sys.argv)
