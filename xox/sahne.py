"""3D sahne: oda, masa, tahta, karakterler, kalemle çizim animasyonu."""

import math
import random

from ursina import (Entity, Vec3, color, curve, destroy, lerp, time)

from .cizim import (KARE_BOYU, TAHTA_Y, hareket_plani, iki_kemik_ik, isaret_yollari,
                    kare_merkezi, uzaklik)

TEN = color.hex("#F2C9A0")
OYUNCU_RENK = {"X": color.hex("#3B5BDB"), "O": color.hex("#E8590C")}
MUREKKEP = {"X": color.hex("#1C3AA9"), "O": color.hex("#C2410C")}
SAC = {"X": color.hex("#3D2B1F"), "O": color.hex("#E0B04A")}
KOL_UST, KOL_ALT = 0.42, 0.46
KOLTUK_Z = 0.78


ISIKLI_SHADER = None


def _isikli_shader():
    """Basit ışıklı GLSL shader: ortam ışığı + iki yönlü ışık + masa lambası.

    Panda3D'nin sabit fonksiyonlu ışıkları bazı ekran kartlarında her şeyi siyah çizdiği için
    ışık hesabı doğrudan bu shader'da yapılır (arayüzün kullandığı shader sürümüyle aynı).
    """
    from ursina.shader import Shader
    return Shader(name="xox_isikli", language=Shader.GLSL, vertex="""#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 dunya_normal;
out vec3 dunya_konum;
out vec4 kose_rengi;
out vec2 uv;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    dunya_normal = normalize(mat3(p3d_ModelMatrix) * p3d_Normal);
    dunya_konum = (p3d_ModelMatrix * p3d_Vertex).xyz;
    kose_rengi = p3d_Color;
    uv = p3d_MultiTexCoord0;
}
""", fragment="""#version 140
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
in vec3 dunya_normal;
in vec3 dunya_konum;
in vec4 kose_rengi;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec3 n = normalize(dunya_normal);
    vec3 gunes = normalize(vec3(0.45, 0.85, -0.35));
    vec3 dolgu = normalize(vec3(-0.5, 0.35, 0.65));
    vec3 lamba = vec3(0.0, 1.7, 0.0) - dunya_konum;
    float lamba_uz = length(lamba);
    float isik = 0.48
        + 0.42 * max(dot(n, gunes), 0.0)
        + 0.16 * max(dot(n, dolgu), 0.0)
        + 0.30 * max(dot(n, lamba / max(lamba_uz, 0.001)), 0.0) / (1.0 + 0.6 * lamba_uz * lamba_uz);
    vec4 renk = texture(p3d_Texture0, uv) * p3d_ColorScale * kose_rengi;
    fragColor = vec4(renk.rgb * isik * vec3(1.0, 0.97, 0.92), renk.a);
}
""")


def golgeli(**kw):
    """Işıktan etkilenen nesne."""
    global ISIKLI_SHADER
    if ISIKLI_SHADER is None:
        ISIKLI_SHADER = _isikli_shader()
    kw.setdefault("shader", ISIKLI_SHADER)
    return Entity(**kw)


def isiklari_kur():
    """Eski sürümle uyumluluk için duruyor; ışık artık golgeli() nesnelerin shader'ında."""


def iki_nokta_arasi(e, a, b, kalinlik):
    """Kutu modelini a'dan b'ye uzanan bir çubuk gibi yerleştirir."""
    a, b = Vec3(*a), Vec3(*b)
    uzunluk = (b - a).length()
    if not uzunluk > 1e-5:  # sıfır ya da NaN uzunluk dönüşümü bozar
        return False
    e.position = (a + b) / 2
    e.look_at(b)
    e.scale = (kalinlik, kalinlik, uzunluk)
    return True


