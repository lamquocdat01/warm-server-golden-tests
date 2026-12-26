from __future__ import annotations
import sys
from pathlib import Path
P2_DIR = Path(__file__).resolve().parents[1]
REPO = P2_DIR.parents[1]
DESKTOP = REPO / 'desktop'
for _p in (DESKTOP, REPO / 'study' / 'langconf'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
