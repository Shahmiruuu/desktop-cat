"""The cat's icon beside the clock: click for on/off, right-click for the menu. Ctrl+Alt+C also toggles."""
import ctypes
import threading
from ctypes import wintypes as w

u, k, sh = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "kernel32", "shell32"))
LRESULT = ctypes.c_ssize_t
PROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
CLASS = "DesktopCatTray"
MSG_ICON, MSG_SHOW, MSG_QUIT = 0x8001, 0x8002, 0x8003


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", PROC), ("a", ctypes.c_int), ("b", ctypes.c_int),
                ("inst", w.HINSTANCE), ("icon", w.HICON), ("cursor", w.HANDLE), ("brush", w.HBRUSH),
                ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


class NOTIFY(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("hwnd", w.HWND), ("id", w.UINT), ("flags", w.UINT), ("msg", w.UINT),
                ("icon", w.HICON), ("tip", w.WCHAR * 128), ("state", w.DWORD), ("mask", w.DWORD),
                ("info", w.WCHAR * 256), ("ver", w.UINT), ("title", w.WCHAR * 64), ("iflags", w.DWORD),
                ("guid", ctypes.c_byte * 16), ("balloon", w.HICON)]


for f, res, args in (
        (u.DefWindowProcW, LRESULT, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]),
        (u.CreateWindowExW, w.HWND, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4
         + [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]),
        (u.LoadImageW, w.HANDLE, [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]),
        (u.FindWindowW, w.HWND, [w.LPCWSTR, w.LPCWSTR]),
        (u.PostMessageW, w.BOOL, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]),
        (u.SetForegroundWindow, w.BOOL, [w.HWND]),
        (u.RegisterHotKey, w.BOOL, [w.HWND, ctypes.c_int, w.UINT, w.UINT]),
        (u.CreatePopupMenu, w.HMENU, []),
        (u.AppendMenuW, w.BOOL, [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]),
        (u.TrackPopupMenu, ctypes.c_int, [w.HMENU, w.UINT] + [ctypes.c_int] * 3 + [w.HWND, w.LPVOID]),
        (u.DestroyMenu, w.BOOL, [w.HMENU]),
        (sh.Shell_NotifyIconW, w.BOOL, [w.DWORD, ctypes.POINTER(NOTIFY)]),
        (k.GetModuleHandleW, w.HMODULE, [w.LPCWSTR])):
    f.restype, f.argtypes = res, args


def show_running_cat():
    h = u.FindWindowW(CLASS, None)
    if h:
        u.PostMessageW(h, MSG_SHOW, 0, 0)


def quit_running_cat():
    h = u.FindWindowW(CLASS, None)
    if h:
        u.PostMessageW(h, MSG_QUIT, 0, 0)


class Tray:
    """send(action) is called on the tray thread; menu() returns [(label, action, ticked)] or None for a line."""

    def __init__(self, ico, send, menu):
        self.ico, self.send, self.menu, self.note, self.hotkey = str(ico), send, menu, None, False
        self.ready = threading.Event()
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        inst = k.GetModuleHandleW(None)
        self.proc = PROC(self.handle)       # keep a reference, or Windows calls freed memory
        wc = WNDCLASS(proc=self.proc, inst=inst, name=CLASS)
        u.RegisterClassW(ctypes.byref(wc))
        self.taskbar_made = u.RegisterWindowMessageW("TaskbarCreated")
        self.hwnd = u.CreateWindowExW(0, CLASS, "Desktop Cat", 0, 0, 0, 0, 0, None, None, inst, None)
        n = NOTIFY(hwnd=self.hwnd, id=1, flags=7, msg=MSG_ICON, tip="Cat on/off (right-click for menu)",
                   icon=u.LoadImageW(None, self.ico, 1, 0, 0, 0x50))
        n.size = ctypes.sizeof(n)
        self.note = n
        self.added = bool(sh.Shell_NotifyIconW(0, n))
        self.hotkey = bool(u.RegisterHotKey(self.hwnd, 1, 0x4003, ord("C")))   # Ctrl+Alt+C
        self.ready.set()
        m = w.MSG()
        while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            u.DispatchMessageW(ctypes.byref(m))

    def handle(self, h, msg, wp, lp):
        if msg == MSG_ICON and lp == 0x0202:
            self.send("toggle")
        elif msg == MSG_ICON and lp == 0x0205:
            self.popup()
        elif msg == 0x0312:
            self.send("toggle")
        elif msg == MSG_SHOW:
            self.send("show")
        elif msg == MSG_QUIT:
            self.send("quit")
        elif self.note and msg == self.taskbar_made:   # Explorer started late or restarted
            sh.Shell_NotifyIconW(0, self.note)
        else:
            return u.DefWindowProcW(h, msg, wp, lp)
        return 0

    def popup(self):
        m, acts = u.CreatePopupMenu(), []
        for item in self.menu():
            if item is None:
                u.AppendMenuW(m, 0x800, 0, None)
            else:
                acts.append(item[1])
                u.AppendMenuW(m, 8 if item[2] else 0, len(acts), item[0])
        p = w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        u.SetForegroundWindow(self.hwnd)               # so clicking elsewhere closes it
        got = u.TrackPopupMenu(m, 0x180, p.x, p.y, 0, self.hwnd, None)
        u.DestroyMenu(m)
        if got:
            self.send(acts[got - 1])

    def remove(self):
        if self.note:
            sh.Shell_NotifyIconW(2, self.note)
