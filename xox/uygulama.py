"""XOX 3D ana uygulaması: menü, oyun akışı, kamera, zaman modu, ağ ve güncelleme."""

import math
import socket
import sys
import threading

from panda3d.core import Point3, loadPrcFileData
from panda3d.core import Vec3 as PVec3

loadPrcFileData("", "audio-library-name p3openal_audio")

from ursina import (Button, Entity, Func, InputField, Text, Ursina, Vec3, application,  # noqa: E402
                    camera, color, destroy, invoke, mouse, time, window)

from . import __version__, guncelleme, pencere, ses  # noqa: E402
from .ag import VARSAYILAN_PORT, Istemci, sunucu_ac, tum_ipler  # noqa: E402
from .kesif import Kesif, guvenlik_duvari_izni_iste  # noqa: E402
from .cizim import TAHTA_Y  # noqa: E402
from .kutlama import Kutlama  # noqa: E402
from .oyun import Oyun  # noqa: E402
from .sahne import (OYUNCU_RENK, CizimAnimasyonu, Hucreler, Karakter, Murekkep, Oda,  # noqa: E402
                    isiklari_kur, karakter_dinlenmeye_al)
from .yapay_zeka import ORTA, ZORLUKLAR, hamle_sec  # noqa: E402

pencere.uygula()

ZAMAN_SINIRI = 10
BOT, IKI_KISI, AG = "bot", "iki_kisi", "ag"

MAVI = color.hex("#3B5BDB")
TURUNCU = color.hex("#E8590C")
YESIL = color.hex("#2F9E44")
KOYU = color.hex("#1B1E2B")
PANEL = color.rgba(0.08, 0.09, 0.14, 0.82)


def kameraya_bak(hedef):
    """Kamerayı yana yatırmadan (dünyanın yukarı yönünü koruyarak) hedefe çevirir."""
    camera.lookAt(Point3(*hedef), PVec3(0, 1, 0))


def rakip(isaret):
    return "O" if isaret == "X" else "X"


def dugme(metin, y, renk=MAVI, x=0, genislik=0.46, parent=None, on_click=None):
    b = Button(parent=parent or camera.ui, text=metin, scale=(genislik, 0.072), position=(x, y),
               color=renk, highlight_color=renk.tint(0.15), pressed_color=renk.tint(-0.15),
               radius=0.3)
    if on_click is not None:
        b.on_click = on_click
    if b.text_entity is not None:
        b.text_entity.scale *= 0.95
    return b


class Bildirim(Text):
    """Ekranın ortasında beliren ve kaybolan kısa mesaj (aynı anda tek bildirim)."""

    son = None

    def __init__(self, metin, renk=color.white, sure=2.2):
        if Bildirim.son is not None:
            destroy(Bildirim.son)
        super().__init__(text=metin, origin=(0, 0), y=-0.02, scale=1.5, color=renk,
                         parent=camera.ui, background=True)
        self.background.color = color.rgba(0, 0, 0, 0.6)
        Bildirim.son = self
        invoke(self._kapat, delay=sure)

    def _kapat(self):
        if Bildirim.son is self:
            Bildirim.son = None
        destroy(self)


class UcanIsaretler(Entity):
    """Menünün arkasında yavaşça süzülen, dönen yarı saydam X ve O'lar."""

    def __init__(self, adet=22):
        super().__init__(parent=camera.ui, z=0.5)
        import random
        self.r = random.Random(11)
        self.isaretler = []
        for i in range(adet):
            t = Text(parent=self, text="X" if i % 2 else "O", origin=(0, 0))
            self._yeniden(t, ilk=True)
            self.isaretler.append(t)

    def _yeniden(self, t, ilk=False):
        r = self.r
        t.x = r.uniform(-0.95, 0.95)
        t.y = r.uniform(-0.55, 0.55) if ilk else -0.62
        t.scale = r.uniform(3, 9)
        t.hiz = r.uniform(0.015, 0.05)
        t.donus = r.uniform(-25, 25)
        t.faz = r.uniform(0, 6.28)
        renk = color.hex("#748FFC") if t.text == "X" else color.hex("#FFA94D")
        t.color = color.rgba(renk.r, renk.g, renk.b, r.uniform(0.10, 0.28))

    def update(self):
        for t in self.isaretler:
            t.faz += time.dt
            t.y += t.hiz * time.dt
            t.x += math.sin(t.faz * 0.7) * 0.004 * time.dt * 10
            t.rotation_z += t.donus * time.dt
            if t.y > 0.62:
                self._yeniden(t)


