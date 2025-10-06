
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta

from lcd_qubes.safe_lcd_proxy import SafeLcdProxy
from library.lcd.lcd_comm_rev_a import LcdCommRevA

class QuarterHourBlinker(threading.Thread):
    """Blink the LCD backlight around each quarter-hour.

    Triggers at minute 14, 29, 44, and 59 (second==0) and blinks for `duration` seconds.
    By default, uses brightness modulation (toggling between `normal_brightness` and
    `blink_brightness`). Alternatively, in 'backplate' mode, toggles the backplate color
    between `normal_backplate` and black.
    """

    def __init__(
        self,
        lcd: SafeLcdProxy,
        stop: threading.Event,
        *,  # keyword-only
        method: str = "brightness",
        duration: float = 15.0,
        frequency: float = 1.0,
        normal_brightness: int = 10,
        blink_brightness: int = 0,
        normal_backplate: tuple[int, int, int] = (240, 240, 240),
    ) -> None:
        super().__init__(name="quarter-blinker", daemon=True)
        self.lcd = lcd
        self.stop = stop
        self.method = method
        self.duration = max(0.1, duration)
        self.frequency = max(0.1, frequency)
        self.normal_brightness = max(0, min(10, normal_brightness))
        self.blink_brightness = max(0, min(10, blink_brightness))
        self.normal_backplate = normal_backplate

    def run(self) -> None:
        while not self.stop.is_set():
            # Sleep until the next quarter-minute trigger at second 0
            timeout = self._seconds_until_next_trigger()
            if self.stop.wait(timeout):
                break
            # Blink for duration
            self._blink_window()

    def _seconds_until_next_trigger(self) -> float:
        now = datetime.now()
        # Move to the next full minute boundary
        next_minute = (now + timedelta(seconds=(60 - now.second))).replace(second=0, microsecond=0)
        # Advance minute by minute until minute % 15 == 14
        while next_minute.minute % 15 != 14:
            next_minute += timedelta(minutes=1)
        # If we just crossed hour:59 -> next trigger should be at next hour:14 (already satisfied)
        return max(0.0, (next_minute - now).total_seconds())

    def _blink_window(self) -> None:
        period = 1.0 / self.frequency  # seconds per cycle
        half = period / 2.0
        end_t = time.monotonic() + self.duration
        on = False  # start with OFF phase for a subtle alert
        # Capture current assumptions to restore
        try:
            while not self.stop.is_set() and time.monotonic() < end_t:
                if self.method == "brightness":
                    self.lcd.SetBrightness(self.normal_brightness if on else self.blink_brightness)
                else:  # backplate
                    self.lcd.SetBackplateLedColor(self.normal_backplate if on else (0, 0, 0))
                on = not on
                self.stop.wait(half)
        finally:
            # Restore to the steady state
            if self.method == "brightness":
                self.lcd.SetBrightness(self.normal_brightness)
            else:
                self.lcd.SetBackplateLedColor(self.normal_backplate)
