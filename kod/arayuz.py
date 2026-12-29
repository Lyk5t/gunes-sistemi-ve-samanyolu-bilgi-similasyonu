"""Modern arayüz bileşenleri (Ursina) — Bilimsel uzay laboratuvarı yüzen koyu cam teması.

Özellikler:
  - Tüm Yazi ve Dugme bileşenleri genel yazı ölçeğini canlı olarak destekler.
  - Dugme hover/tıklama anında asla yazı ölçeğini zıplatmaz (highlight_scale=1, text_size kilitli).
"""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : arayuz.py — Modern Koyu Cam (Glassmorphism) 2B Arayüz Bileşenleri
# GELİŞTİRİCİ: Oğuzhan Öcal
# KATMAN     : Frontend (2B Kullanıcı Arayüzü / UI Bileşen Kütüphanesi)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) Zayıf Referans (weakref) Canlı Ölçekleme: Oluşturulan her Yazi ve Dugme nesnesi
#      _YAZI_KAYITLARI listesine weakref.ref ile kaydedilir. Ayarlardan "Genel Yazı
#      Boyutu" değiştirildiğinde genel_yazi_olcegi_uygula() tüm açık metinleri anında
#      büyütüp küçültür; silinen nesneler bellekte sızıntı (memory leak) yapmaz.
#   2) Yazı Zıplaması (Hover Jump) Çözümü: Ursina'nın standart Button sınıfı fare
#      üzerine gelince düğmeyi büyüttüğü için yazılar aniden zıplıyordu. Dugme()
#      sarmalayıcısında highlight_scale=1 ve pressed_scale=1 sabitlenerek geri bildirim
#      yalnızca zarif parlaklık değişimiyle (highlight_color) sağlanmıştır.
#   3) Kaydirici ve dongu_dugme: Formlarda ve ayarlarda sürüklenebilir adım hassasiyetli
#      kaydırıcı (slider) ile çok seçenekli döngüsel seçim düğmelerini sağlar.
# =============================================================================
import weakref

from ursina import Button, Entity, Text, Vec3, held_keys, mouse
from ursina.color import Color

BEYAZ = Color(1, 1, 1, 1)

# Temel ve kullanıcı ayarlı yazı ölçeği çarpanı
YAZI_OLCEK = 0.70
GENEL_YAZI_CARPANI = 1.0

# Canlı yazı ölçeği için hafif kayıtlar: (weakref(entity), temel_olcek, dugme_mi)
_YAZI_KAYITLARI = []

# Modern bilimsel simülasyon koyu cam / uzay renk paleti
TEMA_PANEL = Color(0.032, 0.044, 0.082, 0.90)
TEMA_KART = Color(0.062, 0.084, 0.145, 0.92)
TEMA_KAPSUL = Color(0.028, 0.040, 0.076, 0.88)
TEMA_KENAR = Color(0.26, 0.48, 0.70, 0.34)
TEMA_VURGU = Color(0.24, 0.76, 0.98, 1.0)
TEMA_ALTIN = Color(0.98, 0.80, 0.38, 1.0)
TEMA_YESIL = Color(0.24, 0.80, 0.56, 1.0)
TEMA_TEHLIKE = Color(0.82, 0.24, 0.30, 1.0)
TEMA_DUGME = Color(0.095, 0.130, 0.215, 0.94)
TEMA_METIN = Color(0.93, 0.96, 1.0, 1.0)
TEMA_SOLUK = Color(0.62, 0.71, 0.84, 1.0)


# Açıklama: Yazıyı, ölçeği sonradan güncellenebilsin diye listeye kaydeder
def _kaydet(nesne, temel, dugme_mi=False):
    if len(_YAZI_KAYITLARI) > 600:
        _YAZI_KAYITLARI[:] = [k for k in _YAZI_KAYITLARI if k[0]() is not None]
    _YAZI_KAYITLARI.append((weakref.ref(nesne), float(temel), dugme_mi))


