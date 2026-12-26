from __future__ import annotations
from datetime import datetime
from p2 import REPO
from mrunner.core import Runner, gia_usd
DEM_TU, DEM_DEN = (23, 8)
RAM_DEM_GB = 3.0
RAM_P3_NGAY_GB = 8.0

def la_dem(gio: int) -> bool:
    return gio >= DEM_TU or gio < DEM_DEN

def ram_trong_gb() -> float:
    import psutil
    return psutil.virtual_memory().available / 2 ** 30

def cho_phep_ngay(t: dict, ram_gb: float) -> bool:
    if t['m'] in ('P2O', 'P3H', 'P3HS'):
        return True
    if t['m'] == 'P2':
        return bool(t.get('hosted')) or t['kind'] == 'p2_retrieve'
    if t['m'] == 'P3':
        return ram_gb >= RAM_P3_NGAY_GB
    return False

def uu_tien_md3r(t: dict) -> bool:
    return t['m'] in ('P2O', 'MD3R')

def uu_tien_dem(t: dict) -> bool:
    return t['m'] in ('P2O', 'P3', 'MD3', 'MD3R')

class RunnerTheoGio(Runner):

    def __init__(self, *a, gio=None, ram=ram_trong_gb, **kw) -> None:
        super().__init__(*a, **kw)
        self._tat_ca = self.tasks
        self._gio = gio or (lambda now: datetime.fromtimestamp(now).hour)
        self._ram = ram

    @staticmethod
    def _cong_tien(s, r, price):
        u = r.get('usage')
        if u and u.get('nha') == 'openrouter':
            x = u['cost'] if u.get('cost') is not None else gia_usd(u, price['openrouter'])
            s.spent_usd += x
            s.openrouter_usd = getattr(s, 'openrouter_usd', 0.0) + x
            return
        Runner._cong_tien(s, r, price)

    def _pick_voi(self, tasks, s, now):
        self.tasks = tasks
        try:
            return super().pick(s, now)
        finally:
            self.tasks = self._tat_ca

    def pick(self, s, now):
        if la_dem(self._gio(now)):
            for lop in (uu_tien_md3r, uu_tien_dem):
                t, wake, missed = self._pick_voi([x for x in self._tat_ca if lop(x)], s, now)
                if t is not None or missed:
                    return (t, wake, missed)
            return super().pick(s, now)
        ram = self._ram()
        return self._pick_voi([x for x in self._tat_ca if cho_phep_ngay(x, ram)], s, now)
