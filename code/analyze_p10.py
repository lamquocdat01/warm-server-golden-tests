from __future__ import annotations
import json
import math
import re
import sys
from pathlib import Path
from statistics import median
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_p10 as r10
OUT = r10.P10 / 'P10_numbers.json'
B_BOOT = 10000
SEED_BOOT = 20261220
NGUONG_DELTA = 0.02
NGUONG_LANH = 0.005
NGUONG_LAP = 0.99
NGUONG_TUONG_DUONG = 0.01
ALPHA = 0.05
KHOI_LOI = [('qwen2.5:3b', 'E1'), ('llama3.2:3b', 'E1'), ('qwen2.5:3b', 'E2'), ('llama3.2:3b', 'E2')]
KHOI_4B = [(r10.MODEL_4B, 'E1'), (r10.MODEL_4B, 'E2')]

def wilson(k: int, n: int, z: float=1.959963985) -> list[float]:
    if n == 0:
        return [float('nan'), float('nan')]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]

def sign_test_mot_phia(d: list[float]) -> dict:
    np_, nm = (sum((x > 0 for x in d)), sum((x < 0 for x in d)))
    n = np_ + nm
    p = 1.0 if n == 0 else sum((math.comb(n, i) for i in range(np_, n + 1))) / 2 ** n
    return {'n_duong': np_, 'n_am': nm, 'p': p}

def holm(p: dict[str, float]) -> dict[str, float]:
    ks = sorted(p, key=p.get)
    m, ra, cao = (len(ks), {}, 0.0)
    for i, k in enumerate(ks):
        cao = max(cao, min(1.0, (m - i) * p[k]))
        ra[k] = cao
    return ra

def cohen_h(p1: float, p2: float) -> float:
    return 2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2))

def boot_ci(mat: np.ndarray, fn, muc: float=0.95, B: int=B_BOOT, seed: int=SEED_BOOT) -> list[float]:
    rng = np.random.default_rng(seed)
    n = mat.shape[0]
    v = np.empty(B)
    for i in range(B):
        v[i] = fn(mat[rng.integers(0, n, n)])
    a = (1 - muc) / 2
    return [float(np.quantile(v, a)), float(np.quantile(v, 1 - a))]

def lan_ok() -> dict[str, int]:
    return {k: v['lan_ok'] for k, v in r10.trang_thai_doan().items() if v['xong']}

def item_doan(doan: str, lan: int) -> dict[str, dict]:
    ra: dict[str, dict] = {}
    for r in r10.doc(r10.RESULT):
        if r['doan'] == doan and r['lan'] == lan and (r['stage'] != 'chen'):
            ra.setdefault(r['luot'], {})[r['qid'], r['stage']] = r
    return ra

def khoi(model: str, eng: str, ok: dict[str, int]) -> dict[str, dict] | None:
    m = r10.TEN_NGAN[model]
    ids = [f'RQ1|{m}|{eng}|C', f'RQ1|{m}|{eng}|W', f"RQ1|{m}|{eng}|{('K' if eng == 'E1' else 'X')}"]
    if not all((i in ok for i in ids)):
        return None
    ra: dict[str, dict] = {}
    for i in ids:
        ra.update(item_doan(i, ok[i]))
    return ra

def ma_tran(runs: dict[str, dict], ref: str, luot: list[str], qids: list[str], truong: str='text') -> np.ndarray:
    g = runs[ref]
    m = np.zeros((len(qids), len(luot)))
    for j, l in enumerate(luot):
        x = runs.get(l, {})
        for i, q in enumerate(qids):
            for st in ('route', 'generate'):
                a, b = (g.get((q, st)), x.get((q, st)))
                if a is None or b is None or (not a.get('ok')) or (not b.get('ok')) or (a.get(truong) != b.get(truong)):
                    m[i, j] += 1
    return m

def ty_le(m: np.ndarray) -> float:
    return float(m.sum() / (2 * m.shape[0] * m.shape[1])) if m.size else float('nan')

