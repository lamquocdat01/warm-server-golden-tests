from __future__ import annotations
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from p2 import bm25, prompts, s3, s3b, stages
from p2.executors import du_lieu
from p2.lich_gio import DEM_TU, la_dem
from p2.pin import manifest, thu_muc
RESULT = HERE / 'results' / 'P8B_PILOT_20261212.jsonl'
MANIFEST = HERE / 'results' / 'P8B_PILOT_20261212.manifest.jsonl'
OLLAMA_EXE = Path(os.environ['MD_OLLAMA_EXE']) if os.environ.get('MD_OLLAMA_EXE') else s3.INSTALLED
LS_EXE = OLLAMA_EXE.parent / 'lib' / 'ollama' / 'llama-server.exe'
OLLAMA = 'http://127.0.0.1:11434'
LS_PORT = 8089
LS = f'http://127.0.0.1:{LS_PORT}'
OLLAMA_VER = '0.30.10'
MODELS = ('qwen2.5:3b', 'llama3.2:3b')
KHOI = [('qwen2.5:3b', 'E2'), ('llama3.2:3b', 'E2'), ('qwen2.5:3b', 'E1'), ('llama3.2:3b', 'E1')]
DK = ['C1', 'C2', 'WA1', 'WA2', 'WB1', 'WB2', 'I1', 'I2', 'X1', 'X2']
DK_E1_THEM = ['XP1']
SEED_B = 20261212
CHEN = 'Write a four-line poem about the sea.'
THREADS = 6
MAX_OUT = 400
RAM_MIN_GB = 6.0
PHUT_MOT_LAN = 20
TIMEOUT = 900
CHO_BAT_S = 900
THU_LAI_BAT = 2
RESULT_C = HERE / 'results' / 'P8C_CONTROL_20261215.jsonl'
MANIFEST_C = HERE / 'results' / 'P8C_CONTROL_20261215.manifest.jsonl'
DK_C = {'G0': ('X', False, False), 'G1': ('X', False, False), 'XA1': ('X', False, False), 'XA2': ('X', False, False), 'XB1': ('X', True, False), 'XB2': ('X', True, False), 'XI1': ('X', False, True), 'KG0': ('X', False, False), 'KA1': ('X', False, False), 'KA2': ('X', False, False), 'KB1': ('X', True, False), 'KB2': ('X', True, False), 'F0': ('W', False, False), 'W1': ('W', False, False), 'P1': ('XP', False, False), 'P2': ('XP', False, False)}
NHANH_C = {'E2': ['G0', 'G1', 'XA1', 'XA2', 'XB1', 'XB2', 'XI1'], 'E1b': ['KG0', 'KA1', 'KA2', 'KB1', 'KB2'], 'E1a': ['F0', 'W1', 'P1', 'P2']}
LANH_C = {'G0', 'G1', 'KG0', 'F0'}
KHOI_C = [('qwen2.5:3b', 'E2', 242), ('llama3.2:3b', 'E2', 135), ('qwen2.5:3b', 'E1b', 105), ('llama3.2:3b', 'E1b', 110), ('qwen2.5:3b', 'E1a', 55), ('llama3.2:3b', 'E1a', 55)]
KHOI_CO_NGAY = {'llama3.2:3b|E2'}
CHO_CONG_S = 1800

def in_(msg: str) -> None:
    print(f'[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}', flush=True)

def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()

def ram_gb() -> float:
    import psutil
    goc = str(OLLAMA_EXE.parent).lower()
    rieng = 0
    for p in psutil.process_iter(['name', 'exe', 'memory_info']):
        ten = (p.info['name'] or '').lower()
        if (ten.startswith('ollama') or ten.startswith('llama-server')) and (p.info['exe'] or '').lower().startswith(goc):
            rieng += p.info['memory_info'].rss if p.info['memory_info'] else 0
    return (psutil.virtual_memory().available + rieng) / 2 ** 30

def dk_cua(engine: str) -> list[str]:
    return DK + (DK_E1_THEM if engine == 'E1' else [])