def genel_yazi_olcegi_uygula(carpan):
    """Tüm aktif Yazi ve Dugme bileşenlerinin yazı boyutunu canlı olarak günceller."""
    global GENEL_YAZI_CARPANI
    GENEL_YAZI_CARPANI = max(0.70, min(1.45, float(carpan)))
    temiz = []
    for ref, temel, dugme_mi in _YAZI_KAYITLARI:
        obj = ref()
        if obj is None:
            continue
        try:
            if getattr(obj, "is_empty", None) and obj.is_empty():
                continue
            if dugme_mi:
                obj.text_size = temel * YAZI_OLCEK * GENEL_YAZI_CARPANI
            else:
                if getattr(obj, "_ozel_olcek_yok", False):
                    continue
                obj.scale = temel * YAZI_OLCEK * GENEL_YAZI_CARPANI
            temiz.append((ref, temel, dugme_mi))
        except Exception:
            pass
    _YAZI_KAYITLARI[:] = temiz


def Yazi(*args, **kw):
    """Canlı ölçeklenebilir Text."""
    olceklenebilir = kw.pop("olceklenebilir", True)
    temel = float(kw.get("scale", 1.0))
    kw["scale"] = temel * YAZI_OLCEK * (GENEL_YAZI_CARPANI if olceklenebilir else 1.0)
    t = Text(*args, **kw)
    if olceklenebilir:
        _kaydet(t, temel, dugme_mi=False)
    return t


def Dugme(*args, **kw):
    """Hover/tıklamada yazısı büyümeyen, modern görünümlü Button."""
    temel_yazi = float(kw.pop("text_size", 1.0))
    olceklenebilir = kw.pop("olceklenebilir", True)
    kw["text_size"] = temel_yazi * YAZI_OLCEK * (GENEL_YAZI_CARPANI if olceklenebilir else 1.0)
    kw.setdefault("highlight_scale", 1)
    kw.setdefault("pressed_scale", 1)
    kw.setdefault("radius", 0.12)
    kw.setdefault("color", TEMA_DUGME)
    b = Button(*args, **kw)
    b.highlight_scale = 1
    b.pressed_scale = 1
    try:
        b.highlight_color = Color(
            min(1.0, b.color.r + 0.10),
            min(1.0, b.color.g + 0.13),
            min(1.0, b.color.b + 0.18),
            min(1.0, max(0.92, b.color.a)),
        )
        b.pressed_color = Color(
            max(0.0, b.color.r - 0.05),
            max(0.0, b.color.g - 0.05),
            max(0.0, b.color.b - 0.05),
            b.color.a,
        )
        if b.text_entity:
            b.text_entity.color = kw.get("text_color", TEMA_METIN)
    except Exception:
        pass
    if olceklenebilir:
        _kaydet(b, temel_yazi, dugme_mi=True)
    return b


def yuzen_kart(ebeveyn, w, h, vurgu=None, z=1.0, collider=None):
    """Modern yüzen koyu cam kart (ince kenarlık + isteğe bağlı üst vurgu)."""
    kw = {"collider": collider} if collider else {}
    bg = Entity(parent=ebeveyn, model="quad", color=TEMA_KAPSUL, scale=(w, h), position=(0, 0, z), **kw)
    cz = z - 0.05
    ust_renk = vurgu if vurgu is not None else TEMA_KENAR
    ust_h = 0.0032 if vurgu is not None else 0.0016
    Entity(parent=ebeveyn, model="quad", color=ust_renk, scale=(w, ust_h), position=(0, h / 2 - ust_h / 2, cz))
    Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(w, 0.0016), position=(0, -h / 2 + 0.0008, cz))
    Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(0.0016, h), position=(-w / 2 + 0.0008, 0, cz))
    Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(0.0016, h), position=(w / 2 - 0.0008, 0, cz))
    return bg


