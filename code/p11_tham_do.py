from __future__ import annotations
import json
import re
import string
import sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_p10 as a
AM = ['WA1', 'WA2', 'WA3', 'WB1', 'WB2', 'WB3']
RA = a.r10.P10.parent / 'P11' / 'P11_tham_do.json'

def chuan(s: str) -> str:
    return re.sub('\\s+', ' ', (s or '').lower().translate(str.maketrans('', '', string.punctuation))).strip()

def nap() -> dict:
    ra: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    for r in a.r10.doc(a.r10.RESULT):
        if r['stage'] != 'chen':
            ra[r['doan']][r['lan']][r['luot']][r['qid'], r['stage']] = r
    return ra

def fa(runs: dict, ref: str, luot: list[str], f=lambda r: r['text'], stage: str | None=None) -> dict:
    k = [(l, i) for l in luot for i in runs[ref] if stage in (None, i[1])]
    n = sum((f(runs[l][i]) != f(runs[ref][i]) for l, i in k))
    return {'k': n, 'n': len(k), 'p': n / len(k)}

def main() -> int:
    ok, tat = (a.lan_ok(), nap())
    lay = lambda d: tat[d][ok[d]]
    ra: dict = {'khoi': {}}
    khoi = {}
    for model, eng in a.KHOI_LOI + a.KHOI_4B:
        m = a.r10.TEN_NGAN[model]
        ids = [d for d in (f'RQ1|{m}|{eng}|{x}' for x in 'CWKX') if d in ok]
        if len(ids) < 2:
            continue
        runs = {l: v for d in ids for l, v in lay(d).items()}
        khoi[f'{model}|{eng}'] = runs
        x: dict = {st: {'byte': fa(runs, 'G', AM, stage=st), 'WA': fa(runs, 'G', AM[:3], stage=st), 'WB': fa(runs, 'G', AM[3:], stage=st), 'nhan': fa(runs, 'G', AM, lambda r: r['decision'], st), 'chuan_hoa': fa(runs, 'G', AM, lambda r: chuan(r['text']), st)} for st in ('route', 'generate')}
        x['chuan_hoa'] = fa(runs, 'G', AM, lambda r: chuan(r['text']))
        x['ban_chu_khac_nhau'] = {str(k): sum((len({runs[l][i]['text'] for l in ['G', 'L1', 'L2', 'L3', *AM]}) == k for i in runs['G'])) for k in (1, 2, 3, 4, 5)}
        x['ca_hai_item_cau_nan_nhan'] = len({i[0] for i in runs['G'] if any((runs[l][i]['text'] != runs['G'][i]['text'] for l in AM))})
        x['golden_am_WA2'] = {'WA3': fa(runs, 'WA2', ['WA3']), 'WB': fa(runs, 'WA2', AM[3:]), 'lanh': fa(runs, 'WA2', ['L1', 'L2', 'L3'])}
        if eng == 'E2':
            c = {'bang': [0, 0], 'khac': [0, 0]}
            theo_st = {st: {'bang': [0, 0], 'khac': [0, 0]} for st in ('route', 'generate')}
            for l in AM + ['I1', 'I2', 'I3']:
                for i, g in runs['G'].items():
                    r = runs[l][i]
                    lop = 'bang' if r['m']['cache_n'] == g['m']['cache_n'] else 'khac'
                    d = r['text'] != g['text']
                    for t in (c, theo_st[i[1]]):
                        t[lop][0] += d
                        t[lop][1] += 1
            x['lech_theo_cache_n'] = {'tat_ca': c, **theo_st}
        ra['khoi'][f'{model}|{eng}'] = x
    ra['E1_so_E2'] = {m: {l: sum((khoi[f'{m}|E1'][l][i]['text'] == khoi[f'{m}|E2'][l][i]['text'] for i in khoi[f'{m}|E1']['G'])) for l in ['G', 'WA1', 'WA2', 'WB1', 'WB2', 'WB3']} for m in ('qwen2.5:3b', 'llama3.2:3b')}
    ra['gui_doi'] = {}
    for d in ok:
        if d.startswith('RQ2a'):
            runs = lay(d)
            for l, ref in (('Sd', 'C1'), ('Nd', 'N0'), ('Rd', 'R0'), ('CRd', 'CR0'), ('Xd', 'X1')):
                if l in runs and ref in runs:
                    ra['gui_doi'][f'{d}|{l}'] = fa(runs, ref, [l])
    ra['token'] = {k: {st: {'prompt_min': min(v), 'prompt_max': max(v), 'prompt_tb': sum(v) / len(v)} for st in ('route', 'generate') for v in [[r['m'].get('prompt_eval_count') or r['m'].get('cache_n', 0) + r['m'].get('prompt_n', 0) for i, r in x['G'].items() if i[1] == st]]} for k, x in khoi.items()}
    q = khoi['qwen2.5:3b|E1']
    ra['vi_du'] = [{'qid': i[0], 'stage': i[1], 'luot': l, 'golden': q['G'][i]['text'], 'am': q[l][i]['text'], 'nhan': [q['G'][i]['decision'], q[l][i]['decision']]} for l in ('WA2',) for i in q['G'] if q['G'][i]['decision'] != q[l][i]['decision']]
    RA.parent.mkdir(exist_ok=True)
    RA.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in ra.items()}, ensure_ascii=False, indent=None)[:14000])
    return 0
if __name__ == '__main__':
    sys.exit(main())