class Menu(Entity):
    def __init__(self, uygulama):
        super().__init__(parent=camera.ui)
        self.u = uygulama
        self.ucanlar = UcanIsaretler()
        Entity(parent=self, model="quad", scale=(0.62, 0.98), x=-0.52, color=PANEL)
        Text(parent=self, text="XOX", x=-0.52, y=0.39, origin=(0, 0), scale=4.2, color=color.white)
        Text(parent=self, text="3D", x=-0.34, y=0.42, origin=(0, 0), scale=1.6, color=color.hex("#FCC419"))
        Text(parent=self, text="Karşılıklı Tic-Tac-Toe", x=-0.52, y=0.31, origin=(0, 0), scale=0.95,
             color=color.light_gray)

        x = -0.52
        self.bot = dugme("Botla Oyna", 0.2, MAVI, x, parent=self, on_click=lambda: self.u.oyunu_baslat(BOT))
        self.zorluk = dugme("Bot zorluğu", 0.115, color.hex("#364FC7").tint(-0.2), x, genislik=0.46, parent=self,
                            on_click=self.zorluk_degistir)
        self.iki = dugme("2 Kişilik (aynı bilgisayar)", 0.02, color.hex("#7048E8"), x, parent=self,
                         on_click=lambda: self.u.oyunu_baslat(IKI_KISI))
        self.oda_ac = dugme("Oda Aç", -0.075, YESIL, x, parent=self, on_click=self.u.oda_ac)
        self.katil = dugme("Odaya Katıl", -0.17, color.hex("#0C8599"), x, parent=self, on_click=self.katil_ac)
        self.zaman = dugme("Zaman modu", -0.265, color.hex("#495057"), x, parent=self, on_click=self.zaman_degistir)
        self.cikis = dugme("Çıkış", -0.38, color.hex("#C92A2A"), x, genislik=0.22, parent=self,
                           on_click=application.quit)
        Text(parent=self, text=f"v{__version__}", position=(0.84, -0.47), origin=(1, 0), scale=0.8,
             color=color.light_gray)
        self.surum_yazi = Text(parent=self, text="Güncellemeler kontrol ediliyor…", position=(-0.84, -0.47),
                               origin=(-1, 0), scale=0.8, color=color.light_gray)

        # odaya katıl paneli: ağdaki oyuncular + elle IP
        self.katil_panel = Entity(parent=self, enabled=False)
        kp = self.katil_panel
        Entity(parent=kp, model="quad", scale=(0.8, 0.9), position=(0.3, 0), color=PANEL)
        Text(parent=kp, text="Ağdaki Oyuncular", position=(0.3, 0.39), origin=(0, 0), scale=1.5)
        self.liste_bilgi = Text(parent=kp, text="", position=(0.3, 0.33), origin=(0, 0), scale=0.85,
                                color=color.light_gray)
        self.ipucu = Text(parent=kp, text="", position=(0.3, 0.12), origin=(0, 0), scale=0.85,
                          color=color.hex("#FFD43B"))
        self.benim_ip = Text(parent=kp, text="", position=(0.3, -0.44), origin=(0, 0), scale=0.75,
                             color=color.light_gray)
        self._arama_suresi = 0
        self.satirlar = []
        for i in range(5):
            y = 0.25 - i * 0.085
            ad = Text(parent=kp, text="", position=(-0.06, y), origin=(-0.5, 0), scale=1.05)
            b = dugme("Davet Et", y, YESIL, 0.57, genislik=0.18, parent=kp)
            b.enabled = False
            ad.enabled = False
            self.satirlar.append((ad, b))
        Text(parent=kp, text="Ya da odayı açan bilgisayarın IP adresiyle bağlan:", position=(0.3, -0.2),
             origin=(0, 0), scale=0.85, color=color.light_gray)
        self.ip = InputField(parent=kp, default_value="192.168.", position=(0.2, -0.27),
                             scale=(0.4, 0.06), limit_content_to="0123456789.:")
        dugme("Bağlan", -0.27, color.hex("#0C8599"), 0.55, genislik=0.16, parent=kp,
              on_click=lambda: self.u.odaya_katil(self.ip.text.strip()))
        dugme("Kapat", -0.38, color.hex("#495057"), 0.3, genislik=0.2, parent=kp,
              on_click=lambda: setattr(self.katil_panel, "enabled", False))
        self._liste_zamani = 0

        # güncelleme paneli
        self.guncelleme_panel = Entity(parent=self, enabled=False)
        self.yazilari_guncelle()

    def yazilari_guncelle(self):
        self.zorluk.text = f"Bot zorluğu: {self.u.zorluk}"
        self.zaman.text = f"Zaman modu: {'AÇIK (10 sn)' if self.u.zaman_modu else 'Kapalı'}"

    def zorluk_degistir(self):
        i = ZORLUKLAR.index(self.u.zorluk)
        self.u.zorluk = ZORLUKLAR[(i + 1) % len(ZORLUKLAR)]
        self.yazilari_guncelle()

    def zaman_degistir(self):
        self.u.zaman_modu = not self.u.zaman_modu
        self.yazilari_guncelle()

    def katil_ac(self):
        self.katil_panel.enabled = True
        self._arama_suresi = 0
        ipler = tum_ipler()
        self.benim_ip.text = "Senin adresin: " + "  /  ".join(ipler)
        if self.ip.text.strip() in ("", "192.168.") and ipler[0].count(".") == 3:
            self.ip.text = ipler[0].rsplit(".", 1)[0] + "."  # aynı ağdaki adresler aynı başlar
        self.u.guvenlik_duvari()
        self.listeyi_yenile()

    def listeyi_yenile(self):
        kesif = self.u.kesif
        oyuncular = kesif.oyuncular() if kesif else []
        if kesif is None:
            self.liste_bilgi.text = "Ağ taraması başlatılamadı, IP ile bağlanabilirsin"
        elif not oyuncular:
            self.liste_bilgi.text = "Aranıyor… Arkadaşın da oyunu açıp ana menüde beklesin"
        else:
            self.liste_bilgi.text = "Davet etmek istediğin kişiye tıkla"
        uzun_sure = not oyuncular and self._arama_suresi > 8
        self.ipucu.text = ("Kimse bulunamadı. Okul, yurt, kafe Wi-Fi'ları cihazların birbirini görmesini\n"
                           "engelleyebilir. Çözüm: telefonundan hotspot aç, iki bilgisayarı da ona bağla.\n"
                           "İki bilgisayarın adresi aynı rakamlarla başlamalı (ör. 192.168.43.x)."
                           if uzun_sure else "")
        for i, (ad, b) in enumerate(self.satirlar):
            if i < len(oyuncular):
                o = oyuncular[i]
                ad.text = f"{o['ad']}\n<gray>{o['ip']}"
                ad.enabled = b.enabled = True
                if o["mesgul"]:
                    b.text, b.color = "Oyunda", color.hex("#495057")
                    b.on_click = Func(lambda: None)
                else:
                    b.text, b.color = "Davet Et", YESIL
                    b.on_click = Func(self.u.davet_et, o)
            else:
                ad.enabled = b.enabled = False

    def update(self):
        if self.katil_panel.enabled:
            self._arama_suresi += time.dt
            self._liste_zamani -= time.dt
            if self._liste_zamani <= 0:
                self._liste_zamani = 1.0
                self.listeyi_yenile()

    def guncelleme_goster(self, surum, adres):
        p = self.guncelleme_panel
        for c in list(p.children):
            destroy(c)
        p.enabled = True
        Entity(parent=p, model="quad", scale=(0.66, 0.3), position=(0.24, 0.3), color=color.hex("#2B8A3E").tint(-0.3))
        Text(parent=p, text=f"Yeni sürüm hazır: {surum}", position=(0.24, 0.39), origin=(0, 0), scale=1.3)
        self.ilerleme = Text(parent=p, text=f"Şu anki sürüm v{__version__}", position=(0.24, 0.33), origin=(0, 0),
                             scale=0.9, color=color.light_gray)
        dugme("Şimdi Güncelle", 0.24, YESIL, 0.11, genislik=0.28, parent=p,
              on_click=lambda: self.u.guncelle(adres))
        dugme("Sonra", 0.24, color.hex("#495057"), 0.42, genislik=0.2, parent=p,
              on_click=lambda: setattr(p, "enabled", False))


