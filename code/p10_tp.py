from __future__ import annotations
import json
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
import run_p10 as r10
import run_p9b_golden as g
import run_p9c_pdl as pdl
b = g.b
KQ = r10.KQ
RESULT_TP, GOI_TP, MAN_TP = (KQ / 'P10_TP_TEST.jsonl', KQ / 'P10_TP_GOI.jsonl', KQ / 'P10_TP_LUOT.jsonl')
GOLDEN_TP = KQ / 'P10_TP_golden'
LOG_TP = r10.LOG_DIR / 'tp'
SEED = 20261219
RC_TAT_MAY = 3221226505
LICH_T1 = [('G', True, 0, None, 'G', True), *((f'L{k}', True, 0, None, 'G', False) for k in (1, 2, 3)), *((f'A{k}', False, 0, None, 'G', False) for k in (1, 2, 3)), *((f'X{k}', False, k, None, 'G', False) for k in (1, 2, 3)), *((f'P{k}', False, 0, 'cache_prompt', 'G', False) for k in (1, 2, 3)), ('GK', True, 0, 'keep_alive', 'GK', True), ('K1', False, 0, 'keep_alive', 'GK', False), ('K2', False, 0, 'keep_alive', 'GK', False), ('K3', False, 1, 'keep_alive', 'GK', False)]
LICH_T2 = [*((f'L{k}', True, 0, None, None, False) for k in (1, 2, 3)), *((f'A{k}', False, 0, None, None, False) for k in (1, 2, 3)), *((f'X{k}', False, k, None, None, False) for k in (1, 2, 3)), *((f'P{k}', False, 0, 'cache_prompt', None, False) for k in (1, 2, 3)), ('K1', True, 0, 'keep_alive', None, False), ('K2', False, 0, 'keep_alive', None, False), ('K3', False, 1, 'keep_alive', None, False)]
LICH_PDL_S = [('GS', True, 0, None, 'GS', True), *((f'LS{k}', True, 0, None, 'GS', False) for k in (1, 2, 3)), *((f'AS{k}', False, 0, None, 'GS', False) for k in (1, 2, 3))]

def lich_cua(da: str) -> list[tuple]:
    if da == 'pdl_s':
        return LICH_PDL_S
    if da == 'pdl_c':
        return LICH_T1
    return LICH_T1 if g.DU_AN[da]['kieu'] == 'T1' else LICH_T2

class ProxyP10(pdl.Proxy):
    tuan_tu = False
    _cv = threading.Condition()
    _ve_ke = 0
    _ve_dang = 0

    def _lam(self) -> None:
        if not ProxyP10.tuan_tu or self.command != 'POST':
            return super()._lam()
        with ProxyP10._cv:
            ve = ProxyP10._ve_ke
            ProxyP10._ve_ke += 1
            while ProxyP10._ve_dang != ve:
                ProxyP10._cv.wait()
        try:
            super()._lam()
        finally:
            with ProxyP10._cv:
                ProxyP10._ve_dang += 1
                ProxyP10._cv.notify_all()
    do_GET = do_POST = do_DELETE = do_HEAD = _lam

def hop_le_pdl(rc: int, s: str) -> tuple[bool, str | None]:
    if rc in (0, 1):
        return (True, None)
    if rc == RC_TAT_MAY and re.search('^\\d+ (passed|failed)\\b.* in [\\d.]+s', s, re.M) and ('_enter_buffered_busy' in s):
        return (True, 'sap_luc_tat_sau_tong_ket')
    return (False, None)

def cache_tu_log(lf: Path, tu: int) -> list[list[int]]:
    s = lf.read_bytes()[tu:].decode('utf-8', 'replace') if lf.exists() else ''
    return [[int(x), int(y)] for x, y in re.findall('new prompt,[^\\n]*task\\.n_tokens = (\\d+)\\s*\\n(?:(?!new prompt)[^\\n]*\\n)*?[^\\n]*cached n_tokens = (\\d+)', s)]