def thoi_gian(runs: dict[str, dict], luot: list[str], qids: list[str]) -> np.ndarray:
    m = np.zeros((len(qids), len(luot)))
    for j, l in enumerate(luot):
        x = runs.get(l, {})
        for i, q in enumerate(qids):
            m[i, j] = sum(((x.get((q, st)) or {}).get('t_s') or 0.0 for st in ('route', 'generate')))
    return m

def phan_tich_khoi(runs: dict[str, dict], eng: str, qids: list[str]) -> dict:
    lanh, am = (['L1', 'L2', 'L3'], ['WA1', 'WA2', 'WA3', 'WB1', 'WB2', 'WB3'])
    mit, gm = (['K1', 'K2', 'K3'], 'KG') if eng == 'E1' else (['X1', 'X2', 'X3'], 'XG')
    m_l, m_a = (ma_tran(runs, 'G', lanh, qids), ma_tran(runs, 'G', am, qids))
    n_l, n_a = (len(lanh), len(am))
    mat = np.hstack([m_l, m_a])

    def delta(x: np.ndarray) -> float:
        return float(x[:, n_l:].sum() / (2 * x.shape[0] * n_a) - x[:, :n_l].sum() / (2 * x.shape[0] * n_l))
    fa_l, fa_a = (ty_le(m_l), ty_le(m_a))
    d_q = list(m_a.mean(axis=1) / 2 - m_l.mean(axis=1) / 2)
    victim = sum((1 for q in qids for st in ('route', 'generate') if any(((runs.get(l, {}).get((q, st)) or {}).get('text') != (runs['G'].get((q, st)) or {}).get('text') for l in am))))
    ra = {'n_cau': len(qids), 'FA_lanh': fa_l, 'FA_am': fa_a, 'delta': fa_a - fa_l, 'delta_ci95': boot_ci(mat, delta), 'cohen_h': cohen_h(fa_a, fa_l), 'sign_test': sign_test_mot_phia(d_q), 'FA_theo_luot': {l: ty_le(ma_tran(runs, 'G', [l], qids)) for l in lanh + am}, 'nan_nhan_item': victim, 'nan_nhan_wilson': wilson(victim, 2 * len(qids))}
    md_l, md_a = (ma_tran(runs, 'G', lanh, qids, 'decision'), ma_tran(runs, 'G', am, qids, 'decision'))
    matd = np.hstack([md_l, md_a])
    ra['nhan'] = {'lanh': ty_le(md_l), 'am': ty_le(md_a), 'delta_ci95': boot_ci(matd, delta)}
    ra['lap_lai'] = {'WA2_WA3': 1 - ty_le(ma_tran(runs, 'WA2', ['WA3'], qids)), f'{mit[0]}_{mit[1]}': 1 - ty_le(ma_tran(runs, mit[0], [mit[1]], qids))}
    m_wa, m_wb = (ma_tran(runs, 'G', ['WA1', 'WA2', 'WA3'], qids), ma_tran(runs, 'G', ['WB1', 'WB2', 'WB3'], qids))
    mat_o = np.hstack([m_wa, m_wb])
    d_o = lambda x: float(x[:, 3:].sum() / (6 * x.shape[0]) - x[:, :3].sum() / (6 * x.shape[0]))
    ra['thu_tu'] = {'FA_WA': ty_le(m_wa), 'FA_WB': ty_le(m_wb), 'delta': ty_le(m_wb) - ty_le(m_wa), 'ci95': boot_ci(mat_o, d_o)}
    m_i = ma_tran(runs, 'G', ['I1', 'I2', 'I3'], qids)
    mat_i = np.hstack([m_wa, m_i])
    ci90 = boot_ci(mat_i, d_o, 0.9)
    ra['chen'] = {'FA_I': ty_le(m_i), 'delta_I_WA': ty_le(m_i) - ty_le(m_wa), 'ci90': ci90, 'tuong_duong_1pp': ci90[0] > -NGUONG_TUONG_DUONG and ci90[1] < NGUONG_TUONG_DUONG}
    ra['chua'] = {'lech_so_golden_cung_che_do': ty_le(ma_tran(runs, gm, mit, qids)), 'lech_so_golden_mac_dinh': ty_le(ma_tran(runs, 'G', [gm, *mit], qids))}
    if eng == 'E1':
        m_p = ma_tran(runs, 'G', ['P1', 'P2', 'P3'], qids)
        ra['chua']['FA_P'] = ty_le(m_p)
        ra['chua']['P_tru_WA'] = ty_le(m_p) - ty_le(m_wa)
        nap = [((runs.get(l, {}).get((q, st)) or {}).get('m') or {}).get('load_duration') or 0 for l in mit for q in qids for st in ('route', 'generate')]
        ra['chua']['K_nap_lai_gt_2s'] = sum((x > 2000000000.0 for x in nap)) / max(1, len(nap))
    else:
        cn = [((runs.get(l, {}).get((q, st)) or {}).get('m') or {}).get('cache_n') for l in mit for q in qids for st in ('route', 'generate')]
        ra['chua']['X_cache_n_0'] = sum((x == 0 for x in cn)) / max(1, len(cn))
    t = thoi_gian(runs, ['WA1', 'WA2', 'WA3', 'G', 'L1', 'L2', 'L3', *mit], qids)
    r_am = lambda x: float(x[:, 7:].sum() / 3 / (x[:, 0:3].sum() / 3))
    r_lanh = lambda x: float(x[:, 7:].sum() / 3 / (x[:, 3:7].sum() / 4))
    ra['chi_phi'] = {'phut_luot': {l: round(float(c) / 60, 1) for l, c in zip(['WA1', 'WA2', 'WA3', 'G', 'L1', 'L2', 'L3', *mit], t.sum(axis=0))}, 'ti_so_chua_tren_am': r_am(t), 'ti_so_chua_tren_am_ci95': boot_ci(t, r_am), 'ti_so_chua_tren_lanh': r_lanh(t), 'ti_so_chua_tren_lanh_ci95': boot_ci(t, r_lanh)}
    return ra

