# -*- coding: utf-8 -*-
"""Sifirdan yazilmis parcali (coklu baglanti) indirme motoru. Sadece standart kutuphane."""
import os, re, sys, json, time, threading, shutil, subprocess, urllib.request, urllib.parse, urllib.error, uuid
import araclar

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) IndirmeYoneticisi/1.0"
CHUNK = 64 * 1024


def temiz_ad(ad):
    ad = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", ad).strip(" .")
    return ad or "indirme"


def dosya_adi(url, headers):
    cd = headers.get("Content-Disposition", "") or ""
    m = re.search(r"filename\*\s*=\s*[^']*''([^;]+)", cd, re.I)
    if m:
        return temiz_ad(urllib.parse.unquote(m.group(1).strip('"')))
    m = re.search(r'filename\s*=\s*"?([^";]+)"?', cd, re.I)
    if m:
        return temiz_ad(urllib.parse.unquote(m.group(1)))
    yol = urllib.parse.unquote(urllib.parse.urlparse(url).path)
    return temiz_ad(os.path.basename(yol) or "indirme")


def bos_yol(klasor, ad):
    yol = os.path.join(klasor, ad)
    if not os.path.exists(yol) and not os.path.exists(yol + ".part"):
        return yol
    kok, uz = os.path.splitext(ad)
    i = 2
    while True:
        yol = os.path.join(klasor, "%s (%d)%s" % (kok, i, uz))
        if not os.path.exists(yol) and not os.path.exists(yol + ".part"):
            return yol
        i += 1


def baslik_yap(ek, aralik=None):
    h = {"User-Agent": (ek or {}).get("User-Agent") or UA}
    for k in ("Referer", "Cookie"):
        if (ek or {}).get(k):
            h[k] = ek[k]
    if aralik:
        h["Range"] = aralik
    return h


def bilgi_al(url, timeout=20, ek=None):
    """(boyut|None, aralik_destegi, dosya_adi, son_url)"""
    req = urllib.request.Request(url, headers=baslik_yap(ek, "bytes=0-0"))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        h = r.headers
        son = r.geturl()
        if r.status == 206:
            m = re.search(r"/(\d+)\s*$", h.get("Content-Range", ""))
            boyut = int(m.group(1)) if m else None
            return boyut, boyut is not None, dosya_adi(son, h), son
        cl = h.get("Content-Length")
        return (int(cl) if cl else None), False, dosya_adi(son, h), son


