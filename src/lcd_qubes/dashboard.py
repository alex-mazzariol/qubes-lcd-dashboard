
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Tuple

from importlib.resources import files, as_file
from lcd_qubes.safe_lcd_proxy import SafeLcdProxy

from .state import SafeState

def _asset_path(filename: str) -> str:
    res = files("lcd_qubes.assets").joinpath(filename)
    with as_file(res) as p:
        return str(p)

ROBOTO = _asset_path("Roboto-Bold.ttf")
ROBOTO_MONO = _asset_path("RobotoMono-Bold.ttf")

Color = Tuple[int, int, int]
Box = Tuple[int, int, int, int]  # (x0,y0,x1,y1)

class Widget:
    """Base widget; override draw(). Uses frame throttling like the old script."""
    def __init__(self, every_n_frames: int = 1) -> None:
        self.every = max(1, int(every_n_frames))
        self._frame = 0

    def should_draw(self) -> bool:
        self._frame += 1
        if self._frame >= self.every:
            self._frame = 0
            return True
        return False

    def draw(self, lcd: SafeLcdProxy, state: SafeState, background_path: str, bg_img) -> None:  # pragma: no cover
        raise NotImplementedError

@dataclass
class Region:
    box: Box  # inclusive-exclusive like PIL crop
    def clear(self, lcd: SafeLcdProxy, bg_img) -> None:
        slice_img = bg_img.crop(self.box)
        lcd.DisplayPILImage(slice_img, self.box[0], self.box[1])

class Dashboard:
    """Owns widgets and a background. Widgets may request region clears when content shrinks."""
    def __init__(self, lcd: SafeLcdProxy, background_path: str, bg_img, state: SafeState) -> None:
        self.lcd = lcd
        self.background_path = background_path
        self.bg_img = bg_img
        self.state = state
        self.widgets: list[Widget] = []

    def add(self, w: Widget) -> None:
        self.widgets.append(w)

    def draw(self) -> None:
        for w in self.widgets:
            if w.should_draw():
                w.draw(self.lcd, self.state, self.background_path, self.bg_img)

# --------- Concrete widgets ---------

class ClockWidget(Widget):
    def __init__(self, time_xy=(60, 10), date_xy=(35, 60),
                 time_size=42, date_size=26, color: Color=(255,255,255)):
        super().__init__(every_n_frames=1)
        self.tx, self.ty = time_xy
        self.dx, self.dy = date_xy
        self.ts = time_size
        self.ds = date_size
        self.color = color
        self._last_time = ""
        self._last_date = ""

    def draw(self, lcd: SafeLcdProxy, state: SafeState, background_path: str, bg_img) -> None:
        now = datetime.now()
        t = now.strftime('%H:%M:%S')
        d = now.strftime('%a %b %d, %Y')
        if t != self._last_time:
            lcd.DisplayText(t, self.tx, self.ty,
                            font=ROBOTO_MONO, font_size=self.ts,
                            font_color=self.color,
                            background_image=background_path)
            self._last_time = t
        if d != self._last_date:
            lcd.DisplayText(d, self.dx, self.dy,
                            font=ROBOTO_MONO, font_size=self.ds,
                            font_color=self.color,
                            background_image=background_path)
            self._last_date = d

class TempsWidget(Widget):
    def __init__(self, cpu_xy=(20,110), gpu_xy=(180,110),
                 font_size=20, color: Color=(255,255,255), every_n_frames=3):
        super().__init__(every_n_frames=every_n_frames)
        self.cx, self.cy = cpu_xy
        self.gx, self.gy = gpu_xy
        self.size = font_size
        self.color = color
        self._last = (None, None)

    def draw(self, lcd: SafeLcdProxy, state: SafeState, background_path: str, bg_img) -> None:
        s = state.read()
        cpu = s.cpu_temp
        gpu = s.gpu_temp
        if (cpu, gpu) != self._last:
            c = '—' if cpu is None else f"{cpu:.1f}°C"
            g = '—' if gpu is None else f"{gpu:.1f}°C"
            lcd.DisplayText(f"CPU: {c}", self.cx, self.cy,
                            font=ROBOTO, font_size=self.size, font_color=self.color,
                            background_image=background_path)
            lcd.DisplayText(f"GPU: {g}", self.gx, self.gy,
                            font=ROBOTO, font_size=self.size, font_color=self.color,
                            background_image=background_path)
            self._last = (cpu, gpu)

