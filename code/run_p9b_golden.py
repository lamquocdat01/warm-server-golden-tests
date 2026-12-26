from __future__ import annotations
import argparse
import difflib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_p9b as b
p9, rp, TP, TOOLS, SEED = (b.p9, b.rp, b.TP, b.TOOLS, b.SEED)
BAN_OLLAMA = '0.30.10'
KQ = p9.KQ
RESULT, GOI, MANIFEST = (KQ / f'P9BG_20261217.{d}.jsonl' for d in ('test', 'goi', 'manifest'))
NUMBERS, LOG_DIR, GOLDEN = (KQ / 'P9BG_numbers.json', KQ / 'P9BG_log', KQ / 'P9BG_golden')
BIN = TOOLS / 'p9b_bin'
GO = TOOLS / 'go1.27.5' / 'go' / 'bin' / 'go.exe'
RSCRIPT = TOOLS / 'R-4.6.2' / 'bin' / 'Rscript.exe'
PY_COUNCIL = TOOLS / 'venv_council' / 'Scripts' / 'python.exe'
HAN_S = 5400
LUOT_T1 = [('G', True, False, None, 'G', True), ('L1', True, False, None, 'G', False), ('L2', True, False, None, 'G', False), ('A1', False, False, None, 'G', False), ('A2', False, False, None, 'G', False), ('X1', False, True, None, 'G', False), ('X2', False, True, None, 'G', False), ('P', False, False, 'cache_prompt', 'G', False), ('K', False, False, 'keep_alive', 'G', False), ('GK', True, False, 'keep_alive', 'GK', True), ('K1', False, False, 'keep_alive', 'GK', False), ('K2', False, True, 'keep_alive', 'GK', False)]
LUOT_T2 = [(l, lai, x, t, None, False) for l, lai, x, t, _, tao in LUOT_T1 if not tao and l != 'K']
TRUOT = {'failed', 'error'}
GOTESTS_CA = [('math_ops_clamp', 'math_ops', 'Clamp'), ('data_processing_filter_positive', 'data_processing', 'FilterPositive'), ('user_service_hash_password', 'user_service', 'HashPassword'), ('string_utils_parse_key_value', 'string_utils', 'ParseKeyValue'), ('string_utils_contains_any', 'string_utils', 'ContainsAny'), ('business_logic_format_currency', 'business_logic', 'FormatCurrency'), ('math_ops_factorial', 'math_ops', 'Factorial')]
GOTESTS11_CA = [('business_logic_calculate_discount', 'business_logic', 'CalculateDiscount'), *GOTESTS_CA[:3], ('calculator_multiply', 'calculator', 'Multiply'), ('calculator_divide', 'calculator', 'Divide'), ('string_utils_reverse', 'string_utils', 'Reverse'), *GOTESTS_CA[3:]]
MALL_FILE = [f'test-llm-{x}.R' for x in ('classify', 'custom', 'extract', 'sentiment', 'summarize', 'translate', 'verify')]
COUNCIL_FILE = 'tests/integration/llm/test_ollama_llm.py'
COUNCIL_TEST = ['test_consumptions', 'test_load', 'test_messages', 'test_num_predict_param', 'test_single_message', 'test_stop_param', 'test_unload']
DU_AN = {'gotests': {'thu_muc': 'gotests', 'commit': '5f33eb0a89799f438566a037e99db04b8ce261be', 'kieu': 'T1', 'temp0': True, 'ca': GOTESTS_CA, 'co_ai': ['-ai-min-cases', '3', '-ai-max-cases', '3'], 'so_chu': {c[0] for c in GOTESTS_CA}}, 'gotests11': {'thu_muc': 'gotests_7c352c8', 'commit': '7c352c8a1790a57e9ac8487c49b8c80fade09097', 'kieu': 'T1', 'temp0': True, 'ca': GOTESTS11_CA, 'co_ai': ['-ai-cases', '3'], 'phu': True, 'so_chu': {c[0] for c in GOTESTS11_CA if not c[0].startswith('calculator_')}}, 'council': {'thu_muc': 'council', 'commit': 'ac1e95e2b2638aefa2ad697a427c79192dd6e342', 'kieu': 'T2', 'temp0': True, 'so_chu': {'test_single_message'}}, 'mall': {'thu_muc': 'mall', 'commit': '0ac866a3095bb4181a205ee7bdac4465660e989d', 'kieu': 'T1', 'temp0': False, 'so_chu': {f'{x} on Ollama works' for x in ('Classify', 'Custom', 'Extract', 'Sentiment', 'Summarize', 'Translate', 'Verify')}}, 'rollama': {'thu_muc': 'rollama', 'commit': '13fb5331052778fbc3ab7f3850a3bf5bd1a84d69', 'kieu': 'T2', 'temp0': False, 'so_chu': {'Test seed', 'Test stream'}}}

