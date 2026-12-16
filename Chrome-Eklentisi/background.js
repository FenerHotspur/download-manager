"use strict";
const BASE = "http://127.0.0.1:19876";
const MEDYA_RX = /\.(mp4|webm|mkv|m4v|mov|mp3|m4a|aac|ogg|flac|wav|m3u8|mpd)(\?|#|$)/i;
const SES_URL_RX = /audio/i;     // DR gibi sitelerde ses akışı video/mp4 olarak gelir; adresindeki "audio" ile ayırt edilir
const turu = (m) => (m.tur === "video" && SES_URL_RX.test((m.url || "").split("?")[0]) ? "ses" : m.tur);
const LISTE_RX = /\.(m3u8|mpd)(\?|#|$)/i;
const VARSAYILAN = { anahtar: "", yakala: true, kalite: "en_iyi", altyazi: false, haric: "", min_mb: 0 };

async function ayar() {
  return chrome.storage.local.get(VARSAYILAN);
}

async function istek(yol, govde) {
  const { anahtar } = await ayar();
  if (!anahtar) return { ok: false, hata: "anahtar yok" };
  try {
    const r = await fetch(BASE + yol, {
      method: govde ? "POST" : "GET",
      headers: Object.assign({ "X-Token": anahtar }, govde ? { "Content-Type": "application/json" } : {}),
      body: govde ? JSON.stringify(govde) : undefined,
    });
    if (r.status === 401) return { ok: false, hata: "anahtar yanlış" };
    if (r.status === 404) return { ok: false, hata: "uygulama eski sürüm; kapatıp Baslat.cmd ile yeniden aç" };
    if (r.status === 403) return { ok: false, hata: "uygulama bu eklentiyi reddetti (eski sürüm olabilir, yeniden başlat)" };
    const j = await r.json().catch(() => ({}));
    return Object.assign({ ok: r.ok }, j, r.ok ? {} : { hata: j.hata || "http " + r.status });
  } catch (e) {
    return { ok: false, hata: "uygulama kapalı" };
  }
}

const ping = () => istek("/ping");

async function cerez(url) {
  try {
    const c = await chrome.cookies.getAll({ url });
    return c.map((x) => x.name + "=" + x.value).join("; ");
  } catch (e) {
    return "";
  }
}

async function gonder(url, { referer = "", ytdlp = false, ad = "", secenek = null } = {}) {
  const cookie = ytdlp ? "" : await cerez(url);          // çerez yalnız normal dosya indirmelerinde, yalnız bu bilgisayardaki uygulamaya gider
  const a = await ayar();
  const sec = ytdlp ? Object.assign({ kalite: a.kalite, altyazi: a.altyazi, liste: false }, secenek || {}) : undefined;
  const r = await istek("/ekle", { url, referer, cookie, ua: navigator.userAgent, ytdlp, ad, secenek: sec });
  rozetleriYenile();
  return r;
}

function rozet(tabId, metin, renk) {
  chrome.action.setBadgeBackgroundColor({ tabId, color: renk || "#1a73e8" });
  chrome.action.setBadgeText({ tabId, text: metin });
}

// ---- Genel durum (aktif indirme sayısı + hız) ----
async function rozetleriYenile() {
  const r = await istek("/liste");
  if (!r.ok) {
    chrome.action.setTitle({ title: "İndirme Yöneticisi — " + (r.hata || "bağlı değil") });
    return;
  }
  const aktif = r.liste.filter((d) => d.durum === "Indiriliyor" || d.durum === "Hazirlaniyor");
  const hiz = aktif.reduce((t, d) => t + (d.hiz || 0), 0);
  chrome.action.setTitle({ title: "İndirme Yöneticisi — " + aktif.length + " aktif" + (hiz ? " · " + (hiz / 1048576).toFixed(1) + " MB/s" : "") });
  chrome.action.setBadgeBackgroundColor({ color: "#188038" });
  chrome.action.setBadgeText({ text: aktif.length ? String(aktif.length) : "" });
}
chrome.alarms.create("liste", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener((a) => a.name === "liste" && rozetleriYenile());

// ---- Sayfadaki medya dosyalarını yakala ----
async function medyaListesi(tabId) {
  const k = "m" + tabId;
  const v = await chrome.storage.session.get(k);
  return v[k] || [];
}

chrome.webRequest.onResponseStarted.addListener(
  async (d) => {
    if (d.tabId < 0 || d.statusCode >= 400) return;
    const baslik = {};
    for (const h of d.responseHeaders || []) baslik[h.name.toLowerCase()] = h.value || "";
    const tip = (baslik["content-type"] || "").toLowerCase();
    const liste = LISTE_RX.test(d.url) || /mpegurl|dash\+xml/.test(tip);
    const medya = /^(video|audio)\//.test(tip) || MEDYA_RX.test(d.url.split("?")[0] + (d.url.includes("?") ? "?" : ""));
    if (!liste && !medya) return;
    let boyut = parseInt(baslik["content-length"] || "0", 10);
    const m = /\/(\d+)\s*$/.exec(baslik["content-range"] || "");
    if (m) boyut = parseInt(m[1], 10);
    if (!liste && boyut && boyut < 200 * 1024) return;
    const k = "m" + d.tabId;
    const eski = await medyaListesi(d.tabId);
    const temiz = d.url.replace(/([?&])(range|bytestart|byteend)=[^&]*/gi, "$1");
    if (eski.some((x) => x.url === temiz)) return;
    eski.push({ url: temiz, tur: liste ? "liste" : ((tip.split("/")[0] === "audio" || SES_URL_RX.test(temiz.split("?")[0])) ? "ses" : "video"), boyut, tip });
    await chrome.storage.session.set({ [k]: eski.slice(-30) });
    rozet(d.tabId, String(eski.length));
  },
  { urls: ["<all_urls>"], types: ["media", "xmlhttprequest", "other"] },
  ["responseHeaders"]
);

chrome.tabs.onUpdated.addListener((tabId, info) => {
  if (info.status === "loading" && info.url) {
    chrome.storage.session.remove("m" + tabId);
    chrome.action.setBadgeText({ tabId, text: "" });
  }
});
chrome.tabs.onRemoved.addListener((tabId) => chrome.storage.session.remove("m" + tabId));

// ---- Chrome'un kendi indirmelerini devral ----
function haricMi(url, haric) {
  let h = "";
  try { h = new URL(url).hostname.toLowerCase(); } catch (e) { return false; }
  return haric.split(/[\s,;]+/).map((s) => s.trim().toLowerCase()).filter(Boolean).some((s) => h === s || h.endsWith("." + s));
}

chrome.downloads.onCreated.addListener(async (item) => {
  const a = await ayar();
  const url = item.finalUrl || item.url || "";
  if (!a.yakala || !/^https?:/i.test(url)) return;
  if (haricMi(url, a.haric) || haricMi(item.referrer || "", a.haric)) return;
  if (a.min_mb > 0 && item.fileSize > 0 && item.fileSize < a.min_mb * 1048576) return;
  const p = await ping();
  if (!p.ok) return;                                         // uygulama kapalıysa Chrome kendi indirir
  const r = await gonder(url, { referer: item.referrer || "" });
  if (r.ok) chrome.downloads.cancel(item.id, () => chrome.downloads.erase({ id: item.id }));
});

// ---- Sağ tık menüsü ----
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: "link", title: "İndirme Yöneticisi ile indir", contexts: ["link"] });
    chrome.contextMenus.create({ id: "medya", title: "İndirme Yöneticisi ile indir", contexts: ["video", "audio"] });
    chrome.contextMenus.create({ id: "sayfa", title: "Bu sayfadaki videoyu indir (en iyi kalite)", contexts: ["page"] });
    chrome.contextMenus.create({ id: "sayfa720", title: "Bu sayfadaki videoyu indir (720p)", contexts: ["page"] });
    chrome.contextMenus.create({ id: "sayfaSes", title: "Sadece sesini indir (mp3)", contexts: ["page", "video", "audio"] });
    chrome.contextMenus.create({ id: "liste", title: "Oynatma listesinin tamamını indir", contexts: ["page", "link"] });
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  const sayfa = info.pageUrl || (tab && tab.url) || "";
  let r;
  if (info.menuItemId === "link") r = await gonder(info.linkUrl, { referer: sayfa });
  else if (info.menuItemId === "medya") r = await gonder(info.srcUrl, { referer: sayfa });
  else if (info.menuItemId === "sayfa") r = await sayfaIndir(tab ? tab.id : -1, sayfa, tab ? tab.title : "", { kalite: "en_iyi" });
  else if (info.menuItemId === "sayfa720") r = await sayfaIndir(tab ? tab.id : -1, sayfa, tab ? tab.title : "", { kalite: "720" });
  else if (info.menuItemId === "sayfaSes") r = await gonder(info.linkUrl || sayfa, { ytdlp: true, referer: sayfa, secenek: { kalite: "ses" } });
  else if (info.menuItemId === "liste") r = await gonder(info.linkUrl || sayfa, { ytdlp: true, referer: sayfa, secenek: { liste: true } });
  if (tab && tab.id >= 0 && r) {
    rozet(tab.id, r.ok ? "✔" : "!", r.ok ? "#188038" : "#d93025");
    setTimeout(() => chrome.action.setBadgeText({ tabId: tab.id, text: "" }), 2500);
  }
});

