# İndirme Yöneticisi (sıfırdan yazıldı)

**English:** Personal download manager for Windows, written in Python, with a Chrome extension. Segmented downloads (8 parts per file, 3 files at once), pause/resume across restarts, queue, clipboard watch, sorting by file type, optional yt-dlp/ffmpeg integration and a converter (MP4, MKV, MP3, M4A, WAV, GIF). Start with `Baslat.cmd`; build the portable version with `Exe-Yap.cmd`. Details in English: [AI_HANDOVER.md](AI_HANDOVER.md). The rest of this page is in Turkish.

Parçalı (çoklu bağlantılı), duraklat/devam eden, kuyruklu indirme yöneticisi + Chrome eklentisi + dönüştürücü.

Başlatmak için: `Baslat.cmd` (ya da Portable sürümde `IndirmeYoneticisi.exe`).

## Özellikler
- Ekle / Panodan ekle / Panoyu izle. Her dosya 8 parçaya bölünür, aynı anda 3 dosya iner (Ayarlar).
- Duraklat/Devam; program kapansa bile kaldığı yerden devam eder.
- Bitince türe göre klasörleme (Videolar, Müzik, Belgeler…), bildirim, sistem tepsisi, Windows'la açılma.
- Video siteleri: Ayarlar → yt-dlp "Kur" (resmi yt-dlp.exe). Görüntü+ses birleştirme ve dönüştürme için ffmpeg "Kur".
- 🔄 Dönüştür: MP4, MKV, MP3, M4A, WAV, GIF.
- Chrome eklentisi: `Chrome-Eklentisi` klasörü (chrome://extensions → Geliştirici modu → Paketlenmemiş öğe yükle).
  Kalite seçimi, videonun üstünde İndir düğmesi, popup'tan duraklat/devam, oynatma listesi, altyazı, dosya bağlantıları, Alt+D.

## Taşınabilir sürüm
`Exe-Yap.cmd` çift tıkla → `Portable\IndirmeYoneticisi\IndirmeYoneticisi.exe` ve `Indirme-Yoneticisi-Portable.zip` oluşur.
Klasörde `portable.txt` varsa tüm veri program klasöründeki `veri` içinde kalır.

## Dosyalar
`engine.py` motor · `app.py` arayüz · `server.py` Chrome köprüsü · `tray.py` tepsi · `araclar.py` yt-dlp/ffmpeg kurulumu · `converter.py` dönüştürücü

## Handover documentation
Start with **AI_HANDOVER.md**. Also: PROJECT_STATUS.md · ARCHITECTURE.md · BUILD_INSTRUCTIONS.md · TESTING.md · DEVELOPMENT_GUIDE.md · ROADMAP.md · CHANGELOG.md · CONTRIBUTING.md.

Licence: all rights reserved by the owner (FenerHotspur) unless a file says otherwise. Public repository.