def gguf(model: str) -> tuple[Path, str, str]:
    m = manifest(model)
    ten, tag = model.split(':')
    mf = thu_muc() / 'manifests/registry.ollama.ai/library' / ten / tag
    lop = [l for l in m['layers'] if l['mediaType'] == 'application/vnd.ollama.image.model']
    w = lop[0]['digest'].split(':')[1]
    return (thu_muc() / 'blobs' / f'sha256-{w}', hashlib.sha256(mf.read_bytes()).hexdigest(), w)

def _kw() -> dict:
    return {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {}

def dung_het() -> list[str]:
    import psutil
    goc = str(OLLAMA_EXE.parent).lower()
    da = []
    for p in psutil.process_iter(['name', 'exe']):
        ten = (p.info['name'] or '').lower()
        exe = (p.info['exe'] or '').lower()
        if ten.startswith('ollama') or (ten.startswith('llama-server') and exe.startswith(goc)):
            try:
                p.kill()
                da.append(p.info['name'])
            except Exception:
                pass
    time.sleep(3)
    return da

def _get(url: str, to: float=5) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=to) as r:
            return json.load(r)
    except Exception:
        return None

def _post(url: str, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.load(r)

def chan_doan() -> str:
    import psutil
    ps = list(psutil.process_iter(['name']))
    for p in ps:
        try:
            p.cpu_percent(None)
        except Exception:
            pass
    cpu = psutil.cpu_percent(interval=2)
    top = []
    for p in ps:
        try:
            top.append((p.cpu_percent(None), p.info['name']))
        except Exception:
            pass
    top = sorted((t for t in top if t[1] != 'System Idle Process'), reverse=True)[:5]
    return f'RAM {ram_gb():.1f} GB, CPU {cpu} %, top {top}'

def _bat_mot(engine: str, model: str) -> dict:
    dung_het()
    t0 = time.time()
    if engine == 'E1':
        v = s3.bat_ollama(OLLAMA_EXE, CHO_BAT_S)
        if v != OLLAMA_VER:
            raise RuntimeError(f'Ollama /api/version {v} ≠ {OLLAMA_VER}')
        return {'engine': 'E1', 'exe': str(OLLAMA_EXE), 'version': v, 't_bat_s': round(time.time() - t0, 2)}
    blob, _, _ = gguf(model)
    args = [str(LS_EXE), '-m', str(blob), '-c', '4096', '-np', '1', '-t', str(THREADS), '--host', '127.0.0.1', '--port', str(LS_PORT)]
    log = open(HERE / 'results' / 'P8B_llama_server.log', 'a', encoding='utf-8')
    subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(LS_EXE.parent), **_kw())
    han = time.time() + CHO_BAT_S
    while time.time() < han:
        h = _get(LS + '/health')
        if h and h.get('status') == 'ok':
            return {'engine': 'E2', 'exe': str(LS_EXE), 'args': args[1:], 't_bat_s': round(time.time() - t0, 2)}
        time.sleep(2)
    raise RuntimeError(f'llama-server not ready after {CHO_BAT_S} s')

def bat(engine: str, model: str) -> dict:
    for lan in range(1 + THU_LAI_BAT):
        try:
            meta = _bat_mot(engine, model)
            meta['lan_bat'] = lan + 1
            return meta
        except Exception as e:
            in_(f'start {engine} {model} attempt {lan + 1}/{1 + THU_LAI_BAT} failed: {e} — {chan_doan()}')
            loi = e
    dung_het()
    raise RuntimeError(f'start {engine} failed {1 + THU_LAI_BAT} times: {loi}')

