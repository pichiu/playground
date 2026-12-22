#!/usr/bin/env python3
"""seat-journey 資料：走位 TSV（dome-mcp flow_positions 輸出）＋ 版本 3.1 場地格 → ../data.json

座標：沿用 entry-animation-v3.1/data.json 的平面圖座標 (X,Y)=(fy,-fx)，1 單位 ≈ 7.604 m，原點＝中央平台。
dome-app 的 fx/fy 與這裡同一套（舞台圓 r=1）。走位 TSV 不給 fx/fy，只給參考格 gateCell＋偏移文字，
所以位置＝參考格中心＋偏移（方向是八方位、公尺一位小數）。總距離一律用 TSV 的 moveM 加總，
重建點只用來畫線、讓小人走；兩者的差列在 checks。
"""
import json, math, sys, pathlib, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import formations

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent.parent / 'entry-animation-v3.1' / 'data.json'
MPU = 7.604173228346457
COLS = ['seq','sceneCode','sceneName','gateCell','gateOffset','approx','moveDir','moveM','moveRadial','stageM','core','ring','tracks','note']
# dome-app 方位 → (dfx, dfy)：甲舞台 fy−、法師區 fy+、東 fx+、西 fx−（src/lib/flowMove.ts dirText）
DIR = {'甲舞台':(0,-1),'法師區':(0,1),'東':(1,0),'西':(-1,0)}
def dir_vec(tok):
    if tok in DIR: return DIR[tok]
    m = re.fullmatch(r'(甲舞台|法師區)偏(東|西)', tok)
    if not m: raise ValueError('未知方位 '+tok)
    a, b = DIR[m.group(1)], DIR[m.group(2)]
    s = 1/math.sqrt(2); return (a[0]*s+b[0]*s, a[1]*s+b[1]*s)
def offset_xy(text):
    if not text or text == '就在這一格': return (0.0, 0.0)
    m = re.fullmatch(r'往(\S+) 約 [\d.]+ 格 · ([\d.]+) m', text)
    if not m: raise ValueError('看不懂偏移 '+text)
    dfx, dfy = dir_vec(m.group(1)); u = float(m.group(2))/MPU
    return (dfy*u, -dfx*u)   # (X,Y)=(fy,-fx)

CORE = {'紅':'R','綠':'G'}   # dome-app FLOW_CORE_TEXT 反查
RING = {'藍':'B','白':'W'}   # dome-app FLOW_RING_TEXT 反查

