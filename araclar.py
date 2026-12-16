# -*- coding: utf-8 -*-
"""Yardimci araclar: yt-dlp.exe (resmi GitHub surumu) ve ffmpeg (resmi PyPI imageio-ffmpeg paketindeki exe).
Hepsi ~/.indirme-yoneticisi/araclar altina kurulur; yonetici hakki gerekmez."""
import os, sys, io, json, shutil, zipfile, tempfile, subprocess, urllib.request

def _veri_klasoru():
    """Yanında portable.txt varsa tüm veriler program klasöründeki 'veri' içinde tutulur (taşınabilir mod)."""
    taban = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    if os.path.exists(os.path.join(taban, "portable.txt")):
        return os.path.join(taban, "veri")
    return os.path.join(os.path.expanduser("~"), ".indirme-yoneticisi")


VERI = _veri_klasoru()
DIZIN = os.path.join(VERI, "araclar")
YTDLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
PYPI_JSON = "https://pypi.org/pypi/imageio-ffmpeg/json"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
UA = {"User-Agent": "IndirmeYoneticisi/1.0"}


def ytdlp_exe():
    p = os.path.join(DIZIN, "yt-dlp.exe")
    return p if os.path.isfile(p) else None


def ffmpeg_exe():
    p = os.path.join(DIZIN, "ffmpeg.exe")
    if os.path.isfile(p):
        return p
    return shutil.which("ffmpeg")


def _indir(url, ilerleme=None):
    istek = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(istek, timeout=60) as r:
        toplam = int(r.headers.get("Content-Length") or 0)
        veri = bytearray()
        while True:
            b = r.read(256 * 1024)
            if not b:
                break
            veri += b
            if ilerleme and toplam:
                ilerleme(len(veri), toplam)
    return bytes(veri)


def _yaz(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".yeni"
    with open(gecici, "wb") as f:
        f.write(veri)
    os.replace(gecici, yol)


def kur_ytdlp(ilerleme=None):
    """(basari, mesaj). Resmi yt-dlp GitHub surumunu (yaklasik 18 MB) indirir."""
    try:
        veri = _indir(YTDLP_URL, ilerleme)
        if len(veri) < 1_000_000 or veri[:2] != b"MZ":
            return False, "Indirilen dosya gecersiz"
        _yaz(os.path.join(DIZIN, "yt-dlp.exe"), veri)
        r = subprocess.run([os.path.join(DIZIN, "yt-dlp.exe"), "--version"], capture_output=True, text=True,
                           timeout=60, creationflags=NOWIN)
        return r.returncode == 0, ("surum " + r.stdout.strip()) if r.returncode == 0 else (r.stderr[-300:] or "calismadi")
    except Exception as ex:
        return False, str(ex)[:300]


def kur_ffmpeg(ilerleme=None):
    """(basari, mesaj). PyPI'daki resmi imageio-ffmpeg Windows paketinden ffmpeg.exe'yi cikarir (yaklasik 30 MB)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(PYPI_JSON, headers=UA), timeout=30) as r:
            bilgi = json.load(r)
        dosyalar = [f for f in bilgi["urls"] if f["filename"].endswith(".whl") and "win_amd64" in f["filename"]]
        if not dosyalar:
            return False, "Windows paketi bulunamadi"
        veri = _indir(dosyalar[0]["url"], ilerleme)
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            adaylar = [n for n in z.namelist() if "/binaries/" in n and n.lower().endswith(".exe")]
            if not adaylar:
                return False, "Pakette ffmpeg.exe yok"
            _yaz(os.path.join(DIZIN, "ffmpeg.exe"), z.read(adaylar[0]))
        r = subprocess.run([os.path.join(DIZIN, "ffmpeg.exe"), "-version"], capture_output=True, text=True,
                           timeout=60, creationflags=NOWIN)
        return r.returncode == 0, (r.stdout.splitlines() or ["?"])[0] if r.returncode == 0 else "calismadi"
    except Exception as ex:
        return False, str(ex)[:300]
