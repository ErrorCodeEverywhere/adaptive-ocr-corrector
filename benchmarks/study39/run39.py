"""Run only the OCR readers. Deliberately never open answer files or source lists."""
from pathlib import Path
from contextlib import ExitStack
import hashlib,json,cv2,sys,time,importlib.util
p=Path(__file__).resolve().parent
lib=p/'subject'
read=lambda path:json.loads(path.read_bytes())
def sha(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def check():
    lock=read(p/'lock.json')
    for key,d in [('prior',p/'baseline'),('current',lib/'scripts/adaptive_ocr')]:
        assert {f.name:sha(f) for f in d.glob('*.py')}==lock[key]
    assert sha(p/'inputs.json')==lock['input'] and sha(p/'protocol.md')==lock['protocol']
    return read(p/'inputs.json')
cv2.setNumThreads(1)
sys.path.insert(0,str(lib/'scripts'))
from adaptive_ocr import OCR,OCRRouter
spec=importlib.util.spec_from_file_location("baseline",p/'baseline/__init__.py')
baseline=importlib.util.module_from_spec(spec)
sys.modules['baseline']=baseline
spec.loader.exec_module(baseline)
def signature(frame):
    return hashlib.sha256(str(frame.shape).encode()+frame.tobytes()).hexdigest()
modes=['glm','qwen','pad','prior','current']
class Trace:
    def __init__(self,key,engine):
        self.key=key;self.engine=engine
    def read(self,frame,*,mode):
        uid=signature(frame);key=(self.key,uid,mode)
        result=cache.get(key)
        reused=result is not None
        if not reused:
            result=self.engine.read(frame,mode=mode)
            if not timed:cache[key]=result
        log.append(dict(engine=self.key,mode=mode,sha=uid,raw=result.raw,text=result.text,
                        finish=result.finish_reason,warnings=result.warnings,review=result.review_required,reused=reused))
        return result
def execute(mode,frame,readers,routers):
    if mode in ('glm','pad','qwen'):
        m='enlarge' if mode=='pad' else 'direct'
        r=readers['qwen3-vl' if mode=='qwen' else 'glm-ocr'].read(frame,mode=m)
        return dict(text=r.raw,raw=r.raw,warnings=r.warnings,review=r.review_required)
    r=routers[mode].read_page(frame,smart=True)
    return dict(text=r.text,raw=r.raw,warnings=r.warnings,review=r.review_required,decision=r.decision,
        regions=[dict(box=a.box,error=a.error,primary=a.result.primary if a.result else None,
                      text=a.result.text if a.result else '',warnings=a.result.warnings if a.result else [])
                 for a in r.regions])
def main():
    global cache,timed,log
    if not __debug__:raise RuntimeError("Do not use -O")
    ids=check()
    model=Path(sys.argv[1]);dest=p/'pred';dest.mkdir(exist_ok=True)
    profile=read(lib/'references/vision-models.json')
    for e in ('glm','qwen'):
        for name,digest in profile[e]['sha256'].items():assert sha(model/name)==digest
    import numpy as np
    with ExitStack() as stack:
        readers={}
        for name in ('glm-ocr','qwen3-vl'):
            engine=stack.enter_context(OCR.from_gguf(name,server=model/'bin/llama-server.exe',model_dir=model,mode='direct',timeout=160))
            readers[name]=Trace(name,engine)
        routers={k:stack.enter_context(cls(readers,strategy="adaptive")) for k,cls in [('prior',baseline.OCRRouter),('current',OCRRouter)]}
        warm=np.full((90,700,3),255,np.uint8)
        cv2.putText(warm,'Document 392. Quick local check.',(20,55),cv2.FONT_HERSHEY_SIMPLEX,1,(0,0,0),2)
        for r in readers.values():r.engine.read(warm,mode="enlarge")
        start=time.monotonic();n=0
        for i,info in enumerate(ids):
            h=info['h'];timed=info['timed'];file=p/'images'/(h+'.png');target=dest/(h+'.json')
            if target.exists():continue
            assert sha(file)==h
            frame=cv2.imread(str(file));out={};cache={}
            for mode in modes[i%5:]+modes[:i%5]:
                log=[]
                t=time.perf_counter()
                try:row=execute(mode,frame,readers,routers)
                except (RuntimeError,OSError,ValueError,ImportError) as exc:
                    row=dict(text='',raw='',warnings=['failed'],review=True,error=type(exc).__name__)
                seconds=time.perf_counter()-t
                if timed:row['seconds']=round(seconds,6)
                out[mode]=dict(row,calls=log)
            tmp=target.with_suffix('.part')
            tmp.write_bytes(json.dumps(out,ensure_ascii=False,separators=(',',':')).encode())
            tmp.replace(target);n+=1
            if n%10==0 or n==1 or i+1==len(ids):
                print(i+1,n,round(time.monotonic()-start,2),flush=True)
if __name__=='__main__':main()