def rq1(ok: dict[str, int]) -> dict:
    ch = r10.cau_hoi()
    ra: dict = {'khoi': {}, 'khoi_80_moi': {}}
    for model, eng in KHOI_LOI + KHOI_4B:
        runs = khoi(model, eng, ok)
        k = f'{model}|{eng}'
        if runs is None:
            ra['khoi'][k] = None
            continue
        ra['khoi'][k] = phan_tich_khoi(runs, eng, ch['q120'])
        ra['khoi_80_moi'][k] = {x: phan_tich_khoi(runs, eng, ch['q120_moi'])[x] for x in ('FA_lanh', 'FA_am', 'delta', 'delta_ci95', 'sign_test')}
    loi = {f'{m}|{e}': ra['khoi'].get(f'{m}|{e}') for m, e in KHOI_LOI}
    co = {k: v for k, v in loi.items() if v}
    p_holm = holm({k: v['sign_test']['p'] for k, v in co.items()})
    dat = {k: bool(p_holm[k] < ALPHA and co[k]['delta_ci95'][0] >= NGUONG_DELTA) for k in co}
    n_dat = sum(dat.values())
    ra['H1'] = {'p_holm': p_holm, 'dat_tung_khoi': dat, 'thieu_khoi': sorted(set(loi) - set(co)), 'ket_luan': 'SUPPORTED' if n_dat == 4 else 'PARTIALLY SUPPORTED' if n_dat >= 2 else 'NOT SUPPORTED'}
    ra['H1b'] = {k: v['FA_lanh'] <= NGUONG_LANH for k, v in co.items()}
    ra['H1c'] = {k: min(v['lap_lai'].values()) >= NGUONG_LAP for k, v in co.items()}
    ra['H1e'] = {k: v['thu_tu']['ci95'] for k, v in co.items()}
    ra['H1f'] = {k: v['chen']['tuong_duong_1pp'] for k, v in co.items()}
    e1 = {k: v for k, v in co.items() if k.endswith('E1')}
    e2 = {k: v for k, v in co.items() if k.endswith('E2')}
    ra['H2a_RQ1'] = {k: v['chua']['P_tru_WA'] > -NGUONG_TUONG_DUONG for k, v in e1.items()}
    ra['H2b_RQ1'] = {k: v['chua']['lech_so_golden_cung_che_do'] <= NGUONG_LANH for k, v in e1.items()}
    ra['H2c_RQ1'] = {k: v['chua']['lech_so_golden_cung_che_do'] <= NGUONG_LANH and v['chua']['X_cache_n_0'] >= 0.99 for k, v in e2.items()}
    ra['H2f'] = {k: v['chi_phi']['ti_so_chua_tren_am_ci95'][0] >= (2.0 if k.endswith('E1') else 1.5) for k, v in co.items()}
    return ra