class Indirme:
    TUR = "http"

    def __init__(self, url, klasor, parca=8, kimlik=None, ek=None, ad_onerisi=None):
        self.id = kimlik or uuid.uuid4().hex[:8]
        self.ek = dict(ek or {})          # Referer / Cookie / User-Agent (Cookie diske yazilmaz)
        self.ad_onerisi = ad_onerisi
        self.url = url
        self.klasor = klasor
        self.parca = parca
        self.ad = ""
        self.yol = ""
        self.secenek = {}
        self.boyut = None
        self.aralik = False
        self.segler = []          # [baslangic, bitis, konum]  (bitis dahil)
        self.indirilen = 0
        self.durum = "Bekliyor"   # Bekliyor/Hazirlaniyor/Indiriliyor/Duraklatildi/Bitti/Hata
        self.hata = ""
        self.hiz = 0.0
        self._dur = threading.Event()
        self._kilit = threading.Lock()
        self._threadler = []
        self._son_olcum = (time.time(), 0)

    # ---------- kalicilik ----------
    def sozluk(self):
        return {"id": self.id, "url": self.url, "klasor": self.klasor, "parca": self.parca,
                "ad": self.ad, "yol": self.yol, "boyut": self.boyut, "aralik": self.aralik,
                "segler": self.segler, "durum": self.durum if self.durum in ("Bitti", "Hata") else "Duraklatildi",
                "hata": self.hata, "tur": self.TUR, "secenek": self.secenek,
                "ek": {k: v for k, v in self.ek.items() if k in ("Referer", "User-Agent")}}

    @classmethod
    def sozlukten(cls, d):
        o = cls(d["url"], d["klasor"], d.get("parca", 8), d["id"], ek=d.get("ek"))
        for k in ("ad", "yol", "boyut", "aralik", "segler", "durum", "hata"):
            setattr(o, k, d.get(k, getattr(o, k)))
        o.secenek = d.get("secenek") or {}
        o._indirileni_hesapla()
        if o.durum == "Bitti" and o.boyut:
            o.indirilen = o.boyut
        return o

    def _indirileni_hesapla(self):
        if self.segler:
            self.indirilen = sum(s[2] - s[0] for s in self.segler)

    # ---------- kontrol ----------
    def baslat(self):
        if self.durum in ("Indiriliyor", "Hazirlaniyor", "Bitti"):
            return
        self._dur.clear()
        self.durum = "Hazirlaniyor"
        self.hata = ""
        t = threading.Thread(target=self._yonet, daemon=True)
        t.start()

    def duraklat(self):
        if self.durum in ("Indiriliyor", "Hazirlaniyor", "Bekliyor"):
            self._dur.set()
            if self.durum == "Bekliyor":
                self.durum = "Duraklatildi"

    def temizle(self, dosyayi_sil=False):
        self._dur.set()
        for t in list(self._threadler):
            t.join(timeout=3)
        for p in (self.yol + ".part", self.yol + ".json"):
            try:
                if os.path.exists(p) and (dosyayi_sil or p.endswith(".json")):
                    os.remove(p)
            except OSError:
                pass
        if dosyayi_sil and self.durum == "Bitti":
            try:
                os.remove(self.yol)
            except OSError:
                pass

    # ---------- is parcacigi ----------
    def _yonet(self):
        try:
            os.makedirs(self.klasor, exist_ok=True)
            if not self.segler:
                boyut, aralik, ad, son = bilgi_al(self.url, ek=self.ek)
                self.url = son
                self.boyut, self.aralik = boyut, aralik
                self.ad = temiz_ad(self.ad_onerisi) if self.ad_onerisi else ad
                self.yol = bos_yol(self.klasor, ad)
                if boyut and aralik:
                    n = max(1, min(self.parca, boyut // (256 * 1024) or 1))
                    adim = boyut // n
                    self.segler = []
                    for i in range(n):
                        b = i * adim
                        e = boyut - 1 if i == n - 1 else (i + 1) * adim - 1
                        self.segler.append([b, e, b])
                else:
                    self.segler = [[0, (boyut - 1) if boyut else -1, 0]]
                with open(self.yol + ".part", "wb") as f:
                    if boyut:
                        f.truncate(boyut)
            self._indirileni_hesapla()
            self.durum = "Indiriliyor"
            self._son_olcum = (time.time(), self.indirilen)
            self._threadler = []
            for i in range(len(self.segler)):
                if self.segler[i][1] != -1 and self.segler[i][2] > self.segler[i][1]:
                    continue
                t = threading.Thread(target=self._parca_isci, args=(i,), daemon=True)
                self._threadler.append(t)
                t.start()
            # ilerleme dongusu
            while any(t.is_alive() for t in self._threadler):
                time.sleep(0.4)
                self._hiz_guncelle()
                self._durumu_kaydet()
            self._hiz_guncelle(son=True)
            self._bitir_veya_dur()
        except Exception as ex:
            self.durum = "Hata"
            self.hata = str(ex)[:200]
            self.hiz = 0.0

    def _hiz_guncelle(self, son=False):
        simdi = time.time()
        t0, b0 = self._son_olcum
        if simdi - t0 >= 0.4:
            yeni = (self.indirilen - b0) / (simdi - t0)
            self.hiz = yeni if self.hiz == 0 else 0.6 * self.hiz + 0.4 * yeni
            self._son_olcum = (simdi, self.indirilen)
        if son:
            self.hiz = 0.0

    def _durumu_kaydet(self):
        try:
            with open(self.yol + ".json", "w", encoding="utf-8") as f:
                json.dump({"segler": self.segler}, f)
        except OSError:
            pass

    def _bitir_veya_dur(self):
        if self.durum == "Hata":
            return
        tamam = all(s[1] == -1 or s[2] > s[1] for s in self.segler)
        if self.boyut is None:
            tamam = self._tek_bitti if hasattr(self, "_tek_bitti") else False
        if tamam:
            try:
                os.replace(self.yol + ".part", self.yol)
                try:
                    os.remove(self.yol + ".json")
                except OSError:
                    pass
                self.durum = "Bitti"
                if self.boyut:
                    self.indirilen = self.boyut
            except OSError as ex:
                self.durum = "Hata"
                self.hata = str(ex)
        elif self._dur.is_set():
            self.durum = "Duraklatildi"
            self._durumu_kaydet()
        else:
            self.durum = "Hata"
            self.hata = self.hata or "Indirme tamamlanamadi"

    def _parca_isci(self, i):
        seg = self.segler[i]
        deneme = 0
        while not self._dur.is_set():
            baslangic, bitis, konum = seg
            if bitis != -1 and konum > bitis:
                return
            try:
                basliklar = baslik_yap(self.ek, ("bytes=%d-%d" % (konum, bitis)) if self.aralik else None)
                req = urllib.request.Request(self.url, headers=basliklar)
                with urllib.request.urlopen(req, timeout=25) as r:
                    if self.aralik and r.status != 206:
                        raise IOError("Sunucu aralik istegini reddetti")
                    with open(self.yol + ".part", "r+b") as f:
                        f.seek(seg[2])
                        while not self._dur.is_set():
                            veri = r.read(CHUNK)
                            if not veri:
                                break
                            if bitis != -1:
                                kalan = bitis - seg[2] + 1
                                veri = veri[:kalan]
                            f.write(veri)
                            with self._kilit:
                                seg[2] += len(veri)
                                self.indirilen += len(veri)
                            if bitis != -1 and seg[2] > bitis:
                                break
                if bitis == -1:       # boyutu bilinmeyen tek akis
                    if not self._dur.is_set():
                        self._tek_bitti = True
                        seg[1] = seg[2] - 1
                    return
                if seg[2] > bitis:
                    return
                if self._dur.is_set():
                    return
                raise IOError("Baglanti erken kapandi")
            except Exception as ex:
                deneme += 1
                if deneme > 6:
                    self.hata = "%s" % ex
                    self.durum = "Hata"
                    self._dur.set()
                    return
                time.sleep(min(2 * deneme, 8))


def ytdlp_komutu():
    """Once uygulamanin kendi yt-dlp.exe'si, sonra PATH, sonra python -m yt_dlp. Yoksa None."""
    p = araclar.ytdlp_exe() or shutil.which("yt-dlp")
    if p:
        return [p]
    if not getattr(sys, "frozen", False):
        try:
            r = subprocess.run([sys.executable, "-m", "yt_dlp", "--version"], capture_output=True, timeout=30,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                return [sys.executable, "-m", "yt_dlp"]
        except Exception:
            pass
    return None


def ytdlp_kur(ilerleme=None):
    """Resmi yt-dlp.exe'yi kurar/gunceller. (basari, mesaj)"""
    return araclar.kur_ytdlp(ilerleme)


def ffmpeg_kur(ilerleme=None):
    return araclar.kur_ffmpeg(ilerleme)


def kalite_format(kalite, ffmpeg_var):
    if kalite == "ses":
        return ["-x", "--audio-format", "mp3", "--audio-quality", "0"] if ffmpeg_var else ["-f", "ba"]
    if kalite.isdigit():
        n = kalite
        return (["-f", "bv*[height<=%s]+ba/b[height<=%s]/b" % (n, n), "-S", "res,vcodec:h264,acodec:m4a", "--merge-output-format", "mp4"]
                if ffmpeg_var else ["-f", "b[height<=%s]/b" % n])
    return (["-f", "bv*+ba/b", "-S", "res,vcodec:h264,acodec:m4a", "--merge-output-format", "mp4"] if ffmpeg_var else ["-f", "b"])


class YtDlp(Indirme):
    """Video sitesi sayfalari icin yt-dlp ile indirme (YouTube vb.; DRM'li iceriklerde calismaz)."""
    TUR = "ytdlp"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._proc = None
        if not self.ad:
            self.ad = self.url

    def baslat(self):
        if self.durum in ("Indiriliyor", "Hazirlaniyor", "Bitti"):
            return
        self._dur.clear()
        self.durum = "Hazirlaniyor"
        self.hata = ""
        threading.Thread(target=self._calis, daemon=True).start()

    def duraklat(self):
        if self.durum in ("Indiriliyor", "Hazirlaniyor", "Bekliyor"):
            self._dur.set()
            if self.durum == "Bekliyor":
                self.durum = "Duraklatildi"
            try:
                if self._proc and self._proc.poll() is None:
                    self._proc.terminate()
            except Exception:
                pass

    def temizle(self, dosyayi_sil=False):
        self.duraklat()
        if dosyayi_sil and self.yol:
            for p in (self.yol, self.yol + ".part"):
                try:
                    os.remove(p)
                except OSError:
                    pass

    def _calis(self):
        try:
            komut = ytdlp_komutu()
            if not komut:
                self.durum = "Hata"
                self.hata = "yt-dlp yok (Ayarlar > yt-dlp kur)"
                return
            os.makedirs(self.klasor, exist_ok=True)
            sec = self.secenek or {}
            ff = araclar.ffmpeg_exe()
            sablon = ("%(playlist_title&{}/|)s" if sec.get("liste") else "") + "%(title).150B [%(id)s].%(ext)s"
            cmd = komut + ["--yes-playlist" if sec.get("liste") else "--no-playlist", "--newline", "--no-colors", "-o",
                           os.path.join(self.klasor, sablon)] + kalite_format(sec.get("kalite", "en_iyi"), bool(ff))
            if ff:
                cmd += ["--ffmpeg-location", os.path.dirname(ff) if ff.lower().endswith("ffmpeg.exe") else ff]
            if sec.get("altyazi"):
                cmd += ["--write-subs", "--write-auto-subs", "--sub-langs", "tr.*,en.*,da.*"] + (["--convert-subs", "srt"] if ff else [])
            cmd += [
                           "--progress-template", "download:%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress.speed)s",
                           "--print", "after_move:filepath"]
            if self.ek.get("Referer"):
                cmd += ["--referer", self.ek["Referer"]]
            if self.ek.get("User-Agent"):
                cmd += ["--user-agent", self.ek["User-Agent"]]
            if self.ek.get("Cookie"):
                cmd += ["--add-header", "Cookie:" + self.ek["Cookie"]]
            cmd.append(self.url)
            self.durum = "Indiriliyor"
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                          encoding="utf-8", errors="replace",
                                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            son_satirlar = []
            for satir in self._proc.stdout:
                satir = satir.strip()
                if satir.startswith("download:"):
                    p = satir[9:].split("|")
                    try:
                        self.indirilen = int(float(p[0]))
                        tb = p[1] if p[1] not in ("NA", "None", "") else p[2]
                        self.boyut = int(float(tb)) if tb not in ("NA", "None", "") else None
                        self.hiz = float(p[3]) if p[3] not in ("NA", "None", "") else 0.0
                    except (ValueError, IndexError):
                        pass
                    if self.ad == self.url:
                        self.ad = "(video indiriliyor…)"
                elif satir and os.path.isabs(satir) and os.path.exists(satir):
                    self.yol = satir
                    self.ad = os.path.basename(satir)
                elif satir:
                    son_satirlar = (son_satirlar + [satir])[-4:]
            self._proc.wait()
            self.hiz = 0.0
            if self._dur.is_set():
                self.durum = "Duraklatildi"
            elif self._proc.returncode == 0:
                self.durum = "Bitti"
                if self.boyut:
                    self.indirilen = self.boyut
            else:
                self.durum = "Hata"
                self.hata = (" ".join(son_satirlar))[-160:] or ("yt-dlp cikis kodu %s" % self._proc.returncode)
        except Exception as ex:
            self.durum = "Hata"
            self.hata = str(ex)[:160]


KATEGORILER = (
    ("Videolar", ("mp4", "mkv", "avi", "mov", "webm", "m4v", "wmv", "flv", "ts")),
    ("Müzik", ("mp3", "flac", "m4a", "aac", "ogg", "wav", "opus", "wma")),
    ("Resimler", ("jpg", "jpeg", "png", "gif", "webp", "bmp", "svg", "heic", "tif", "tiff")),
    ("Belgeler", ("pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "epub", "csv", "odt", "srt")),
    ("Programlar", ("exe", "msi", "apk", "dmg", "iso", "img", "bin", "msix")),
    ("Arşivler", ("zip", "rar", "7z", "tar", "gz", "bz2", "xz", "torrent")),
)


def kategori_bul(ad):
    uz = os.path.splitext(ad)[1].lstrip(".").lower()
    for k, uzlar in KATEGORILER:
        if uz in uzlar:
            return k
    return "Diğer"


def turlere_tasi(d):
    """Biten indirmeyi <klasor>/<Kategori>/ altina tasir. Basarisizsa dosya yerinde kalir. Yeni yolu dondurur."""
    try:
        if not d.yol or not os.path.isfile(d.yol) or (getattr(d, "secenek", None) or {}).get("liste"):
            return d.yol
        hedef_klasor = os.path.join(d.klasor, kategori_bul(d.yol))
        if os.path.normcase(os.path.dirname(d.yol)) == os.path.normcase(hedef_klasor):
            return d.yol
        os.makedirs(hedef_klasor, exist_ok=True)
        yeni = bos_yol(hedef_klasor, os.path.basename(d.yol))
        os.replace(d.yol, yeni)
        d.yol = yeni
        d.ad = os.path.basename(yeni)
    except OSError:
        pass
    return d.yol


class Yonetici:
    """Kuyruk + kalicilik."""
    def __init__(self, durum_dosyasi, varsayilan_klasor, es_zamanli=3, parca=8):
        self.durum_dosyasi = durum_dosyasi
        self.klasor = varsayilan_klasor
        self.es_zamanli = es_zamanli
        self.parca = parca
        self.liste = []
        self.ayar = {"turlere_ayir": True, "bildirim": True, "tepsi": True}
        self._yukle()

    def ekle(self, url, baslat=True, ek=None, ytdlp=False, ad=None, secenek=None):
        sinif = YtDlp if ytdlp else Indirme
        d = sinif(url.strip(), self.klasor, self.parca, ek=ek, ad_onerisi=None if ytdlp else ad)
        d.secenek = dict(secenek or {})
        if not ytdlp:
            d.ad = temiz_ad(ad) if ad else dosya_adi(url, {})
        self.liste.append(d)
        self.kaydet()
        return d

    def _yukle(self):
        try:
            with open(self.durum_dosyasi, encoding="utf-8") as f:
                veri = json.load(f)
            self.klasor = veri.get("klasor", self.klasor)
            self.es_zamanli = veri.get("es_zamanli", self.es_zamanli)
            self.parca = veri.get("parca", self.parca)
            self.ayar.update(veri.get("ayar", {}))
            for d in veri.get("liste", []):
                o = (YtDlp if d.get("tur") == "ytdlp" else Indirme).sozlukten(d)
                yarim = o.yol + ".json"
                if o.yol and o.durum != "Bitti" and os.path.exists(yarim):
                    try:
                        with open(yarim, encoding="utf-8") as f:
                            o.segler = json.load(f)["segler"]
                        o._indirileni_hesapla()
                    except Exception:
                        pass
                self.liste.append(o)
        except (OSError, ValueError):
            pass

    def kaydet(self):
        try:
            os.makedirs(os.path.dirname(self.durum_dosyasi), exist_ok=True)
            with open(self.durum_dosyasi, "w", encoding="utf-8") as f:
                json.dump({"klasor": self.klasor, "es_zamanli": self.es_zamanli, "parca": self.parca,
                           "ayar": self.ayar, "liste": [d.sozluk() for d in self.liste]}, f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    def kuyruk_isle(self):
        """Bekleyenleri sirayla baslatir. Her tikta cagrilir."""
        aktif = sum(1 for d in self.liste if d.durum in ("Indiriliyor", "Hazirlaniyor"))
        for d in self.liste:
            if aktif >= self.es_zamanli:
                break
            if d.durum == "Bekliyor":
                d.baslat()
                aktif += 1

    def sil(self, d, dosyayi_sil=False):
        d.temizle(dosyayi_sil)
        if d in self.liste:
            self.liste.remove(d)
        self.kaydet()
