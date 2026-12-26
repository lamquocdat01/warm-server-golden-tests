from __future__ import annotations
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_p9b_golden as g
b, p9, rp, TOOLS, SEED = (g.b, g.p9, g.rp, g.TOOLS, g.SEED)
PDL = Path(os.environ.get('MD_PDL', 'C:\\projects\\third_party\\pdl'))
PY_PDL = TOOLS / 'venv_pdl' / 'Scripts' / 'python.exe'
COMMIT = 'ee4b786e8d8db2d8b9df3f675bdb2b700c72dfd2'
BAN_OLLAMA = '0.40.22'
KQ = p9.KQ
RESULT, GOI, MANIFEST = (KQ / f'P9CP_20261218.{d}.jsonl' for d in ('test', 'goi', 'manifest'))
NUMBERS, LOG_DIR, GOLDEN, TAP = (KQ / 'P9CP_numbers.json', KQ / 'P9CP_log', KQ / 'P9CP_golden', KQ / 'P9CP_tap_xet.json')
TEN_LOG = 'CP_pdl'
HAN_CT_S, HAN_LUOT_S = (900, 9000)
GIO_DUNG = (7, 55)
MANG = ['contrib/prompt_library/ProbReAct.pdl', 'contrib/prompt_library/ReAct.pdl', 'contrib/prompt_library/ReWoo.pdl', 'contrib/prompt_library/tools.pdl', 'examples/demo/10-sdg.pdl', 'examples/teacher/teacher.pdl', 'examples/tools/search.pdl', 'examples/tutorial/programs/weather.pdl', 'src/pdl/pdl_stdlib.pdl']
MUC = {'unexpected parse error': 'error', 'unexpected runtime error': 'error', 'wrong result': 'failed', 'wrong REPLAY result': 'failed'}
RE_MUC = re.compile('^File that produced (unexpected parse error|unexpected runtime error|wrong result|wrong REPLAY result): (.+?)\\s*$', re.M)
RE_CHU = re.compile('^File that produced wrong result: (.+?)\\nActual result \\(copy everything below this line\\):\\n\\S* -+\\n(.*?)\\n-{61}$', re.M | re.S)

class Proxy(g.Proxy):
    v1: list = []

    def _sua(self, than: bytes) -> bytes:
        if self.path.startswith('/v1/') and than:
            try:
                y = json.loads(than)
            except ValueError:
                y = {}
            if y.get('messages') or y.get('prompt'):
                Proxy.v1.append((b.Proxy.luot[1], b.Proxy.luot[2], self.path))
        return super()._sua(than)

def cau_hinh_ho() -> dict:
    return yaml.safe_load((PDL / 'tests' / 'test_examples_run.yaml').read_text(encoding='utf-8'))

def ung_vien(c: dict | None=None, goc: Path=PDL) -> list[str]:
    c = c or cau_hinh_ho()
    bo = set(c['skip']) | set(c.get('unstable_result') or []) | set(c['expected_parse_error']) | set(c['expected_runtime_error'])
    tat = sorted((p.relative_to(goc).as_posix() for p in goc.glob('**/*.pdl') if 'tests/errors/corpus' not in p.relative_to(goc).as_posix()))
    return [f for f in tat if f not in bo and f not in MANG]

def ghi_cau_hinh(check: list[str], cap_nhat: bool, ten: str) -> Path:
    c = cau_hinh_ho()
    c['check'], c['update_results'] = (list(check), cap_nhat)
    f = LOG_DIR / f'cfg_{ten}.yaml'
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(c, allow_unicode=True, sort_keys=False), encoding='utf-8')
    return f

def file_kq(ct: str) -> list[Path]:
    p = Path(ct)
    return sorted((PDL / 'tests' / 'results' / p.parent).glob(p.stem + '.*.result'))

def xoa_kq(S: list[str]) -> None:
    for ct in S:
        for f in file_kq(ct):
            f.unlink()

def cat_golden(S: list[str], bo: str) -> list[str]:
    hong = []
    for ct in S:
        f = PDL / 'tests' / 'results' / Path(ct).parent / (Path(ct).stem + '.0.result')
        if not f.exists():
            hong.append(ct)
            continue
        dich = GOLDEN / bo / Path(ct).parent / f.name
        dich.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dich)
    return hong

