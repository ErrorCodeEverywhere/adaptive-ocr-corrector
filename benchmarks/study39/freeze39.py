from pathlib import Path
import json,random,hashlib,io,unicodedata as ud,collections,sys,shutil
from PIL import Image
z=Path(__file__).parent;ev=z;src=z/'source'; original=z/'original'
read=lambda f:json.loads(f.read_bytes())
digest=lambda b:hashlib.sha256(b).hexdigest()
def save(f,v):
 b=json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
 f.write_bytes(b);return digest(b)
def strict(t):return ''.join(ud.normalize('NFC',t).split())
def clean(t):return ''.join(c for c in ud.normalize('NFKC',t).casefold() if c.isascii() and c.isalnum())
records=read(z/'paper.json')+read(z/'browser.json')
counts=collections.Counter(x['group'] for x in records)
print(counts,len({clean(x['ref']) for x in records}),sum(len(strict(x['ref'])) for x in records))
assert set(counts.values())=={100} and len(records)==len({clean(x['ref']) for x in records})==500
refs={};urls={}
sizes={}; groups=collections.defaultdict(list);rng=random.Random(390215)
for item in records:
 f=src/item['file'];urls[f.name]={'url':Path(str(f)+'.url').read_text('utf8'),'sha256':digest(f.read_bytes())}
 im=Image.open(original/(item['id']+'.png')).convert('RGB');w,h=im.size
 assert 250<w<1250 and 32<h<600,(item['id'],im.size)
 raw=im.convert('L').histogram()
 assert sum(raw[:200])>350,(item['id'],'no visible text')
 groups[item['group']].append(item['id'])
 for scale in [100,75,50]:
  a=im if scale==100 else im.resize(tuple(round(n*scale/100) for n in im.size),Image.Resampling.LANCZOS)
  b=io.BytesIO();a.save(b,format='PNG');buf=b.getvalue();key=digest(buf)
  assert key not in refs
  refs[key]=dict(item,scale=scale,width=a.width,height=a.height)
  (ev/'images'/(key+'.png')).write_bytes(buf)
for ids in groups.values():rng.shuffle(ids)
timed={x for ids in groups.values() for x in ids[:10]}
keys=sorted(refs);rng.shuffle(keys)
inputs=[{'h':h,'timed':refs[h]['id'] in timed}for h in keys]
assert sum(x['timed'] for x in inputs)==150
manifest={'input':save(ev/'inputs.json',inputs),'ref':save(ev/'answers.json',refs),'sources':save(ev/'sources.json',urls),'seed':390215,'count':len(refs),'versions':['111c64879f525219cdc3cfa5dc2f4d53f33205d5','3e1dcbd94abd80c5a3913b4e6a984da291dad9be']}
for a,b in [('prior',ev/'baseline'),('current',z/'subject/scripts/adaptive_ocr')]:
 manifest[a]={f.name:digest(f.read_bytes()) for f in b.glob('*.py')}
manifest['protocol']=digest((ev/'protocol.md').read_bytes())
expected=read(z/'expected.json')
for key in ('input','ref','seed','versions','count','current','prior','protocol','sources'):
 if expected[key]!=manifest[key]:
  raise RuntimeError('Mismatch in '+key+'. Keep this separate from the published scores.')
print('freeze',save(ev/'lock.json',manifest))
for group in groups:
 a=[x for x in refs.values() if x['group']==group and x['scale']==100]
 print(group,len(set(x['file'] for x in a)),sum(len(strict(x['ref'])) for x in a),min(x['height'] for x in a),max(x['height'] for x in a))