LUOT_AM_RQ2 = {'P': ['P1', 'P2', 'P3'], 'S': ['S1', 'S2', 'S3', 'Sd'], 'R': ['R1', 'R2', 'R3', 'Rd'], 'N': ['N1', 'N2', 'N3', 'Nd'], 'K': ['K1', 'K2', 'K3']}
LUOT_LANH_RQ2 = {'P': 'C1', 'S': 'C1', 'R': 'R0', 'N': 'N0', 'K': 'K0'}
DU_DOAN_RQ2 = {'P': 'NOT OFF', 'S': {'0.30.7': 'OFF'}, 'R': 'PARTLY', 'N': 'NOT OFF', 'K': 'OFF'}

def xep_loai(p_am: dict[str, list[float]], moc: float) -> str:
    tat = [sum((x >= 0.5 * moc for x in v)) >= 0.9 * len(v) for v in p_am.values()]
    con = [sum((x < 0.1 * moc for x in v)) >= 0.9 * len(v) for v in p_am.values()]
    return 'OFF' if all(tat) else 'NOT OFF' if all(con) else 'PARTLY'

def _p_prompt(r: dict, eng: str) -> float:
    m = r.get('m') or {}
    return (m.get('prompt_eval_duration') or 0) / 1000000000.0 if eng == 'E1' else (m.get('prompt_ms') or 0) / 1000.0

def rq2a(ok: dict[str, int]) -> dict:
    q20 = r10.cau_hoi()['q20']
    ra: dict = {}
    for ban in r10.BANS:
        ids = [f'RQ2a|{ban}|{t}' for t in ('main', 'R', 'N', 'K')]
        if not all((i in ok for i in ids)):
            ra[ban] = None
            continue
        runs: dict = {}
        for i in ids:
            runs.update(item_doan(i, ok[i]))
        p = {l: [_p_prompt(r, 'E1') for (_, st), r in x.items() if st == 'generate' and r.get('ok')] for l, x in runs.items()}
        moc = median(p['C1'])
        loai = {k: xep_loai({l: p[l] for l in ls}, moc) for k, ls in LUOT_AM_RQ2.items()}
        du = {k: v.get(ban, 'NOT OFF') if isinstance(v, dict) else v for k, v in DU_DOAN_RQ2.items()}
        ra[ban] = {'moc_s': moc, 'loai': loai, 'du_doan': du, 'khop_du_doan': {k: loai[k] == du[k] for k in loai}, 'loai_tung_luot': {l: xep_loai({l: p[l]}, moc) for ls in LUOT_AM_RQ2.values() for l in ls}, 'lech_so_C1': {l: ty_le(ma_tran(runs, 'C1', [l], q20)) for l in runs if l != 'C1'}, 'lech_so_lanh_cua_nhanh': {l: ty_le(ma_tran(runs, LUOT_LANH_RQ2[k], [l], q20)) for k, ls in LUOT_AM_RQ2.items() for l in ls}, 'phut_luot': {l: round(sum((r.get('t_s') or 0 for r in x.values())) / 60, 2) for l, x in runs.items()}}
    ids = [f'RQ2a|LS{r10.BAN_CHINH}|main', f'RQ2a|LS{r10.BAN_CHINH}|R']
    if all((i in ok for i in ids)):
        runs = {}
        for i in ids:
            runs.update(item_doan(i, ok[i]))
        p = {l: [_p_prompt(r, 'E2') for (_, st), r in x.items() if st == 'generate' and r.get('ok')] for l, x in runs.items()}
        moc = median(p['C1'])
        ls_am = {'X': ['X1', 'X2', 'X3', 'Xd'], 'CR': ['CR1', 'CR2', 'CR3', 'CRd']}
        ra['llama-server'] = {'moc_s': moc, 'loai': {k: xep_loai({l: p[l] for l in v}, moc) for k, v in ls_am.items()}, 'du_doan': {'X': 'OFF', 'CR': 'PARTLY'}, 'cache_n_0_X': sum(((r.get('m') or {}).get('cache_n') == 0 for l in ls_am['X'] for r in runs.get(l, {}).values())) / max(1, sum((len(runs.get(l, {})) for l in ls_am['X']))), 'lech_so_C1': {l: ty_le(ma_tran(runs, 'C1', [l], q20)) for l in runs if l != 'C1'}}
    co = {k: v for k, v in ra.items() if v and k in r10.BANS}
    ra['H2a'] = {k: v['loai']['P'] == 'NOT OFF' for k, v in co.items()}
    ra['H2b'] = {k: v['loai']['K'] == 'OFF' for k, v in co.items()}
    ra['H2c'] = (ra.get('llama-server') or {}).get('loai', {}).get('X') == 'OFF' if ra.get('llama-server') else None
    ra['H2d'] = {k: v['khop_du_doan']['S'] for k, v in co.items()}
    ra['H2e'] = {k: v['khop_du_doan']['R'] and v['khop_du_doan']['N'] for k, v in co.items()}
    return ra

