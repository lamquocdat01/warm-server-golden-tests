from __future__ import annotations
import argparse
import hashlib
import http.client
import json
import os
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_p9 as p9
rp = p9.rp
REPO = Path(__file__).resolve().parents[3]
TP = Path(os.environ.get('MD_TP', 'C:\\projects\\microduck_third_party'))
TOOLS = Path(os.environ.get('MD_TOOLS', 'C:\\llm-tools'))
JDK = TOOLS / 'jdk' / 'jdk-21.0.13.1+2'
BAN_OLLAMA = '0.40.23'
PROXY_PORT = 11434
SEED = 20261217
RESULT_B, GOI_B, MANIFEST_B = (p9.KQ / f'P9_B_20261217.{d}.jsonl' for d in ('test', 'goi', 'manifest'))
LUOT_B = [('L1', True, False), ('L2', True, False), ('A1', False, False), ('A2', False, False), ('X1', False, True), ('X2', False, True), ('XL', True, True)]
DU_AN = {'spring-ai': {'module': 'models/spring-ai-ollama', 'env': {'OLLAMA_WITH_REUSE': 'true'}, 'it': 'OllamaChatModelIT,!OllamaChatModelIT#autoPullModelTest,OllamaChatModelFunctionCallingIT,OllamaChatModelMetadataIT,OllamaChatModelObservationIT,OllamaToolCallConfirmationIT', 'co': ['-Ddisable.checks=true']}, 'langchain4j': {'module': 'langchain4j-ollama', 'env': {'OLLAMA_BASE_URL': f'http://localhost:{PROXY_PORT}'}, 'it': ','.join(('dev/langchain4j/model/ollama/' + x for x in ('OllamaChatModelIT', 'OllamaLanguageModelIT', 'OllamaStreamingChatModelIT', 'OllamaStreamingLanguageModelIT', 'OllamaChatModelThinkingIT', 'OllamaStreamingChatModelThinkingIT', 'OllamaClientThinkingIT'))), 'co': ['-Dspotless.check.skip=true', '-Dspotless.apply.skip=true']}}
BO_HEADER = {'connection', 'keep-alive', 'transfer-encoding', 'upgrade', 'http2-settings', 'host', 'content-length', 'te'}

class Proxy(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    luot = ('', '', 1)
    stt = 0
    khoa = threading.Lock()

    def log_message(self, *a) -> None:
        pass

    def _lam(self) -> None:
        n = int(self.headers.get('Content-Length') or 0)
        than = self.rfile.read(n) if n else self._doc_chunk() if 'chunked' in (self.headers.get('Transfer-Encoding') or '') else b''
        than = self._sua(than)
        with Proxy.khoa:
            Proxy.stt += 1
            stt = Proxy.stt
        t0, ra, ma, dut = (time.time(), [], None, False)
        up = http.client.HTTPConnection('127.0.0.1', p9.PORT, timeout=1800)
        h = {k: v for k, v in self.headers.items() if k.lower() not in BO_HEADER}
        xong = threading.Event()
        try:
            up.request(self.command, self.path, body=than or None, headers=h)
            threading.Thread(target=self._canh, args=(up.sock, xong), daemon=True).start()
            r = up.getresponse()
            ma = r.status
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in BO_HEADER | {'date', 'server'}:
                    self.send_header(k, v)
            self.send_header('Transfer-Encoding', 'chunked')
            self.end_headers()
            while True:
                b = r.read1(65536)
                if not b:
                    break
                ra.append(b)
                self.wfile.write(b'%x\r\n%s\r\n' % (len(b), b))
                self.wfile.flush()
            self.wfile.write(b'0\r\n\r\n')
        except (OSError, http.client.HTTPException, ValueError):
            dut = True
            self.close_connection = True
        finally:
            xong.set()
            up.close()
        if self.path in ('/api/chat', '/api/generate'):
            rp.ghi(GOI_B, {'du_an': Proxy.luot[0], 'luot': Proxy.luot[1], 'lan': Proxy.luot[2], 'stt': stt, 'path': self.path, 'http': ma, 'dut': dut, 't_s': round(time.time() - t0, 2), **tom_tat(than, b''.join(ra))})

    def _sua(self, than: bytes) -> bytes:
        return than
    do_GET = do_POST = do_DELETE = do_HEAD = _lam

    def _doc_chunk(self) -> bytes:
        ra = b''
        while (n := int(self.rfile.readline().split(b';')[0].strip() or b'0', 16)):
            ra += self.rfile.read(n)
            self.rfile.readline()
        self.rfile.readline()
        return ra

    def _canh(self, sock, xong: threading.Event) -> None:
        while not xong.wait(0.2):
            try:
                if select.select([self.connection], [], [], 0)[0] and (not self.connection.recv(1, socket.MSG_PEEK)):
                    sock.shutdown(socket.SHUT_RDWR)
                    return
            except OSError:
                return

def tom_tat(yeu_cau: bytes, tra: bytes) -> dict:
    try:
        y = json.loads(yeu_cau)
    except ValueError:
        y = {}
    chu, nghi, cong_cu, cuoi = ([], [], [], {})
    for d in tra.decode('utf-8', 'replace').splitlines():
        try:
            j = json.loads(d)
        except ValueError:
            continue
        m = j.get('message') or {}
        chu.append(m.get('content') or j.get('response') or '')
        nghi.append(m.get('thinking') or j.get('thinking') or '')
        for c in m.get('tool_calls') or []:
            cong_cu.append(json.dumps((c.get('function') or {}).get('arguments'), sort_keys=True, ensure_ascii=False))
        cuoi = j
    o = y.get('options') or {}
    return {'body_sha': hashlib.sha256(json.dumps(y, sort_keys=True).encode()).hexdigest()[:16], 'model': y.get('model'), 'temperature': o.get('temperature'), 'seed': o.get('seed'), 'num_predict': o.get('num_predict'), 'stream': y.get('stream'), 'text': ''.join(chu), 'thinking_sha': hashlib.sha256(''.join(nghi).encode()).hexdigest()[:16], 'tool_args': cong_cu, 'done': cuoi.get('done'), 'done_reason': cuoi.get('done_reason'), 'prompt_eval_count': cuoi.get('prompt_eval_count'), 'prompt_eval_duration': cuoi.get('prompt_eval_duration'), 'eval_count': cuoi.get('eval_count')}

def mvn(da: str, doi_so: list[str], log: Path, them: dict | None=None, han_s: int=5400) -> int:
    env = {**os.environ, 'JAVA_HOME': str(JDK), 'PATH': f"{JDK / 'bin'};{os.environ['PATH']}", 'MAVEN_USER_HOME': str(TOOLS / 'm2'), **(them or {})}
    lenh = ['cmd', '/c', str(TP / da / 'mvnw.cmd'), '-B', '-ntp', f"-Dmaven.repo.local={TOOLS / 'm2' / 'repository'}", *doi_so]
    with open(log, 'a', encoding='utf-8') as f:
        pr = subprocess.Popen(lenh, cwd=TP / da, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **rp._kw())
        try:
            return pr.wait(han_s)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(pr.pid)], capture_output=True)
            return -9

