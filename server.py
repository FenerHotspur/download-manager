# -*- coding: utf-8 -*-
"""Chrome eklentisi icin yerel kopru. Sadece 127.0.0.1; anahtar + eklenti kaynagi (Origin) kontrolu."""
import json, os, queue, secrets, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PORT = 19876


def anahtar_al(yol):
    try:
        with open(yol, encoding="utf-8") as f:
            a = f.read().strip()
            if len(a) >= 20:
                return a
    except OSError:
        pass
    a = secrets.token_urlsafe(24)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        f.write(a)
    return a


def _secenek(v):
    if not isinstance(v, dict):
        return {}
    k = str(v.get("kalite", "en_iyi"))
    return {"kalite": k if k in ("en_iyi", "1080", "720", "480", "ses") else "en_iyi",
            "altyazi": bool(v.get("altyazi")), "liste": bool(v.get("liste"))}


def yap(anahtar, kuyruk, port=PORT, liste_fn=None):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _kaynak_ok(self):
            o = self.headers.get("Origin", "")
            host = (self.headers.get("Host", "") or "").lower()
            if host not in ("127.0.0.1:%d" % port, "localhost:%d" % port):   # DNS rebinding korumasi
                return None
            if o.startswith("chrome-extension://"):
                return o
            # Chrome eklentileri bazen GET isteginde Origin gondermez; anahtar yine de zorunlu (web sayfalari X-Token'li istek yapamaz: on-kontrol Origin ister)
            return "-" if o == "" else None

        def _yanit(self, kod, veri, origin=None):
            b = json.dumps(veri).encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            if origin and origin.startswith("chrome-extension://"):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Token")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            self.wfile.write(b)

        def _yetkili(self, origin):
            t = self.headers.get("X-Token", "")
            return bool(origin) and secrets.compare_digest(t.encode(), anahtar.encode())

        def do_OPTIONS(self):
            o = self._kaynak_ok()
            if not o or o == "-":
                return self._yanit(403, {"ok": False})
            self._yanit(200, {"ok": True}, o)

        def do_GET(self):
            o = self._kaynak_ok()
            if not o:
                return self._yanit(403, {"ok": False})
            if self.path not in ("/ping", "/liste"):
                return self._yanit(404, {"ok": False}, o)
            if not self._yetkili(o):
                return self._yanit(401, {"ok": False, "hata": "anahtar"}, o)
            if self.path == "/liste":
                try:
                    return self._yanit(200, {"ok": True, "liste": liste_fn() if liste_fn else []}, o)
                except Exception:
                    return self._yanit(500, {"ok": False}, o)
            self._yanit(200, {"ok": True, "surum": 2}, o)

        def do_POST(self):
            o = self._kaynak_ok()
            if not o:
                return self._yanit(403, {"ok": False})
            if not self._yetkili(o):
                return self._yanit(401, {"ok": False, "hata": "anahtar"}, o)
            if self.path not in ("/ekle", "/kontrol"):
                return self._yanit(404, {"ok": False}, o)
            if self.path == "/kontrol":
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                    v = json.loads(self.rfile.read(n).decode("utf-8")) if 0 < n <= 4096 else {}
                    eylem = str(v.get("eylem", ""))
                    if eylem not in ("duraklat", "devam", "iptal", "hepsini_duraklat", "hepsini_baslat"):
                        raise ValueError
                    kuyruk.put({"kontrol": {"id": str(v.get("id", ""))[:32], "eylem": eylem}})
                except (ValueError, TypeError):
                    return self._yanit(400, {"ok": False, "hata": "gecersiz"}, o)
                return self._yanit(200, {"ok": True}, o)
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n <= 0 or n > 65536:
                    raise ValueError
                v = json.loads(self.rfile.read(n).decode("utf-8"))
                url = str(v.get("url", "")).strip()
                if not url.lower().startswith(("http://", "https://")) or len(url) > 4000:
                    raise ValueError
            except (ValueError, TypeError):
                return self._yanit(400, {"ok": False, "hata": "gecersiz"}, o)
            kuyruk.put({"url": url, "referer": str(v.get("referer", ""))[:2000], "cookie": str(v.get("cookie", ""))[:8000],
                        "ua": str(v.get("ua", ""))[:500], "ytdlp": bool(v.get("ytdlp")), "ad": str(v.get("ad", ""))[:200],
                        "secenek": _secenek(v.get("secenek"))})
            self._yanit(200, {"ok": True}, o)

    return ThreadingHTTPServer(("127.0.0.1", port), H)


def baslat(anahtar, kuyruk, port=PORT, liste_fn=None):
    try:
        s = yap(anahtar, kuyruk, port, liste_fn)
    except OSError:
        return None
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
