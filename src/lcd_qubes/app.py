
from __future__ import annotations

import signal
import threading
import sys
import logging
import time
from importlib.resources import files, as_file
from typing import Optional

from lcd_qubes.safe_lcd_proxy import SafeLcdProxy
from library.lcd.lcd_comm_rev_a import Orientation

from .lcd import DashboardLcd
from .shutdown import offline_image

from .config import parse_args
from .dashboard import (
    Dashboard,
    ClockWidget,
    TempsWidget,
    QubesWidget,
    UPSWidget,
    DiskUsageWidget,
)
from .monitors import Monitor, pull_section
from .state import SafeState
from .quarter_blinker import QuarterHourBlinker

FRAME_MAX_DELAY = 0.2  # seconds (~5 FPS)

def get_asset_path(filename: str) -> str:
    res = files("lcd_qubes.assets").joinpath(filename)
    with as_file(res) as p:
        return str(p)

def main() -> None:
    args = parse_args()

    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    state = SafeState()

    # Pull each section at its own cadence
    monitors = [
        Monitor(args.period_sensors, stop, lambda: pull_section(state, args.dom0_service_name, "sensors"), "sensors"),
        Monitor(args.period_ups,     stop, lambda: pull_section(state, args.dom0_service_name, "ups"),     "ups"),
        Monitor(args.period_qubes,   stop, lambda: pull_section(state, args.dom0_service_name, "qubes"),   "qubes"),
        Monitor(args.period_disks,   stop, lambda: pull_section(state, args.dom0_service_name, "disks"),   "disks"),
    ]
    for m in monitors:
        m.start()

    lcd_lock = threading.RLock()

    port = getattr(args, "port", None) or "AUTO"
    raw_lcd = DashboardLcd(com_port=port, display_width=320, display_height=480)
    lcd = SafeLcdProxy(raw_lcd, lcd_lock)

    blinker: Optional[QuarterHourBlinker] = None

    exit_code = 0
    try:
        # Initialize hardware
        lcd.InitializeComm()
        lcd.Clear()
        lcd.ScreenOn()
        lcd.SetBrightness(args.brightness)
        # Dark theme
        lcd.SetBackplateLedColor((240, 240, 240))
        lcd.SetOrientation(Orientation.PORTRAIT)

        # Draw background once
        background_path = get_asset_path("qubes-bg.png")
        lcd.DisplayBitmap(background_path)
        bg_image = lcd.open_image(background_path)

        # Optional quarter-hour blinker
        if args.blink_quarter:
            blinker = QuarterHourBlinker(
                lcd, stop,
                method=args.blink_method,
                duration=args.blink_duration,
                frequency=args.blink_frequency,
                normal_brightness=args.brightness,
                blink_brightness=args.blink_brightness,
                normal_backplate=(240, 240, 240),
            )
            blinker.start()

        # Build dashboard with widgets approximating simple-display.py layout
        dash = Dashboard(lcd, background_path, bg_image, state)

        # Header: time + date (top-left)
        dash.add(ClockWidget(time_xy=(60, 10), date_xy=(35, 60),
                             time_size=42, date_size=26))

        # Temps row
        dash.add(TempsWidget(cpu_xy=(20, 110), gpu_xy=(180, 110),
                             font_size=20, every_n_frames=3))

        # Qubes block (counts + update list) in region 0..320 x 140..185
        dash.add(QubesWidget(region=(0, 140, 320, 185),
                             base_xy=(20, 140), updates_xy=(40, 165),
                             title_size=20, updates_size=16, every_n_frames=11))

        # UPS block
        dash.add(UPSWidget(load_xy=(20, 190), runtime_xy=(20, 215),
                           font_size=20, every_n_frames=5))

        # Disk usage list (progress bars) in region 0..320 x 240..480
        dash.add(DiskUsageWidget(region=(0, 240, 320, 480),
                                 header_xy=(20, 250),
                                 item_name_x=60, bar_xy=(180, 0),
                                 bar_size=(100, 18),
                                 vgap=26,
                                 header_size=20, item_size=16,
                                 every_n_frames=17))

        # Main loop
        while not stop.wait(FRAME_MAX_DELAY):
            try:
                dash.draw()
            except RuntimeError:
                logging.getLogger(__name__).exception("Dashboard drawing failed")
                exit_code = 1
                break

    finally:
        stop.set()
        try:
            final_image = offline_image() if args.shutdown_screen == "offline" else None
        except Exception:
            logging.getLogger(__name__).exception("Cannot render offline screen; blanking instead")
            final_image = None
        try:
            lcd.shutdown(final_image, brightness=args.brightness)
        finally:
            # All workers share one grace period, rather than one per monitor.
            deadline = time.monotonic() + 1.0
            for worker in [*monitors, *([blinker] if blinker else [])]:
                worker.join(timeout=max(0.0, deadline - time.monotonic()))
        if exit_code:
            sys.exit(exit_code)
