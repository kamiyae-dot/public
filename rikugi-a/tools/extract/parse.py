import re,unicodedata,glob,os,json,sys
def nk(s):
    o=''
    for ch in s:
        c=ord(ch)
        o+= unicodedata.normalize('NFKC',ch) if (0x1d400<=c<0x1d800 or 0xff66<=c<=0xff9f or 'Ａ'<=ch<='Ｚ' or 'ａ'<=ch<='ｚ' or '０'<=ch<='９') else ch
    return unicodedata.normalize('NFC',o)
def load(k):
    Q={}
    for blk in open('out/%s/draft.txt'%k).read().split('## ')[1:]:
        h,*ls=blk.rstrip('\n').split('\n'); q=h.split()[0]
        L=[(int(l.split('\t')[0]),nk(l.split('\t',1)[1])) for l in ls if '\t' in l]
        Q[q]=(h,L)
    return Q
def parse(q,L):
    """-> text, opts, rest"""
    out=[];opts=[];hdr=None
    for i,(x,s) in enumerate(L):
        if re.match(r'^\(F[A-Z]\d+-\d+\)$',s): continue
        s=re.sub(r'\[\s*(\{.\})\s*\]',r'\1',s); s=re.sub(r'\s*(\{[A-Eア-オ]\})\s*',r'\1',s); s=s.replace('□ ','□')
        if i==0: s=re.sub(r'^[AB]\s*[－–ー\-‐−―]\s*\d+\s*','',s)
        m=re.match(r'^([1-9]|10)\s*(?=\D)(.+)',s) if x<130 or ' ' in s[:3] else None
        multi=re.split(r'\s{2,}(?=(?:[2-9]|10)\s)',s) if m else []
        if m and len(multi)>1:
            for t in multi: opts.append(re.sub(r'^\d+\s*','',t).strip())
            out.append('#OPT') if '#OPT' not in out else 0
        elif i==0: out.append(s)
        elif m or re.match(r'^(\(\d\)|[ア-オ]\s*(?=\S))',s) and x<100: out.append(s)
        elif re.match(r'^[A-EΑ-Ω](\s|$|‖).*[B-E]\s*$',s) and len(s)<30: out.append('HDR '+s)
        else:
            if out and not out[-1].startswith(('HDR','#OPT')) and x<130: out[-1]+=s
            else: out.append('?? '+s)
    return out,opts
if __name__=='__main__':
    k=sys.argv[1]; Q=load(k)
    for q in (sys.argv[2].split(',') if len(sys.argv)>2 else Q):
        h,L=Q[q]; o,op=parse(q,L); print('##',h); print('\n'.join(o)); 
        if op: print('OPTS',' | '.join(op))
