from __future__ import annotations
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_p10 as a
OUT = a.r10.P10 / 'P10_phi4_e1.json'
GIU = ('n_cau', 'FA_lanh', 'FA_am', 'delta', 'delta_ci95', 'cohen_h', 'sign_test', 'FA_theo_luot', 'nan_nhan_item', 'nan_nhan_wilson', 'nhan', 'thu_tu', 'chen')

def rut_gon(runs: dict, qids: list[str]) -> dict:
    if any((l.startswith('K') for l in runs)):
        raise ValueError('K runs present: use analyze_p10.py')
    trong = {l: {} for l in ('KG', 'K1', 'K2', 'K3')}
    r = a.phan_tich_khoi({**runs, **trong}, 'E1', qids)
    ra = {k: r[k] for k in GIU}
    ra['lap_lai'] = {'WA2_WA3': r['lap_lai']['WA2_WA3']}
    ra['P'] = {k: r['chua'][k] for k in ('FA_P', 'P_tru_WA')}
    ra['phut_luot'] = {k: v for k, v in r['chi_phi']['phut_luot'].items() if not k.startswith('K')}
    return ra

def main() -> int:
    ok, ch = (a.lan_ok(), a.r10.cau_hoi())
    runs: dict = {}
    for d in ('RQ1|phi4|E1|C', 'RQ1|phi4|E1|W'):
        runs.update(a.item_doan(d, ok[d]))
    ra = {'khoi': 'phi4-mini:3.8b|E1', 'thieu': ['RQ1|phi4|E1|K', 'RQ1|phi4|E2|C', 'RQ1|phi4|E2|W', 'RQ1|phi4|E2|X'], 'q120': rut_gon(runs, ch['q120']), 'q80_moi': rut_gon(runs, ch['q120_moi'])}
    OUT.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print('written', OUT)
    return 0
if __name__ == '__main__':
    sys.exit(main())
