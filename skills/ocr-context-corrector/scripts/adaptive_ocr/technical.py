"""Bounded, local measurement review. Never use filenames or reference values."""
import re
from collections import Counter
from statistics import median

_DECIMAL = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_NUMBER = re.compile(r"[+−-]?" + _DECIMAL + r"(?:[Ee][+−-]?\d+)?")
_SCI = re.compile(r"[+−-]?" + _DECIMAL + r"[Ee][+−-]\d+")
_UNIT = re.compile(r"[A-Za-zµμ°Ω%][A-Za-zµμ°Ω%/²³0-9^.-]{0,14}")


def audit_observations(kind, selected, readings):
    """Compare readings of one location. Consistency does not confirm a field."""
    if kind not in ('number','unit','identifier','label'):
        raise ValueError('Unsupported field')
    readings=list(readings)
    if not all(isinstance(t,str) and len(t)<=256 for t in [selected,*readings]):
        raise ValueError('Use short text observations')
    reasons=[]
    if not selected:
        reasons.append('missing')
    elif kind=='number' and not _NUMBER.fullmatch(selected):
        reasons.append('format')
    elif kind=='unit' and not _UNIT.fullmatch(selected):
        reasons.append('unit')
    seen=[t for t in readings if t]
    if not seen:
        reasons.append('single-read')
    alternatives=list(dict.fromkeys(t for t in seen if t!=selected))
    for other in alternatives:
        reasons.append('disagreement')
        if kind=='unit':
            reasons.append('unit')
        if kind=='number':
            a,b=(re.split('[Ee]',v,maxsplit=1) for v in (selected,other))
            if a[1:]!=b[1:]:
                reasons.append('exponent')
            if re.match(r'[+−-]?',a[0])[0]!=re.match(r'[+−-]?',b[0])[0]:
                reasons.append('sign')
            def punctuation(mantissa):
                return re.sub(r'\d','',mantissa.lstrip('+−-')),len(mantissa.partition('.')[2])
            if punctuation(a[0])!=punctuation(b[0]):
                reasons.append('decimal')
            if re.sub(r'\D','',a[0])!=re.sub(r'\D','',b[0]):
                reasons.append('digits')
    return dict(kind=kind,text=selected,alternatives=alternatives,
                review_required=bool(reasons),confirmed=False,reasons=list(dict.fromkeys(reasons)))


def align_rows(words, ranges):
    """Assign each word once, to its own horizontal band. Preserve empty rows."""
    lines=[[] for _ in ranges]
    for word in words:
        x,y,r,b=word.box
        centre=(y+b)/2
        for i,(start,stop) in enumerate(ranges):
            if start<=centre<stop:
                lines[i].append((x,word.text))
                break
    return [' '.join(t for x,t in sorted(line)) for line in lines]


def _pack(row):
    import numpy as np
    xs=np.flatnonzero((row<180).any(axis=0))
    if not len(xs):
        return row
    pieces=[]
    left=xs[0]
    h=row.shape[0]
    for a,b in zip(xs,xs[1:]):
        if b-a>max(4,h*.55):
            pieces.extend([row[:,left:a+1],np.full((h,max(3,round(h*.3))),255,np.uint8)])
            left=b
    pieces.append(row[:,left:xs[-1]+1])
    return np.concatenate(pieces,1)


def _strip_rows(frame):
    import cv2
    from .layout import ink_bands
    from .adaptive import _dark_background
    h,w=frame.shape[:2]
    if not 20<=h<=1200 or w>1600 or w*h>440000:
        return [],[]
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    if _dark_background(gray):
        gray=255-gray
    bands=ink_bands(gray.tobytes(),w,h)
    if not 1<=len(bands)<=36 or not 5<=median(b-t for l,t,r,b in bands)<=30:
        return [],[]
    strips=[]; boxes=[]
    for i,(l,t,r,b) in enumerate(bands):
        y0=max(0,t-2,bands[i-1][3] if i else 0)
        y1=min(h,b+2,bands[i+1][1] if i+1<len(bands) else h)
        strips.append(_pack(gray[y0:y1]))
        boxes.append([int(l),int(t),int(r),int(b)])
    return strips,boxes