class Hud(Entity):
    def __init__(self):
        super().__init__(parent=camera.ui)
        Entity(parent=self, model="quad", scale=(2, 0.13), y=0.44, color=color.rgba(0.05, 0.06, 0.1, 0.72))
        self.durum = Text(parent=self, text="", y=0.44, origin=(0, 0), scale=1.7, color=color.white)
        self.durum.background = False
        self.sure_arka = Entity(parent=self, model="circle", scale=0.12, position=(0.78, 0.28),
                                color=color.rgba(0, 0, 0, 0.5))
        self.sure = Text(parent=self, text="", position=(0.78, 0.28), origin=(0, 0), scale=2.4)
        self.skor = Text(parent=self, text="", position=(-0.86, 0.36), origin=(-1, 0.5), scale=1.1)
        self.menu_dugme = dugme("Menü (Esc)", 0.44, color.hex("#495057"), 0.76, genislik=0.2, parent=self)
        self.son_panel = Entity(parent=self, enabled=False)
        self.sonuc = Text(parent=self.son_panel, text="", y=0.2, origin=(0, 0), scale=5)
        self.tekrar = dugme("Tekrar Oyna", -0.4, YESIL, -0.13, genislik=0.24, parent=self.son_panel)
        self.ana_menu = dugme("Ana Menü", -0.4, color.hex("#495057"), 0.13, genislik=0.24, parent=self.son_panel)
        self.zaman = 0

    def sure_goster(self, kalan):
        if kalan is None:
            self.sure.text = ""
            self.sure_arka.enabled = False
            return
        self.sure_arka.enabled = True
        self.sure.text = str(max(0, math.ceil(kalan)))
        self.sure.color = color.hex("#FF6B6B") if kalan <= 3 else color.white

    def update(self):
        self.zaman += time.dt
        if self.son_panel.enabled:
            s = 5 + math.sin(self.zaman * 6) * 0.35
            self.sonuc.scale = s
            if getattr(self, "gokkusagi", False):
                self.sonuc.color = color.hsv((self.zaman * 120) % 360, 0.7, 1)


