import subprocess, threading
from time import monotonic
from typing import Callable
from .parsers import parse_dom0_metrics
from .state import SafeState

class Monitor(threading.Thread):
    def __init__(self, period: float, stop: threading.Event, fn: Callable[[], None], name: str):
        super().__init__(name=name, daemon=True); self.period=period; self.stop=stop; self.fn=fn
    def run(self):
        next_t = monotonic()
        while not self.stop.is_set():
            try: self.fn()
            except Exception: pass
            next_t += self.period
            self.stop.wait(max(0.0, next_t - monotonic()))

def _call(service_with_arg: str, timeout: float = 3.5) -> str:
    p = subprocess.run(["qrexec-client-vm", "dom0", service_with_arg],
                       capture_output=True, text=True, timeout=timeout)
    return p.stdout if p.returncode == 0 else ""

def pull_section(state: SafeState, service: str, section: str, timeout: float = 3.5) -> None:
    blob = _call(f"{service}+{section}", timeout=timeout)
    if not blob.strip(): return
    m = parse_dom0_metrics(blob)
    updates = {}
    if section == "sensors":
        if m.cpu_temp is not None: updates["cpu_temp"] = m.cpu_temp
        if m.gpu_temp is not None: updates["gpu_temp"] = m.gpu_temp
    elif section == "ups":
        if m.ups_load is not None: updates["ups_load"] = m.ups_load
        if m.ups_runtime is not None: updates["ups_runtime"] = m.ups_runtime
    elif section == "qubes":
        updates["qubes_running"] = m.qubes_running
        updates["qubes_toupdate"] = m.qubes_toupdate
    elif section == "disks":
        if m.qubes_disksizes: updates["qubes_disksizes"] = m.qubes_disksizes
    if updates: state.update(**updates)
