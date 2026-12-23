import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ex import *; import ex2; from ex2 import *; from parse import nk
from concurrent.futures import ProcessPoolExecutor
from PIL import Image,ImageDraw
import io
def mid(r): return fitz.Point((r.x0+r.x1)/2,(r.y0+r.y1)/2)
def goth(f): 
    f=f.encode('latin1','ignore').decode('cp932','ignore') if any(ord(c)>127 for c in f) else f
    return 'ゴシック' in f or 'Gothic' in f
def isblank(r,cs):
    if not(18<r.width<80 and 9<r.height<22): return None
    ins=[c for c in cs if r.contains(mid(c[1]))]
    if len(ins)<=1 and (not ins or nk(ins[0][0]) in 'ABCDEアイウエオ'): return ''.join(nk(c[0]) for c in ins)
    return None
def boxes(dr,cs,b):
    H=[r for r,x in dr if r.height<1.2 and 17<r.width<85 and b.intersects(r)]; B=[]
    for t in H:
        for u in H:
            if 9<u.y0-t.y0<20 and abs(t.x0-u.x0)<1.8 and abs(t.x1-u.x1)<1.8:
                r=fitz.Rect(t.x0,t.y0,u.x1,u.y1)
                if isblank(r,cs) is not None: B.append(r)
    return B+[fitz.Rect(r) for r,x in dr if b.intersects(r) and isblank(r,cs) is not None]
FIG=json.load(open('figs.json')) if os.path.exists('figs.json') else {}
def segs(cs):
    """text segments: runs on a baseline with gap<10"""
    S=[]
    for c in sorted([c for c in cs if c[2]>=8.5],key=lambda c:(round(c[4][1]/2.5),c[1].x0)):
        for s in reversed(S[-8:]):
            if abs(s['y']-c[4][1])<2.6 and -2<c[1].x0-s['r'].x1<10: s['r']|=c[1]; s['t']+=nk(c[0]); break
        else: S.append({'y':c[4][1],'r':fitz.Rect(c[1]),'t':nk(c[0]),'g':goth(c[3]) and c[0] in '0123456789'})
    return S
def figs3(p,cs,dr,b):
    cc=[c for c in cs if b.contains(mid(c[1]))]
    bl=boxes(dr,cc,b);R=[]
    for r,x in dr:
        if not b.intersects(r) or r.width>b.width*.97 and r.height>100: continue
        z=isblank(r,cc)
        if z is not None: bl.append(fitz.Rect(r)); continue
        if r.height<1.5 and r.width<150 or r.width<1.5 and r.height<22 and any(abs(r.x0-k.x0)<2 or abs(r.x1-k.x1)<2 for k in bl if abs(k.y0-r.y0)<3): continue      # fraction bars / overlines / wires
        if any(fitz.Rect(k.x0-1.5,k.y0-1.5,k.x1+1.5,k.y1+1.5).contains(r) for k in bl): continue
        R.append(fitz.Rect(r))
    # root signs: small non-line glyph drawings near text are ignored by count threshold
    cl=[]
    for r in R:
        e=fitz.Rect(r.x0-16,r.y0-12,r.x1+16,r.y1+12); n=[e,1]
        for h in [c for c in cl if c[0].intersects(e)]: n[0]|=h[0]; n[1]+=h[1]; cl.remove(h)
        cl.append(n)
    ch=True
    while ch:
        ch=False
        for i in range(len(cl)):
            for j in range(i+1,len(cl)):
                if cl[i][0].intersects(cl[j][0]): cl[i][0]|=cl[j][0]; cl[i][1]+=cl[j][1]; cl.pop(j); ch=True;break
            if ch:break
    F=[fitz.Rect(c[0].x0+12,c[0].y0+9,c[0].x1-12,c[0].y1-9) for c in cl if c[1]>=2 and c[0].width>60 and c[0].height>42]
    if not F: return [],bl
    S=segs(cc); lm=min(s['r'].x0 for s in S)
    optx=[s['r'].x0 for s in S if s['g']]
    def body(s): 
        return s['r'].x0<lm+60 and len(s['t'])>12 or s['g'] or len(s['t'])>26
    rowopt=[s for s in S if s['g']]
    for _ in range(4):
        for i,f in enumerate(F):
            e=fitz.Rect(f.x0-22,f.y0-12,f.x1+22,f.y1+14)
            for s in S:
                if body(s) or not e.intersects(s['r']): continue
                if any(abs(o['y']-s['y'])<3 and o['r'].x0<s['r'].x0 and s['r'].x0<f.x0 for o in rowopt) : continue
                if not f.contains(s['r']): f|=s['r']; F[i]=f; e=fitz.Rect(f.x0-22,f.y0-12,f.x1+22,f.y1+14)
        G=[]
        for f in F:
            for g in G:
                if g.intersects(fitz.Rect(f.x0-60,f.y0+4,f.x1+60,f.y1-4)) or g.intersects(f): g|=f; break
            else: G.append(fitz.Rect(f))
        F=G
    return [(fitz.Rect(f.x0-4,f.y0-3,f.x1+4,f.y1+3))&b for f in F],bl
