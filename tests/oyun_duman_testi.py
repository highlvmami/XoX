"""3D oyunu gerçek pencerede açıp üç modu baştan sona oynatan duman testi.

Linux'ta sanal ekranla çalıştırılır:  xvfb-run python tests/oyun_duman_testi.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ursina import Ursina, application, color, window  # noqa: E402

from xox import ses  # noqa: E402
from xox import uygulama as U  # noqa: E402
from xox.ag import Istemci  # noqa: E402
from xox.sahne import isiklari_kur  # noqa: E402

app = Ursina(size=(960, 540), development_mode=False)
window.color = color.hex("#1B1E2B")
isiklari_kur()
ses.yukle()
u = U.Uygulama()


def adim(n=1):
    for _ in range(n):
        app.step()


def bekle(kosul, en_fazla=3000):
    for _ in range(en_fazla):
        if kosul():
            return
        app.step()
    raise AssertionError("koşul gerçekleşmedi")


adim(5)
assert u.menu.enabled

# 1) 2 kişilik: X üst satırı tamamlar, kamera her hamleden sonra karşı koltuğa geçer
u.oyunu_baslat(U.IKI_KISI)
for kare in (0, 4, 1, 5, 2):
    koltuk = u.oyun.sira
    u.tikla(kare)
    bekle(lambda: not u.animasyon and u.kamera_aci == u.kamera_aci_hedef)
    if not u.oyun.bitti:
        assert u.kamera_koltugu() != koltuk
assert u.oyun.kazanan == "X" and u.skor["X"] == 1
assert u.kutlama is not None and u.karakter["X"].dans
assert len(u.murekkep.parcalar) > 20
adim(30)
print("2 kişilik mod: tamam")

# 2) Bot: oyuncu X oynar, bot cevap verir
u.menuye_don()
u.zorluk = "Zor"
u.oyunu_baslat(U.BOT)
u.tikla(4)
bekle(lambda: u.oyun.tahta.count("O") == 1 and not u.animasyon)
assert u.oyun.sira == "X"
print("Bot modu: tamam")

# 2b) Çizim sürerken menüye dönmek ve zorluğu değiştirmek çökmemeli (v1.0.4 hatası)
u.oyunu_baslat(U.BOT)
u.tikla(0)
adim(3)
u.menuye_don()
u.menu.zorluk_degistir()
adim(200)
assert u.oyun is None
print("Çizim sırasında menüye dönme: tamam")

# 3) Ağ: oda aç, aynı bilgisayardan bir istemci katılır, hamleler karşılıklı iletilir
u.menuye_don()
u.oda_ac()
rakip = Istemci()
rakip.baglan("127.0.0.1", u.baglanti.port)
bekle(lambda: u.mod == U.AG)
assert rakip.gelenler.get(timeout=2)["tip"] == "ayar"
u.tikla(4)
assert rakip.gelenler.get(timeout=2) == {"tip": "hamle", "kare": 4}
bekle(lambda: not u.animasyon)
rakip.gonder({"tip": "hamle", "kare": 0})
bekle(lambda: u.oyun.tahta[0] == "O" and not u.animasyon)
rakip.kapat()
bekle(lambda: u.mod is None)
print("Ağ modu: tamam")

# 3b) Ağdaki oyuncuyu listede görüp tek tuşla davet etme ve gelen daveti kabul etme
from xox.ag import Sunucu  # noqa: E402
from xox.kesif import Kesif  # noqa: E402

arkadas = Kesif("Arkadaş", port=50556, hedefler=[("127.0.0.1", u.kesif.port)]).baslat()
u.kesif.hedefler = [("127.0.0.1", 50556)]
bekle(lambda: any(o["ad"] == "Arkadaş" for o in u.kesif.oyuncular()))
u.menu.katil_ac()
adim(3)
assert u.menu.satirlar[0][0].enabled
u.davet_et(u.kesif.oyuncular()[0])
davet = arkadas.gelenler.get(timeout=3)
assert davet["tip"] == "davet"
arkadas.cevapla(davet["id"], True)
rakip = Istemci()
rakip.baglan("127.0.0.1", davet["port"])
bekle(lambda: u.mod == U.AG)
rakip.kapat()
bekle(lambda: u.mod is None)
print("Davet gönderme: tamam")

oda = Sunucu(port=0, host="127.0.0.1")
oda.baglanti_bekle()
arkadas.davet_et(u.kesif.id, oda.port)
bekle(lambda: u.davet_paneli is not None)
u._davete_cevap({"id": arkadas.id, "ip": "127.0.0.1", "port": oda.port, "ad": "Arkadaş"}, True)
bekle(lambda: not oda.gelenler.empty())
assert oda.gelenler.get()["tip"] == "baglandi"
oda.gonder({"tip": "ayar", "zaman": False})
bekle(lambda: u.mod == U.AG and u.benim == "O")
oda.kapat()
bekle(lambda: u.mod is None)
arkadas.durdur()
print("Davet kabul etme: tamam")

# 4) Pencere küçültülüp açılınca oyun çökmemeli (v1.0.0'daki sıfıra bölme hatası)
import xox.pencere as pencere  # noqa: E402
from direct.showbase.MessengerGlobal import messenger  # noqa: E402

gercek = pencere._gercek_boyut
pencere._gercek_boyut = lambda: (0, 0)
messenger.send("aspectRatioChanged")
adim(5)
pencere._gercek_boyut = gercek
messenger.send("aspectRatioChanged")
adim(5)
print("Pencere küçültme: tamam")

print("Oyun duman testi geçti")
application.quit()