def _read_strips(engine,strips,scale,threshold=0):
    import cv2
    import numpy as np
    if not strips:return []
    factor=min(scale,4000/max(row.shape[1] for row in strips),
               (4000-38*len(strips))/sum(row.shape[0] for row in strips))
    if factor<1.5:return ['']*len(strips)
    w=int(max(row.shape[1] for row in strips)*factor+.5)+52
    h=sum(int(row.shape[0]*factor+.5)+38 for row in strips)
    if w*h>6800000:return ['']*len(strips)
    canvas=np.full((h,w),255,np.uint8)
    ranges=[];y=19
    for row in strips:
        line=cv2.resize(row,None,fx=factor,fy=factor,interpolation=cv2.INTER_CUBIC)
        if threshold:
            line=cv2.threshold(line,threshold,255,cv2.THRESH_BINARY)[1]
        y1=y+line.shape[0]
        canvas[y:y1,24:24+line.shape[1]]=line
        ranges.append((y-4,y1+4));y=y1+38
    _,words=engine.windows_details(canvas)
    return align_rows(words,ranges)


def _risk(field,reason):
    if reason not in field['reasons']:
        field['reasons'].append(reason)
    field['review_required']=True


def _field(kind,text,readings,partial=False):
    # A candidate voted for itself once. Remove that one observation.
    others=list(readings)
    if text in others:others.remove(text)
    item=audit_observations(kind,text,others)
    if partial:_risk(item,'incomplete')
    return item


def _score_num(text):
    if not _NUMBER.fullmatch(text):return -10
    return (int('.' in text)*2+int(text.startswith(('+','-','−')))*3
            +int(bool(re.fullmatch(r'[+−-]?\d\.\d+[Ee][+−-]\d+',text))))


def table_line(readings,width):
    """Choose an observed complete row. An incomplete row cannot cast a column vote."""
    candidates=[]
    for line in readings:
        parts=line.split()
        if len(parts) not in (width,width+1):continue
        label=parts[0] if len(parts)>width else ''
        if label and not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{0,5}',label):continue
        cells=parts[-width:]
        if not all(_NUMBER.fullmatch(v) for v in cells):continue
        candidates.append((label,cells))
    if not candidates:return None,[]
    partial=len(candidates)!=len(readings)
    label,selected=max(candidates,key=lambda pair:(
        bool(pair[0]),sum(_score_num(c) for c in pair[1]),candidates.count(pair)))
    fields=[]
    if label:
        fields.append(_field('label',label,[l for l,_ in candidates],partial or any(not l for l,_ in candidates)))
    for j,value in enumerate(selected):
        fields.append(_field('number',value,[c[j] for _,c in candidates],partial))
    return '\t'.join(([label] if label else [])+selected),fields


_MEASURE=re.compile(r"^(?P<key>[A-Za-z][A-Za-z ./'_-]{0,30}?)(?P<sep>\s*(?:[=:]|\.--?|[—–])\s*)"
                    r"(?P<num>[+−-]?"+_DECIMAL+r"(?:[Ee][+−-]?\d+)?)\s+"
                    r"(?P<unit>[a-zA-Z°µμΩ%][A-Za-z°µμΩ%²³/0-9^]{0,12})"
                    r"(?P<tail>\.?|\s+\([+−-]?"+_DECIMAL+r"\s+[a-zA-Z°µμΩ%]+\)\.?)$")
_SECOND=re.compile(r"\(([+−-]?"+_DECIMAL+r")\s+([a-zA-Z°µμΩ%]+)\)")
_COMMON=set("C F K Pa kPa hPa MPa bar psi inHg mmHg m cm mm km mi ft in yd m² cm² km² ft² mi² mm² m³ cm³ mm³ g kg mg L mL s ms min h d kt mph m/s km/h Hz kHz MHz GHz V mV kV A mA W mW kW N J Wb Ohm Ω % °C °F".split())