def tdraft(cs,b,F,bl):
    F=[fitz.Rect(f) for f in F]
    cc=[(('⟦%s⟧'%c[0] if goth(c[3]) and c[0] in '0123456789' else '〚%s〛'%c[0] if goth(c[3]) and c[0] in 'アイウエオ' and c[1].x0<b.x0+75 else nk(c[0])),)+tuple(c[1:]) for c in cs if b.contains(fitz.Point(c[4][0]+1,c[4][1]-3)) and not any(f.contains(mid(c[1])) for f in F)]
    toks=[]
    U=[]
    for r in bl:
        if any(abs(r.x0-u.x0)<3 and abs(r.y0-u.y0)<3 for u in U) or any(f.contains(mid(r)) for f in F): continue
        U.append(r); ins=[c for c in cc if r.contains(mid(c[1]))]
        toks.append(('{%s}'%''.join(c[0] for c in ins),r,11,'',(r.x0,(ins[0][4][1] if ins else r.y1-4))))
        cc=[c for c in cc if c not in ins]
    rows=[]
    for c in sorted([c for c in cc if c[2]>=8.5]+toks,key=lambda c:c[4][1]):
        best=[r for r in rows if abs(r['y']-c[4][1])<(5 if c[0][0]=='{' else 2.4)]
        if best: best[-1]['c'].append((0,)+c)
        else: rows.append({'y':c[4][1],'c':[(0,)+c]})
    for c in [c for c in cc if c[2]<8.5]:
        rs=[r for r in rows if -9<c[4][1]-r['y']<6 and any(-3<c[1].x0-k[2].x1<22 for k in r['c'])]
        if rs: r=min(rs,key=lambda r:abs(c[4][1]-r['y'])); d=c[4][1]-r['y']; r['c'].append((1 if d>.6 else -1 if d<-2 else 0,)+c)
        else: rows.append({'y':c[4][1],'c':[(0,)+c]})
    rows.sort(key=lambda r:r['y']); out=[]
    for r in rows:
        r['c'].sort(key=lambda c:c[2].x0); s='';px=None;st=0
        for c in r['c']:
            g=0 if px is None else c[2].x0-px
            if c[0]!=st:
                if st: s+='>'
            if g>13: s+='\t'
            elif g>3.2 and s and re.match(r'[!-~]',c[1][0]) and re.match(r'[!-~]',s[-1]): s+=' '
            if c[0]!=st and c[0]: s+='_<' if c[0]>0 else '^<'
            st=c[0]; s+=c[1]; px=c[2].x1
        if st: s+='>'
        s=s.replace('⟧⟦','').replace('⟧\t','⟧')
        out.append((min(c[2].x0 for c in r['c']),r['y'],s))
    return out