class QubesWidget(Widget):
    def __init__(self, region: Box, base_xy=(20,140), updates_xy=(40,165),
                 title_size=20, updates_size=16, color: Color=(255,255,255), every_n_frames=11):
        super().__init__(every_n_frames=every_n_frames)
        self.region = Region(region)
        self.bx, self.by = base_xy
        self.ux, self.uy = updates_xy
        self.size_title = title_size
        self.size_upd = updates_size
        self.color = color
        self._last_counts = (None, None)
        self._last_names: tuple[str, ...] = ()

    def draw(self, lcd: SafeLcdProxy, state: SafeState, background_path: str, bg_img) -> None:
        s = state.read()
        running = s.qubes_running
        names = tuple(s.qubes_toupdate or [])
        counts = (running, len(names))

        if counts != self._last_counts or names != self._last_names:
            self.region.clear(lcd, bg_img)
            qbr_text = f"Qubes: {running}"
            if counts[1] > 0:
                qbr_text += f" (upd. {counts[1]})"
            lcd.DisplayText(qbr_text, self.bx, self.by,
                            font=ROBOTO, font_size=self.size_title, font_color=self.color,
                            background_image=background_path)
            if counts[1] > 0:
                lcd.DisplayText("Update: " + ", ".join(names),
                                self.ux, self.uy,
                                font=ROBOTO, font_size=self.size_upd, font_color=self.color,
                                background_image=background_path)
            self._last_counts = counts
            self._last_names = names

class UPSWidget(Widget):
    def __init__(self, load_xy=(20,190), runtime_xy=(20,215),
                 font_size=20, color: Color=(255,255,255), every_n_frames=5):
        super().__init__(every_n_frames=every_n_frames)
        self.lx, self.ly = load_xy
        self.rx, self.ry = runtime_xy
        self.size = font_size
        self.color = color
        self._last = (None, None)

    def draw(self, lcd: SafeLcdProxy, state: SafeState, background_path: str, bg_img) -> None:
        s = state.read()
        load = '—' if s.ups_load is None else f"{s.ups_load:.0f}%"
        runm = '—' if s.ups_runtime is None else f"{s.ups_runtime:.0f} min"
        cur = (load, runm)
        if cur != self._last:
            lcd.DisplayText(f"UPS Load: {load}", self.lx, self.ly,
                            font=ROBOTO, font_size=self.size, font_color=self.color,
                            background_image=background_path)
            lcd.DisplayText(f"UPS Runtime: {runm}", self.rx, self.ry,
                            font=ROBOTO, font_size=self.size, font_color=self.color,
                            background_image=background_path)
            self._last = cur

class DiskUsageWidget(Widget):
    def __init__(self, region: Box, header_xy=(20,250),
                 item_name_x=60, bar_xy=(180,0), bar_size=(100,18),
                 vgap=26, header_size=20, item_size=16,
                 color: Color=(255,255,255), every_n_frames=17):
        super().__init__(every_n_frames=every_n_frames)
        self.region = Region(region)
        self.hx, self.hy = header_xy
        self.name_x = item_name_x
        self.bar_x, self.bar_y0 = bar_xy
        self.bar_w, self.bar_h = bar_size
        self.vgap = vgap
        self.size_header = header_size
        self.size_item = item_size
        self.color = color
        self._last_len = -1
        self._last_items: tuple[tuple[str, float], ...] = ()

    def draw(self, lcd: SafeLcdProxy, state: SafeState, background_path: str, bg_img) -> None:
        s = state.read()
        items = tuple((d.vmname, float(d.pct)) for d in (s.qubes_disksizes or []))

        if len(items) != self._last_len or items != self._last_items:
            self.region.clear(lcd, bg_img)

            y = self.hy
            lcd.DisplayText('Disk usage:', self.hx, y,
                            font=ROBOTO, font_size=self.size_header, font_color=self.color,
                            background_image=background_path)
            y += 25
            for name, pct in items:
                lcd.DisplayText(name, self.name_x, y,
                                font=ROBOTO, font_size=self.size_item, font_color=self.color,
                                background_image=background_path)
                lcd.DisplayProgressBar(
                    self.bar_x, y, self.bar_w, self.bar_h,
                    0, 100, int(pct),
                    bar_color=(67,196,243),
                    bar_outline=True,
                    background_image=background_path,
                )
                y += self.vgap

            self._last_len = len(items)
            self._last_items = items
