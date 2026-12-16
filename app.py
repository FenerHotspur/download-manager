# -*- coding: utf-8 -*-
"""Indirme Yoneticisi - Tkinter arayuzu (sifirdan yazildi)."""
import os, re, sys, queue, threading, subprocess, tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import engine, server, tray, araclar, converter

CALISMA_ANAHTARI = r"Software\Microsoft\Windows\CurrentVersion\Run"
UYGULAMA_ADI = "IndirmeYoneticisi"


def acilista_baslat_mi():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CALISMA_ANAHTARI) as k:
            winreg.QueryValueEx(k, UYGULAMA_ADI)
            return True
    except Exception:
        return False


def acilista_baslat_ayarla(ac):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CALISMA_ANAHTARI, 0, winreg.KEY_SET_VALUE) as k:
        if ac:
            exe = sys.executable
            if getattr(sys, "frozen", False):
                komut = '"%s" --arkaplan' % exe
            else:
                pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
                if os.path.exists(pw):
                    exe = pw
                komut = '"%s" "%s" --arkaplan' % (exe, os.path.abspath(__file__))
            winreg.SetValueEx(k, UYGULAMA_ADI, 0, winreg.REG_SZ, komut)
        else:
            try:
                winreg.DeleteValue(k, UYGULAMA_ADI)
            except FileNotFoundError:
                pass

DURUM_DOSYASI = os.path.join(araclar.VERI, "durum.json")
VARSAYILAN = os.path.join(os.path.expanduser("~"), "Downloads")
URL_RE = re.compile(r"^https?://\S+\.(zip|rar|7z|exe|msi|iso|mp4|mkv|avi|mp3|flac|pdf|apk|dmg|bin|img|torrent|tar|gz)(\?\S*)?$", re.I)


def boyut_yaz(b):
    if b is None:
        return "?"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024 or u == "TB":
            return ("%d %s" % (b, u)) if u == "B" else ("%.1f %s" % (b, u))
        b /= 1024.0


def sure_yaz(s):
    if s is None or s < 0 or s > 86400 * 30:
        return "-"
    s = int(s)
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


