# winui.py — مكتبة UI لـWindows runner (مكيّفة من preview0110-work/common0110.py).
# إحداثيات مرجعية من جلسة جهاز 1920x1080 مكبّرة؛ تُقاس على مستطيل النافذة الفعلي
# على الـrunner (تصغير/تكبير نسبي) وتُسجَّل، فلا نقر أعمى بمقاس مختلف تمامًا.
# لا مفاتيح حقيقية هنا؛ الحافظة تُقرأ/تُكتب بـCF_UNICODETEXT مباشرة (عربي سليم).
import ctypes, os, subprocess, time
from ctypes import wintypes

u = ctypes.windll.user32
k32 = ctypes.windll.kernel32
u.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                          wintypes.DWORD, ctypes.c_void_p]
u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
u.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_void_p]
# Pointer-sized handles must not go through ctypes' default int conversion
# (64-bit clipboard/global handles overflowed as "argument 2").
u.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
u.SetClipboardData.restype = ctypes.c_void_p
u.GetClipboardData.argtypes = [wintypes.UINT]
u.GetClipboardData.restype = ctypes.c_void_p
u.OpenClipboard.argtypes = [ctypes.c_void_p]
k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
k32.GlobalAlloc.restype = ctypes.c_void_p
u.PostMessageW.argtypes = [ctypes.c_void_p, wintypes.UINT,
                           ctypes.c_void_p, ctypes.c_void_p]
u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u.IsWindowVisible.argtypes = [ctypes.c_void_p]
u.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
u.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
u.GetDpiForWindow.argtypes = [ctypes.c_void_p]

# مرجع 1920x1080 (common0110/common019 + سكربتات 017/018)
COORDS = {
    "settings_gear": (60, 1000), "composer": (900, 865), "composer_hero": (1100, 500),
    "send": (1530, 900), "send_hero": (1528, 504), "new_session": (140, 102),
    "composer_model_chip": (1400, 900), "composer_menu_search": (1390, 425),
    "folder_picker_btn": (253, 276), "edit_first": (1150, 303),
    "tab_account": (650, 222), "tab_general": (650, 265), "tab_models": (650, 308),
    "tab_presets": (650, 352), "tab_remote": (650, 395), "tab_language": (650, 438),
    "tab_services": (650, 482), "tab_about": (650, 526),
    "picker_select_btn": (1325, 840), "settings_close_x": (1340, 155),
    "plus_copy_btn": (870, 646), "edit_name_field": (1070, 368),
    "edit_search_field": (1050, 519), "eye_toggle": (1313, 481),
}
VK = {"tab": 0x09, "enter": 0x0D, "esc": 0x1B, "space": 0x20, "left": 0x25,
      "up": 0x26, "right": 0x27, "down": 0x28, "home": 0x24, "end": 0x23,
      "back": 0x08, "del": 0x2E, "a": 0x41, "c": 0x43, "v": 0x56, "x": 0x58, "l": 0x4C}
REF_W, REF_H = 1920, 1080

_shotdir = None
_log = print


def init(shotdir, log=print):
    global _shotdir, _log
    _shotdir, _log = shotdir, log
    os.makedirs(shotdir, exist_ok=True)


def find(title="ONYX CODE"):
    wins = []
    cb_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            if n > 0:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, b, n + 1)
                if b.value == title:
                    wins.append(h)
        return True

    u.EnumWindows(cb_type(cb), 0)
    return wins


def window_rect(h=None):
    h = h or (find()[0] if find() else None)
    if not h:
        return None
    r = wintypes.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def screen_size():
    return (u.GetSystemMetrics(0), u.GetSystemMetrics(1))


def front(maximize=True):
    wins = find()
    if not wins:
        return None
    h = wins[0]
    u.ShowWindow(h, 3 if maximize else 1)  # SW_MAXIMIZE / SW_SHOWNORMAL
    u.SetForegroundWindow(h)
    time.sleep(1.0)
    _log(f"window rect={window_rect(h)} screen={screen_size()}")
    return h


