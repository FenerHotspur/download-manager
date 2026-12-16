"use strict";
const $ = (id) => document.getElementById(id);
const msj = (m) => chrome.runtime.sendMessage(m);
const turu = (m) => (m.tur === "video" && /audio/i.test((m.url || "").split("?")[0]) ? "ses" : m.tur);
const boyutYaz = (b) => { if (!b) return ""; const u = ["B","KB","MB","GB"]; let i = 0; while (b >= 1024 && i < 3) { b /= 1024; i++; } return b.toFixed(i ? 1 : 0) + " " + u[i]; };
let sekme = null, bagli = false;

const secenek = (ekstra) => Object.assign({ kalite: $("kalite").value, altyazi: $("altyazi").checked, liste: false }, ekstra || {});
function ekAd(m) {
  const baslik = (sekme && sekme.title ? sekme.title : "video").replace(/[<>:"/\\|?*]+/g, "").slice(0, 100).trim() || "video";
  const uz = (/\.(mp4|webm|mkv|m4v|mov|mp3|m4a|aac|ogg|flac|wav)(\?|#|$)/i.exec(m.url) || [])[1] || (m.tur === "ses" ? "mp3" : "mp4");
  return baslik + "." + uz.toLowerCase();
}
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }

async function durum() {
  const p = await msj({ tip: "ping" });
  bagli = !!p.ok;
  const d = $("durum");
  d.className = "durum " + (p.ok ? "ok" : "kotu");
  d.textContent = p.ok ? "Uygulamaya bağlı ✔" : "Bağlı değil: " + (p.hata || "bilinmiyor");
  $("anahtarKutu").hidden = p.ok || p.hata === "uygulama kapalı";
  return p.ok;
}

async function aktifler() {
  const kutu = $("aktif");
  if (!bagli) { kutu.textContent = ""; kutu.appendChild(el("div", "bos", "—")); return; }
  const r = await msj({ tip: "liste" });
  if (!r.ok) return;
  const sirali = r.liste.filter((d) => d.durum !== "Bitti").slice(-8);
  kutu.textContent = "";
  if (!sirali.length) { kutu.appendChild(el("div", "bos", "Aktif indirme yok.")); return; }
  for (const d of sirali) {
    const s = el("div", "satir"), orta = el("div"); orta.style.flex = "1"; orta.style.minWidth = "0";
    const ad = el("div", "ad", d.ad); ad.title = d.ad;
    const bar = el("div", "bar"), ic = document.createElement("i"); ic.style.width = d.yuzde + "%"; bar.appendChild(ic);
    const alt = el("div", "bos", d.durum + (d.yuzde ? " · %" + d.yuzde : "") + (d.hiz ? " · " + boyutYaz(d.hiz) + "/s" : ""));
    alt.style.padding = "0"; alt.style.fontSize = "11px";
    orta.append(ad, bar, alt);
    const calisiyor = d.durum === "Indiriliyor" || d.durum === "Hazirlaniyor" || d.durum === "Bekliyor";
    const bt = el("button", "", calisiyor ? "⏸" : "▶"); bt.title = calisiyor ? "Duraklat" : "Devam";
    bt.onclick = async () => { await msj({ tip: "kontrol", id: d.id, eylem: calisiyor ? "duraklat" : "devam" }); aktifler(); };
    const x = el("button", "", "✕"); x.title = "Listeden kaldır";
    x.onclick = async () => { await msj({ tip: "kontrol", id: d.id, eylem: "iptal" }); aktifler(); };
    s.append(orta, bt, x); kutu.appendChild(s);
  }
}

async function medyaIndir(bt, m) {
  bt.disabled = true;
  const r = await msj({ tip: "indir_medya", tabId: sekme.id, url: m.url, referer: sekme.url, baslik: sekme.title || "", secenek: secenek() });
  bt.textContent = r.ok ? (r.yontem === "cift" ? "✔ Görüntü + ses eklendi; bitince birleştirilir" : "✔ Eklendi (yt-dlp)") : "Hata: " + (r.hata || "?");
  aktifler();
}

async function medyaListesi() {
  const kutu = $("medya"); kutu.textContent = "";
  const liste = sekme ? ((await chrome.storage.session.get("m" + sekme.id))["m" + sekme.id] || []) : [];
  if (!liste.length) { kutu.appendChild(el("div", "bos", "Henüz yakalanmadı. Videoyu oynatınca burada görünür.")); return; }
  const vv = liste.filter((m) => turu(m) === "video").sort((x, y) => (y.boyut || 0) - (x.boyut || 0))[0];
  if (vv) {
    const ust = el("div", "satir");
    const bt = el("button", "ana", "⬇ Videoyu indir (ses otomatik eklenir)");
    bt.title = "Eşlik eden ses akışı varsa o da indirilir ve uygulama ikisini birleştirir; yoksa sayfa yt-dlp ile indirilir";
    bt.onclick = () => medyaIndir(bt, vv);
    ust.appendChild(bt); kutu.appendChild(ust);
  }
  const SESSIZ = /video[_-]?\d{3,}|_video_|VideoMain|[\/_-]video[\/_.-]/i;
  for (const m0 of liste.slice().reverse()) {
    const m = Object.assign({}, m0, { tur: turu(m0) });
    const s = el("div", "satir");
    const sessiz = m.tur === "video" && SESSIZ.test(m.url);
    const a = el("span", "ad", (boyutYaz(m.boyut) ? boyutYaz(m.boyut) + " · " : "") + m.url.replace(/^https?:\/\//, "")); a.title = m.url;
    s.append(el("span", "etiket", m.tur), a);
    const gonder = async (bt, yt) => {
      bt.disabled = true;
      const r = await msj({ tip: "indir", url: yt ? (m.tur === "liste" ? m.url : sekme.url) : m.url,
        secenek: { referer: sekme ? sekme.url : "", ytdlp: yt, ad: yt ? "" : ekAd(m), secenek: secenek() } });
      bt.textContent = r.ok ? "✔ Eklendi" : "Hata: " + (r.hata || "?"); aktifler();
    };
    if (m.tur === "video" || m.tur === "liste") {
      const ana = el("button", "ana", "İndir (ses dahil)"); ana.title = "Ses akışı da otomatik bulunup indirilir ve birleştirilir";
      ana.onclick = () => (m.tur === "video" ? medyaIndir(ana, m) : gonder(ana, true)); s.appendChild(ana);
    }
    if (m.tur !== "liste") {
      const ham = el("button", "", m.tur === "video" ? "Ham" : "İndir");
      ham.title = sessiz ? "Bu bağlantı büyük olasılıkla yalnızca görüntü içerir (ses yok)" : "Dosyayı olduğu gibi indirir";
      ham.onclick = () => gonder(ham, false); s.appendChild(ham);
    }
    if (sessiz) { const u = el("div", "bos", "⚠ Bu bağlantı yalnızca görüntü içerebilir; ses için “İndir (ses dahil)” kullan."); u.style.cssText = "flex-basis:100%;padding:0;font-size:11px;color:#a50e0e"; s.style.flexWrap = "wrap"; s.appendChild(u); }
    kutu.appendChild(s);
  }
}

async function ayarlariYukle() {
  const a = await chrome.storage.local.get({ anahtar: "", yakala: true, kalite: "en_iyi", altyazi: false, haric: "", min_mb: 0 });
  $("anahtar").value = a.anahtar; $("yakala").checked = a.yakala; $("kalite").value = a.kalite;
  $("altyazi").checked = a.altyazi; $("haric").value = a.haric; $("minmb").value = a.min_mb;
}

$("kaydet").onclick = async () => { await chrome.storage.local.set({ anahtar: $("anahtar").value.trim() }); baslat(); };
$("yakala").onchange = (e) => chrome.storage.local.set({ yakala: e.target.checked });
$("kalite").onchange = (e) => chrome.storage.local.set({ kalite: e.target.value });
$("altyazi").onchange = (e) => chrome.storage.local.set({ altyazi: e.target.checked });
$("haric").onchange = (e) => chrome.storage.local.set({ haric: e.target.value });
$("minmb").onchange = (e) => chrome.storage.local.set({ min_mb: Math.max(0, parseInt(e.target.value || "0", 10) || 0) });
$("hepsiDur").onclick = async () => { await msj({ tip: "kontrol", eylem: "hepsini_duraklat" }); aktifler(); };
$("hepsiBasla").onclick = async () => { await msj({ tip: "kontrol", eylem: "hepsini_baslat" }); aktifler(); };

async function sayfayiGonder(dugme, ekstra) {
  if (!sekme) return;
  const r = await msj({ tip: "sayfa_indir", tabId: sekme.id, url: sekme.url, baslik: sekme.title || "", secenek: secenek(ekstra) });
  dugme.textContent = r.ok ? (r.yontem === "cift" ? "✔ Görüntü + ses eklendi" : "✔ Eklendi (yt-dlp)") : "Hata: " + (r.hata || "?");
  aktifler();
}
$("sayfa").onclick = (e) => sayfayiGonder(e.target);
$("liste").onclick = (e) => sayfayiGonder(e.target, { liste: true });
$("baglanti").onclick = async () => {
  const kutu = $("baglantilar"); kutu.textContent = "";
  let r;
  try { r = await chrome.tabs.sendMessage(sekme.id, { tip: "baglantilar" }); } catch (e) { r = null; }
  if (!r || !r.liste.length) { kutu.appendChild(el("div", "bos", "Bu sayfada dosya bağlantısı bulunamadı (sayfayı yenilemen gerekebilir).")); return; }
  const secili = new Set(r.liste.map((x) => x.url));
  for (const b of r.liste) {
    const s = el("label", "satir"), c = document.createElement("input"); c.type = "checkbox"; c.checked = true;
    c.onchange = () => (c.checked ? secili.add(b.url) : secili.delete(b.url));
    const a = el("span", "ad", b.ad); a.title = b.url; s.append(c, a); kutu.appendChild(s);
  }
  const git = el("button", "ana", "Seçilenleri indir");
  git.onclick = async () => {
    git.disabled = true; let n = 0;
    for (const u of secili) { const x = await msj({ tip: "indir", url: u, secenek: { referer: sekme.url } }); if (x.ok) n++; }
    git.textContent = n + " dosya eklendi"; aktifler();
  };
  kutu.appendChild(git);
};

async function baslat() {
  await ayarlariYukle();
  const [t] = await chrome.tabs.query({ active: true, currentWindow: true });
  sekme = t;
  await durum(); await aktifler(); await medyaListesi();
}
baslat();
setInterval(aktifler, 1500);
