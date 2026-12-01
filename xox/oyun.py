"""Oyun kuralları: tahta, sıra, kazanan ve beraberlik kontrolü.

Arayüzden bağımsızdır; bu sayede pytest ile doğrudan test edilebilir.
"""

KAZANMA_HATLARI = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # satırlar
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # sütunlar
    (0, 4, 8), (2, 4, 6),             # çaprazlar
)

BOS = ""


class GecersizHamle(Exception):
    """Dolu kareye, tahta dışına ya da bitmiş oyuna yapılan hamle."""


def kazanan_bul(tahta):
    """Kazanan işaretini ('X'/'O') ve kazanan hattı döndürür, yoksa (None, None)."""
    for a, b, c in KAZANMA_HATLARI:
        if tahta[a] != BOS and tahta[a] == tahta[b] == tahta[c]:
            return tahta[a], (a, b, c)
    return None, None


class Oyun:
    """3x3 XOX oyunu. Kareler 0-8 arası numaralıdır (soldan sağa, yukarıdan aşağı)."""

    def __init__(self, baslayan="X"):
        if baslayan not in ("X", "O"):
            raise ValueError("Başlayan oyuncu 'X' ya da 'O' olmalı")
        self.tahta = [BOS] * 9
        self.sira = baslayan
        self.kazanan = None
        self.kazanan_hat = None
        self.berabere = False

    @property
    def bitti(self):
        return self.kazanan is not None or self.berabere

    def bos_kareler(self):
        return [i for i, d in enumerate(self.tahta) if d == BOS]

    def hamle_yap(self, kare):
        """Sırası gelen oyuncunun işaretini kareye koyar ve sırayı değiştirir."""
        if self.bitti:
            raise GecersizHamle("Oyun bitti")
        if not isinstance(kare, int) or not 0 <= kare <= 8:
            raise GecersizHamle(f"Geçersiz kare: {kare}")
        if self.tahta[kare] != BOS:
            raise GecersizHamle(f"{kare} numaralı kare dolu")

        self.tahta[kare] = self.sira
        self.kazanan, self.kazanan_hat = kazanan_bul(self.tahta)
        if self.kazanan is None and not self.bos_kareler():
            self.berabere = True
        if not self.bitti:
            self.sira_degistir()

    def sira_degistir(self):
        self.sira = "O" if self.sira == "X" else "X"

    def sure_doldu(self):
        """Zaman modunda süresi biten oyuncu hamle hakkını kaybeder, sıra rakibe geçer."""
        if not self.bitti:
            self.sira_degistir()