def _label(text):
    return ''.join(c.lower() for c in text if c.isalpha())


def quantity_line(readings):
    """Suggest a literal reading of a labelled quantity; preserve conflicting alternatives."""
    parsed=[m for line in readings if (m:=_MEASURE.fullmatch(line.strip()))]
    if not parsed:return None,[]
    names=Counter(_label(m['key']) for m in parsed)
    label=names.most_common(1)[0][0]
    parsed=[m for m in parsed if _label(m['key'])==label]
    partial=len(parsed)!=len(readings)
    pairs=[(m['num'],m['unit']) for m in parsed]
    def score(m):
        values=[m['num']]
        alt=_SECOND.search(m['tail'])
        if alt:values.append(alt[1])
        return (bool(alt),m['unit'] in _COMMON,
                sum(_score_num(v) for v in values),pairs.count((m['num'],m['unit'])))
    choice=max(parsed,key=score)
    fields=[_field('number',choice['num'],[m['num'] for m in parsed],partial),
            _field('unit',choice['unit'],[m['unit'] for m in parsed],partial)]
    if choice['sep'].strip() in ('.-','—','–'):
        _risk(fields[0],'sign')
    alt=_SECOND.search(choice['tail'])
    if alt:
        pairs=[_SECOND.search(m['tail']) for m in parsed]
        for i,kind in [(1,'number'),(2,'unit')]:
            fields.append(_field(kind,alt[i],[v[i] for v in pairs if v],partial or not all(pairs)))
    return choice[0],fields


def _power_row(gray,box):
    """Return a baseline-aligned view of a detached raised final character."""
    import numpy as np
    import cv2
    l,t,r,b=box
    h=b-t
    if h<6 or t<h+1 or b+2>gray.shape[0] or r-l<5*h:return None
    row=gray[max(t-h,0):b+2,l:r]
    baseline=b-max(t-h,0)
    _,_,parts,_=cv2.connectedComponentsWithStats((row<200).astype('uint8'))
    top=baseline-h
    for x,y,w,ch,_ in sorted(parts[1:].tolist(),reverse=True):
        if not (.32*h<=ch<=.95*h and w>=2 and x>row.shape[1]-2*h
                and y<top and top<y+ch<=baseline-.23*h):
            continue
        if np.any(row[y+ch:baseline,x:x+w]<170):continue
        previous=row[top:baseline,max(x-h,0):x]
        if not (previous<170).any():continue
        if np.any(row[:baseline-3,x+w:]<170):continue
        canvas=np.full((h+4,x+round(h*.72)+2),255,np.uint8)
        canvas[:,:x]=row[top-2:baseline+2,:x]
        canvas[2:h+2,x+1:-1]=cv2.resize(row[y:y+ch,x:x+w],(canvas.shape[1]-x-2,h),interpolation=cv2.INTER_CUBIC)
        return canvas,bool(np.any(row[baseline-3:baseline,x+w:]<180))


def _superscript(text,period):
    return re.sub(r'([a-zA-ZµΩ])\s*([23])\.?$',lambda m:m[1]+('²' if m[2]=='2' else '³')+('.' if period else ''),text)


def _majority(values):
    return Counter(values).most_common(1)[0][0] if values else ''


