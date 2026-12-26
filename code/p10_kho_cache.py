from __future__ import annotations
import json
import re
import sys
from pathlib import Path
from statistics import median
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_p10 as a
LOG = Path('C:\\llm-logs\\microduck_p10')

def main() -> int:
    ok, ra = (a.lan_ok(), {})
    for model, eng in a.KHOI_LOI + a.KHOI_4B:
        m = a.r10.TEN_NGAN[model]
        doan = f'RQ1|{m}|{eng}|W'
        f = LOG / f'serve_RQ1_{m}_{eng}_W.log'
        if doan not in ok or not f.exists():
            continue
        s = f.read_text(encoding='utf-8', errors='replace')
        s = s[max(s.rfind('cache state: 0 prompts'), 0):]
        co = [float(x) for x in re.findall('cache state: \\d+ prompts, ([\\d.]+) MiB', s)]
        runs = a.item_doan(doan, ok[doan])
        p = {l: median((a._p_prompt(r, eng) for (_, st), r in runs[l].items() if st == 'generate')) for l in ('L3', 'WA2', 'WB1')}
        ra[f'{model}|{eng}'] = {'so_lan_loai': len(re.findall('removing oldest entry', s)), 'kho_lon_nhat_mib': max(co) if co else None, 'gioi_han_mib': sorted({float(x) for x in re.findall('limits: ([\\d.]+) MiB', s)}), 'lan_chay_trong_log': ok[doan], 'trung_vi_s_xu_ly_prompt_generate': p}
        if eng == 'E2':
            ra[f'{model}|{eng}']['ty_le_token_tu_cache_generate'] = {l: sum((r['m']['cache_n'] for (_, st), r in runs[l].items() if st == 'generate')) / sum((r['m']['cache_n'] + r['m']['prompt_n'] for (_, st), r in runs[l].items() if st == 'generate')) for l in ('L3', 'WA2', 'WB1')}
    (a.r10.P10 / 'P10_kho_cache.json').write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(ra, ensure_ascii=False, indent=1))
    return 0
if __name__ == '__main__':
    sys.exit(main())
