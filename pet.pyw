"""Desktop cat. Click to pet, drag to carry, double-click to jump, right-click for a corner nap.
Side buttons: front (G5) jumps, back (G4) zoomies. Middle click: blep. Scroll: stroke.
The icon beside the clock turns the cat on and off and holds the menu."""
import ctypes
import json
import math
import os
import queue
import random
import subprocess
import sys
import time
import tkinter as tk
import traceback
from ctypes import wintypes
from pathlib import Path

import numpy as np
from PIL import Image, ImageTk

import tray

HERE = Path(__file__).resolve().parent
KEY = (1, 2, 3)                      # this colour is see-through and click-through
KEY_HEX = "#010203"
SIZES = {"Small": 80, "Medium": 120, "Large": 170}   # sitting height in pixels
FPS = {"walk": 7, "run": 12, "sit": 1.2, "happy": 5, "sleep": 1.3}
GRAVITY = 2600
user32 = ctypes.windll.user32

HEART = [".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."]
ZED = ["#####", "...#.", "..#..", ".#...", "#####"]


def work_area():
    """The main screen minus the taskbar."""
    r = wintypes.RECT()
    user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def icon(rows, colour, px):
    a = np.array([[c == "#" for c in r] for r in rows])
    im = np.zeros((*a.shape, 4), np.uint8)
    im[a] = (*colour, 255)
    return Image.fromarray(im).resize((a.shape[1] * px, a.shape[0] * px), Image.Resampling.NEAREST)


SHORTCUT = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Desktop Cat.lnk"


def autostart(on):
    """Add or remove the shortcut that Windows opens at sign-in."""
    if not on:
        SHORTCUT.unlink(missing_ok=True)
        return
    env = dict(os.environ, CAT_LNK=str(SHORTCUT), CAT_DIR=str(HERE),
               CAT_EXE=str(Path(sys.executable).with_name("pythonw.exe")))
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:CAT_LNK);"
                    "$s.TargetPath=$env:CAT_EXE;"
                    "$s.Arguments='\"'+$env:CAT_DIR+'\\pet.pyw\" --startup';"
                    "$s.WorkingDirectory=$env:CAT_DIR;$s.Save()"],
                   env=env, check=True, creationflags=subprocess.CREATE_NO_WINDOW)