def main(out):
    d = json.load(open(SRC, encoding='utf-8'))
    cells = {}
    for p in d['persons']: cells[p['id']] = (p['field']['X'], p['field']['Y'], p['costume'] if p.get('a') == '台南' else '')
    for o in d['others']:
        if o.get('side') == 'L': cells.setdefault(o['id'], (o['X'], o['Y'], ''))
    seats = {}; cur = None
    for line in open(HERE/'samples.tsv', encoding='utf-8'):
        line = line.rstrip('\n')
        if line.startswith('## '): cur = line[3:].strip(); seats[cur] = []; continue
        if not line.strip(): continue
        r = dict(zip(COLS, line.split('\t')))
        seats[cur].append(r)
    out_seats = {}; checks = []
    for seat, rows in seats.items():
        segs = []; prev = None
        for r in rows:
            c = cells.get(r['gateCell'])
            if c is None: raise SystemExit(f'{seat} 段 {r["seq"]} 參考格 {r["gateCell"]} 不在場地格裡')
            ox, oy = offset_xy(r['gateOffset'])
            X, Y = c[0]+ox, c[1]+oy
            mv = float(r['moveM']) if r['moveM'] else 0.0
            if prev is not None:
                rec = math.hypot(X-prev[0], Y-prev[1])*MPU
                checks.append({'seat':seat,'seq':int(r['seq']),'moveM':mv,'redrawnM':round(rec,2),'diff':round(rec-mv,2)})
            st = math.hypot(X, Y)*MPU
            if r['stageM']: checks.append({'seat':seat,'seq':int(r['seq']),'stageM':float(r['stageM']),'redrawnStageM':round(st,2)})
            segs.append({'seq':int(r['seq']),'code':r['sceneCode'],'name':r['sceneName'],'cell':r['gateCell'],'offset':r['gateOffset'],
                         'approx':bool(r['approx']),'dir':r['moveDir'],'m':mv,'radial':r['moveRadial'],'stageM':float(r['stageM'] or 0),
                         'core':r['core'],'ring':r['ring'],'coreCode':CORE.get(r['core']),'ringCode':RING.get(r['ring']),'tracks':r['tracks'],'note':r['note'],'X':round(X,4),'Y':round(Y,4)})
            prev = (X, Y)
        out_seats[seat] = {'segs':segs,'totalM':round(sum(s['m'] for s in segs),1),'moves':sum(1 for s in segs if s['m']>0)}
    m = d['map']
    geo = {'field':m['base']['field'],'rows':m['base']['rows'],'stage':m['base']['stage'],'mid':m['base']['mid'],
           'wall':m['wall'],'labels':[l for l in m['labels'] if abs(l['X'])<10 and abs(l['Y'])<10],'platformR':m['platformR'],
           'cells':[[k,round(v[0],3),round(v[1],3),v[2]] for k,v in sorted(cells.items())],
           # 東半場（side R，東一／東二）只有基本隊形的格位，沒有逐段走位：給頁面標出「你的座位在哪」用
           'east':[[o['id'],round(o['X'],3),round(o['Y'],3),o['z']] for o in sorted(d['others'], key=lambda o:o['id']) if o.get('side')=='R'],
           'westZone':{o['id']:o['z'] for o in d['others'] if o.get('side')=='L'}}
    seg_diffs = [abs(c['diff']) for c in checks if 'diff' in c]
    st_diffs = [abs(c['stageM']-c['redrawnStageM']) for c in checks if 'stageM' in c]
    meta = {'mPerUnit':MPU,'frame':d['meta']['frame'],'source':'dome-mcp flow_positions（2026-12-14 擷取）＋ entry-animation-v3.1 場地格',
            'checkSummary':{'segMaxDiffM':max(seg_diffs),'segMeanDiffM':round(sum(seg_diffs)/len(seg_diffs),2),
                            'stageMaxDiffM':round(max(st_diffs),2)}}
    F, gstat = formations.build(MPU)
    if F:
        # 用正式 DB 的座標重算 9 個樣本座位，和 flow_positions 的 moveM 逐段比對
        dd = []
        for seat, v in out_seats.items():
            j = formations.journey(F, 'db', 'L|' + seat, MPU)
            if not j or len(j) != len(v['segs']): raise SystemExit(f'{seat} 用 DB 重算的段數和 flow_positions 不同')
            for a, b in zip(j, v['segs']):
                if a[0] != b['code']: raise SystemExit(f'{seat} 第 {b["seq"]} 段場次不同')
                dd.append(abs(round(a[5], 1) - b['m']))
                b['X'], b['Y'] = round(a[1], 4), round(a[2], 4)   # 畫線改用 DB 的實際座標（參考格＋偏移只是近似）
        meta['checkSummary']['dbVsFlowPositionsMaxDiffM'] = round(max(dd), 2)
        meta['formation'] = {'ground': gstat}
    json.dump({'meta':meta,'geo':geo,'seats':out_seats,'checks':checks,'formation':F}, open(out,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
    print(json.dumps(meta['checkSummary'], ensure_ascii=False))
    for s,v in out_seats.items(): print(s, v['totalM'], 'm', v['moves'], '次')
    worst = sorted([c for c in checks if 'diff' in c], key=lambda c: -abs(c['diff']))[:6]
    for c in worst: print('  ', c)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else str(HERE.parent/'data.json'))
