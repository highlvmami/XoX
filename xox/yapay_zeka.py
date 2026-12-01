"""Bilgisayara karşı mod için yapay zekâ (minimax algoritması)."""

import random

from .oyun import BOS, kazanan_bul

KOLAY, ORTA, ZOR = "Kolay", "Orta", "Zor"
ZORLUKLAR = (KOLAY, ORTA, ZOR)


def _minimax(tahta, sira, ben, derinlik):
    kazanan, _ = kazanan_bul(tahta)
    if kazanan == ben:
        return 10 - derinlik
    if kazanan is not None:
        return derinlik - 10
    bos = [i for i, d in enumerate(tahta) if d == BOS]
    if not bos:
        return 0

    rakip = "O" if sira == "X" else "X"
    skorlar = []
    for kare in bos:
        tahta[kare] = sira
        skorlar.append(_minimax(tahta, rakip, ben, derinlik + 1))
        tahta[kare] = BOS
    return max(skorlar) if sira == ben else min(skorlar)


def en_iyi_hamle(tahta, isaret):
    """Minimax ile en iyi kareyi bulur; eşit skorlu kareler arasından rastgele seçer."""
    tahta = list(tahta)
    rakip = "O" if isaret == "X" else "X"
    bos = [i for i, d in enumerate(tahta) if d == BOS]
    if not bos:
        raise ValueError("Tahtada boş kare yok")
    if len(bos) == 9:
        return random.choice([0, 2, 4, 6, 8])

    en_iyi_skor, adaylar = None, []
    for kare in bos:
        tahta[kare] = isaret
        skor = _minimax(tahta, rakip, isaret, 1)
        tahta[kare] = BOS
        if en_iyi_skor is None or skor > en_iyi_skor:
            en_iyi_skor, adaylar = skor, [kare]
        elif skor == en_iyi_skor:
            adaylar.append(kare)
    return random.choice(adaylar)


def hamle_sec(tahta, isaret, zorluk=ZOR):
    """Zorluğa göre hamle seçer.

    Kolay: tamamen rastgele. Orta: %50 en iyi hamle, %50 rastgele. Zor: her zaman minimax.
    """
    bos = [i for i, d in enumerate(tahta) if d == BOS]
    if not bos:
        raise ValueError("Tahtada boş kare yok")
    if zorluk == KOLAY or (zorluk == ORTA and random.random() < 0.5):
        return random.choice(bos)
    return en_iyi_hamle(tahta, isaret)
