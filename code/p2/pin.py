from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
PIN: dict[str, dict] = {'qwen2.5:3b': {'manifest_digest': '357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b', 'weights_sha256': '5ee4f07cdb9beadbbb293e85803c569b01bd37ed059d2715faa7bb405f31caa6', 'weights_size': 1929903008, 'dung_cho': 'pipeline 2: classify / route / generate, local branch (Qwen2.5 family)'}, 'llama3.1:8b': {'manifest_digest': '46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e', 'weights_sha256': '667b0c1932bc6ffc593ed1d03f895bf2dc8dc6df21db3042284a6f4416b06a29', 'weights_size': 4920738944, 'dung_cho': 'N3: route + generate in pipeline 2; M2 routing + M4 reply in the voice assistant'}}
OLLAMA_RUNTIME = '0.30.10'
_DA_BAM: dict[str, tuple[int, float, str]] = {}

def thu_muc() -> Path:
    return Path(os.environ.get('OLLAMA_MODELS') or Path.home() / '.ollama' / 'models')

def manifest(model: str) -> dict:
    ten, tag = model.split(':')
    return json.loads((thu_muc() / 'manifests/registry.ollama.ai/library' / ten / tag).read_text(encoding='utf-8'))

def bam(p: Path) -> str:
    st = p.stat()
    c = _DA_BAM.get(str(p))
    if c and c[:2] == (st.st_size, st.st_mtime):
        return c[2]
    h = hashlib.sha256()
    with p.open('rb') as f:
        for k in iter(lambda: f.read(1 << 22), b''):
            h.update(k)
    _DA_BAM[str(p)] = (st.st_size, st.st_mtime, h.hexdigest())
    return h.hexdigest()

def phien_ban_ollama() -> str | None:
    import urllib.request
    from mrunner.thuc import OLLAMA
    try:
        with urllib.request.urlopen(OLLAMA + '/api/version', timeout=5) as r:
            return json.load(r).get('version')
    except Exception:
        return None

def kiem(model: str, digest_api: str | None) -> list[str]:
    p = PIN.get(model)
    if p is None:
        return [f'{model}: not in PIN']
    loi = []
    v = phien_ban_ollama()
    if v != OLLAMA_RUNTIME:
        loi.append(f'runtime Ollama {v} ≠ ghim {OLLAMA_RUNTIME}')
    if digest_api != p['manifest_digest']:
        loi.append(f"{model}: digest manifest {digest_api} ≠ ghim {p['manifest_digest']}")
    try:
        lop = [l for l in manifest(model)['layers'] if l['mediaType'] == 'application/vnd.ollama.image.model']
    except OSError as e:
        return loi + [f'{model}: cannot read the manifest ({e})']
    if len(lop) != 1 or lop[0]['digest'] != 'sha256:' + p['weights_sha256']:
        loi.append(f'{model}: the model layer in the manifest does not point to the pinned blob')
        return loi
    blob = thu_muc() / 'blobs' / ('sha256-' + p['weights_sha256'])
    if not blob.exists():
        return loi + [f'{model}: missing blob {blob.name}']
    h = bam(blob)
    if h != p['weights_sha256']:
        loi.append(f'{model}: SHA-256 of the weights {h} ≠ ghim')
    return loi
if __name__ == '__main__':
    import sys
    from mrunner.thuc import dam_bao_ollama, ollama_digest
    dam_bao_ollama()
    for m in PIN:
        loi = kiem(m, ollama_digest(m))
        print(m, 'MATCHES THE PIN' if not loi else loi)
    sys.exit(0)
