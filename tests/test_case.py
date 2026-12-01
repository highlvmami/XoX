"""XOX oyunu test case'leri (pytest).

TC-01: Kazanma ve beraberlik kontrolü
TC-02: Bilgisayara karşı modda yapay zekâ hamleleri
TC-03: Network modunda soket üzerinden hamle iletimi ve zaman modu
"""

import time

import pytest

from xox.ag import Istemci, Sunucu
from xox.oyun import GecersizHamle, Oyun
from xox.yapay_zeka import KOLAY, ZOR, hamle_sec


def oyna(oyun, hamleler):
    for kare in hamleler:
        oyun.hamle_yap(kare)


# ---------------------------------------------------------------- TC-01
class TestTC01KazanmaVeBeraberlik:
    def test_satir_tamamlayan_kazanir(self):
        oyun = Oyun()
        oyna(oyun, [0, 3, 1, 4, 2])  # X: 0,1,2 üst satır
        assert oyun.kazanan == "X"
        assert oyun.kazanan_hat == (0, 1, 2)
        assert oyun.bitti

    @pytest.mark.parametrize("hamleler, hat", [
        ([1, 0, 2, 4, 5, 8], (0, 4, 8)),   # O çapraz
        ([0, 2, 1, 4, 3, 6], (2, 4, 6)),   # O ters çapraz
        ([0, 1, 3, 4, 8, 7], (1, 4, 7)),   # O orta sütun
    ])
    def test_sutun_ve_capraz_kazanir(self, hamleler, hat):
        oyun = Oyun()
        oyna(oyun, hamleler)
        assert oyun.kazanan == "O"
        assert oyun.kazanan_hat == hat

    def test_tahta_dolunca_berabere(self):
        oyun = Oyun()
        oyna(oyun, [0, 1, 2, 4, 3, 5, 7, 6, 8])
        assert oyun.kazanan is None
        assert oyun.berabere and oyun.bitti

    def test_gecersiz_hamleler_reddedilir(self):
        oyun = Oyun()
        oyun.hamle_yap(4)
        with pytest.raises(GecersizHamle):
            oyun.hamle_yap(4)        # dolu kare
        with pytest.raises(GecersizHamle):
            oyun.hamle_yap(9)        # tahta dışı
        oyna(oyun, [0, 1, 3, 2, 6])  # O sol sütunu tamamladı
        with pytest.raises(GecersizHamle):
            oyun.hamle_yap(8)        # bitmiş oyun


# ---------------------------------------------------------------- TC-02
class TestTC02BilgisayaraKarsi:
    def test_kazanma_firsatini_kacirmaz(self):
        tahta = ["O", "O", "", "X", "X", "", "", "", ""]
        assert hamle_sec(tahta, "O", ZOR) == 2

    def test_rakibin_kazanmasini_engeller(self):
        tahta = ["X", "X", "", "", "O", "", "", "", ""]
        assert hamle_sec(tahta, "O", ZOR) == 2

    def test_zor_bilgisayar_hic_kaybetmez(self):
        """X rastgele oynasa da zor seviyedeki bilgisayar (O) 50 oyunda hiç kaybetmez."""
        for _ in range(50):
            oyun = Oyun()
            while not oyun.bitti:
                zorluk = KOLAY if oyun.sira == "X" else ZOR
                oyun.hamle_yap(hamle_sec(oyun.tahta, oyun.sira, zorluk))
            assert oyun.kazanan != "X"

    def test_her_zaman_bos_kare_secer(self):
        tahta = ["X", "O", "X", "O", "X", "O", "O", "", "X"]
        assert hamle_sec(tahta, "O", KOLAY) == 7


# ---------------------------------------------------------------- TC-03
def mesaj_bekle(baglanti, tip, sure=3.0):
    bitis = time.time() + sure
    while time.time() < bitis:
        if not baglanti.gelenler.empty():
            m = baglanti.gelenler.get()
            if m["tip"] == tip:
                return m
        time.sleep(0.01)
    raise AssertionError(f"'{tip}' mesajı gelmedi")


class TestTC03NetworkVeZamanModu:
    def test_hamle_soket_uzerinden_iletilir(self):
        sunucu = Sunucu(port=0, host="127.0.0.1")
        sunucu.baglanti_bekle()
        istemci = Istemci()
        istemci.baglan("127.0.0.1", sunucu.port)
        try:
            mesaj_bekle(sunucu, "baglandi")
            oyun_x, oyun_o = Oyun(), Oyun()

            oyun_x.hamle_yap(4)
            sunucu.gonder({"tip": "hamle", "kare": 4})
            oyun_o.hamle_yap(mesaj_bekle(istemci, "hamle")["kare"])

            oyun_o.hamle_yap(0)
            istemci.gonder({"tip": "hamle", "kare": 0})
            oyun_x.hamle_yap(mesaj_bekle(sunucu, "hamle")["kare"])

            assert oyun_x.tahta == oyun_o.tahta
            assert oyun_x.tahta[4] == "X" and oyun_x.tahta[0] == "O"
            assert oyun_x.sira == oyun_o.sira == "X"
        finally:
            istemci.kapat()
            sunucu.kapat()

    def test_rakip_cikinca_koptu_bildirilir(self):
        sunucu = Sunucu(port=0, host="127.0.0.1")
        sunucu.baglanti_bekle()
        istemci = Istemci()
        istemci.baglan("127.0.0.1", sunucu.port)
        mesaj_bekle(sunucu, "baglandi")
        istemci.kapat()
        try:
            mesaj_bekle(sunucu, "koptu")
        finally:
            sunucu.kapat()

    def test_sure_dolunca_sira_rakibe_gecer(self):
        oyun = Oyun()
        oyun.hamle_yap(0)          # X oynadı, sıra O
        oyun.sure_doldu()          # O 10 saniyede oynamadı
        assert oyun.sira == "X"
        assert oyun.tahta.count("O") == 0