def rq3() -> dict:
    import p10_tp
    import run_p9b_golden as g
    import run_p9c_pdl as pdl
    tt = {k.split('|')[1]: v for k, v in r10.trang_thai_doan().items() if k.startswith('RQ3|') and v['xong']}
    man = r10.doc(p10_tp.MAN_TP)
    ra: dict = {}
    S = json.loads(pdl.TAP.read_text(encoding='utf-8'))['S']
    for da in r10.TP_DU_AN:
        if da not in tt:
            ra[da] = None
            continue
        lan = tt[da]['lan_ok']
        m = {r['luot']: r for r in man if r['du_an'] == da and r['lan'] == lan}
        hong = {x for r in m.values() for x in r.get('golden_hong') or []}
        xet = (set(S) if da.startswith('pdl') else set(g.DU_AN[da]['so_chu'])) - hong
        kq: dict = {}
        for r in r10.doc(p10_tp.RESULT_TP):
            if r['du_an'] == da and r['lan'] == lan:
                kq.setdefault(r['luot'], {})[r['test']] = r['kq']
        lich = [x[0] for x in p10_tp.lich_cua(da) if not x[5]]
        do = {l: {t for t in xet if kq.get(l, {}).get(t, 'error') in g.TRUOT} for l in lich}
        if da == 'pdl_s':
            lanh, am, kk = (['LS1', 'LS2', 'LS3'], ['AS1', 'AS2', 'AS3'], [])
        else:
            lanh, am, kk = (['L1', 'L2', 'L3'], ['A1', 'A2', 'A3'], ['K1', 'K2', 'K3'])
        xs = [] if da == 'pdl_s' else ['X1', 'X2', 'X3']
        lop: dict[str, str] = {}
        for t in sorted(xet):
            dl = [t in do[l] for l in lanh]
            if any(dl) and (not all(dl)):
                lop[t] = 'unstable when cold'
            elif all(dl):
                lop[t] = 'red in all cold runs'
            elif (all((t in do[l] for l in am)) or (xs and sum((t in do[l] for l in xs)) >= 2)) and (not any((t in do[l] for l in kk))):
                lop[t] = 'state-dependent'
            elif any((t in do[l] for l in lich)):
                lop[t] = 'other red'
            else:
                lop[t] = 'stable green'
        ra[da] = {'lan': lan, 'so_test_xet': len(xet), 'golden_hong': sorted(hong), 'do': {l: sorted(v) for l, v in do.items()}, 'lop': lop, 'dem_lop': {x: sum((v == x for v in lop.values())) for x in set(lop.values())}, 'do_lanh_tong': sum((len(do[l]) for l in lanh)), 'n_luot_lanh': len(lanh), 'sap_luc_tat': sorted((l for l, r in m.items() if r.get('rc_ghi_chu'))), 't_phut': round(sum((r['t_chay_s'] for r in m.values())) / 60, 1)}
    ra['H3a'] = (ra.get('gotests') or {}).get('dem_lop', {}).get('state-dependent', 0) >= 1 if ra.get('gotests') else None
    ra['H3b_tuan_tu_lanh_0'] = ra['pdl_s']['do_lanh_tong'] == 0 if ra.get('pdl_s') else None
    ra['H3b_dong_thoi_doi'] = ra['pdl_c']['dem_lop'].get('state-dependent', 0) >= 1 if ra.get('pdl_c') else None
    ra['H3c'] = {da: ra[da]['dem_lop'].get('state-dependent', 0) == 0 if ra.get(da) else None for da in ('council', 'mall', 'rollama')}
    duong = [ra['H3a'], ra['H3b_dong_thoi_doi']]
    am_ok = [v for v in ra['H3c'].values() if v is not None]
    ra['H3'] = 'SUPPORTED' if any(duong) and am_ok and all(am_ok) else 'NOT SUPPORTED' if not any(duong) else 'PARTIALLY SUPPORTED'
    ra['chu_doi_mo_ta'] = chu_doi_tp()
    return ra