def build(da: str) -> int:
    c = DU_AN[da]
    rc = mvn(da, ['-pl', c['module'], '-am', 'install', '-DskipTests', '-DskipITs', '-Dmaven.javadoc.skip=true', *c['co']], p9.KQ / f'P9_B_build_{da}.log')
    print(f'build {da}: rc={rc}')
    return rc

def doc_bao_cao(da: str) -> list[dict]:
    ra = []
    for f in sorted((TP / da / DU_AN[da]['module'] / 'target' / 'failsafe-reports').glob('TEST-*.xml')):
        for tc in ET.parse(f).getroot().iter('testcase'):
            loi = next((x for x in tc if x.tag in ('failure', 'error', 'skipped')), None)
            ra.append({'lop': tc.get('classname', '').rsplit('.', 1)[-1], 'test': tc.get('name'), 't_s': float(tc.get('time', '0').replace(',', '')), 'kq': 'passed' if loi is None else {'failure': 'failed', 'error': 'error', 'skipped': 'skipped'}[loi.tag], 'ly_do': None if loi is None else ((loi.get('message') or '') or (loi.text or ''))[:400]})
    return ra

def lop_chon(da: str) -> set[str]:
    return {x.rsplit('/', 1)[-1] for x in DU_AN[da]['it'].split(',') if not x.startswith('!')}

