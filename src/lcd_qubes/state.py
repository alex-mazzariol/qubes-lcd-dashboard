
from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from typing import List, Optional

@dataclass(slots=True)
class DiskUsage:
    vmname: str
    pct: float

@dataclass(slots=True)
class SharedState:
    cpu_temp: Optional[float] = None
    gpu_temp: Optional[float] = None

    qubes_running: int = 0
    qubes_toupdate: List[str] = field(default_factory=list)
    qubes_disksizes: List[DiskUsage] = field(default_factory=list)

    ups_load: Optional[float] = None  # percent
    ups_runtime: Optional[float] = None  # minutes

class SafeState:
    """Thread-safe container for SharedState with copy-on-read semantics."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._s = SharedState()

    def read(self) -> SharedState:
        with self._lock:
            # Return a shallow copy to avoid exposing internals
            return SharedState(
                cpu_temp=self._s.cpu_temp,
                gpu_temp=self._s.gpu_temp,
                qubes_running=self._s.qubes_running,
                qubes_toupdate=list(self._s.qubes_toupdate),
                qubes_disksizes=list(self._s.qubes_disksizes),
                ups_load=self._s.ups_load,
                ups_runtime=self._s.ups_runtime,
            )

    def update(self, **kwargs) -> None:
        with self._lock:
            for k, v in kwargs.items():
                if not hasattr(self._s, k):
                    raise AttributeError(f"Unknown state field {k!r}")
                setattr(self._s, k, v)