class Uygulama(Entity):
    def __init__(self):
        super().__init__()
        self.zorluk = ORTA
        self.zaman_modu = False
        self.mod = None
        self.oda = Oda()
        self.hucreler = Hucreler()
        self.murekkep = Murekkep()
        self.karakter = {"X": Karakter("X"), "O": Karakter("O")}
        self.hud = Hud()
        self.hud.enabled = False
        self.hud.menu_dugme.on_click = self.menuye_don
        self.hud.tekrar.on_click = self.tekrar_iste
        self.hud.ana_menu.on_click = self.menuye_don
        self.menu = Menu(self)
        self.baglanti = None
        self.bekleme_paneli = None
        self.kutlama = None
        self.animasyon = False
        self.bekleyen = []
        self.oyun = None
        self.kalan = None
        self.kamera_aci = 0.0
        self.kamera_aci_hedef = 0.0
        self.menu_acisi = 0
        self.skor = {"X": 0, "O": 0, "B": 0}
        self.baslayan = "X"
        self.demo_anim = None
        self.demo_oyun = None
        self.demo_bekle = 1.0
        self.demo_sayac = 0
        self._guncelleme = None
        self._ilerleme = None
        self.guncelleme_paneli = None
        self._baglanma_sonucu = None
        self.davet_paneli = None
        self.davet_beklenen = None
        try:
            self.kesif = Kesif().baslat()
        except OSError as hata:
            guncelleme.log(f"ağ taraması başlatılamadı: {hata}")
            self.kesif = None
        self.menuye_don()
        guncelleme.arka_planda_kontrol_et(lambda s, a: setattr(self, "_guncelleme", (s, a)))
        invoke(self._guncelleme_yok_mu, delay=8)

    # ------------------------------------------------------------ menü / modlar
    def _guncelleme_yok_mu(self):
        if self._guncelleme is None and self.menu.surum_yazi:
            self.menu.surum_yazi.text = "Oyun güncel"

    def menuye_don(self):
        self._oyun_animasyonunu_durdur()
        self.davet_beklenen = None
        if hasattr(self, "demo_anim"):
            self._demo_durdur()
        self._baglantiyi_kapat()
        self._kutlamayi_kaldir()
        self.mod = None
        self.oyun = None
        self.animasyon = False
        self.kalan = None
        for k in self.karakter.values():
            k.dans = k.uzgun = False
            k.kafayi_gizle(False)
            karakter_dinlenmeye_al(k)
        self.murekkep.temizle()
        self.hud.enabled = False
        self.hud.son_panel.enabled = False
        self.hucreler.vurgula(None)
        self.menu.enabled = True
        self.menu.katil_panel.enabled = False
        camera.fov = 60

    def oyunu_baslat(self, mod, benim=None):
        ses.cal("tikla")
        self._demo_durdur()
        self.menu.enabled = False
        self.mod = mod
        self.benim = benim or "X"
        self.skor = {"X": 0, "O": 0, "B": 0}
        self.baslayan = "X"
        self.hud.enabled = True
        camera.fov = 80
        self.yeni_el()

    def guvenlik_duvari(self):
        """Windows güvenlik duvarı izni (oturum başına bir kez kontrol edilir)."""
        if getattr(self, "_duvar_kontrol", False):
            return
        self._duvar_kontrol = True
        try:
            guncelleme.log(f"güvenlik duvarı: {guvenlik_duvari_izni_iste()}")
        except Exception as hata:
            guncelleme.log(f"güvenlik duvarı hatası: {hata}")

    def davet_et(self, oyuncu):
        """Seçilen oyuncu için oda açar ve ona davet gönderir."""
        if not self.oda_ac(davet_edilen=oyuncu["ad"]):
            return
        self.davet_beklenen = oyuncu["id"]
        self.kesif.davet_et(oyuncu["id"], self.baglanti.port)

    def daveti_goster(self, m):
        self._davet_kapat()
        p = Entity(parent=camera.ui, z=-0.2)
        Entity(parent=p, model="quad", scale=(0.86, 0.36), y=0.05, z=0.05, color=color.hex("#1F5130"))
        Text(parent=p, text="Davet geldi!", y=0.17, origin=(0, 0), scale=1.8, color=color.hex("#FFE066"))
        Text(parent=p, text=f"{m.get('ad', 'Biri')} seni XOX oynamaya davet ediyor", y=0.09, origin=(0, 0),
             scale=1.1)
        dugme("Kabul Et", -0.02, YESIL, -0.13, genislik=0.24, parent=p, on_click=lambda: self._davete_cevap(m, True))
        dugme("Reddet", -0.02, color.hex("#C92A2A"), 0.13, genislik=0.24, parent=p,
              on_click=lambda: self._davete_cevap(m, False))
        self.davet_paneli = p
        ses.cal("fanfar", 0.4, hiz=1.5)
        invoke(self._davet_zaman_asimi, p, m, delay=20)

    def _davet_zaman_asimi(self, panel, m):
        if self.davet_paneli is panel:
            self._davete_cevap(m, False)

    def _davet_kapat(self):
        if getattr(self, "davet_paneli", None) is not None:
            destroy(self.davet_paneli)
            self.davet_paneli = None

    def _davete_cevap(self, m, kabul):
        self._davet_kapat()
        if self.kesif:
            self.kesif.cevapla(m["id"], kabul)
        if kabul:
            self.guvenlik_duvari()
            self.menu.katil_panel.enabled = False
            self.odaya_katil(f"{m['ip']}:{int(m['port'])}")

    def kesif_mesaji(self, m):
        if m.get("tip") == "davet":
            if self.mod is None and self.baglanti is None and getattr(self, "davet_paneli", None) is None:
                self.daveti_goster(m)
            elif self.kesif:
                self.kesif.cevapla(m["id"], False)  # oyunda ya da meşgul
        elif m.get("tip") == "cevap" and m.get("id") == getattr(self, "davet_beklenen", None):
            if not m.get("kabul") and self.mod is None:
                self.davet_beklenen = None
                self.menuye_don()
                Bildirim(f"{m.get('ad', 'Rakip')} daveti kabul etmedi", color.hex("#FFA94D"), 3)

    def oda_ac(self, davet_edilen=None):
        ses.cal("tikla")
        self.guvenlik_duvari()
        try:
            sunucu = sunucu_ac()
        except OSError as hata:
            Bildirim(f"Oda açılamadı, hiçbir port açılamadı\n{hata}", color.hex("#FF8787"), 5)
            return False
        sunucu.baglanti_bekle()
        ek = "" if sunucu.port == VARSAYILAN_PORT else f":{sunucu.port}"
        adres = "\n".join(ip + ek for ip in tum_ipler()[:3])
        self.baglanti = sunucu
        self.menu.enabled = False
        self.menu.katil_panel.enabled = False
        if davet_edilen:
            self._bekleme_goster(f"{davet_edilen} davet edildi!\n\nCevap bekleniyor…\n\n"
                                 f"(Senin adresin: {adres})")
        else:
            self._bekleme_goster(f"Oda açıldı!\n\nArkadaşın 'Odaya Katıl' listesinde seni görecek\n"
                                 f"ya da şu adresi yazabilir:\n\n{adres}\n\nRakip bekleniyor…")
        return True

    def odaya_katil(self, ip):
        ses.cal("tikla")
        if not ip or ip.partition(":")[0].count(".") != 3:
            Bildirim("Geçerli bir IP adresi yazın (ör. 192.168.1.25)", color.hex("#FF8787"))
            return
        self.menu.enabled = False
        self._bekleme_goster(f"{ip} adresine bağlanılıyor…")
        istemci = Istemci()

        def baglan():
            try:
                istemci.herhangi_porta_baglan(ip)
                self._baglanma_sonucu = ("tamam", istemci)
            except OSError as hata:
                self._baglanma_sonucu = ("hata", hata)
        threading.Thread(target=baglan, daemon=True).start()

    def _bekleme_goster(self, metin):
        self._bekleme_kapat()
        p = Entity(parent=camera.ui)
        Entity(parent=p, model="quad", scale=(0.9, 0.6), color=PANEL)
        Text(parent=p, text=metin, origin=(0, 0), y=0.05, scale=1.15, color=color.white)
        dugme("Vazgeç", -0.22, color.hex("#C92A2A"), 0, genislik=0.22, parent=p, on_click=self.menuye_don)
        self.bekleme_paneli = p

    def _bekleme_kapat(self):
        if self.bekleme_paneli is not None:
            destroy(self.bekleme_paneli)
            self.bekleme_paneli = None

    def _baglantiyi_kapat(self):
        self._bekleme_kapat()
        if self.baglanti is not None:
            self.baglanti.gonder({"tip": "cikis"}) if self.baglanti.sock else None
            self.baglanti.kapat()
            self.baglanti = None

    def _kutlamayi_kaldir(self):
        if self.kutlama is not None:
            self.kutlama.temizle()
            self.kutlama = None

    # ------------------------------------------------------------ oyun akışı
    def yeni_el(self):
        self._oyun_animasyonunu_durdur()
        self._kutlamayi_kaldir()
        self.murekkep.temizle()
        self.hud.son_panel.enabled = False
        self.oyun = Oyun(baslayan=self.baslayan)
        self.baslayan = rakip(self.baslayan)
        self.animasyon = False
        self.bekleyen = []
        for k in self.karakter.values():
            k.dans = k.uzgun = False
            karakter_dinlenmeye_al(k)
        self.kamerayi_yerlestir(anlik=True)
        self.tur_basla()

    def kamera_koltugu(self):
        if self.mod == IKI_KISI:
            return self.oyun.sira
        return self.benim

    def kamerayi_yerlestir(self, anlik=False):
        koltuk = self.kamera_koltugu()
        for isaret, k in self.karakter.items():
            k.kafayi_gizle(isaret == koltuk)
        self.kamera_aci_hedef = 0.0 if koltuk == "X" else 180.0
        if anlik:
            self.kamera_aci = self.kamera_aci_hedef
            self._kamerayi_aciya_koy()

    def _kamerayi_aciya_koy(self):
        """Kamera masanın etrafında döner: 0 derece X'in koltuğu, 180 derece O'nun koltuğu."""
        a = math.radians(self.kamera_aci)
        ilerleme = abs(self.kamera_aci) / 180.0
        bombe = math.sin(ilerleme * math.pi) * (0 if self.kamera_aci in (0.0, 180.0) else 0.35)

        def dondur(x, y, z):
            return Vec3(x * math.cos(a) + z * math.sin(a), y, -x * math.sin(a) + z * math.cos(a))
        goz = dondur(0, 1.52, -0.92) + Vec3(0, bombe, 0)
        bak = dondur(0, 0.99, 0.3)
        camera.position = goz
        kameraya_bak(bak)

    def kontrol_bende(self):
        """Şu an sırası gelen oyuncuyu bu bilgisayardaki kişi mi oynuyor?"""
        if self.oyun is None or self.oyun.bitti or self.animasyon:
            return False
        if self.mod == IKI_KISI:
            return True
        return self.oyun.sira == self.benim

    def tur_basla(self):
        self.kalan = ZAMAN_SINIRI if self.zaman_modu else None
        self.durum_yaz()
        if self.mod == BOT and self.oyun.sira != self.benim and not self.oyun.bitti:
            invoke(self.bot_oyna, delay=0.8)

    def durum_yaz(self):
        s = self.oyun.sira
        if self.mod == IKI_KISI:
            yazi = f"Sıra: {s} oyuncusu"
        elif s == self.benim:
            yazi = f"Sıra sende ({s})"
        elif self.mod == BOT:
            yazi = "Bot düşünüyor…"
        else:
            yazi = f"Rakip düşünüyor… ({s})"
        self.hud.durum.text = yazi
        self.hud.durum.color = color.hex("#91A7FF") if s == "X" else color.hex("#FFA94D")
        adlar = {"X": "X", "O": "O"}
        if self.mod == BOT:
            adlar = {self.benim: "Sen", rakip(self.benim): "Bot"}
        elif self.mod == AG:
            adlar = {self.benim: "Sen", rakip(self.benim): "Rakip"}
        self.hud.skor.text = (f"{adlar['X']} (X): {self.skor['X']}\n{adlar['O']} (O): {self.skor['O']}\n"
                              f"Berabere: {self.skor['B']}")

    def bot_oyna(self):
        if self.mod != BOT or self.oyun is None or self.oyun.bitti or self.animasyon:
            return
        if self.oyun.sira == self.benim:
            return
        self.hamle_baslat(hamle_sec(self.oyun.tahta, self.oyun.sira, self.zorluk))

    def tikla(self, kare):
        if not self.kontrol_bende() or self.oyun.tahta[kare]:
            return
        if self.mod == AG:
            self.baglanti.gonder({"tip": "hamle", "kare": kare})
        self.hamle_baslat(kare)

    def hamle_baslat(self, kare):
        isaret = self.oyun.sira
        self.oyun.hamle_yap(kare)
        self.animasyon = True
        self.kalan = None
        self.hucreler.vurgula(None)
        ses.cal("kalem", 0.6, dongu=True)
        self.hud.durum.text = "Sen çiziyorsun…" if (self.mod != IKI_KISI and isaret == self.benim) else \
            f"{isaret} çiziyor…"
        self.oyun_anim = CizimAnimasyonu(self.karakter[isaret], self.murekkep, kare, isaret, self.hamle_bitti)

    def _oyun_animasyonunu_durdur(self):
        """Yarıda kalan çizimi durdurur (menüye dönünce ya da yeni el başlayınca)."""
        if getattr(self, "oyun_anim", None) is not None:
            destroy(self.oyun_anim)
            self.oyun_anim = None
        ses.durdur("kalem")

    def hamle_bitti(self):
        ses.durdur("kalem")
        self.oyun_anim = None
        self.animasyon = False
        if self.oyun is None:  # çizim sürerken menüye dönülmüş
            return
        if self.oyun.bitti:
            self.el_bitti()
            return
        if self.mod == IKI_KISI:
            self.kamerayi_yerlestir()
        self.tur_basla()
        if self.bekleyen:
            self.mesaj_isle(self.bekleyen.pop(0))

    def sure_doldu(self):
        kaybeden = self.oyun.sira
        self.oyun.sure_doldu()
        if self.mod == AG:
            self.baglanti.gonder({"tip": "pas"})
        Bildirim(f"Süre doldu! {kaybeden} hamle hakkını kaybetti", color.hex("#FFA94D"))
        if self.mod == IKI_KISI:
            self.kamerayi_yerlestir()
        self.tur_basla()

    def el_bitti(self):
        self.kalan = None
        kazanan = self.oyun.kazanan
        hud = self.hud
        hud.gokkusagi = False
        if kazanan:
            self.skor[kazanan] += 1
            kazandim = self.mod == IKI_KISI or kazanan == self.benim
            self.karakter[kazanan].dans = True
            self.karakter[rakip(kazanan)].uzgun = True
            self.kutlama = Kutlama(self.oyun.kazanan_hat, OYUNCU_RENK[kazanan], buyuk=kazandim)
            if self.mod == IKI_KISI:
                hud.sonuc.text, hud.gokkusagi = f"{kazanan} KAZANDI!", True
            elif kazandim:
                hud.sonuc.text, hud.gokkusagi = "KAZANDIN!", True
            else:
                hud.sonuc.text = "KAYBETTİN"
                hud.sonuc.color = color.hex("#FF6B6B")
                ses.cal("kaybet", 0.6)
        else:
            self.skor["B"] += 1
            hud.sonuc.text = "BERABERE"
            hud.sonuc.color = color.hex("#FFE066")
        self.durum_yaz()
        hud.durum.text = "El bitti"
        hud.son_panel.enabled = True
        hud.tekrar.enabled = False
        invoke(setattr, hud.tekrar, "enabled", True, delay=1.2)

    def tekrar_iste(self):
        ses.cal("tikla")
        if self.mod == AG:
            if self.baglanti is None:
                return
            self.baglanti.gonder({"tip": "yeniden"})
        self.yeni_el()

    # ------------------------------------------------------------ ağ mesajları
    def mesaj_isle(self, m):
        tip = m.get("tip")
        if tip == "baglandi":  # sunucu tarafı
            self.baglanti.gonder({"tip": "ayar", "zaman": self.zaman_modu})
            self._bekleme_kapat()
            Bildirim("Rakip bağlandı! Sen X'sin, iyi oyunlar", color.hex("#8CE99A"))
            self.oyunu_baslat(AG, benim="X")
        elif tip == "ayar":  # istemci tarafı
            self.zaman_modu = bool(m.get("zaman"))
            self.menu.yazilari_guncelle()
            self._bekleme_kapat()
            Bildirim("Odaya katıldın! Sen O'sun, iyi oyunlar", color.hex("#8CE99A"))
            self.oyunu_baslat(AG, benim="O")
        elif self.oyun is None:
            return
        elif self.animasyon and tip in ("hamle", "pas", "yeniden"):
            self.bekleyen.append(m)
        elif tip == "hamle" and not self.oyun.bitti and self.oyun.sira != self.benim:
            kare = int(m["kare"])
            if 0 <= kare <= 8 and not self.oyun.tahta[kare]:
                self.hamle_baslat(kare)
        elif tip == "pas" and not self.oyun.bitti and self.oyun.sira != self.benim:
            self.oyun.sure_doldu()
            Bildirim("Rakibin süresi doldu, sıra sende!", color.hex("#8CE99A"))
            self.tur_basla()
        elif tip == "yeniden":
            self.yeni_el()
        elif tip in ("koptu", "cikis"):
            Bildirim("Rakip oyundan ayrıldı", color.hex("#FF8787"), 3)
            self.baglanti.kapat()
            self.baglanti = None
            invoke(self.menuye_don, delay=2.5)

    # ------------------------------------------------------------ menüdeki gösteri maçı
    def _demo_durdur(self):
        if self.demo_anim is not None:
            destroy(self.demo_anim)
            self.demo_anim = None
        self.demo_oyun = None
        self.demo_bekle = 1.0
        self._kutlamayi_kaldir()
        self.murekkep.temizle()
        for k in self.karakter.values():
            k.dans = k.uzgun = False
            karakter_dinlenmeye_al(k)

    def _demo_guncelle(self):
        if self.demo_anim is not None:
            return
        self.demo_bekle -= time.dt
        if self.demo_bekle > 0:
            return
        if self.demo_oyun is None or self.demo_oyun.bitti:
            self._demo_durdur()
            self.demo_oyun = Oyun(baslayan="X" if self.demo_sayac % 2 == 0 else "O")
            self.demo_sayac += 1
            self.demo_bekle = 0.8
            return
        o = self.demo_oyun
        isaret = o.sira
        kare = hamle_sec(o.tahta, isaret, ORTA)
        o.hamle_yap(kare)
        self.demo_anim = CizimAnimasyonu(self.karakter[isaret], self.murekkep, kare, isaret, self._demo_hamle_bitti)

    def _demo_hamle_bitti(self):
        self.demo_anim = None
        self.demo_bekle = 0.5
        o = self.demo_oyun
        if o is not None and o.bitti:
            self.demo_bekle = 4.0
            if o.kazanan:
                self.karakter[o.kazanan].dans = True
                self.karakter[rakip(o.kazanan)].uzgun = True
                self.kutlama = Kutlama(o.kazanan_hat, OYUNCU_RENK[o.kazanan], buyuk=False)

    # ------------------------------------------------------------ güncelleme
    def otomatik_guncelle(self, surum, adres):
        """Açılışta yeni sürüm bulununca kullanıcıya sormadan günceller."""
        self.menu.enabled = False
        p = Entity(parent=camera.ui)
        Entity(parent=p, model="quad", scale=(3, 2), color=color.rgba(0.04, 0.05, 0.09, 0.92))
        Text(parent=p, text="Yeni sürüm bulundu!", y=0.12, origin=(0, 0), scale=2.4, color=color.white)
        Text(parent=p, text=f"v{__version__}  >  {surum}", y=0.04, origin=(0, 0), scale=1.3,
             color=color.hex("#FCC419"))
        self.ilerleme_yazi = Text(parent=p, text="İndiriliyor… %0", y=-0.06, origin=(0, 0), scale=1.2)
        self.ilerleme_cubuk = Entity(parent=p, model="quad", origin=(-0.5, 0), position=(-0.3, -0.14),
                                     scale=(0.001, 0.02), color=color.hex("#51CF66"))
        Entity(parent=p, model="quad", origin=(-0.5, 0), position=(-0.3, -0.14), scale=(0.6, 0.02),
               color=color.rgba(1, 1, 1, 0.15), z=0.01)
        Text(parent=p, text="Oyun birazdan yeni sürümle kendiliğinden açılacak", y=-0.22, origin=(0, 0),
             scale=0.9, color=color.light_gray)
        self.guncelleme_paneli = p
        self.guncelle(adres)

    def guncelle(self, adres):
        if self._ilerleme is not None:
            return  # indirme zaten sürüyor, tekrar tıklamalar yeni indirme başlatmaz
        self._ilerleme = 0.0
        if getattr(self.menu, "ilerleme", None) is not None:
            self.menu.ilerleme.text = "İndiriliyor… %0"

        def indir():
            try:
                guncelleme.indir_ve_baslat(adres, lambda o: setattr(self, "_ilerleme", o))
                self._guncelleme = "kapat"
            except Exception as hata:
                guncelleme.log(f"indirme hatası: {hata}")
                self._guncelleme = ("hata", str(hata))
        threading.Thread(target=indir, daemon=True).start()

    # ------------------------------------------------------------ kare döngüsü
    def update(self):
        if self._ilerleme is not None:
            yazi = f"İndiriliyor… %{int(self._ilerleme * 100)}"
            if getattr(self.menu, "ilerleme", None) is not None:
                self.menu.ilerleme.text = yazi
            if self.guncelleme_paneli is not None:
                self.ilerleme_yazi.text = yazi
                self.ilerleme_cubuk.scale_x = max(0.001, 0.6 * self._ilerleme)
        if self._guncelleme and (self.mod is None or self._guncelleme == "kapat"):
            g, self._guncelleme = self._guncelleme, None
            if g == "kapat":
                application.quit()
            elif g[0] == "hata":
                self._ilerleme = None
                if self.guncelleme_paneli is not None:
                    destroy(self.guncelleme_paneli)
                    self.guncelleme_paneli = None
                    self.menu.enabled = True
                Bildirim("Güncelleme indirilemedi, oyun bu sürümle devam ediyor", color.hex("#FFA94D"), 3)
            else:
                self.menu.surum_yazi.text = f"Yeni sürüm var: {g[0]}"
                if guncelleme.exe_mi() and guncelleme.otomatik_deneme_izni(g[0]):
                    self.otomatik_guncelle(*g)
                else:
                    self.menu.guncelleme_goster(*g)

        if self.kesif is not None:
            self.kesif.mesgul = self.mod is not None or self.baglanti is not None
            while not self.kesif.gelenler.empty():
                self.kesif_mesaji(self.kesif.gelenler.get())

        if self._baglanma_sonucu is not None:
            durum, veri = self._baglanma_sonucu
            self._baglanma_sonucu = None
            if durum == "tamam":
                self.baglanti = veri
                self._bekleme_goster("Bağlandı! Oyun başlıyor…")
            else:
                self.menuye_don()
                if isinstance(veri, (TimeoutError, socket.timeout)) or "timed out" in str(veri):
                    neden = ("Karşı taraf cevap vermedi. Ya odayı açan bilgisayarda güvenlik duvarı izni\n"
                             "verilmedi ya da Wi-Fi cihazların birbirine bağlanmasını engelliyor\n"
                             "(okul/kafe ağları). Telefondan hotspot açıp ikiniz ona bağlanın.")
                else:
                    neden = "IP doğru mu, oda açık mı?"
                Bildirim(f"Bağlanılamadı. {neden}\n{veri}", color.hex("#FF8787"), 6)

        if self.baglanti is not None:
            while not self.baglanti.gelenler.empty():
                self.mesaj_isle(self.baglanti.gelenler.get())
                if self.baglanti is None:
                    break

        self.menu.ucanlar.enabled = self.mod is None
        if self.mod is None:  # menüde sinematik kamera, arkada botlar kendi aralarında oynar
            self._demo_guncelle()
            self.menu_acisi += time.dt * 8
            a = math.radians(self.menu_acisi)
            camera.position = (math.sin(a) * 2.6, 1.9, math.cos(a) * 2.6)
            kameraya_bak(Vec3(0, 0.9, 0))
            return

        if self.kamera_aci != self.kamera_aci_hedef:
            fark = self.kamera_aci_hedef - self.kamera_aci
            adim = math.copysign(min(abs(fark), 200 * time.dt), fark)
            self.kamera_aci += adim
        self._kamerayi_aciya_koy()

        # fareyle kare seçme
        if self.kontrol_bende():
            h = mouse.hovered_entity
            kare = getattr(h, "kare", None)
            self.hucreler.vurgula(kare if kare is not None and not self.oyun.tahta[kare] else None)
        else:
            self.hucreler.vurgula(None)

        # zaman modu
        if self.kalan is not None and not self.animasyon and self.oyun and not self.oyun.bitti:
            onceki = self.kalan
            self.kalan -= time.dt
            if math.ceil(self.kalan) != math.ceil(onceki) and self.kalan <= 3 and self.kalan > 0:
                ses.cal("tik", 0.5)
            self.hud.sure_goster(self.kalan)
            if self.kalan <= 0:
                bende = self.mod == IKI_KISI or self.oyun.sira == self.benim
                if bende:
                    self.sure_doldu()
                else:
                    self.kalan = 0  # rakibin 'pas' mesajını bekle
        else:
            self.hud.sure_goster(self.kalan if self.kalan is not None and self.oyun and not self.oyun.bitti
                                 else None)

    def input(self, tus):
        if tus == "left mouse down" and self.mod is not None:
            kare = getattr(mouse.hovered_entity, "kare", None)
            if kare is not None:
                self.tikla(kare)
        elif tus == "escape" and self.mod is not None:
            self.menuye_don()


