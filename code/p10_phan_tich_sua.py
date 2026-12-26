from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_p10 as a
import p10_phi4_e1 as phi
_goc = a.sign_test_mot_phia

def sign_test(d: list) -> dict:
    return _goc([float(x) for x in d])

def main() -> int:
    a.sign_test_mot_phia = sign_test
    a.OUT = a.r10.P10 / 'P10_numbers_sua.json'
    return a.main() or phi.main()
if __name__ == '__main__':
    sys.exit(main())
