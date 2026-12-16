# -*- coding: utf-8 -*-
"""Windows sistem tepsisi simgesi (sadece ctypes). Baska bir platformda veya hata olursa Tepsi.var False kalir."""
import sys, threading, queue

var_mi = sys.platform == "win32"
if var_mi:
    import ctypes
    from ctypes import wintypes as w

    WM_USER = 0x0400
    CB = WM_USER + 20
    NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
    NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 1, 2, 4, 0x10
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    class NID(ctypes.Structure):
        _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
                    ("uCallbackMessage", w.UINT), ("hIcon", w.HICON), ("szTip", w.WCHAR * 128),
                    ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
                    ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                    ("guid", GUID), ("hBalloonIcon", w.HICON)]

    class WNDCLASS(ctypes.Structure):
        _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
                    ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH), ("lpszMenuName", w.LPCWSTR),
                    ("lpszClassName", w.LPCWSTR)]


class Tepsi:
    """olaylar kuyruğuna 'ac' (sol tik / cift tik) ve 'menu' (sag tik) koyar."""
    def __init__(self, ipucu, olaylar):
        self.var = False
        self.olaylar = olaylar
        self.ipucu = ipucu
        self._hazir = threading.Event()
        self._hwnd = None
        if not var_mi:
            return
        try:
            threading.Thread(target=self._dongu, daemon=True).start()
            self._hazir.wait(3)
        except Exception:
            self.var = False

    def _nid(self, bayrak):
        n = NID()
        n.cbSize = ctypes.sizeof(NID)
        n.hWnd = self._hwnd
        n.uID = 1
        n.uFlags = bayrak
        return n

    def _dongu(self):
        try:
            u, s = ctypes.windll.user32, ctypes.windll.shell32
            u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
            u.DefWindowProcW.restype = LRESULT
            u.CreateWindowExW.restype = w.HWND
            u.LoadIconW.restype = w.HICON
            u.LoadIconW.argtypes = [w.HINSTANCE, ctypes.c_void_p]

            def proc(h, m, wp, lp):
                if m == CB:
                    if lp in (0x202, 0x203):
                        self.olaylar.put("ac")
                    elif lp == 0x205:
                        self.olaylar.put("menu")
                    return 0
                return u.DefWindowProcW(h, m, wp, lp)
            self._proc = WNDPROC(proc)                      # çöp toplayıcı silmesin
            sinif = WNDCLASS()
            sinif.lpfnWndProc = self._proc
            sinif.lpszClassName = "IndirmeYoneticisiTepsi"
            sinif.hInstance = ctypes.windll.kernel32.GetModuleHandleW(None)
            u.RegisterClassW(ctypes.byref(sinif))
            self._hwnd = u.CreateWindowExW(0, sinif.lpszClassName, "iy", 0, 0, 0, 0, 0, None, None, sinif.hInstance, None)
            n = self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP)
            n.uCallbackMessage = CB
            n.hIcon = u.LoadIconW(None, ctypes.c_void_p(32516))     # IDI_INFORMATION
            n.szTip = self.ipucu[:127]
            self.var = bool(s.Shell_NotifyIconW(NIM_ADD, ctypes.byref(n)))
            self._hazir.set()
            if not self.var:
                return
            msg = w.MSG()
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                u.TranslateMessage(ctypes.byref(msg))
                u.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            self.var = False
            self._hazir.set()

    def ipucu_guncelle(self, metin):
        if not self.var:
            return
        n = self._nid(NIF_TIP)
        n.szTip = metin[:127]
        ctypes.windll.shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(n))

    def bildir(self, baslik, metin):
        if not self.var:
            return
        n = self._nid(NIF_INFO)
        n.szInfoTitle = baslik[:63]
        n.szInfo = metin[:255]
        n.dwInfoFlags = 1
        ctypes.windll.shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(n))

    def kaldir(self):
        if self.var:
            n = self._nid(0)
            ctypes.windll.shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(n))
            self.var = False