def scale_xy(x, y):
    """حوّل إحداثي مرجع 1920x1080 إلى مستطيل النافذة الحالي."""
    rect = window_rect()
    if not rect:
        return int(x), int(y)
    left, top, right, bottom = rect
    w, h = max(right - left, 1), max(bottom - top, 1)
    # Calibrated 2026-12-23 on the runner: reference coords are absolute
    # 1920x1080 screen coords when maximized (window rect (-8,-8,1928,1040)
    # with taskbar). Scaling by that rect shifted clicks ~30px up and
    # missed Settings/composer. Only scale inside a genuinely small window.
    if screen_size() == (REF_W, REF_H) and w >= REF_W - 40 and h >= REF_H - 80:
        return int(x), int(y)
    return int(left + x * w / REF_W), int(top + y * h / REF_H)


def click(x, y, w=1.0, scaled=True):
    if scaled:
        x, y = scale_xy(x, y)
    u.SetCursorPos(int(x), int(y)); time.sleep(0.22)
    u.mouse_event(2, 0, 0, 0, 0); time.sleep(0.07); u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(w)


def click_at(name, w=1.0):
    x, y = COORDS[name]
    click(x, y, w)


def drag(x1, y1, x2, y2, w=0.8):
    x1, y1 = scale_xy(x1, y1); x2, y2 = scale_xy(x2, y2)
    u.SetCursorPos(x1, y1); time.sleep(0.2); u.mouse_event(2, 0, 0, 0, 0)
    for i in range(1, 11):
        u.SetCursorPos(int(x1 + (x2 - x1) * i / 10), int(y1 + (y2 - y1) * i / 10))
        time.sleep(0.05)
    u.mouse_event(4, 0, 0, 0, 0); time.sleep(w)


def wheel(x, y, delta=-600, w=0.7):
    x, y = scale_xy(x, y)
    u.SetCursorPos(x, y); time.sleep(0.18)
    u.mouse_event(0x0800, 0, 0, delta & 0xFFFFFFFF, 0); time.sleep(w)


def key(vk):
    u.keybd_event(vk, 0, 0, 0); time.sleep(0.05)
    u.keybd_event(vk, 0, 2, 0); time.sleep(0.18)


def shift_key(vk):
    u.keybd_event(0x10, 0, 0, 0); key(vk); u.keybd_event(0x10, 0, 2, 0); time.sleep(0.25)


def ctrl(vk):
    u.keybd_event(0x11, 0, 0, 0); key(vk); u.keybd_event(0x11, 0, 2, 0); time.sleep(0.3)


def shot(name):
    """لقطة شاشة كاملة PNG في مجلد اللقطات؛ تُرجع المسار أو None."""
    try:
        from PIL import ImageGrab
        path = os.path.join(_shotdir, name)
        ImageGrab.grab(all_screens=False).save(path)
        _log(f"shot {name}")
        return path
    except Exception as e:  # لا تُسقط الفحص كله بسبب لقطة
        _log(f"shot FAILED {name}: {e!r}")
        return None


def set_clipboard(text):
    """CF_UNICODETEXT مباشرة — PowerShell Set-Clipboard شوّه العربي سابقًا."""
    data = text.encode("utf-16-le") + b"\x00\x00"
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    h = k32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
    p = k32.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    k32.GlobalUnlock(h)
    if not u.OpenClipboard(None):
        return False
    try:
        u.EmptyClipboard()
        return bool(u.SetClipboardData(13, h))  # CF_UNICODETEXT
    finally:
        u.CloseClipboard()


