"""法規ドリル：次回の予想方法の比較検証（tools/history.py の data/history.json を使う）。

使い方: python3 tools/forecast_eval.py
  各回を「それより前の回だけ」で予想し、実際の再出題（過去問とほぼ同じ文面の小問）が予想の上位n問に何問入ったかを数える。
  cur      : 今のドリルの方式（位置ごとのテーマ確率 × 前回からの回数の重み FC_LAGW × 同じ位置1.2倍）
  lag      : 前回からの回数の重み FC_LAGW だけ（古い回も含めた本当の間隔で数える）
  hz-coarse: 再出題率（間隔 1〜3／4〜8／9以上 × 出題1回／2回以上）＝線路設備と同じ区切り
  hz-fine  : 再出題率（間隔 1／2／3／4〜6／7〜8／9以上 × 出題1回／2回／3回以上）
  再出題率は、予想する回より前の回だけから数える。同じ問題のグループ分けは22回すべてを使う（検証が少し有利になる既知の限界）。
  D = 候補をドリル収録10回の問題に限る（今の画面で出せる範囲）／A = 収録外の古い回の問題も候補にする。
"""
import json, pathlib, collections
R = pathlib.Path(__file__).resolve().parent.parent
H = json.loads((R/'data/history.json').read_text())
M = json.loads((R/'data/exams.json').read_text())
TH = json.loads((R/'data/themes.json').read_text())
DRILL = [e['id'] for e in reversed(M['exams']) if e.get('file')]
SEQ = [e['id'] for e in H['exams']] + DRILL          # 22 rounds, old -> new
IDX = {e: i for i, e in enumerate(SEQ)}
ex = lambda k: k.split(':')[0]; slot = lambda k: k.split(':')[1]
UNITS = [f"{e['id']}:{u}" for e in H['exams'] for u in e['units']]
for eid in DRILL:
    d = json.loads((R/f'data/{eid}.json').read_text())
    UNITS += [f"{eid}:{q['no']}-{p['no']}" for q in d['questions'] for p in q['parts']]
FAM = {}
for i, g in enumerate(H['families']):
    for k in g: FAM[k] = i
fid = lambda k: FAM.get(k, k)
MEM = collections.defaultdict(list)
for k in UNITS: MEM[fid(k)].append(k)
for f in MEM: MEM[f].sort(key=lambda k: IDX[ex(k)])
PT = TH['parts']   # drill unit -> theme
OLDFAM = {}
for g in TH['similar']:
    for k in g: OLDFAM[k] = g
LAGW = {1:0.1,2:0.4,3:1,4:0.9,5:0.9,6:0.9,7:0.6}
DIDX = {e:i for i,e in enumerate(DRILL)}

def slot_themes(T, s):  # T = drill index (number of drill rounds before)
    m = {}
    for i in range(T):
        t = PT.get(f"{DRILL[i]}:{s}")
        if not t: continue
        o = m.setdefault(t, {'n':0,'last':-1}); o['n'] += 1; o['last'] = i
    out = {}
    for t,o in m.items():
        fr = o['n']/T; gap = T-o['last']; per = T/o['n']
        out[t] = fr if fr >= .7 else fr*min(1.5, .4+gap/per)
    tot = sum(out.values()) or 1
    return {t: v/tot for t,v in out.items()}
SLOTS = sorted({slot(k) for k in PT}, key=lambda s: tuple(map(int,s.split('-'))))

def gb(g, scheme):
    if scheme == 'coarse': return 0 if g <= 3 else 1 if g <= 8 else 2
    if scheme == 'fine': return {1:0,2:1,3:2}.get(g, 3 if g <= 6 else 4 if g <= 8 else 5)
def cb(c, scheme): return 0 if c == 1 else 1 if (scheme == 'coarse' or c == 2) else 2

