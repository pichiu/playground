"""全場隊形與每人逐段位置：formation-db.json（dome-app 正式 DB，10/22）＋ mirror-0802.json（8/2 上游鏡像）＋ 台北定位表（taipei-*.tsv，有就蓋過鏡像同場位置）→ data.json 的 formation。

兩個輸入檔不進 git（各 1～4 MB），放在 build/ 底下；來源與取得方式見 README。
座標換成本頁平面圖 (X,Y)=(fy,−fx)，再以 Int16 little-endian（×1000）打包成 base64，與 dome-app flowMapPack 同一種格式。
顏色字元：'0'～'8' = 核心(無/紅/綠)×3 + 外環(無/藍/白)。
"""
import base64, json, math, struct, pathlib
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
NA = -32768
CORE_I = {None: 0, 'R': 1, 'G': 2}
RING_I = {None: 0, 'B': 1, 'W': 2}
# dome-app src/lib/publicFlowSlots.ts PUBLIC_HIDDEN_FLOW_SEQ_NOS：公開走位暫不顯示的 DB 段號（法船 05-1、05-2）
HIDDEN_DB_SEQ = {7, 8}
HIDDEN_SCENES = {'05-1', '05-2'}

def pack(vals):
    return base64.b64encode(b''.join(struct.pack('<h', NA if v is None else max(-32767, min(32767, round(v * 1000)))) for v in vals)).decode()

def unpack_db(b64):
    b = base64.b64decode(b64)
    return [struct.unpack_from('<h', b, i)[0] / 1000 for i in range(0, len(b), 2)]

def cchar(core, ring):
    return str(CORE_I.get(core, 0) * 3 + RING_I.get(ring, 0))

def xy(fx, fy):
    return fy, -fx

def build(mpu):
    fdb, fmi = HERE / 'formation-db.json', HERE / 'mirror-0802.json'
    if not (fdb.exists() and fmi.exists()):
        return None, None
    db = json.load(open(fdb, encoding='utf-8')); mi = json.load(open(fmi, encoding='utf-8'))
    for j in (db, mi):
        if abs(j['m_per_unit'] - mpu) / mpu > 1e-9: raise SystemExit('m_per_unit 不一致')

    override = apply_taipei(mi, db, mpu)
    override.update(apply_follow(mi))

    # 鏡像：每場 5288 個位置，兩側都有
    mi_ids = []; mi_zone = {}
    for code, sc in mi['scenes'].items():
        for m in sc['marks']:
            k = f"{m[1]}|{m[0]}"
            if k not in mi_zone: mi_zone[k] = m[2]; mi_ids.append(k)
    mi_ids.sort(key=lambda k: (k[0], [int(x) for x in k[2:].split('-')]))
    mi_pos = {}; mi_by_key = {}
    for code, sc in mi['scenes'].items():
        d = {f"{m[1]}|{m[0]}": m for m in sc['marks']}
        xs, ys, cr = [], [], []
        grid = {}
        for k in mi_ids:
            m = d.get(k)
            if m is None: xs.append(None); ys.append(None); cr.append('0'); continue
            X, Y = xy(m[3], m[4]); xs.append(X); ys.append(Y); cr.append(cchar(m[5], m[6]))
            grid[(round(m[3] * 1000), round(m[4] * 1000))] = (m[5], m[6])
        mi_pos[code] = {'xs': pack(xs), 'ys': pack(ys), 'cr': ''.join(cr)}
        mi_by_key[code] = grid

    # 正式 DB：marks 只有西側（00 整個西半場、其他場只有西一）；dots 是全場、沒有座位編號
    marks = defaultdict(dict)
    for sc, mid, side, fx, fy, core, ring in db['marks']: marks[sc][f"{side}|{mid}"] = (fx, fy, core, ring)
    db_ids = sorted({k for sc, d in marks.items() if sc != '00' for k in d}, key=lambda k: (k[0], [int(x) for x in k[2:].split('-')]))
    db_pos = {}
    for sc, d in marks.items():
        xs, ys, cr = [], [], []
        for k in db_ids:
            m = d.get(k)
            if m is None: xs.append(None); ys.append(None); cr.append('0'); continue
            X, Y = xy(m[0], m[1]); xs.append(X); ys.append(Y); cr.append(cchar(m[2], m[3]))
        db_pos[sc] = {'xs': pack(xs), 'ys': pack(ys), 'cr': ''.join(cr)}
    ground = {}; gstat = {}
    for row in db['dots']:
        sc = row['scene_code']; fxs = unpack_db(row['xs']); fys = unpack_db(row['ys'])
        own = {(round(m[0] * 1000), round(m[1] * 1000)): (m[2], m[3]) for m in marks.get(sc, {}).values()}
        mg = mi_by_key.get(sc, {})
        xs, ys, cr = [], [], []; st = {'n': len(fxs), 'db': 0, 'mirror': 0, 'none': 0}
        for fx, fy in zip(fxs, fys):
            k = (round(fx * 1000), round(fy * 1000)); c = own.get(k)
            if c: st['db'] += 1
            else:
                c = next((mg[(k[0] + a, k[1] + b)] for a in (0, -1, 1, -2, 2) for b in (0, -1, 1, -2, 2) if (k[0] + a, k[1] + b) in mg), None)
                st['mirror' if c else 'none'] += 1
            X, Y = xy(fx, fy); xs.append(X); ys.append(Y); cr.append(cchar(*(c or (None, None))))
        ground[sc] = {'xs': pack(xs), 'ys': pack(ys), 'cr': ''.join(cr)}; gstat[sc] = st
    db_seq = [s['scene_code'] for s in db['sequence'] if s['seq'] not in HIDDEN_DB_SEQ]
    # 鏡像的位置配 10/22 的演出順序（8/2 的順序之後改過）；鏡像沒有的場次（09-1 慈誠）跳過
    mi_seq = []; gap = False
    for c in db_seq:
        if c not in mi['scenes']: gap = True; continue
        if not (gap and mi_seq and mi_seq[-1] == c): mi_seq.append(c)   # 跳過 09-1 後 09、09 相鄰，併成一段
        gap = False
    mi_skipped = sorted({c for c in db_seq if c not in mi['scenes']})

    names_db = {s['code']: s['name'] for s in db['scenes']}
    names_mi = {c: s['name'] for c, s in mi['scenes'].items()}
    formation = {
        'db': {'label': 'dome-app 正式資料（10/22 同步）', 'version': db.get('build', {}).get('build_tpl') or str(db.get('build')),
               'seq': db_seq, 'names': names_db, 'ids': db_ids, 'pos': db_pos, 'ground': ground},
        'mirror': {'label': '8/2 上游鏡像', 'version': mi['upstream_version'], 'seq': mi_seq, 'names': names_mi,
                   'ids': mi_ids, 'zone': [mi_zone[k] for k in mi_ids], 'pos': mi_pos, 'skipped': mi_skipped,
                   'seqNote': '位置是 8/2 版，順序照 10/22', 'override': override},
        'hidden': 'dome-app 公開走位暫不顯示法船（05-1、05-2），這裡照做',
    }
    return formation, gstat

