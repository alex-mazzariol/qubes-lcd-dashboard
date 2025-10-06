from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, List
from .state import DiskUsage

@dataclass(slots=True)
class Dom0Metrics:
    cpu_temp: Optional[float] = None
    gpu_temp: Optional[float] = None
    ups_load: Optional[float] = None
    ups_runtime: Optional[float] = None
    qubes_running: int = 0
    qubes_toupdate: List[str] = field(default_factory=list)
    qubes_disksizes: List[DiskUsage] = field(default_factory=list)
    def __post_init__(self):
        if self.qubes_toupdate is None:
            self.qubes_toupdate = []
        if self.qubes_disksizes is None:
            self.qubes_disksizes = []
def _coerce_float(x: Any) -> Optional[float]:
    try:
        if x is None: return None
        if isinstance(x, (int, float)): return float(x)
        s = str(x).strip().rstrip('%').replace(',', '.'); return float(s)
    except Exception:
        return None
def _get(mapping: Mapping[str, Any], *keys: str) -> Any:
    cur: Any = mapping
    for k in keys:
        if not isinstance(cur, Mapping) or k not in cur: return None
        cur = cur[k]
    return cur
def parse_dom0_metrics(obj: str | Mapping[str, Any]) -> Dom0Metrics:
    if isinstance(obj, str):
        import json
        try: data = json.loads(obj)
        except Exception: return Dom0Metrics()
    else:
        data = obj
    cpu = _coerce_float(_get(data,"cpu_temp"))
    gpu = _coerce_float(_get(data,"gpu_temp"))
    ups_load = _coerce_float(_get(data,"ups","load_pct"))
    ups_runtime = _coerce_float(_get(data,"ups","runtime_min"))
    running = _get(data,"qubes","running")
    try: qubes_running = int(running) if running is not None else 0
    except Exception: qubes_running = 0
    upd = _get(data,"qubes","needs_update") or []
    qubes_toupdate = [str(x) for x in upd if isinstance(x,(str,bytes))]
    disks: List[DiskUsage] = []
    disks_raw = data.get("disks") if isinstance(data, Mapping) else None
    if isinstance(disks_raw, list):
        for item in disks_raw:
            if isinstance(item, Mapping):
                name = str(item.get("vmname","")).strip()
                pct = _coerce_float(item.get("pct")) or 0.0
                if name: disks.append(DiskUsage(vmname=name, pct=pct))
    return Dom0Metrics(cpu_temp=cpu, gpu_temp=gpu, ups_load=ups_load, ups_runtime=ups_runtime,
                       qubes_running=qubes_running, qubes_toupdate=qubes_toupdate,
                       qubes_disksizes=disks)