class Proxy(b.Proxy):
    tiem: str | None = None

    def _sua(self, than: bytes) -> bytes:
        return tiem_vao(than, Proxy.tiem) if self.path in ('/api/chat', '/api/generate') else than

def tiem_vao(than: bytes, kieu: str | None) -> bytes:
    if not kieu:
        return than
    y = json.loads(than)
    if not (y.get('messages') or y.get('prompt')):
        return than
    if kieu == 'keep_alive':
        y['keep_alive'] = 0
    else:
        y['options'] = {**(y.get('options') or {}), 'cache_prompt': False}
    return json.dumps(y, ensure_ascii=False).encode()

def goc(da: str) -> Path:
    return TP / DU_AN[da]['thu_muc']

def chay_lenh(lenh: list, cwd: Path, env: dict, log: Path) -> tuple[int, str]:
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, 'wb') as f:
        pr = subprocess.Popen([str(x) for x in lenh], cwd=cwd, env={**os.environ, **env}, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **rp._kw())
        try:
            rc = pr.wait(HAN_S)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(pr.pid)], capture_output=True)
            rc = -9
    return (rc, log.read_text(encoding='utf-8', errors='replace'))

def thu_tu_xao(ds: list) -> list:
    ds = list(ds)
    random.Random(SEED).shuffle(ds)
    return ds

def env_go() -> dict:
    return {'GOPATH': str(TOOLS / 'gopath'), 'GOCACHE': str(TOOLS / 'gocache'), 'GOTOOLCHAIN': 'local', 'GOTELEMETRY': 'off', 'GOTESTS_E2E': 'true', 'PATH': f"{GO.parent};{os.environ['PATH']}"}

def build() -> int:
    for da in ('gotests', 'gotests11'):
        for ten, doi in ((f'{da}.exe', ['build', '-o']), (f'{da}_e2e.exe', ['test', '-c', '-tags', 'e2e', '-o'])):
            goi = './gotests' if doi[0] == 'build' else './internal/ai'
            rc, s = chay_lenh([GO, *doi, BIN / ten, goi], goc(da), env_go(), LOG_DIR / f'build_{ten}.txt')
            print(ten, 'rc', rc, s[-400:])
            if rc:
                return rc
    return 0

def golden_gotests(da: str, log: Path) -> int:
    tong = 0
    log.parent.mkdir(parents=True, exist_ok=True)
    for ten, file, ham in DU_AN[da]['ca']:
        with open(log.with_suffix(f'.{ten}.err'), 'wb') as loi:
            pr = subprocess.run([str(BIN / f'{da}.exe'), '-ai', *DU_AN[da]['co_ai'], '-only', f'^{ham}$', f'testdata/{file}.go'], cwd=goc(da), env={**os.environ, **env_go()}, stdout=subprocess.PIPE, stderr=loi, timeout=HAN_S)
        s = re.sub('^Generated \\w+\\r?\\n', '', pr.stdout.decode('utf-8'), flags=re.M)
        tong += pr.returncode != 0
        (goc(da) / 'testdata' / 'goldens' / f'{ten}_ai.go').write_text(s, encoding='utf-8', newline='\n')
    return tong

def doc_gotests(s: str) -> list[dict]:
    ra, ten = ({}, None)
    for m in re.finditer('^=== RUN   TestE2E_OllamaGeneration_ValidatesStructure/(\\S+)\\n(.*?)(?=^=== RUN|^--- |\\Z)', s, re.M | re.S):
        ten, than = m.groups()
        lan = re.findall('ttempt (\\d+)/10', than)
        doan = re.search('Got \\(last attempt\\):\\n(.*?)(?=^    \\S|\\Z)', than, re.M | re.S)
        ra[ten] = {'test': ten, 'lan_thu': max(map(int, lan), default=1), 'kq': 'error', 'ly_do': None, 'got': re.sub('^ {8}', '', doan.group(1), flags=re.M).strip() if doan else None, 'loi': None if doan else than[-400:]}
    for kq, ten, t in re.findall('^ +--- (PASS|FAIL|SKIP): TestE2E_OllamaGeneration_ValidatesStructure/(\\S+) \\(([\\d.]+)s\\)', s, re.M):
        r = ra.setdefault(ten, {'test': ten, 'lan_thu': None, 'got': None, 'loi': None})
        r.update(kq={'PASS': 'passed', 'FAIL': 'failed', 'SKIP': 'skipped'}[kq], t_s=float(t))
        if r['kq'] == 'passed':
            r['loi'] = None
    return list(ra.values())

