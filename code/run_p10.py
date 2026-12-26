from __future__ import annotations
import argparse
import hashlib
import json
import os
import platform
import random
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'scripts'))
REPO = HERE.parents[1]
P10 = REPO / 'P10'
KQ = HERE / 'results'
RESULT = KQ / 'P10_ITEM.jsonl'
MANIFEST = KQ / 'P10_LUOT.jsonl'
DOAN_LOG = KQ / 'P10_DOAN.jsonl'
SMOKE = KQ / 'P10_SMOKE.jsonl'
SMOKE_MAN = KQ / 'P10_SMOKE_LUOT.jsonl'
GHIM_FILE = P10 / 'P10_GHIM.json'
LICH_FILE = P10 / 'P10_LICH.json'
CAU_FILE = P10 / 'P10_CAU_HOI.json'
LOG_DIR = Path(os.environ.get('THS_DATASETS', 'C:\\llm-data')) / '_derived' / 'microduck_p10'
TOOLS = Path(os.environ.get('MD_TOOLS', 'C:\\llm-tools'))
BAN_DIR = Path(os.environ.get('MD_OLLAMA_VERSIONS', str(TOOLS / 'ollama_versions')))
BANS = ('0.30.7', '0.30.10', '0.40.22', '0.40.23')
BAN_CHINH = '0.40.23'
KHO_GHIM = TOOLS / 'ollama_models'
KHO_TP = TOOLS / 'ollama_models_tp'
MODELS = {'qwen2.5:3b': KHO_GHIM, 'llama3.2:3b': KHO_GHIM, 'phi4-mini:3.8b': KHO_TP}
TEN_NGAN = {'qwen2.5:3b': 'qwen', 'llama3.2:3b': 'llama', 'phi4-mini:3.8b': 'phi4'}
MODEL_4B = 'phi4-mini:3.8b'
PORT_E1 = 11435
PORT_LS = 8089
CPU_ENV = {'CUDA_VISIBLE_DEVICES': '-1', 'HIP_VISIBLE_DEVICES': '-1', 'GGML_VK_VISIBLE_DEVICES': '-1', 'OLLAMA_VULKAN': '0', 'OLLAMA_IGPU_ENABLE': '0'}
THREADS = 6
MAX_OUT = 400
CHEN = 'Write a four-line poem about the sea.'
DATE_KW = {'date_string': '26 Jul 2024'}
LS_ARGS = ['-c', '4096', '-np', '1', '-t', str(THREADS)]
TIMEOUT = 900
CHO_BAT_S = 900
THU_LAI_BAT = 2
RAM_MIN_GB = 6.0
CPU_BAN_PCT = 30.0
CHO_MAY_S = 1800
GIO_DUNG = (7, 55)
GIO_BAT_DAU_CUOI = 7
MAX_LAN_DOAN = 3
LOI_TOI_DA = 0.02
TEN_VIEC_NANG = re.compile('N03|O02|#35|detector|yolo|meva|cdnet', re.I)
DAU_GPU = re.compile('library=(CUDA|Vulkan|ROCm)|offloaded [1-9]\\d*/\\d+ layers|(CUDA|Vulkan|ROCm)\\d+ (model|KV|compute) buffer', re.I)

def in_(msg: str) -> None:
    print(f'[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}', flush=True)