class Uygulama(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("İndirme Yöneticisi")
        self.geometry("980x520")
        self.minsize(760, 380)
        self.yon = engine.Yonetici(DURUM_DOSYASI, VARSAYILAN)
        self.son_pano = ""
        self.ek_kuyruk = queue.Queue()
        self.anahtar = server.anahtar_al(os.path.join(os.path.dirname(DURUM_DOSYASI), "anahtar.txt"))
        self.sunucu = server.baslat(self.anahtar, self.ek_kuyruk, liste_fn=self._liste_json)
        self.donusumler = []
        self.don_pencere = None
        if self.sunucu is None:
            self.withdraw()
            messagebox.showinfo("İndirme Yöneticisi", "İndirme Yöneticisi zaten çalışıyor.\nSağ alttaki sistem tepsisinde (^ okunun içinde) simgesini ara ya da görev yöneticisinden pythonw'ı kapatıp yeniden aç.")
            self.destroy()
            sys.exit(0)
        self._arayuz()
        self.tepsi_olay = queue.Queue()
        self.tepsi = tray.Tepsi("İndirme Yöneticisi", self.tepsi_olay)
        self.tepsi_menu = tk.Menu(self, tearoff=0)
        self.tepsi_menu.add_command(label="İndirme Yöneticisi'ni aç", command=self.goster)
        self.tepsi_menu.add_separator()
        self.tepsi_menu.add_command(label="Çıkış", command=self.gercek_cikis)
        self.bildirilen = {d.id for d in self.yon.liste if d.durum == "Bitti"}
        self.protocol("WM_DELETE_WINDOW", self.kapat)
        if "--arkaplan" in sys.argv and self.tepsi.var:
            self.withdraw()
        self.after(500, self.tik)

    # ---------- arayuz ----------
    def _arayuz(self):
        ust = ttk.Frame(self, padding=6)
        ust.pack(fill="x")
        for metin, komut in (("➕ Ekle", self.ekle), ("📋 Panodan ekle", self.panodan_ekle),
                             ("▶ Başlat", self.baslat), ("⏸ Duraklat", self.duraklat),
                             ("🗑 Sil", self.sil), ("📂 Klasör", self.klasor_ac), ("🔄 Dönüştür", self.donustur), ("⚙ Ayarlar", self.ayarlar)):
            ttk.Button(ust, text=metin, command=komut).pack(side="left", padx=2)
        self.pano_izle = tk.BooleanVar(value=True)
        ttk.Checkbutton(ust, text="Panoyu izle", variable=self.pano_izle).pack(side="right", padx=6)

        kolonlar = ("ad", "boyut", "ilerleme", "hiz", "kalan", "durum")
        self.agac = ttk.Treeview(self, columns=kolonlar, show="headings", selectmode="extended")
        for k, b, w in (("ad", "Dosya", 330), ("boyut", "Boyut", 90), ("ilerleme", "İlerleme", 90),
                        ("hiz", "Hız", 100), ("kalan", "Kalan", 80), ("durum", "Durum", 200)):
            self.agac.heading(k, text=b)
            self.agac.column(k, width=w, anchor="w" if k in ("ad", "durum") else "e")
        self.durum_cubugu = ttk.Label(self, anchor="w", relief="sunken")
        self.durum_cubugu.pack(side="bottom", fill="x")
        sb = ttk.Scrollbar(self, orient="vertical", command=self.agac.yview)
        self.agac.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.agac.pack(side="left", fill="both", expand=True)
        self.agac.bind("<Double-1>", lambda e: self.dosya_ac())
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="Başlat / devam", command=self.baslat)
        self.menu.add_command(label="Duraklat", command=self.duraklat)
        self.menu.add_command(label="Bağlantıyı kopyala", command=self.baglanti_kopyala)
        self.menu.add_command(label="Klasörü aç", command=self.klasor_ac)
        self.menu.add_command(label="Dönüştür…", command=self.donustur)
        self.menu.add_separator()
        self.menu.add_command(label="Listeden kaldır", command=lambda: self.sil(False))
        self.menu.add_command(label="Dosyayla birlikte sil", command=lambda: self.sil(True))
        self.agac.bind("<Button-3>", self._sag)

    def _sag(self, e):
        s = self.agac.identify_row(e.y)
        if s:
            if s not in self.agac.selection():
                self.agac.selection_set(s)
            self.menu.tk_popup(e.x_root, e.y_root)

    def secili(self):
        ids = set(self.agac.selection())
        return [d for d in self.yon.liste if d.id in ids]

    # ---------- eylemler ----------
    def ekle(self, url=None):
        if url is None:
            url = simpledialog.askstring("Bağlantı ekle", "İndirilecek bağlantı (URL):", parent=self)
        if not url:
            return
        for u in url.split():
            if not u.lower().startswith(("http://", "https://")):
                messagebox.showwarning("Geçersiz", "Bağlantı http:// veya https:// ile başlamalı:\n" + u)
                continue
            self.yon.ekle(u)
        self.yon.kaydet()

    def panodan_ekle(self):
        try:
            t = self.clipboard_get().strip()
        except tk.TclError:
            t = ""
        if t.lower().startswith(("http://", "https://")):
            self.ekle(t)
        else:
            messagebox.showinfo("Pano", "Panoda bir bağlantı yok.")

    def baslat(self):
        for d in self.secili():
            if d.durum in ("Duraklatildi", "Hata"):
                d.durum = "Bekliyor"
        self.yon.kuyruk_isle()

    def duraklat(self):
        for d in self.secili():
            d.duraklat()

    def sil(self, dosyayla=None):
        sec = self.secili()
        if not sec:
            return
        if dosyayla is None:
            r = messagebox.askyesnocancel("Sil", "Dosyalar da diskten silinsin mi?\n\nEvet: dosyayla birlikte\nHayır: sadece listeden", parent=self)
            if r is None:
                return
            dosyayla = r
        for d in sec:
            self.yon.sil(d, dosyayla)

    def klasor_ac(self):
        sec = self.secili()
        yol = sec[0].yol if sec and sec[0].yol else self.yon.klasor
        try:
            if sec and os.path.exists(sec[0].yol):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(sec[0].yol)])
            else:
                os.startfile(os.path.dirname(yol) if os.path.isfile(yol) else yol)
        except Exception as ex:
            messagebox.showerror("Hata", str(ex))

    def dosya_ac(self):
        for d in self.secili():
            if d.durum == "Hata" and d.hata:
                messagebox.showinfo("Hata ayrıntısı", d.hata + "\n\nYT-DLP hatasıysa: Ayarlar → yt-dlp 'Kur / güncelle' ile güncelleyip tekrar dene.", parent=self)
                continue
            if d.durum == "Bitti" and os.path.exists(d.yol):
                os.startfile(d.yol)

    def baglanti_kopyala(self):
        sec = self.secili()
        if sec:
            self.clipboard_clear()
            self.clipboard_append(sec[0].url)

    def donustur(self):
        yollar = [d.yol for d in self.secili() if d.durum == "Bitti" and d.yol and os.path.isfile(d.yol)]
        if not yollar:
            yollar = list(filedialog.askopenfilenames(parent=self, title="Dönüştürülecek dosyalar", initialdir=self.yon.klasor,
                                                      filetypes=[("Video / ses", "*.mp4 *.mkv *.avi *.mov *.webm *.m4v *.wmv *.flv *.ts *.mp3 *.m4a *.aac *.ogg *.opus *.wav *.flac"), ("Hepsi", "*.*")]))
        if not yollar:
            return
        if not araclar.ffmpeg_exe():
            messagebox.showinfo("ffmpeg gerekli", "Dönüştürme için ffmpeg gerekli.\nAyarlar → ffmpeg satırından 'Kur' düğmesine bas (resmi PyPI paketi, yaklaşık 30 MB).", parent=self)
            return
        pen = tk.Toplevel(self)
        pen.title("Dönüştür")
        pen.transient(self)
        pen.grab_set()
        ttk.Label(pen, text="%d dosya seçildi. Yeni biçim:" % len(yollar)).pack(padx=12, pady=(12, 4), anchor="w")
        secenekler = ([converter.BIRLESTIR] if len(yollar) == 2 else []) + list(converter.BICIMLER)
        kutu = ttk.Combobox(pen, values=secenekler, state="readonly", width=48)
        kutu.current(0)
        kutu.pack(padx=12, pady=4)
        ttk.Label(pen, text="Özgün dosya silinmez; yeni dosya yanına kaydedilir.", foreground="#555").pack(padx=12, anchor="w")

        def basla():
            if kutu.get() == converter.BIRLESTIR:
                dnler = [converter.Birlestir(yollar[0], yollar[1])]
            else:
                dnler = [converter.Donusum(y, kutu.get()) for y in yollar]
            for dn in dnler:
                self.donusumler.append(dn)
                dn.baslat()
            pen.destroy()
            self.donusum_penceresi()
        ttk.Button(pen, text="Dönüştür", command=basla).pack(pady=12)

    def donusum_penceresi(self):
        if self.don_pencere and self.don_pencere.winfo_exists():
            self.don_pencere.lift()
            return
        p = tk.Toplevel(self)
        p.title("Dönüştürmeler")
        p.geometry("640x260")
        self.don_pencere = p
        self.don_agac = ttk.Treeview(p, columns=("ad", "bicim", "durum"), show="headings")
        for k, b, w in (("ad", "Dosya", 300), ("bicim", "Biçim", 170), ("durum", "Durum", 150)):
            self.don_agac.heading(k, text=b)
            self.don_agac.column(k, width=w)
        self.don_agac.pack(fill="both", expand=True)
        fr = ttk.Frame(p)
        fr.pack(fill="x")
        ttk.Button(fr, text="Seçileni iptal et", command=lambda: [self.donusumler[int(i)].iptal() for i in self.don_agac.selection()]).pack(side="left", padx=6, pady=4)
        ttk.Button(fr, text="Çıktı klasörünü aç", command=lambda: [os.startfile(os.path.dirname(self.donusumler[int(i)].kaynak)) for i in self.don_agac.selection()[:1]]).pack(side="left", pady=4)

    def _don_yenile(self):
        for dn in self.donusumler:
            if dn.durum == "Bitti" and not getattr(dn, "_bildirildi", False) and not (self.don_pencere and self.don_pencere.winfo_exists()):
                dn._bildirildi = True
                self._birlesti(dn)
                if self.yon.ayar.get("bildirim", True):
                    self.tepsi.bildir("Dönüştürme tamamlandı", os.path.basename(dn.cikti))
        if not (self.don_pencere and self.don_pencere.winfo_exists()):
            return
        isim = {"Bekliyor": "Sırada", "Calisiyor": "Çalışıyor", "Bitti": "Tamamlandı ✔", "Hata": "Hata", "Iptal": "İptal edildi"}
        mevcut = set(self.don_agac.get_children())
        for i, dn in enumerate(self.donusumler):
            d = "%s %d%%" % (isim[dn.durum], dn.yuzde) if dn.durum == "Calisiyor" else (isim[dn.durum] + (": " + dn.hata if dn.hata else ""))
            satir = (dn.ad, dn.bicim, d)
            if str(i) in mevcut:
                self.don_agac.item(str(i), values=satir)
            else:
                self.don_agac.insert("", "end", iid=str(i), values=satir)
            if dn.durum == "Bitti" and not getattr(dn, "_bildirildi", False):
                dn._bildirildi = True
                self._birlesti(dn)
                if self.yon.ayar.get("bildirim", True):
                    self.tepsi.bildir("Dönüştürme tamamlandı", os.path.basename(dn.cikti))

    def ayarlar(self):
        pen = tk.Toplevel(self)
        pen.title("Ayarlar")
        pen.transient(self)
        pen.grab_set()
        kl = tk.StringVar(value=self.yon.klasor)
        es = tk.IntVar(value=self.yon.es_zamanli)
        pa = tk.IntVar(value=self.yon.parca)
        ttk.Label(pen, text="İndirme klasörü:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Entry(pen, textvariable=kl, width=46).grid(row=0, column=1, padx=4)
        ttk.Button(pen, text="Seç", command=lambda: kl.set(filedialog.askdirectory(initialdir=kl.get()) or kl.get())).grid(row=0, column=2, padx=6)
        ttk.Label(pen, text="Aynı anda indirme (1-8):").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Spinbox(pen, from_=1, to=8, textvariable=es, width=5).grid(row=1, column=1, sticky="w", padx=4)
        ttk.Label(pen, text="Dosya başına parça (1-16):").grid(row=2, column=0, sticky="w", padx=8, pady=6)
        ttk.Spinbox(pen, from_=1, to=16, textvariable=pa, width=5).grid(row=2, column=1, sticky="w", padx=4)

        ttk.Label(pen, text="Chrome eklenti anahtarı:").grid(row=3, column=0, sticky="w", padx=8, pady=6)
        ak = ttk.Entry(pen, width=46)
        ak.insert(0, self.anahtar)
        ak.configure(state="readonly")
        ak.grid(row=3, column=1, padx=4)

        def kopyala():
            self.clipboard_clear()
            self.clipboard_append(self.anahtar)
        ttk.Button(pen, text="Kopyala", command=kopyala).grid(row=3, column=2, padx=6)
        ttk.Label(pen, text="Video siteleri (yt-dlp):").grid(row=4, column=0, sticky="w", padx=8, pady=6)
        yt_durum = ttk.Label(pen, text="kurulu ✔" if engine.ytdlp_komutu() else "kurulu değil")
        yt_durum.grid(row=4, column=1, sticky="w", padx=4)

        def yt_kur():
            if not messagebox.askyesno("yt-dlp kur", "Resmi yt-dlp.exe (github.com/yt-dlp/yt-dlp, yaklaşık 18 MB) indirilip sadece senin kullanıcın için kurulacak. Devam?", parent=pen):
                return
            yt_durum.config(text="kuruluyor…")

            def is_():
                ok, msg = engine.ytdlp_kur()
                self.after(0, lambda: (yt_durum.config(text="kurulu ✔" if ok else "kurulamadı"),
                                       None if ok else messagebox.showerror("yt-dlp", msg, parent=pen)))
            threading.Thread(target=is_, daemon=True).start()
        ttk.Button(pen, text="Kur / güncelle", command=yt_kur).grid(row=4, column=2, padx=6)
        ttk.Label(pen, text="Dönüştürücü / video birleştirme (ffmpeg):").grid(row=5, column=0, sticky="w", padx=8, pady=6)
        ff_durum = ttk.Label(pen, text="kurulu ✔" if araclar.ffmpeg_exe() else "kurulu değil")
        ff_durum.grid(row=5, column=1, sticky="w", padx=4)

        def ff_kur():
            if not messagebox.askyesno("ffmpeg kur", "Resmi PyPI paketi 'imageio-ffmpeg' (pypi.org, yaklaşık 30 MB) indirilip içindeki ffmpeg.exe sadece senin kullanıcın için kurulacak. Devam?", parent=pen):
                return
            ff_durum.config(text="kuruluyor…")

            def is_():
                ok, msg = engine.ffmpeg_kur()
                self.after(0, lambda: (ff_durum.config(text="kurulu ✔" if ok else "kurulamadı"),
                                       None if ok else messagebox.showerror("ffmpeg", msg, parent=pen)))
            threading.Thread(target=is_, daemon=True).start()
        ttk.Button(pen, text="Kur", command=ff_kur).grid(row=5, column=2, padx=6)

        tur = tk.BooleanVar(value=self.yon.ayar.get("turlere_ayir", True))
        bil = tk.BooleanVar(value=self.yon.ayar.get("bildirim", True))
        tep = tk.BooleanVar(value=self.yon.ayar.get("tepsi", True))
        acilis = tk.BooleanVar(value=acilista_baslat_mi())
        oto = tk.BooleanVar(value=self.yon.ayar.get("otobirlestir", True))
        tasi = tk.BooleanVar(value=self.yon.ayar.get("birlestir_tasi", True))
        ttk.Checkbutton(pen, text="Bitince dosyayı türe göre klasöre ayır (Videolar, Müzik, Belgeler…)", variable=tur).grid(row=6, column=0, columnspan=3, sticky="w", padx=8)
        ttk.Checkbutton(pen, text="İndirme bitince bildirim göster", variable=bil).grid(row=7, column=0, columnspan=3, sticky="w", padx=8)
        ttk.Checkbutton(pen, text="Pencereyi kapatınca sistem tepsisinde çalışmaya devam et", variable=tep).grid(row=8, column=0, columnspan=3, sticky="w", padx=8)
        ttk.Checkbutton(pen, text="Windows açılınca otomatik başlat (arka planda)", variable=acilis).grid(row=9, column=0, columnspan=3, sticky="w", padx=8)
        ttk.Checkbutton(pen, text="Ayrı inen görüntü + ses dosyalarını otomatik birleştir", variable=oto).grid(row=10, column=0, columnspan=3, sticky="w", padx=8)
        ttk.Checkbutton(pen, text="Birleştirince ayrı dosyaları _Silinecek klasörüne taşı", variable=tasi).grid(row=11, column=0, columnspan=3, sticky="w", padx=8)

        def tamam():
            self.yon.ayar.update({"turlere_ayir": tur.get(), "bildirim": bil.get(), "tepsi": tep.get(), "otobirlestir": oto.get(), "birlestir_tasi": tasi.get()})
            try:
                if acilis.get() != acilista_baslat_mi():
                    acilista_baslat_ayarla(acilis.get())
            except Exception as ex:
                messagebox.showerror("Otomatik başlatma", str(ex), parent=pen)
            self.yon.klasor = kl.get() or VARSAYILAN
            self.yon.es_zamanli = max(1, min(8, es.get()))
            self.yon.parca = max(1, min(16, pa.get()))
            self.yon.kaydet()
            pen.destroy()
        ttk.Button(pen, text="Kaydet", command=tamam).grid(row=12, column=1, pady=10, sticky="e")

    # ---------- dongu ----------
    def tik(self):
        try:
            self._kopru_isle()
            self.yon.kuyruk_isle()
            self._pano()
            self._bitenler()
            self._tepsi_olaylari()
            self._don_yenile()
            self._tabloyu_yenile()
        finally:
            self.after(500, self.tik)

    def _liste_json(self):
        out = []
        for d in list(self.yon.liste):
            y = (d.indirilen * 100 // d.boyut) if d.boyut else 0
            out.append({"id": d.id, "ad": d.ad or d.url, "durum": d.durum, "yuzde": int(y), "hiz": int(d.hiz or 0), "boyut": d.boyut or 0})
        return out

    def _kontrol(self, k):
        e, i = k["eylem"], k["id"]
        hedefler = list(self.yon.liste) if e.startswith("hepsini") else [d for d in self.yon.liste if d.id == i]
        for d in hedefler:
            if e in ("duraklat", "hepsini_duraklat"):
                d.duraklat()
            elif e in ("devam", "hepsini_baslat"):
                if d.durum in ("Duraklatildi", "Hata"):
                    d.durum = "Bekliyor"
            elif e == "iptal":
                self.yon.sil(d, False)

    def goster(self):
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()

    def _tepsi_olaylari(self):
        while True:
            try:
                o = self.tepsi_olay.get_nowait()
            except queue.Empty:
                return
            if o == "ac":
                self.goster()
            elif o == "menu":
                try:
                    x, y = self.winfo_pointerxy()
                    self.tepsi_menu.tk_popup(x, y)
                finally:
                    self.tepsi_menu.grab_release()

    def _bitenler(self):
        for d in self.yon.liste:
            if d.durum == "Bitti" and d.id not in self.bildirilen:
                self.bildirilen.add(d.id)
                if self.yon.ayar.get("turlere_ayir", True):
                    engine.turlere_tasi(d)
                self.yon.kaydet()
                self._otobirlestir(d)
                if self.yon.ayar.get("bildirim", True):
                    self.tepsi.bildir("İndirme tamamlandı", d.ad or d.url)
                    if not any(x.durum in ("Bekliyor", "Hazirlaniyor", "Indiriliyor") for x in self.yon.liste):
                        self.bell()

    def _otobirlestir(self, d):
        """Ayri inen goruntu + ses dosyalarini adlarindan eslestirip kendiliginden birlestirir."""
        if not self.yon.ayar.get("otobirlestir", True) or not d.yol:
            return
        e = converter.esles_anahtar(d.yol)
        if not e:
            return
        for o in self.yon.liste:
            if o is d or o.durum != "Bitti" or not o.yol or not os.path.isfile(o.yol):
                continue
            eo = converter.esles_anahtar(o.yol)
            if eo and eo[0] == e[0] and eo[1] != e[1] and os.path.dirname(o.yol) == os.path.dirname(d.yol):
                if not araclar.ffmpeg_exe():
                    if self.yon.ayar.get("bildirim", True):
                        self.tepsi.bildir("Birleştirme için ffmpeg gerekli", "Ayarlar → ffmpeg 'Kur' düğmesine bas; sonra Dönüştür ile birleştir.")
                    return
                dn = converter.Birlestir(d.yol, o.yol)
                dn.kaynak_idler = [d.id, o.id]
                self.donusumler.append(dn)
                dn.baslat()
                return

    def _birlesti(self, dn):
        """Birlestirme bitince ayri dosyalari _Silinecek'e tasir (silmez) ve listeden kaldirir."""
        if not self.yon.ayar.get("birlestir_tasi", True):
            return
        for i in getattr(dn, "kaynak_idler", []):
            for d in list(self.yon.liste):
                if d.id == i and d.yol and os.path.isfile(d.yol):
                    try:
                        hedef = os.path.join(self.yon.klasor, "_Silinecek")
                        os.makedirs(hedef, exist_ok=True)
                        os.replace(d.yol, engine.bos_yol(hedef, os.path.basename(d.yol)))
                    except OSError:
                        continue
                    self.yon.sil(d, False)

    def _kopru_isle(self):
        yeni = False
        while True:
            try:
                v = self.ek_kuyruk.get_nowait()
            except queue.Empty:
                break
            if "kontrol" in v:
                self._kontrol(v["kontrol"])
                continue
            ek = {}
            if v.get("referer"):
                ek["Referer"] = v["referer"]
            if v.get("cookie"):
                ek["Cookie"] = v["cookie"]
            if v.get("ua"):
                ek["User-Agent"] = v["ua"]
            if any(d.url == v["url"] and d.durum != "Hata" for d in self.yon.liste):
                continue
            self.yon.ekle(v["url"], ek=ek, ytdlp=v.get("ytdlp", False), ad=v.get("ad") or None, secenek=v.get("secenek"))
            yeni = True
        if yeni:
            self.yon.kaydet()

    def _pano(self):
        if not self.pano_izle.get():
            return
        try:
            t = self.clipboard_get().strip()
        except tk.TclError:
            return
        if t != self.son_pano:
            self.son_pano = t
            if URL_RE.match(t) and not any(d.url == t for d in self.yon.liste):
                if messagebox.askyesno("Bağlantı bulundu", "Panodaki bağlantı indirilsin mi?\n\n" + t[:200], parent=self):
                    self.yon.ekle(t)

    def _tabloyu_yenile(self):
        mevcut = set(self.agac.get_children())
        toplam_hiz = 0.0
        for d in self.yon.liste:
            yuzde = ("%d%%" % (d.indirilen * 100 // d.boyut)) if d.boyut else "-"
            kalan = (d.boyut - d.indirilen) / d.hiz if (d.boyut and d.hiz > 1 and d.durum == "Indiriliyor") else None
            hiz = (boyut_yaz(d.hiz) + "/s") if d.durum == "Indiriliyor" else ""
            durum = {"Bekliyor": "Sırada", "Hazirlaniyor": "Hazırlanıyor…", "Indiriliyor": "İndiriliyor",
                     "Duraklatildi": "Duraklatıldı", "Bitti": "Tamamlandı", "Hata": "Hata: " + d.hata[:60]}.get(d.durum, d.durum)
            satir = (d.ad or d.url, boyut_yaz(d.boyut), yuzde, hiz, sure_yaz(kalan) if kalan is not None else "", durum)
            if d.id in mevcut:
                self.agac.item(d.id, values=satir)
                mevcut.discard(d.id)
            else:
                self.agac.insert("", "end", iid=d.id, values=satir)
            if d.durum == "Indiriliyor":
                toplam_hiz += d.hiz
        for kalan_id in mevcut:
            self.agac.delete(kalan_id)
        aktif = sum(1 for d in self.yon.liste if d.durum == "Indiriliyor")
        self.durum_cubugu.config(text="  %d dosya · %d aktif · toplam hız %s/s · eklenti köprüsü: %s · klasör: %s" % (
            len(self.yon.liste), aktif, boyut_yaz(toplam_hiz), "açık" if self.sunucu else "KAPALI (port dolu)", self.yon.klasor))
        self.yon.kaydet() if aktif else None

    def kapat(self):
        if self.tepsi.var and self.yon.ayar.get("tepsi", True):
            self.withdraw()
            if not getattr(self, "_ipucu_gosterildi", False):
                self._ipucu_gosterildi = True
                self.tepsi.bildir("Arka planda çalışıyor", "İndirmeler sürüyor. Tamamen kapatmak için simgeye sağ tıkla → Çıkış.")
            return
        self.gercek_cikis()

    def gercek_cikis(self):
        self.tepsi.kaldir()
        for d in self.yon.liste:
            d.duraklat()
        self.after(800, self._cikis)

    def _cikis(self):
        self.yon.kaydet()
        self.destroy()


if __name__ == "__main__":
    Uygulama().mainloop()