def parse3(q,L):
    T=[];O={};last=None;hdr=None;ox=None;ly=0
    for i,(x,y,s) in enumerate(L):
        s=re.sub(r'\s*(\{[^}]*\})\s*',r'\1',s)
        if re.match(r'^\(F[A-Z]\d+',s): continue
        if i==0: s=re.sub(r'^[^⟦]{0,5}⟦\d+⟧\s*','',s) if re.match(r'^[^⟦]{0,5}⟦\d+⟧',s) else re.sub(r'^(⟦\d+⟧|[AB－–ー\-‐−― \t])+','',s); T.append(s); ly=y; continue
        if re.match(r'^[A-E](\t[B-E])+\t?$',s): hdr=s.count('\t')+1; continue
        if last and re.match(r'^〚',s): last=None
        if '⟦' in s:
            pre,*r=re.split(r'(?=⟦\d+⟧)',s)
            if pre.strip():
                if T: T[-1]+=pre.strip()
            for t in r:
                m=re.match(r'⟦(\d+)⟧\s*(.*)',t); O[int(m[1])]=m[2].strip(); last=int(m[1]);ox=x
            ly=y;lo=True; continue
        if last and x<ox+14 and x>ox and y-ly<26: O[last]+=s; ly=y; continue
        if last: ox=-99
        if re.match(r'^〚.〛',s): T.append(re.sub(r'^〚(.)〛\s*',r'\1　',s))
        elif re.match(r'^\(\d+\)',s): T.append(s)
        elif x<112: T[-1]+=s
        else: T.append('??'+s)
        ly=y
    o=[O[k].replace('\t','｜') if hdr or q[0]=='A' else O[k].replace('\t',' ') for k in sorted(O)]
    ok=sorted(O)==list(range(1,len(O)+1))
    return [re.sub('[〚〛]','',t).replace('\t',' ') for t in T],o,ok,hdr
def run(f):
    k=os.path.basename(f)[:-4]; a=answers('pdf/%s-kaitou.pdf'%k); d,o=load(f); os.makedirs('out/'+k,exist_ok=True)
    meta={'ans':a,'q':{}}; txt=''
    for q,pi,p,cs,dr,b in regions(o):
        fg,_=figs3(p,cs,dr,b); fg=[fitz.Rect(r[:4]) for r in FIG[k][q]] if q in FIG.get(k,{}) else fg; bl=boxes(dr,[c for c in cs if b.contains(mid(c[1]))],b); T,O,ok,hdr=parse3(q,tdraft(cs,b,fg,bl))
        meta['q'][q]={'page':pi,'box':list(b),'figs':[list(r) for r in fg],'text':'\n'.join(T),'opts':O}
        px=p.get_pixmap(dpi=130,clip=b,colorspace='gray'); im=Image.frombytes('L',(px.width,px.height),px.samples).quantize(4).convert('L'); im.save('out/%s/%s.webp'%(k,q.lower()),lossless=True,method=6)
        txt+='## %s ans=%s figs=%s%s\n%s\nO: %s\n'%(q,a[q],[[round(v) for v in r] for r in fg],'' if ok else ' BADOPT','\n'.join(T),' / '.join(O))
    open('out/%s/auto.txt'%k,'w').write(txt); json.dump(meta,open('out/%s/meta.json'%k,'w'),ensure_ascii=False)
    for pi,(p,*_) in enumerate(o):
        px=p.get_pixmap(dpi=100); im=Image.frombytes('RGB',(px.width,px.height),px.samples); dd=ImageDraw.Draw(im); s=100/72
        for v in range(50,1040,50):
            dd.line([0,v*s,im.width,v*s],fill=(170,205,255)); dd.text((2,v*s-11),str(v),fill='blue'); dd.text((im.width-26,v*s-11),str(v),fill='blue')
        for v in range(50,730,50):
            dd.line([v*s,40,v*s,im.height],fill=(170,205,255)); dd.text((v*s+2,40),str(v),fill='blue')
        for q,m in meta['q'].items():
            if m['page']==pi:
                for g in m['figs']: dd.rectangle([v*s for v in g],outline='red',width=2)
        im.crop((0,38,im.width,im.height-70)).save('out/%s/p%d.png'%(k,pi))
    return k,sum(len(m['figs']) for m in meta['q'].values()),txt.count('BADOPT'),txt.count('??'),txt.count('□'),txt.count('{')
if __name__=='__main__':
    import glob
    fs=[f for f in sorted(glob.glob('pdf/202[2-6]-0*.pdf')) if 'kaitou' not in f and (len(sys.argv)<2 or sys.argv[1] in f)]
    with ProcessPoolExecutor(4) as e:
        for r in e.map(run,fs): print(*r)
