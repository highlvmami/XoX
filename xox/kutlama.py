"""Kazanma kutlaması: konfeti yağmuru, havai fişekler, kazanma çizgisi."""

import math
import random

from ursina import Entity, Vec3, color, destroy, time

from . import ses
from .cizim import TAHTA_Y, kare_merkezi

PARLAK = [color.hex(h) for h in ("#FF6B6B", "#FCC419", "#51CF66", "#339AF0", "#CC5DE8",
                                  "#FF922B", "#22B8CF", "#F06595", "#FFFFFF")]


def _parlak(e):
    e.setLightOff()  # ışıktan etkilenmesin, kendi rengiyle parlasın
    return e


class Konfeti(Entity):
    def __init__(self, merkez, adet=220):
        super().__init__()
        self.parcalar = []
        for _ in range(adet):
            p = _parlak(Entity(parent=self, model="quad", double_sided=True,
                               color=random.choice(PARLAK), scale=(0.035, 0.02)))
            p.position = merkez + Vec3(random.uniform(-1.6, 1.6), random.uniform(1.2, 3.2),
                                       random.uniform(-1.2, 1.2))
            p.hiz = Vec3(random.uniform(-0.2, 0.2), random.uniform(-0.9, -0.4), random.uniform(-0.2, 0.2))
            p.donus = Vec3(*(random.uniform(-400, 400) for _ in range(3)))
            p.faz = random.uniform(0, 6.28)
            self.parcalar.append(p)

    def update(self):
        for p in self.parcalar:
            p.faz += time.dt * 4
            p.position += (p.hiz + Vec3(math.sin(p.faz) * 0.3, 0, 0)) * time.dt
            p.rotation += p.donus * time.dt
            if p.y < 0.02:
                p.y = 0.02
                p.hiz = Vec3(0, 0, 0)
                p.donus = Vec3(0, 0, 0)


class HavaiFisek(Entity):
    """Yükselip patlayan, parçaları yerçekimiyle düşüp sönen havai fişek."""

    def __init__(self, baslangic, yukseklik):
        super().__init__()
        self.renk = random.choice(PARLAK[:-1])
        self.roket = _parlak(Entity(parent=self, model="sphere", scale=0.05, color=color.white, position=baslangic))
        self.hedef_y = baslangic.y + yukseklik
        self.parcalar = []
        self.sure = 0

    def update(self):
        if self.roket is not None:
            self.roket.y += time.dt * 4.5
            if self.roket.y >= self.hedef_y:
                self._patla(self.roket.position)
                destroy(self.roket)
                self.roket = None
            return
        self.sure += time.dt
        for p in self.parcalar:
            p.hiz.y -= 1.6 * time.dt
            p.position += p.hiz * time.dt
            p.scale *= (1 - time.dt * 0.9)
        if self.sure > 2.2:
            destroy(self)

    def _patla(self, merkez):
        ses.cal("patlama", 0.5, hiz=random.uniform(0.8, 1.2))
        ikinci = random.choice(PARLAK[:-1])
        for i in range(70):
            u, v = random.uniform(0, 6.283), random.uniform(-1, 1)
            yon = Vec3(math.sqrt(1 - v * v) * math.cos(u), v, math.sqrt(1 - v * v) * math.sin(u))
            p = _parlak(Entity(parent=self, model="sphere", scale=0.045,
                               color=self.renk if i % 3 else ikinci, position=merkez))
            p.hiz = yon * random.uniform(1.2, 1.8)
            self.parcalar.append(p)


class KazanmaCizgisi(Entity):
    """Kazanan üç kareyi birleştiren, uzayarak çizilen parlak çizgi."""

    def __init__(self, hat, renk):
        super().__init__()
        a, b = Vec3(*kare_merkezi(hat[0])), Vec3(*kare_merkezi(hat[2]))
        yon = (b - a).normalized()
        self.a, self.b = a - yon * 0.09, b + yon * 0.09
        self.cizgi = _parlak(Entity(parent=self, model="cube", color=renk))
        self.t = 0

    def update(self):
        self.t = min(1, self.t + time.dt * 2.2)
        son = self.a + (self.b - self.a) * self.t
        orta = (self.a + son) / 2
        self.cizgi.position = Vec3(orta.x, TAHTA_Y + 0.006, orta.z)
        uzunluk = max((son - self.a).length(), 1e-3)
        self.cizgi.look_at(Vec3(son.x, TAHTA_Y + 0.006, son.z))
        self.cizgi.scale = (0.03, 0.006, uzunluk)


class Kutlama(Entity):
    """Tüm kutlama efektlerini yönetir; temizle() ile hepsi kaldırılır."""

    def __init__(self, hat, renk, buyuk=True):
        super().__init__()
        self.efektler = []
        if hat:
            self.efektler.append(KazanmaCizgisi(hat, renk))
        self.buyuk = buyuk
        self.zaman = 0
        self.sonraki_fisek = 0.3
        if buyuk:
            ses.cal("fanfar", 0.8)
            self.efektler.append(Konfeti(Vec3(0, 0, 0)))

    def update(self):
        if not self.buyuk:
            return
        self.zaman += time.dt
        self.sonraki_fisek -= time.dt
        if self.sonraki_fisek <= 0 and self.zaman < 9:
            self.sonraki_fisek = random.uniform(0.25, 0.6)
            x = random.uniform(-3.5, 3.5)
            z = random.choice((random.uniform(2.5, 4.5), random.uniform(-4.5, -2.5)))
            self.efektler.append(HavaiFisek(Vec3(x, 0.4, z), random.uniform(1.3, 2.1)))

    def temizle(self):
        for e in self.efektler:
            if e:
                destroy(e)
        destroy(self)