def chay_gotests(da: str, luot: str, xao: bool, log: Path) -> tuple[int, list[dict]]:
    exe, cwd = (BIN / f'{da}_e2e.exe', goc(da) / 'internal' / 'ai')
    co = ['-test.v', '-test.count=1', '-test.timeout=85m']
    if not xao:
        rc, s = chay_lenh([exe, *co, '-test.run', '^TestE2E_'], cwd, env_go(), log)
        return (rc, doc_gotests(s))
    ra, rc = ([], 0)
    for ten, _, _ in thu_tu_xao(DU_AN[da]['ca']):
        r, s = chay_lenh([exe, *co, '-test.run', f'^TestE2E_OllamaGeneration_ValidatesStructure$/^{ten}$'], cwd, env_go(), log.with_suffix(f'.{ten}.txt'))
        rc, ra = (rc or r, ra + doc_gotests(s))
    return (rc, ra)

def chay_r(da: str, luot: str, xao: bool, log: Path, chap_nhan: bool=False) -> tuple[int, list[dict]]:
    file = MALL_FILE if da == 'mall' else ['test-chat.R']
    pkg = goc(da) / 'r' if da == 'mall' else goc(da)
    ra = log.with_suffix('.json')
    ra.unlink(missing_ok=True)
    rc, _ = chay_lenh([RSCRIPT, '--vanilla', Path(__file__).with_name('p9b_driver.R'), pkg.as_posix(), da, ','.join(thu_tu_xao(file) if xao else file), ra.as_posix(), SEED if xao else 0, int(chap_nhan)], pkg, {'P9B_R_LIB': str(TOOLS / 'R-lib'), 'NOT_CRAN': 'true', 'CI': ''}, log)
    kq = json.loads(ra.read_text(encoding='utf-8')) if ra.exists() else []
    return (rc, [{'test': r['test'], 'file': r['file'], 't_s': r['t_s'], 'n_so': r['n'], 'n_truot': r['n_truot'], 'ly_do': r['ly_do'] or None, 'kq': 'error' if r['n_loi'] else 'failed' if r['n_truot'] else 'skipped' if r['n_bo'] else 'passed'} for r in kq])

def chay_council(luot: str, xao: bool, log: Path) -> tuple[int, list[dict]]:
    xml = log.with_suffix('.xml')
    xml.unlink(missing_ok=True)
    ten = thu_tu_xao(COUNCIL_TEST) if xao else COUNCIL_TEST
    rc, _ = chay_lenh([PY_COUNCIL, '-m', 'pytest', '-p', 'no:cacheprovider', '-o', 'log_cli=false', f'--junitxml={xml}', *(f'{COUNCIL_FILE}::TestOllamaLLM::{t}' for t in ten)], goc('council'), {'PYTHONDONTWRITEBYTECODE': '1'}, log)
    ra = []
    for tc in ET.parse(xml).getroot().iter('testcase') if xml.exists() else []:
        loi = next((x for x in tc if x.tag in ('failure', 'error', 'skipped')), None)
        ra.append({'test': tc.get('name'), 't_s': float(tc.get('time', '0')), 'ly_do': None if loi is None else (loi.get('message') or '')[:3000], 'kq': 'passed' if loi is None else {'failure': 'failed', 'error': 'error', 'skipped': 'skipped'}[loi.tag]})
    return (rc, ra)

def file_golden(da: str) -> list[Path]:
    if da == 'mall':
        return [goc(da) / 'r/tests/testthat/_snaps' / f.replace('test-', '').replace('.R', '.md') for f in MALL_FILE]
    return [goc(da) / 'testdata' / 'goldens' / f'{c[0]}_ai.go' for c in DU_AN[da].get('ca', [])]

def cat_golden(da: str, bo: str) -> None:
    (GOLDEN / da / bo).mkdir(parents=True, exist_ok=True)
    for f in file_golden(da):
        shutil.copyfile(f, GOLDEN / da / bo / f.name)

