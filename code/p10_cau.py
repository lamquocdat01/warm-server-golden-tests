from __future__ import annotations
import hashlib
import json
import random
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
REPO = HERE.parents[1]
OUT = REPO / 'P10' / 'P10_CAU_HOI.json'
SEED = 20261219
N_MOI_IMP, N_MOI_ANS = (39, 41)
N_Q20_MOI_TANG = 10

def thu_tu(ds: list[str], k: int | None) -> list[str]:
    ds = sorted(ds)
    random.Random(SEED if k is None else SEED + 10 + k).shuffle(ds)
    return ds

def tinh() -> dict:
    from p2 import s3b
    from p2.executors import du_lieu
    c = du_lieu()
    p = s3b.plan()
    imp = lambda q: c['q'][q].impossible
    oracle = list(p['oracle_qids'])
    mc = set(s3b.mc_qids())
    con = sorted((q for q in p['n2_qids'] if q not in set(oracle) and q not in mc))
    r = random.Random(SEED)
    moi = sorted(r.sample(sorted((q for q in con if imp(q))), N_MOI_IMP) + r.sample(sorted((q for q in con if not imp(q))), N_MOI_ANS))
    con2 = [q for q in con if q not in set(moi)]
    r2 = random.Random(SEED + 1)
    q20 = sorted(r2.sample(sorted((q for q in con2 if imp(q))), N_Q20_MOI_TANG) + r2.sample(sorted((q for q in con2 if not imp(q))), N_Q20_MOI_TANG))
    q120 = sorted(oracle + moi)
    qs = list(p['smoke_qids_loai'])
    ra = {'seed': SEED, 'q120': q120, 'q120_cu_oracle': sorted(oracle), 'q120_moi': moi, 'q20': q20, 'qs_smoke': qs, 'thu_tu': {'q120': {'A': thu_tu(q120, None), **{f'B{k}': thu_tu(q120, k) for k in (1, 2, 3)}}, 'q20': {'A': thu_tu(q20, None), **{f'B{k}': thu_tu(q20, k) for k in (1, 2, 3)}}, 'qs': {'A': thu_tu(qs, None)}}, 'dem': {'q120_impossible': sum(map(imp, q120)), 'q120_moi_impossible': sum(map(imp, moi)), 'q20_impossible': sum(map(imp, q20)), 'giao_q120_q20': len(set(q120) & set(q20)), 'giao_qs_n2': len(set(qs) & set(p['n2_qids']))}}
    ra['sha256_danh_sach'] = hashlib.sha256(json.dumps({k: ra[k] for k in ('q120', 'q20', 'qs_smoke', 'thu_tu')}, sort_keys=True).encode()).hexdigest()
    return ra

def doc() -> dict:
    return json.loads(OUT.read_text(encoding='utf-8'))

def main() -> int:
    lenh = sys.argv[1] if len(sys.argv) > 1 else 'kiem'
    ra = tinh()
    if lenh == 'ghi':
        if OUT.exists():
            print(f'{OUT} exists already - not overwritten')
            return 1
        OUT.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
        print('ghi', OUT, ra['dem'], ra['sha256_danh_sach'])
        return 0
    cu = doc()
    ok = cu['sha256_danh_sach'] == ra['sha256_danh_sach']
    print('MATCH' if ok else 'MISMATCH', ra['dem'], ra['sha256_danh_sach'])
    return 0 if ok else 1
if __name__ == '__main__':
    sys.exit(main())
