"""X ve O işaretlerinin çizim yolları ve elin izleyeceği hareket planı.

Bu modül saf Python'dur (3D motora bağlı değildir), koordinatlar (x, y, z) demetleridir.
"""

import math

KARE_BOYU = 0.2          # tahtadaki bir karenin kenarı
TAHTA_Y = 0.752          # tahta yüzeyinin yüksekliği
KALDIRMA = 0.06          # kalem havadayken yüzeyden yüksekliği
O_NOKTA_SAYISI = 28


def kare_merkezi(kare):
    """0-8 arası karenin dünya koordinatındaki merkezi.

    0. satır X oyuncusundan (z<0 tarafı) en uzak satırdır.
    """
    satir, sutun = divmod(kare, 3)
    return ((sutun - 1) * KARE_BOYU, TAHTA_Y, (1 - satir) * KARE_BOYU)


def isaret_yollari(isaret, merkez, boyut=KARE_BOYU * 0.32):
    """Bir işaretin kalem darbelerini döndürür: her darbe bir nokta listesidir."""
    x, y, z = merkez
    if isaret == "X":
        return [
            [(x - boyut, y, z + boyut), (x + boyut, y, z - boyut)],
            [(x + boyut, y, z + boyut), (x - boyut, y, z - boyut)],
        ]
    if isaret == "O":
        nokta = []
        for i in range(O_NOKTA_SAYISI + 1):
            a = math.pi / 2 + 2 * math.pi * i / O_NOKTA_SAYISI
            nokta.append((x + boyut * math.cos(a), y, z + boyut * math.sin(a)))
        return [nokta]
    raise ValueError(f"Bilinmeyen işaret: {isaret}")


def _yukari(p, h=KALDIRMA):
    return (p[0], p[1] + h, p[2])


def hareket_plani(darbeler, dinlenme):
    """Kalem ucunun izleyeceği noktalar: [(nokta, murekkep), ...].

    `murekkep` True ise önceki noktadan bu noktaya giderken tahtaya iz bırakılır.
    Plan dinlenme noktasında başlar ve biter.
    """
    plan = [(dinlenme, False)]
    for darbe in darbeler:
        plan.append((_yukari(darbe[0]), False))
        plan.append((darbe[0], False))
        for nokta in darbe[1:]:
            plan.append((nokta, True))
        plan.append((_yukari(darbe[-1]), False))
    plan.append((dinlenme, False))
    return plan


def uzaklik(a, b):
    return math.sqrt(sum((p - q) ** 2 for p, q in zip(a, b)))


def iki_kemik_ik(omuz, hedef, l1, l2, kutup=(0.0, -1.0, 0.0)):
    """İki kemikli kol için dirsek konumunu bulur (ters kinematik).

    Hedef ulaşılamayacak kadar uzaksa kol hedefe doğru düz uzanır.
    Döndürür: (dirsek, el)
    """
    dx = [h - o for h, o in zip(hedef, omuz)]
    d = math.sqrt(sum(v * v for v in dx)) or 1e-6
    yon = [v / d for v in dx]
    d_kisit = min(max(d, abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
    a = (l1 * l1 - l2 * l2 + d_kisit * d_kisit) / (2 * d_kisit)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))

    nokta = sum(k * y for k, y in zip(kutup, yon))
    dik = [k - y * nokta for k, y in zip(kutup, yon)]
    n = math.sqrt(sum(v * v for v in dik))
    if n < 1e-6:
        dik, n = [0.0, 0.0, 1.0], 1.0
    dik = [v / n for v in dik]

    dirsek = tuple(o + y * a + p * h for o, y, p in zip(omuz, yon, dik))
    el = tuple(o + y * d_kisit for o, y in zip(omuz, yon))
    return dirsek, el