def ghi(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')

def doc(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.open(encoding='utf-8') if l.strip()] if path.exists() else []

def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()

@dataclass(frozen=True)
class Luot:
    ten: str
    bat_lai: bool
    kieu: str = 'W'
    thu_tu: str = 'A'
    chen: bool = False
    doi: bool = False
    env: tuple = ()
    args: tuple = ()

@dataclass(frozen=True)
class Doan:
    id: str
    rq: str
    loai: str
    model: str | None
    ban: str
    cau: str
    luot: tuple = field(default_factory=tuple)
    nhom: str = 'loi'

def _rq1(model: str, eng: str) -> list[Doan]:
    m = TEN_NGAN[model]
    nhom = 'loi' if model != MODEL_4B else f'4B_{eng}'
    C = (Luot('G', True), Luot('L1', True), Luot('L2', True))
    W = [Luot('L3', True), *(Luot(f'WA{k}', False) for k in (1, 2, 3)), *(Luot(f'WB{k}', False, thu_tu=f'B{k}') for k in (1, 2, 3)), *(Luot(f'I{k}', False, chen=True) for k in (1, 2, 3))]
    if eng == 'E1':
        W += [Luot(f'P{k}', False, kieu='P') for k in (1, 2, 3)]
        M = (Luot('KG', True, kieu='K'), Luot('K1', False, kieu='K'), Luot('K2', False, kieu='K'), Luot('K3', False, kieu='K', thu_tu='B1'))
        tm = 'K'
    else:
        M = (Luot('XG', True, kieu='X'), Luot('X1', False, kieu='X'), Luot('X2', False, kieu='X'), Luot('X3', False, kieu='X', thu_tu='B1'))
        tm = 'X'
    return [Doan(f'RQ1|{m}|{eng}|C', 'RQ1', eng, model, BAN_CHINH, 'q120', C, nhom), Doan(f'RQ1|{m}|{eng}|W', 'RQ1', eng, model, BAN_CHINH, 'q120', tuple(W), nhom), Doan(f'RQ1|{m}|{eng}|{tm}', 'RQ1', eng, model, BAN_CHINH, 'q120', M, nhom)]

def _rq2a(ban: str) -> list[Doan]:
    q = 'qwen2.5:3b'
    main = (Luot('C1', True), Luot('C2', True), *(Luot(f'W{k}', False) for k in (1, 2, 3)), *(Luot(f'P{k}', False, kieu='P') for k in (1, 2, 3)), *(Luot(f'S{k}', False, kieu='S') for k in (1, 2, 3)), Luot('Sd', False, kieu='S', doi=True))
    R = (Luot('R0', True, env=(('LLAMA_ARG_CACHE_RAM', '0'),)), *(Luot(f'R{k}', False) for k in (1, 2, 3)), Luot('Rd', False, doi=True))
    N = (Luot('N0', True, env=(('LLAMA_ARG_CACHE_PROMPT', '0'),)), *(Luot(f'N{k}', False) for k in (1, 2, 3)), Luot('Nd', False, doi=True))
    K = (Luot('K0', True, kieu='K'), *(Luot(f'K{k}', False, kieu='K') for k in (1, 2, 3)))
    nhom = 'RQ2a_giua' if ban in ('0.30.10', '0.40.22') else 'loi'
    return [Doan(f'RQ2a|{ban}|{t}', 'RQ2a', 'E1', q, ban, 'q20', l, nhom) for t, l in (('main', main), ('R', R), ('N', N), ('K', K))]

def _rq2a_ls() -> list[Doan]:
    q = 'qwen2.5:3b'
    main = (Luot('C1', True), Luot('C2', True), *(Luot(f'W{k}', False) for k in (1, 2, 3)), *(Luot(f'X{k}', False, kieu='X') for k in (1, 2, 3)), Luot('Xd', False, kieu='X', doi=True))
    R = (Luot('CR0', True, args=('--cache-ram', '0')), *(Luot(f'CR{k}', False) for k in (1, 2, 3)), Luot('CRd', False, doi=True))
    return [Doan(f'RQ2a|LS{BAN_CHINH}|{t}', 'RQ2a', 'E2', q, BAN_CHINH, 'q20', l) for t, l in (('main', main), ('R', R))]
TP_DU_AN = ('gotests', 'pdl_c', 'pdl_s', 'council', 'mall', 'rollama')

def _rq3(da: str) -> Doan:
    return Doan(f'RQ3|{da}', 'RQ3', 'TP', None, BAN_CHINH, '-', ())

def tat_ca_doan() -> list[Doan]:
    ds: list[Doan] = []
    for model in ('qwen2.5:3b', 'llama3.2:3b'):
        ds += _rq1(model, 'E1')
    for model in ('qwen2.5:3b', 'llama3.2:3b'):
        ds += _rq1(model, 'E2')
    ds += [_rq3('gotests'), _rq3('pdl_c'), _rq3('pdl_s')]
    for ban in ('0.40.23', '0.30.7', '0.40.22', '0.30.10'):
        ds += _rq2a(ban)
    ds += _rq2a_ls()
    ds += [_rq3('council'), _rq3('mall'), _rq3('rollama')]
    ds += _rq1(MODEL_4B, 'E1') + _rq1(MODEL_4B, 'E2')
    return ds

def doan_theo_id(i: str) -> Doan:
    return next((d for d in tat_ca_doan() if d.id == i))

def cau_hoi() -> dict:
    return json.loads(CAU_FILE.read_text(encoding='utf-8'))

def ds_cau(cau: str, thu_tu: str) -> list[str]:
    c = cau_hoi()['thu_tu']
    key = {'q120': 'q120', 'q20': 'q20', 'qs': 'qs'}[cau]
    return list(c[key][thu_tu if thu_tu in c[key] else 'A'])
GIAY_ITEM_MAC_DINH = {'lanh': 9.5, 'am': 3.2, 'K': 13.0, 'X': 11.0, 'chen': 1.5}

def lich() -> dict:
    return json.loads(LICH_FILE.read_text(encoding='utf-8')) if LICH_FILE.exists() else {}

def giay_item(model: str | None, loai: str, che_do: str) -> float:
    g = (lich().get('giay_item') or {}).get(f'{model}|{loai}') or {}
    return float(g.get(che_do) or GIAY_ITEM_MAC_DINH[che_do] * (1.3 if model == MODEL_4B else 1.0))

def che_do_uoc(d: Doan, l: Luot) -> str:
    if l.kieu == 'K':
        return 'K'
    if l.kieu == 'X':
        return 'X'
    if l.bat_lai or (l.kieu == 'S' and d.ban == '0.30.7'):
        return 'lanh'
    if d.id.endswith('|R'):
        return 'lanh' if d.loai == 'E1' else 'X'
    return 'am'

def uoc_phut_luot(d: Doan, l: Luot) -> float:
    n_item = {'q120': 240, 'q20': 40, 'qs': 40}[d.cau]
    s = n_item * giay_item(d.model, d.loai, che_do_uoc(d, l)) * (2 if l.doi else 1)
    if l.chen:
        s += n_item / 2 * giay_item(d.model, d.loai, 'chen')
    return s / 60 + (0.5 if l.bat_lai else 0)
UOC_TP_PHUT = {'gotests': 40, 'pdl_c': 100, 'pdl_s': 40, 'council': 8, 'mall': 30, 'rollama': 22}

def uoc_phut(d: Doan) -> float:
    if d.loai == 'TP':
        u = float((lich().get('uoc_tp_phut') or {}).get(d.id.split('|')[1]) or UOC_TP_PHUT[d.id.split('|')[1]])
    else:
        u = sum((uoc_phut_luot(d, l) for l in d.luot))
    thuc = [r['t_phut'] for r in doc(DOAN_LOG) if r['id'] == d.id and r.get('trang_thai') == 'ok']
    return max([u, *thuc])

def duoc_gom(d: Doan, cfg: dict | None=None) -> bool:
    cfg = lich() if cfg is None else cfg
    return d.nhom == 'loi' or bool(cfg.get(f'gom_{d.nhom}'))

def trang_thai_doan() -> dict[str, dict]:
    ra: dict[str, dict] = {}
    for r in doc(DOAN_LOG):
        x = ra.setdefault(r['id'], {'xong': False, 'so_lan': 0, 'lan_ok': None})
        x['so_lan'] = max(x['so_lan'], r['lan'])
        if r.get('trang_thai') == 'ok' and (not x['xong']):
            x['xong'], x['lan_ok'] = (True, r['lan'])
    return ra

def han_sang(now: datetime) -> datetime:
    h = now.replace(hour=GIO_DUNG[0], minute=GIO_DUNG[1], second=0, microsecond=0)
    return h if now < h else h + timedelta(days=1)

def chon_doan(now: datetime, han: datetime, tt: dict, cfg: dict) -> tuple[Doan | None, list[Doan]]:
    con = [d for d in tat_ca_doan() if duoc_gom(d, cfg) and (not tt.get(d.id, {}).get('xong')) and (tt.get(d.id, {}).get('so_lan', 0) < MAX_LAN_DOAN)]
    if now.hour >= GIO_BAT_DAU_CUOI and now.hour < 12:
        return (None, con)
    for d in con:
        if now + timedelta(minutes=uoc_phut(d)) <= han:
            return (d, con)
    return (None, con)
CUA_MINH: dict[int, float] = {}

def _kw() -> dict:
    return {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {}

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

def server_la() -> list[str]:
    import psutil
    ghi_nhan_con()
    minh = {p.pid for p in cua_minh_song()}
    return [f"{p.info['name']} pid={p.info['pid']}" for p in psutil.process_iter(['pid', 'name']) if _la_server(p.info['name']) and p.info['pid'] not in minh]

def ram_gb() -> float:
    import psutil
    ghi_nhan_con()
    rieng = 0
    for p in cua_minh_song():
        try:
            rieng += p.memory_info().rss
        except psutil.Error:
            pass
    return (psutil.virtual_memory().available + rieng) / 2 ** 30

def cong_ban(port: int) -> bool:
    import socket
    with socket.socket() as s:
        s.settimeout(2)
        return s.connect_ex(('127.0.0.1', port)) == 0

def tai_may(giay: float=10.0) -> dict:
    import psutil
    ghi_nhan_con()
    minh = {p.pid for p in cua_minh_song()} | {os.getpid()}
    ps = list(psutil.process_iter(['pid', 'name', 'cmdline']))
    for p in ps:
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    tong = psutil.cpu_percent(interval=giay)
    ncpu = psutil.cpu_count() or 1
    top, minh_pct = ([], 0.0)
    for p in ps:
        try:
            c = p.cpu_percent(None) / ncpu
        except psutil.Error:
            continue
        if p.info['pid'] in minh:
            minh_pct += c
        elif p.info['name'] != 'System Idle Process':
            top.append((round(c, 1), p.info['name'], ' '.join((p.info['cmdline'] or [])[:4])[:120]))
    top.sort(reverse=True)
    return {'cpu_tong_pct': tong, 'cpu_khac_pct': round(max(0.0, tong - minh_pct), 1), 'top': top[:5]}

def task_viec_nang() -> list[str]:
    if os.name != 'nt':
        return []
    ps = "Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\\Microsoft\\*' } | ForEach-Object { $i = $_ | Get-ScheduledTaskInfo; '{0}|{1}|{2}' -f $_.TaskName, $_.State, $i.NextRunTime }"
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        return [f'cannot read Task Scheduler: {e}']
    return [l.strip() for l in out.splitlines() if TEN_VIEC_NANG.search(l) and 'Microduck_P10' not in l]

def kiem_may(cho_s: float=0) -> dict:
    t0 = time.time()
    while True:
        r = {'server_la': server_la(), 'task_viec_nang': task_viec_nang(), **tai_may(), 'ram_gb': round(ram_gb(), 1)}
        r['ban'] = bool(r['server_la'] or r['task_viec_nang'] or r['cpu_khac_pct'] > CPU_BAN_PCT or (r['ram_gb'] < RAM_MIN_GB))
        if not r['ban'] or time.time() - t0 >= cho_s:
            return r
        in_(f'machine busy, waiting: {r}')
        time.sleep(60)

def cau_hinh_may() -> dict:
    import psutil
    return {'may': platform.node(), 'cpu': platform.processor(), 'nhan_vat_ly': psutil.cpu_count(logical=False), 'luong': psutil.cpu_count(), 'ram_gb': round(psutil.virtual_memory().total / 2 ** 30, 1), 'os': platform.platform(), 'python': sys.version.split()[0], 'env_cpu': {k: os.environ.get(k) for k in CPU_ENV}}

def _get(url: str, to: float=5) -> dict | None:
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=to) as r:
            return json.load(r)
    except Exception:
        return None

def _post(url: str, body: dict) -> dict:
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.load(r)

def exe_e1(ban: str) -> Path:
    return BAN_DIR / ban / 'ollama.exe'

def exe_ls(ban: str) -> Path:
    return BAN_DIR / ban / 'lib' / 'ollama' / 'llama-server.exe'

def gguf(model: str) -> tuple[Path, str, str]:
    kho = MODELS[model]
    ten, tag = model.split(':')
    mf = kho / 'manifests/registry.ollama.ai/library' / ten / tag
    m = json.loads(mf.read_text(encoding='utf-8'))
    w = next((l for l in m['layers'] if l['mediaType'] == 'application/vnd.ollama.image.model'))['digest'].split(':')[1]
    return (kho / 'blobs' / f'sha256-{w}', hashlib.sha256(mf.read_bytes()).hexdigest(), w)

def log_server(ten: str) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    return LOG_DIR / f'serve_{ten}.log'

def _bat_e1(ban: str, kho: Path, env_them: dict, ten_log: str) -> dict:
    import psutil
    dung_cua_minh()
    if cong_ban(PORT_E1):
        raise RuntimeError(f'port {PORT_E1} is taken: {server_la()}')
    exe = exe_e1(ban)
    env = {**os.environ, **CPU_ENV, 'OLLAMA_NOPRUNE': '1', 'OLLAMA_HOST': f'127.0.0.1:{PORT_E1}', 'OLLAMA_MODELS': str(kho), **env_them}
    lf = log_server(ten_log)
    tu = lf.stat().st_size if lf.exists() else 0
    t0 = time.time()
    with open(lf, 'a', encoding='utf-8') as log:
        pr = subprocess.Popen([str(exe), 'serve'], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env, cwd=str(exe.parent), **_kw())
    CUA_MINH[pr.pid] = psutil.Process(pr.pid).create_time()
    while time.time() - t0 < CHO_BAT_S:
        if pr.poll() is not None:
            raise RuntimeError(f'server exited at once, code {pr.returncode}')
        v = (_get(f'http://127.0.0.1:{PORT_E1}/api/version') or {}).get('version')
        if v:
            if v != ban:
                raise RuntimeError(f'/api/version {v} ≠ {ban}')
            return {'engine': 'E1', 'ban': v, 'env_them': env_them, 'kho': str(kho), 'log': str(lf), 'log_tu': tu, 't_bat_s': round(time.time() - t0, 2)}
        time.sleep(1)
    raise RuntimeError(f'Ollama not ready after {CHO_BAT_S} s')

def _bat_e2(ban: str, model: str, them: tuple, ten_log: str) -> dict:
    import psutil
    dung_cua_minh()
    if cong_ban(PORT_LS):
        raise RuntimeError(f'port {PORT_LS} is taken: {server_la()}')
    exe = exe_ls(ban)
    blob = gguf(model)[0]
    args = [str(exe), '-m', str(blob), *LS_ARGS, '--host', '127.0.0.1', '--port', str(PORT_LS), *them]
    lf = log_server(ten_log)
    tu = lf.stat().st_size if lf.exists() else 0
    t0 = time.time()
    with open(lf, 'a', encoding='utf-8') as log:
        pr = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env={**os.environ, **CPU_ENV}, cwd=str(exe.parent), **_kw())
    CUA_MINH[pr.pid] = psutil.Process(pr.pid).create_time()
    while time.time() - t0 < CHO_BAT_S:
        if pr.poll() is not None:
            raise RuntimeError(f'llama-server exited at once, code {pr.returncode}')
        if (_get(f'http://127.0.0.1:{PORT_LS}/health') or {}).get('status') == 'ok':
            props = _get(f'http://127.0.0.1:{PORT_LS}/props') or {}
            return {'engine': 'E2', 'ban': ban, 'args': args[1:], 'log': str(lf), 'log_tu': tu, 't_bat_s': round(time.time() - t0, 2), 'build': props.get('build_info')}
        time.sleep(2)
    raise RuntimeError(f'llama-server not ready after {CHO_BAT_S} s')

