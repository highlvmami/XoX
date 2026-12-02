"""Aynı ağdaki oyuncuları bulma ve davet etme (UDP yayın).

Menüdeki her oyun 1,5 saniyede bir ağa "buradayım" mesajı yayınlar. Gelen mesajlardan
ağdaki oyuncu listesi çıkarılır. Davet, kabul ve red mesajları da aynı yolla gönderilir;
her mesaj hedef oyuncunun kimliğini taşır, diğerleri mesajı yok sayar.

Mesaj örnekleri (JSON):
    {"tip": "merhaba", "id": "...", "ad": "Ayşe", "mesgul": false}
    {"tip": "davet", "id": "...", "hedef": "...", "ad": "Ayşe", "port": 50505}
    {"tip": "cevap", "id": "...", "hedef": "...", "kabul": false}
"""

import getpass
import json
import os
import queue
import socket
import threading
import time
import uuid

KESIF_PORTU = 50555
YAYIN_ARALIGI = 1.5
ZAMAN_ASIMI = 5.0


def oyuncu_adi():
    try:
        ad = getpass.getuser()
    except Exception:
        ad = "Oyuncu"
    return f"{ad} ({socket.gethostname()})"[:40]


class Kesif:
    def __init__(self, ad=None, port=KESIF_PORTU, hedefler=None):
        self.id = uuid.uuid4().hex[:12]
        self.ad = ad or oyuncu_adi()
        self.port = port
        self.hedefler = hedefler  # None ise yayın adresleri kullanılır
        self.mesgul = False
        self.gelenler = queue.Queue()   # davet / cevap mesajları (arayüz okur)
        self._oyuncular = {}            # id -> {"ad", "ip", "mesgul", "zaman"}
        self._kilit = threading.Lock()
        self._dur = threading.Event()
        self.sock = None

    # ---------------------------------------------------------------- başlat / durdur
    def baslat(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # aynı PC'de iki oyun
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.bind(("", self.port))
        s.settimeout(0.5)
        self.sock = s
        threading.Thread(target=self._dinle, daemon=True).start()
        threading.Thread(target=self._yayinla, daemon=True).start()
        return self

    def durdur(self):
        self._dur.set()
        if self.sock is not None:
            self.sock.close()

    # ---------------------------------------------------------------- gönderme
    def _adresler(self):
        if self.hedefler is not None:
            return self.hedefler
        adresler = [("255.255.255.255", self.port), ("127.0.0.1", self.port)]
        try:
            from .ag import tum_ipler
            for ip in tum_ipler():
                if ip.count(".") == 3 and not ip.startswith("127."):
                    adresler.append((ip.rsplit(".", 1)[0] + ".255", self.port))
        except OSError:
            pass
        return adresler

    def _gonder(self, mesaj):
        veri = json.dumps(mesaj, ensure_ascii=False).encode("utf-8")
        for adres in self._adresler():
            try:
                self.sock.sendto(veri, adres)
            except OSError:
                pass

    def _yayinla(self):
        while not self._dur.is_set():
            self._gonder({"tip": "merhaba", "id": self.id, "ad": self.ad, "mesgul": self.mesgul})
            self._dur.wait(YAYIN_ARALIGI)

    def davet_et(self, hedef_id, tcp_port):
        self._gonder({"tip": "davet", "id": self.id, "hedef": hedef_id, "ad": self.ad, "port": tcp_port})

    def cevapla(self, hedef_id, kabul):
        self._gonder({"tip": "cevap", "id": self.id, "hedef": hedef_id, "ad": self.ad, "kabul": bool(kabul)})

    # ---------------------------------------------------------------- alma
    def _dinle(self):
        while not self._dur.is_set():
            try:
                veri, (ip, _) = self.sock.recvfrom(4096)
                m = json.loads(veri.decode("utf-8"))
            except socket.timeout:
                continue
            except (OSError, ValueError):
                if self._dur.is_set():
                    return
                continue
            if not isinstance(m, dict) or m.get("id") == self.id:
                continue
            tip = m.get("tip")
            if tip == "merhaba":
                with self._kilit:
                    self._oyuncular[m["id"]] = {"id": m["id"], "ad": str(m.get("ad", "?"))[:40], "ip": ip,
                                                "mesgul": bool(m.get("mesgul")), "zaman": time.time()}
            elif tip in ("davet", "cevap") and m.get("hedef") == self.id:
                m["ip"] = ip
                self.gelenler.put(m)

    def oyuncular(self):
        """Son birkaç saniyede sesi gelen oyuncular, ada göre sıralı."""
        simdi = time.time()
        with self._kilit:
            for k in [k for k, o in self._oyuncular.items() if simdi - o["zaman"] > ZAMAN_ASIMI]:
                del self._oyuncular[k]
            return sorted((dict(o) for o in self._oyuncular.values()), key=lambda o: o["ad"])


def guvenlik_duvari_izni_iste():
    """Windows'ta, paketlenmiş oyun için gelen bağlantılara izin veren güvenlik duvarı kuralını
    bir kez ekler (yönetici onayı penceresi çıkar). Kural zaten varsa hiçbir şey yapmaz."""
    import sys
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return "gerekmiyor"
    import ctypes
    import subprocess
    exe = sys.executable
    kural = "XOX 3D"
    try:
        cikti = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", f"name={kural}",
                                "verbose"], capture_output=True, text=True, errors="ignore",
                               creationflags=0x08000000).stdout
        if exe.lower() in cikti.lower():
            return "var"
    except OSError:
        pass
    parametre = (f'advfirewall firewall add rule name="{kural}" dir=in action=allow '
                 f'program="{exe}" enable=yes profile=any')
    sonuc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "netsh", parametre, None, 0)
    return "istendi" if sonuc > 32 else "reddedildi"