def grid_evidence(gray,boxes,words):
    """Derive column lanes from repeated horizontal gaps, independently of OCR order.

    Map word boxes from the 3x observation to original pixels. A blank cell
    stays blank and a word crossing a column boundary is never split by text.
    """
    import numpy as np
    runs=[]
    for l,t,r,b in boxes:
        x=np.flatnonzero((gray[t:b]<180).any(axis=0))
        parts=np.split(x,np.where(np.diff(x)>max(6,b-t))[0]+1)
        runs.append([(int(a[0]),int(a[-1])+1) for a in parts if len(a)])
    # A leading narrow row marker is separate from the numeric columns.
    spans=[[pair for pair in row if pair[1]-pair[0]>=1.5*(box[3]-box[1])]
           for row,box in zip(runs,boxes)]
    models=[row for row in spans if 2<=len(row)<=10]
    if not models:return {}
    def fits(row,model):
        return (len(row)==len(model) and
                all(min(r,b)-max(l,a)>=.55*max(r-l,b-a)
                    for (l,r),(a,b) in zip(row,model)))
    model=max(models,key=lambda c:sum(fits(r,c) for r in models))
    anchors=[i for i,row in enumerate(spans) if fits(row,model)]
    if len(anchors)<2:return {}
    lanes=[(int(median(spans[i][j][0] for i in anchors)),
            int(median(spans[i][j][1] for i in anchors))) for j in range(len(model))]
    cuts=[(r+l)//2 for (_,r),(l,_) in zip(lanes,lanes[1:])]
    bounds=[max(0,lanes[0][0]-(boxes[anchors[0]][3]-boxes[anchors[0]][1]))]+cuts+[gray.shape[1]]
    result={}
    for i,(l,t,r,b) in enumerate(boxes):
        if i<min(anchors) or i>max(anchors)+1:continue
        cols=[[] for _ in lanes]
        for w in words:
            x,y,x2,y2=w.box
            if not t<=(y+y2)/6<=b:continue
            for j,(start,stop) in enumerate(zip(bounds,bounds[1:])):
                if x/3>=start-1 and x2/3<=stop+1:
                    cols[j].append((x,w.text))
                    break
        cells=[''.join(s for _,s in sorted(row)) for row in cols]
        if sum(bool(re.search(r'\d',c)) for c in cells)<2 and i not in anchors:continue
        locs=[[a,t,end,b] for a,end in zip(bounds,bounds[1:])]
        marker=any(end<=bounds[0] for a,end in runs[i])
        result[i]=(cells,locs,marker)
    return result


def _grid_line(reads,spatial):
    cells,boxes,marker=spatial
    width=len(cells)
    observations=[[] for _ in cells]
    labels=[]
    complete=0
    for line in reads:
        parts=line.split()
        if marker and parts and re.fullmatch(r'[A-Za-z][A-Za-z0-9]{0,5}',parts[0]):
            labels.append(parts.pop(0))
        if len(parts)!=width or not all(_SCI.fullmatch(v) for v in parts):
            continue
        complete+=1
        for cell,val in zip(observations,parts):cell.append(val)
    label=_majority(labels)
    fields=[]
    if marker:
        fields.append(_field('label',label,labels,len(labels)<2))
    for j,(raw,values,box) in enumerate(zip(cells,observations,boxes),1):
        vals=([raw] if raw else [])+values
        # Never move a neighbouring cell into an unobserved position.
        if not raw and complete<2:
            vals=[]
        chosen=max(vals,key=lambda s:(_score_num(s),vals.count(s)),default='')
        if raw and _SCI.fullmatch(raw) and raw.startswith(('-','+','−')):
            chosen=raw
        f=_field('number',chosen,vals,not raw or complete<2)
        f.update(box=box,column=j)
        if not raw:_risk(f,'alignment')
        if not _SCI.fullmatch(chosen):_risk(f,'exponent')
        fields.append(f)
    return '\t'.join(f['text'] or '[?]' for f in fields),fields,label


def _table_header(readings):
    def grade(s):
        units=re.findall(r'\(([A-Za-z0-9µμΩ°²³/^]+)\)',s)
        return (len(units),int('=' in s),readings.count(s),-sum(not c.isascii() for c in s),len(s))
    return max(readings,key=grade)


def _locator(text):
    """Stable part of a label, excluding all readings."""
    return _label(re.split(r'[:=—]|\.--|\d',text or '',1)[0])


def _anchor(lines,line,index,total):
    key=_locator(line)
    if not key:return None
    if len(lines)==total and _locator(lines[index])==key:return index
    hits=[i for i,s in enumerate(lines) if _locator(s)==key]
    return hits[0] if len(hits)==1 else None


def _record(lines,box,row,label,values,offset=1):
    for j,value in enumerate(values,offset):
        value.update(row=row,column=j,box=list(box),label=label[:64])
        lines.append(value)


def _identifier(text):
    # Codes in headings, parenthesised instrument codes and trailing IDs.
    m=re.search(r"^([0-9]{5,})(?:\s|$)|\(([A-Z]{3,8})\)|\s(\d{5,})$",text)
    return next((t for t in m.groups() if t),'') if m else ''


def review_rows(original,rows,boxes,table,grid=None):
    """Return a tentative text and field evidence. Row numbers start at one."""
    base=original.splitlines()
    out=[];fields=[]
    width=(len(next(iter(grid.values()))[0]) if grid else 0) if table else 0
    if table and not width:return original,[]
    row_index={}
    for i,(reads,box) in enumerate(zip(rows,boxes)):
        if grid and i in grid:
            line,items,label=_grid_line(reads,grid[i])
            for item in items:
                item.update(row=i+1,label=label)
                item.setdefault("column",0)
                item.setdefault("box",list(box))
                fields.append(item)
            out.append(line)
            continue
        group=[s for s in reads if s and len(s)<=240]
        if not group:
            if width:return original,[]
            continue
        if width:
            line,values=table_line(reads,width)
            tag=next((s for s in group if re.fullmatch(r'[A-Za-z]\s*=\s*\d{1,6}',s)),None)
            if line is not None:
                label=values[0]['text'] if values[0]['kind']=='label' else ''
                _record(fields,box,i+1,label,values,0 if label else 1)
            elif tag:
                line=tag
                ids=[re.split('=',s)[-1].strip() for s in group if '=' in s]
                _record(fields,box,i+1,line[0],[_field('identifier',line.split('=')[1].strip(),ids,len(ids)!=len(group))])
            else:
                line=_table_header(group)
                units=re.findall(r'\(([A-Za-z0-9µμΩ°²³/^]+)\)',line)
                if units:
                    unitrows=[re.findall(r'\(([A-Za-z0-9µμΩ°²³/^]+)\)',s) for s in group]
                    values=[_field('unit',u,[ur[j] for ur in unitrows if len(ur)==len(units)],
                               any(len(ur)!=len(units) for ur in unitrows)) for j,u in enumerate(units)]
                    _record(fields,box,i+1,'',values)
                elif i<min(grid) and re.fullmatch(r'\d{1,10}',line):
                    # The identifier was observed but its header was lost.
                    field=_field('identifier',line,group,True)
                    _risk(field,'alignment')
                    _record(fields,box,i+1,'',[field])
                elif re.search(r'\d.*[Ee][+-]',line):
                    unknown=_field('number','',[],True)
                    _risk(unknown,'alignment')
                    _record(fields,box,i+1,'',[unknown],0)
            out.append(line)
            continue
        winner=_majority(group)
        idx=_anchor(base,winner,i,len(rows))
        if idx is not None:
            if idx in row_index:
                idx=None
            else:
                row_index[idx]=i
        observed=base[idx] if idx is not None else ''
        values=[observed,*group] if observed else group
        line,items=quantity_line(values)
        if line and items:
            if len(group)<len(reads):
                for field in items:_risk(field,'incomplete')
            if idx is not None:
                # A damaged primary can be displaced only by a matching label.
                if _locator(line)==_locator(observed):
                    base[idx]=line
                    if line!=observed:
                        for field in items:
                            if field['text'] not in observed or not _MEASURE.fullmatch(observed):
                                _risk(field,'preview')
                        if (idx and re.fullmatch(r'[.·][23]',base[idx-1].strip())
                                and any(s in line for s in ('²','³'))):
                            base[idx-1]=None
                else:
                    for field in items:_risk(field,'alignment')
            else:
                for field in items:_risk(field,'alignment')
            _record(fields,box,i+1,_MEASURE.fullmatch(line)['key'],items)
            continue
        ids=[_identifier(s) for s in group]
        if any(ids) and (i in (0,len(rows)-1) or '(' in winner):
            v=_identifier(observed) or _majority([s for s in ids if s])
            _record(fields,box,i+1,'',[_field('identifier',v,ids,not all(ids))])
    text='\n'.join(out) if width else '\n'.join(v for v in base if v is not None)
    if not width and base==original.splitlines():
        text=original
    for field in fields:
        n=field['row']-1
        field['observations']=list(dict.fromkeys(r[:240] for r in rows[n] if r))
        if field['kind']=='identifier' and not width and field['text'] not in text:
            _risk(field,'alignment')
    if not fields or len(text)>12000 or len(fields)>256:return original,[]
    if width and (len(text)<.60*len(original) or sum(f['kind']=='number' for f in fields)<width*2):
        return original,[]
    return text,fields


def review_technical(reader,frame,text,other,words=()):
    """Review a small numeric panel. Extra observations remain local and bounded."""
    if not callable(getattr(reader.engine,'windows_details',None)):
        return text,[]
    import cv2
    evidence=text+'\n'+(other or '')
    table=len(re.findall(r'[A-Za-z0-9][Ee][+−-]\d{1,3}',evidence))>=4
    labels=re.findall(r'(?m)^[A-Za-z][A-Za-z ._-]{0,30}(?:[=:]|\.?[—–-]+)\s*[+−-]?\d',evidence)
    if not table and not labels:
        return text,[]
    strips,boxes=_strip_rows(frame)
    if not strips:return text,[]
    if not table and len(strips)<3 and not any(_MEASURE.fullmatch(s.strip()) for s in evidence.splitlines()):
        return text,[]
    powers={}
    grid=None
    if table:
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        if not words and max(gray.shape)*3<=4096:
            enlarged=cv2.resize(frame,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
            _,words=reader.engine.windows_details(enlarged)
        grid=grid_evidence(gray,boxes,words)
        if not grid:return text,[]
    if not table:
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        # Detect a raised glyph using ink, not an expected unit or answer.
        for i,box in enumerate(boxes):
            transformed=_power_row(gray,box)
            if transformed is not None:
                strips[i],powers[i]=transformed
    # Three bounded views: unthresholded, light ink and a darker control.
    views=[_read_strips(reader.engine,strips,k,t) for k,t in
           ([(4,0),(5,200),(5,150)] if table else [(4,0),(5,200),(5,185)])]
    for view in views:
        for i,period in powers.items():view[i]=_superscript(view[i],period)
    return review_rows(text,list(zip(*views)),boxes,table,grid)


def export_fields(items):
    """Validate evidence restored from a batch or passed into the export API."""
    def string(x,limit=256):
        if not isinstance(x,str) or len(x)>limit or '\0' in x:
            raise ValueError('Invalid field text')
        return x
    def strings(values,n):
        if not isinstance(values,list) or len(values)>n:
            raise ValueError('Invalid observation count')
        return [string(v) for v in values]
    if not isinstance(items,list) or len(items)>256:
        raise ValueError('Invalid number of fields')
    out=[]
    for v in items:
        if (not isinstance(v,dict) or v.get('kind') not in ('identifier','label','number','unit')
                or type(v.get('confirmed')) is not bool or type(v.get('review_required')) is not bool
                or type(v.get('row')) is not int or not 1<=v['row']<=36
                or type(v.get('column')) is not int or not 0<=v['column']<=64):
            raise ValueError('Invalid field metadata')
        box=v.get('box')
        if (not isinstance(box,list) or len(box)!=4 or
                any(type(t) is not int or not 0<=t<=16000000 for t in box)
                or box[2]<=box[0] or box[3]<=box[1]):
            raise ValueError('Invalid field region')
        out.append(dict(kind=v['kind'],text=string(v.get('text')),label=string(v.get('label'),64),
                        row=v['row'],column=v['column'],box=box,
                        reasons=strings(v.get('reasons'),16),
                        alternatives=strings(v.get('alternatives'),8),
                        observations=strings(v.get('observations',[]),4),
                        confirmed=v['confirmed'],review_required=v['review_required']))
        if v['confirmed']:
            actual=string(v.get('reviewed_value'))
            if not actual.strip() or '\n' in actual or '\r' in actual:
                raise ValueError('Invalid confirmation')
            out[-1]['reviewed_value']=actual
    return out