def chu_doi_tp() -> dict:
    import p10_tp
    tt = {k.split('|')[1]: v['lan_ok'] for k, v in r10.trang_thai_doan().items() if k.startswith('RQ3|') and v['xong']}
    ra: dict = {}
    for da, lan in tt.items():
        ten = 'pdl' if da.startswith('pdl') else da
        luot_cua = {x[0] for x in p10_tp.lich_cua(da)}
        theo: dict = {}
        for r in r10.doc(p10_tp.GOI_TP):
            if r['du_an'] == ten and r['lan'] == lan and (r['luot'] in luot_cua) and (r.get('temperature') == 0) and r.get('model') and (r.get('http') == 200) and (not r.get('dut')):
                theo.setdefault(r['luot'], []).append(r)

        def chu(l):
            dem: dict = {}
            out = {}
            for r in sorted(theo.get(l, []), key=lambda x: x['stt']):
                dem[r['body_sha']] = dem.get(r['body_sha'], 0) + 1
                out[r['body_sha'], dem[r['body_sha']]] = r['text']
            return out
        lanh = [l for l in theo if re.fullmatch('L\\d|LS\\d', l)]
        am = [l for l in theo if re.fullmatch('A\\d|AS\\d', l)]
        if not lanh or not am:
            continue
        c0 = chu(lanh[0])
        doi = {l: sum((1 for k, v in chu(l).items() if k in c0 and c0[k] != v)) for l in lanh[1:] + am}
        ra[da] = {'n_request_t0_lanh': len(c0), 'so_chu_khac_lanh_dau': doi}
    return ra

def main() -> int:
    ok = lan_ok()
    ra = {'lan_ok': ok, 'RQ1': rq1(ok), 'RQ2a': rq2a(ok), 'RQ3': rq3()}
    OUT.write_text(json.dumps(ra, ensure_ascii=False, indent=1, default=str), encoding='utf-8', newline='\n')
    tom = {'H1': ra['RQ1']['H1'], 'H1b': ra['RQ1']['H1b'], 'H1c': ra['RQ1']['H1c'], 'H1f': ra['RQ1']['H1f'], 'H2a': ra['RQ2a']['H2a'], 'H2b': ra['RQ2a']['H2b'], 'H2c': ra['RQ2a']['H2c'], 'H2f': ra['RQ1']['H2f'], 'H3': ra['RQ3']['H3']}
    print(json.dumps(tom, ensure_ascii=False, indent=1, default=str))
    return 0
if __name__ == '__main__':
    sys.exit(main())
