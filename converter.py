# -*- coding: utf-8 -*-
"""ffmpeg ile dosya donusturme (video/ses). ffmpeg yolunu araclar.ffmpeg_exe() verir."""
import os, re, subprocess, threading
import araclar

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

BICIMLER = {
    "MP4 (uyumlu, yeniden kodla)": ("mp4", ["-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]),
    "MP4 (hızlı, kodlamadan)": ("mp4", ["-c", "copy", "-movflags", "+faststart"]),
    "MKV (hızlı, kodlamadan)": ("mkv", ["-c", "copy"]),
    "MP3 (ses)": ("mp3", ["-vn", "-c:a", "libmp3lame", "-q:a", "2"]),
    "M4A / AAC (ses)": ("m4a", ["-vn", "-c:a", "aac", "-b:a", "192k"]),
    "WAV (ses)": ("wav", ["-vn", "-c:a", "pcm_s16le"]),
    "GIF (kısa klipler)": ("gif", ["-vf", "fps=12,scale=480:-1:flags=lanczos", "-an"]),
}


def bos_cikti(klasor, taban, uz):
    yol = os.path.join(klasor, taban + "." + uz)
    i = 2
    while os.path.exists(yol):
        yol = os.path.join(klasor, "%s (%d).%s" % (taban, i, uz))
        i += 1
    return yol


def sure_ayikla(m):
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


class Donusum:
    def __init__(self, kaynak, bicim):
        self.kaynak = kaynak
        self.bicim = bicim
        self.uz, self.arg = BICIMLER[bicim]
        self.ad = os.path.basename(kaynak)
        self.yuzde = 0
        self.durum = "Bekliyor"          # Bekliyor / Calisiyor / Bitti / Hata / Iptal
        self.hata = ""
        self.cikti = ""
        self._proc = None
        self._iptal = False

    def _girdiler(self):
        return ["-i", self.kaynak]

    def _taban_ad(self):
        return os.path.splitext(self.ad)[0]

    def baslat(self):
        threading.Thread(target=self._calis, daemon=True).start()

    def iptal(self):
        self._iptal = True
        try:
            if self._proc and self._proc.poll() is None:
                self._proc.terminate()
        except Exception:
            pass

    def _calis(self):
        gecici = ""
        try:
            ff = araclar.ffmpeg_exe()
            if not ff:
                self.durum, self.hata = "Hata", "ffmpeg kurulu değil (Ayarlar > ffmpeg kur)"
                return
            klasor = os.path.dirname(self.kaynak)
            taban = self._taban_ad()
            self.cikti = bos_cikti(klasor, taban, self.uz)
            gecici = self.cikti + ".kismi." + self.uz
            cmd = [ff, "-y", "-nostdin"] + self._girdiler() + ["-progress", "pipe:1", "-nostats"] + self.arg + [gecici]
            self.durum = "Calisiyor"
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                          encoding="utf-8", errors="replace", creationflags=NOWIN)
            toplam, son = 0.0, []
            for satir in self._proc.stdout:
                satir = satir.strip()
                m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", satir)
                if m and not toplam:
                    toplam = sure_ayikla(m)
                m = re.match(r"out_time_(?:us|ms)=(\d+)", satir)
                if m and toplam:
                    self.yuzde = max(0, min(99, int(int(m.group(1)) / 1e6 * 100 / toplam)))
                elif satir and "=" not in satir[:20]:
                    son = (son + [satir])[-3:]
            self._proc.wait()
            if self._iptal:
                self.durum = "Iptal"
            elif self._proc.returncode == 0 and os.path.exists(gecici):
                os.replace(gecici, self.cikti)
                self.yuzde, self.durum = 100, "Bitti"
                gecici = ""
            else:
                self.durum, self.hata = "Hata", (" ".join(son))[-150:] or ("ffmpeg kodu %s" % self._proc.returncode)
        except Exception as ex:
            self.durum, self.hata = "Hata", str(ex)[:150]
        finally:
            if gecici and os.path.exists(gecici):
                try:
                    os.remove(gecici)
                except OSError:
                    pass


BIRLESTIR = "Birleştir: görüntü + ses (2 dosyayı tek MP4 yap)"


def gorsel_ses_ayir(a, b):
    """(goruntu_dosyasi, ses_dosyasi): adinda 'audio' gecen ses; yoksa kucuk olan ses."""
    ia, ib = "audio" in os.path.basename(a).lower(), "audio" in os.path.basename(b).lower()
    if ia != ib:
        return (b, a) if ia else (a, b)
    return (b, a) if os.path.getsize(a) > os.path.getsize(b) else (a, b)


class Birlestir(Donusum):
    """Ayri indirilmis goruntu ve ses dosyasini yeniden kodlamadan tek MP4'e birlestirir."""
    def __init__(self, dosya1, dosya2):
        self.goruntu, self.ses = gorsel_ses_ayir(dosya1, dosya2)
        self.kaynak = self.goruntu
        self.bicim = BIRLESTIR
        self.uz = "mp4"
        self.ad = os.path.basename(self.goruntu)
        self.arg = ["-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart"]
        self.yuzde, self.durum, self.hata, self.cikti = 0, "Bekliyor", "", ""
        self._proc, self._iptal = None, False

    def _girdiler(self):
        return ["-i", self.goruntu, "-i", self.ses]

    def _taban_ad(self):
        t = os.path.splitext(self.ad)[0]
        return (re.sub(r"[_ -]*(VideoMain[_ -])?video(?:[_ -]?\d+)?$", "", t, flags=re.I) or t) + " (ses dahil)"


_ESLES = re.compile(r"^(?P<k>.+?)[_ -]+(?P<r>video|audio)(?:[_ -]?\d+)?(?:kbps)?$", re.I)


def esles_anahtar(dosya_adi):
    """'X_VideoMain_video_5500.mp4' -> ('x_videomain', 'video'); eslesmezse None."""
    m = _ESLES.match(os.path.splitext(os.path.basename(dosya_adi))[0])
    return (m.group("k").lower(), m.group("r").lower()) if m else None