TAIPEI = {'10-1': ('taipei-10-1-0823.tsv', '台北 8/23 定位表')}
# 台北表只有 10-1。下列座位經 Pi 確認，10-2 五大洲也站在 8/23 的 10-1 同一點（12/15，師姊回饋東 7-34 五大洲是 6.2-42.4）
FOLLOW = {'10-2': ('10-1', ['R|7-34'], '台北 8/23 的 10-1 同一點')}

def apply_follow(mi):
    info = {}
    for code, (src, ids, label) in FOLLOW.items():
        if code not in mi['scenes'] or src not in mi['scenes']: continue
        S = {f"{m[1]}|{m[0]}": m for m in mi['scenes'][src]['marks']}
        marks = mi['scenes'][code]['marks']; byk = {f"{m[1]}|{m[0]}": m for m in marks}
        color = {(round(m[3] * 1000), round(m[4] * 1000)): (m[5], m[6]) for m in marks}
        done = []
        for k in ids:
            if k not in S or k not in byk: continue
            m, f = byk[k], S[k]; q = (round(f[3] * 1000), round(f[4] * 1000))
            c = next((color[(q[0] + a, q[1] + b)] for a in (0, -1, 1, -2, 2) for b in (0, -1, 1, -2, 2) if (q[0] + a, q[1] + b) in color), (f[5], f[6]))
            m[3], m[4], m[5], m[6] = f[3], f[4], c[0], c[1]; done.append(k)
        info[code] = {'label': label, 'ids': done, 'moved': len(done)}
        print(f"{code} 比照 {src}：{', '.join(done)}")
    return info