def panel_cerceve(ebeveyn, w, h, baslik=None, vurgu=TEMA_VURGU, kapat=None, z=1.0):
    """Modern koyu cam modal/yan pencere çerçevesi."""
    bg = Entity(parent=ebeveyn, model="quad", color=TEMA_PANEL, scale=(w, h), position=(0, 0, z), collider="box")
    cizgi_z = z - 0.08
    Entity(parent=ebeveyn, model="quad", color=vurgu, scale=(w, 0.004), position=(0, h / 2 - 0.002, cizgi_z))
    Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(w, 0.002), position=(0, -h / 2 + 0.001, cizgi_z))
    Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(0.002, h), position=(-w / 2 + 0.001, 0, cizgi_z))
    Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(0.002, h), position=(w / 2 - 0.001, 0, cizgi_z))
    if baslik:
        Yazi(parent=ebeveyn, text=baslik, position=(-w / 2 + 0.026, h / 2 - 0.022, z - 0.12),
             scale=1.02, color=vurgu)
        Entity(parent=ebeveyn, model="quad", color=TEMA_KENAR, scale=(w - 0.04, 0.0016),
               position=(0, h / 2 - 0.058, cizgi_z))
    if kapat is not None:
        Dugme(parent=ebeveyn, text="X", position=(w / 2 - 0.028, h / 2 - 0.030, z - 0.15),
              scale=(0.034, 0.030), text_size=0.82, color=Color(0.55, 0.16, 0.22, 0.92), on_click=kapat)
    return bg


class Kaydirici(Entity):
    """Sürüklenebilir modern kaydırıcı. ax: sol kenarın ekran x konumu, w: genişlik."""
    aktif = None      # o anda sürüklenen kaydırıcı
    gorunur = False   # form açık mı

    # Açıklama: Arayüz bileşenini kurar
    def __init__(self, ebeveyn, ax, y, w, mn, mx, deger, adim, etiket, birim="", nd=1, renk=TEMA_VURGU):
        super().__init__(parent=ebeveyn)
        self.ax, self.w, self.mn, self.mx, self.adim = ax, w, mn, mx, adim
        self.etiket, self.birim, self.nd = etiket, birim, nd
        self.yazi = Yazi(parent=ebeveyn, text=" ", position=(ax, y + .024), scale=.76, color=TEMA_METIN)
        self.vurus = Entity(parent=ebeveyn, model="quad", color=Color(0, 0, 0, 0), scale=(w, .034),
                            position=(ax + w / 2, y), collider="box")
        Entity(parent=ebeveyn, model="quad", color=Color(1, 1, 1, .14), scale=(w, .005), position=(ax + w / 2, y))
        self.dolu = Entity(parent=ebeveyn, model="quad", color=renk, scale=(.001, .005),
                           origin=(-.5, 0), position=(ax, y, -.01))
        self.tut = Entity(parent=ebeveyn, model="circle", color=BEYAZ, scale=.015, position=(ax, y, -.02))
        self.y = y
        self.ata(deger)

    # Açıklama: Yeni değeri atar ve görünümü günceller
    def ata(self, v):
        v = max(self.mn, min(self.mx, v))
        self.deger = v
        t = (v - self.mn) / (self.mx - self.mn)
        self.tut.x = self.ax + t * self.w
        self.dolu.scale_x = max(.001, t * self.w)
        self.yazi.text = f"{self.etiket}: {v:.{self.nd}f} {self.birim}"

    # Açıklama: Fare sürüklemesini her karede izler
    def update(self):
        if not Kaydirici.gorunur or not getattr(self, "enabled_in_hierarchy", self.enabled):
            return
        if held_keys["left mouse"]:
            if Kaydirici.aktif is None and self.vurus.hovered:
                Kaydirici.aktif = self
            if Kaydirici.aktif is self:
                px = self.parent.world_x if self.parent is not None else 0.0
                t = max(0, min(1, (mouse.x - px - self.ax) / self.w))
                v = self.mn + t * (self.mx - self.mn)
                self.ata(round(v / self.adim) * self.adim)
        elif Kaydirici.aktif is self:
            Kaydirici.aktif = None


def dongu_dugme(ebeveyn, onek, secenekler, x, y, w, idx=0, degisti=None):
    """Tıklandıkça seçenekler arasında dönen modern düğme."""
    b = Dugme(parent=ebeveyn, text=f"{onek}{secenekler[idx]}", position=(x, y), scale=(w, .034),
              color=TEMA_KART, text_size=0.88)
    b.sec, b.secenekler, b.onek = idx, secenekler, onek

    # Açıklama: Yeni değeri atar ve görünümü günceller
    def ata(i):
        b.sec = i % len(secenekler)
        b.text = f"{onek}{secenekler[b.sec]}"
        if degisti:
            degisti(b.sec, secenekler[b.sec])

    b.ata = ata
    b.on_click = lambda: b.ata(b.sec + 1)
    return b
