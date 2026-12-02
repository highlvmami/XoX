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
import os
import queue
import socket
import threading

VARSAYILAN_PORT = 5050
# Windows bazen bir portu ayırır (Hyper-V/WSL) ya da başka program kullanır (WinError 10013/10048).
# Bu durumda oda sırayla bu yedek portlarda açılır; katılan taraf da aynı sırayla dener.
PORTLAR = (5050, 50505, 47474, 38383, 27272, 61616)


def yerel_ip():
    """İnternete giden ana ağ bağdaştırıcısının (Wi-Fi/Ethernet) IP adresi.

    UDP soketinde connect() paket göndermez, sadece işletim sistemine hangi bağdaştırıcının
    kullanılacağını sordurur. VPN/sanal ağlar yerine gerçek ağ seçilsin diye genel bir adres sorulur.
    """
    for hedef in ("8.8.8.8", "1.1.1.1", "192.168.255.255", "10.255.255.255"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((hedef, 80))
            ip = s.getsockname()[0]
            if ip and not ip.startswith("0."):
                return ip
        except OSError:
            pass
        finally:
            s.close()
    return "127.0.0.1"


def tum_ipler():
    """Bilgisayarın bütün IPv4 adresleri (127.x ve 169.254.x hariç), ana adres başta."""
    ipler = [yerel_ip()]
    try:
        for bilgi in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ipler.append(bilgi[4][0])
    except OSError:
        pass
    sonuc = []
    for ip in ipler:
        if ip not in sonuc and not ip.startswith(("127.", "169.254.")):
            sonuc.append(ip)
    return sonuc or ["127.0.0.1"]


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
        if os.name != "nt":  # Windows'ta SO_REUSEADDR portu başka programla paylaştırır, kullanma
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

    def herhangi_porta_baglan(self, adres, portlar=PORTLAR, zaman_asimi=2.5):
        """'192.168.1.5' ya da '192.168.1.5:50505' alır; port yazılmadıysa yedek portları
        sırayla dener. Bağlandığı portu döndürür."""
        ip, _, port = adres.strip().partition(":")
        denenecek = [int(port)] if port else list(portlar)
        son_hata = None
        for p in denenecek:
            try:
                self.baglan(ip, p, zaman_asimi)
                return p
            except OSError as hata:
                son_hata = hata
        raise son_hata


def sunucu_ac(portlar=PORTLAR, host="0.0.0.0"):
    """Sırayla portları dener, ilk açılabilen portta odayı açar."""
    son_hata = None
    for p in portlar:
        try:
            return Sunucu(p, host)
        except OSError as hata:
            son_hata = hata
    raise son_hata
