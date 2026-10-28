import os
import signal
import threading
import time
from unittest.mock import Mock, call, patch

import pytest
from PIL import Image

from lcd_qubes import app
from lcd_qubes.config import build_arg_parser
from lcd_qubes.lcd import DashboardLcd
from lcd_qubes.safe_lcd_proxy import SafeLcdProxy
from lcd_qubes.shutdown import offline_image


def test_offline_frame():
    image = offline_image()
    assert image.size == (320, 480)
    assert image.mode == "RGB"
    assert image.getbbox() == (0, 0, 320, 480)
    assert len(image.getcolors(maxcolors=10000)) > 2


@pytest.mark.parametrize("mode", ["offline", "blank"])
def test_final_frame_drained_and_closed(mode):
    raw = Mock()
    lcd = SafeLcdProxy(raw, threading.RLock())
    image = offline_image() if mode == "offline" else None
    assert lcd.shutdown(image, brightness=17)
    calls = raw.mock_calls
    assert calls[0][0] == "DisplayPILImage"
    if mode == "offline":
        assert calls[0].args == (image, 0, 0)
        assert calls[1:3] == [call.SetBrightness(17), call.ScreenOn()]
    else:
        assert calls[0].args[0].getbbox() is None  # Completely black frame
        assert calls[1:3] == [call.SetBrightness(0), call.ScreenOff()]
    assert calls[-2:] == [call.lcd_serial.flush(), call.closeSerial()]
    raw.reset_mock()
    # A blinker that was already running cannot restore brightness afterward.
    lcd.SetBrightness(10)
    lcd.SetBackplateLedColor((240, 240, 240))
    raw.assert_not_called()
    assert raw.mock_calls == []


def test_failed_frame_falls_back_and_closes():
    raw = Mock()
    raw.DisplayPILImage.side_effect = OSError("USB disconnected")
    lcd = SafeLcdProxy(raw, threading.RLock())
    assert not lcd.shutdown(offline_image())
    assert raw.mock_calls[1:] == [
        call.SetBrightness(0), call.ScreenOff(),
        call.lcd_serial.flush(), call.closeSerial(),
    ]


def test_failed_fallback_still_closes():
    raw = Mock()
    raw.DisplayPILImage.side_effect = OSError("USB disconnected")
    raw.SetBrightness.side_effect = OSError("USB disconnected")
    raw.ScreenOff.side_effect = OSError("USB disconnected")
    lcd = SafeLcdProxy(raw, threading.RLock())
    assert not lcd.shutdown()
    raw.closeSerial.assert_called_once()


def test_hung_driver_has_bounded_cleanup():
    raw = Mock()
    release = threading.Event()
    raw.DisplayPILImage.side_effect = lambda *args: release.wait(2)
    lcd = SafeLcdProxy(raw, threading.RLock())
    start = time.monotonic()
    try:
        assert not lcd.shutdown(timeout=0.05)
        assert time.monotonic() - start < 0.5
    finally:
        release.set()


def test_busy_display_lock_has_bounded_cleanup():
    raw = Mock()
    lock = threading.RLock()
    lcd = SafeLcdProxy(raw, lock)
    with lock:
        start = time.monotonic()
        assert not lcd.shutdown(timeout=0.05)
        assert time.monotonic() - start < 0.5
        assert raw.mock_calls == []


def test_serial_errors_propagate_without_upstream_retry():
    raw = DashboardLcd.__new__(DashboardLcd)
    raw.update_queue = None
    raw.lcd_serial = Mock()
    raw.lcd_serial.write.side_effect = OSError("unplugged")
    lcd = SafeLcdProxy(raw, threading.RLock())
    with pytest.raises(RuntimeError, match="unplugged"):
        lcd.ScreenOn()
    assert raw.lcd_serial.write_timeout == 1.0
    raw.lcd_serial.write.assert_called_once()


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT])
def test_main_handles_real_shutdown_signal(sig):
    args = build_arg_parser().parse_args([])
    args.blink_quarter = False
    raw = Mock()
    raw.open_image.return_value = Image.new("RGB", (320, 480))
    previous = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGINT)}
    try:
        with patch.object(app, "parse_args", return_value=args), \
                patch.object(app, "DashboardLcd", return_value=raw), \
                patch.object(app, "Monitor"), \
                patch.object(app, "Dashboard") as dashboard:
            dashboard.return_value.draw.side_effect = lambda: os.kill(os.getpid(), sig)
            app.main()
        assert raw.mock_calls[-5:][0][0] == "DisplayPILImage"
        assert raw.mock_calls[-4:] == [
            call.SetBrightness(args.brightness), call.ScreenOn(),
            call.lcd_serial.flush(), call.closeSerial(),
        ]
    finally:
        for s, handler in previous.items():
            signal.signal(s, handler)


def test_main_also_cleans_up_after_initialization_failure():
    args = build_arg_parser().parse_args([])
    raw = Mock()
    raw.InitializeComm.side_effect = OSError("initialization failed")
    previous = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGINT)}
    try:
        with patch.object(app, "parse_args", return_value=args), \
                patch.object(app, "DashboardLcd", return_value=raw), \
                patch.object(app, "Monitor"):
            with pytest.raises(RuntimeError, match="initialization failed"):
                app.main()
        raw.closeSerial.assert_called_once()
    finally:
        for s, handler in previous.items():
            signal.signal(s, handler)
