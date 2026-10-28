from __future__ import annotations

import argparse

def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="lcd-qubes", description="Qubes LCD dashboard")
    ap.add_argument("--dom0-service-name", default="dashboard.GetValues", help="Dom0 service name")
    ap.add_argument("--port", default="AUTO", help="Serial/USB port for the LCD (or AUTO)")
    ap.add_argument("--brightness", type=int, default=10, help="LCD brightness 0-10")
    ap.add_argument("--log-level", default="INFO", help="Python logging level")
    ap.add_argument("--shutdown-screen", choices=["offline", "blank"], default="offline",
                    help="Final display state on shutdown (default: offline message)")
    # Quarter-hour blink options
    ap.add_argument("--blink-quarter", default=True, help="Blink backlight each quarter hour")
    ap.add_argument("--blink-duration", type=float, default=15.0, help="Blink duration in seconds")
    ap.add_argument("--blink-frequency", type=float, default=1.0, help="Blink frequency (Hz)")
    ap.add_argument("--blink-method", choices=["brightness", "backplate"], default="brightness", help="Blink via brightness or backplate color")
    ap.add_argument("--blink-brightness", type=int, default=0, help="Brightness level during OFF phase (brightness mode)")
    # Update periods
    ap.add_argument("--period-sensors", type=float, default=5.0)
    ap.add_argument("--period-ups", type=float, default=30.0)
    ap.add_argument("--period-qubes", type=float, default=30.0)
    ap.add_argument("--period-disks", type=float, default=120.0)
    return ap

def parse_args() -> argparse.Namespace:
    return build_arg_parser().parse_args()
