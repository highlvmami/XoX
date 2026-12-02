# XOX 3D

İki karakterin bir masada karşılıklı oturup kâğıda X ve O çizdiği 3D Tic-Tac-Toe oyunu.
Oyunu kendi karakterinin gözünden oynarsın: kareye tıklayınca karakterin eli kalemle kareye uzanıp
işaretini çizer, rakip oynayınca da karşında oturan karakterin eli gelip çizer.

[![XOX.exe indir](https://img.shields.io/badge/İndir-XOX.exe-3B5BDB?style=for-the-badge)](https://github.com/highlvmami/xox/releases/latest/download/XOX.exe)

## Nasıl oynanır?

1. [XOX.exe](https://github.com/highlvmami/xox/releases/latest/download/XOX.exe) dosyasını indir.
2. Çift tıkla, oyun açılır. Kurulum veya Python gerekmez.
3. Windows "bilinmeyen yayımcı" uyarısı verirse **Ek bilgi → Yine de çalıştır** de.

Oyun her açılışta yeni sürüm olup olmadığına bakar. Yeni sürüm varsa hiçbir şey sormadan indirir,
kendini günceller ve yeni sürümle yeniden açılır. İnternet yoksa oyun mevcut sürümle açılır. Aynı
sürümün kurulumu iki kez başarısız olursa döngüye girmemek için menüde **Şimdi Güncelle** düğmesi çıkar.

## Oyun modları

| Mod | Açıklama |
|---|---|
| **Botla Oyna** | Bilgisayara karşı. Zorluk: Kolay (rastgele), Orta (yarı yarıya akıllı), Zor (minimax, yenilmez). |
| **2 Kişilik** | Aynı bilgisayarda iki kişi. Her hamleden sonra kamera masanın etrafında dönüp sırası gelen oyuncunun gözüne geçer. |
| **Oda Aç** | Ağ üzerinden oyun. Oyunu kuran X olur, ekranda IP adresi görünür. |
| **Odaya Katıl** | Oda açan bilgisayarın IP adresini yazarak bağlanılır, katılan O olur. |

**Zaman modu (bonus):** Menüden açılır. Her hamle için 10 saniye vardır; süre dolarsa hamle hakkı
rakibe geçer. Ağ oyununda odayı açanın ayarı geçerlidir.

Kazanınca konfeti yağar, havai fişekler patlar, kazanan karakter dans eder, kaybeden başını öne eğer.

### Ağ üzerinden oynamak

- **En kolayı davet:** İki taraf da oyunu açıp ana menüde beklesin. Biri **Odaya Katıl** desin; aynı ağdaki
  oyuncular listede görünür. **Davet Et**'e tıklayınca karşı tarafa "Davet geldi!" ekranı çıkar, **Kabul Et**
  deyince oyun başlar. (Oyuncular UDP 50555 portundan birbirini bulur.)
- Oyun ilk oda açışta / ilk listede Windows'tan güvenlik duvarı izni ister (yönetici onayı). **Evet** de;
  yoksa diğer bilgisayar bağlanamaz.

- İki bilgisayar aynı ağda (aynı Wi-Fi / aynı LAN) olmalı.
- Biri **Oda Aç**, diğeri **Odaya Katıl** der ve ekrandaki adresi yazar. Port normalde **5050** (TCP); Windows bu portu ayırmışsa oyun yedek bir porta geçer ve ekranda `IP:port` olarak gösterir.
- Windows Güvenlik Duvarı ilk açılışta izin sorarsa **İzin ver** de.

## Kontroller

| Tuş | İş |
|---|---|
| Sol tık | Kareyi seç (üzerine gelince sarı parlar) |
| Esc | Ana menüye dön |

## Geliştirme

```bash
pip install -r requirements.txt pytest
python xox_3d.py                 # oyunu çalıştır
python -m pytest -v              # test case'ler
xvfb-run python tests/oyun_duman_testi.py   # 3D oyunu 3 modda otomatik oynatır (Linux)
```

| Dosya | İçerik |
|---|---|
| `xox/oyun.py` | Oyun kuralları: tahta, sıra, kazanan, beraberlik, süre dolması |
| `xox/yapay_zeka.py` | Bot (minimax) ve zorluk seviyeleri |
| `xox/ag.py` | TCP soket bağlantısı (oda açma / katılma, JSON mesajlar) |
| `xox/cizim.py` | X ve O çizim yolları, elin hareket planı, kol için ters kinematik |
| `xox/sahne.py` | 3D oda, masa, karakterler ve çizim animasyonu |
| `xox/kutlama.py` | Konfeti, havai fişek, kazanma çizgisi |
| `xox/uygulama.py` | Menü, oyun akışı, kamera, zaman modu |
| `xox/guncelleme.py` | Açılışta sürüm kontrolü ve kendini güncelleme |

Ağ mesajları satır sonu ile ayrılmış JSON'dur: `{"tip": "hamle", "kare": 4}`, `{"tip": "pas"}`
(süre doldu), `{"tip": "yeniden"}` (yeni el), `{"tip": "ayar", "zaman": true}`, `{"tip": "cikis"}`.

### Yeni sürüm yayınlamak

`xox/__init__.py` içindeki `__version__` değerini artırıp `main`'e gönder. GitHub Actions testleri
çalıştırır, Windows'ta `XOX.exe`'yi derler ve `v<sürüm>` adıyla yayınlar. Oyunlar açılışta bu sürümü
görüp kendini günceller.

Test case'lerin ayrıntısı: [docs/XOX_Test_Case_Dokumani.docx](docs/XOX_Test_Case_Dokumani.docx)