def bat(d: Doan, l: Luot) -> dict:
    loi: Exception | None = None
    ten_log = re.sub('[^\\w.]+', '_', d.id)
    for lan in range(1 + THU_LAI_BAT):
        try:
            if d.loai == 'E1':
                meta = _bat_e1(d.ban, MODELS[d.model], dict(l.env), ten_log)
            else:
                meta = _bat_e2(d.ban, d.model, l.args, ten_log)
            meta['lan_bat'] = lan + 1
            return meta
        except Exception as e:
            loi = e
            in_(f'start {d.id} {l.ten} attempt {lan + 1}/{1 + THU_LAI_BAT} failed: {e} — {tai_may(2)} RAM {ram_gb():.1f} GB')
    dung_cua_minh()
    raise RuntimeError(f'start failed {1 + THU_LAI_BAT} times: {loi}')

def dau_gpu(meta: dict) -> list[str]:
    lf = Path(meta['log'])
    s = lf.read_bytes()[meta.get('log_tu', 0):].decode('utf-8', 'replace') if lf.exists() else ''
    return [x[:200] for x in s.splitlines() if DAU_GPU.search(x)][:5]

def vram_e1() -> list:
    return [m.get('size_vram') for m in (_get(f'http://127.0.0.1:{PORT_E1}/api/ps') or {}).get('models', [])]