def dat_golden(S: list[str], bo: str) -> None:
    xoa_kq(S)
    for ct in S:
        nguon = GOLDEN / bo / Path(ct).parent / (Path(ct).stem + '.0.result')
        if nguon.exists():
            dich = PDL / 'tests' / 'results' / Path(ct).parent / nguon.name
            dich.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(nguon, dich)

def tra_ve_ban_ho() -> None:
    subprocess.run(['git', '-C', str(PDL), 'checkout', '-q', '--', 'tests/results'], check=True)
    subprocess.run(['git', '-C', str(PDL), 'clean', '-fq', '--', 'tests/results'], check=True)

def bien_the_ho(ct: str) -> list[str]:
    p = Path(ct)
    ds = subprocess.run(['git', '-C', str(PDL), 'ls-tree', '--name-only', 'HEAD', f'tests/results/{p.parent.as_posix()}/'], capture_output=True, text=True, encoding='utf-8').stdout.split()
    ra = []
    for f in ds:
        if re.fullmatch(re.escape(f'tests/results/{p.parent.as_posix()}/{p.stem}') + '\\.\\d+\\.result', f):
            ra.append(subprocess.run(['git', '-C', str(PDL), 'show', f'HEAD:{f}'], capture_output=True, text=True, encoding='utf-8').stdout)
    return ra

def chuan(s: str) -> str:
    return s.replace(' ', '').strip()

def chay_pytest(check: list[str], cap_nhat: bool, ten: str, han_s: int) -> tuple[int, str]:
    cfg = ghi_cau_hinh(check, cap_nhat, ten)
    env = {'EXAMPLES_RUN_FILE': str(cfg), 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'LITELLM_LOCAL_MODEL_COST_MAP': 'True'}
    g.HAN_S = han_s
    return g.chay_lenh([PY_PDL, '-m', 'pytest', '-q', '-s', '-p', 'no:cacheprovider', '--disable-pytest-warnings', 'tests/test_examples_run.py'], PDL, env, LOG_DIR / f'{ten}.txt')

def doc_kq(s: str, check: list[str]) -> list[dict]:
    muc: dict[str, list[str]] = {}
    for m in RE_MUC.finditer(s):
        muc.setdefault(m.group(2), []).append(m.group(1))
    chu = {m.group(1): m.group(2) for m in RE_CHU.finditer(s)}
    ra = []
    for ct in check:
        ds = muc.get(ct, [])
        kq = 'error' if any((MUC[x] == 'error' for x in ds)) else 'failed' if ds else 'passed'
        ra.append({'test': ct, 'kq': kq, 'muc': ds, **({'got': chu[ct]} if ct in chu else {})})
    return ra

def hop_le_rc(rc: int) -> bool:
    return rc in (0, 1)

def bat_proxy() -> ThreadingHTTPServer:
    if rp._cong_ban(b.PROXY_PORT):
        raise SystemExit(f'port {b.PROXY_PORT} is in use')
    b.GOI_B = GOI
    sv = ThreadingHTTPServer(('127.0.0.1', b.PROXY_PORT), Proxy)
    sv.daemon_threads, sv.handle_error = (True, lambda *_: None)
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    return sv

def bat_server() -> dict:
    meta = p9.bat(p9.BAN_DIR / BAN_OLLAMA / 'ollama.exe', TEN_LOG, {'OLLAMA_MODELS': str(TOOLS / 'ollama_models_tp')})
    if meta['version'] != BAN_OLLAMA and (not meta.get('gia')):
        raise RuntimeError(f"server reports {meta['version']}")
    return meta

