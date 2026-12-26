from __future__ import annotations
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_p10 as a
from p11_tham_do import nap
RA = a.r10.P10.parent / 'P11' / 'P11_tham_do2.json'
WA, WB, I3 = (['WA1', 'WA2', 'WA3'], ['WB1', 'WB2', 'WB3'], ['I1', 'I2', 'I3'])

def main() -> int:
    ok, tat, q = (a.lan_ok(), nap(), a.r10.cau_hoi()['q120'])
    ra: dict = {'khoi': {}}
    for model, eng in a.KHOI_LOI + a.KHOI_4B:
        ids = [d for d in (f'RQ1|{a.r10.TEN_NGAN[model]}|{eng}|{x}' for x in 'CWKX') if d in ok]
        if len(ids) < 2:
            continue
        r = {l: v for d in ids for l, v in tat[d][ok[d]].items()}
        x: dict = {}
        for ten, ls in (('WA', WA), ('WB', WB)):
            m = a.ma_tran(r, 'G', ls, q)
            x[ten] = {'p': a.ty_le(m), 'ci95': a.boot_ci(m, a.ty_le), 'k_theo_luot': [int(c) for c in m.sum(axis=0)], 'cau_lech': int((m.sum(axis=1) > 0).sum())}
        x['chen_khac_WA3'] = {l: sum((r[l][i]['text'] != r['WA3'][i]['text'] for i in r['G'])) for l in I3}
        x['chen_khac_G'] = {l: sum((r[l][i]['text'] != r['G'][i]['text'] for i in r['G'])) for l in I3}
        x['WA_khac_nhau'] = {f'{u}_{v}': sum((r[u][i]['text'] != r[v][i]['text'] for i in r['G'])) for u, v in (('WA1', 'WA2'), ('WA2', 'WA3'))}
        if eng == 'E2':
            c = {st: {'bang': [0, 0], 'khac': [0, 0]} for st in ('route', 'generate')}
            xr = {'tien_to_chung': 0, 'tron_prompt': 0, 'do_lech_token': []}
            for l in WA + WB + I3:
                for i, g in r['G'].items():
                    t, d = (r[l][i], r[l][i]['text'] != g['text'])
                    s = c[i[1]]['bang' if t['m']['cache_n'] == g['m']['cache_n'] else 'khac']
                    s[0] += d
                    s[1] += 1
                    if l in WB and i[1] == 'route' and d:
                        n = t['m']['cache_n'] + t['m']['prompt_n']
                        xr['tron_prompt' if t['m']['cache_n'] >= n - 1 else 'tien_to_chung'] += 1
                        xr['do_lech_token'].append(t['m']['cache_n'] - g['m']['cache_n'])
            v = xr.pop('do_lech_token')
            xr['do_lech_token_dem'] = {str(k): v.count(k) for k in sorted(set(v))}
            x['cache_theo_stage'], x['route_do_khi_xao'] = (c, xr)
        ra['khoi'][f'{model}|{eng}'] = x
    p = tat['RQ2a|0.30.10|main'][ok['RQ2a|0.30.10|main']]
    ra['S_0.30.10'] = {l: {'khac_C1': sum((p[l][i]['text'] != p['C1'][i]['text'] for i in p['C1'])), 'nap_s_max': round(max((v['m'].get('load_duration') or 0 for v in p[l].values())) / 1000000000.0, 2), 'so_lan_nap_gt_1s': sum(((v['m'].get('load_duration') or 0) > 1000000000.0 for v in p[l].values()))} for l in ('C1', 'C2', 'W3', 'P3', 'S1', 'S2', 'S3', 'Sd')}
    import p10_tp
    luot = [z for z in a.r10.doc(p10_tp.MAN_TP) if not z['du_an'].startswith('smoke')]
    ra['pdl_sap'] = [[z['du_an'], z['luot'], z['rc'], z.get('rc_ghi_chu')] for z in luot if z['rc'] not in (0, 1)]
    t = a.r10.doc(p10_tp.RESULT_TP)
    ra['pdl_lanh'] = {}
    for da, ls in (('pdl_s', ['LS1', 'LS2', 'LS3']), ('pdl_c', ['L1', 'L2', 'L3', 'K1', 'K2', 'K3'])):
        ra['pdl_lanh'][da] = {l: {z['test']: z.get('got') for z in t if z['du_an'] == da and z['luot'] == l and (z['kq'] == 'failed')} for l in ls}
    RA.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(ra, ensure_ascii=False)[:9000])
    return 0
if __name__ == '__main__':
    sys.exit(main())