def dat_golden(da: str, bo: str) -> None:
    for f in file_golden(da):
        shutil.copyfile(GOLDEN / da / bo / f.name, f)

def golden_hong(da: str, bo: str) -> list[str]:
    if not da.startswith('gotests'):
        return []
    return sorted((c[0] for c in DU_AN[da]['ca'] if (s := (GOLDEN / da / bo / f'{c[0]}_ai.go').read_text(encoding='utf-8')) and (not s.startswith('package ') or 'TODO: Add test cases' in s or 'name:' not in s) or not s))

def cache_tu_log(ten_log: str, tu: int) -> list[list[int]]:
    s = p9.log_path(ten_log).read_bytes()[tu:].decode('utf-8', 'replace')
    return [[int(x), int(y)] for x, y in re.findall('new prompt,[^\\n]*task\\.n_tokens = (\\d+)\\s*\\n(?:(?!new prompt)[^\\n]*\\n)*?[^\\n]*cached n_tokens = (\\d+)', s)]

def mot_luot(da: str, luot: str, xao: bool, tao: bool, log: Path) -> tuple[int, list[dict]]:
    if da.startswith('gotests'):
        return (golden_gotests(da, log), []) if tao else chay_gotests(da, luot, xao, log)
    return chay_council(luot, xao, log) if da == 'council' else chay_r(da, luot, xao, log, tao)

