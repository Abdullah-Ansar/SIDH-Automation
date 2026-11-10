import os
import sys
import json
import math
import queue
import threading
import tkinter as tk

from datetime import datetime
from pathlib import Path
from tkinter import ttk, filedialog, messagebox


APP_NAME = "SIDH Automation"
APP_VERSION = "1.0"
DEVELOPER = "Designed & Developed by Abdullah Ansari    E-mail-ansariabdullah.dev@gmail.com"

# Bahnschrift ships with Windows 10/11 and gives a technical look.
# Tk falls back to a default font automatically if it is missing.
FONT_DISPLAY = "Bahnschrift"
FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"


# --------------------------------------------------
# EXCEL MODULE IMPORTS
# --------------------------------------------------

try:
    from excel.structure_detector import detect_structure
    from excel.excel_reader import read_candidate_marks
except ImportError as error:
    raise ImportError(
        "Could not import required Excel modules. "
        "Check excel.structure_detector and excel.excel_reader."
    ) from error


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

def get_settings_path():

    app_data = os.environ.get("APPDATA")

    if not app_data:
        app_data = str(Path.home())

    settings_folder = Path(app_data) / APP_NAME
    settings_folder.mkdir(parents=True, exist_ok=True)

    return settings_folder / "settings.json"


def get_windows_theme():

    if sys.platform != "win32":
        return "dark"

    try:
        import winreg

        registry_path = (
            r"Software\Microsoft\Windows\CurrentVersion"
            r"\Themes\Personalize"
        )

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            registry_path
        ) as key:

            value, _ = winreg.QueryValueEx(
                key,
                "AppsUseLightTheme"
            )

        return "light" if value == 1 else "dark"

    except Exception:
        return "dark"


THEMES = {

    "dark": {
        "background": "#060A12",
        "surface": "#0B1220",
        "card": "#0C1424",
        "card_alt": "#13203A",
        "border": "#1C3354",
        "text": "#E6F4FF",
        "muted": "#7F98B5",
        "accent": "#00E0FF",
        "accent2": "#8B5CFF",
        "accent_hover": "#00B8D4",
        "grad_a": "#0891D1",
        "grad_b": "#7C3AED",
        "success": "#2BFFB0",
        "warning": "#FFC24D",
        "danger": "#FF4D6D",
        "input": "#080F1C",
        "log": "#050A14",
        "button_text": "#FFFFFF",
        "badge_text": "#03121C",
        "stats": {
            "total": "#00E0FF",
            "present": "#2BFFB0",
            "incomplete": "#FFC24D",
            "no_marks": "#FF9F43",
            "review": "#FF4D6D",
            "nos": "#8B5CFF",
        },
    },

    "light": {
        "background": "#E9EFF8",
        "surface": "#FFFFFF",
        "card": "#FFFFFF",
        "card_alt": "#F0F4FB",
        "border": "#CBD8EA",
        "text": "#10243B",
        "muted": "#62758B",
        "accent": "#0A84B8",
        "accent2": "#6D4AE8",
        "accent_hover": "#076F94",
        "grad_a": "#0A84B8",
        "grad_b": "#6D4AE8",
        "success": "#0E8F63",
        "warning": "#B7791F",
        "danger": "#D6334D",
        "input": "#FFFFFF",
        "log": "#F4F7FC",
        "button_text": "#FFFFFF",
        "badge_text": "#FFFFFF",
        "stats": {
            "total": "#0A84B8",
            "present": "#0E8F63",
            "incomplete": "#C98A1B",
            "no_marks": "#D9731F",
            "review": "#D6334D",
            "nos": "#6D4AE8",
        },
    },
}


# --------------------------------------------------
# DPI / SCALING
# --------------------------------------------------

SCALE = 1.0


def S(value):
    """Scale a pixel value for the current display DPI."""

    if not value:
        return 0

    return max(1, int(round(value * SCALE)))


def update_scale(root):
    """Read the display scale factor (1.0 = 96 DPI / 100%)."""

    global SCALE

    try:
        SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
    except Exception:
        SCALE = 1.0


def enable_dpi_awareness():
    """
    Tell Windows this app handles high-DPI itself. Without this,
    Windows renders the window at 96 DPI and stretches it, which is
    what makes all text look blurry / pixelated.
    Must run before the Tk root window is created.
    """

    if sys.platform != "win32":
        return

    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()

    except Exception:
        pass


# --------------------------------------------------
# COLOR HELPERS
# --------------------------------------------------

def _hex_to_rgb(value):

    value = value.lstrip("#")

    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def blend(color_a, color_b, t):
    """Mix color_a toward color_b by t (0..1)."""

    a = _hex_to_rgb(color_a)
    b = _hex_to_rgb(color_b)

    mixed = tuple(
        max(0, min(255, int(a[i] + (b[i] - a[i]) * t)))
        for i in range(3)
    )

    return "#%02x%02x%02x" % mixed


def gradient_color(stops, t):
    """Sample a multi-stop gradient at t (0..1)."""

    segments = len(stops) - 1
    position = max(0.0, min(1.0, t)) * segments
    index = min(int(position), segments - 1)

    return blend(stops[index], stops[index + 1], position - index)


# --------------------------------------------------
# CUSTOM WIDGETS
# --------------------------------------------------