// ---- Klavye kısayolu (Alt+D) ----
chrome.commands.onCommand.addListener(async (komut, tab) => {
  if (komut !== "sayfa-indir" || !tab) return;
  const r = await sayfaIndir(tab.id, tab.url, tab.title || "", {});
  rozet(tab.id, r.ok ? "✔" : "!", r.ok ? "#188038" : "#d93025");
  setTimeout(() => chrome.action.setBadgeText({ tabId: tab.id, text: "" }), 2500);
});

// ---- Videoyu indirirken eşlik eden ses akışını da kendisi bulup indir ----
async function otoCiftIndir(tabId, videoUrl, referer, baslik, secenek) {
  const temiz = (baslik || "video").replace(/[<>:"/\\|?*]+/g, "").slice(0, 90).trim() || "video";
  const liste = await medyaListesi(tabId);
  const enBuyuk = (t) => liste.filter((m) => turu(m) === t).sort((x, y) => (y.boyut || 0) - (x.boyut || 0))[0];
  const ses = enBuyuk("ses");
  if (!ses) {                                              // ses akışı yakalanmadıysa sayfayı yt-dlp ile (görüntü+ses birleşik) indir
    return Object.assign(await gonder(referer, { ytdlp: true, referer, secenek }), { yontem: "ytdlp" });
  }
  const uz = (u, v) => ((/\.(mp4|webm|mkv|m4v|mov|m4a|mp3|aac|ogg|wav)(\?|#|$)/i.exec(u) || [])[1] || v).toLowerCase();
  const r1 = await gonder(videoUrl, { referer, ad: temiz + "_video." + uz(videoUrl, "mp4") });
  const r2 = await gonder(ses.url, { referer, ad: temiz + "_audio." + uz(ses.url, "m4a") });
  return { ok: r1.ok && r2.ok, hata: r1.hata || r2.hata, yontem: "cift" };
}

// ---- "Bu sayfayı indir": önce yakalanan görüntü+ses akışları, yoksa yt-dlp ----
async function sayfaIndir(tabId, url, baslik, secenek) {
  secenek = secenek || {};
  if (tabId >= 0 && secenek.kalite !== "ses" && !secenek.liste) {
    const liste = await medyaListesi(tabId);
    const v = liste.filter((m) => turu(m) === "video").sort((x, y) => (y.boyut || 0) - (x.boyut || 0))[0];
    const s = liste.some((m) => turu(m) === "ses");
    if (v && s) return otoCiftIndir(tabId, v.url, url, baslik, secenek);
  }
  const r = await gonder(url, { ytdlp: true, referer: url, secenek });
  r.yontem = "ytdlp";
  return r;
}

// ---- Popup ve sayfa içi düğmeden gelen istekler ----
chrome.runtime.onMessage.addListener((msg, gonderen, yanit) => {
  (async () => {
    if (msg.tip === "ping") yanit(await ping());
    else if (msg.tip === "liste") yanit(await istek("/liste"));
    else if (msg.tip === "kontrol") yanit(await istek("/kontrol", { id: msg.id || "", eylem: msg.eylem }));
    else if (msg.tip === "indir") yanit(await gonder(msg.url, msg.secenek || {}));
    else if (msg.tip === "sayfa_indir") yanit(await sayfaIndir(msg.tabId !== undefined ? msg.tabId : (gonderen.tab ? gonderen.tab.id : -1), msg.url, msg.baslik || "", msg.secenek || {}));
    else if (msg.tip === "indir_medya") yanit(await otoCiftIndir(msg.tabId, msg.url, msg.referer || "", msg.baslik || "", msg.secenek || {}));
    else yanit({ ok: false });
  })();
  return true;
});