class Oda(Entity):
    def __init__(self):
        super().__init__()
        golgeli(parent=self, model="plane", scale=14, color=color.hex("#8B6B4E"), y=0)     # zemin
        golgeli(parent=self, model="cube", scale=(14, 6, 0.2), position=(0, 3, 5), color=color.hex("#E9E3D8"))
        golgeli(parent=self, model="cube", scale=(14, 6, 0.2), position=(0, 3, -5), color=color.hex("#E9E3D8"))
        golgeli(parent=self, model="cube", scale=(0.2, 6, 10), position=(-6, 3, 0), color=color.hex("#DCD3C4"))
        golgeli(parent=self, model="cube", scale=(0.2, 6, 10), position=(6, 3, 0), color=color.hex("#DCD3C4"))
        golgeli(parent=self, model="cube", scale=(3.4, 0.02, 3), y=0.011, color=color.hex("#7A2E3A"))  # halı
        # masa
        golgeli(parent=self, model="cube", scale=(1.15, 0.06, 1.0), y=0.72, color=color.hex("#9C6B3F"))
        for x in (-0.5, 0.5):
            for z in (-0.42, 0.42):
                golgeli(parent=self, model="cube", scale=(0.06, 0.7, 0.06), position=(x, 0.36, z),
                        color=color.hex("#7A5230"))
        # tahta (kağıt) ve ızgara çizgileri
        golgeli(parent=self, model="cube", scale=(0.66, 0.004, 0.66), y=TAHTA_Y - 0.003, color=color.hex("#FBF8F0"))
        for i in (-0.5, 0.5):
            Entity(parent=self, model="cube", scale=(0.62, 0.003, 0.012), position=(0, TAHTA_Y, i * KARE_BOYU),
                   color=color.hex("#343A40"))
            Entity(parent=self, model="cube", scale=(0.012, 0.003, 0.62), position=(i * KARE_BOYU, TAHTA_Y, 0),
                   color=color.hex("#343A40"))
        # lamba
        Entity(parent=self, model="cube", scale=(0.02, 1.2, 0.02), position=(0, 2.4, 0), color=color.dark_gray)
        Entity(parent=self, model="sphere", scale=(0.5, 0.25, 0.5), position=(0, 1.8, 0),
               color=color.hex("#FFE8A3"))
        # duvarda pano
        Entity(parent=self, model="cube", scale=(1.6, 0.9, 0.03), position=(-2, 1.8, 4.88), color=color.hex("#2F4858"))
        Entity(parent=self, model="cube", scale=(1.6, 0.9, 0.03), position=(2, 1.8, -4.88), color=color.hex("#2F4858"))


class Hucreler(Entity):
    """Fareyle seçilebilen görünmez kareler ve üzerine gelince parlayan vurgu."""

    def __init__(self):
        super().__init__()
        self.kareler = []
        for k in range(9):
            x, y, z = kare_merkezi(k)
            e = Entity(parent=self, model="cube", scale=(KARE_BOYU * 0.95, 0.01, KARE_BOYU * 0.95),
                       position=(x, y + 0.002, z), collider="box", color=color.clear)
            e.kare = k
            self.kareler.append(e)
        self.vurgu = Entity(model="cube", scale=(KARE_BOYU * 0.9, 0.002, KARE_BOYU * 0.9),
                            color=color.rgba(1, 0.85, 0.2, 0.45), enabled=False)

    def vurgula(self, kare):
        if kare is None:
            self.vurgu.enabled = False
            return
        x, y, z = kare_merkezi(kare)
        self.vurgu.position = (x, y + 0.004, z)
        self.vurgu.enabled = True


class Murekkep:
    """Tahtaya çizilen izler."""

    def __init__(self):
        self.parcalar = []

    def cizgi(self, a, b, renk):
        e = Entity(model="cube", color=renk)
        if not iki_nokta_arasi(e, (a[0], TAHTA_Y + 0.002, a[2]), (b[0], TAHTA_Y + 0.002, b[2]), 0.014):
            destroy(e)
            return None
        e.scale_y = 0.003
        self.parcalar.append(e)
        return e

    def temizle(self):
        for e in self.parcalar:
            destroy(e)
        self.parcalar.clear()