def hazard(t, scheme):
    """estimate P(reappear at round s | gap, count) from rounds s < t only"""
    n = collections.Counter(); h = collections.Counter()
    for s in range(1, t):
        for f, mem in MEM.items():
            prev = [IDX[ex(o)] for o in mem if IDX[ex(o)] < s]
            if not prev: continue
            key = (gb(s - prev[-1], scheme), cb(len(set(prev)), scheme))
            n[key] += 1; h[key] += any(IDX[ex(o)] == s for o in mem)
    return lambda g, c: (h[(gb(g,scheme),cb(c,scheme))] + .5) / (n[(gb(g,scheme),cb(c,scheme))] + 20)

def candidates(t, pool):
    """families with a prior member; returns {fam: (latest prior key, gap, count)} ; pool D = latest member must be in drill"""
    out = {}
    for f, mem in MEM.items():
        prev = [o for o in mem if IDX[ex(o)] < t]
        if not prev: continue
        last = prev[-1]
        if pool == 'D':
            prevd = [o for o in prev if ex(o) in DRILL]
            if not prevd: continue
            last = prevd[-1]
        out[f] = (last, t - IDX[ex(prev[-1])], len({ex(o) for o in prev}))
    return out

def targets(t, pool):
    tg = set()
    for k in UNITS:
        if ex(k) != SEQ[t]: continue
        prev = [o for o in MEM[fid(k)] if IDX[ex(o)] < t and (pool == 'A' or ex(o) in DRILL)]
        if prev: tg.add(fid(k))
    return tg

def score(model, t, cands):
    T = DIDX.get(SEQ[t]) if t < len(SEQ) else len(DRILL)
    sc = {}
    hz = hazard(t, 'coarse' if 'coarse' in model else 'fine') if 'hz' in model else None
    for f, (last, g, c) in cands.items():
        if model == 'cur':
            th = PT.get(last)
            best = 0
            for s in SLOTS:
                p = slot_themes(T, s).get(th, 0)
                lag = T - DIDX[ex(last)]
                best = max(best, p * LAGW.get(lag, .4) * (1.2 if slot(last) == s else 1))
            sc[f] = best
        elif model.startswith('hz'):
            v = hz(g, c)
            if model.endswith('+th'):
                th = PT.get(last); p = slot_themes(T, slot(last)).get(th, 0) if th else 0
                v *= (0.3 + p)
            sc[f] = v
        elif model == 'lag':  # current lag table only, true gap
            sc[f] = LAGW.get(g, .4)
    return sc

def pick(sc, cands, n, perslot):
    order = sorted(sc, key=lambda f: -sc[f])
    if not perslot: return set(order[:n])
    per = collections.defaultdict(list)
    for f in order: per[slot(cands[f][0])].append(f)
    out = []; k = 0
    while len(out) < n and any(per.values()):
        for s in SLOTS:
            if len(per[s]) > k: out.append(per[s][k])
            if len(out) >= n: break
        k += 1
        if k > 50: break
    return set(out)

def run(model, pool, n, perslot, rounds):
    hit = tot = 0
    for t in rounds:
        c = candidates(t, pool); tg = targets(t, pool)
        sel = pick(score(model, t, c), c, n, perslot)
        hit += len(sel & tg); tot += len(tg)
    return hit, tot

if __name__ == '__main__':
    periods = [('R5-2〜R8-1（6回）', [IDX[e] for e in DRILL[4:]], ('D', 'A')),
               ('H31-1〜R4-1（6回）', [IDX[e] for e in ['h31-1', 'r01-2', 'r02-2', 'r03-1', 'r03-2', 'r04-1']], ('A',))]
    for name, rounds, pools in periods:
        print('==', name)
        for pool in pools:
            for model in (['cur'] if pool == 'D' and name.startswith('R5') else []) + ['lag', 'hz-coarse', 'hz-fine']:
                res = [run(model, pool, n, model == 'cur', rounds) for n in (25, 65, 100)]
                print(pool, model.ljust(10), '  '.join(f"上位{n}問 {h}/{t}" for n, (h, t) in zip((25, 65, 100), res)))
