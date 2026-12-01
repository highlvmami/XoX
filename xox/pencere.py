"""Pencere küçültülünce (simge durumuna alınınca) oluşan sıfıra bölme hatasına karşı koruma.

Windows'ta oyun penceresi küçültülünce boyutu 0x0 olur. Ursina bu durumda en-boy oranını
hesaplarken sıfıra böler ve oyun "float division by zero" hatasıyla kapanır. Bu modül, pencere
boyutu geçersizken son geçerli boyutu kullanır ve en-boy oranı güncellemesini atlar.
"""

from ursina import Vec2
from ursina.window import Window

_son_gecerli = [Vec2(1280, 720)]


def _gercek_boyut():
    from ursina import application
    return application.base.win.getSize()


def _guvenli_boyut(self):
    try:
        w, h = _gercek_boyut()
    except Exception:
        return Vec2(_son_gecerli[0])
    if w > 0 and h > 0:
        _son_gecerli[0] = Vec2(w, h)
    return Vec2(_son_gecerli[0])


def _guvenli_en_boy(self):
    boyut = _guvenli_boyut(self)
    return boyut[0] / boyut[1]


def uygula():
    if getattr(Window, "_xox_korumali", False):
        return
    eski_size = Window.size
    Window.size = property(_guvenli_boyut, eski_size.fset)
    Window.aspect_ratio = property(_guvenli_en_boy)
    eski_guncelle = Window.update_aspect_ratio

    def guvenli_guncelle(self):
        try:
            w, h = _gercek_boyut()
        except Exception:
            return
        if w <= 0 or h <= 0:
            return  # küçültülmüş pencere: geri açılınca normal güncellenir
        if hasattr(self, "prev_size") and (self.prev_size[0] <= 0 or self.prev_size[1] <= 0):
            self.prev_size = Vec2(w, h)
        try:
            eski_guncelle(self)
        except ZeroDivisionError:
            pass

    Window.update_aspect_ratio = guvenli_guncelle
    Window._xox_korumali = True
