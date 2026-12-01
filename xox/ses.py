"""Oyun sesleri: harici dosya gerektirmeden, açılışta küçük WAV dosyaları üretilir."""

import math
import os
import random
import struct
import tempfile
import wave

ORNEK_HIZI = 22050
_sesler = {}


def _yaz(yol, ornekler):
    with wave.open(yol, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(ORNEK_HIZI)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 30000)) for s in ornekler))


def _ton(frekans, sure, ses=0.5, zarf=0.02):
    n = int(ORNEK_HIZI * sure)
    out = []
    for i in range(n):
        t = i / ORNEK_HIZI
        a = min(1, t / zarf) * min(1, (sure - t) / 0.05)
        out.append(ses * a * (math.sin(2 * math.pi * frekans * t) + 0.3 * math.sin(4 * math.pi * frekans * t)))
    return out


def _uret(klasor):
    rnd = random.Random(7)
    dosyalar = {}

    # kalem: kağıt üzerinde hışırtı
    n = int(ORNEK_HIZI * 0.6)
    onceki = 0
    kalem = []
    for i in range(n):
        onceki = onceki * 0.85 + rnd.uniform(-1, 1) * 0.15
        kalem.append(onceki * 0.9 * (0.6 + 0.4 * math.sin(i / 300)))
    dosyalar["kalem"] = kalem

    dosyalar["tik"] = _ton(1200, 0.06, 0.4, 0.002)
    dosyalar["tikla"] = _ton(660, 0.07, 0.35, 0.002)

    # zafer fanfarı (do-mi-sol-do)
    fanfar = []
    for f, s in ((523, 0.14), (659, 0.14), (784, 0.14), (1046, 0.5)):
        fanfar += _ton(f, s, 0.45)
    dosyalar["fanfar"] = fanfar

    # havai fişek patlaması
    n = int(ORNEK_HIZI * 0.7)
    dosyalar["patlama"] = [rnd.uniform(-1, 1) * math.exp(-6 * i / n) * 0.8 for i in range(n)]

    dosyalar["kaybet"] = _ton(392, 0.25, 0.4) + _ton(330, 0.25, 0.4) + _ton(262, 0.5, 0.4)

    yollar = {}
    for ad, ornekler in dosyalar.items():
        yol = os.path.join(klasor, f"{ad}.wav")
        if not os.path.exists(yol):
            _yaz(yol, ornekler)
        yollar[ad] = yol
    return yollar


def yukle():
    """Sesleri üretir ve Panda3D ile yükler. Ses kartı yoksa sessizce devam eder."""
    try:
        from panda3d.core import Filename
        from ursina import application
        klasor = os.path.join(tempfile.gettempdir(), "xox_sesler_v1")
        os.makedirs(klasor, exist_ok=True)
        for ad, yol in _uret(klasor).items():
            _sesler[ad] = application.base.loader.loadSfx(Filename.fromOsSpecific(yol))
    except Exception:
        _sesler.clear()


def cal(ad, ses=1.0, dongu=False, hiz=1.0):
    s = _sesler.get(ad)
    if s is None:
        return
    s.setVolume(ses)
    s.setLoop(dongu)
    s.setPlayRate(hiz)
    s.play()


def durdur(ad):
    s = _sesler.get(ad)
    if s is not None:
        s.stop()
