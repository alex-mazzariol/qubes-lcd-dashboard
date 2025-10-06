from library.lcd.lcd_comm_rev_a import LcdCommRevA, Orientation
from typing import Tuple, Any, Callable
import threading

class SafeLcdProxy:
    """Thread-safe, failure-aware wrapper around LcdCommRevA.
    - Serializes *every* LCD command via a re-entrant lock to prevent interleaving
      (fixes tearing when the blinker and the clock draw at the same time).
    - Converts serial/OS errors into a RuntimeError so callers can decide to exit.
    - Exposes the lock so background tasks (blinker) can try-acquire with a timeout
      and "slip" instead of colliding with frame draws.
    """
    def __init__(self, lcd: LcdCommRevA, lock: threading.RLock):
        self._lcd = lcd
        self.lock = lock  # exposed for cooperative try-acquire

    # --- helpers ---
    def _guard(self, fn: Callable[..., Any], *a: Any, **kw: Any) -> Any:
        try:
            return fn(*a, **kw)
        except Exception as e:
            # Bubble up in a uniform way so the app can terminate and let systemd restart.
            raise RuntimeError(f"LCD communication failed: {e.__class__.__name__}: {e}") from e

    def _call(self, name: str, *a: Any, **kw: Any) -> Any:
        meth = getattr(self._lcd, name)
        with self.lock:
            return self._guard(meth, *a, **kw)

    # --- wrapped methods used by the app ---
    def InitializeComm(self) -> None: self._call("InitializeComm")
    def Clear(self) -> None: self._call("Clear")
    def ScreenOn(self) -> None: self._call("ScreenOn")
    def ScreenOff(self) -> None:
        # Best-effort: don't propagate failure during shutdown.
        try:
            self._call("ScreenOff")
        except Exception:
            pass
    def SetBrightness(self, level: int) -> None: self._call("SetBrightness", level)
    def SetBackplateLedColor(self, rgb: Tuple[int, int, int]) -> None: self._call("SetBackplateLedColor", rgb)
    def SetOrientation(self, orient: Orientation) -> None: self._call("SetOrientation", orient)
    def DisplayBitmap(self, path: str) -> None: self._call("DisplayBitmap", path)
    def open_image(self, path: str): return self._call("open_image", path)
    def DisplayPILImage(self, img, x: int, y: int) -> None: self._call("DisplayPILImage", img, x, y)
    def DisplayText(self, *a, **kw) -> None: self._call("DisplayText", *a, **kw)
    def DisplayProgressBar(self, *a, **kw) -> None: self._call("DisplayProgressBar", *a, **kw)
