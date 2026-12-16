"use strict";
// Videonun üstüne gelince köşede küçük "İndir" düğmesi gösterir.
(() => {
  if (window.top !== window) return;
  const DOSYA_RX = /\.(mp4|webm|mkv|m4v|mov|mp3|m4a|ogg|wav)(\?|#|$)/i;
  let host = null, kutu, dugme, secim, hedef = null, gizle = 0;

  function kur() {
    host = document.createElement("div");
    host.style.cssText = "all:initial;position:fixed;z-index:2147483647;display:none;";
    const g = host.attachShadow({ mode: "closed" });
    g.innerHTML = '<style>div{font:12px Segoe UI,Arial;background:rgba(20,20,20,.85);color:#fff;border-radius:6px;padding:3px;display:flex;gap:4px;align-items:center}' +
      'button,select{font:12px Segoe UI,Arial;border:0;border-radius:4px;padding:4px 8px;cursor:pointer}button{background:#1a73e8;color:#fff}select{background:#fff}</style>' +
      '<div><button>⬇ İndir</button><select><option value="en_iyi">En iyi</option><option value="1080">1080p</option><option value="720">720p</option><option value="480">480p</option><option value="ses">Ses (mp3)</option></select></div>';
    kutu = g.querySelector("div"); dugme = g.querySelector("button"); secim = g.querySelector("select");
    dugme.onclick = indir;
    kutu.addEventListener("mouseenter", () => clearTimeout(gizle));
    document.documentElement.appendChild(host);
    chrome.storage.local.get({ kalite: "en_iyi" }, (a) => { secim.value = a.kalite; });
  }

  async function indir() {
    if (!hedef) return;
    const kaynak = hedef.currentSrc || hedef.src || "";
    const dogrudan = /^https?:/i.test(kaynak) && DOSYA_RX.test(kaynak.split("?")[0] + "?") && secim.value !== "ses";
    const baslik = (document.title || "video").replace(/[<>:"/\\|?*]+/g, "").slice(0, 100).trim() || "video";
    dugme.textContent = "…";
    const r = dogrudan
      ? await chrome.runtime.sendMessage({ tip: "indir", url: kaynak, secenek: { referer: location.href, ad: baslik + "." + (DOSYA_RX.exec(kaynak) || [, "mp4"])[1].toLowerCase() } })
      : await chrome.runtime.sendMessage({ tip: "sayfa_indir", url: location.href, baslik, secenek: { kalite: secim.value } });
    dugme.textContent = r && r.ok ? "✔ Eklendi" : "Hata: " + ((r && r.hata) || "?").slice(0, 40);
    setTimeout(() => { dugme.textContent = "⬇ İndir"; }, 2500);
  }

  function videoBul(x, y) {
    for (const v of document.querySelectorAll("video")) {
      const r = v.getBoundingClientRect();
      if (r.width >= 240 && r.height >= 135 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return { v, r };
    }
    return null;
  }

  document.addEventListener("mousemove", (e) => {
    const b = videoBul(e.clientX, e.clientY);
    if (!b) {
      if (host && host.style.display !== "none" && !gizle) gizle = setTimeout(() => { host.style.display = "none"; gizle = 0; }, 1200);
      return;
    }
    if (!host) kur();
    clearTimeout(gizle); gizle = 0;
    hedef = b.v;
    host.style.left = Math.max(4, b.r.left + 8) + "px";
    host.style.top = Math.max(4, b.r.top + 8) + "px";
    host.style.display = "block";
  }, { passive: true });

  // Popup'tan istenen: sayfadaki indirilebilir dosya bağlantıları
  chrome.runtime.onMessage.addListener((msg, _g, yanit) => {
    if (msg.tip !== "baglantilar") return;
    const rx = /\.(pdf|zip|rar|7z|exe|msi|iso|mp4|mkv|mp3|m4a|flac|apk|docx?|xlsx?|pptx?|png|jpe?g|webp|gif|epub)(\?|#|$)/i;
    const gor = new Set(), liste = [];
    for (const a of document.querySelectorAll("a[href]")) {
      const h = a.href;
      if (/^https?:/i.test(h) && rx.test(h.split("?")[0] + "?") && !gor.has(h)) {
        gor.add(h);
        liste.push({ url: h, ad: (a.textContent || "").trim().slice(0, 80) || decodeURIComponent(h.split("?")[0].split("/").pop()) });
      }
    }
    yanit({ liste: liste.slice(0, 200) });
  });
})();
