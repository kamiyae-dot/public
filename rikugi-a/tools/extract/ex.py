# PDF -> per question lines, blanks, figures
import pymupdf as fitz,re,sys,json,os
Q=re.compile(r'^([AＡBＢ])\s*[－–ー\-‐−―]\s*([0-9０-９]{1,2})')
N=lambda s:s.translate(str.maketrans('０１２３４５６７８９ＡＢ','0123456789AB'))
GM={int(x[:4]):x[4:] for x in '''1857e 3037j 28702 3095π 3033f 3047t 1832F 1870r 3087θ 2879− 3279d 3419{ 3423} 3493√ 2016θ 2024π 1858f 1872t 3031d 28691 28680 2019λ 1827A 1833G 1845S 1831E 1844R 28746 2901Q 2885A 2897M 1829C 1840N 4672( 4673) 1828B 28713 3436( 3495√ 3006E 3160b 3015N 31160 3440) 28768 28735 1846T 2898N 2878+ 3021T 3146N 3126+ 31171 2028τ 2033ω 1862j 1868p 1856d 1866n 3533Σ 1853a 3041n 2913c 2929s 1854b 2880= 2886B 2893I 1873u 1863k 2903S 3038k 2919i 2924n 2976π 3104ω 1877y 1876x 1834H 1878z 3435( 3439) 1851Y 1850X 3627| 4698| 3161c 31193 3343π 31204 28724 1842P 1865m 2015η 3086η 2902R 2895K 2889E 3415/ 1839M 3177s 3036i 1871s 1875w 3046s 2030φ 2914d 2916f 2157A 2161E 2923m 2026σ'''.split()}
def inter(a,b): 
    r=fitz.Rect(a)&fitz.Rect(b); return 0 if r.is_empty else r.width*r.height
def load(path):
    d=fitz.open(path); out=[]
    for pn,p in enumerate(d):
        cs=[]; gm={}
        for tr in p.get_texttrace():
            for u,g,oo,bb in tr['chars']:
                if u in(0x25a1,0xfffd) and g in GM: gm[round(oo[0]),round(oo[1])]=GM[g]
        for b in p.get_text('rawdict')['blocks']:
            for l in b.get('lines',[]):
                for s in l['spans']:
                    for c in s['chars']:
                        ch=c['c']
                        if ch in '□\ufffd' and ch: ch=next((gm[a] for a in ((round(c['origin'][0])+i,round(c['origin'][1])+j) for i in(0,1,-1) for j in (0,1,-1)) if a in gm),ch)
                        if ch.strip(): cs.append((ch,fitz.Rect(c['bbox']),s['size'],s['font'],c['origin']))
        dr=[(x['rect'],x) for x in p.get_drawings()]
        foot=[c for c in cs if c[1].y0>p.rect.height*0.9]
        # rows by baseline
        rows=[]
        for c in sorted([c for c in cs if c[2]>=8.5],key=lambda c:(c[4][1],c[1].x0)):
            for r in rows[-6:]:
                if abs(r['y']-c[4][1])<2.6: r['c'].append(c);break
            else: rows.append({'y':c[4][1],'c':[c]})
        starts=[]
        for r in rows:
            r['c'].sort(key=lambda c:c[1].x0); t=''.join(c[0] for c in r['c'])
            m=Q.match(t)
            if m and r['c'][0][1].x0<p.rect.width*0.13: starts.append((N(m[1])+N(m[2]),r['c'][0][4][1]))
        out.append((p,cs,dr,rows,starts))
    return d,out
if __name__=='__main__':
    import glob
    for f in sorted(glob.glob('pdf/202[2-6]-0*.pdf')):
        if 'kaitou' in f: continue
        d,o=load(f); st=[s[0] for x in o for s in x[4]]
        exp=['A%d'%i for i in range(1,21)]+['B%d'%i for i in range(1,6)]
        lead=[(i,sum(1 for c in x[1] if c[1].y0<x[4][0][1]-3 )) if x[4] else (i,'none') for i,x in enumerate(o)]
        print(f,st==exp,[e for e in exp if e not in st],lead)
