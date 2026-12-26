from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'scripts'))
import run_p8b as rp
from p2 import bm25, prompts, s3b, stages
from p2.executors import du_lieu
PORT = 11435
rp.OLLAMA = f'http://127.0.0.1:{PORT}'
BAN_DIR = Path(os.environ.get('MD_OLLAMA_VERSIONS', 'C:\\llm-tools\\ollama_versions'))
CPU_ENV = {'CUDA_VISIBLE_DEVICES': '-1', 'HIP_VISIBLE_DEVICES': '-1', 'GGML_VK_VISIBLE_DEVICES': '-1', 'OLLAMA_VULKAN': '0', 'OLLAMA_IGPU_ENABLE': '0'}
KQ = HERE / 'results'
MODEL = 'qwen2.5:3b'

def log_path(ten: str) -> Path:
    return KQ / f'P9_serve_{ten}.log'

def bat(exe: Path, ten_log: str, them: dict | None=None, cho_s: int=900) -> dict:
    import psutil
    rp.dung_cua_minh()
    if rp._cong_ban(PORT):
        raise RuntimeError(f'port {PORT} is taken: {rp.server_la()}')
    env = {**os.environ, **CPU_ENV, 'OLLAMA_NOPRUNE': '1', 'OLLAMA_HOST': f'127.0.0.1:{PORT}', **(them or {})}
    vi_tri = log_path(ten_log).stat().st_size if log_path(ten_log).exists() else 0
    t0 = time.time()
    with open(log_path(ten_log), 'a', encoding='utf-8') as log:
        pr = subprocess.Popen([str(exe), 'serve'], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, cwd=str(exe.parent), **rp._kw())
    rp.CUA_MINH[pr.pid] = psutil.Process(pr.pid).create_time()
    while time.time() - t0 < cho_s:
        if pr.poll() is not None:
            raise RuntimeError(f'server exited at once, code {pr.returncode}')
        v = (rp._get(rp.OLLAMA + '/api/version') or {}).get('version')
        if v:
            return {'exe': str(exe), 'version': v, 'env_them': them or {}, 'log_tu_byte': vi_tri, 't_bat_s': round(time.time() - t0, 2)}
        time.sleep(1)
    raise RuntimeError('server not ready')
DAU_GPU = re.compile('library=(CUDA|Vulkan|ROCm)|offloaded [1-9]\\d*/\\d+ layers|(CUDA|Vulkan|ROCm)\\d+ (model|KV|compute) buffer', re.I)

def kiem_cpu(ten_log: str, tu: int=0) -> dict:
    s = log_path(ten_log).read_bytes()[tu:].decode('utf-8', 'replace')
    dong = s.splitlines()
    return {'dau_gpu': [d[:220] for d in dong if DAU_GPU.search(d)][:10], 'dong_thiet_bi': [d[:220] for d in dong if re.search('inference compute|offloaded|model buffer size|load_backend|n_threads', d)][:25]}