class Pet:
    def __init__(self):
        self.cfg_path = HERE / "settings.json"
        self.cfg = {"size": "Medium", "follow": False, "on": True}
        try:
            self.cfg.update(json.loads(self.cfg_path.read_text()))
        except (OSError, ValueError):
            pass
        if self.cfg["size"] not in SIZES:
            self.cfg["size"] = "Medium"
        self.root = tk.Tk()
        self.root.report_callback_exception = lambda *e: log(e)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True, "-transparentcolor", KEY_HEX)
        self.label = tk.Label(self.root, bg=KEY_HEX, bd=0, highlightthickness=0, cursor="hand2")
        self.label.pack()
        self.area = work_area()
        self.load()
        self.x = (self.area[0] + self.area[2]) / 2
        self.y = self.area[1] - 10.0    # drops in from the top
        self.vx = self.vy = 0.0
        self.face = 1
        self.state, self.until, self.target = "fall", math.inf, None
        self.t0 = self.last = self.last_area = time.perf_counter()
        self.press = None
        self.nap = False                # sent to the corner to sleep
        self.zoom = []                  # places still to dash to
        self.todo = queue.Queue()       # clicks from the tray icon
        self.tray = None
        self.bits = []                  # floating hearts and z's: [icon, x, y, born]
        self.next_bit = 0.0
        self.shown = None
        self.label.bind("<ButtonPress-1>", self.on_press)
        self.label.bind("<B1-Motion>", self.on_drag)
        self.label.bind("<ButtonRelease-1>", self.on_release)
        self.label.bind("<Double-Button-1>", self.on_double)
        self.label.bind("<Button-3>", self.on_nap)
        self.label.bind("<Button-5>", self.on_double)    # G5 / "forward"
        self.label.bind("<Button-4>", self.on_zoomies)   # G4 / "back"
        self.label.bind("<Button-2>", self.on_blep)
        self.label.bind("<MouseWheel>", self.on_stroke)
        self.tick()

    # ---------- pictures ----------
    def load(self):
        h = SIZES[self.cfg["size"]]
        k = h / 256                     # the importer stores a sitting cat 256px tall
        self.frames = {}
        mine = HERE / "my_cat"           # made by setup_cat.pyw; otherwise the built-in cat
        folder = mine if len(list(mine.glob("*_?.png"))) == 20 else HERE / "default_cat"
        for name in FPS:
            for i in range(4):
                im = Image.open(folder / f"{name}_{i}.png").convert("RGBA")
                im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.LANCZOS)
                a = np.array(im)
                a[..., 3] = np.where(a[..., 3] > 127, 255, 0)  # Windows needs hard edges here
                im = Image.fromarray(a)
                self.frames[name, i, 1] = im
                self.frames[name, i, -1] = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        w, fh = self.frames["sit", 0, 1].size
        self.head = round(h * .45)      # room above for hearts
        self.w, self.h = w, fh + self.head
        px = max(2, h // 45)
        self.icons = {"heart": icon(HEART, (235, 90, 110), px), "z": icon(ZED, (190, 205, 255), px)}
        self.sit_h = h
        self.shown = None

    def draw(self, now):
        name = {"fall": "run", "held": "run"}.get(self.state, self.state)
        if self.state == "blep":
            name, i = "sit", 3          # the tongue-out pose
        elif self.state in ("fall", "held"):
            i = 0                       # stretched out, like a leap
        else:
            i = int((now - self.t0) * FPS[name]) % 4
        bits = tuple((b[0], round(b[1]), round(b[2] - (now - b[3]) * 32)) for b in self.bits)
        key = (name, i, self.face, bits)
        if key != self.shown:
            self.shown = key
            im = Image.new("RGB", (self.w, self.h), KEY)
            f = self.frames[name, i, self.face]
            im.paste(f, (0, self.head), f)
            for b, bx, by in bits:
                im.paste(self.icons[b], (bx, by), self.icons[b])
            self.photo = ImageTk.PhotoImage(im)
            self.label.configure(image=self.photo)
        self.root.geometry(f"{self.w}x{self.h}+{round(self.x - self.w / 2)}+{round(self.y - self.h)}")

    # ---------- behaviour ----------
    def go(self, state, secs=math.inf):
        self.state, self.t0 = state, time.perf_counter()
        self.until = self.t0 + secs
        self.target = None

    def jump(self, vx=None):
        self.go("fall")
        self.vy = -random.uniform(900, 1150)
        self.vx = self.face * random.uniform(200, 420) if vx is None else vx

    def decide(self):
        lo, hi = self.area[0] + self.w / 2, self.area[2] - self.w / 2
        what = random.choices(["walk", "run", "jump", "sit", "sleep"], [38, 14, 10, 28, 10])[0]
        if what == "jump":
            self.jump()
        elif what in ("walk", "run"):
            self.go(what)
            self.target = random.uniform(lo, hi)
        else:
            self.go(what, random.uniform(15, 40) if what == "sleep" else random.uniform(3, 9))

    def step(self, now, dt):
        if now - self.last_area > 2:
            self.last_area, self.area = now, work_area()
            self.root.attributes("-topmost", True)
        left, floor = self.area[0] + self.w / 2, self.area[3]
        right = self.area[2] - self.w / 2
        if self.state == "held":
            return
        if self.state == "fall":
            self.vy += GRAVITY * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.x < left or self.x > right:
                self.vx = -self.vx * .5
            if abs(self.vx) > 30:
                self.face = 1 if self.vx > 0 else -1
            if self.y >= floor:
                self.y, self.vx, self.vy = floor, 0, 0
                self.go("sit", random.uniform(1, 3))
            self.x = min(max(self.x, left), right)
            return
        self.x = min(max(self.x, left), right)
        if abs(self.y - floor) > 1:      # the taskbar moved or hid
            if self.y < floor:
                self.vx = self.vy = 0
                self.go("fall")
                return
            self.y = floor
        if self.nap:
            if self.state != "sleep":
                if self.state != "run":
                    self.go("run")
                self.target = right         # the nap spot: above the clock
                if abs(self.x - right) < 2:
                    self.go("sleep")        # until someone wakes it
                    self.face = -1
            else:
                self.x = right              # stay tucked in if the size changes
        elif self.zoom:
            if abs(self.x - min(max(self.zoom[0], left), right)) < 2:
                self.zoom.pop(0)
            if self.zoom:
                if self.state != "run":
                    self.go("run")
                self.target = min(max(self.zoom[0], left), right)
        elif self.cfg["follow"] and self.state in ("sit", "walk", "run"):
            mx = min(max(self.root.winfo_pointerx(), left), right)
            gap = abs(mx - self.x)
            if gap > self.w * (.8 if self.state == "sit" else .4):
                want = "run" if gap > 500 or self.state == "run" else "walk"  # finish a run running
                if self.state != want:
                    self.go(want)
                self.target = mx
            elif self.state != "sit":
                self.go("sit")
        if self.state in ("walk", "run") and self.target is not None:
            speed = self.sit_h * (.75 if self.state == "walk" else 4.5 if self.zoom else 2.8) * dt
            gap = self.target - self.x
            if abs(gap) <= speed:
                self.x = self.target
                self.go("sit", random.uniform(2, 7))
            else:
                self.face = 1 if gap > 0 else -1
                self.x += self.face * speed
        elif now > self.until:
            self.decide()

    def tick(self):
        while not self.todo.empty():
            if self.act(self.todo.get()) == "quit":
                return
        now = time.perf_counter()
        if not self.cfg["on"]:
            self.last = now
            self.root.after(150, self.tick)
            return
        dt, self.last = min(now - self.last, .05), now
        self.step(now, dt)
        self.bits = [b for b in self.bits if now - b[3] < 1.3]
        quiet = self.nap and now - self.t0 > 6      # no drifting z's while you work
        if now > self.next_bit and self.state in ("happy", "sleep") and not quiet:
            self.next_bit = now + (.35 if self.state == "happy" else 1.4)
            spot = .5 + self.face * (.1 if self.state == "happy" else .25)
            y = self.head if self.state == "happy" else self.h - self.sit_h * .55
            self.bits.append(["heart" if self.state == "happy" else "z",
                              self.w * spot + random.uniform(-.12, .12) * self.w, y, now])
        self.draw(now)
        # Tk positions are whole pixels, so 30 updates a second is plenty
        self.root.after(33, self.tick)

    # ---------- mouse ----------
    def on_press(self, e):
        self.press = (e.x_root, e.y_root, e.x_root - self.x, e.y_root - self.y)
        self.trail = [(time.perf_counter(), e.x_root, e.y_root)]

    def on_drag(self, e):
        if not self.press:
            return
        if self.state != "held":
            if math.hypot(e.x_root - self.press[0], e.y_root - self.press[1]) < 6:
                return
            self.nap, self.zoom = False, []
            self.go("held")
        self.x, self.y = e.x_root - self.press[2], e.y_root - self.press[3]
        self.trail = self.trail[-5:] + [(time.perf_counter(), e.x_root, e.y_root)]

    def on_release(self, e):
        if not self.press:
            return
        self.press = None
        if self.state == "held":
            t, x, y = self.trail[0]
            dt = max(time.perf_counter() - t, .02)
            self.go("fall")             # let go while moving and it gets a toss
            self.vx = max(-1200, min(1200, (e.x_root - x) / dt))
            self.vy = max(-1200, min(600, (e.y_root - y) / dt))
        elif self.state != "fall":
            self.nap, self.zoom = False, []
            self.go("happy", 2.5)

    def on_double(self, e):
        if self.state in ("fall", "held"):
            return
        self.press = None
        self.nap, self.zoom = False, []
        self.jump()

    def on_zoomies(self, e):
        """Tear across the screen and back."""
        if self.state in ("fall", "held"):
            return
        self.press = None
        self.nap = False
        ends = [self.area[0], self.area[2]]
        if self.x > sum(ends) / 2:
            ends.reverse()
        self.zoom = [ends[1], ends[0], self.x]

    def on_blep(self, e):
        if self.state not in ("fall", "held"):
            self.press = None
            self.nap, self.zoom = False, []
            self.go("blep", 4)

    def on_stroke(self, e):
        """Scrolling strokes the cat. It never ends a nap."""
        now = time.perf_counter()
        if self.state in ("fall", "held"):
            return
        if not self.nap:
            self.zoom = []
            if self.state == "happy":
                self.until = now + 1.5
            else:
                self.go("happy", 1.5)
        if len(self.bits) < 8:
            top = self.h - self.sit_h * .6 if self.state == "sleep" else self.head
            self.bits.append(["heart", self.w * random.uniform(.35, .7), top, now])

    def on_nap(self, e=None):
        """Right-click: off to the corner above the clock to sleep. Again: wake up."""
        if self.state == "held":
            return
        self.nap, self.zoom = not self.nap, []
        if not self.nap and self.state != "fall":
            self.go("sit", 3)

    # ---------- tray icon ----------
    def menu(self):
        on = self.cfg["on"]
        return [("Turn off\tCtrl+Alt+C" if on else "Turn on\tCtrl+Alt+C", "toggle", False),
                ("Wake up" if self.nap else "Nap in the corner", "nap", False),
                ("Follow my mouse", "follow", self.cfg["follow"]), None,
                *((f"{n} size", "size " + n, n == self.cfg["size"]) for n in SIZES), None,
                ("Start with Windows", "startup", SHORTCUT.exists()), ("Quit", "quit", False)]

    def act(self, what):
        if what == "quit":
            if self.tray:
                self.tray.remove()
            self.root.destroy()
        elif what in ("toggle", "show"):
            on = what == "show" or not self.cfg["on"]
            self.save(on=on)
            if on:
                self.root.deiconify()
                self.root.attributes("-topmost", True)
            else:
                self.press = None
                if self.state == "held":
                    self.go("fall")
                self.root.withdraw()
        elif what == "nap":
            self.on_nap()
        elif what == "follow":
            self.save(follow=not self.cfg["follow"])
        elif what.startswith("size "):
            self.save(size=what[5:])
        elif what == "startup":
            autostart(not SHORTCUT.exists())
        return what

    def save(self, **kw):
        self.cfg.update(kw)
        self.cfg_path.write_text(json.dumps(self.cfg))
        if "size" in kw:
            self.load()
        if "follow" in kw:
            self.nap = False
            if self.state != "fall":
                self.go("sit", 1)


def log(exc):
    with open(HERE / "pet_error.log", "a", encoding="utf-8") as f:
        f.write(time.ctime() + "\n" + "".join(traceback.format_exception(*exc)) + "\n")


if __name__ == "__main__":
    if "--autostart" in sys.argv:
        autostart(True)
        sys.exit()
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype, k32.CloseHandle.argtypes = wintypes.HANDLE, [wintypes.HANDLE]
    mutex = k32.CreateMutexW(None, False, "DesktopCatPet")
    if ctypes.get_last_error() == 183:
        if "--restart" not in sys.argv:
            tray.show_running_cat()     # already running: just turn it on
            sys.exit()
        tray.quit_running_cat()         # make room for the newly made cat
        for _ in range(50):
            k32.CloseHandle(mutex)
            time.sleep(.1)
            mutex = k32.CreateMutexW(None, False, "DesktopCatPet")
            if ctypes.get_last_error() != 183:
                break
        else:
            sys.exit()
    try:
        if SHORTCUT.exists():
            autostart(True)             # keeps working if this folder was moved
        pet = Pet()
        if "--startup" in sys.argv and not pet.cfg["on"]:
            pet.root.withdraw()         # it was left off, so it stays off
        else:
            pet.save(on=True)
        ico = HERE / "cat.ico"
        face = pet.frames["sit", 0, 1]
        face = face.crop(face.getbbox())
        face.crop((face.width - round(face.height * .62), 0, face.width, round(face.height * .55))).resize(
            (64, 64), Image.Resampling.LANCZOS).save(ico, sizes=[(16, 16), (24, 24), (32, 32), (64, 64)])
        pet.tray = tray.Tray(ico, pet.todo.put, pet.menu)
        pet.root.mainloop()
    except Exception:
        log(sys.exc_info())
        raise