def clipboard_text():
    k32.GlobalLock.restype = ctypes.c_void_p
    u.GetClipboardData.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    for _ in range(10):  # قفل حافظة مؤقت محتمل
        if u.OpenClipboard(None):
            break
        time.sleep(0.2)
    else:
        return ""
    try:
        h = u.GetClipboardData(13)
        if not h:
            return ""
        p = k32.GlobalLock(h)
        txt = ctypes.wstring_at(p)
        k32.GlobalUnlock(h)
        return txt
    finally:
        u.CloseClipboard()


def paste_text(text, settle=0.8):
    set_clipboard(text)
    time.sleep(0.25)
    ctrl(VK["v"])
    time.sleep(settle)


def close_app(wait_s=20):
    for h in find():
        u.PostMessageW(h, 0x0010, 0, 0)  # WM_CLOSE
    for _ in range(wait_s):
        time.sleep(1)
        if not find():
            return True
    return False


def kill_app():
    subprocess.run(["taskkill", "/IM", "ONYX-CODE-Preview.exe", "/F"],
                   capture_output=True, timeout=60)
    time.sleep(1.5)
    return not find()


def launch(cmd_path, env_extra=None, wait_s=30):
    env = dict(os.environ)
    env.update(env_extra or {})
    _log(f"launch {cmd_path} env_harness={sorted((env_extra or {}).keys())}")
    t0 = time.time()
    subprocess.Popen(["cmd", "/c", cmd_path], env=env, creationflags=0x8)
    while time.time() - t0 < wait_s:
        if find():
            break
        time.sleep(0.5)
    dt = round(time.time() - t0, 2)
    time.sleep(3.5)
    if find():
        front()
    return bool(find()), dt


def proc_metrics():
    ps = ("Get-Process ONYX-CODE-Preview -ErrorAction SilentlyContinue | "
          "Select-Object Id,@{n='WS_MB';e={[math]::Round($_.WorkingSet64/1MB,1)}},"
          "@{n='CPU_s';e={[math]::Round($_.CPU,2)}} | ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, timeout=60)
        return r.stdout.strip()
    except Exception as e:
        return f"metrics-error {e!r}"


def image_mean_diff(path_a, path_b):
    """متوسط فرق بكسلات مصغّرة — كشف فتح/إغلاق مودال آليًا بلا OCR."""
    try:
        from PIL import Image
        a = Image.open(path_a).convert("L").resize((160, 90))
        b = Image.open(path_b).convert("L").resize((160, 90))
        pa, pb = list(a.getdata()), list(b.getdata())
        return round(sum(abs(x - y) for x, y in zip(pa, pb)) / len(pa), 2)
    except Exception as e:
        _log(f"image_mean_diff error {e!r}")
        return None


def set_display_1920x1080():
    """محاولة ضبط دقة الـrunner على مرجع الإحداثيات؛ تُرجع (نجاح, تفصيل)."""
    class DEVMODE(ctypes.Structure):
        _fields_ = [("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD),
                    ("dmDriverVersion", wintypes.WORD), ("dmSize", wintypes.WORD),
                    ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
                    ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                    ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
                    ("dmColor", wintypes.SHORT), ("dmDuplex", wintypes.SHORT),
                    ("dmYResolution", wintypes.SHORT), ("dmTTOption", wintypes.SHORT),
                    ("dmCollate", wintypes.SHORT), ("dmFormName", wintypes.WCHAR * 32),
                    ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                    ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
                    ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
                    ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
                    ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                    ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                    ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]
    before = screen_size()
    if before == (1920, 1080):
        return True, f"already {before}"
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    dm.dmPelsWidth, dm.dmPelsHeight, dm.dmBitsPerPel = 1920, 1080, 32
    dm.dmFields = 0x00080000 | 0x00100000 | 0x00040000  # WIDTH|HEIGHT|BITSPERPEL
    rc = u.ChangeDisplaySettingsW(ctypes.byref(dm), 0)
    time.sleep(2)
    after = screen_size()
    return after == (1920, 1080), f"before={before} rc={rc} after={after}"


def window_dpi():
    try:
        h = find()[0]
        return int(u.GetDpiForWindow(h))
    except Exception:
        return None