def smoke_cpu() -> int:
    qids = s3b.oracle_qids()[:2]
    out = KQ / 'P9_SMOKE_20261217.jsonl'
    bao = {}
    try:
        meta = bat(rp.OLLAMA_EXE, 'smoke')
        kq = rp.mot_lan('smoke|E1', 1, 'E1', MODEL, 'C1', qids, out, meta)
        ps = rp._get(rp.OLLAMA + '/api/ps')
        bao['ollama'] = {**meta, **kq, 'ps': [{k: m.get(k) for k in ('name', 'size', 'size_vram')} for m in (ps or {}).get('models', [])], **kiem_cpu('smoke', meta['log_tu_byte'])}
        rp.dung_cua_minh()
        blob, _, _ = rp.gguf(MODEL)
        tu = log_path('smoke_ls').stat().st_size if log_path('smoke_ls').exists() else 0
        with open(log_path('smoke_ls'), 'a', encoding='utf-8') as log:
            pr = subprocess.Popen([str(rp.LS_EXE), '-m', str(blob), '-c', '4096', '-np', '1', '-t', str(rp.THREADS), '--host', '127.0.0.1', '--port', str(rp.LS_PORT)], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env={**os.environ, **CPU_ENV}, cwd=str(rp.LS_EXE.parent), **rp._kw())
        import psutil
        rp.CUA_MINH[pr.pid] = psutil.Process(pr.pid).create_time()
        t0 = time.time()
        while (rp._get(rp.LS + '/health') or {}).get('status') != 'ok':
            if time.time() - t0 > 600 or pr.poll() is not None:
                raise RuntimeError('llama-server did not start')
            time.sleep(2)
        kq = rp.mot_lan('smoke|E2', 1, 'E2', MODEL, 'C1', qids, out, {})
        bao['llama_server'] = {**kq, **kiem_cpu('smoke_ls', tu)}
    finally:
        rp.dung_cua_minh()
    print(json.dumps(bao, ensure_ascii=False, indent=1))
    ok = not any((b['dau_gpu'] or b['n_loi'] for b in bao.values())) and (not any((m['size_vram'] for m in bao['ollama']['ps'])))
    print('CPU-ONLY OK' if ok else 'GPU MARKS or ERRORS -> STOP')
    return 0 if ok else 5