class GradientBar(tk.Canvas):
    """Thin horizontal multi-stop gradient line."""

    def __init__(self, parent, height=3):

        super().__init__(
            parent,
            width=10,
            height=S(height),
            highlightthickness=0,
            bd=0
        )

        self._stops = None
        self.bind("<Configure>", lambda e: self._draw())

    def set_colors(self, stops, bg):

        self._stops = stops
        super().configure(bg=bg)
        self._draw()

    def _draw(self):

        if not self._stops:
            return

        w = self.winfo_width()
        h = self.winfo_height()

        if w < 4:
            return

        self.delete("all")

        count = min(max(w // 4, 8), 200)
        step = w / count

        for i in range(count):

            color = gradient_color(
                self._stops,
                i / (count - 1)
            )

            self.create_rectangle(
                i * step, 0,
                (i + 1) * step + 1, h,
                fill=color,
                outline=""
            )


class MeterBar(tk.Canvas):
    """Segmented HUD-style meter."""

    SEGMENTS = 24

    def __init__(self, parent, height=6):

        super().__init__(
            parent,
            width=10,
            height=S(height),
            highlightthickness=0,
            bd=0
        )

        self._ratio = 0.0
        self._fill = "#00E0FF"
        self._track = "#1C3354"

        self.bind("<Configure>", lambda e: self._draw())

    def set_colors(self, fill, track, bg):

        self._fill = fill
        self._track = track
        super().configure(bg=bg)
        self._draw()

    def set_ratio(self, ratio):

        self._ratio = max(0.0, min(1.0, ratio))
        self._draw()

    def _draw(self):

        w = self.winfo_width()
        h = self.winfo_height()

        if w < 20:
            return

        self.delete("all")

        gap = S(2)
        count = self.SEGMENTS
        seg_w = (w - gap * (count - 1)) / count

        lit = int(round(self._ratio * count))

        if self._ratio > 0 and lit == 0:
            lit = 1

        for i in range(count):

            x1 = i * (seg_w + gap)

            self.create_rectangle(
                x1, 0, x1 + seg_w, h,
                fill=self._fill if i < lit else self._track,
                outline=""
            )


class HexLogo(tk.Canvas):
    """Neon hexagon logo mark."""

    def __init__(self, parent, size=60):

        super().__init__(
            parent,
            width=S(size),
            height=S(size),
            highlightthickness=0,
            bd=0
        )

        self._size = S(size)
        self._colors = None

    def set_colors(self, color_a, color_b, glow, bg):

        self._colors = (color_a, color_b, glow)
        super().configure(bg=bg)
        self._draw()

    def _hex_points(self, radius):

        cx = cy = self._size / 2
        points = []

        for k in range(6):
            angle = math.radians(60 * k - 30)
            radius_px = S(radius)
            points.append(cx + radius_px * math.cos(angle))
            points.append(cy + radius_px * math.sin(angle))

        return points

    def _draw(self):

        if not self._colors:
            return

        color_a, color_b, glow = self._colors
        cx = cy = self._size / 2

        self.delete("all")

        self.create_polygon(
            self._hex_points(28),
            fill="",
            outline=glow,
            width=1
        )

        self.create_polygon(
            self._hex_points(23),
            fill="",
            outline=color_a,
            width=2
        )

        self.create_polygon(
            self._hex_points(14),
            fill="",
            outline=color_b,
            width=2
        )

        self.create_polygon(
            cx, cy - S(6), cx + S(6), cy, cx, cy + S(6), cx - S(6), cy,
            fill=color_a,
            outline=""
        )


class ModernButton(tk.Canvas):
    """
    Chamfered, theme-aware sci-fi button.

    Variants:
        primary    - gradient fill with neon glow
        secondary  - outlined HUD button
        running    - animated "in progress" state

    Supports configure(state=, text=, subtext=, variant=, command=)
    so it behaves like the old Tk / ttk buttons.
    """

    def __init__(
        self,
        parent,
        text="",
        command=None,
        variant="secondary",
        width=150,
        height=40,
        radius=10,
        font=(FONT_DISPLAY, 9, "bold"),
        subtext="",
        main_font=(FONT_DISPLAY, 13, "bold")
    ):
        self._mb_text = text
        self._mb_sub = subtext
        self._mb_command = command
        self._mb_variant = variant
        self._mb_state = "normal"
        self._mb_hover = False
        self._mb_pressed = False
        self._mb_radius = radius
        self._mb_font = font
        self._mb_main_font = main_font
        self._mb_colors = None
        self._mb_phase = 0
        self._mb_job = None

        super().__init__(
            parent,
            width=S(width),
            height=S(height),
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )

        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Destroy>", lambda e: self._stop_animation())

    # ---------- public API ----------

    def set_colors(self, colors, parent_bg):

        self._mb_colors = colors
        super().configure(bg=parent_bg)
        self._draw()

    def configure(self, cnf=None, **kw):

        redraw = False

        if "state" in kw:
            self._mb_state = kw.pop("state")
            redraw = True
            super().configure(
                cursor="hand2" if self._mb_state == "normal" else "arrow"
            )

        if "text" in kw:
            self._mb_text = kw.pop("text")
            redraw = True

        if "subtext" in kw:
            self._mb_sub = kw.pop("subtext")
            redraw = True

        if "variant" in kw:
            self._mb_variant = kw.pop("variant")
            redraw = True

        if "command" in kw:
            self._mb_command = kw.pop("command")

        # Legacy Tk button options that no longer apply.
        for legacy in ("bg", "activebackground", "fg",
                       "activeforeground", "disabledforeground",
                       "relief", "bd"):
            kw.pop(legacy, None)

        if kw or cnf:
            super().configure(cnf, **kw)

        if self._mb_variant == "running":
            self._start_animation()
        else:
            self._stop_animation()

        if redraw:
            self._draw()

    config = configure

    # ---------- events ----------

    def _on_enter(self, event):
        self._mb_hover = True
        self._draw()

    def _on_leave(self, event):
        self._mb_hover = False
        self._mb_pressed = False
        self._draw()

    def _on_press(self, event):
        if self._mb_state != "normal":
            return
        self._mb_pressed = True
        self._draw()

    def _on_release(self, event):

        was_pressed = self._mb_pressed
        self._mb_pressed = False
        self._draw()

        inside = (
            0 <= event.x <= self.winfo_width()
            and 0 <= event.y <= self.winfo_height()
        )

        if (
            was_pressed
            and inside
            and self._mb_state == "normal"
            and callable(self._mb_command)
        ):
            self._mb_command()

    # ---------- animation ----------

    def _start_animation(self):
        if self._mb_job is None:
            self._tick()

    def _stop_animation(self):
        if self._mb_job is not None:
            try:
                self.after_cancel(self._mb_job)
            except Exception:
                pass
            self._mb_job = None

    def _tick(self):
        self._mb_phase += 12
        self._draw()
        self._mb_job = self.after(30, self._tick)

    # ---------- drawing ----------

    def _palette(self):

        c = self._mb_colors
        variant = self._mb_variant

        if variant == "running":
            return {
                "fill": c["card_alt"],
                "border": c["accent"],
                "fg": c["accent"],
                "sub": c["muted"],
                "grad": False,
            }

        if self._mb_state == "disabled":
            return {
                "fill": c["card_alt"],
                "border": c["border"],
                "fg": c["muted"],
                "sub": c["muted"],
                "grad": False,
            }

        if variant == "primary":
            return {
                "fill": c["accent"],
                "border": c["accent"],
                "fg": c["button_text"],
                "sub": c["button_text"],
                "grad": True,
            }

        # secondary
        if self._mb_pressed:
            return {
                "fill": blend(c["card_alt"], c["accent"], 0.34),
                "border": c["accent"],
                "fg": c["accent"],
                "sub": c["muted"],
                "grad": False,
            }

        if self._mb_hover:
            return {
                "fill": blend(c["card_alt"], c["accent"], 0.18),
                "border": c["accent"],
                "fg": c["accent"],
                "sub": c["muted"],
                "grad": False,
            }

        return {
            "fill": c["card_alt"],
            "border": c["border"],
            "fg": c["text"],
            "sub": c["muted"],
            "grad": False,
        }

    @staticmethod
    def _chamfer(x1, y1, x2, y2, c):

        return [
            x1 + c, y1, x2 - c, y1, x2, y1 + c,
            x2, y2 - c, x2 - c, y2, x1 + c, y2,
            x1, y2 - c, x1, y1 + c,
        ]

    def _draw(self):

        if self._mb_colors is None:
            return

        w = self.winfo_width()
        h = self.winfo_height()

        if w < 10 or h < 10:
            return

        c = self._mb_colors
        p = self._palette()
        bg = str(self.cget("bg"))

        primary = self._mb_variant == "primary"
        inset = S(3) if primary else S(1)
        ch = max(4, min(S(self._mb_radius), (h - 2 * inset) // 3))

        x1, y1, x2, y2 = inset, inset, w - inset, h - inset

        self.delete("all")

        if p["grad"]:

            stops = [c["grad_a"], c["grad_b"]]

            if self._mb_pressed:
                stops = [blend(s, "#000000", 0.2) for s in stops]
            elif self._mb_hover:
                stops = [blend(s, "#FFFFFF", 0.14) for s in stops]

            count = min(max(int((x2 - x1) // 4), 8), 160)
            seg = (x2 - x1) / count

            for i in range(count):
                self.create_rectangle(
                    x1 + i * seg, y1,
                    x1 + (i + 1) * seg + 1, y2,
                    fill=gradient_color(stops, i / (count - 1)),
                    outline=""
                )

            # Cut the four corners back to the background color.
            for pts in (
                (x1 - 1, y1 - 1, x1 + ch, y1 - 1, x1 - 1, y1 + ch),
                (x2 + 1, y1 - 1, x2 - ch, y1 - 1, x2 + 1, y1 + ch),
                (x1 - 1, y2 + 1, x1 + ch, y2 + 1, x1 - 1, y2 - ch),
                (x2 + 1, y2 + 1, x2 - ch, y2 + 1, x2 + 1, y2 - ch),
            ):
                self.create_polygon(pts, fill=bg, outline=bg)

            # Neon glow rings.
            for offset, t in ((S(2), 0.80), (S(1), 0.55)):

                if self._mb_hover:
                    t -= 0.22

                self.create_polygon(
                    self._chamfer(
                        x1 - offset, y1 - offset,
                        x2 + offset, y2 + offset,
                        ch + offset
                    ),
                    fill="",
                    outline=blend(c["accent"], bg, t)
                )

            self.create_polygon(
                self._chamfer(x1, y1, x2, y2, ch),
                fill="",
                outline=p["border"]
            )

        else:

            self.create_polygon(
                self._chamfer(x1, y1, x2, y2, ch),
                fill=p["fill"],
                outline=p["border"]
            )

        label = self._mb_text

        if self._mb_variant == "running":
            spinner = "◐◓◑◒"[(self._mb_phase // 60) % 4]
            label = spinner + "  " + label

        if self._mb_sub:

            self.create_text(
                w / 2, h / 2 - S(9),
                text=label,
                fill=p["fg"],
                font=self._mb_main_font
            )

            self.create_text(
                w / 2, h / 2 + S(13),
                text=self._mb_sub,
                fill=p["sub"],
                font=(FONT_UI, 8)
            )

        else:

            self.create_text(
                w / 2, h / 2,
                text=label,
                fill=p["fg"],
                font=self._mb_font
            )

        # Animated scan strip for the running state.
        if self._mb_variant == "running":

            left = S(22)
            right = w - S(22)
            y_top = h - S(9)
            y_bot = h - S(6)

            self.create_rectangle(
                left, y_top, right, y_bot,
                fill=c["border"],
                outline=""
            )

            segment = max(S(80), int((right - left) * 0.25))
            span = (right - left) + segment
            start = left - segment + (self._mb_phase % span)

            slices = 12
            slice_w = segment / slices

            for i in range(slices):

                sx1 = max(left, start + i * slice_w)
                sx2 = min(right, start + (i + 1) * slice_w)

                if sx2 > sx1:
                    self.create_rectangle(
                        sx1, y_top, sx2, y_bot,
                        fill=gradient_color(
                            [c["accent2"], c["accent"]],
                            i / (slices - 1)
                        ),
                        outline=""
                    )


class Card(tk.Frame):
    """
    HUD-style section card: outlined badge, title, side tag and a
    gradient divider. Put content inside `card.body`.
    """

    def __init__(self, parent, step, title, tag=""):

        super().__init__(
            parent,
            bd=0,
            highlightthickness=1
        )

        self.header = tk.Frame(self, bd=0)
        self.header.pack(fill="x", padx=S(14), pady=(S(7), S(6)))

        self.badge = tk.Label(
            self.header,
            text=step,
            font=(FONT_UI, 12, "bold"),
            width=2
        )
        self.badge.pack(side="left")

        self.title = tk.Label(
            self.header,
            text=title,
            font=(FONT_DISPLAY, 10, "bold")
        )
        self.title.pack(side="left", padx=(S(8), S(0)))

        self.tag_label = tk.Label(
            self.header,
            text=tag if tag else "",
            font=(FONT_MONO, 8)
        )
        self.tag_label.pack(side="right")

        self.divider = GradientBar(self, height=2)
        self.divider.pack(fill="x")

        self.body = tk.Frame(self, bd=0)
        self.body.pack(fill="both", expand=True)

    def apply_theme(self, c):

        self.configure(
            bg=c["card"],
            highlightbackground=c["border"],
            highlightcolor=c["border"]
        )

        self.header.configure(bg=c["card"])

        self.badge.configure(
            bg=c["card"],
            fg=c["accent"]
        )

        self.title.configure(
            bg=c["card"],
            fg=c["text"]
        )

        self.tag_label.configure(
            bg=c["card"],
            fg=c["muted"]
        )

        self.divider.set_colors(
            [c["accent"], c["accent2"], c["border"]],
            c["card"]
        )

        self.body.configure(bg=c["card"])


# --------------------------------------------------
# MAIN GUI CLASS
# --------------------------------------------------

class SIDHAutomationGUI:

    def __init__(self, root, start_callback=None):

        self.root = root
        self.start_callback = start_callback

        update_scale(root)

        self.selected_file = ""
        self.excel_structure = None
        self.candidates = None

        self.log_queue = queue.Queue()

        self.settings_path = get_settings_path()

        self.theme_preference = "system"
        self.current_theme = None

        self.automation_running = False
        self.validation_running = False
        self.validation_kind = "idle"
        self.pulse_on = False

        self.load_settings()

        self.root.title(APP_NAME)
        self.root.geometry("1050x900")

        self.create_styles()
        self.create_widgets()
        self.apply_theme()
        self.fit_window()

        self.root.after(100, self.process_log_queue)
        self.root.after(700, self.pulse_status)

        if self.theme_preference == "system":
            self.root.after(1500, self.check_system_theme)

    # --------------------------------------------------
    # WINDOW SIZING
    # --------------------------------------------------

    def fit_window(self):
        """
        Size the window so every section is visible, even with
        Windows display scaling (125% / 150%). The minimum size is
        the content's required size, so nothing gets clipped.
        """

        self.root.update_idletasks()

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()

        need_w = self.root.winfo_reqwidth()
        need_h = self.root.winfo_reqheight()

        max_h = max(screen_h - 90, 500)
        max_w = max(screen_w - 40, 700)

        min_w = min(max(need_w, S(820)), max_w)
        min_h = min(need_h, max_h)

        width = min(max(S(1050), min_w), max_w)
        height = min(max(need_h + S(60), min_h), max_h)

        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2 - 20, 0)

        self.root.minsize(min_w, min_h)
        self.root.geometry(
            str(width) + "x" + str(height)
            + "+" + str(x) + "+" + str(y)
        )

    # --------------------------------------------------
    # SETTINGS
    # --------------------------------------------------

    def load_settings(self):

        try:
            if self.settings_path.exists():

                with open(
                    self.settings_path,
                    "r",
                    encoding="utf-8"
                ) as file:

                    settings = json.load(file)

                preference = settings.get("theme", "system")

                if preference in ("system", "light", "dark"):
                    self.theme_preference = preference

        except Exception:
            self.theme_preference = "system"

    def save_settings(self):

        try:
            with open(
                self.settings_path,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    {"theme": self.theme_preference},
                    file,
                    indent=4
                )

        except Exception as error:
            print("Could not save settings:", error)

    def get_active_theme(self):

        if self.theme_preference == "system":
            return get_windows_theme()

        return self.theme_preference

    def check_system_theme(self):

        if self.theme_preference == "system":

            detected_theme = get_windows_theme()

            if detected_theme != self.current_theme:
                self.apply_theme()

        self.root.after(2000, self.check_system_theme)

    # --------------------------------------------------
    # STYLES
    # --------------------------------------------------

    def create_styles(self):

        self.style = ttk.Style()

        try:
            self.style.theme_use("clam")
        except Exception:
            pass

    def configure_styles(self):

        c = self.colors

        self.style.configure(
            ".",
            background=c["background"],
            foreground=c["text"],
            font=(FONT_UI, 10)
        )

        self.style.configure(
            "TFrame",
            background=c["background"]
        )

        self.style.configure(
            "TLabel",
            background=c["background"],
            foreground=c["text"],
            font=(FONT_UI, 10)
        )

        self.style.configure(
            "TEntry",
            fieldbackground=c["input"],
            foreground=c["text"],
            bordercolor=c["border"],
            lightcolor=c["border"],
            darkcolor=c["border"],
            insertcolor=c["text"],
            padding=S(9)
        )

        self.style.map(
            "TEntry",
            fieldbackground=[("readonly", c["input"])],
            foreground=[("readonly", c["text"])],
            bordercolor=[("focus", c["accent"])]
        )

        self.style.configure(
            "TCombobox",
            fieldbackground=c["card"],
            background=c["card_alt"],
            foreground=c["text"],
            bordercolor=c["border"],
            lightcolor=c["border"],
            darkcolor=c["border"],
            arrowcolor=c["accent"],
            padding=S(5)
        )

        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", c["card"])],
            foreground=[("readonly", c["text"])],
            selectbackground=[("readonly", c["card"])],
            selectforeground=[("readonly", c["text"])],
            background=[("active", c["card_alt"])]
        )

        self.root.option_add("*TCombobox*Listbox.background", c["card"])
        self.root.option_add("*TCombobox*Listbox.foreground", c["text"])
        self.root.option_add(
            "*TCombobox*Listbox.selectBackground", c["accent"]
        )
        self.root.option_add(
            "*TCombobox*Listbox.selectForeground", c["badge_text"]
        )

        self.style.configure(
            "Vertical.TScrollbar",
            background=c["card_alt"],
            troughcolor=c["log"],
            bordercolor=c["log"],
            lightcolor=c["card_alt"],
            darkcolor=c["card_alt"],
            arrowcolor=c["accent"]
        )

    # --------------------------------------------------
    # GUI LAYOUT
    # --------------------------------------------------

    def create_widgets(self):

        # Root uses grid so footer stays pinned at the bottom.
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        # Main content area.
        self.main_frame = tk.Frame(self.root, bd=0)

        self.main_frame.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=S(24),
            pady=(S(10), S(0))
        )

        # Only the Activity Monitor row (8) receives extra height.
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(8, weight=1)

        # ---------------- HEADER ----------------

        self.header = tk.Frame(self.main_frame, bd=0)

        self.header.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=(S(0), S(8))
        )

        self.brand_frame = tk.Frame(self.header, bd=0)
        self.brand_frame.pack(side="left")

        self.logo = HexLogo(self.brand_frame, size=62)
        self.logo.pack(side="left", padx=(S(0), S(14)))

        self.brand_text_frame = tk.Frame(
            self.brand_frame,
            bd=0
        )
        self.brand_text_frame.pack(side="left")

        self.title_row = tk.Frame(self.brand_text_frame, bd=0)
        self.title_row.pack(anchor="w")

        self.title_accent = tk.Label(
            self.title_row,
            text="SIDH",
            font=(FONT_DISPLAY, 24, "bold")
        )
        self.title_accent.pack(side="left")

        self.title_label = tk.Label(
            self.title_row,
            text=" AUTOMATION",
            font=(FONT_DISPLAY, 24, "bold")
        )
        self.title_label.pack(side="left")

        self.subtitle_label = tk.Label(
            self.brand_text_frame,
            text="ASSESSMENT INTELLIGENCE SYSTEM",
            font=(FONT_MONO, 9)
        )
        self.subtitle_label.pack(anchor="w")

        self.header_right = tk.Frame(self.header, bd=0)
        self.header_right.pack(side="right", anchor="ne")

        self.system_status = tk.Label(
            self.header_right,
            text="● SYSTEM READY",
            font=(FONT_DISPLAY, 9, "bold"),
            padx=S(12),
            pady=S(4),
            highlightthickness=1
        )
        self.system_status.pack(anchor="e", pady=(S(0), S(8)))

        self.theme_var = tk.StringVar(
            value=self.theme_preference.title()
        )

        self.theme_selector = ttk.Combobox(
            self.header_right,
            textvariable=self.theme_var,
            values=["System", "Light", "Dark"],
            state="readonly",
            width=11
        )
        self.theme_selector.pack(anchor="e")

        self.theme_selector.bind(
            "<<ComboboxSelected>>",
            self.on_theme_selected
        )

        # ---------------- SEPARATOR ----------------

        self.separator = GradientBar(
            self.main_frame,
            height=3
        )

        self.separator.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(S(0), S(8))
        )

        # ---------------- COMMAND CENTER ----------------

        self.command_row = tk.Frame(self.main_frame, bd=0)

        self.command_row.grid(
            row=2,
            column=0,
            sticky="w"
        )

        self.command_marker = tk.Label(
            self.command_row,
            text="▌",
            font=(FONT_DISPLAY, 16, "bold")
        )
        self.command_marker.pack(side="left")

        self.command_title = tk.Label(
            self.command_row,
            text="COMMAND CENTER",
            font=(FONT_DISPLAY, 16, "bold")
        )
        self.command_title.pack(side="left")

        self.command_subtitle = tk.Label(
            self.main_frame,
            text="Configure your result workbook and initialize automation.",
            font=(FONT_UI, 9)
        )

        self.command_subtitle.grid(
            row=3,
            column=0,
            sticky="w",
            pady=(S(0), S(6))
        )

        # ---------------- WORKBOOK CARD ----------------

        self.file_card = Card(
            self.main_frame,
            "▤",
            "WORKBOOK CONFIGURATION",
            "INPUT"
        )

        self.file_card.grid(
            row=4,
            column=0,
            sticky="ew",
            pady=S(5)
        )

        self.file_row = tk.Frame(self.file_card.body, bd=0)
        self.file_row.pack(
            fill="x",
            padx=S(14),
            pady=S(9)
        )

        self.file_path_var = tk.StringVar(
            value="No workbook selected"
        )

        self.file_entry = ttk.Entry(
            self.file_row,
            textvariable=self.file_path_var,
            state="readonly"
        )

        self.file_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(S(0), S(12))
        )

        self.browse_button = ModernButton(
            self.file_row,
            text="▤  BROWSE FILE",
            command=self.browse_file,
            variant="secondary",
            width=170,
            height=40
        )

        self.browse_button.pack(side="right")

        # ---------------- VALIDATION CARD ----------------

        self.validation_card = Card(
            self.main_frame,
            "◈",
            "DATA VALIDATION",
            "DIAGNOSTICS"
        )

        self.validation_card.grid(
            row=5,
            column=0,
            sticky="ew",
            pady=S(5)
        )

        self.validation_row = tk.Frame(
            self.validation_card.body,
            bd=0
        )

        self.validation_row.pack(
            fill="x",
            padx=S(14),
            pady=S(9)
        )

        self.validate_button = ModernButton(
            self.validation_row,
            text="◈  VALIDATE WORKBOOK",
            command=self.validate_excel,
            variant="secondary",
            width=214,
            height=40
        )

        self.validate_button.pack(side="left")

        self.validation_status_var = tk.StringVar(
            value="Waiting for workbook..."
        )

        self.validation_status = tk.Label(
            self.validation_row,
            textvariable=self.validation_status_var,
            font=(FONT_MONO, 10, "bold")
        )

        self.validation_status.pack(
            side="left",
            padx=S(16)
        )

        # ---------------- SUMMARY ----------------

        self.summary_section = tk.Frame(
            self.main_frame,
            bd=0
        )

        self.summary_section.grid(
            row=6,
            column=0,
            sticky="ew",
            pady=S(6)
        )

        self.summary_header = tk.Frame(
            self.summary_section,
            bd=0
        )

        self.summary_header.pack(
            fill="x",
            padx=(S(15), S(0)),
            pady=(S(0), S(6))
        )

        self.summary_badge = tk.Label(
            self.summary_header,
            text="▦",
            font=(FONT_UI, 12, "bold"),
            width=2
        )
        self.summary_badge.pack(side="left")

        self.summary_title = tk.Label(
            self.summary_header,
            text="RESULT ANALYTICS",
            font=(FONT_DISPLAY, 10, "bold")
        )

        self.summary_title.pack(
            side="left",
            padx=(S(8), S(0))
        )

        self.summary_tag = tk.Label(
            self.summary_header,
            text="LIVE METRICS",
            font=(FONT_MONO, 8)
        )

        self.summary_tag.pack(side="right")

        self.summary_grid = tk.Frame(
            self.summary_section,
            bd=0
        )

        self.summary_grid.pack(fill="x")

        summary_items = [
            ("TOTAL CANDIDATES", "total"),
            ("PRESENT", "present"),
            ("INCOMPLETE", "incomplete"),
            ("NO MARKS", "no_marks"),
            ("REVIEW REQUIRED", "review"),
            ("NOS UNITS", "nos"),
        ]

        self.summary_vars = {}
        self.summary_meters = {}
        self.summary_cards = []

        for index, (label, key) in enumerate(summary_items):

            card = tk.Frame(
                self.summary_grid,
                bd=0,
                highlightthickness=1
            )

            card.grid(
                row=0,
                column=index,
                sticky="nsew",
                padx=S(4),
                pady=S(2)
            )

            self.summary_grid.grid_columnconfigure(
                index,
                weight=1,
                uniform="stat"
            )

            inner = tk.Frame(card, bd=0)
            inner.pack(
                fill="both",
                expand=True,
                padx=S(12),
                pady=(S(8), S(10))
            )

            label_widget = tk.Label(
                inner,
                text=label,
                font=(FONT_MONO, 8, "bold"),
                anchor="w"
            )
            label_widget.pack(anchor="w")

            value_var = tk.StringVar(value="--")

            value_widget = tk.Label(
                inner,
                textvariable=value_var,
                font=(FONT_DISPLAY, 24, "bold")
            )
            value_widget.pack(
                anchor="w",
                pady=(S(0), S(4))
            )

            meter = MeterBar(inner, height=5)
            meter.pack(fill="x")

            self.summary_vars[key] = value_var
            self.summary_meters[key] = meter

            self.summary_cards.append(
                (card, inner, label_widget, value_widget, meter, key)
            )

        # ---------------- AUTOMATION CONTROL ----------------

        self.automation_card = Card(
            self.main_frame,
            "▶",
            "AUTOMATION CONTROL",
            "CONTROL"
        )

        self.automation_card.grid(
            row=7,
            column=0,
            sticky="ew",
            pady=S(5)
        )

        self.start_button = ModernButton(
            self.automation_card.body,
            text="▶   START AUTOMATION",
            command=self.start_automation,
            variant="primary",
            width=200,
            height=66,
            radius=14,
            subtext="Validate a workbook to unlock"
        )

        self.start_button.configure(state="disabled")

        self.start_button.pack(
            fill="x",
            padx=S(14),
            pady=S(10)
        )

        # ---------------- ACTIVITY MONITOR ----------------

        self.log_card = Card(
            self.main_frame,
            "◉",
            "LIVE ACTIVITY MONITOR",
            "TELEMETRY"
        )

        self.log_card.grid(
            row=8,
            column=0,
            sticky="nsew",
            pady=(S(5), S(8))
        )

        self.log_container = tk.Frame(
            self.log_card.body,
            bd=0
        )

        self.log_container.pack(
            fill="both",
            expand=True,
            padx=S(12),
            pady=S(10)
        )

        self.log_text = tk.Text(
            self.log_container,
            height=6,
            wrap="word",
            font=(FONT_MONO, 9),
            relief="flat",
            bd=0,
            highlightthickness=0,
            state="disabled",
            padx=S(12),
            pady=S(10),
            spacing1=2,
            spacing3=2
        )

        self.log_scrollbar = ttk.Scrollbar(
            self.log_container,
            orient="vertical",
            command=self.log_text.yview
        )

        self.log_text.configure(
            yscrollcommand=self.log_scrollbar.set
        )

        self.log_text.pack(
            side="left",
            fill="both",
            expand=True
        )

        self.log_scrollbar.pack(
            side="right",
            fill="y"
        )

        # ---------------- FIXED FOOTER ----------------

        self.footer = tk.Frame(
            self.root,
            height=S(42),
            bd=0
        )

        self.footer.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=S(24),
            pady=(S(0), S(8))
        )

        self.footer.grid_propagate(False)

        self.footer_separator = GradientBar(
            self.footer,
            height=2
        )

        self.footer_separator.pack(
            fill="x",
            pady=(S(0), S(8))
        )

        self.footer_text = tk.Label(
            self.footer,
            text=DEVELOPER,
            font=(FONT_MONO, 8)
        )

        self.footer_text.pack(side="left")

        self.version_text = tk.Label(
            self.footer,
            text="VERSION " + APP_VERSION,
            font=(FONT_DISPLAY, 8, "bold")
        )

        self.version_text.pack(side="right")

        self.add_log("SIDH Automation initialized.")
        self.add_log("Select a result workbook to begin.")

    # --------------------------------------------------
    # HELPERS (UI STATE)
    # --------------------------------------------------

    def set_start_state(self, mode):
        """
        mode: "locked" | "ready" | "running"
        """

        if mode == "running":

            self.start_button.configure(
                state="disabled",
                variant="running",
                text="AUTOMATION RUNNING",
                subtext="Chrome session is active"
            )

        elif mode == "ready":

            self.start_button.configure(
                state="normal",
                variant="primary",
                text="▶   START AUTOMATION",
                subtext="Launches Chrome on the SIDH portal"
            )

        else:

            self.start_button.configure(
                state="disabled",
                variant="primary",
                text="▶   START AUTOMATION",
                subtext="Validate a workbook to unlock"
            )

    def validation_color(self):

        c = self.colors

        return {
            "idle": c["muted"],
            "running": c["warning"],
            "success": c["success"],
            "error": c["danger"],
        }.get(self.validation_kind, c["muted"])

    def set_validation_status(self, text, kind="idle"):

        self.validation_kind = kind
        self.validation_status_var.set(text)

        if hasattr(self, "colors"):
            self.validation_status.configure(
                fg=self.validation_color()
            )

    def pulse_status(self):
        """Gently pulse the status LED."""

        try:
            c = self.colors
            self.pulse_on = not self.pulse_on

            color = (
                c["success"]
                if self.pulse_on
                else blend(c["success"], c["card"], 0.55)
            )

            self.system_status.configure(fg=color)

        except Exception:
            pass

        self.root.after(700, self.pulse_status)

    def animate_stats(self, summary, step=0):
        """Count the analytics tiles up from zero."""

        steps = 16
        progress = step / steps
        eased = 1 - (1 - progress) ** 3

        total = max(summary.get("total", 1), 1)

        for key, value in summary.items():

            self.summary_vars[key].set(
                str(int(round(value * eased)))
            )

            target = (
                1.0
                if key in ("total", "nos")
                else value / total
            )

            self.summary_meters[key].set_ratio(target * eased)

        if step < steps:
            self.root.after(
                28,
                lambda: self.animate_stats(summary, step + 1)
            )

    # --------------------------------------------------
    # THEME MANAGEMENT
    # --------------------------------------------------

    def on_theme_selected(self, event=None):

        selected = self.theme_var.get().lower()

        if selected not in ("system", "light", "dark"):
            return

        self.theme_preference = selected
        self.save_settings()
        self.apply_theme()

        self.add_log(
            "Appearance changed to " + selected.upper() + " mode."
        )

    def apply_theme(self):

        self.current_theme = self.get_active_theme()
        self.colors = THEMES[self.current_theme]

        c = self.colors

        self.root.configure(bg=c["background"])

        # Main frames
        for widget in (
            self.main_frame,
            self.header,
            self.brand_frame,
            self.brand_text_frame,
            self.title_row,
            self.header_right,
            self.command_row,
            self.summary_section,
            self.summary_header,
            self.summary_grid,
            self.footer,
        ):
            widget.configure(bg=c["background"])

        # Header
        self.logo.set_colors(
            c["accent"],
            c["accent2"],
            blend(c["accent"], c["background"], 0.6),
            c["background"]
        )

        self.title_accent.configure(
            bg=c["background"],
            fg=c["accent"]
        )

        self.title_label.configure(
            bg=c["background"],
            fg=c["text"]
        )

        self.subtitle_label.configure(
            bg=c["background"],
            fg=c["muted"]
        )

        self.system_status.configure(
            bg=c["card"],
            fg=c["success"],
            highlightbackground=c["border"],
            highlightcolor=c["border"]
        )

        self.separator.set_colors(
            [c["accent"], c["accent2"], c["background"]],
            c["background"]
        )

        # Command center
        self.command_marker.configure(
            bg=c["background"],
            fg=c["accent"]
        )

        self.command_title.configure(
            bg=c["background"],
            fg=c["text"]
        )

        self.command_subtitle.configure(
            bg=c["background"],
            fg=c["muted"]
        )

        # Cards
        for card in (
            self.file_card,
            self.validation_card,
            self.automation_card,
            self.log_card,
        ):
            card.apply_theme(c)

        self.file_row.configure(bg=c["card"])
        self.validation_row.configure(bg=c["card"])

        self.validation_status.configure(
            bg=c["card"],
            fg=self.validation_color()
        )

        # Summary header
        self.summary_badge.configure(
            bg=c["background"],
            fg=c["accent"]
        )

        self.summary_title.configure(
            bg=c["background"],
            fg=c["text"]
        )

        self.summary_tag.configure(
            bg=c["background"],
            fg=c["muted"]
        )

        for card, inner, label, value, meter, key in self.summary_cards:

            accent = c["stats"][key]

            card.configure(
                bg=c["card"],
                highlightbackground=c["border"],
                highlightcolor=c["border"]
            )

            inner.configure(bg=c["card"])

            label.configure(
                bg=c["card"],
                fg=c["muted"]
            )

            value.configure(
                bg=c["card"],
                fg=accent
            )

            meter.set_colors(accent, c["border"], c["card"])

        # Buttons
        for button in (
            self.browse_button,
            self.validate_button,
            self.start_button,
        ):
            button.set_colors(c, c["card"])

        # Activity monitor
        self.log_container.configure(bg=c["card"])

        self.log_text.configure(
            bg=c["log"],
            fg=c["text"],
            insertbackground=c["text"],
            selectbackground=c["accent"],
            selectforeground=c["badge_text"]
        )

        self.log_text.tag_configure("time", foreground=c["muted"])
        self.log_text.tag_configure("info", foreground=c["text"])
        self.log_text.tag_configure("success", foreground=c["success"])
        self.log_text.tag_configure("warning", foreground=c["warning"])
        self.log_text.tag_configure("danger", foreground=c["danger"])

        # Footer
        self.footer_separator.set_colors(
            [c["border"], c["accent2"], c["accent"]],
            c["background"]
        )

        self.footer_text.configure(
            bg=c["background"],
            fg=c["muted"]
        )

        self.version_text.configure(
            bg=c["background"],
            fg=c["accent"]
        )

        self.configure_styles()

        self.theme_var.set(
            self.theme_preference.title()
        )

    # --------------------------------------------------
    # ACTIVITY LOG
    # --------------------------------------------------

    def add_log(self, message):

        message = str(message)
        lowered = message.lower()

        if (
            "failed" in lowered
            or "error" in lowered
            or "stopped" in lowered
        ):
            tag = "danger"

        elif (
            lowered.startswith("warning")
            or "manual review" in lowered
        ):
            tag = "warning"

        elif (
            "successful" in lowered
            or "completed" in lowered
            or "initialized" in lowered
        ):
            tag = "success"

        else:
            tag = "info"

        timestamp = datetime.now().strftime("%H:%M:%S")

        self.log_text.configure(state="normal")

        self.log_text.insert(
            "end",
            "[" + timestamp + "]  ",
            "time"
        )

        self.log_text.insert(
            "end",
            "› " + message + "\n",
            tag
        )

        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def thread_safe_log(self, message):

        self.log_queue.put(("LOG", message))

    # --------------------------------------------------
    # EXCEL FILE SELECTION
    # --------------------------------------------------

    def browse_file(self):

        file_path = filedialog.askopenfilename(
            title="Select SIDH Result Workbook",
            filetypes=[
                ("Excel Workbook", "*.xlsx"),
                ("All Files", "*.*")
            ]
        )

        if not file_path:
            return

        self.selected_file = file_path

        self.file_path_var.set(
            os.path.basename(file_path)
        )

        self.excel_structure = None
        self.candidates = None

        self.set_validation_status(
            "Validation required.",
            "idle"
        )

        for variable in self.summary_vars.values():
            variable.set("--")

        for meter in self.summary_meters.values():
            meter.set_ratio(0)

        self.set_start_state("locked")

        self.add_log("New workbook selected.")
        self.add_log("Validate the workbook before starting.")

    # --------------------------------------------------
    # EXCEL VALIDATION
    # --------------------------------------------------

    def validate_excel(self):

        if not self.selected_file:

            messagebox.showwarning(
                "Select Workbook",
                "Please select an Excel workbook first."
            )
            return

        if self.validation_running or self.automation_running:
            return

        self.validation_running = True

        self.validate_button.configure(state="disabled")
        self.set_start_state("locked")

        self.set_validation_status(
            "Validating workbook...",
            "running"
        )

        self.add_log("Excel validation started.")

        worker = threading.Thread(
            target=self.validation_worker,
            daemon=True
        )

        worker.start()

    def validation_worker(self):

        try:

            structure = detect_structure(
                self.selected_file
            )

            candidates = read_candidate_marks(
                self.selected_file,
                structure
            )

            if not candidates:
                raise ValueError(
                    "No candidate records were found."
                )

            counts = {
                "PRESENT": 0,
                "INCOMPLETE": 0,
                "NO_MARKS": 0,
                "REVIEW_REQUIRED": 0
            }

            for candidate in candidates:

                status = candidate.get("status")

                if status not in counts:
                    raise ValueError(
                        "Unexpected candidate status detected."
                    )

                counts[status] += 1

            summary = {
                "total": len(candidates),
                "present": counts["PRESENT"],
                "incomplete": counts["INCOMPLETE"],
                "no_marks": counts["NO_MARKS"],
                "review": counts["REVIEW_REQUIRED"],
                "nos": structure["nos_count"]
            }

            self.log_queue.put((
                "VALIDATION_SUCCESS",
                structure,
                candidates,
                summary
            ))

        except Exception as error:

            self.log_queue.put((
                "VALIDATION_ERROR",
                str(error)
            ))

    def validation_success(
        self,
        structure,
        candidates,
        summary
    ):

        self.validation_running = False

        self.excel_structure = structure
        self.candidates = candidates

        self.animate_stats(summary)

        self.set_validation_status(
            "Validation completed successfully.",
            "success"
        )

        self.validate_button.configure(state="normal")

        self.set_start_state("ready")

        self.add_log("Excel validation successful.")
        self.add_log(
            "Candidates: " + str(summary["total"])
        )
        self.add_log(
            "NOS units detected: " + str(summary["nos"])
        )
        self.add_log(
            "Present: " + str(summary["present"])
            + " | No marks: " + str(summary["no_marks"])
        )
        self.add_log(
            "Review required: " + str(summary["review"])
        )

        if (
            summary["review"] > 0
            or summary["incomplete"] > 0
        ):

            self.add_log(
                "Warning: Some records need manual review."
            )

            messagebox.showwarning(
                "Review Required",
                "Some candidates have incomplete or invalid marks.\n\n"
                "Review those records before live processing."
            )

        else:

            messagebox.showinfo(
                "Validation Successful",
                "Workbook validated successfully."
            )

    def validation_error(self, error):

        self.validation_running = False

        self.validate_button.configure(state="normal")
        self.set_start_state("locked")

        self.set_validation_status(
            "Validation failed.",
            "error"
        )

        self.add_log("Excel validation failed.")

        messagebox.showerror(
            "Validation Error",
            str(error)
        )

    # --------------------------------------------------
    # AUTOMATION
    # --------------------------------------------------

    def show_usage_notice(self):
        """Show mandatory operating instructions before starting automation."""

        c = self.colors
        dialog = tk.Toplevel(self.root)
        dialog.title("Before You Start - SIDH Automation")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        dialog.configure(bg=c["background"])

        width = S(590)
        height = S(590)
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        dialog.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")

        outer = tk.Frame(dialog, bg=c["background"], padx=S(22), pady=S(18))
        outer.pack(fill="both", expand=True)

        heading = tk.Label(
            outer,
            text="IMPORTANT OPERATING INSTRUCTIONS",
            bg=c["background"], fg=c["accent"],
            font=(FONT_DISPLAY, 15, "bold"), anchor="w"
        )
        heading.pack(fill="x", pady=(0, S(5)))

        subtitle = tk.Label(
            outer,
            text="Read carefully before starting a live marks-entry session.",
            bg=c["background"], fg=c["muted"],
            font=(FONT_UI, 9), anchor="w"
        )
        subtitle.pack(fill="x", pady=(0, S(14)))

        instructions = [
            ("01", "Start Chrome through SIDH Automation and log in to the SIDH portal."),
            ("02", "Open the required candidate's marks-entry page before processing."),
            ("03", "IMPORTANT: Keep that candidate marks page as the active Chrome tab/window. Do not switch to another Chrome tab, window, or candidate while automation is working."),
            ("04", "Do not close Chrome or the candidate marks page during processing."),
            ("05", "After marks are filled, carefully verify every field."),
            ("06", "Save/submit the candidate manually. The application does not save or submit marks."),
            ("07", "After completing the current candidate, open the next candidate's marks page and wait for automation to detect it."),
        ]

        for number, message in instructions:
            row = tk.Frame(outer, bg=c["card"], highlightthickness=1,
                           highlightbackground=c["border"], padx=S(10), pady=S(7))
            row.pack(fill="x", pady=S(3))

            badge = tk.Label(
                row, text=number, width=3,
                bg=c["card_alt"], fg=c["accent"],
                font=(FONT_MONO, 9, "bold")
            )
            badge.pack(side="left", anchor="n", padx=(0, S(9)))

            label = tk.Label(
                row, text=message, justify="left", anchor="w", wraplength=S(475),
                bg=c["card"], fg=c["text"], font=(FONT_UI, 9)
            )
            label.pack(side="left", fill="x", expand=True)

        warning = tk.Label(
            outer,
            text="WARNING: Switching Chrome tabs/windows during processing may cause marks to be entered on the wrong page or prevent correct operation.",
            bg=c["card_alt"], fg=c["warning"],
            font=(FONT_UI, 9, "bold"), justify="left", wraplength=S(520),
            padx=S(10), pady=S(9)
        )
        warning.pack(fill="x", pady=(S(9), S(8)))

        accepted = tk.BooleanVar(value=False)
        check = tk.Checkbutton(
            outer,
            text="I have read and understood these instructions.",
            variable=accepted,
            onvalue=True, offvalue=False,
            bg=c["background"], fg=c["text"],
            activebackground=c["background"], activeforeground=c["text"],
            selectcolor=c["input"], font=(FONT_UI, 9),
            cursor="hand2"
        )
        check.pack(anchor="w", pady=(S(2), S(10)))

        result = {"accepted": False}

        buttons = tk.Frame(outer, bg=c["background"])
        buttons.pack(fill="x")

        def continue_start():
            if not accepted.get():
                messagebox.showwarning(
                    "Confirmation Required",
                    "Please confirm that you have read the instructions.",
                    parent=dialog
                )
                return
            result["accepted"] = True
            dialog.destroy()

        def cancel_start():
            dialog.destroy()

        cancel_button = ModernButton(
            buttons, text="CANCEL", command=cancel_start,
            variant="secondary", width=125, height=42
        )
        cancel_button.pack(side="right", padx=(S(8), 0))
        cancel_button.set_colors(c, c["background"])

        continue_button = ModernButton(
            buttons, text="I UNDERSTAND - CONTINUE", command=continue_start,
            variant="primary", width=235, height=42
        )
        continue_button.pack(side="right")
        continue_button.set_colors(c, c["background"])

        dialog.protocol("WM_DELETE_WINDOW", cancel_start)
        dialog.grab_set()
        dialog.focus_force()
        self.root.wait_window(dialog)
        return result["accepted"]

    def start_automation(self):

        if (
            not self.selected_file
            or self.excel_structure is None
            or self.candidates is None
        ):

            messagebox.showwarning(
                "Validation Required",
                "Please validate the workbook first."
            )
            return

        if self.start_callback is None:

            messagebox.showerror(
                "Automation Not Connected",
                "The automation callback is missing."
            )
            return

        if self.automation_running:
            return

        if not self.show_usage_notice():
            self.add_log("Automation start cancelled at the instruction notice.")
            return

        self.automation_running = True

        self.set_start_state("running")

        self.browse_button.configure(state="disabled")
        self.validate_button.configure(state="disabled")

        self.system_status.configure(
            text="● AUTOMATION ACTIVE",
            fg=self.colors["success"]
        )

        self.add_log("Automation initialization started.")

        worker = threading.Thread(
            target=self.automation_worker,
            daemon=True
        )

        worker.start()

    def automation_worker(self):

        try:

            self.start_callback(
                self.selected_file,
                self.excel_structure,
                self.candidates,
                self.thread_safe_log
            )

            self.log_queue.put((
                "AUTOMATION_FINISHED",
                "Automation process ended."
            ))

        except Exception as error:

            self.log_queue.put((
                "AUTOMATION_ERROR",
                str(error)
            ))

    # --------------------------------------------------
    # QUEUE HANDLER
    # --------------------------------------------------

    def process_log_queue(self):

        try:

            while True:

                item = self.log_queue.get_nowait()
                event = item[0]

                if event == "VALIDATION_SUCCESS":

                    self.validation_success(
                        item[1],
                        item[2],
                        item[3]
                    )

                elif event == "VALIDATION_ERROR":

                    self.validation_error(item[1])

                elif event == "LOG":

                    self.add_log(item[1])

                elif event == "AUTOMATION_ERROR":

                    self.add_log(
                        "Automation stopped due to an error."
                    )

                    self.reset_start_button()

                    messagebox.showerror(
                        "Automation Error",
                        item[1]
                    )

                elif event == "AUTOMATION_FINISHED":

                    self.add_log(item[1])
                    self.reset_start_button()

        except queue.Empty:
            pass

        self.root.after(
            100,
            self.process_log_queue
        )

    def reset_start_button(self):

        self.automation_running = False

        self.set_start_state("ready")

        self.browse_button.configure(state="normal")
        self.validate_button.configure(state="normal")

        self.system_status.configure(
            text="● SYSTEM READY",
            fg=self.colors["success"]
        )


# --------------------------------------------------
# APPLICATION ENTRY POINT
# --------------------------------------------------

def run_gui(start_callback=None):

    enable_dpi_awareness()

    root = tk.Tk()

    SIDHAutomationGUI(
        root,
        start_callback
    )

    root.mainloop()