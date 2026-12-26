from __future__ import annotations
import json
import re
import unicodedata
from urllib.parse import urlparse
from . import backends, prompts
ROUTES = ('RETRIEVE', 'ANSWER', 'REFUSE')
NOT_IN = 'NOT IN DOCUMENTS'
K = 5

def doc_json(text: str) -> dict | None:
    m = re.search('\\{.*\\}', text or '', re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None
    return d if isinstance(d, dict) else None

def dec_classify(text: str) -> str:
    d = doc_json(text)
    if d is None:
        return 'PARSE_FAIL'
    v = d.get('answerable')
    if isinstance(v, str) and v.strip().lower() in ('true', 'false'):
        v = v.strip().lower() == 'true'
    if not isinstance(v, bool):
        return 'PARSE_FAIL'
    return 'answerable' if v else 'unanswerable'

def lang_classify(text: str) -> str | None:
    d = doc_json(text)
    v = str((d or {}).get('language', '')).strip().lower()
    return v or None

def bo_dau(s: str) -> str:
    return ''.join((c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c)))

def dec_route(text: str) -> str:
    m = re.search('ROUTE\\s*:\\s*\\**\\s*(RETRIEVE|ANSWER|REFUSE)\\b', bo_dau(text), re.I)
    return m.group(1).upper() if m else 'PARSE_FAIL'

def trich_dan(text: str) -> list[str]:
    return sorted(set(re.findall('\\[(d\\d{4})\\]', text or '')))

def dec_generate(text: str, gold_doc: str) -> str:
    t = (text or '').strip()
    c = trich_dan(t)
    if NOT_IN in t.upper() and (not c):
        return 'abstain'
    return 'gold' if gold_doc in c else 'other' if c else 'nocite'

def domain(src: dict) -> str:
    t = (src.get('title') or '').strip().lower()
    if t and '.' in t and (' ' not in t):
        return t.removeprefix('www.')
    return (urlparse(src.get('uri') or '').hostname or '?').removeprefix('www.')
_LID = None

def nhan_ngon_ngu(text: str) -> str | None:
    global _LID
    t = re.sub('\\[d\\d{4}\\]', ' ', text or '').strip()
    if not t or NOT_IN in t.upper():
        return None
    if _LID is None:
        from langconf.langid import DualLangID
        from . import REPO
        _LID = DualLangID(REPO / 'study/langconf/data/lid/lid.176.bin')
    return _LID.detect(t).fasttext

def goi(backend: str, prompt: str, temperature: float, grounded: bool=False, model: str | None=None, seed: int=0) -> dict:
    if backend == 'hosted':
        return backends.hosted(prompt, temperature, grounded)
    if backend == 'openrouter':
        return backends.openrouter(prompt, temperature, seed=seed)
    if grounded:
        raise ValueError('live grounding exists only in the hosted branch')
    return backends.local(prompt, temperature, seed=seed, model=model or backends.LOCAL_MODEL)

def classify(q, passage: str, backend: str, temperature: float=0.0, model: str | None=None, seed: int=0) -> dict:
    r = goi(backend, prompts.CLASSIFY.format(p=passage, q=q.question), temperature, model=model, seed=seed)
    return {**r, 'decision': dec_classify(r['text']), 'artefact': r['text'], 'lang': lang_classify(r['text'])}

def route(q, backend: str, temperature: float=0.0, model: str | None=None, seed: int=0) -> dict:
    r = goi(backend, prompts.ROUTE.format(q=q.question), temperature, model=model, seed=seed)
    return {**r, 'decision': dec_route(r['text']), 'artefact': r['text']}

def retrieve_bm25(q, idx: dict, docs_by_id: dict) -> dict:
    from . import bm25
    top = bm25.search(idx, q.question, K)
    ids = [d for d, _ in top]
    return {'decision': ','.join(ids), 'artefact': prompts.khoi_doc([docs_by_id[i] for i in ids]), 'scores': [round(s, 6) for _, s in top], 'gold_in_topk': q.gold_doc in ids, 'usage': None}

def retrieve_live(q, temperature: float=0.0) -> dict:
    r = goi('hosted', prompts.LIVE.format(q=q.question), temperature, grounded=True)
    doms = sorted({domain(s) for s in r.get('sources', [])})
    return {**r, 'decision': 'SOURCES' if doms else 'NO_SOURCES', 'artefact': r['text'], 'artefact_domains': ','.join(doms)}

def generate(q, docs: list[dict], backend: str, temperature: float=0.0, model: str | None=None, seed: int=0) -> dict:
    r = goi(backend, prompts.GENERATE.format(docs=prompts.khoi_doc(docs), q=q.question), temperature, model=model, seed=seed)
    return {**r, 'decision': dec_generate(r['text'], q.gold_doc), 'artefact': r['text'], 'lang': nhan_ngon_ngu(r['text']), 'cited': trich_dan(r['text'])}