def apply_taipei(mi, db, mpu):
    """台北提供的逐人定位表（格子 col-row，一格 1 m）蓋掉鏡像裡同場次、同編號的位置。
    換算：用鏡像同場的位置對 col/row 做仿射擬合（反覆剔除 >0.3 m 的已改位置），再吸附到 10/22 全場點雲上最近的點（0.15 m 內）。
    核心／外環色是位置的地標色，取 8/2 鏡像同一個點的色；找不到就保留原值。"""
    import numpy as np
    dots = {r['scene_code']: np.array([unpack_db(r['xs']), unpack_db(r['ys'])]).T for r in db['dots']}
    info = {}
    for code, (fname, label) in TAIPEI.items():
        f = HERE / fname
        if not f.exists() or code not in mi['scenes']: continue
        rows = [l.rstrip('\n').split('\t') for l in open(f, encoding='utf-8')][1:]
        marks = mi['scenes'][code]['marks']; byk = {f"{m[1]}|{m[0]}": m for m in marks}
        pts = [(byk[f"{s}|{i}"], float(c), float(r)) for s, i, c, r in rows if f"{s}|{i}" in byk]
        A = np.array([[c, r, 1] for _, c, r in pts]); Y = np.array([[m[3], m[4]] for m, _, _ in pts]); ok = np.ones(len(A), bool)
        for _ in range(6):
            coef = np.linalg.lstsq(A[ok], Y[ok], rcond=None)[0]; res = np.linalg.norm(A @ coef - Y, axis=1) * mpu; ok = res < 0.3
        P = A @ coef; D = dots[code]
        color = {(round(m[3] * 1000), round(m[4] * 1000)): (m[5], m[6]) for m in marks}
        moved = []; snapped = 0
        for (m, _, _), p, r in zip(pts, P, res):
            dd = np.hypot(*(D - p).T); j = int(dd.argmin())
            if dd[j] * mpu < 0.15: p = D[j]; snapped += 1
            if r >= 0.3: moved.append(f"{m[1]}|{m[0]}")
            k = (round(p[0] * 1000), round(p[1] * 1000))
            c = next((color[(k[0] + a, k[1] + b)] for a in (0, -1, 1, -2, 2) for b in (0, -1, 1, -2, 2) if (k[0] + a, k[1] + b) in color), (m[5], m[6]))
            m[3], m[4], m[5], m[6] = float(p[0]), float(p[1]), c[0], c[1]
        info[code] = {'label': label, 'ids': [f"{m[1]}|{m[0]}" for m, _, _ in pts], 'moved': len(moved),
                      'fitMedianM': round(float(np.median(res[ok])), 3), 'snapped': snapped}
        print(f"{code} {label}：{len(pts)} 人蓋過 8/2，其中 {len(moved)} 人位置不同；擬合中位殘差 {info[code]['fitMedianM']} m；吸附到 10/22 點雲 {snapped} 人")
    return info

def journey(F, src, key, mpu):
    """與 dome-app flowMove.ts 同一套：直線距離 × m_per_unit、八方位、向內外。回傳 [(code, X, Y, core, ring, m, dir, radial)]。"""
    S = F[src]; i = S['ids'].index(key)
    out = []; prev = None
    for code in S['seq']:
        p = S['pos'][code]
        x = unpack_one(p['xs'], i); y = unpack_one(p['ys'], i)
        if x is None: return None
        c = int(p['cr'][i]); core = [None, 'R', 'G'][c // 3]; ring = [None, 'B', 'W'][c % 3]
        if prev is None: m, d, r = 0.0, '', ''
        else:
            fx0, fy0, fx1, fy1 = -prev[1], prev[0], -y, x
            m = math.hypot(fx1 - fx0, fy1 - fy0) * mpu; d = dir_text(fx1 - fx0, fy1 - fy0)
            ra, rb = math.hypot(fx0, fy0), math.hypot(fx1, fy1); r = '' if abs(rb - ra) < 1e-9 else ('向內' if rb < ra else '向外')
        out.append((code, x, y, core, ring, m, d, r)); prev = (x, y)
    return out

def unpack_one(b64, i):
    b = base64.b64decode(b64); v = struct.unpack_from('<h', b, i * 2)[0]
    return None if v == NA else v / 1000

def dir_text(dx, dy):
    ax, ay, th = abs(dx), abs(dy), 0.28
    if ax < 1e-9 and ay < 1e-9: return '正中'
    v = '法師區' if dy > 0 else '甲舞台'; h = '東' if dx > 0 else '西'
    if ay < ax * th: return h
    if ax < ay * th: return v
    return f'{v}偏{h}'