class Karakter(Entity):
    """Basit şekillerden yapılmış, masada oturan ve sağ eliyle çizen karakter."""

    def __init__(self, isaret):
        super().__init__()
        self.isaret = isaret
        self.yon = 1 if isaret == "X" else -1          # masaya bakış yönü (+z / -z)
        self.z = -KOLTUK_Z if isaret == "X" else KOLTUK_Z
        self.position = (0, 0, self.z)
        self.rotation_y = 0 if isaret == "X" else 180
        renk = OYUNCU_RENK[isaret]

        # sandalye
        golgeli(parent=self, model="cube", scale=(0.5, 0.05, 0.45), y=0.45, color=color.hex("#5C3D2E"))
        golgeli(parent=self, model="cube", scale=(0.5, 0.6, 0.05), position=(0, 0.75, -0.24), color=color.hex("#5C3D2E"))
        for x in (-0.22, 0.22):
            for z in (-0.2, 0.2):
                golgeli(parent=self, model="cube", scale=(0.04, 0.45, 0.04), position=(x, 0.22, z),
                        color=color.hex("#4A3024"))
        # bacaklar
        for x in (-0.1, 0.1):
            golgeli(parent=self, model="cube", scale=(0.12, 0.12, 0.42), position=(x, 0.53, 0.14), color=color.hex("#4C6EF5" if isaret == "X" else "#5C677D"))
            golgeli(parent=self, model="cube", scale=(0.11, 0.45, 0.12), position=(x, 0.27, 0.33), color=color.hex("#4C6EF5" if isaret == "X" else "#5C677D"))
            golgeli(parent=self, model="sphere", scale=(0.12, 0.08, 0.2), position=(x, 0.04, 0.38), color=color.hex("#212529"))

        self.govde = Entity(parent=self, y=0.5)
        golgeli(parent=self.govde, model="sphere", scale=(0.42, 0.6, 0.3), y=0.32, color=renk)
        golgeli(parent=self.govde, model="cube", scale=(0.08, 0.3, 0.005), position=(0, 0.35, 0.15),
                color=color.white)  # forma şeridi
        self.sol_omuz = Entity(parent=self.govde, position=(-0.2, 0.55, 0.0))
        self.sag_omuz = Entity(parent=self.govde, position=(0.2, 0.55, 0.0))

        self.kafa = Entity(parent=self.govde, y=0.82)
        golgeli(parent=self.kafa, model="cube", scale=(0.1, 0.12, 0.1), y=-0.12, color=TEN)          # boyun
        golgeli(parent=self.kafa, model="sphere", scale=(0.3, 0.34, 0.3), color=TEN)
        golgeli(parent=self.kafa, model="sphere", scale=(0.32, 0.22, 0.32), position=(0, 0.08, -0.02), color=SAC[isaret])
        self.gozler = []
        for x in (-0.06, 0.06):
            golgeli(parent=self.kafa, model="sphere", scale=(0.075, 0.08, 0.04), position=(x, 0.02, 0.135), color=color.white)
            g = Entity(parent=self.kafa, model="sphere", scale=(0.035, 0.04, 0.02), position=(x, 0.02, 0.152),
                       color=color.hex("#2B8A3E") if isaret == "X" else color.hex("#212529"))
            self.gozler.append(g)
        golgeli(parent=self.kafa, model="sphere", scale=(0.04, 0.035, 0.04), position=(0, -0.03, 0.15), color=TEN)  # burun
        self.agiz = Entity(parent=self.kafa, model="cube", scale=(0.07, 0.012, 0.01), position=(0, -0.08, 0.14),
                           color=color.hex("#9C2F2F"))
        for x in (-0.15, 0.15):
            golgeli(parent=self.kafa, model="sphere", scale=(0.04, 0.07, 0.05), position=(x, 0, 0), color=TEN)

        # kollar (dünya koordinatında, her karede yeniden yerleştirilir)
        self.kol_parcalari = {}
        for taraf in ("sol", "sag"):
            ust = golgeli(model="cube", color=renk)
            alt = golgeli(model="cube", color=TEN)
            dirsek = golgeli(model="sphere", scale=0.095, color=renk)
            el = golgeli(model="sphere", scale=0.085, color=TEN)
            omuz = golgeli(parent=self.sol_omuz if taraf == "sol" else self.sag_omuz, model="sphere",
                           scale=0.12, color=renk)
            self.kol_parcalari[taraf] = (ust, alt, dirsek, el)
        self.kalem = Entity(model="cube", color=color.hex("#FCC419"))
        self.kalem_ucu = Entity(model="cube", color=color.hex("#212529"))

        self.sag_el_hedefi = Vec3(*self.dinlenme_noktasi())
        self.sol_el_hedefi = self.dunya(-0.22, 0.8, 0.32)
        self.kalem_hedefi = Vec3(*self.dinlenme_noktasi())
        self.zaman = random.random() * 10
        self.kirpma = 0
        self.dans = False
        self.uzgun = False
        self.bakis_hedefi = Vec3(0, TAHTA_Y, 0)
        self.birinci_sahis = False

    def dunya(self, x, y, z):
        """Karakterin yerel koordinatını dünya koordinatına çevirir (masaya bakış +z)."""
        return Vec3(x * self.yon, y, self.z + z * self.yon)

    def dinlenme_noktasi(self):
        p = self.dunya(0.2, TAHTA_Y + 0.04, 0.42)
        return (p.x, p.y, p.z)

    def kafayi_gizle(self, gizle):
        self.birinci_sahis = gizle
        self.kafa.enabled = not gizle

    def update(self):
        self.zaman += time.dt
        t = self.zaman
        nefes = math.sin(t * 2) * 0.006
        if self.dans:
            self.govde.y = 0.5 + abs(math.sin(t * 7)) * 0.12
            self.govde.rotation_y = math.sin(t * 7) * 15
            self.kafa.rotation_z = math.sin(t * 7) * 12
            self.sag_el_hedefi = self.dunya(0.3 + math.sin(t * 7) * 0.1, 1.75, 0.1)
            self.sol_el_hedefi = self.dunya(-0.3 + math.sin(t * 7) * 0.1, 1.75, 0.1)
            self.kalem_hedefi = self.sag_el_hedefi + Vec3(0, 0.12, 0)
            self.agiz.scale = (0.09, 0.05, 0.01)
        else:
            self.govde.y = 0.5 + nefes
            self.govde.rotation_y = 0
            self.kafa.rotation_z = 0
            self.agiz.scale = (0.07, 0.012, 0.01)
            if self.uzgun:
                self.kafa.rotation_x = lerp(self.kafa.rotation_x, 25, time.dt * 3)
                self.sol_el_hedefi = self.dunya(-0.12, 0.8, 0.3)
            else:
                # kafa tahtaya ya da kaleme bakar
                hedef_egim = 22 if not self.birinci_sahis else 0
                self.kafa.rotation_x = lerp(self.kafa.rotation_x, hedef_egim, time.dt * 3)
                self.sol_el_hedefi = self.dunya(-0.22, 0.79 + nefes, 0.32)

        # göz kırpma
        self.kirpma -= time.dt
        if self.kirpma < -3.5 - random.random() * 2:
            self.kirpma = 0.12
        for g in self.gozler:
            g.scale_y = 0.006 if self.kirpma > 0 else 0.04

        self._kolu_yerlestir("sag", self.sag_omuz.world_position, self.sag_el_hedefi)
        self._kolu_yerlestir("sol", self.sol_omuz.world_position, self.sol_el_hedefi)
        el = self.kol_parcalari["sag"][3].world_position
        uc = self.kalem_hedefi
        iki_nokta_arasi(self.kalem, el, uc + (el - uc).normalized() * 0.02, 0.02)
        iki_nokta_arasi(self.kalem_ucu, uc + (el - uc).normalized() * 0.022, uc, 0.012)

    def _kolu_yerlestir(self, taraf, omuz, hedef):
        ust, alt, dirsek_e, el_e = self.kol_parcalari[taraf]
        kutup = ((0.5 if taraf == "sag" else -0.5) * self.yon,
                 -1.0, -0.3 * self.yon)
        dirsek, el = iki_kemik_ik(tuple(omuz), tuple(hedef), KOL_UST, KOL_ALT, kutup)
        iki_nokta_arasi(ust, omuz, dirsek, 0.095)
        iki_nokta_arasi(alt, dirsek, el, 0.08)
        dirsek_e.position = dirsek
        el_e.position = el


