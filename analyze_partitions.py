#!/usr/bin/env python3
"""Read-only DWG/DXF natural drawing panel analysis.
Produces inventory.json and natural_partition_candidates.json.
It never writes to the input drawing.
"""
import argparse, json, math, re
from collections import defaultdict, Counter
from pathlib import Path
import ezdxf

def xy(p): return float(p.x), float(p.y)
def bbox(e):
    t=e.dxftype()
    try:
        if t == 'LINE':
            a,b=xy(e.dxf.start),xy(e.dxf.end)
            return [min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])]
        if t in ('TEXT','MTEXT'):
            p=xy(e.dxf.insert); raw=e.dxf.text if t=='TEXT' else e.text
            h=float(getattr(e.dxf,'height',getattr(e.dxf,'char_height',1)) or 1)
            w=max(h,len(str(raw))*h*.5)
            return [p[0],p[1],p[0]+w,p[1]+h]
        if t=='INSERT':
            p=xy(e.dxf.insert); return [p[0],p[1],p[0],p[1]]
    except Exception: pass
    return None
def merge(bs):
    return [min(b[0] for b in bs),min(b[1] for b in bs),max(b[2] for b in bs),max(b[3] for b in bs)] if bs else None
def components(rows, cell):
    cells=defaultdict(list)
    for i,(_,b) in enumerate(rows):
        for x in range(math.floor(b[0]/cell),math.floor(b[2]/cell)+1):
            for y in range(math.floor(b[1]/cell),math.floor(b[3]/cell)+1): cells[x,y].append(i)
    adj=[set() for _ in rows]
    for ids in cells.values():
        for i in ids: adj[i].update(ids)
    seen=set(); out=[]
    for i in range(len(rows)):
        if i in seen: continue
        q=[i]; seen.add(i); c=[]
        while q:
            j=q.pop(); c.append(j)
            for k in adj[j]:
                if k not in seen: seen.add(k); q.append(k)
        out.append(c)
    return out
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('input'); ap.add_argument('--output-dir',required=True); ap.add_argument('--cell',type=float,default=80)
    a=ap.parse_args(); src=Path(a.input); out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
    doc=ezdxf.readfile(src); ms=doc.modelspace(); counts=Counter(); lines=[]; texts=[]; inserts=[]; allb=[]
    for e in ms:
        counts[e.dxftype()]+=1; b=bbox(e)
        if b: allb.append(b)
        if e.dxftype()=='LINE' and b: lines.append((e,b))
        elif e.dxftype() in ('TEXT','MTEXT') and b: texts.append((e,b))
        elif e.dxftype()=='INSERT' and b: inserts.append((e,b))
    text_rows=[]
    for e,b in texts:
        raw=e.dxf.text if e.dxftype()=='TEXT' else e.text
        raw=re.sub(r'\\P',' ',str(raw)); raw=re.sub(r'\\[A-Za-z][^;]*;','',raw).strip()
        if raw: text_rows.append({'type':e.dxftype(),'text':raw[:200],'bbox':[round(v,3) for v in b],'layer':e.dxf.layer})
    comps=components(lines,a.cell); cand=[]
    for n,c in enumerate(sorted(comps,key=len,reverse=True),1):
        bb=merge([lines[i][1] for i in c]); x0,y0,x1,y1=bb; pad=max(30,min(120,max(x1-x0,y1-y0)*.08)); near=[]
        for t in text_rows:
            q=t['bbox']; tx=(q[0]+q[2])/2; ty=(q[1]+q[3])/2
            if x0-pad<=tx<=x1+pad and y0-pad<=ty<=y1+pad: near.append(t['text'])
        cand.append({'candidate_id':n,'line_count':len(c),'bbox':[round(v,3) for v in bb],'nearby_text':near[:30]})
    inv={'input':str(src.resolve()),'modelspace_entity_counts':dict(counts),'line_count':len(lines),'text_count':len(texts),'insert_count':len(inserts),'overall_bbox':merge(allb),'cell':a.cell}
    (out/'inventory.json').write_text(json.dumps(inv,ensure_ascii=False,indent=2),encoding='utf-8')
    report={'inventory':inv,'meaningful_text':text_rows,'line_coarse_candidates':cand,'warning':'Candidates are not final natural partitions; confirm by frame/title/repeated-layout evidence.'}
    (out/'natural_partition_candidates.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'inventory':inv,'candidate_count':len(cand),'report':str(out/'natural_partition_candidates.json')},ensure_ascii=False))
if __name__=='__main__': main()