def chay(da: str, lan: int=1) -> int:
    c = DU_AN[da]
    exe = p9.BAN_DIR / BAN_OLLAMA / 'ollama.exe'
    os.environ['OLLAMA_MODELS'] = str(TOOLS / 'ollama_models_tp')
    commit = subprocess.run(['git', '-C', str(TP / da), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    xong = {r['luot'] for r in rp.doc(MANIFEST_B) if (r['du_an'], r.get('lan', 1)) == (da, lan)}
    if xong:
        raise SystemExit(f'{da} attempt {lan}: runs exist already {sorted(xong)} - a warm state cannot be continued, not running on top')
    if rp._cong_ban(PROXY_PORT):
        raise SystemExit(f'port {PROXY_PORT} is in use')
    sv = ThreadingHTTPServer(('127.0.0.1', PROXY_PORT), Proxy)
    sv.daemon_threads = True
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    try:
        for luot, lai, xao in LUOT_B:
            if rp.ram_c() < rp.RAM_MIN_GB:
                print('free memory below the limit -> stop')
                return 4
            if lai:
                meta = p9.bat(exe, f'B_{da}', {'OLLAMA_MODELS': os.environ['OLLAMA_MODELS']})
            Proxy.luot = (da, luot, lan)
            shutil.rmtree(TP / da / c['module'] / 'target' / 'failsafe-reports', ignore_errors=True)
            thu_tu = ['-Dfailsafe.runOrder=alphabetical']
            if xao:
                thu_tu += ['-Djunit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer$Random', f'-Djunit.jupiter.execution.order.random.seed={SEED}']
            ts, t0 = (datetime.now().isoformat(timespec='seconds'), time.time())
            rc = mvn(da, ['-o', '-pl', c['module'], 'failsafe:integration-test', f"-Dit.test={c['it']}", '-DskipITs=false', '-Dfailsafe.failIfNoSpecifiedTests=false', *c['co'], *thu_tu], p9.KQ / f'P9_B_mvn_{da}.log', c['env'])
            kq = doc_bao_cao(da)
            for r in kq:
                rp.ghi(RESULT_B, {'du_an': da, 'lan': lan, 'luot': luot, **r})
            dem = {k: sum((r['kq'] == k for r in kq)) for k in ('passed', 'failed', 'error', 'skipped')}
            gpu = p9.kiem_cpu(f'B_{da}', meta['log_tu_byte'])['dau_gpu']
            thieu = sorted(lop_chon(da) - {r['lop'] for r in kq})
            rp.ghi(MANIFEST_B, {'du_an': da, 'lan': lan, 'lop_thieu': thieu, 'commit': commit, 'luot': luot, 'bat_lai': lai, 'xao': xao, 'ts': ts, 'rc_mvn': rc, 't_chay_s': round(time.time() - t0, 1), 'ollama': meta['version'], 'dem': dem, 'dau_gpu': gpu})
            rp.in_(f'{da} {luot}: rc={rc} {time.time() - t0:.0f} s {dem}')
            if gpu or thieu:
                print(f'GPU MARKS or missing classes {thieu} -> STOP')
                return 6
    finally:
        sv.shutdown()
        rp.dung_cua_minh()
    return 0

def xep_test(v: dict[str, str]) -> str:
    if v.get('L1') != v.get('L2'):
        return 'unstable from the start'
    if any((v.get(a) == v.get(b) and v.get(a) not in (None, v['L1']) for a, b in (('A1', 'A2'), ('X1', 'X2')))):
        return 'changed by server state'
    if any((v.get(x) not in (None, v['L1']) for x in ('A1', 'A2', 'X1', 'X2', 'XL'))):
        return 'changed but not repeatable'
    return 'unchanged'

def phan_tich() -> int:
    ra = {}
    for da, lan in sorted({(r['du_an'], r.get('lan', 1)) for r in rp.doc(MANIFEST_B)}):
        t: dict = {}
        for r in rp.doc(RESULT_B):
            if (r['du_an'], r.get('lan', 1)) == (da, lan):
                t.setdefault(f"{r['lop']}.{r['test']}", {})[r['luot']] = r['kq']
        nhan = {k: xep_test(v) for k, v in t.items()}
        g: dict = {}
        for r in rp.doc(GOI_B):
            if (r['du_an'], r.get('lan', 1)) == (da, lan) and r['temperature'] == 0 and (r['http'] == 200) and r['done'] and (not r['dut']):
                g.setdefault(r['luot'], {}).setdefault(r['body_sha'], []).append((r['text'], tuple(r['tool_args']), r['thinking_sha']))
        chu = {k: {l: g[l][k][0] for l in g if k in g[l]} for k in g.get('L1', {}).keys() & g.get('L2', {}).keys()}
        nc = {k: xep_test({l: str(x) for l, x in v.items()}) for k, v in chu.items()}
        dem = lambda d: {x: sum((v == x for v in d.values())) for x in sorted(set(d.values()))}
        ra[f'{da}#{lan}'] = {'so_test': len(t), 'xep_loai_test': dem(nhan), 'test_khong_phai_khong_doi': {k: [nhan[k], t[k]] for k in t if nhan[k] != 'unchanged'}, 'truot_o_moi_luot': sorted((k for k, v in t.items() if set(v.values()) <= {'failed', 'error'})), 'request_temp0_khop': len(nc), 'xep_loai_chu': dem(nc), 'hai_lan_cung_request_trong_L1_khac_nhau': sum((len(set(x)) > 1 for x in g.get('L1', {}).values())), 'request_lap_trong_L1': sum((len(x) > 1 for x in g.get('L1', {}).values()))}
    (p9.KQ / 'P9_B_numbers.json').write_text(json.dumps(ra, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(ra, ensure_ascii=False, indent=1))
    return 0
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('lenh', choices=['build', 'chay', 'phan_tich'])
    ap.add_argument('--du-an', choices=list(DU_AN))
    ap.add_argument('--lan', type=int, default=1)
    a = ap.parse_args()
    if a.lenh != 'phan_tich' and (not a.du_an):
        ap.error('--du-an is required')
    sys.exit({'build': lambda: build(a.du_an), 'chay': lambda: chay(a.du_an, a.lan), 'phan_tich': phan_tich}[a.lenh]())