def doi_chung() -> int:
    qids = s3b.oracle_qids()
    out = KQ / 'P9_DOICHUNG_MAY_20261217.jsonl'
    if out.exists():
        raise SystemExit(f'{out} exists already')
    man = [r for r in rp.doc(rp.MANIFEST) if r['khoi'] == f'{MODEL}|E1' and r['dk'] == 'C1' and (r.get('trang_thai') == 'ok')]
    luot = man[-1]['luot']
    _, digest, w = rp.gguf(MODEL)
    for k, v in (('manifest_sha256', digest), ('weights_sha256', w), ('exe_sha256', rp.sha_file(rp.OLLAMA_EXE))):
        if man[-1][k] != v:
            raise SystemExit(f'differs from the pilot version: {k}')
    gold = {(r['qid'], r['stage']): r for r in rp.doc(rp.RESULT) if r['khoi'] == f'{MODEL}|E1' and r['luot'] == luot and (r['dk'] == 'C1') and r.get('ok')}
    try:
        meta = bat(rp.OLLAMA_EXE, 'doichung')
        kq = rp.mot_lan('doichung|E1', 1, 'E1', MODEL, 'C1', qids, out, meta)
    finally:
        rp.dung_cua_minh()
    moi = {(r['qid'], r['stage']): r for r in rp.doc(out) if r.get('ok')}
    chung = gold.keys() & moi.keys()
    lech = sorted((k for k in chung if gold[k]['text'] != moi[k]['text']))
    nhan = sorted((k for k in chung if gold[k]['decision'] != moi[k]['decision']))
    bao = {'so_item': len(chung), 'prompt_sha_giong': all((gold[k]['prompt_sha'] == moi[k]['prompt_sha'] for k in chung)), 'lech_byte': len(lech), 'doi_nhan': len(nhan), 'lech_theo_stage': {s: sum((k[1] == s for k in lech)) for s in ('route', 'generate')}, 'doi_nhan_theo_stage': {s: sum((k[1] == s for k in nhan)) for s in ('route', 'generate')}, 'server': meta, **kq, 't_may_cu_s': man[-1]['t_chay_s'], **kiem_cpu('doichung', meta['log_tu_byte'])}
    (KQ / 'P9_DOICHUNG_MAY_20261217.json').write_text(json.dumps(bao, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(bao, ensure_ascii=False, indent=1))
    return 0
BAN = ('0.30.7', '0.30.10', '0.40.22', '0.40.23')
RESULT_A = KQ / 'P9_A_20261217.jsonl'
MANIFEST_A = KQ / 'P9_A_20261217.manifest.jsonl'
N_CAU_A = 10
LUOT_A = [('C1', {}, 'W', False), ('C2', {}, 'W', False), ('W1', None, 'W', False), ('P1', None, 'P', False), ('S1', None, 'S', False), ('S2', None, 'S', False), ('S2d', None, 'S', True), ('R0', {'LLAMA_ARG_CACHE_RAM': '0'}, 'W', False), ('R1', None, 'W', False), ('R2d', None, 'W', True), ('N0', {'LLAMA_ARG_CACHE_PROMPT': '0'}, 'W', False), ('N1', None, 'W', False), ('N2d', None, 'W', True), ('K0', {}, 'K', False), ('K1', None, 'K', False)]

def goi_a(prompt: str, kieu: str) -> dict:
    body = {'model': MODEL, 'messages': [{'role': 'user', 'content': prompt}], 'stream': False, 'think': False, 'options': {'temperature': 0.0, 'seed': 0, 'num_predict': rp.MAX_OUT, 'num_thread': rp.THREADS}}
    if kieu == 'P':
        body['options']['cache_prompt'] = False
    elif kieu == 'S':
        body['shift'] = False
    elif kieu == 'K':
        body['keep_alive'] = 0
    t0 = time.time()
    r = rp._post(rp.OLLAMA + '/api/chat', body)
    return {'text': (r.get('message') or {}).get('content', ''), 't_s': round(time.time() - t0, 3), 'm': {k: v for k, v in r.items() if k not in ('message', 'model', 'created_at')}}

def nhanh_a(ban: list[str]) -> int:
    import psutil
    c = du_lieu()
    qids = s3b.oracle_qids()[:N_CAU_A]
    _, digest, w = rp.gguf(MODEL)
    for v in ban:
        if any((r['ban'] == v and r['trang_thai'] == 'xong_ban' for r in rp.doc(MANIFEST_A))):
            rp.in_(f'{v}: done, skipped')
            continue
        lan = 1 + max([r['lan'] for r in rp.doc(MANIFEST_A) if r['ban'] == v] or [0])
        exe = BAN_DIR / v / 'ollama.exe'
        chung = {'ban': v, 'lan': lan, 'manifest_sha256': digest, 'weights_sha256': w, 'exe_sha256': rp.sha_file(exe), 'llama_server_sha256': rp.sha_file(exe.parent / 'lib' / 'ollama' / 'llama-server.exe')}
        meta: dict = {}
        try:
            for luot, env, kieu, doi in LUOT_A:
                if rp.ram_c() < rp.RAM_MIN_GB:
                    rp.in_('free memory below the limit -> stop')
                    return 4
                if env is not None:
                    meta = bat(exe, f'A_{v}', env)
                    if meta['version'] != v:
                        raise RuntimeError(f"server reports {meta['version']} ≠ {v}")
                ts, t0, n_loi = (datetime.now().isoformat(timespec='seconds'), time.time(), 0)
                for pos, qid in enumerate(qids):
                    q = c['q'][qid]
                    for st in ('route', 'generate'):
                        if st == 'route':
                            pr = prompts.ROUTE.format(q=q.question)
                        else:
                            top = [c['by_id'][d] for d, _ in bm25.search(c['idx'], q.question, stages.K)]
                            pr = prompts.GENERATE.format(docs=prompts.khoi_doc(top), q=q.question)
                        rec = {'ban': v, 'lan': lan, 'luot': luot, 'pos': pos, 'stage': st, 'qid': qid}
                        try:
                            if doi:
                                goi_a(pr, kieu)
                            r = goi_a(pr, kieu)
                            dec = stages.dec_route(r['text']) if st == 'route' else stages.dec_generate(r['text'], q.gold_doc)
                            rec.update(ok=True, text=r['text'], decision=dec, t_s=r['t_s'], m=r['m'])
                        except Exception as e:
                            n_loi += 1
                            rec.update(ok=False, err=f'{type(e).__name__}: {str(e)[:300]}')
                        rp.ghi(RESULT_A, rec)
                cpu = kiem_cpu(f'A_{v}', meta['log_tu_byte'])['dau_gpu']
                vram = [m.get('size_vram') for m in (rp._get(rp.OLLAMA + '/api/ps') or {}).get('models', [])]
                rp.ghi(MANIFEST_A, {**chung, 'luot': luot, 'ts': ts, 't_chay_s': round(time.time() - t0, 1), 'n_loi': n_loi, 'env_server': meta['env_them'], 'cpu_pct': psutil.cpu_percent(interval=1), 'dau_gpu': cpu, 'size_vram': vram, 'trang_thai': 'ok' if not n_loi else 'co_loi'})
                rp.in_(f'{v} {luot}: {time.time() - t0:.0f} s, errors {n_loi}')
                if cpu or any(vram):
                    rp.in_('GPU MARKS -> STOP')
                    return 6
            rp.ghi(MANIFEST_A, {**chung, 'luot': '-', 'trang_thai': 'xong_ban'})
        finally:
            rp.dung_cua_minh()
    return 0
LUOT_AM = {'P': ['P1'], 'S': ['S2', 'S2d'], 'R': ['R1', 'R2d'], 'N': ['N1', 'N2d'], 'K': ['K1']}
LUOT_LANH = {'P': 'C1', 'S': 'C1', 'R': 'R0', 'N': 'N0', 'K': 'K0'}

def xep_loai(p_am: dict[str, list[float]], moc: float) -> str:
    tat = [sum((x >= 0.5 * moc for x in v)) >= 0.9 * len(v) for v in p_am.values()]
    con = [sum((x < 0.1 * moc for x in v)) >= 0.9 * len(v) for v in p_am.values()]
    return 'OFF' if all(tat) else 'NOT OFF' if all(con) else 'PARTLY'

def phan_tich_a() -> int:
    from statistics import median
    xong = {(r['ban'], r['lan']) for r in rp.doc(MANIFEST_A) if r['trang_thai'] == 'xong_ban'}
    ra = {}
    for v, lan in sorted(xong):
        d: dict = {}
        for r in rp.doc(RESULT_A):
            if (r['ban'], r['lan']) == (v, lan) and r['ok']:
                d.setdefault(r['luot'], {})[r['qid'], r['stage']] = r
        p = {l: [(r['m'].get('prompt_eval_duration') or 0) / 1000000000.0 for (_, st), r in x.items() if st == 'generate'] for l, x in d.items()}
        moc = median(p['C1'])

        def lech(a: str, b: str) -> list[int]:
            ch = d[a].keys() & d[b].keys()
            return [sum((d[a][k]['text'] != d[b][k]['text'] for k in ch)), sum((d[a][k]['decision'] != d[b][k]['decision'] for k in ch)), len(ch)]
        log = log_path(f'A_{v}').read_text(encoding='utf-8', errors='replace')
        ra[v] = {'moc_s': round(moc, 2), 'trung_vi_p': {l: round(median(x), 3) for l, x in p.items()}, 'loai': {k: xep_loai({l: p[l] for l in ls}, moc) for k, ls in LUOT_AM.items()}, 'loai_tung_luot': {l: xep_loai({l: p[l]}, moc) for ls in LUOT_AM.values() for l in ls}, 'lech_so_C1 [byte, nhan, n]': {l: lech('C1', l) for l in d if l != 'C1'}, 'lech_so_lanh_cua_nhanh': {l: lech(LUOT_LANH[k], l) for k, ls in LUOT_AM.items() for l in ls}, 'canh_bao_invalid_option': len(re.findall('invalid option provided', log)), 'canh_bao_shift': len(re.findall('option=shift', log))}
    (KQ / 'P9_A_numbers.json').write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(ra, ensure_ascii=False, indent=1))
    return 0
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['smoke_cpu', 'doi_chung', 'a', 'phan_tich_a'])
    ap.add_argument('--ban', nargs='*', default=list(BAN), choices=BAN)
    a = ap.parse_args()
    sys.exit({'smoke_cpu': smoke_cpu, 'doi_chung': doi_chung, 'a': lambda: nhanh_a(a.ban), 'phan_tich_a': phan_tich_a}[a.lenh]())