def _seed(k: int) -> None:
    if k:
        g.SEED = SEED + 10 + k

def _bat_proxy() -> ThreadingHTTPServer:
    if r10.cong_ban(b.PROXY_PORT):
        raise RuntimeError(f'port {b.PROXY_PORT} is in use')
    b.GOI_B = GOI_TP
    sv = ThreadingHTTPServer(('127.0.0.1', b.PROXY_PORT), ProxyP10)
    sv.daemon_threads, sv.handle_error = (True, lambda *_: None)
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    return sv

def _bat_server(ten_log: str) -> dict:
    loi = None
    for lan in range(1 + r10.THU_LAI_BAT):
        try:
            return {**r10._bat_e1(r10.BAN_CHINH, r10.KHO_TP, {}, ten_log), 'lan_bat': lan + 1}
        except Exception as e:
            loi = e
            r10.in_(f'start Ollama (RQ3) attempt {lan + 1} failed: {e}')
    raise RuntimeError(f'start failed {1 + r10.THU_LAI_BAT} times: {loi}')

def _kiem_commit(da: str) -> None:
    if da.startswith('pdl'):
        pdl.kiem_commit()
        return
    head = subprocess.run(['git', '-C', str(g.goc(da)), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if head != g.DU_AN[da]['commit']:
        raise RuntimeError(f'{da}: commit {head} differs from the plan')

def _mot_luot(da: str, luot: str, k: int, tao: bool, bo: str | None, S: list[str], hong: dict, log: Path) -> tuple[bool, list[dict], dict]:
    _seed(k)
    xao = k > 0
    if da.startswith('pdl'):
        xet = [ct for ct in S if ct not in hong.get(bo, [])]
        if tao:
            pdl.xoa_kq(xet)
        else:
            pdl.dat_golden(xet, bo)
        thu_tu = g.thu_tu_xao(xet) if xao else list(xet)
        rc, s = pdl.chay_pytest(thu_tu, tao, luot, pdl.HAN_LUOT_S)
        ok, ghi_chu = hop_le_pdl(rc, s)
        kq = pdl.doc_kq(s, thu_tu) if ok else []
        if ok and tao:
            hong[bo] = pdl.cat_golden(xet, bo)
        return (ok, kq, {'rc': rc, 'rc_ghi_chu': ghi_chu, 'thu_tu': thu_tu, 'v1': sum((x[0] == luot for x in pdl.Proxy.v1))})
    c = g.DU_AN[da]
    if bo and (not tao):
        g.dat_golden(da, bo)
    rc, kq = g.mot_luot(da, luot, xao, tao, log)
    if tao:
        g.cat_golden(da, bo)
        hong[bo] = g.golden_hong(da, bo)
        if len(hong[bo]) == len(c.get('ca', [0])):
            return (False, kq, {'rc': rc, 'loi': 'all golden files unusable'})
    thieu = [] if tao else sorted(c['so_chu'] - {r['test'] for r in kq})
    return (not thieu, kq, {'rc': rc, 'thieu': thieu})

def chay(da: str, lan: int, han: datetime | None) -> tuple[str, str]:
    _kiem_commit(da)
    lich = lich_cua(da)
    ten_du_an = 'pdl' if da.startswith('pdl') else da
    g.GOLDEN = GOLDEN_TP / da / f'lan{lan}'
    pdl.GOLDEN = g.GOLDEN
    pdl.LOG_DIR = LOG_TP / da / f'lan{lan}'
    log_dir = pdl.LOG_DIR
    S = json.loads(pdl.TAP.read_text(encoding='utf-8'))['S'] if da.startswith('pdl') else []
    ten_log = f'tp_{da}'
    ProxyP10.tuan_tu = da == 'pdl_s'
    if not da.startswith('pdl'):
        g.cat_golden(da, 'goc')
    sv = _bat_proxy()
    hong: dict[str, list[str]] = {}
    meta: dict = {}
    dai_nhat = 0.0
    try:
        for luot, lai, k, tiem, bo, tao in lich:
            if han and datetime.now() + timedelta(seconds=max(dai_nhat, 60)) > han:
                return ('het_gio', f'before {luot}')
            if r10.ram_gb() < r10.RAM_MIN_GB:
                return ('ram', f'before {luot}')
            if lai or not meta:
                try:
                    meta = _bat_server(ten_log)
                except Exception as e:
                    return ('loi_bat', f'{luot}: {e}')
            b.Proxy.luot, g.Proxy.tiem = ((ten_du_an, luot, lan), tiem)
            lf = Path(meta['log'])
            tu, ts, t0 = (lf.stat().st_size, datetime.now().isoformat(timespec='seconds'), time.time())
            ok, kq, them = _mot_luot(da, luot, k, tao, bo, S, hong, log_dir / f'{luot}.txt')
            t = round(time.time() - t0, 1)
            dai_nhat = max(dai_nhat, t)
            for r in kq:
                r10.ghi(RESULT_TP, {'du_an': da, 'lan': lan, 'luot': luot, **r})
            dem = {x: sum((r['kq'] == x for r in kq)) for x in ('passed', 'failed', 'error', 'skipped')}
            gpu = r10.dau_gpu(meta) + [f'size_vram {v}' for v in r10.vram_e1() if v]
            r10.ghi(MAN_TP, {'du_an': da, 'lan': lan, 'luot': luot, 'ollama': meta.get('ban'), 'bat_lai': lai, 'xao_k': k, 'tiem': tiem, 'tuan_tu': ProxyP10.tuan_tu, 'golden': bo, 'tao': tao, 'golden_hong': hong.get(bo) if tao else None, 'ts': ts, 't_chay_s': t, 'dem': dem, 'cache': cache_tu_log(lf, tu), 'dau_gpu': gpu, 'trang_thai': 'ok' if ok and (not gpu) else 'hong', **them})
            r10.in_(f"{da} attempt {lan} {luot}: {t:.0f} s {dem} {them.get('rc')}")
            if gpu:
                return ('gpu', f'{luot}: {gpu}')
            if not ok:
                return ('hong', f'{luot}: {them}')
        return ('ok', '')
    finally:
        sv.shutdown()
        sv.server_close()
        ProxyP10.tuan_tu = False
        r10.dung_cua_minh()
        if da.startswith('pdl'):
            pdl.tra_ve_ban_ho()
        else:
            g.dat_golden(da, 'goc')
        g.SEED = 20261217

def smoke_tp(da: str) -> dict:
    _kiem_commit(da)
    pdl.LOG_DIR = LOG_TP / 'smoke' / da
    S = json.loads(pdl.TAP.read_text(encoding='utf-8'))['S'] if da.startswith('pdl') else []
    sv = _bat_proxy()
    try:
        meta = _bat_server(f'tp_smoke_{da}')
        b.Proxy.luot, g.Proxy.tiem = (('smoke_' + da, 'S0', 0), None)
        t0 = time.time()
        if da.startswith('pdl'):
            rc, s = pdl.chay_pytest(S, False, 'S0', pdl.HAN_LUOT_S)
            ok, ghi_chu = hop_le_pdl(rc, s)
            kq = pdl.doc_kq(s, S) if ok else []
        else:
            rc, kq = g.mot_luot(da, 'S0', False, False, pdl.LOG_DIR / 'S0.txt')
            ok, ghi_chu = (bool(kq), None)
        return {'du_an': da, 'ok': ok, 'rc': rc, 'rc_ghi_chu': ghi_chu, 't_s': round(time.time() - t0, 1), 'dem': {x: sum((r['kq'] == x for r in kq)) for x in ('passed', 'failed', 'error', 'skipped')}, 'dau_gpu': r10.dau_gpu(meta)}
    finally:
        sv.shutdown()
        sv.server_close()
        r10.dung_cua_minh()
        if da.startswith('pdl'):
            pdl.tra_ve_ban_ho()
