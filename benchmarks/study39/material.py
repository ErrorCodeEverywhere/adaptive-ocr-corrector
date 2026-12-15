from pathlib import Path
import json,random,re,math,hashlib,unicodedata as u
import pypdfium2 as pdf
from PIL import Image
p=Path(__file__).parent;src=p/'source';out=p/'original';out.mkdir(exist_ok=True)
rng=random.Random(3901)
def txt(f):return (src/f).read_text('utf-8-sig')
def dump(name,x):(p/(name+'.json')).write_bytes(json.dumps(x,ensure_ascii=False,indent=1).encode())
def norm(s):return ' '.join(s.split())
paras=[norm(t) for t in re.split(r'\n\s*\n',txt('austen.txt')[12000:-26000]) if 102<=len(norm(t))<=188 and norm(t)[-1] in '.!”?’' and not ('[' in t or ']' in t or '*' in t)]
paras=list(dict.fromkeys(paras));rng.shuffle(paras);print('paras',len(paras));assert len(paras)>=200
dump('dual',[[paras[2*i],paras[2*i+1]] for i in range(100)])
table=[]
for s in txt('constants.html').splitlines()[11:]:
 if not s.strip():continue
 row=[s[:60].strip(),s[60:85].strip(),s[85:110].strip(),s[110:].strip()]
 if row[0] and row[1] and row[2] and s[59]==' ' and s[84]==' ' and (len(s)<110 or s[109]==' '):table.append(row)
print(len(table),table[0]);assert len(table)>=300
rng.shuffle(table);dump('grid',[table[i*3:i*3+3] for i in range(100)])
# Identify runs of complete long lines of native PDF body text. No OCR is used.
pools=[];seen=set()
for f in sorted(src.glob('*.pdf')):
 d=pdf.PdfDocument(f)
 candidates=[]
 for j in range(min(len(d),12)):
  page=d[j];tp=page.get_textpage()
  rects=[tp.get_rect(i) for i in range(tp.count_rects())]
  lines=[]
  # Union pieces on the same baseline. Ignore the journal sidebar.
  for l,b,r,t in sorted(rects,key=lambda a:(-(a[1]+a[3]),a[0])):
   if l<150 or t<95 or t>745 or r>580:continue
   if lines and abs(lines[-1][1]-b)<3.3:
    a,c,e,g=lines.pop();lines.append((min(a,l),min(c,b),max(e,r),max(g,t)))
   else:lines.append((l,b,r,t))
  run=[]
  for box in lines:
   l,b,r,t=box
   if run and (not 10.2<=run[-1][1]-b<=16 or abs(l-run[-1][0])>6):run=[]
   if not (158<l<185 and r-l>=260 and 6.8<t-b<=12.8):run=[];continue
   run.append(box)
   if len(run)<4:continue
   top=run[0][3];bottom=run[-1][1];left=min(a[0] for a in run)-4;right=max(a[2] for a in run)+4
   raw=tp.get_text_bounded(left,bottom-.5,right,top+.5)
   parts=raw.splitlines()
   s=norm(u.normalize('NFC',raw).replace('\ufffe','-').replace('\u00ad','-'))
   if len(parts)!=4 or not 204<=len(s)<=440 or any(ord(c)>127 and c not in '“”‘’–—éüöá' for c in s) or '@' in s or 'http' in s or s.count(' ')<25 or s in seen:continue
   # No adjacent lines may touch the crop except for the four chosen rows.
   if any(x not in run and x[3]>bottom-1 and x[1]<top+1 and x[2]>left and x[0]<right for x in lines):continue
   candidates.append((f.name,j,(left,bottom-1,right,top+1),s))
   seen.add(s);run=[]
  tp.close();page.close()
 d.close();rng.shuffle(candidates);pools.append(candidates)
print('pdf', [len(c) for c in pools]);samples=[]
while len(samples)<100 and any(pools):
 for pool in pools:
  if pool and len(samples)<100:samples.append(pool.pop())
print('pdf samples',len(samples))
meta=[]
for i,(fn,j,box,text) in enumerate(samples):
 d=pdf.PdfDocument(src/fn);page=d[j];w,h=page.get_size();factor=2.25
 im=page.render(scale=factor).to_pil().convert('RGB')
 l,b,r,t=box;xy=(math.floor(l*factor),math.floor((h-t)*factor),math.ceil(r*factor),math.ceil((h-b)*factor))
 im=im.crop(xy)
 ident=f'paper-{i:03d}'; im.save(out/(ident+'.png'));page.close();d.close()
 meta.append(dict(id=ident,group='paper',file=fn,ref=text,page=j+1,box=xy))
dump('paper',meta)
