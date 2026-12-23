import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ex import *
import io
from PIL import Image,ImageDraw
def foot(cs,p):
    F=[c for c in cs if c[0]=='F' and c[4][1]>p.rect.height*.88 and any(k[0]=='A' and abs(k[4][1]-c[4][1])<2 and 0<k[1].x0-c[1].x0<12 for k in cs)]
    return min([c[4][1] for c in F])-3 if F else p.rect.height*0.95
def lab(ch): return {'Ａ':'A','Ｂ':'B','Ｃ':'C','Ｄ':'D','Ｅ':'E'}.get(ch,ch)
def draft(p,cs,dr,box,fig):
    """text rows of region box, chars in figs excluded, blanks boxes -> {A}"""
    cc=[c for c in cs if box.contains(fitz.Point((c[1].x0+c[1].x1)/2,(c[1].y0+c[1].y1)/2)) and not any(f.contains(fitz.Point((c[1].x0+c[1].x1)/2,(c[1].y0+c[1].y1)/2)) for f in fig)]
    bl=[]
    for r,x in dr:
        if 18<r.width<75 and 9<r.height<22 and box.contains(r) and not any(f.intersects(r) for f in fig):
            if not any(abs(r.x0-b.x0)<4 and abs(r.y0-b.y0)<4 for b in bl): bl.append(fitz.Rect(r))
    used=set(); toks=[]
    for b in bl:
        ins=[i for i,c in enumerate(cc) if b.contains(fitz.Point((c[1].x0+c[1].x1)/2,(c[1].y0+c[1].y1)/2))]
        t=''.join(lab(cc[i][0]) for i in ins)
        if len(t)<=1:
            used|=set(ins); toks.append(('{%s}'%t if t else '□',b,11,'',(b.x0,b.y1-3.5)))
    cc=[c for i,c in enumerate(cc) if i not in used]
    rows=[]
    for c in sorted([c for c in cc if c[2]>=8.5]+toks,key=lambda c:c[4][1]):
        best=None
        for r in rows:
            if abs(r['y']-c[4][1])<(4.5 if c[0][0]in'{□' else 2.2): best=r
        if best: best['c'].append(c)
        else: rows.append({'y':c[4][1],'c':[c]})
    for c in [c for c in cc if c[2]<8.5]:
        rs=[r for r in rows if r['c'] and -9<c[4][1]-r['y']<6 and any(abs(c[1].x0-k[1].x1)<25 or abs(c[1].x1-k[1].x0)<25 for k in r['c'])]
        if rs:
            r=min(rs,key=lambda r:abs(c[4][1]-r['y'])); d=c[4][1]-r['y']
            r['c'].append((('_' if d>0.6 else '^' if d<-2 else '')+c[0],)+c[1:])
        else: rows.append({'y':c[4][1],'c':[c]})
    rows.sort(key=lambda r:r['y']); L=[]
    for r in rows:
        r['c'].sort(key=lambda c:c[1].x0); s='';px=None
        for c in r['c']:
            g=0 if px is None else c[1].x0-px
            if g>14: s+='  ' if g<40 else ' ‖ '
            elif g>3.2 and re.match(r'[!-~]',c[0]) and s and re.match(r'[!-~]',s[-1]): s+=' '
            s+=c[0]; px=c[1].x1
        s=re.sub(r'((?:_[^_^{])+)',lambda m:'_<'+m[1].replace('_','')+'>' if '_<' not in m[1] else m[1],s)
        s=re.sub(r'((?:\^[^_^{])+)',lambda m:'^<'+m[1].replace('^','')+'>',s)
        L.append((round(min(c[1].x0 for c in r['c'])),s))
    return L
def figs(p,cs,dr,box):
    R=[]
    for r,x in dr:
        if not box.intersects(r): continue
        if 18<r.width<75 and 9<r.height<22:
            ins=[c for c in cs if r.contains(fitz.Point((c[1].x0+c[1].x1)/2,(c[1].y0+c[1].y1)/2))]
            if len(ins)<=1 and (not ins or lab(ins[0][0]) in 'ABCDEアイウエオ') and not (ins and False): R.append((fitz.Rect(r),0)); continue
        if r.height<1.2 and r.width<130: R.append((fitz.Rect(r),0)); continue
        R.append((fitz.Rect(r),1))
    cl=[]
    for r,k in [x for x in R if x[1]]:
        e=fitz.Rect(r.x0-9,r.y0-9,r.x1+9,r.y1+9); 
        hit=[c for c in cl if c[0].intersects(e)]
        n=[fitz.Rect(e),1]
        for h in hit: n[0]|=h[0]; n[1]+=h[1]; cl.remove(h)
        cl.append(n)
    ch=True
    while ch:
        ch=False
        for i in range(len(cl)):
            for j in range(i+1,len(cl)):
                if cl[i][0].intersects(cl[j][0]): cl[i][0]|=cl[j][0]; cl[i][1]+=cl[j][1]; cl.pop(j); ch=True;break
            if ch:break
    return [c[0]&box for c in cl if c[1]>=4 and c[0].width>55 and c[0].height>40]