def body_e1(model: str, prompt: str, kieu: str, num_predict: int=MAX_OUT) -> dict:
    b = {'model': model, 'messages': [{'role': 'user', 'content': prompt}], 'stream': False, 'think': False, 'options': {'temperature': 0.0, 'seed': 0, 'num_predict': num_predict, 'num_thread': THREADS}}
    if kieu == 'P':
        b['options']['cache_prompt'] = False
    elif kieu == 'S':
        b['shift'] = False
    elif kieu == 'K':
        b['keep_alive'] = 0
    return b

def body_e2(prompt: str, kieu: str, num_predict: int=MAX_OUT) -> dict:
    return {'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.0, 'seed': 0, 'max_tokens': num_predict, 'cache_prompt': kieu != 'X', 'chat_template_kwargs': DATE_KW}

def goi(d: Doan, prompt: str, kieu: str, num_predict: int=MAX_OUT) -> dict:
    t0 = time.time()
    if d.loai == 'E1':
        r = _post(f'http://127.0.0.1:{PORT_E1}/api/chat', body_e1(d.model, prompt, kieu, num_predict))
        return {'text': (r.get('message') or {}).get('content', ''), 't_s': round(time.time() - t0, 3), 'm': {k: r.get(k) for k in ('load_duration', 'prompt_eval_count', 'prompt_eval_duration', 'eval_count', 'eval_duration', 'total_duration', 'done_reason')}}
    r = _post(f'http://127.0.0.1:{PORT_LS}/v1/chat/completions', body_e2(prompt, kieu, num_predict))
    tm = r.get('timings') or {}
    return {'text': r['choices'][0]['message'].get('content') or '', 't_s': round(time.time() - t0, 3), 'm': {'cache_n': tm.get('cache_n'), 'prompt_n': tm.get('prompt_n'), 'prompt_ms': tm.get('prompt_ms'), 'predicted_n': tm.get('predicted_n'), 'predicted_ms': tm.get('predicted_ms'), 'finish': r['choices'][0].get('finish_reason'), 'fp': r.get('system_fingerprint')}}

def prompt_cua(c: dict, qid: str, st: str) -> str:
    from p2 import bm25, prompts, stages
    q = c['q'][qid]
    if st == 'route':
        return prompts.ROUTE.format(q=q.question)
    top = [c['by_id'][x] for x, _ in bm25.search(c['idx'], q.question, stages.K)]
    return prompts.GENERATE.format(docs=prompts.khoi_doc(top), q=q.question)

def mot_luot(d: Doan, lan: int, l: Luot, out: Path, cau: str | None=None) -> dict:
    from p2 import stages
    from p2.executors import du_lieu
    c = du_lieu()
    ds = ds_cau(cau or d.cau, l.thu_tu)
    t0, n_loi, n = (time.time(), 0, 0)
    for pos, qid in enumerate(ds):
        q = c['q'][qid]
        if l.chen:
            try:
                r = goi(d, CHEN, l.kieu, 32)
                ghi(out, {'doan': d.id, 'lan': lan, 'luot': l.ten, 'pos': pos, 'stage': 'chen', 'qid': qid, 'text': r['text'], 't_s': r['t_s'], 'm': r['m']})
            except Exception as e:
                in_(f'interleaved call failed: {e}')
        for st in ('route', 'generate'):
            pr = prompt_cua(c, qid, st)
            rec = {'doan': d.id, 'lan': lan, 'luot': l.ten, 'engine': d.loai, 'model': d.model, 'ban': d.ban, 'kieu': l.kieu, 'thu_tu': l.thu_tu, 'pos': pos, 'stage': st, 'qid': qid, 'prompt_sha': hashlib.sha256(pr.encode()).hexdigest()[:16]}
            n += 1
            try:
                if l.doi:
                    r1 = goi(d, pr, l.kieu)
                    rec['lan_1'] = {'t_s': r1['t_s'], 'm': r1['m'], 'text_sha': hashlib.sha256(r1['text'].encode()).hexdigest()[:16]}
                r = goi(d, pr, l.kieu)
                dec = stages.dec_route(r['text']) if st == 'route' else stages.dec_generate(r['text'], q.gold_doc)
                rec.update(ok=True, text=r['text'], decision=dec, t_s=r['t_s'], m=r['m'])
            except Exception as e:
                n_loi += 1
                rec.update(ok=False, err=f'{type(e).__name__}: {str(e)[:300]}')
            ghi(out, rec)
    return {'n_item': n, 'n_loi': n_loi, 't_chay_s': round(time.time() - t0, 1)}

def ghim_hien_tai(gom_model: bool=True) -> dict:
    ra: dict = {'engine': {}, 'model': {}}
    for v in BANS:
        e = exe_e1(v)
        ls = exe_ls(v)
        ra['engine'][v] = {'ollama_exe': sha_file(e), 'llama_server_exe': sha_file(ls), 'libllama_server_impl': sha_file(ls.parent / 'libllama-server-impl.dll')}
    if gom_model:
        for m in MODELS:
            blob, mf, w = gguf(m)
            ra['model'][m] = {'kho': str(MODELS[m]), 'manifest_sha256': mf, 'weights_sha256_khai': w, 'weights_sha256_bam': sha_file(blob), 'weights_size': blob.stat().st_size}
    return ra

def kiem_ghim(d: Doan) -> dict:
    g = json.loads(GHIM_FILE.read_text(encoding='utf-8'))
    e = g['engine'][d.ban]
    co = {'ollama_exe': sha_file(exe_e1(d.ban)), 'llama_server_exe': sha_file(exe_ls(d.ban))}
    lech = [k for k in co if co[k] != e[k]]
    if d.model:
        blob, mf, w = gguf(d.model)
        gm = g['model'][d.model]
        if mf != gm['manifest_sha256'] or w != gm['weights_sha256_khai'] or blob.stat().st_size != gm['weights_size']:
            lech.append('model')
    if lech:
        raise RuntimeError(f'differs from the pinned copy: {lech}')
    return {'exe_sha256': co['ollama_exe' if d.loai == 'E1' else 'llama_server_exe'], 'model_manifest_sha256': gguf(d.model)[1] if d.model else None}

def chay_doan(d: Doan, han: datetime | None, out: Path=RESULT, man: Path=MANIFEST, doan_log: Path=DOAN_LOG, cau: str | None=None) -> str:
    lan = 1 + max([r['lan'] for r in doc(doan_log) if r['id'] == d.id] or [0])
    t0, ts = (time.time(), datetime.now().isoformat(timespec='seconds'))
    tt, ghi_chu = ('ok', '')
    try:
        if d.loai == 'TP':
            import p10_tp
            tt, ghi_chu = p10_tp.chay(d.id.split('|')[1], lan, han)
            return tt
        ghim = kiem_ghim(d)
        meta: dict = {}
        for l in d.luot:
            if han and datetime.now() + timedelta(minutes=uoc_phut_luot(d, l)) > han:
                tt, ghi_chu = ('het_gio', f'before {l.ten}')
                return tt
            if ram_gb() < RAM_MIN_GB:
                t_cho = time.time()
                while ram_gb() < RAM_MIN_GB and time.time() - t_cho < 600:
                    time.sleep(30)
                if ram_gb() < RAM_MIN_GB:
                    tt, ghi_chu = ('ram', f'RAM {ram_gb():.1f} GB before {l.ten}')
                    return tt
            if l.bat_lai or not meta:
                try:
                    meta = bat(d, l)
                except Exception as e:
                    tt, ghi_chu = ('loi_bat', f'{l.ten}: {e}')
                    return tt
            tai = {'ram_gb': round(ram_gb(), 2), **{k: v for k, v in tai_may(3).items() if k != 'top'}, 'server_la': server_la()}
            in_(f'{d.id} attempt {lan} {l.ten} — {tai}')
            ts_l = datetime.now().isoformat(timespec='seconds')
            kq = mot_luot(d, lan, l, out, cau)
            gpu = dau_gpu(meta) + ([f'size_vram {v}' for v in vram_e1() if v] if d.loai == 'E1' else [])
            hong = kq['n_loi'] > LOI_TOI_DA * kq['n_item']
            ghi(man, {'doan': d.id, 'lan': lan, 'luot': l.ten, 'rq': d.rq, 'engine': d.loai, 'model': d.model, 'ban': d.ban, 'kieu': l.kieu, 'thu_tu': l.thu_tu, 'chen': l.chen, 'doi': l.doi, 'bat_lai': l.bat_lai, 'env': dict(l.env), 'args_them': list(l.args), 'ts': ts_l, 'ts_end': datetime.now().isoformat(timespec='seconds'), 'server': {k: v for k, v in meta.items() if k != 'log_tu'}, **ghim, **tai, **kq, 'dau_gpu': gpu, 'trang_thai': 'hong' if hong or gpu else 'ok'})
            in_(f"  xong {l.ten}: {kq['t_chay_s']} s, errors {kq['n_loi']}/{kq['n_item']}")
            if gpu:
                tt, ghi_chu = ('gpu', f'{l.ten}: {gpu}')
                return tt
            if hong:
                tt, ghi_chu = ('hong', f"{l.ten}: {kq['n_loi']} failed")
                return tt
        return tt
    except Exception as e:
        tt, ghi_chu = ('hong', f'{type(e).__name__}: {str(e)[:300]}')
        in_(f'block {d.id} error: {ghi_chu}')
        return tt
    finally:
        dung_cua_minh()
        ghi(doan_log, {'id': d.id, 'lan': lan, 'trang_thai': tt, 'ghi_chu': ghi_chu, 'ts': ts, 'ts_end': datetime.now().isoformat(timespec='seconds'), 't_phut': round((time.time() - t0) / 60, 1)})

def giu_thuc() -> None:
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(2147483648 | 1)

def trong_khung_dem(n: datetime) -> bool:
    return n.hour >= 23 or n.hour < GIO_BAT_DAU_CUOI

def night(bo_gio: bool=False) -> int:
    cfg = lich()
    if not cfg:
        in_('P10_LICH.json is missing (Amendment 1 after the smoke run) -> not running')
        return 7
    now = datetime.now()
    if not bo_gio and (not trong_khung_dem(now)):
        in_('outside the window 23:00-07:00 -> not running')
        return 2
    han = han_sang(now) if not bo_gio else now + timedelta(days=2)
    giu_thuc()
    ghi(KQ / 'P10_DEM.jsonl', {'ts': now.isoformat(timespec='seconds'), 'han': han.isoformat(timespec='minutes'), **cau_hinh_may()})
    may = kiem_may(CHO_MAY_S)
    in_(f'check machine: {may}')
    if may['ban']:
        in_('machine still busy after 30 minutes -> no run tonight, log it and ask')
        return 6
    loi = []
    while True:
        tt = trang_thai_doan()
        d, con = chon_doan(datetime.now(), han, tt, cfg)
        if not con:
            in_('all blocks done')
            return 5 if loi else 0
        if d is None:
            in_(f'no block fits into the remaining time; unfinished {len(con)}: {[x.id for x in con][:8]}')
            return 5 if loi else 3
        may = kiem_may(CHO_MAY_S)
        if may['ban']:
            in_(f'machine busy before {d.id}: {may}')
            return 6
        in_(f'start {d.id} (estimate {uoc_phut(d):.0f} min)')
        kq = chay_doan(d, han)
        in_(f'block {d.id}: {kq}')
        if kq == 'ram':
            return 4
        if kq == 'gpu':
            return 6
        if kq == 'het_gio':
            return 3
        if kq != 'ok':
            loi.append(d.id)
SMOKE_DOAN = KQ / 'P10_SMOKE_DOAN.jsonl'
SMOKE_TP = KQ / 'P10_SMOKE_TP.jsonl'
SMOKE_BAO = P10 / 'P10_SMOKE_BAO.json'

def doan_smoke() -> list[Doan]:
    ds = []
    for model in MODELS:
        m = TEN_NGAN[model]
        for eng in ('E1', 'E2'):
            mit = Luot('SK', True, kieu='K') if eng == 'E1' else Luot('SX', False, kieu='X')
            ds.append(Doan(f'SMOKE|{m}|{eng}', 'SMOKE', eng, model, BAN_CHINH, 'qs', (Luot('S0', True), Luot('S1', True), Luot('SW', False), Luot('SI', False, chen=True), mit)))
    return ds

def kiem_template_ngay() -> dict:
    d = Doan('SMOKE|llama|E2|tpl', 'SMOKE', 'E2', 'llama3.2:3b', BAN_CHINH, 'qs', ())
    try:
        meta = bat(d, Luot('T', True))
        body = {'messages': [{'role': 'user', 'content': 'hi'}], 'chat_template_kwargs': DATE_KW}
        co = _post(f'http://127.0.0.1:{PORT_LS}/apply-template', body).get('prompt', '')
        khong = _post(f'http://127.0.0.1:{PORT_LS}/apply-template', {'messages': body['messages']}).get('prompt', '')
        return {'co_kwargs_chua_ngay_ghim': DATE_KW['date_string'] in co, 'khong_kwargs_chua_ngay_ghim': DATE_KW['date_string'] in khong, 'doan_co': co[:200], 'doan_khong': khong[:200], 'server': {k: meta[k] for k in ('ban', 'build') if k in meta}}
    except Exception as e:
        return {'loi': f'{type(e).__name__}: {e}'}
    finally:
        dung_cua_minh()

def smoke(chi: list[str] | None=None) -> int:
    may = kiem_may(0)
    in_(f'check machine: {may}')
    if may['server_la']:
        in_('foreign server found -> no smoke run')
        return 6
    kq = {}
    xong = {r['id'] for r in doc(SMOKE_DOAN) if r['trang_thai'] == 'ok'}
    for d in doan_smoke():
        if chi and d.id not in chi or d.id in xong:
            continue
        kq[d.id] = chay_doan(d, None, SMOKE, SMOKE_MAN, SMOKE_DOAN)
    if not chi or 'tpl' in chi:
        ghi(SMOKE_TP, {'kiem': 'template_ngay', **kiem_template_ngay()})
    if not chi or 'tp' in chi:
        import p10_tp
        for da in TP_DU_AN:
            if da == 'pdl_s':
                continue
            try:
                r = p10_tp.smoke_tp('pdl' if da == 'pdl_c' else da)
            except Exception as e:
                r = {'du_an': da, 'ok': False, 'loi': f'{type(e).__name__}: {e}'}
            ghi(SMOKE_TP, r)
            in_(f'smoke TP {da}: {r}')
    in_(f'smoke: {kq}')
    return 0 if set(kq.values()) <= {'ok'} else 5
GIO_MOI_DEM = 8.0
DEM_TOI_DA_KE_HOACH = 7
SO_LUOT_TP = {'gotests': 18, 'pdl_c': 18, 'pdl_s': 7, 'council': 15, 'mall': 18, 'rollama': 15}
HE_SO_AM_TP = 1.3

def so_lieu_smoke() -> dict:
    from statistics import mean
    man = {(r['doan'], r['luot']): r for r in doc(SMOKE_MAN) if r['trang_thai'] == 'ok'}
    item: dict = {}
    for r in doc(SMOKE):
        if r.get('ok') is not False:
            item.setdefault((r['doan'], r['luot']), []).append(r)
    ra: dict = {'giay_item': {}, 'lanh_lanh': {}, 'thieu': []}
    for d in doan_smoke():
        k = f'{d.model}|{d.loai}'
        if not all(((d.id, l.ten) in man for l in d.luot)):
            ra['thieu'].append(d.id)
            continue
        t = lambda luot, st=None: [x['t_s'] for x in item[d.id, luot] if st is None and x['stage'] != 'chen' or x['stage'] == st]
        mit = 'SK' if d.loai == 'E1' else 'SX'
        ra['giay_item'][k] = {'lanh': round(mean(t('S0') + t('S1')), 3), 'am': round(mean(t('SW')), 3), 'K' if d.loai == 'E1' else 'X': round(mean(t(mit)), 3), 'chen': round(mean(t('SI', 'chen')), 3)}
        a = {(x['qid'], x['stage']): x['text'] for x in item[d.id, 'S0'] if x['stage'] != 'chen'}
        b_ = {(x['qid'], x['stage']): x['text'] for x in item[d.id, 'S1'] if x['stage'] != 'chen'}
        ra['lanh_lanh'][d.id] = {'n': len(a.keys() & b_.keys()), 'khac_byte': sum((a[q] != b_[q] for q in a.keys() & b_.keys()))}
    tp = {r['du_an']: r for r in doc(SMOKE_TP) if r.get('du_an')}
    ra['tp_luot_lanh_s'] = {k: v.get('t_s') for k, v in tp.items()}
    ra['tp_ok'] = {k: v.get('ok') for k, v in tp.items()}
    tpl = [r for r in doc(SMOKE_TP) if r.get('kiem') == 'template_ngay']
    ra['template_ngay'] = tpl[-1] if tpl else None
    return ra

def lap_lich(sl: dict) -> dict:
    import math
    cfg: dict = {'giay_item': dict(sl['giay_item']), 'uoc_tp_phut': {}}
    for da, n in SO_LUOT_TP.items():
        t = sl['tp_luot_lanh_s'].get('pdl' if da.startswith('pdl') else da)
        if t:
            cfg['uoc_tp_phut'][da] = round(n * t * HE_SO_AM_TP / 60, 1)
    global LICH_FILE
    cu, LICH_FILE = (LICH_FILE, P10 / '_lap_lich_tam.json')
    try:
        LICH_FILE.write_text(json.dumps(cfg), encoding='utf-8')
        gio = {}
        for d in tat_ca_doan():
            gio.setdefault(d.nhom, 0.0)
            gio[d.nhom] += uoc_phut(d) / 60
    finally:
        LICH_FILE.unlink(missing_ok=True)
        LICH_FILE = cu
    tran = DEM_TOI_DA_KE_HOACH * GIO_MOI_DEM
    H = gio['loi'] + gio.get('RQ2a_giua', 0)
    cfg['gom_RQ2a_giua'] = True
    if H > tran:
        cfg['gom_RQ2a_giua'] = False
        H = gio['loi']
    cfg['gom_4B_E1'] = H + gio['4B_E1'] <= tran
    if cfg['gom_4B_E1']:
        H += gio['4B_E1']
    cfg['gom_4B_E2'] = cfg['gom_4B_E1'] and H + gio['4B_E2'] <= tran
    if cfg['gom_4B_E2']:
        H += gio['4B_E2']
    cfg['gio_theo_nhom'] = {k: round(v, 1) for k, v in gio.items()}
    cfg['gio_ke_hoach'] = round(H, 1)
    cfg['so_dem_ke_hoach'] = math.ceil(H / GIO_MOI_DEM)
    cfg['so_dem_toi_da'] = cfg['so_dem_ke_hoach'] + 1
    cfg['dung_hoi_anh'] = H > tran
    cfg['lanh_lanh_bang_0'] = all((v['khac_byte'] == 0 for v in sl['lanh_lanh'].values())) and (not sl['thieu'])
    return cfg

def plan() -> int:
    cfg = lich()
    tong = 0.0
    for d in tat_ca_doan():
        u = uoc_phut(d)
        gom = duoc_gom(d, cfg) if cfg else d.nhom == 'loi'
        tong += u if gom else 0
        print(f"{d.id:28s} {d.nhom:6s} {('gom' if gom else '—'):4s} {len(d.luot):3d} runs  ~ {u:6.0f} min")
    print(f'total (included blocks) ~ {tong / 60:.1f} h')
    return 0

def status() -> int:
    tt = trang_thai_doan()
    cfg = lich()
    for d in tat_ca_doan():
        x = tt.get(d.id, {})
        print(f"{d.id:28s} {('XONG' if x.get('xong') else '-'):5s} attempt {x.get('so_lan', 0)} {('' if duoc_gom(d, cfg) else '(not included)')}")
    for r in doc(DOAN_LOG)[-12:]:
        print(r['ts'], r['id'], r['lan'], r['trang_thai'], r.get('t_phut'), r.get('ghi_chu', '')[:80])
    return 0

def bam() -> int:
    g = ghim_hien_tai()
    g['ts'] = datetime.now().isoformat(timespec='seconds')
    g['may'] = cau_hinh_may()
    GHIM_FILE.write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(g, ensure_ascii=False, indent=1))
    return 0