def goi(engine: str, model: str, prompt: str, dk: str, num_predict: int=MAX_OUT) -> dict:
    t0 = time.time()
    if engine == 'E1':
        body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'stream': False, 'think': False, 'options': {'temperature': 0.0, 'seed': 0, 'num_predict': num_predict, 'num_thread': THREADS}}
        if dk.startswith('X') and (not dk.startswith('XP')):
            body['keep_alive'] = 0
        if dk.startswith('XP'):
            body['options']['cache_prompt'] = False
        r = _post(OLLAMA + '/api/chat', body)
        return {'text': (r.get('message') or {}).get('content', ''), 't_s': round(time.time() - t0, 3), 'm': {k: r.get(k) for k in ('load_duration', 'prompt_eval_count', 'prompt_eval_duration', 'eval_count', 'eval_duration', 'done_reason')}}
    body = {'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.0, 'seed': 0, 'max_tokens': num_predict, 'cache_prompt': not dk.startswith('X')}
    r = _post(LS + '/v1/chat/completions', body)
    tm = r.get('timings') or {}
    return {'text': r['choices'][0]['message'].get('content') or '', 't_s': round(time.time() - t0, 3), 'm': {'cache_n': tm.get('cache_n'), 'prompt_n': tm.get('prompt_n'), 'predicted_n': tm.get('predicted_n'), 'finish': r['choices'][0].get('finish_reason'), 'fp': r.get('system_fingerprint')}}

def mot_lan(khoi: str, luot: int, engine: str, model: str, dk: str, qids: list[str], out: Path, meta: dict) -> dict:
    c = du_lieu()
    ds = list(qids)
    dk_goi, xao, chen = DK_C.get(dk) or (dk, dk.startswith('WB'), dk.startswith('I'))
    if xao:
        random.Random(SEED_B).shuffle(ds)
    t0 = time.time()
    n_loi = 0
    for pos, qid in enumerate(ds):
        q = c['q'][qid]
        if chen:
            try:
                r = goi(engine, model, CHEN, dk_goi, 32)
                ghi(out, {'khoi': khoi, 'luot': luot, 'dk': dk, 'pos': pos, 'stage': 'chen', 'qid': qid, 'text': r['text'], 't_s': r['t_s'], 'm': r['m']})
            except Exception as e:
                in_(f'interleaved call failed: {e}')
        for st in ('route', 'generate'):
            if st == 'route':
                pr = prompts.ROUTE.format(q=q.question)
            else:
                top = [c['by_id'][d] for d, _ in bm25.search(c['idx'], q.question, stages.K)]
                pr = prompts.GENERATE.format(docs=prompts.khoi_doc(top), q=q.question)
            rec = {'khoi': khoi, 'luot': luot, 'engine': engine, 'model': model, 'dk': dk, 'pos': pos, 'stage': st, 'qid': qid, 'prompt_sha': hashlib.sha256(pr.encode()).hexdigest()[:16]}
            try:
                r = goi(engine, model, pr, dk_goi)
                dec = stages.dec_route(r['text']) if st == 'route' else stages.dec_generate(r['text'], q.gold_doc)
                rec.update(ok=True, text=r['text'], decision=dec, t_s=r['t_s'], m=r['m'])
            except Exception as e:
                n_loi += 1
                rec.update(ok=False, err=f'{type(e).__name__}: {str(e)[:300]}')
            ghi(out, rec)
    return {'n_loi': n_loi, 't_chay_s': round(time.time() - t0, 1)}

def ghi(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')

def doc(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.open(encoding='utf-8')] if path.exists() else []

def khoi_xong() -> set[str]:
    m = doc(MANIFEST)
    xong = set()
    for model, eng in KHOI:
        k = f'{model}|{eng}'
        for luot in {r['luot'] for r in m if r['khoi'] == k}:
            co = {r['dk'] for r in m if r['khoi'] == k and r['luot'] == luot and (r.get('trang_thai') == 'ok')}
            if set(dk_cua(eng)) <= co:
                xong.add(k)
    return xong

def chay_khoi(model: str, engine: str, out: Path, man: Path, qids: list[str], han: datetime | None) -> str:
    k = f'{model}|{engine}'
    luot = 1 + max([r['luot'] for r in doc(man) if r['khoi'] == k] or [0])
    blob, digest, w = gguf(model)
    chung = {'khoi': k, 'luot': luot, 'model': model, 'engine': engine, 'manifest_sha256': digest, 'weights_sha256': w, 'exe_sha256': sha_file(OLLAMA_EXE if engine == 'E1' else LS_EXE)}
    meta = {}
    if han and datetime.now() + timedelta(minutes=PHUT_MOT_LAN * len(dk_cua(engine))) > han:
        in_(f'{k}: not enough time for the whole block before {han:%H:%M} -> left for the next night')
        return 'het_gio'
    for dk in dk_cua(engine):
        if han and datetime.now() + timedelta(minutes=PHUT_MOT_LAN) > han:
            return 'het_gio'
        cho = time.time()
        while ram_gb() < RAM_MIN_GB and time.time() - cho < 600:
            time.sleep(30)
        if ram_gb() < RAM_MIN_GB:
            in_(f'free memory {ram_gb():.1f} GB < {RAM_MIN_GB} after 10 minutes -> stop')
            return 'ram'
        if dk in ('C1', 'C2') or not meta:
            try:
                meta = bat(engine, model)
            except Exception as e:
                ghi(man, {**chung, 'dk': dk, 'ts': datetime.now().isoformat(timespec='seconds'), 'err': f'{type(e).__name__}: {str(e)[:300]}', 'trang_thai': 'loi_bat'})
                in_(f'{k} run {luot} {dk}: {e} -> block skipped')
                return 'loi_bat'
        import psutil
        tai = {'ram_trong_gb': round(ram_gb(), 2), 'cpu_pct': psutil.cpu_percent(interval=2)}
        in_(f"{k} run {luot} {dk} — RAM {tai['ram_trong_gb']} GB, CPU {tai['cpu_pct']} %")
        ts = datetime.now().isoformat(timespec='seconds')
        kq = mot_lan(k, luot, engine, model, dk, qids, out, meta)
        tt = 'ok' if kq['n_loi'] <= 8 else 'hong'
        ghi(man, {**chung, 'dk': dk, 'ts': ts, 'ts_end': datetime.now().isoformat(timespec='seconds'), 'server': meta, **tai, **kq, 'trang_thai': tt})
        in_(f"  xong {dk}: {kq['t_chay_s']} s, errors {kq['n_loi']}, {tt}")
        if tt != 'ok':
            return 'hong'
    return 'ok'

def han_sang() -> datetime:
    now = datetime.now()
    h = now.replace(hour=7, minute=55, second=0, microsecond=0)
    return h if now < h else h + timedelta(days=1)
CUA_MINH: dict[int, float] = {}

def _la_server(ten: str | None) -> bool:
    return (ten or '').lower().startswith(('ollama', 'llama-server'))

def ghi_nhan_con() -> None:
    import psutil
    for p in psutil.process_iter(['pid', 'ppid', 'name', 'create_time']):
        cha = CUA_MINH.get(p.info['ppid'])
        if cha is not None and _la_server(p.info['name']) and (p.info['create_time'] >= cha):
            CUA_MINH.setdefault(p.info['pid'], p.info['create_time'])

def cua_minh_song() -> list:
    import psutil
    ra = []
    for pid, ct in CUA_MINH.items():
        try:
            p = psutil.Process(pid)
            if p.create_time() == ct:
                ra.append(p)
        except psutil.Error:
            pass
    return ra

def server_la() -> list[str]:
    import psutil
    ghi_nhan_con()
    minh = {p.pid for p in cua_minh_song()}
    return [f"{p.info['name']} pid={p.info['pid']}" for p in psutil.process_iter(['pid', 'name']) if _la_server(p.info['name']) and p.info['pid'] not in minh]

def dung_cua_minh() -> None:
    for _ in range(3):
        ghi_nhan_con()
        song = cua_minh_song()
        if not song:
            break
        for p in song:
            try:
                p.kill()
            except Exception:
                pass
        time.sleep(3)
    CUA_MINH.clear()

def ram_c() -> float:
    import psutil
    ghi_nhan_con()
    rieng = 0
    for p in cua_minh_song():
        try:
            rieng += p.memory_info().rss
        except psutil.Error:
            pass
    return (psutil.virtual_memory().available + rieng) / 2 ** 30

def _cong_ban(port: int) -> bool:
    import socket
    with socket.socket() as s:
        s.settimeout(2)
        return s.connect_ex(('127.0.0.1', port)) == 0

def kiem_ban_ghim(model: str, engine: str) -> dict:
    _, digest, w = gguf(model)
    co = {'manifest_sha256': digest, 'weights_sha256': w, 'exe_sha256': sha_file(OLLAMA_EXE if engine == 'E1' else LS_EXE)}
    goc = next((r for r in doc(MANIFEST) if r['khoi'] == f'{model}|{engine}' and r.get('trang_thai') == 'ok'))
    lech = [k for k in co if co[k] != goc[k]]
    if lech:
        raise RuntimeError(f'differs from the pilot version: {lech}')
    return {**co, 'args_pilot': goc['server'].get('args')}

def _bat_mot_c(engine: str, model: str, args_pilot: list | None) -> dict:
    import psutil
    dung_cua_minh()
    port = LS_PORT if engine == 'E2' else 11434
    t0 = time.time()
    while _cong_ban(port):
        if time.time() - t0 > CHO_CONG_S:
            raise RuntimeError(f'port {port} taken by foreign processes above {CHO_CONG_S} s: {server_la()}')
        time.sleep(30)
    t0 = time.time()
    if engine == 'E2':
        args = [str(LS_EXE), '-m', str(gguf(model)[0]), '-c', '4096', '-np', '1', '-t', str(THREADS), '--host', '127.0.0.1', '--port', str(LS_PORT)]
        if args[1:] != args_pilot:
            raise RuntimeError('llama-server flags differ from the pilot')
        env, ten_log = (None, 'P8C_llama_server.log')
    else:
        args = [str(OLLAMA_EXE), 'serve']
        env, ten_log = ({**os.environ, 'OLLAMA_NOPRUNE': '1'}, 'P8C_ollama_serve.log')
    with open(HERE / 'results' / ten_log, 'a', encoding='utf-8') as log:
        pr = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, cwd=str(Path(args[0]).parent), **_kw())
    CUA_MINH[pr.pid] = psutil.Process(pr.pid).create_time()
    while time.time() - t0 < CHO_BAT_S:
        if pr.poll() is not None:
            raise RuntimeError(f'server exited at once, code {pr.returncode}')
        if engine == 'E2':
            ok = (_get(LS + '/health') or {}).get('status') == 'ok'
        else:
            v = (_get(OLLAMA + '/api/version') or {}).get('version')
            if v and v != OLLAMA_VER:
                raise RuntimeError(f'Ollama /api/version {v} ≠ {OLLAMA_VER}')
            ok = bool(v)
        if ok:
            return {'engine': engine, 'exe': args[0], 'args': args[1:], 'pid': pr.pid, 't_bat_s': round(time.time() - t0, 2)}
        time.sleep(2)
    raise RuntimeError(f'server not ready after {CHO_BAT_S} s')

def bat_c(engine: str, model: str, args_pilot: list | None) -> dict:
    loi: Exception | None = None
    for lan in range(1 + THU_LAI_BAT):
        try:
            return {**_bat_mot_c(engine, model, args_pilot), 'lan_bat': lan + 1}
        except Exception as e:
            loi = e
            in_(f'start {engine} {model} attempt {lan + 1}/{1 + THU_LAI_BAT} failed: {e} — {chan_doan()}')
    dung_cua_minh()
    raise RuntimeError(f'start {engine} failed {1 + THU_LAI_BAT} times: {loi}')

def giay_toi_nua_dem(k: str, now: datetime) -> float:
    if k not in KHOI_CO_NGAY or now.hour < DEM_TU:
        return 0.0
    return ((now + timedelta(days=1)).replace(hour=0, minute=1, second=0, microsecond=0) - now).total_seconds()

def khoi_xong_c(man: Path) -> set[str]:
    m, xong = (doc(man), set())
    for model, nhanh, _ in KHOI_C:
        k = f'{model}|{nhanh}'
        for luot in {r['luot'] for r in m if r['khoi'] == k}:
            if set(NHANH_C[nhanh]) <= {r['dk'] for r in m if r['khoi'] == k and r['luot'] == luot and (r.get('trang_thai') == 'ok')}:
                xong.add(k)
    return xong

def chay_khoi_c(model: str, nhanh: str, out: Path, man: Path, qids: list[str], han: datetime | None, phut: int) -> str:
    import psutil
    k, engine = (f'{model}|{nhanh}', 'E2' if nhanh == 'E2' else 'E1')
    cho_ngay = giay_toi_nua_dem(k, datetime.now()) if han else 0.0
    if cho_ngay:
        in_(f"{k}: the prompt contains today's date, waiting until after midnight ({cho_ngay / 60:.0f} min) so that the whole block has one date")
        time.sleep(cho_ngay)
    if han and datetime.now() + timedelta(minutes=phut) > han:
        in_(f'{k}: needs ~ {phut} min, will not finish before {han:%H:%M} -> left for the next night')
        return 'het_gio'
    ghim = kiem_ban_ghim(model, engine)
    args_pilot = ghim.pop('args_pilot')
    luot = 1 + max([r['luot'] for r in doc(man) if r['khoi'] == k] or [0])
    chung = {'khoi': k, 'luot': luot, 'model': model, 'nhanh': nhanh, 'engine': engine, **ghim}
    meta: dict = {}
    for dk in NHANH_C[nhanh]:
        if han and datetime.now() + timedelta(minutes=phut / len(NHANH_C[nhanh])) > han:
            in_(f'{k} run {luot}: out of time before {dk}')
            return 'het_gio'
        cho = time.time()
        while ram_c() < RAM_MIN_GB and time.time() - cho < 600:
            time.sleep(30)
        if ram_c() < RAM_MIN_GB:
            in_(f'free memory {ram_c():.1f} GB < {RAM_MIN_GB} after 10 minutes -> stop')
            return 'ram'
        if dk in LANH_C:
            try:
                meta = bat_c(engine, model, args_pilot)
            except Exception as e:
                ghi(man, {**chung, 'dk': dk, 'ts': datetime.now().isoformat(timespec='seconds'), 'err': f'{type(e).__name__}: {str(e)[:300]}', 'trang_thai': 'loi_bat'})
                return 'loi_bat'
        tai = {'ram_trong_gb': round(ram_c(), 2), 'cpu_pct': psutil.cpu_percent(interval=2), 'server_la': server_la()}
        if engine == 'E1':
            tai['model_dang_nap'] = [x['name'] for x in (_get(OLLAMA + '/api/ps') or {}).get('models', [])]
        in_(f"{k} run {luot} {dk} — RAM {tai['ram_trong_gb']} GB, CPU {tai['cpu_pct']} %, foreign servers {tai['server_la']}")
        ts = datetime.now().isoformat(timespec='seconds')
        kq = mot_lan(k, luot, engine, model, dk, qids, out, meta)
        tt = 'ok' if kq['n_loi'] <= 8 else 'hong'
        ghi(man, {**chung, 'dk': dk, 'ts': ts, 'ts_end': datetime.now().isoformat(timespec='seconds'), 'server': meta, **tai, **kq, 'trang_thai': tt})
        in_(f"  xong {dk}: {kq['t_chay_s']} s, errors {kq['n_loi']}, {tt}")
        if tt != 'ok':
            return 'hong'
    return 'ok'

def main_c(lenh: str, qids: list[str]) -> int:
    if lenh == 'plan_c':
        for model, nhanh, phut in KHOI_C:
            print(model, nhanh, NHANH_C[nhanh], f'≈ {phut} min')
        print('total ~', round(sum((x[2] for x in KHOI_C)) / 60, 1), 'h')
        return 0
    if lenh == 'status_c':
        for r in doc(MANIFEST_C):
            print(r['khoi'], r['luot'], r['dk'], r['ts'], r.get('t_chay_s'), r.get('n_loi'), r['trang_thai'])
        print('block done:', sorted(khoi_xong_c(MANIFEST_C)), '/', len(KHOI_C))
        return 0
    la = server_la()
    if la:
        in_(f'WARNING: servers not started by this script (left running): {la}')
    if lenh == 'smoke_c':
        out = HERE / 'results' / f'P8C_SMOKE_{datetime.now():%Y%m%d}.jsonl'
        try:
            kq = [chay_khoi_c('llama3.2:3b', n, out, out.with_suffix('.manifest.jsonl'), qids[:2], None, 0) for n in NHANH_C]
        finally:
            dung_cua_minh()
        in_(f'smoke: {kq}')
        return 0 if set(kq) == {'ok'} else 5
    if not la_dem(datetime.now().hour):
        in_('outside the window 23-08 -> not running')
        return 2
    han, loi, thieu = (han_sang(), [], [])
    try:
        for model, nhanh, phut in KHOI_C:
            k = f'{model}|{nhanh}'
            if k in khoi_xong_c(MANIFEST_C):
                continue
            try:
                kq = chay_khoi_c(model, nhanh, RESULT_C, MANIFEST_C, qids, han, phut)
            except Exception as e:
                kq = 'loi'
                in_(f'block {k} error: {type(e).__name__}: {e}')
            in_(f'block {k}: {kq}')
            dung_cua_minh()
            if kq == 'ram':
                return 4
            if kq == 'het_gio':
                thieu.append(k)
            elif kq != 'ok':
                loi.append(k)
        if loi:
            in_(f'failed blocks (run again next night): {loi}; not reached: {thieu}')
            return 5
        if thieu:
            in_(f'not reached, left for the next night: {thieu}')
            return 3
        in_('all blocks done')
        return 0
    finally:
        dung_cua_minh()

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['plan', 'night', 'smoke', 'status', 'plan_c', 'night_c', 'smoke_c', 'status_c'])
    a = ap.parse_args()
    qids = s3b.oracle_qids()
    if a.lenh.endswith('_c'):
        return main_c(a.lenh, qids)
    if a.lenh == 'plan':
        for model, eng in KHOI:
            print(model, eng, dk_cua(eng))
        print('attempt:', sum((len(dk_cua(e)) for _, e in KHOI)), '≈', sum((len(dk_cua(e)) for _, e in KHOI)) * PHUT_MOT_LAN / 60, 'h')
        return 0
    if a.lenh == 'status':
        for r in doc(MANIFEST):
            print(r['khoi'], r['luot'], r['dk'], r['ts'], r['t_chay_s'], r['n_loi'], r['trang_thai'])
        print('block done:', sorted(khoi_xong()))
        return 0
    if a.lenh == 'smoke':
        out = HERE / 'results' / f'P8B_SMOKE_{datetime.now():%Y%m%d}.jsonl'
        man = out.with_suffix('.manifest.jsonl')
        try:
            for model, eng in KHOI:
                for dk in ('C1', 'X1'):
                    meta = bat(eng, model)
                    kq = mot_lan(f'{model}|{eng}', 1, eng, model, dk, qids[:2], out, meta)
                    ghi(man, {'khoi': f'{model}|{eng}', 'luot': 1, 'dk': dk, 'server': meta, **kq})
                    in_(f'smoke {model} {eng} {dk}: {kq}')
        finally:
            dung_het()
        return 0
    if not la_dem(datetime.now().hour):
        in_('outside the window 23-08 -> not running')
        return 2
    han = han_sang()
    loi = []
    try:
        for model, eng in KHOI:
            if f'{model}|{eng}' in khoi_xong():
                continue
            try:
                kq = chay_khoi(model, eng, RESULT, MANIFEST, qids, han)
            except Exception as e:
                kq = 'loi'
                in_(f'block {model}|{eng} error: {type(e).__name__}: {e}')
            in_(f'block {model}|{eng}: {kq}')
            if kq in ('het_gio', 'ram'):
                return {'het_gio': 3, 'ram': 4}[kq]
            if kq != 'ok':
                loi.append(f'{model}|{eng}')
                dung_het()
        if loi:
            in_(f'failed blocks tonight (run again next night): {loi}')
            return 5
        in_('all blocks done')
        return 0
    finally:
        dung_het()
if __name__ == '__main__':
    sys.exit(main())