def kiem_commit() -> None:
    head = subprocess.run(['git', '-C', str(PDL), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if head != COMMIT:
        raise SystemExit(f'PDL at commit {head}, differs from the plan')
    if subprocess.run(['git', '-C', str(PDL), 'status', '--porcelain', '--', 'tests', 'src', 'examples', 'contrib'], capture_output=True, text=True).stdout.strip():
        raise SystemExit('the PDL tree has changes that were not reverted')

def dem_goi(luot: str) -> dict[str, int]:
    ra: dict[str, int] = {}
    for r in rp.doc(GOI):
        if r['luot'] == luot and r['model'] and (r['http'] == 200) and (r['prompt_eval_count'] is not None or (r['eval_count'] or 0) > 0):
            ra[r['lan']] = ra.get(r['lan'], 0) + 1
    return ra

def do() -> int:
    kiem_commit()
    if any((r['luot'] == 'D' for r in rp.doc(MANIFEST))):
        raise SystemExit('run D already in the manifest')
    ds = ung_vien()
    sv = bat_proxy()
    t0, ts = (time.time(), datetime.now().isoformat(timespec='seconds'))
    kq_all, rc_all = ([], {})
    try:
        meta = bat_server()
        tu = p9.log_path(TEN_LOG).stat().st_size
        g.Proxy.tiem = None
        for i, ct in enumerate(ds):
            if rp.ram_c() < rp.RAM_MIN_GB:
                print('free memory below the limit -> stop')
                return 4
            b.Proxy.luot = ('pdl', 'D', ct)
            t1 = time.time()
            rc, s = chay_pytest([ct], False, f'D_{i:03d}', HAN_CT_S)
            r = doc_kq(s, [ct])[0] if hop_le_rc(rc) else {'test': ct, 'kq': 'error', 'muc': [f'rc={rc}']}
            r['t_s'] = round(time.time() - t1, 1)
            rc_all[ct] = rc
            kq_all.append(r)
            rp.ghi(RESULT, {'du_an': 'pdl', 'luot': 'D', **r})
            rp.in_(f"D {i + 1}/{len(ds)} {ct}: {r['kq']} rc={rc} {r['t_s']} s")
        goi = dem_goi('D')
        v1 = {ct for _, ct, _ in Proxy.v1}
        S, loai = ([], {})
        for r in kq_all:
            ct = r['test']
            if r['kq'] == 'error':
                loai[ct] = 'error in D'
            elif not goi.get(ct):
                loai[ct] = 'does not call /api/chat or /api/generate'
            elif ct in v1:
                loai[ct] = 'has requests to /v1'
            else:
                S.append(ct)
        TAP.write_text(json.dumps({'S': S, 'loai': loai, 'mang': MANG, 'goi_D': goi, 'v1_D': sorted(v1)}, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
        dem = {k: sum((r['kq'] == k for r in kq_all)) for k in ('passed', 'failed', 'error')}
        gpu = p9.kiem_cpu(TEN_LOG, meta['log_tu_byte'])['dau_gpu']
        rp.ghi(MANIFEST, {'du_an': 'pdl', 'luot': 'D', 'commit': COMMIT, 'ollama': meta['version'], 'bat_lai': True, 'xao': False, 'tiem': None, 'golden': 'ho', 'tao': False, 'ts': ts, 'rc': 0, 't_chay_s': round(time.time() - t0, 1), 'dem': dem, 'n_ung_vien': len(ds), 'n_S': len(S), 'cache': g.cache_tu_log(TEN_LOG, tu), 'dau_gpu': gpu})
        rp.in_(f'D xong: {dem}, |S| = {len(S)}, {time.time() - t0:.0f} s')
        return 6 if gpu else 0
    finally:
        sv.shutdown()
        sv.server_close()
        rp.dung_cua_minh()
        tra_ve_ban_ho()

def con_du_gio(dai_nhat_s: float, bay_gio: datetime | None=None) -> bool:
    n = bay_gio or datetime.now()
    moc = n.replace(hour=GIO_DUNG[0], minute=GIO_DUNG[1], second=0, microsecond=0)
    if moc <= n and n.hour >= 12:
        moc += timedelta(days=1)
    return n + timedelta(seconds=dai_nhat_s) <= moc

def trong_khung_dem(n: datetime) -> bool:
    return n.hour >= 23 or (n.hour == 22 and n.minute >= 55) or n.hour < 7

def giu_thuc() -> None:
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(2147483648 | 1)

def chay(bo_gio: bool=False) -> int:
    if not bo_gio and (not trong_khung_dem(datetime.now())):
        print('outside the night window 22:55-07:00 -> not starting')
        return 5
    kiem_commit()
    tap = json.loads(TAP.read_text(encoding='utf-8'))
    S = tap['S']
    if not S:
        raise SystemExit('the set of programs is empty')
    if any((r['luot'] != 'D' for r in rp.doc(MANIFEST))):
        raise SystemExit('main runs already in the manifest - a warm state cannot be continued, not running on top')
    d = next((r for r in rp.doc(MANIFEST) if r['luot'] == 'D'))
    dai_nhat = float(d['t_chay_s']) * 0.5
    sv = bat_proxy()
    hong: dict[str, list[str]] = {}
    meta = {}
    try:
        for luot, lai, xao, tiem, bo, tao in g.LUOT_T1:
            if not bo_gio and (not con_du_gio(dai_nhat)):
                print(f'not enough time for {luot} before {GIO_DUNG[0]:02d}:{GIO_DUNG[1]:02d} -> STOP')
                return 5
            if rp.ram_c() < rp.RAM_MIN_GB:
                print('free memory below the limit -> stop')
                return 4
            if lai:
                meta = bat_server()
            xet = [ct for ct in S if ct not in hong.get(bo, [])]
            if tao:
                xoa_kq(xet)
            else:
                dat_golden(xet, bo)
            b.Proxy.luot, g.Proxy.tiem = (('pdl', luot, 1), tiem)
            thu_tu = g.thu_tu_xao(xet) if xao else list(xet)
            tu, ts, t0 = (p9.log_path(TEN_LOG).stat().st_size, datetime.now().isoformat(timespec='seconds'), time.time())
            rc, s = chay_pytest(thu_tu, tao, luot, HAN_LUOT_S)
            if not hop_le_rc(rc):
                raise RuntimeError(f"{luot}: pytest returned {rc} - run failed, see {LOG_DIR / (luot + '.txt')}")
            kq = doc_kq(s, thu_tu)
            if tao:
                hong[bo] = cat_golden(xet, bo)
                if hong[bo]:
                    rp.in_(f'unusable golden ({bo}): {hong[bo]}')
                if len(hong[bo]) == len(xet):
                    raise RuntimeError('all golden files unusable -> harness fault')
            for r in kq:
                rp.ghi(RESULT, {'du_an': 'pdl', 'luot': luot, **r})
            t = round(time.time() - t0, 1)
            dai_nhat = max(dai_nhat, t)
            dem = {k: sum((r['kq'] == k for r in kq)) for k in ('passed', 'failed', 'error')}
            cache = g.cache_tu_log(TEN_LOG, tu)
            gpu = p9.kiem_cpu(TEN_LOG, meta['log_tu_byte'])['dau_gpu']
            rp.ghi(MANIFEST, {'du_an': 'pdl', 'luot': luot, 'commit': COMMIT, 'ollama': meta['version'], 'bat_lai': lai, 'xao': xao, 'tiem': tiem, 'golden': bo, 'tao': tao, 'golden_hong': hong.get(bo) if tao else None, 'ts': ts, 'rc': rc, 't_chay_s': t, 'dem': dem, 'thu_tu': thu_tu, 'cache': cache, 'dau_gpu': gpu, 'v1': sum((x[0] == luot for x in Proxy.v1))})
            rp.in_(f'pdl {luot}: rc={rc} {t:.0f} s {dem}')
            if gpu:
                print('GPU MARKS -> STOP')
                return 6
    finally:
        sv.shutdown()
        sv.server_close()
        rp.dung_cua_minh()
        tra_ve_ban_ho()
    return 0

def ty_le_cache_0(cache: list[list[int]]) -> float:
    return sum((y == 0 for _, y in cache)) / len(cache) if cache else 0.0

def phan_tich() -> int:
    man = {r['luot']: r for r in rp.doc(MANIFEST)}
    lich = [x[0] for x in g.LUOT_T1]
    ra: dict = {'tap': json.loads(TAP.read_text(encoding='utf-8')) if TAP.exists() else None}
    if 'D' in man:
        dD = [r for r in rp.doc(RESULT) if r['luot'] == 'D']
        S = set(ra['tap']['S']) if ra['tap'] else set()
        ra['D'] = {'dem': man['D']['dem'], 'n_S': len(S), 'S_khop_golden_ho': sum((r['kq'] == 'passed' for r in dD if r['test'] in S)), 't_s': man['D']['t_chay_s']}
    thieu = [l for l in lich if l not in man]
    if thieu:
        ra['thieu_luot'] = thieu
        ra['ket_luan'] = 'not enough runs -> PDL not met -> EMSE (Q2)' if 'G' in man else 'not run yet'
        kq_p: dict = {}
        for r in rp.doc(RESULT):
            kq_p.setdefault(r['luot'], {})[r['test']] = r
        ra['do_luot_da_chay'] = {l: sorted((t for t, r in kq_p[l].items() if r['kq'] in g.TRUOT)) for l in lich if l in man and (not man[l]['tao']) and (l in kq_p)}
        if 'L1' in man and 'L2' in man:
            lanh = set(ra['do_luot_da_chay']['L1']) | set(ra['do_luot_da_chay']['L2'])
            ra['dieu_kien_a_lanh_0_do'] = not lanh
            if lanh:
                ra['ket_luan'] = 'red in a cold run -> T1 not met whether or not all runs exist -> PDL not met -> EMSE (Q2)'
        hong = [l for l in thieu if (LOG_DIR / f'{l}.txt').exists()]
        if hong and ra.get('tap'):
            s = (LOG_DIR / f'{hong[0]}.txt').read_text(encoding='utf-8', errors='replace')
            d = doc_kq(s, ra['tap']['S'])
            ra['luot_hong_mo_ta'] = {'luot': hong[0], 'ghi_chu': 'pytest returned a code outside {0,1} -> run failed, NOT counted; numbers from the log are descriptive only', 'co_dong_tong_ket_pytest': bool(re.search('^\\d+ (passed|failed) in ', s, re.M)), 'dem': {k: sum((r['kq'] == k for r in d)) for k in ('passed', 'failed', 'error')}, 'do': sorted((r['test'] for r in d if r['kq'] != 'passed'))}
    else:
        hong = {x for r in man.values() for x in r.get('golden_hong') or []}
        S = [ct for ct in ra['tap']['S'] if ct not in hong]
        kq: dict = {}
        for r in rp.doc(RESULT):
            kq.setdefault(r['luot'], {})[r['test']] = r
        do_ = {l: {t for t in S if kq[l][t]['kq'] in g.TRUOT} for l in lich if not man[l]['tao']}
        x = g.xet('T1', do_)
        hop_le = {l: round(ty_le_cache_0(man[l]['cache']), 3) for l in ('K1', 'K2')}
        if any((v < 0.9 for v in hop_le.values())):
            x['dat'], x['ly_do_khong_hop_le'] = (False, f'K1/K2 below 90 % of prompts with 0 cached: {hop_le}')
        ho = {}
        for l in ('A1', 'A2', 'X1', 'X2', 'P', 'K'):
            for t in sorted(do_[l]):
                if 'got' in kq[l][t]:
                    ho.setdefault(t, {})[l] = any((chuan(kq[l][t]['got']) == chuan(v) for v in bien_the_ho(t)))
        ra.update({'so_test_xet': len(S), 'golden_hong': sorted(hong), **x, 'do': {l: sorted(v) for l, v in do_.items()}, 'ty_le_cache_0_K': hop_le, 'cache_0_tren_tong': {l: [sum((y == 0 for _, y in man[l]['cache'])), len(man[l]['cache'])] for l in lich}, 't_s': {l: man[l]['t_chay_s'] for l in lich}, 'do_am_khop_ban_ho': ho, 'ket_luan': 'PDL met -> Q1 path open' if x['dat'] else 'PDL not met -> EMSE (Q2)'})
    NUMBERS.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in ra.items() if k != 'tap'}, ensure_ascii=False, indent=1))
    return 0
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['do', 'chay', 'phan_tich'])
    ap.add_argument('--bo-gio', action='store_true', help='skip the 07:55 stop check (only when testing with a fake server)')
    a = ap.parse_args()
    if a.lenh != 'phan_tich':
        giu_thuc()
    sys.exit({'do': do, 'phan_tich': phan_tich}[a.lenh]() if a.lenh != 'chay' else chay(a.bo_gio))
