from __future__ import annotations
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
KQ = Path(os.environ.get('MD_P10_KQ', str(Path(__file__).resolve().parents[1] / 'results')))
LOG_DIR = Path(os.environ.get('THS_DATASETS', 'C:\\llm-data')) / '_derived' / 'microduck_p10'
GIN = re.compile('^\\[GIN\\] (\\d{4}/\\d\\d/\\d\\d - \\d\\d:\\d\\d:\\d\\d) \\|\\s*(\\d+) \\|.*\\| (\\w+)\\s+"([^"?]+)')
SINH = ('/api/chat', '/api/generate')

def doc(p: Path) -> tuple[list[dict], int]:
    ra, vo = ([], 0)
    if p.exists():
        for l in p.read_bytes().split(b'\n'):
            if not l.strip():
                continue
            try:
                d = json.loads(l.decode('utf-8'))
                if not isinstance(d, dict):
                    raise ValueError
                ra.append(d)
            except ValueError:
                vo += 1
    return (ra, vo)

def doi_chieu(da: str) -> dict:
    ten = 'pdl' if da.startswith('pdl') else da
    man, _ = doc(KQ / 'P10_TP_LUOT.jsonl')
    goi, vo = doc(KQ / 'P10_TP_GOI.jsonl')
    man = sorted((m for m in man if m['du_an'] == da), key=lambda m: m['ts'])
    gin = []
    with open(LOG_DIR / f'serve_tp_{da}.log', encoding='utf-8', errors='replace') as f:
        for l in f:
            if (x := GIN.match(l)) and x[3] == 'POST':
                gin.append((datetime.strptime(x[1], '%Y/%m/%d - %H:%M:%S'), x[4]))
    ra, da_gan = ([], 0)
    for i, m in enumerate(man):
        a = datetime.fromisoformat(m['ts'])
        het = a + timedelta(seconds=m['t_chay_s'] + 2)
        b = min(het, datetime.fromisoformat(man[i + 1]['ts'])) if i + 1 < len(man) else het
        g = [p for t, p in gin if a <= t < b]
        r = [x for x in goi if x.get('du_an') == ten and x.get('lan') == m['lan'] and (x.get('luot') == m['luot'])]
        s, stt = (sum((p in SINH for p in g)), {x['stt'] for x in r})
        da_gan += len(g)
        ra.append({'luot': m['luot'], 'lan': m['lan'], 'S': s, 'P': len(r), 'mat': s - len(r), 'ti_le': round((s - len(r)) / s, 4) if s else None, 'khong_toi_server': sum((x.get('http') is None for x in r)), 'khac': len(g) - s, 'stt_ho': max(stt) - min(stt) + 1 - len(stt) if stt else None})
    return {'du_an': da, 'luot': ra, 'tong_S': sum((x['S'] for x in ra)), 'tong_P': sum((x['P'] for x in ra)), 'dong_vo_ca_file': vo, 'post_ngoai_luot': len(gin) - da_gan}
if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    kq = doi_chieu(sys.argv[1])
    for x in kq.pop('luot'):
        print(json.dumps(x, ensure_ascii=False))
    print(json.dumps(kq, ensure_ascii=False))
