"""Ek birim testleri: çizim yolları, kol hareketi (ters kinematik) ve sürüm kontrolü."""

import math

import pytest

from xox.cizim import (KARE_BOYU, hareket_plani, iki_kemik_ik, isaret_yollari, kare_merkezi,
                       uzaklik)
from xox.guncelleme import daha_yeni_mi, surum_parcala


def test_kare_merkezleri_tahtayi_kaplar():
    merkezler = [kare_merkezi(k) for k in range(9)]
    assert merkezler[4][0] == 0 and merkezler[4][2] == 0
    assert len(set(merkezler)) == 9
    assert all(abs(x) <= KARE_BOYU and abs(z) <= KARE_BOYU for x, _, z in merkezler)


def test_x_iki_capraz_darbe_o_kapali_daire():
    m = kare_merkezi(0)
    x = isaret_yollari("X", m)
    assert len(x) == 2 and all(len(d) == 2 for d in x)
    o = isaret_yollari("O", m)
    assert len(o) == 1
    assert uzaklik(o[0][0], o[0][-1]) < 1e-9          # daire kapanıyor
    for nokta in o[0]:                                 # tüm noktalar kare içinde
        assert abs(nokta[0] - m[0]) < KARE_BOYU / 2 and abs(nokta[2] - m[2]) < KARE_BOYU / 2


def test_hareket_plani_dinlenmede_baslar_ve_biter():
    dinlenme = (0.2, 0.8, -0.4)
    plan = hareket_plani(isaret_yollari("X", kare_merkezi(4)), dinlenme)
    assert plan[0] == (dinlenme, False) and plan[-1] == (dinlenme, False)
    assert sum(1 for _, iz in plan if iz) == 2         # X için iki mürekkepli çizgi


@pytest.mark.parametrize("hedef", [(0, 0.8, 0.5), (0.3, 0.75, 0.2), (0, 0.2, 3.0)])
def test_kol_uzunlugu_korunur(hedef):
    omuz = (0.2, 1.05, -0.78)
    dirsek, el = iki_kemik_ik(omuz, hedef, 0.42, 0.46)
    assert math.isclose(uzaklik(omuz, dirsek), 0.42, abs_tol=1e-6)
    assert math.isclose(uzaklik(dirsek, el), 0.46, abs_tol=1e-6)


@pytest.mark.parametrize("uzak, yerel, beklenen", [
    ("v1.0.1", "1.0.0", True), ("v1.0.0", "1.0.0", False), ("v0.9.9", "1.0.0", False),
    ("v1.10.0", "1.9.3", True), ("2", "1.9.9", True),
])
def test_surum_karsilastirma(uzak, yerel, beklenen):
    assert daha_yeni_mi(uzak, yerel) is beklenen


def test_surum_parcala():
    assert surum_parcala("v1.2") == (1, 2, 0)


def test_otomatik_guncelleme_ayni_surumu_en_fazla_iki_kez_dener(tmp_path):
    from xox.guncelleme import otomatik_deneme_izni
    dosya = tmp_path / "durum.json"
    assert otomatik_deneme_izni("v2.0.0", dosya)
    assert otomatik_deneme_izni("v2.0.0", dosya)
    assert not otomatik_deneme_izni("v2.0.0", dosya)   # döngüye girmez
    assert otomatik_deneme_izni("v2.0.1", dosya)        # daha yeni sürüm yine denenir


def test_port_doluysa_oda_yedek_portta_acilir_ve_katilan_bulur():
    from xox.ag import Istemci, Sunucu, sunucu_ac
    dolu = Sunucu(port=0, host="127.0.0.1")              # ilk portu başka bir program tutuyor gibi
    bos = Sunucu(port=0, host="127.0.0.1")
    bos_port = bos.port
    bos.kapat()
    portlar = (dolu.port, bos_port)
    sunucu = sunucu_ac(portlar, host="127.0.0.1")
    try:
        assert sunucu.port == bos_port
        sunucu.baglanti_bekle()
        dolu.baglanti_bekle()
        istemci = Istemci()
        # dolu port bağlantıyı kabul eder ama oyun değildir; port yazılınca doğrudan oraya bağlanır
        assert istemci.herhangi_porta_baglan(f"127.0.0.1:{bos_port}") == bos_port
        istemci.kapat()
    finally:
        sunucu.kapat()
        dolu.kapat()