def kiem_dau_vao(da: str) -> None:
    head = subprocess.run(['git', '-C', str(goc(da)), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if head != DU_AN[da]['commit']:
        raise SystemExit(f'{da}: commit {head} differs from the plan')
    if any((r['du_an'] == da for r in rp.doc(MANIFEST))):
        raise SystemExit(f'{da}: runs already in the manifest - a warm state cannot be continued, not running on top')
    if rp._cong_ban(b.PROXY_PORT):
        raise SystemExit(f'port {b.PROXY_PORT} is in use')

def chay(da: str) -> int:
    c = DU_AN[da]
    kiem_dau_vao(da)
    b.GOI_B = GOI
    ten_log = f'BG_{da}'
    env = {'OLLAMA_MODELS': str(TOOLS / 'ollama_models_tp')}
    cat_golden(da, 'goc')
    sv = ThreadingHTTPServer(('127.0.0.1', b.PROXY_PORT), Proxy)
    sv.daemon_threads, sv.handle_error = (True, lambda *_: None)
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    try:
        for luot, lai, xao, tiem, bo, tao in LUOT_T1 if c['kieu'] == 'T1' else LUOT_T2:
            if rp.ram_c() < rp.RAM_MIN_GB:
                print('free memory below the limit -> stop')
                return 4
            if lai:
                meta = p9.bat(p9.BAN_DIR / BAN_OLLAMA / 'ollama.exe', ten_log, env)
                if meta['version'] != BAN_OLLAMA and (not meta.get('gia')):
                    raise RuntimeError(f"server reports {meta['version']}")
            if bo and (not tao):
                dat_golden(da, bo)
            b.Proxy.luot, Proxy.tiem = ((da, luot, 1), tiem)
            tu, ts, t0 = (p9.log_path(ten_log).stat().st_size, datetime.now().isoformat(timespec='seconds'), time.time())
            rc, kq = mot_luot(da, luot, xao, tao, LOG_DIR / f'{da}_{luot}.txt')
            if tao:
                cat_golden(da, bo)
                if (hong := golden_hong(da, bo)):
                    rp.in_(f'unusable golden: {hong}')
                if len(hong) == len(c.get('ca', [0])):
                    raise RuntimeError('all golden files unusable -> harness fault')
            for r in kq:
                rp.ghi(RESULT, {'du_an': da, 'luot': luot, **r})
            dem = {k: sum((r['kq'] == k for r in kq)) for k in ('passed', 'failed', 'error', 'skipped')}
            thieu = [] if tao else sorted(c['so_chu'] - {r['test'] for r in kq})
            gpu = p9.kiem_cpu(ten_log, meta['log_tu_byte'])['dau_gpu']
            rp.ghi(MANIFEST, {'du_an': da, 'luot': luot, 'commit': c['commit'], 'ollama': meta['version'], 'bat_lai': lai, 'xao': xao, 'tiem': tiem, 'golden': bo, 'tao': tao, 'golden_hong': golden_hong(da, bo) if tao else None, 'ts': ts, 'rc': rc, 't_chay_s': round(time.time() - t0, 1), 'dem': dem, 'thieu': thieu, 'cache': cache_tu_log(ten_log, tu), 'dau_gpu': gpu})
            rp.in_(f'{da} {luot}: rc={rc} {time.time() - t0:.0f} s {dem}')
            if gpu or thieu:
                print(f'GPU MARKS or missing tests {thieu} -> STOP')
                return 6
    finally:
        sv.shutdown()
        sv.server_close()
        rp.dung_cua_minh()
        dat_golden(da, 'goc')
    return 0

def xet(kieu: str, do: dict[str, set[str]]) -> dict:
    cap = {'cold': do['L1'] & do['L2'], 'warm original': do['A1'] & do['A2'], 'warm shuffled': do['X1'] & do['X2']}
    am = cap['warm original'] | cap['warm shuffled']
    tat = not do['K1'] | do['K2']
    if kieu == 'T1':
        dat = not do['L1'] | do['L2'] and bool(am) and tat
    else:
        dat = bool(am | cap['cold']) and tat
    return {'dat': dat, 'lap_lai': {k: sorted(v) for k, v in cap.items()}, 'tat_cache_het_do': tat, 'dat_theo_vi_du_nguyen_van': not do['L1'] | do['L2'] and bool(am) and (not do['K' if kieu == 'T1' else 'K1'])}

def muc_go(xep: dict[str, dict]) -> str:
    dat = [x for x in xep.values() if x['dat']]
    manh = [x for x in dat if x['temp0']]
    if len(manh) >= 2 and any((x['kieu'] == 'T1' for x in manh)):
        return 'GO at Q1 level'
    return 'weak GO' if dat else 'not met'

def phan_tich() -> int:
    ra, xep = ({}, {})
    for da, c in DU_AN.items():
        man = {r['luot']: r for r in rp.doc(MANIFEST) if r['du_an'] == da}
        lich = [x[0] for x in (LUOT_T1 if c['kieu'] == 'T1' else LUOT_T2)]
        if set(lich) - man.keys():
            ra[da] = {'thieu_luot': sorted(set(lich) - man.keys())}
            continue
        hong = {x for r in man.values() for x in r['golden_hong'] or []}
        kq: dict = {}
        for r in rp.doc(RESULT):
            if r['du_an'] == da:
                kq.setdefault(r['luot'], {})[r['test']] = r
        xet_test = c['so_chu'] - hong
        do = {l: {t for t in xet_test if kq[l][t]['kq'] in TRUOT} for l in lich if not man[l]['tao']}
        goi: dict = {}
        for r in rp.doc(GOI):
            if r['du_an'] == da and r['model']:
                goi.setdefault(r['luot'], []).append(r)
        x = xet(c['kieu'], do)
        ra[da] = {'kieu': c['kieu'], 'temp0': c['temp0'], 'so_test_xet': len(xet_test), 'golden_hong': sorted(hong), **x, 'do': {l: sorted(v) for l, v in do.items()}, 'do_khac': {l: sorted((t for t, r in kq[l].items() if t not in c['so_chu'] and r['kq'] in TRUOT)) for l in do}, 'phai_thu_lai': {l: sorted((t for t in xet_test if (kq[l][t].get('lan_thu') or 1) > 1)) for l in do}, 'n_goi': {l: len(v) for l, v in goi.items()}, 't_s': {l: man[l]['t_chay_s'] for l in lich}, 'cache_0_tren_tong': {l: [sum((y == 0 for _, y in man[l]['cache'])), len(man[l]['cache'])] for l in lich}}
        if not c.get('phu'):
            xep[da] = {'dat': x['dat'], 'temp0': c['temp0'], 'kieu': c['kieu']}
    ra['ket_luan'] = muc_go(xep) if len(xep) == sum((not c.get('phu') for c in DU_AN.values())) else 'not enough runs'
    NUMBERS.write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(ra, ensure_ascii=False, indent=1))
    return 0

def diff(a: str, c: str) -> str:
    return '\n'.join(difflib.unified_diff(a.splitlines(), c.splitlines(), 'golden', 'attempt', lineterm='', n=1))
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['build', 'chay', 'phan_tich'])
    ap.add_argument('--du-an', nargs='*', choices=list(DU_AN), default=list(DU_AN))
    a = ap.parse_args()
    if a.lenh != 'chay':
        sys.exit({'build': build, 'phan_tich': phan_tich}[a.lenh]())
    for d in a.du_an:
        if (rc := chay(d)):
            sys.exit(rc)