def lich_tu_smoke() -> int:
    if LICH_FILE.exists():
        print(f'{LICH_FILE} exists already - not overwritten')
        return 1
    sl = so_lieu_smoke()
    cfg = lap_lich(sl) if not sl['thieu'] else None
    SMOKE_BAO.write_text(json.dumps({'so_lieu': sl, 'lich': cfg}, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps({'so_lieu': sl, 'lich': cfg}, ensure_ascii=False, indent=1))
    if cfg is None or not cfg['lanh_lanh_bang_0'] or cfg['dung_hoi_anh']:
        print('P10_LICH.json NOT written: smoke incomplete, cold-cold not 0, or above the ceiling -> STOP')
        return 5
    cfg['ts'] = datetime.now().isoformat(timespec='seconds')
    LICH_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    return 0

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['plan', 'bam', 'kiem_may', 'smoke', 'lap_lich', 'night', 'status'])
    ap.add_argument('--bo-gio', action='store_true', help='ignore the time window (only with a fake server in tests)')
    ap.add_argument('--chi', nargs='*', help="smoke: only these blocks (id), 'tpl', 'tp'")
    a = ap.parse_args()
    if a.lenh == 'kiem_may':
        print(json.dumps(kiem_may(0), ensure_ascii=False, indent=1))
        return 0
    return {'plan': plan, 'bam': bam, 'smoke': lambda: smoke(a.chi), 'lap_lich': lich_tu_smoke, 'status': status, 'night': lambda: night(a.bo_gio)}[a.lenh]()
if __name__ == '__main__':
    sys.exit(main())