class CizimAnimasyonu(Entity):
    """Karakterin elini hareket planı boyunca gezdirip mürekkep bırakır."""

    HIZ_HAVA = 1.4
    HIZ_CIZIM = 0.55

    def __init__(self, karakter, murekkep, kare, isaret, bitince):
        super().__init__()
        self.karakter, self.murekkep, self.isaret, self.bitince = karakter, murekkep, isaret, bitince
        darbeler = isaret_yollari(isaret, kare_merkezi(kare))
        self.plan = hareket_plani(darbeler, karakter.dinlenme_noktasi())
        self.adim = 1
        self.uc = Vec3(*self.plan[0][0])
        self.son_iz = None

    def update(self):
        if self.adim >= len(self.plan):
            return
        hedef, iz = self.plan[self.adim]
        hedef = Vec3(*hedef)
        hiz = self.HIZ_CIZIM if iz else self.HIZ_HAVA
        kalan = uzaklik(tuple(self.uc), tuple(hedef))
        adim = hiz * time.dt
        onceki = Vec3(self.uc)
        if kalan <= adim:
            self.uc = hedef
            self.adim += 1
        else:
            self.uc = self.uc + (hedef - self.uc).normalized() * adim
        if iz:
            self.murekkep.cizgi(tuple(onceki), tuple(self.uc), MUREKKEP[self.isaret])
        self.karakter.kalem_hedefi = self.uc
        self.karakter.sag_el_hedefi = self.uc + Vec3(0, 0.11, 0) - self._ice_dogru() * 0.03
        if self.adim >= len(self.plan):
            self.karakter.kalem_hedefi = Vec3(*self.karakter.dinlenme_noktasi())
            self.karakter.sag_el_hedefi = self.karakter.kalem_hedefi + Vec3(0, 0.11, 0)
            geri = self.bitince
            destroy(self)
            geri()

    def _ice_dogru(self):
        return Vec3(0, 0, self.karakter.yon)


def karakter_dinlenmeye_al(k):
    k.kalem_hedefi = Vec3(*k.dinlenme_noktasi())
    k.sag_el_hedefi = k.kalem_hedefi + Vec3(0, 0.11, 0)
