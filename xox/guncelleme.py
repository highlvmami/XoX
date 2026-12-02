"""Açılışta otomatik sürüm kontrolü ve kendini güncelleme.

Akış:
1. Oyun açılınca arka planda GitHub'daki en son sürüm sorgulanır.
2. Daha yeni bir sürüm varsa menüde bildirim çıkar; kullanıcı onaylarsa yeni XOX.exe
   geçici bir dosyaya indirilir.
3. İndirilen exe `--guncellemeyi-uygula <eski_exe> <pid>` ile başlatılır ve eski oyun kapanır.
4. Yeni exe, eski süreç kapanana kadar bekler, kendini eski exe'nin üzerine kopyalar,
   güncel oyunu başlatır ve kapanır.
Her adım ~/XOX/guncelleme.log dosyasına yazılır.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from . import __version__

DEPO = "highlvmami/xox"
API = f"https://api.github.com/repos/{DEPO}/releases/latest"
EXE_ADI = "XOX.exe"
LOG = Path.home() / "XOX" / "guncelleme.log"


def log(mesaj):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {mesaj}\n")
    except OSError:
        pass


DURUM = Path.home() / "XOX" / "guncelleme_durumu.json"
EN_FAZLA_DENEME = 2


def otomatik_deneme_izni(surum, dosya=None):
    """Aynı sürüm için en fazla iki kez otomatik güncelleme dener; böylece bir sorun olursa
    oyun açılışta sonsuz güncelleme döngüsüne girmez. İzin varsa deneme sayısını artırır."""
    dosya = Path(dosya or DURUM)
    try:
        durum = json.loads(dosya.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        durum = {}
    sayi = int(durum.get(surum, 0))
    if sayi >= EN_FAZLA_DENEME:
        return False
    durum = {surum: sayi + 1}
    try:
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_text(json.dumps(durum), encoding="utf-8")
    except OSError:
        pass
    return True


def surum_parcala(surum):
    """'v1.2.3' -> (1, 2, 3). Sayı olmayan kısımlar 0 sayılır."""
    parcalar = []
    for p in str(surum).strip().lstrip("vV").split("."):
        rakam = "".join(ch for ch in p if ch.isdigit())
        parcalar.append(int(rakam) if rakam else 0)
    while len(parcalar) < 3:
        parcalar.append(0)
    return tuple(parcalar[:3])


def daha_yeni_mi(uzak, yerel=__version__):
    return surum_parcala(uzak) > surum_parcala(yerel)


def exe_mi():
    return bool(getattr(sys, "frozen", False))


def son_surumu_getir(zaman_asimi=5):
    """(surum, indirme_adresi) döndürür; bulunamazsa (None, None)."""
    istek = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                 "User-Agent": "XOX-oyunu"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
        veri = json.loads(yanit.read().decode("utf-8"))
    adres = next((a["browser_download_url"] for a in veri.get("assets", [])
                  if a.get("name") == EXE_ADI), None)
    return veri.get("tag_name"), adres


def arka_planda_kontrol_et(geri_cagir):
    """Yeni sürüm varsa geri_cagir(surum, adres) çağrılır. İnternet yoksa sessizce geçer."""
    def calis():
        if exe_mi():
            eski_indirmeleri_temizle()
        try:
            surum, adres = son_surumu_getir()
            log(f"kontrol: yerel={__version__} uzak={surum}")
            if surum and adres and daha_yeni_mi(surum):
                geri_cagir(surum, adres)
        except Exception as hata:  # ağ yoksa oyun yine açılmalı
            log(f"kontrol başarısız: {hata}")
    threading.Thread(target=calis, daemon=True).start()


def indir(adres, hedef, ilerleme=None):
    """Dosyayı önce .part uzantısıyla indirir, boyutu doğruysa asıl adına taşır."""
    hedef = Path(hedef)
    parca_dosya = hedef.with_name(hedef.name + ".part")
    istek = urllib.request.Request(adres, headers={"User-Agent": "XOX-oyunu"})
    with urllib.request.urlopen(istek, timeout=30) as yanit, open(parca_dosya, "wb") as f:
        toplam = int(yanit.headers.get("Content-Length") or 0)
        inen = 0
        while True:
            parca = yanit.read(256 * 1024)
            if not parca:
                break
            f.write(parca)
            inen += len(parca)
            if ilerleme and toplam:
                ilerleme(inen / toplam)
    if toplam and inen != toplam:
        raise OSError(f"eksik indirme: {inen}/{toplam} bayt")
    if hedef.exists():
        hedef.unlink()
    parca_dosya.rename(hedef)
    log(f"indirildi: {inen} bayt")
    return inen


def eski_indirmeleri_temizle():
    """Önceki güncellemelerden geçici klasörde kalan dosyaları siler."""
    for dosya in Path(tempfile.gettempdir()).glob("XOX-yeni-*"):
        try:
            dosya.unlink()
        except OSError:
            pass


def indir_ve_baslat(adres, ilerleme=None):
    """Yeni exe'yi indirir ve güncelleyici olarak başlatır. Başarılıysa True döner;
    çağıran taraf ardından oyunu kapatmalıdır."""
    hedef_exe = Path(sys.executable)
    gecici = Path(tempfile.gettempdir()) / f"XOX-yeni-{int(time.time())}.exe"
    log(f"indiriliyor: {adres} -> {gecici}")
    indir(adres, gecici, ilerleme)
    # Tek dosyalı exe'de oyun, aynı exe'den açılan bir alt süreçte çalışır; üst süreç (ppid) de exe
    # dosyasını kilitli tutar. Güncelleyici ikisinin de kapanmasını bekler.
    pidler = f"{os.getpid()},{os.getppid()}"
    subprocess.Popen([str(gecici), "--guncellemeyi-uygula", str(hedef_exe), pidler],
                     close_fds=True, env=_temiz_ortam())
    log("güncelleyici başlatıldı")
    return True


def _temiz_ortam():
    """PyInstaller'ın tek dosya exe'si yeni süreçte kendi açılımını yeniden yapsın."""
    ortam = dict(os.environ)
    ortam["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return ortam


def _surec_calisiyor_mu(pid):
    if os.name == "nt":
        import ctypes
        SYNCHRONIZE = 0x00100000
        tutamac = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if not tutamac:
            return False
        sonuc = ctypes.windll.kernel32.WaitForSingleObject(tutamac, 0)
        ctypes.windll.kernel32.CloseHandle(tutamac)
        return sonuc == 0x00000102  # WAIT_TIMEOUT: hâlâ çalışıyor
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def guncellemeyi_uygula(hedef, pidler, bekleme=30):
    """Yeni exe tarafından çalıştırılır: eski oyunun yerine geçer ve onu başlatır."""
    if isinstance(pidler, int):
        pidler = [pidler]
    log(f"uygulanıyor: hedef={hedef} pid={pidler}")
    bitis = time.time() + bekleme
    while any(_surec_calisiyor_mu(p) for p in pidler) and time.time() < bitis:
        time.sleep(0.3)
    for deneme in range(60):
        try:
            shutil.copy2(sys.executable, hedef)
            log("kopyalandı")
            break
        except OSError as hata:
            log(f"kopyalama denemesi {deneme + 1}: {hata}")
            time.sleep(0.5)
    else:
        log("kopyalanamadı, yeni sürüm geçici konumdan açılıyor")
        hedef = sys.executable
    subprocess.Popen([str(hedef)], close_fds=True, env=_temiz_ortam())
    log("güncel oyun başlatıldı")
