"""Network üzerinden karşılıklı oyun için TCP soket bağlantısı.

Mesajlar satır sonu ile ayrılmış JSON nesneleridir, örneğin:
    {"tip": "hamle", "kare": 4}
    {"tip": "ayar", "zaman": true}
    {"tip": "pas"}        # süresi biten oyuncu
    {"tip": "yeniden"}    # yeni el
    {"tip": "cikis"}
Oyunu kuran (sunucu) X, katılan (istemci) O olur.
"""

import json
import queue
import socket
import threading

VARSAYILAN_PORT = 5050


def yerel_ip():
    """Bilgisayarın yerel ağdaki IP adresini bulur (internete paket göndermez)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def mesaj_kodla(mesaj):
    return (json.dumps(mesaj, ensure_ascii=False) + "\n").encode("utf-8")


class Baglanti:
    """Bağlantı kurulduktan sonra mesaj gönderip alan ortak sınıf.

    Gelen mesajlar arka plandaki bir iş parçacığı tarafından `gelenler` kuyruğuna
    konur; arayüz bu kuyruğu kendi döngüsünde okur. Bağlantı koparsa kuyruğa
    {"tip": "koptu"} eklenir.
    """

    def __init__(self):
        self.sock = None
        self.gelenler = queue.Queue()
        self._kapandi = threading.Event()

    def _dinlemeye_basla(self, sock):
        self.sock = sock
        self.sock.settimeout(None)
        threading.Thread(target=self._oku, daemon=True).start()

    def _oku(self):
        tampon = b""
        try:
            while not self._kapandi.is_set():
                veri = self.sock.recv(4096)
                if not veri:
                    break
                tampon += veri
                while b"\n" in tampon:
                    satir, tampon = tampon.split(b"\n", 1)
                    if satir.strip():
                        self.gelenler.put(json.loads(satir.decode("utf-8")))
        except (OSError, ValueError):
            pass
        if not self._kapandi.is_set():
            self.gelenler.put({"tip": "koptu"})

    def gonder(self, mesaj):
        try:
            self.sock.sendall(mesaj_kodla(mesaj))
            return True
        except OSError:
            return False

    def kapat(self):
        self._kapandi.set()
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()


class Sunucu(Baglanti):
    """Oyunu kuran taraf: portu dinler ve tek bir rakibin bağlanmasını bekler."""

    def __init__(self, port=VARSAYILAN_PORT, host="0.0.0.0"):
        super().__init__()
        self.dinleyici = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.dinleyici.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.dinleyici.bind((host, port))
        self.dinleyici.listen(1)
        self.port = self.dinleyici.getsockname()[1]

    def baglanti_bekle(self):
        """Rakip bağlanana kadar arka planda bekler; bağlanınca kuyruğa 'baglandi' koyar."""
        def bekle():
            try:
                sock, adres = self.dinleyici.accept()
            except OSError:
                return
            self._dinlemeye_basla(sock)
            self.gelenler.put({"tip": "baglandi", "adres": adres[0]})
        threading.Thread(target=bekle, daemon=True).start()

    def kapat(self):
        super().kapat()
        self.dinleyici.close()


class Istemci(Baglanti):
    """Oyuna katılan taraf: verilen IP ve porta bağlanır."""

    def baglan(self, ip, port=VARSAYILAN_PORT, zaman_asimi=5):
        sock = socket.create_connection((ip, port), timeout=zaman_asimi)
        self._dinlemeye_basla(sock)