def duman_testi(cikti):
    """Paketlenmiş exe'nin modülleri ve sesleri yükleyebildiğini doğrular (CI'da kullanılır)."""
    import os
    import tempfile
    import panda3d.core  # noqa: F401
    import ursina  # noqa: F401
    from . import kutlama, sahne  # noqa: F401
    ses._uret(tempfile.mkdtemp())
    with open(cikti, "w", encoding="utf-8") as f:
        f.write(f"XOX {__version__} tamam {os.path.basename(sys.executable)}")


def calistir():
    import os
    if len(sys.argv) >= 4 and sys.argv[1] == "--guncellemeyi-uygula":
        guncelleme.guncellemeyi_uygula(sys.argv[2], [int(p) for p in sys.argv[3].split(",") if p.strip()])
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--indirme-testi":
        # CI: paketlenmiş exe'nin GitHub'dan son sürümü gerçekten indirebildiğini doğrular
        import tempfile
        surum, adres = guncelleme.son_surumu_getir()
        boyut = guncelleme.indir(adres, os.path.join(tempfile.gettempdir(), "XOX-indirme-testi.exe"))
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            f.write(f"indirildi {surum} {boyut}")
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--duman-testi":
        duman_testi(sys.argv[2])
        return
    import os
    import traceback
    from panda3d.core import Filename

    eski_kanca = sys.excepthook

    def hatayi_kaydet(tur, deger, iz):
        guncelleme.log("HATA " + "".join(traceback.format_exception(tur, deger, iz)))
        eski_kanca(tur, deger, iz)
    sys.excepthook = hatayi_kaydet
    kok = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ikon = Filename.fromOsSpecific(os.path.join(kok, "xox.ico")).getFullpath()
    app = Ursina(title=f"XOX 3D  v{__version__}", icon=ikon, borderless=False, development_mode=False,
                 size=(1280, 720), vsync=True)
    window.color = color.hex("#1B1E2B")
    window.exit_button.visible = False
    window.fps_counter.enabled = False
    isiklari_kur()
    ses.yukle()
    Uygulama()
    app.run()