def answers(path):
    t=''.join(pg.get_text() for pg in fitz.open(path)); t=N(t)
    import subprocess
    t=N(subprocess.run(['pdftotext','-layout',path,'-'],capture_output=True,text=True).stdout)
    A={}; B=[]
    for l in t.split('\n'):
        m=re.search(r'〔\s*A\s*[-－–]\s*(\d+)\s*〕\s+(\d)',l)
        if m: A[int(m[1])]=int(m[2])
        m=re.search(r'([アイウエオ])\s+(\d+)\s*$',l)
        if m: B.append((m[1],int(m[2])))
    assert len(A)==20 and len(B)==25 and ''.join(b[0] for b in B)=='アイウエオ'*5,(path,len(A),len(B))
    a={'A%d'%k:v for k,v in A.items()}
    for i in range(5): a['B%d'%(i+1)]=[b[1] for b in B[i*5:i*5+5]]
    return a
def regions(o):
    for pi,(p,cs,dr,rows,st) in enumerate(o):
        for i,(q,y) in enumerate(st):
            y1=st[i+1][1]-13 if i+1<len(st) else foot(cs,p)
            cc=[c for c in cs if y-13<c[4][1]<y1 and c[1].y1<p.rect.height*.97]
            cc=[c for c in cc if not(c[4][1]>p.rect.height*.90 and i+1==len(st) and False)]
            ft=[r for r in rows if re.match(r'^[（(]F[A-Z]\d+-\d+[)）]$',''.join(c[0] for c in r['c']))]
            fy=min([r['y']-14 for r in ft] or [1e9])
            fs={(c[4][0],c[4][1]) for r in ft for c in r['c']}; cc=[c for c in cc if (c[4][0],c[4][1]) not in fs]; fy=min([r['y']-4 for r in ft] or [1e9])
            b=fitz.Rect(min(c[1].x0 for c in cc)-4,y-13,max(c[1].x1 for c in cc)+4,max(c[4][1] for c in cc)+6)
            for r,x in dr:
                if y-14<r.y0 and r.y1<min(y1,fy)+6 and r.width<p.rect.width*.9 and r.height<700: b|=fitz.Rect(r.x0-3,r.y0-3,r.x1+3,r.y1+3)
            b.y1=min(b.y1,y1+2)   # 次の問題の1行目を写し込まない
            yield q,pi,p,cs,dr,b&p.rect
if __name__=='__main__':
    for f in sorted(glob.glob('pdf/202[2-6]-0*.pdf')) if (glob:=__import__('glob')) else []:
        if 'kaitou' in f: continue
        k=os.path.basename(f)[:-4]; a=answers('pdf/%s-kaitou.pdf'%k)
        d,o=load(f); os.makedirs('out/'+k,exist_ok=True); T=''; meta={'ans':a,'q':{}}
        for q,pi,p,cs,dr,b in regions(o):
            fg=figs(p,cs,dr,b)
            # include nearby short text
            for i,r in enumerate(fg):
                pass
            meta['q'][q]={'page':pi,'box':[round(v,1) for v in b],'figs':[[round(v,1) for v in r] for r in fg]}
            px=p.get_pixmap(dpi=150,clip=b,colorspace='gray'); im=Image.frombytes('L',(px.width,px.height),px.samples); im.save('out/%s/%s.webp'%(k,q.lower()),quality=60,method=6)
            T+='## %s  ans=%s figs=%s w=%d\n'%(q,a[q],[[round(v) for v in r] for r in fg],b.width)
            T+='\n'.join('%d\t%s'%x for x in draft(p,cs,dr,b,fg))+'\n'
        open('out/%s/draft.txt'%k,'w').write(T); json.dump(meta,open('out/%s/meta.json'%k,'w'))
        # overview pages with fig rects
        for pi,(p,*_) in enumerate(o):
            px=p.get_pixmap(dpi=100); im=Image.frombytes('RGB',(px.width,px.height),px.samples); dd=ImageDraw.Draw(im); s=100/72
            for q,m in meta['q'].items():
                if m['page']==pi:
                    dd.rectangle([v*s for v in m['box']],outline='blue')
                    for g in m['figs']: dd.rectangle([v*s for v in g],outline='red',width=2)
            im.save('out/%s/p%d.png'%(k,pi))
        print(k,len(meta['q']),sum(len(m['figs']) for m in meta['q'].values()))
