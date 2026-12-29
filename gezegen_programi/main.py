"""
Samanyolu 3B Gezegen Laboratuvarı (masaüstü programı, Python + Ursina)

Kurulum:    pip install ursina        (Windows'ta calistir.bat bunu kendisi yapar)
Çalıştırma: python main.py

Kamera (Serbest 3B Trackball): sol sürükle = döndür, sağ/orta sürükle = kaydır, tekerlek = yakınlaş,
gezegene tıkla = seç, çift tıkla = odaklan, sağ tık = menü, R = görünümü sıfırla, WASD/QE/oklar = klavye.
"""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : main.py — Ana Uygulama Denetleyicisi (MVC Controller & Ortak Entegrasyon)
# GELİŞTİRİCİ EKİP VE BU DOSYADAKİ KOD SORUMLULUKLARI:
#   1) Hüseyin Solak (Proje Lideri):
#      - Sahne başlatma, gezegen/uydu seçim ve odak yönetimi (Uygulama.__init__, ekle, sec)
#      - Sağ bilgi paneli, canlı atmosfer grafikleri ve üst bar aşağı açılan Uydular (29)
#        sekmesi (panel_kur, butonlari_yenile, uydu_menusu_yenile, panel_yenile, canli)
#      - Kutupsuz 3B Trackball yörünge kamerası (_don Rodrigues, don_kamera, kamera)
#   2) Burçin Karakuş:
#      - Küresel tıklama ile tutarlı gezegen yüzeyine iniş geçişi (sag_tik_menusu,
#        yuzey_modunu_baslat, yuzey_modunu_aktiflestir, yuzey_modundan_cik)
#      - 1./3. şahıs düz ufuklu (roll=0) yüzey kamerası (kamera_modu_degistir, yuzey_kamera)
#      - Uçan keşif platformu kontrol konsolu (platform_ucus_degistir, platform_yuzeye_in),
#        Türk Bayrağı dikme (turk_bayragi_doku, bayrak_dik) ve jeolojik numune toplama
#   3) Elif Özen:
#      - Sıfırdan Yeni Gezegen Laboratuvarı çalışma alanı (laboratuvar_gecis, laboratuvar_temizle)
#      - 4 sekmeli, 28 mühendislik parametreli Gezegen & Astrobiyoloji Laboratuvarı formu,
#        Gelişmiş Parametreler -> Manuel mod geçişi, canlı ESI/120 tür önizlemesi ve 45
#        göktaşı çarpışmalı gezegen oluşum simülasyonu (form_kur, form_onizle, olustur)
#   4) Oğuzhan Öcal:
#      - Windows yüksek DPI ekran taşması çözümü ve dinamik çözünürlük/en-boy ölçekleme
#        (windows_dpi_ayarla, ekran_cozunurlugu, ekran_modu_uygula, arayuz_yerlestir)
#      - Ayarlar & Konfor paneli, JSON kalıcı ayar kaydı (ayarlar_kur, ayarlar_uygula)
#      - Dünya göktaşı/kuyruklu yıldız tehdit algılama, siren ve otomatik savunma füzesi
# =============================================================================
import ctypes
import json
import math
import os
import sys
import time
import random
import textwrap

from PIL import Image, ImageDraw
from ursina import (Button, Entity, Mesh, Texture, Text, Ursina, Vec2, Vec3, application, camera, destroy,
                    held_keys, mouse, window, scene)
from ursina.color import Color
from ursina.prefabs.input_field import InputField

# Uygulama modülleri "kod" klasöründedir; Python'un bulabilmesi için yola eklenir.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "kod"))
from katman import Katman
from donanim_testi import DonanimPaneli

from yollar import ASSETS, DATA
import astrobiyoloji
import bilgiler
import dokular
import gezegenler
import ses
from acilis import Acilis
from arayuz import (TEMA_ALTIN, TEMA_DUGME, TEMA_KAPSUL, TEMA_KART, TEMA_KENAR, TEMA_METIN, TEMA_PANEL,
                    TEMA_SOLUK, TEMA_TEHLIKE, TEMA_VURGU, TEMA_YESIL, YAZI_OLCEK, Dugme,
                    Kaydirici, Yazi, dongu_dugme, genel_yazi_olcegi_uygula, panel_cerceve, yuzen_kart)
import sahne
from sahne import CANLI, Gezegen3B, hx, sahne_kur
from yuzey_motoru import GercekciYuzey, bolge_algila, gezegen_bolgeleri
from yz_arayuz import YapayZekaPaneli

AYARLAR_DOSYA = os.path.join(DATA, "ayarlar.json")


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Oğuzhan Öcal | KATMAN: Sistem & Frontend (Windows DPI ve Çözünürlük)]
# KOD BLOĞU : windows_dpi_ayarla(), ekran_cozunurlugu(), ayarlari_yukle(), ekran_modu_uygula()
# NASIL ÇALIŞIR?:
#   - Windows'ta %125 veya %150 ekran ölçeklemesi açıkken oyun penceresinin monitörden
#     taşmasını önlemek için Win32 API SetProcessDpiAwareness(2) çağrısıyla fiziksel
#     piksel moduna geçer ve GetSystemMetrics ile gerçek ekran çözünürlüğünü okur.
#   - Kullanıcının yazı boyutu, kamera hassasiyeti ve tam ekran tercihlerini ayarlar.json
#     dosyasından yükler/kaydeder; F11 ile kenarlıksız tam ekran ve pencere modu sunar.
# -----------------------------------------------------------------------------
def windows_dpi_ayarla():
    """Windows %125/%150 DPI ölçeklemesinde pencere taşmasını önler."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def ekran_cozunurlugu():
    """Monitörün gerçek (fiziksel) piksel çözünürlüğünü döndürür."""
    if sys.platform == "win32":
        try:
            u32 = ctypes.windll.user32
            w, h = int(u32.GetSystemMetrics(0)), int(u32.GetSystemMetrics(1))
            if w >= 640 and h >= 480:
                return w, h
        except Exception:
            pass
    return 1366, 768


# Açıklama: Kayıtlı kullanıcı ayarlarını okur
def ayarlari_yukle():
    varsayilan = {
        "genel_yazi": 1.0,
        "ust_menu_yazi": 1.0,
        "kamera_hassasiyet": 1.0,
        "tam_ekran": True,
    }
    try:
        with open(AYARLAR_DOSYA, encoding="utf-8") as f:
            veri = json.load(f)
            if isinstance(veri, dict):
                varsayilan.update(veri)
    except (OSError, ValueError):
        pass
    return varsayilan


# Açıklama: Ayarları JSON dosyasına yazar
def ayarlari_kaydet(veri):
    try:
        with open(AYARLAR_DOSYA, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def ekran_modu_uygula(tam_ekran):
    """Kenarlıksız tam ekran veya ekranın %88'ine oturan ortalanmış pencere modu."""
    mw, mh = ekran_cozunurlugu()
    try:
        if tam_ekran:
            window.fullscreen = False
            window.borderless = True
            window.size = Vec2(mw, mh)
            window.position = Vec2(0, 0)
        else:
            pw, ph = int(mw * 0.88), int(mh * 0.86)
            window.fullscreen = False
            window.borderless = False
            window.size = Vec2(pw, ph)
            window.position = Vec2((mw - pw) // 2, max(24, (mh - ph) // 2))
    except Exception:
        pass


def metni_sar(metin, genislik=36):
    """Metni kelime bölmeden sarar; sağ bilgi panelinde taşmayı kesin olarak önler."""
    satirlar = []
    for paragraf in (metin or "").split("\n"):
        satirlar.extend(textwrap.wrap(paragraf, genislik) or [""])
    return "\n".join(satirlar)


# Açıklama: İki değer arasında yumuşak geçiş hesaplar
def lerp(a, b, t):
    return a + (b - a) * t


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Burçin Karakuş | KATMAN: Frontend (Prosedürel Türk Bayrağı Dokusu)]
# KOD BLOĞU : turk_bayragi_doku()
# NASIL ÇALIŞIR?:
#   - Gezegen yüzeylerinde [F] tuşuyla dikilen Türk Bayrağını dış resim dosyası
#     kullanmadan standart geometrik oranlarla (dış/iç daire farkıyla hilal ve 10
#     köşeli beşgen yıldız poligonu) 512x340 RGBA doku olarak bellekte çizer.
# -----------------------------------------------------------------------------
def turk_bayragi_doku():
    """Standart geometrik oranlarda kırmızı zemin üzerine beyaz ay-yıldızlı Türk Bayrağı dokusu üretir."""
    W, H = 512, 340
    img = Image.new("RGBA", (W, H), (227, 10, 23, 255))
    d = ImageDraw.Draw(img)

    cx1, cy1, r1 = int(W * 0.36), int(H * 0.5), int(H * 0.25)
    d.ellipse((cx1 - r1, cy1 - r1, cx1 + r1, cy1 + r1), fill=(255, 255, 255, 255))

    cx2, cy2, r2 = int(W * 0.415), int(H * 0.5), int(H * 0.20)
    d.ellipse((cx2 - r2, cy2 - r2, cx2 + r2, cy2 + r2), fill=(227, 10, 23, 255))

    sx, sy = W * 0.585, H * 0.5
    sr_dis = H * 0.125
    sr_ic = sr_dis * 0.382
    noktalar = []
    baslangic_aci = math.radians(180)
    for i in range(10):
        aci = baslangic_aci + i * math.pi / 5.0
        r = sr_dis if i % 2 == 0 else sr_ic
        noktalar.append((sx + math.cos(aci) * r, sy + math.sin(aci) * r))
    d.polygon(noktalar, fill=(255, 255, 255, 255))
    return Texture(img)


DOSYA = os.path.join(DATA, "ozel_gezegenler.json")
LAB_DOSYA = os.path.join(DATA, "laboratuvar_gezegenler.json")
HIZLAR = [0.25, 1, 4, 16, 64]          # 1 gerçek saniye = 30 gün x hız
RENKLER = {"Pembe": "#ff7ac8", "Mavi": "#4f9bff", "Turkuaz": "#4de1d2", "Yeşil": "#5fd07a",
           "Sarı": "#ffd36b", "Turuncu": "#ff9a4d", "Kırmızı": "#e0453a", "Mor": "#a77bff",
           "Beyaz": "#f2f2f2", "Gri": "#9a9aa8"}
GAZ_RENK = {"Azot": "#6fa8ff", "Oksijen": "#ff6b7a", "Argon": "#c0a3ff", "Hidrojen": "#7ff0ff",
            "Helyum": "#ffe27a", "Metan": "#5af0a0", "Karbondioksit": "#ff9d5c",
            "Sodyum": "#ffc04d", "Neon": "#ff8ad8", "Su buharı": "#9fd8ff", "Diğer": "#8d8bb0"}
PALET = ["#ff7ac8", "#7ad8ff", "#ffd36b", "#8cf29b", "#b79bff", "#ff9a6b"]
PANEL = TEMA_PANEL
YAZI = TEMA_METIN
SOLUK = TEMA_SOLUK

# --- kamera ayarları ---
DONDUR_HIZ = 200.0     # derece / ekran birimi (ayarlardaki 'Kamera Hassasiyeti' ile çarpılır)
SURUKLE_ESIK = .008    # imleç bundan az kıpırdadıysa 'tıklama' sayılır, sürükleme değil
YAKINLASMA = 0.87      # tekerlek tıkı başına yakınlaşma oranı


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Hüseyin Solak | KATMAN: Controller (Trackball Vektör Matematiği)]
# KOD BLOĞU : _nokta, _kros, _norm, _don (Rodrigues), _dikles (Gram-Schmidt)
# NASIL ÇALIŞIR?:
#   - Klasik Euler açılı kameralarda kutuplara bakarken oluşan kilitlenmeyi önlemek
#     için kameranın ileri (f) ve yukarı (u) birim vektörlerini Rodrigues döndürme
#     formülüyle döndürür ve Gram-Schmidt yöntemiyle her adımda birbirine dikleştirir.
# -----------------------------------------------------------------------------
# --- trackball kamera matematiği (Vec3'ün sürüme göre değişen yöntemlerine bağlı kalmaz) ---
def _nokta(a, b):
    return a.x * b.x + a.y * b.y + a.z * b.z


# Açıklama: İki vektörün çapraz çarpımı
def _kros(a, b):
    return Vec3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x)


# Açıklama: Vektörü birim uzunluğa getirir
def _norm(a):
    l = math.sqrt(_nokta(a, a))
    return a * (1.0 / l) if l > 1e-12 else Vec3(a.x, a.y, a.z)


def _don(v, eksen, derece):
    """v vektörünü birim 'eksen' etrafında 'derece' döndürür (Rodrigues)."""
    t = math.radians(derece)
    c, s = math.cos(t), math.sin(t)
    return v * c + _kros(eksen, v) * s + eksen * (_nokta(eksen, v) * (1 - c))


def _dikles(f, u):
    """(ileri, yukarı) çiftini birbirine dik birim vektörlere çevirir."""
    f = _norm(f)
    return f, _norm(u - f * _nokta(u, f))


def yon_yaw_pitch(yaw, pitch):
    """Klasik yatay-dikey açıdan (ileri, yukarı) çifti: kamera hedefin etrafında bu açıdadır."""
    y, p = math.radians(yaw), math.radians(pitch)
    f = Vec3(-math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p))
    return _dikles(f, Vec3(0, 1, 0))

YERCEKIMI_TABLOSU = {
    "Merkür": 3.7,
    "Venüs": 8.87,
    "Dünya": 9.81,
    "Mars": 3.71,
    "Jüpiter": 24.79,
    "Satürn": 10.44,
    "Uranüs": 8.69,
    "Neptün": 11.15,
    "Ay": 1.62
}


# Açıklama: Sayıyı ekranda okunacak biçime çevirir
def bicim(v):
    if v == 0:
        return "0"
    if abs(v) < 0.01:
        return f"{v:.1e}"
    return f"{v:.2f}" if abs(v) < 10 else f"{v:.1f}"


# Açıklama: Kullanıcının oluşturduğu gezegenleri dosyadan okur
def ozel_yukle(yol=DOSYA):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


# Açıklama: Programın ana denetleyici sınıfı
class Uygulama(Entity):
    # Açıklama: Sahneyi, gezegenleri, kamerayı ve arayüzü kurar
    def __init__(self):
        super().__init__()
        camera.clip_plane_far = 5000
        camera.fov = 60
        window.color = Color(.02, .03, .08, 1)
        window.exit_button.visible = False
        window.fps_counter.enabled = False
        sahne_kur()

        # ---------- MODEL ----------
        self.lab_modu = False
        self.gezegenler, self.etiketler = [], {}
        for v in gezegenler.yukle():
            self.ekle(v)
        for v in ozel_yukle(DOSYA):
            self.ekle(v, True)

        self.secili = None
        self.T = 0.0
        self.calisiyor = True
        self.hiz = 1
        self.canli_t = 0.0
        self.dyn, self.btn = [], []
        self.goktaslari = []

        # kamera durumu
        self.dist = 100
        self.kam_f, self.kam_u = yon_yaw_pitch(25, 35)   # kameranın ileri / yukarı yönü (trackball)
        self.dist_h = self.dist
        self.hedef = Vec3(0, 0, 0)            # kameranın baktığı nokta
        self.surukle_sol = False
        self.surukle_orta = False
        self.bas = None
        self.olusum_aktif = False
        self.kamera_hassasiyet = 1.0

        self.serbest_merkez = Vec3(0, 0, 0)   # gezegen seçili değilken bakılan nokta
        self.pan_ofset = Vec3(0, 0, 0)        # sağ/orta sürükleyerek verilen kaydırma
        self.surukle_mod = None               # None | "orbit" | "pan" | "gezegen"
        self.surukle_tus = None               # "left" | "right" | "middle"
        self.surukle_gecti = False
        self.fare_onceki = None
        self.w_yat = 0.0                      # bırakınca süren dönüş (atalet), derece/sn
        self.w_dik = 0.0
        self.yon_hedef = None                 # (ileri, yukarı): R / Işık tarafı animasyonu
        self._yon_modlari = [0, 1, 2]         # camera'yı yönlendirme yöntemleri (otomatik seçilir)
        self.donme_acik = True                # gezegenler kendi ekseninde döner mi
        self.son_tik_zamani = 0.0
        self.son_tik_gezegen = None
        self.odak_eski_nokta = Vec3(0, 0, 0)
        self.odak_w = 1.0
        self.pos_eski = Vec3(0, 0, 0)
        self.pos_w = 1.0
        self.yakin_kesme = 0.1
        self.yuzey_surukle = False

        # --- YÜZEY, BAYRAK VE NUMUNE SİMÜLASYONU DEĞİŞKENLERİ ---
        self.yuzey_modu = False
        self.gecis_aktif = False
        self.gecis_t = 0.0
        self.hedef_yuzey_gezegen = None
        self.gecis_bas_pos = Vec3(0, 0, 0)

        # Kaydedilmiş kullanıcı ayarlarını yükle
        self.ayar = ayarlari_yukle()
        genel_yazi_olcegi_uygula(self.ayar["genel_yazi"])
        self.kamera_hassasiyet = float(self.ayar["kamera_hassasiyet"])
        self.ust_menu_yazi_olcegi = float(self.ayar["ust_menu_yazi"])
        self.tam_ekran_mod = bool(self.ayar["tam_ekran"])
        self.secili_bolge = "Otomatik"
        self.algilanan_bolge = None
        self.algilanan_hit_rgb = None
        self.secili_zaman = "Gündüz"
        self.mevcut_bolgeler = []
        self.birinci_sahis = False
        self.ucus_modu = False
        self.bildirim_t = 0.0

        self.yuzey_merkez = Vec3(0, -5000, 0)
        self.yuzey_kok = None
        self.yuzey_motor = None
        self.son_aspect = None
        self.panel_acik = True
        self.astronot = None
        self.sol_kol = None
        self.sag_kol = None
        self.sol_bacak = None
        self.sag_bacak = None
        self.ates_listesi = []
        self.numune_nesneleri = []
        self.dikilen_bayraklar = []
        self.envanter = {"Kaya": 0, "Buz": 0, "Lav": 0}
        self.bayrak_sayisi = 0
        self.bayrak_dokusu = turk_bayragi_doku()

        self.astronot_vy = 0.0
        self.yerde_mi = True
        self.yurume_zamani = 0.0
        self.yuzey_yaw = 0.0
        self.yuzey_pitch = 20.0
        self.yuzey_dist = 8.0
        self.yuzey_dist_h = 8.0
        self.yuzey_kam_y = 0.0
        self.yuzey_hizala = False

        # Atmosfer geçiş perdesi
        self.gecis_perde = Entity(parent=camera.ui, model="quad", scale=(4, 2),
                                  color=Color(0, 0, 0, 0), z=-5, enabled=False)

        # Sağ Tık Menüsü (hibrit bölge + gündüz/gece seçicili modern koyu cam kart)
        self.sag_tik_gezegen = None
        self.sag_tik_menu = Entity(parent=camera.ui, enabled=False, z=-3)
        panel_cerceve(self.sag_tik_menu, .44, .56, baslik=None, vurgu=TEMA_VURGU,
                      kapat=lambda: setattr(self.sag_tik_menu, "enabled", False), z=1)
        self.st_baslik = Yazi(parent=self.sag_tik_menu, text="Gezegen", position=(-.195, .252), scale=1.02, color=TEMA_ALTIN)
        self.st_konum = Yazi(parent=self.sag_tik_menu, text="Bölge algılandı", position=(-.195, .212), scale=0.72, color=SOLUK)
        self.btn_bolge = Dugme(parent=self.sag_tik_menu, text="Bölge: Otomatik", position=(0, .165), scale=(.39, .036),
                               text_size=0.84, color=TEMA_KART, on_click=self.bolge_degistir)
        self.btn_zaman_dilimi = Dugme(parent=self.sag_tik_menu, text="Işık: Gündüz", position=(0, .122), scale=(.39, .034),
                                      text_size=0.84, color=TEMA_KART, on_click=self.zaman_dilimi_degistir)
        Dugme(parent=self.sag_tik_menu, text="Gezegende Gez (İn)", position=(0, .072), scale=(.39, .042),
              text_size=0.92, color=Color(.14, .48, .66, .96), on_click=self.yuzey_modunu_baslat)

        # Yüzey HUD Paneli (modern yüzen sol üst kart)
        self.yuzey_hud = Entity(parent=camera.ui, enabled=False, z=-2)
        self.yh_kart = Entity(parent=self.yuzey_hud, position=(-window.aspect_ratio / 2 + .24, .22, 0))
        panel_cerceve(self.yh_kart, .44, .50, baslik=None, vurgu=TEMA_VURGU, z=1)
        self.yh_baslik = Yazi(parent=self.yh_kart, text="YÜZEY KEŞİF MODU", position=(-.20, .224), scale=.92, color=TEMA_ALTIN)
        self.yh_bilgi = Yazi(parent=self.yh_kart, text=" ", position=(-.20, .178), scale=0.74, color=YAZI)
        self.yh_envanter = Yazi(parent=self.yh_kart, text=" ", position=(-.20, -.005), scale=0.76, color=TEMA_YESIL)
        self.yh_ipucu = Yazi(parent=self.yuzey_hud, text=" ", origin=(0, 0), position=(0, -.435), scale=0.92, color=TEMA_ALTIN)

        # Platform Kontrol Paneli Kartı (konsola yaklaşınca veya uçuş modunda görünür)
        self.konsol_panel = Entity(parent=self.yuzey_hud, position=(0, -.335, 0), enabled=False)
        yuzen_kart(self.konsol_panel, .64, .115, vurgu=TEMA_VURGU, z=0.95)
        self.kp_baslik = Yazi(parent=self.konsol_panel, text="PLATFORM KONTROL PANELİ", origin=(0, 0),
                              position=(0, .034), scale=0.86, color=TEMA_VURGU)
        self.kp_metin = Yazi(parent=self.konsol_panel, text="[E] Platformu Uçur (Uzay Gemisi Modu)", origin=(0, 0),
                             position=(0, .002), scale=0.76, color=YAZI)
        self.kp_btn_uc = Dugme(parent=self.konsol_panel, text="Uçuşu Başlat (E)", position=(-.155, -.032),
                               scale=(.28, .032), text_size=0.80, color=Color(.14, .48, .66, .95),
                               on_click=self.platform_ucus_degistir)
        self.kp_btn_in = Dugme(parent=self.konsol_panel, text="Yüzeye İn (Q)", position=(.155, -.032),
                               scale=(.28, .032), text_size=0.80, color=Color(.16, .48, .36, .95),
                               on_click=self.platform_yuzeye_in)

        # Gaz devi / uçuş bildirim bandı (üst orta)
        self.yuzey_uyari_kart = Entity(parent=self.yuzey_hud, position=(0, .405, 0), enabled=False)
        yuzen_kart(self.yuzey_uyari_kart, .82, .062, vurgu=TEMA_ALTIN, z=0.95)
        self.yuzey_uyari_yazi = Yazi(parent=self.yuzey_uyari_kart, text=" ", origin=(0, 0),
                                     position=(0, 0), scale=0.84, color=TEMA_ALTIN)

        # Yüzey Etkileşim Düğmeleri
        Dugme(parent=self.yh_kart, text="Türk Bayrağı (F)", position=(-.102, -.102), scale=(.195, .035),
              text_size=0.82, color=Color(.65, .16, .20, .95), on_click=self.bayrak_dik)
        Dugme(parent=self.yh_kart, text="Numune Topla (E)", position=(.102, -.102), scale=(.195, .035),
              text_size=0.82, color=Color(.14, .46, .34, .95), on_click=self.numune_topla)
        self.btn_kamera_mod = Dugme(parent=self.yh_kart, text="Kamera: 3. Şahıs (V)", position=(0, -.150), scale=(.40, .035),
                                    text_size=0.84, color=Color(.16, .34, .52, .95), on_click=self.kamera_modu_degistir)
        Dugme(parent=self.yh_kart, text="Yörüngeye Dön (ESC)", position=(0, -.198), scale=(.40, .036),
              text_size=0.86, color=TEMA_KART, on_click=self.yuzey_modundan_cik)

        # --- TEHDİT VE SAVUNMA SİSTEMİ ---
        self.dunya_ref = next((g for g in self.gezegenler if g.v["ad"] == "Dünya"), None)
        self.tehditler = []
        self.fuzeler = []
        self.patlamalar = []

        self.alarm_yazi = Yazi(parent=camera.ui, text="!! TEHLİKE: DÜNYA'YA CİSİM YAKLAŞIYOR !!",
                               position=(0, .40), scale=1.5, color=Color(1, 0, 0, 1), origin=(0, 0))
        self.alarm_yazi.enabled = False

        try:
            from panda3d.core import Filename
            siren_mp3_yol = os.path.join(ASSETS, "siren.mp3")
            siren_wav_yol = os.path.join(ASSETS, "siren.wav")
            if os.path.exists(siren_mp3_yol):
                self.siren_sesi = application.base.loader.loadSfx(Filename.fromOsSpecific(siren_mp3_yol))
            elif os.path.exists(siren_wav_yol):
                self.siren_sesi = application.base.loader.loadSfx(Filename.fromOsSpecific(siren_wav_yol))
            else:
                self.siren_sesi = application.base.loader.loadSfx(Filename.fromOsSpecific(ses.patlama_yolu()))
                self.siren_sesi.setPlayRate(4.0)
            self.siren_sesi.setLoop(True)
            self.siren_sesi.setVolume(0.5)
        except Exception:
            self.siren_sesi = None
        self.siren_caliyor = False

        # ---------- ARAYÜZ ----------
        self.panel_kur()
        self.ayarlar_kur()
        self.form_kur()
        self.hakkinda_kur()
        self.alt_cubuk_kur()
        self.donus_kur()
        self.yz = YapayZekaPaneli(self)      # yapay zekâ paneli (yz_arayuz.py)
        self.arayuz_yerlestir()
        self.sec(None)

    # Açıklama: Patlama sesini çalar
    def patlama_sesi_cal(self):
        try:
            from panda3d.core import Filename
            yol = ses.patlama_yolu()
            patlama = application.base.loader.loadSfx(Filename.fromOsSpecific(yol))
            patlama.setVolume(0.8)
            patlama.play()
        except Exception:
            pass

    # Açıklama: Füze sesini çalar
    def fuze_sesi_cal(self):
        try:
            from panda3d.core import Filename
            yol = ses.patlama_yolu()
            fuze = application.base.loader.loadSfx(Filename.fromOsSpecific(yol))
            fuze.setPlayRate(2.8)
            fuze.setVolume(0.4)
            fuze.play()
        except Exception:
            pass

    # Açıklama: Arayüz etkileşim sesini çalar
    def etkilesim_sesi_cal(self, hiz=2.2):
        try:
            from panda3d.core import Filename
            yol = ses.patlama_yolu()
            efekt = application.base.loader.loadSfx(Filename.fromOsSpecific(yol))
            efekt.setPlayRate(hiz)
            efekt.setVolume(0.35)
            efekt.play()
        except Exception:
            pass

    def tum_cisimler(self):
        """Tüm gezegenleri ve onların etkileşimli 3B uydularını birlikte döndürür."""
        for g in self.gezegenler:
            yield g
            for u in getattr(g, "uydular", ()):
                yield u

    # Açıklama: Seçili gezegeni (uydu seçiliyse bağlı olduğu gezegeni) verir
    def aktif_ana_gezegen(self):
        if self.secili is None:
            return None
        return self.secili.ana_gezegen if getattr(self.secili, "uydu_mu", False) else self.secili

    # Açıklama: Uydu yörünge çizgilerinin görünürlüğünü günceller
    def uydu_yorungelerini_guncelle(self):
        aktif_ana = self.aktif_ana_gezegen()
        gorunur_mod = not (self.yuzey_modu or self.gecis_aktif)
        for g in self.gezegenler:
            goster = gorunur_mod and (aktif_ana is g)
            for u in getattr(g, "uydular", ()):
                u.yorunge.enabled = goster
                if goster:
                    u.yorunge.color = hx(u.v["renk"], 0.72 if self.secili is u else 0.28)

    # ================= model işlemleri =================
    def ekle(self, v, ozel=False):
        g = Gezegen3B(v, ozel, len(self.gezegenler))
        self.gezegenler.append(g)
        self.etiketler[g] = Yazi(parent=camera.ui, text=v["ad"], origin=(0, 0), scale=2.0,
                                 color=hx(v["renk"], 1, 1.15))
        for u in getattr(g, "uydular", ()):
            self.etiketler[u] = Yazi(parent=camera.ui, text=u.v["ad"], origin=(0, 0), scale=1.35,
                                     color=hx(u.v["renk"], 0.92, 1.12), enabled=False)
        return g

    # Açıklama: Özel gezegenleri dosyaya yazar
    def kaydet(self):
        yol = LAB_DOSYA if self.lab_modu else DOSYA
        try:
            with open(yol, "w", encoding="utf-8") as f:
                json.dump([g.v for g in self.gezegenler if g.ozel], f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    # Açıklama: En dış gezegenin yörünge uzaklığı
    @property
    def dmax(self):
        return max((g.d for g in self.gezegenler), default=16.0)

    def _sahneyi_temizle(self):
        """Mevcut sahnedeki tüm gezegen, uydu ve etiketleri güvenle temizler (Güneş kalır)."""
        self.secili = None
        self.sag_tik_gezegen = None
        self.sag_tik_menu.enabled = False
        self.dunya_ref = None
        self.olusum_aktif = False
        for m in self.goktaslari:
            destroy(m)
        self.goktaslari.clear()
        for g in self.gezegenler:
            for u in getattr(g, "uydular", ()):
                et = self.etiketler.pop(u, None)
                if et:
                    destroy(et)
            et = self.etiketler.pop(g, None)
            if et:
                destroy(et)
            g.sil()
        self.gezegenler.clear()

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Elif Özen | KATMAN: Controller (Yeni Gezegen Laboratuvarı Modu)]
    # KOD BLOĞU : laboratuvar_gecis() ve laboratuvar_temizle()
    # NASIL ÇALIŞIR?:
    #   - Mevcut Güneş Sistemi sahnesini güvenle temizleyip (Güneş merkezde kalır)
    #     kullanıcının sıfırdan kendi yıldız sistemini kurabileceği bağımsız bir
    #     laboratuvar sayfası açar; buradaki gezegenleri ayrı JSON dosyasında
    #     (laboratuvar_gezegenler.json) saklar.
    # -------------------------------------------------------------------------
    def laboratuvar_gecis(self):
        """Güneş Sistemi ile sıfırdan Yeni Laboratuvar sayfası arasında geçiş yapar."""
        if self.yuzey_modu or self.gecis_aktif:
            return
        self.kaydet()
        self.form_kapat()
        self._sahneyi_temizle()
        self.lab_modu = not self.lab_modu

        if self.lab_modu:
            for v in ozel_yukle(LAB_DOSYA):
                self.ekle(v, True)
            self.btn_lab.text = "Güneş Sistemi"
            self.btn_lab.color = Color(.18, .38, .58, .95)
            self.btn_lab_temizle.enabled = True
        else:
            for v in gezegenler.yukle():
                self.ekle(v)
            for v in ozel_yukle(DOSYA):
                self.ekle(v, True)
            self.dunya_ref = next((g for g in self.gezegenler if g.v["ad"] == "Dünya"), None)
            self.btn_lab.text = "Yeni Laboratuvar"
            self.btn_lab.color = Color(.24, .32, .52, .95)
            self.btn_lab_temizle.enabled = False

        self.sec(None, True)
        self.gorunumu_sifirla()
        self._lab_bos_durum_guncelle()

    def laboratuvar_temizle(self):
        """Yeni Laboratuvar sayfasındaki tüm gezegenleri silip sıfır sayfa açar."""
        if not self.lab_modu or self.yuzey_modu or self.gecis_aktif:
            return
        self._sahneyi_temizle()
        self.kaydet()
        self.sec(None, True)
        self.gorunumu_sifirla()
        self._lab_bos_durum_guncelle()

    # Açıklama: Boş laboratuvar uyarısını gösterir veya gizler
    def _lab_bos_durum_guncelle(self):
        if hasattr(self, "lab_bos_kart"):
            self.lab_bos_kart.enabled = bool(
                self.lab_modu and len(self.gezegenler) == 0
                and not self.yuzey_modu and not self.gecis_aktif and not self.form.enabled
            )

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Hüseyin Solak & Oğuzhan Öcal | KATMAN: Frontend (Yüzen Koyu Cam HUD)]
    # KOD BLOĞU : panel_kur(), alt_cubuk_kur(), arayuz_yerlestir()
    # NASIL ÇALIŞIR?:
    #   - panel_kur() (Hüseyin Solak): Sağ bilgi çekmecesini, atmosfer gaz yüzdesi
    #     çubuğunu ve 40 örneklemeli canlı sıcaklık/basınç/rüzgâr çizgi grafiklerini kurar.
    #   - alt_cubuk_kur() & arayuz_yerlestir() (Oğuzhan Öcal): Zaman kontrol kapsülünü,
    #     laboratuvar araçlarını ve sağ üst menüyü ekranın anlık en-boy oranına
    #     (window.aspect_ratio) göre taşma yapmayacak biçimde dinamik hizalar.
    # -------------------------------------------------------------------------
    # ================= arayüz kurulumu (modern yüzen koyu cam HUD) =================
    def panel_kur(self):
        self.sag_panel_grup = Entity(parent=camera.ui)
        ui = self.sag_panel_grup
        self.panel_w = 0.46
        self.PX = -self.panel_w / 2 + 0.024

        self.p_bg = yuzen_kart(ui, self.panel_w, .79, vurgu=None, z=1, collider="box")
        self.p_serit = Entity(parent=ui, model="quad", color=TEMA_VURGU, scale=(self.panel_w, .0045),
                              position=(0, .393, .5))

        self.p_ad = Yazi(parent=ui, text=" ", position=(self.PX, .370), scale=1.45)
        self.p_bilgi = Yazi(parent=ui, text=" ", position=(self.PX, .312), scale=0.76, color=SOLUK)
        self.p_stat = Yazi(parent=ui, text=" ", position=(self.PX, .135), scale=0.78, color=YAZI)
        self.p_atm = Yazi(parent=ui, text="ATMOSFER BİLEŞİMİ", position=(self.PX, .005), scale=.74)

        self.canli_grup = Entity(parent=ui)
        self.p_canli_baslik = Yazi(parent=self.canli_grup, text="CANLI ATMOSFER VERİSİ (simüle)",
                                   position=(self.PX, -.084), scale=.70, color=SOLUK)
        self.satirlar = []
        for i, (ad, _, birim, _, renk) in enumerate(CANLI):
            y = -.110 - i * .048
            t = Yazi(parent=self.canli_grup, text=" ", position=(self.PX, y), scale=.72, color=hx(renk, 1, 1.15))
            e = Entity(parent=self.canli_grup, color=hx(renk))
            self.satirlar.append((t, e, y))

    # Açıklama: Sağ bilgi panelini açar/kapatır
    def panel_degistir(self):
        self.panel_acik = not self.panel_acik
        if not self.yuzey_modu and not self.gecis_aktif:
            self.sag_panel_grup.enabled = self.panel_acik
        self.btn_panel.text = "Bilgi" if not self.panel_acik else "Gizle"

    # Açıklama: Alt kontrol çubuğunu oluşturur
    def alt_cubuk_kur(self):
        self.alt_cubuk_grup = Entity(parent=camera.ui)
        ui = self.alt_cubuk_grup

        # Alt-merkez yüzen zaman / hız kontrol kapsülü
        self.zaman_kapsul = Entity(parent=ui, position=(0, -.448, 0))
        yuzen_kart(self.zaman_kapsul, .285, .054, vurgu=TEMA_VURGU, z=0.95)
        self.btn_oynat = Dugme(parent=self.zaman_kapsul, text="Duraklat", position=(-.076, 0), scale=(.110, .036),
                               text_size=0.88, color=Color(.15, .48, .66, .95), on_click=self.oynat_durdur)
        self.btn_yavas = Dugme(parent=self.zaman_kapsul, text="-", position=(.005, 0), scale=(.034, .036),
                               text_size=0.95, color=TEMA_KART, on_click=lambda: self.hiz_degis(-1))
        self.hiz_yazi = Yazi(parent=self.zaman_kapsul, text="1x", origin=(0, 0), position=(.054, 0), scale=.88, color=TEMA_ALTIN)
        self.btn_hizli = Dugme(parent=self.zaman_kapsul, text="+", position=(.104, 0), scale=(.034, .036),
                               text_size=0.95, color=TEMA_KART, on_click=lambda: self.hiz_degis(1))

        # Alt-sol yüzen araç kapsülü (+ Yeni Gezegen + Yeni Laboratuvar + Temizle)
        self.sol_kapsul = Entity(parent=ui, position=(-.55, -.448, 0))
        self.sol_kapsul_bg = yuzen_kart(self.sol_kapsul, .435, .054, vurgu=TEMA_YESIL, z=0.95)
        self.btn_yeni = Dugme(parent=self.sol_kapsul, text="+ Yeni Gezegen", position=(-.134, 0), scale=(.146, .036),
                              text_size=0.80, color=Color(.14, .46, .34, .95), on_click=self.form_ac)
        self.btn_lab = Dugme(parent=self.sol_kapsul, text="Yeni Laboratuvar", position=(.024, 0), scale=(.152, .036),
                             text_size=0.80, color=Color(.24, .32, .52, .95), on_click=self.laboratuvar_gecis)
        self.btn_lab_temizle = Dugme(parent=self.sol_kapsul, text="Sıfırla", position=(.152, 0), scale=(.086, .036),
                                     text_size=0.78, color=Color(.52, .20, .24, .95), on_click=self.laboratuvar_temizle,
                                     enabled=False)

        # Boş Yeni Laboratuvar karşılama kartı
        self.lab_bos_kart = Entity(parent=camera.ui, position=(-.12, -.16, 0), enabled=False)
        yuzen_kart(self.lab_bos_kart, .56, .16, vurgu=TEMA_YESIL, z=0.95)
        Yazi(parent=self.lab_bos_kart, text="YENİ GEZEGEN LABORATUVARI", origin=(0, 0),
             position=(0, .042), scale=1.02, color=TEMA_YESIL)
        Yazi(parent=self.lab_bos_kart,
             text="Sıfırdan kendi yıldız sisteminizi kurabilirsiniz.\nSol alttaki '+ Yeni Gezegen' düğmesiyle ilk gezegeninizi oluşturun.",
             origin=(0, 0), position=(0, -.022), scale=0.78, color=YAZI)

        # Alt-sağ kompakt kısayol ipucu
        self.alt_ipucu = Yazi(parent=ui, text="Sol: Döndür | Sağ: Menü/Kaydır | R: Sıfırla | F11: Ekran",
                              origin=(.5, 0), position=(.65, -.452), scale=0.72, color=SOLUK)

        # Üst-sağ yüzen araç kapsülü
        self.ust_sag_kapsul = Entity(parent=camera.ui, position=(.5, .452, 0))
        self.ust_sag_bg = yuzen_kart(self.ust_sag_kapsul, .49, .054, vurgu=None, z=0.95)
        self.btn_panel = Dugme(parent=camera.ui, text="Gizle", position=(0, .452), scale=(.072, .036),
                               text_size=0.82, color=TEMA_KART, on_click=self.panel_degistir)
        self.btn_ayar = Dugme(parent=camera.ui, text="Ayarlar", position=(0, .452), scale=(.086, .036),
                              text_size=0.84, color=TEMA_KART, on_click=self.ayarlar_ac)
        self.btn_hak = Dugme(parent=camera.ui, text="Hakkında", position=(0, .452), scale=(.092, .036),
                             text_size=0.84, color=TEMA_KART, on_click=self.hakkinda_ac)
        self.btn_cikis = Dugme(parent=camera.ui, text="Çıkış", position=(0, .452), scale=(.074, .036),
                               text_size=0.84, color=Color(.58, .16, .22, .94), on_click=application.quit)

        # Üst-sol yüzen gezegen kapsülü arka planı ve aşağı açılan Uydu Dizini menüsü
        self.ust_sol_kapsul = Entity(parent=camera.ui, position=(-.3, .452, 0))
        self.ust_sol_bg = None
        self.uydu_menu_acik = False
        self.uydu_sekme_x = -0.10
        self.uydu_menu = Entity(parent=camera.ui, enabled=False, z=-1.6)
        self.uydu_menu_ogeler = []
        self.uydu_menu_sinir = (-10.0, -10.0, -10.0, -10.0)

    def arayuz_yerlestir(self):
        """Ekran çözünürlüğüne ve en-boy oranına göre tüm yüzen HUD kartlarını tam oturtur."""
        ar = max(1.2, float(window.aspect_ratio))
        self.son_aspect = ar
        sol = -ar / 2.0
        sag = ar / 2.0

        # Sağ yüzen bilgi çekmecesi (üst ve alt kapsüllerden boşluklu)
        self.sag_panel_grup.position = (sag - self.panel_w / 2.0 - 0.016, 0.0, 0)

        # Sağ üst yüzen araç kapsülü
        sag_butonlar = [self.btn_cikis, self.btn_hak, self.btn_ayar, self.btn_panel]
        if hasattr(self, "yz") and getattr(self.yz, "ac_btn", None):
            self.yz.ac_btn.scale = (.108, .036)
            sag_butonlar.append(self.yz.ac_btn)
        x = sag - 0.024
        sag_en_sag = x
        for b in sag_butonlar:
            bw = b.scale_x
            b.position = (x - bw / 2.0, .452)
            x -= bw + 0.007
        sag_en_sol = x + 0.007
        kapsul_w = (sag_en_sag - sag_en_sol) + 0.018
        self.ust_sag_kapsul.position = ((sag_en_sag + sag_en_sol) / 2.0, .452, 0)
        self.ust_sag_bg.scale_x = kapsul_w
        self.ust_sag_sinir = sag_en_sol - 0.022

        # Alt yüzen kapsüller
        self.zaman_kapsul.position = (0.0, -.448, 0)
        self.sol_kapsul.position = (sol + 0.236, -.448, 0)
        self.alt_ipucu.position = (sag - 0.020, -.452, 0)

        # Yüzey HUD kartı
        if hasattr(self, "yh_kart"):
            self.yh_kart.position = (sol + .24, .22, 0)

        self.butonlari_yenile()

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Oğuzhan Öcal | KATMAN: Frontend & Controller (Konfor Ayarları & Savunma)]
    # KOD BLOĞU : ayarlar_kur(), ekran_modu_degistir(), goktasi_gonder(), kuyruklu_yildiz_gonder()
    # NASIL ÇALIŞIR?:
    #   - Genel arayüz yazı boyutu, üst menü yazı ölçeği ve kamera hassasiyetini
    #     canlı kaydırıcılarla değiştirir ve ayarlar.json dosyasına kalıcı yazar.
    #   - Dünya'ya rastgele vektörden göktaşı veya kuyruklu yıldız fırlatır; cisim
    #     80 birime yaklaştığında update() içinde siren çalar ve Dünya'dan otomatik
    #     güdümlü savunma füzesi ateşlenerek tehdidi yörüngede imha eder.
    # -------------------------------------------------------------------------
    def ayarlar_kur(self):
        f = self.ayar_menu = Entity(parent=camera.ui, enabled=False, z=-2)
        panel_cerceve(f, .52, .68, baslik="AYARLAR & KONFOR", vurgu=TEMA_VURGU, kapat=self.ayarlar_kapat, z=1)

        self.sl_genel_yazi = Kaydirici(f, -.225, .215, .45, 0.75, 1.35, self.ayar["genel_yazi"], 0.05, "Genel Arayüz Yazı Boyutu", "x", 2)
        self.sl_menu_yazi = Kaydirici(f, -.225, .135, .45, 0.6, 1.5, self.ust_menu_yazi_olcegi, 0.1, "Üst Menü Yazı Boyutu", "x", 1)
        self.sl_kamera = Kaydirici(f, -.225, .055, .45, 0.1, 5.0, self.kamera_hassasiyet, 0.1, "Kamera Hassasiyeti", "x", 1)

        ekran_etiket = "Kenarlıksız Tam Ekran" if self.tam_ekran_mod else "Pencere Modu"
        self.btn_ekran_mod = Dugme(parent=f, text=f"Ekran Modu: {ekran_etiket} (F11)", position=(0, -.025),
                                   scale=(.45, .038), text_size=0.86, color=TEMA_KART, on_click=self.ekran_modu_degistir)

        Yazi(parent=f, text="SİMÜLASYON OLAYLARI", position=(-.225, -.095), scale=0.80, color=TEMA_ALTIN)
        Dugme(parent=f, text="Göktaşı Yolla", position=(-.115, -.150), scale=(.21, .038),
              text_size=0.86, color=Color(.48, .22, .16, .95), on_click=self.goktasi_gonder)
        Dugme(parent=f, text="Kuyruklu Yıldız", position=(.115, -.150), scale=(.21, .038),
              text_size=0.86, color=Color(.16, .42, .56, .95), on_click=self.kuyruklu_yildiz_gonder)

        self.btn_test = Dugme(parent=f, text=self._test_etiketi(), position=(0, -.205), scale=(.45, .038),
                              text_size=0.86, color=Color(.30, .24, .56, .95), on_click=self.donanim_testi_ac)
        self.donanim_paneli = DonanimPaneli(self, bitince=self.donanim_testi_bitti)

        Dugme(parent=f, text="Uygula ve Kaydet", position=(-.115, -.265), scale=(.21, .042),
              text_size=0.88, color=Color(.14, .52, .42, .95), on_click=self.ayarlar_uygula)
        Dugme(parent=f, text="İptal", position=(.115, -.265), scale=(.21, .042),
              text_size=0.88, color=TEMA_KART, on_click=self.ayarlar_kapat)

    # Açıklama: Ayarlardaki test düğmesinin yazısı (son puanla birlikte)
    def _test_etiketi(self):
        puan = self.ayar.get("donanim_puani")
        return "Donanım Testi Yap" if puan is None else f"Donanım Testi (Son puan: {puan}/100)"

    # Açıklama: Donanım ve responsive testini başlatır
    def donanim_testi_ac(self):
        self.ayarlar_kapat()
        self.donanim_paneli.baslat()

    # Açıklama: Test puanını ayarlara kaydeder
    def donanim_testi_bitti(self, puan):
        self.ayar["donanim_puani"] = puan
        ayarlari_kaydet(self.ayar)
        self.btn_test.text = self._test_etiketi()

    # Açıklama: Tam ekran ile pencere modu arasında geçer
    def ekran_modu_degistir(self):
        self.tam_ekran_mod = not self.tam_ekran_mod
        ekran_modu_uygula(self.tam_ekran_mod)
        etiket = "Kenarlıksız Tam Ekran" if self.tam_ekran_mod else "Pencere Modu"
        if hasattr(self, "btn_ekran_mod"):
            self.btn_ekran_mod.text = f"Ekran Modu: {etiket} (F11)"
        self.ayar["tam_ekran"] = self.tam_ekran_mod
        ayarlari_kaydet(self.ayar)
        self.son_aspect = None

    # Açıklama: Dünya’ya göktaşı tehdidi gönderir
    def goktasi_gonder(self):
        if not self.dunya_ref:
            return
        baslangic = self.dunya_ref.govde.world_position + Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)).normalized() * 150
        e = Entity(model='sphere', color=Color(.4, .3, .3, 1), scale=1.5, position=baslangic)
        self.tehditler.append({'ent': e, 'hedef': self.dunya_ref, 'hiz': 20, 'fuze_kalkti': False, 'tip': 'Göktaşı'})
        self.ayarlar_kapat()

    # Açıklama: Kuyruklu yıldız gönderir
    def kuyruklu_yildiz_gonder(self):
        if not self.dunya_ref:
            return
        baslangic = self.dunya_ref.govde.world_position + Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)).normalized() * 250
        e = Entity(model='sphere', color=Color(.7, .9, 1, 1), scale=(1.5, 1.5, 4), position=baslangic)
        self.tehditler.append({'ent': e, 'hedef': self.dunya_ref, 'hiz': 35, 'fuze_kalkti': False, 'tip': 'Kuyruklu Yıldız'})
        self.ayarlar_kapat()

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Elif Özen | KATMAN: Frontend & Controller (28 Parametreli Gezegen Oluşturucu)]
    # KOD BLOĞU : form_kur(), gelismis_parametre_degistir(), _form_veri_topla(), form_onizle()
    # NASIL ÇALIŞIR?:
    #   1) Temel modda hızlı fizik/iklim ayarlarını, "Gelişmiş Parametreler" açıldığında
    #      ise 4 sekmeye ayrılmış (İç Yapı, Atmosfer & Sera, Yörünge & Manyetosfer,
    #      Jeoloji & Ova/Sıradağ Hipsometrisi) 28 mühendislik ayarını gösterir ve Tür'ü
    #      otomatik olarak "Manuel" moda geçirir.
    #   2) Her kaydırıcı hareketinde astrobiyoloji.py Backend modülünü çağırarak sağdaki
    #      önizleme kartında kütleyi, yerçekimini, kaçış hızını, ESI indeksini,
    #      yaşanabilirlik yüzdesini ve 120 tür kataloğundan evrimleşen canlıları canlı günceller.
    # -------------------------------------------------------------------------
    def form_kur(self):
        f = self.form = Entity(parent=camera.ui, enabled=False, z=-2)
        panel_cerceve(f, 1.22, .90, baslik="GEZEGEN & ASTROBİYOLOJİ LABORATUVARI", vurgu=TEMA_YESIL, kapat=self.form_kapat, z=1)

        # ---- ÜST ORTAK SATIR: AD & TÜR ŞABLONU ----
        self.ad_giris = InputField(parent=f, default_value="Aether-7", position=(-.445, .346), scale=(.26, .032), character_limit=18)
        self.tur_listesi = ["Dünya Benzeri", "Kayalık", "Okyanus", "Çöl", "Buz", "Lav", "Gaz devi", "Buz devi", "Manuel"]
        self.tur = dongu_dugme(f, "Tür: ", self.tur_listesi, -.080, .346, .43)
        Entity(parent=f, model="quad", color=TEMA_KENAR, scale=(.72, .0016), position=(-.215, .316, .2))

        self._halka_listesi = ["Yok", "Parlak Buz", "İnce Kaya", "Koyu Karbon"]
        self._uydu_listesi = ["0", "1", "2", "3", "4"]
        self._atm_listesi = ["Oksijen-Azot", "CO2 Sera", "Azot-Metan", "Hidrojen-Helyum", "Kükürt/Volkanik", "Amonyak-Azot", "Yok"]

        # ---- 1) TEMEL GÖRÜNÜM GRUBU (Gelişmiş Parametreler kapalıyken) ----
        self.temel_grup = Entity(parent=f, enabled=True)
        Yazi(parent=self.temel_grup, text="TEMEL FİZİK & JEOLOJİ", position=(-.575, .292), scale=0.75, color=TEMA_ALTIN)
        self.halka = dongu_dugme(self.temel_grup, "Halka: ", self._halka_listesi, -.492, .244, .165)
        self.uydu_say = dongu_dugme(self.temel_grup, "Uydu: ", self._uydu_listesi, -.320, .244, .160)
        self.cap = Kaydirici(self.temel_grup, -.575, .155, .335, 1500, 140000, 12800, 200, "Çap", "km", 0)
        self.yogunluk = Kaydirici(self.temel_grup, -.575, .052, .335, 0.5, 13.5, 5.5, 0.1, "Yoğunluk", "g/cm³", 1)
        self.yas = Kaydirici(self.temel_grup, -.575, -.051, .335, 0.1, 13.0, 4.5, 0.1, "Gezegen Yaşı", "Mlyr", 1)
        self.t_ova = Kaydirici(self.temel_grup, -.575, -.154, .335, 25, 90, 72, 1, "Düzlük / Ova Oranı", "%", 0, renk=TEMA_YESIL)

        Yazi(parent=self.temel_grup, text="ATMOSFER & İKLİM", position=(-.195, .292), scale=0.75, color=TEMA_VURGU)
        self.atm_tip = dongu_dugme(self.temel_grup, "Atm: ", self._atm_listesi, -.027, .244, .335)
        self.manyetik = dongu_dugme(self.temel_grup, "Manyetik: ", ["Güçlü", "Zayıf", "Yok"], -.027, .196, .335)
        self.su_orani = Kaydirici(self.temel_grup, -.195, .122, .335, 0, 100, 68, 1, "Su / Okyanus", "%", 0)
        self.sicak = Kaydirici(self.temel_grup, -.195, .030, .335, -220, 480, 16, 1, "Ort. Sıcaklık", "°C", 0)
        self.basinc = Kaydirici(self.temel_grup, -.195, -.062, .335, 0.0, 90.0, 1.0, 0.1, "Yüzey Basıncı", "bar", 1)
        self.ruzgar = Kaydirici(self.temel_grup, -.195, -.154, .335, 0, 500, 35, 5, "Rüzgâr Hızı", "km/s", 0)
        Yazi(parent=self.temel_grup,
             text="Gelişmiş gezegen mühendisliği modu (iç yapı, sera, yörünge basıklığı, rölyef, 28 ayar) için aşağıdaki düğmeyi açın.",
             position=(-.575, -.228), scale=0.60, color=SOLUK)

        # ---- 2) 4 SEKMELİ GELİŞMİŞ GEZEGEN MÜHENDİSLİĞİ PANELİ (28 Parametre) ----
        self.gelismis_acik = False
        self.gelismis_grup = Entity(parent=f, enabled=False)
        sekme_adlari = ["1. İç Yapı & Fizik", "2. Atmosfer & İklim", "3. Yörünge & Dönüş", "4. Jeoloji & Arazi"]
        self.sekme_butonlar = []
        self.sekme_gruplari = []
        self.aktif_sekme = 0
        for s_i, s_ad in enumerate(sekme_adlari):
            bx = -.488 + s_i * .182
            sb = Dugme(parent=self.gelismis_grup, text=s_ad, position=(bx, .282), scale=(.174, .034),
                       text_size=0.72, color=TEMA_KART, on_click=lambda idx=s_i: self.form_sekme_sec(idx))
            sb._vurgu = Entity(parent=sb, model="quad", color=TEMA_VURGU, scale=(0.92, 0.09),
                               position=(0, -0.45, -0.05), enabled=False)
            self.sekme_butonlar.append(sb)
            sg = Entity(parent=self.gelismis_grup, enabled=(s_i == 0))
            self.sekme_gruplari.append(sg)

        # SEKME 1: İÇ YAPI & KOMPOZİSYON FİZİĞİ
        s0 = self.sekme_gruplari[0]
        self.g_cap = Kaydirici(s0, -.575, .176, .340, 1500, 140000, 12800, 200, "Gezegen Çapı", "km", 0)
        self.g_yog_mod = dongu_dugme(s0, "Yoğunluk: ", ["İç Yapıdan Otomatik", "Manuel Yoğunluk"], -.405, .092, .340)
        self.g_yogunluk = Kaydirici(s0, -.575, -.002, .340, 0.5, 13.5, 5.5, 0.1, "Ort. Yoğunluk", "g/cm³", 2)
        self.g_yas = Kaydirici(s0, -.575, -.110, .340, 0.1, 13.0, 4.5, 0.1, "Gezegen Yaşı", "Mlyr", 1)

        self.g_demir = Kaydirici(s0, -.195, .176, .340, 0, 85, 32, 1, "Demir Çekirdek", "%", 0, renk=Color(.90, .54, .32, 1))
        self.g_silikat = Kaydirici(s0, -.195, .074, .340, 0, 100, 68, 1, "Silikat Manto", "%", 0, renk=Color(.78, .68, .50, 1))
        self.g_buz = Kaydirici(s0, -.195, -.028, .340, 0, 90, 0, 1, "Yüksek Basınçlı Buz/Su", "%", 0, renk=Color(.46, .82, .98, 1))
        self.g_gaz = Kaydirici(s0, -.195, -.130, .340, 0, 95, 0, 1, "H / He Gaz Zarfı", "%", 0, renk=Color(.74, .60, .96, 1))
        self.ic_yapi_ozet = Yazi(parent=s0, text=" ", position=(-.575, -.212), scale=0.65, color=TEMA_ALTIN)

        # SEKME 2: ATMOSFER, SERA & RADYASYON
        s1 = self.sekme_gruplari[1]
        self.g_atm_tip = dongu_dugme(s1, "Bileşim: ", self._atm_listesi, -.405, .195, .340)
        self.g_basinc = Kaydirici(s1, -.575, .090, .340, 0.0, 90.0, 1.0, 0.1, "Yüzey Basıncı", "bar", 1)
        self.g_sicak = Kaydirici(s1, -.575, -.015, .340, -220, 480, 16, 1, "Ort. Yüzey Sıcaklığı", "°C", 0)
        self.g_sera = Kaydirici(s1, -.575, -.120, .340, 0.0, 5.0, 1.0, 0.1, "Sera Gazı Etkisi", "x", 1, renk=Color(.96, .66, .34, 1))

        self.g_bulut = Kaydirici(s1, -.195, .176, .340, 0, 100, 52, 1, "Bulut Örtüsü", "%", 0)
        self.g_ozon = Kaydirici(s1, -.195, .074, .340, 0, 100, 65, 1, "Ozon / UV Kalkanı", "%", 0, renk=TEMA_YESIL)
        self.g_ruzgar = Kaydirici(s1, -.195, -.028, .340, 0, 500, 35, 5, "Rüzgâr / Jet Hızı", "km/s", 0)
        self.g_isik = Kaydirici(s1, -.195, -.130, .340, 0.1, 3.5, 1.0, 0.1, "Yıldız Radyasyonu (Akı)", "x", 1, renk=TEMA_ALTIN)
        self.atm_ozet = Yazi(parent=s1, text=" ", position=(-.575, -.212), scale=0.65, color=TEMA_VURGU)

        # SEKME 3: YÖRÜNGE, DÖNÜŞ & MANYETOSFER
        s2 = self.sekme_gruplari[2]
        self.g_donus_tip = dongu_dugme(s2, "Dönüş: ", ["Düz", "Ters", "Gelgit Kilitli"], -.405, .195, .340)
        self.g_donme = Kaydirici(s2, -.575, .090, .340, 2, 720, 24, 2, "Gün Uzunluğu", "saat", 0)
        self.g_egim = Kaydirici(s2, -.575, -.015, .340, 0, 98, 23, 1, "Eksen Eğikliği", "°", 0)
        self.g_eksantrik = Kaydirici(s2, -.575, -.120, .340, 0.00, 0.60, 0.02, 0.02, "Yörünge Basıklığı (e)", "", 2)

        self.g_halka = dongu_dugme(s2, "Halka: ", self._halka_listesi, -.025, .195, .340)
        self.g_uydu = dongu_dugme(s2, "Doğal Uydu: ", self._uydu_listesi, -.025, .122, .340)
        self.g_manyetik_g = Kaydirici(s2, -.195, .022, .340, 0.0, 8.0, 0.6, 0.1, "Manyetosfer Gücü", "Gauss", 1, renk=TEMA_YESIL)
        self.yorunge_ozet = Yazi(parent=s2, text=" ", position=(-.195, -.080), scale=0.65, color=TEMA_YESIL)

        # SEKME 4: JEOLOJİ, YÜZEY & HİPSOMETRİK ARAZİ (OVA / SIRADAĞ)
        s3 = self.sekme_gruplari[3]
        self.g_kimya = dongu_dugme(s3, "Kabuk: ", astrobiyoloji.YUZEY_KIMYALARI, -.405, .195, .340)
        self.g_su = Kaydirici(s3, -.575, .090, .340, 0, 100, 68, 1, "Okyanus / Sıvı Örtüsü", "%", 0)
        self.g_ova = Kaydirici(s3, -.575, -.015, .340, 25, 90, 72, 1, "Geniş Ova & Düzlük Oranı", "%", 0, renk=TEMA_YESIL)
        self.g_rolyef = Kaydirici(s3, -.575, -.120, .340, 0.2, 2.5, 1.0, 0.1, "Sıradağ Rölyef Yüksekliği", "x", 1, renk=TEMA_ALTIN)

        self.g_ic_isi = Kaydirici(s3, -.195, .176, .340, 0.0, 3.0, 1.0, 0.1, "Tektonik İç Isı Akısı", "x", 1, renk=Color(.96, .54, .28, 1))
        self.g_krater = Kaydirici(s3, -.195, .074, .340, 0.0, 2.5, 0.8, 0.1, "Çarpma Krater Yoğunluğu", "x", 1)
        self.g_albedo = Kaydirici(s3, -.195, -.028, .340, 5, 92, 30, 1, "Yüzey Albedosu (Yansıtma)", "%", 0)
        self.jeoloji_ozet = Yazi(parent=s3, text=" ", position=(-.195, -.118), scale=0.64, color=TEMA_YESIL)

        self.form_sekme_sec(0)

        # ---- SAĞ SÜTUN: CANLI FİZİK, ESI & 120 TÜR ASTROBİYOLOJİ ÖNİZLEME ----
        self.oniz_kart = Entity(parent=f, position=(.380, .034, 0.3))
        yuzen_kart(self.oniz_kart, .41, .68, vurgu=TEMA_YESIL, z=0.2)
        Yazi(parent=f, text="CANLI ASTROBİYOLOJİ ÖNİZLEME", position=(.192, .350), scale=0.71, color=TEMA_YESIL)
        self.oniz_renk_kare = Entity(parent=f, model="quad", color=hx("#4a94e8"), scale=(.015, .015), position=(.200, .308, -.02))
        self.oniz_sinif = Yazi(parent=f, text="Sınıf: Dünya Benzeri", position=(.215, .316), scale=0.69, color=TEMA_ALTIN)
        self.oniz_esi = Yazi(parent=f, text="ESI: %98", position=(.192, .282), scale=0.67, color=TEMA_VURGU)
        self.oniz_fizik = Yazi(parent=f, text=" ", position=(.192, .248), scale=0.64, color=YAZI)
        self.oniz_skor_yazi = Yazi(parent=f, text="YAŞANABİLİRLİK: %0", position=(.192, .172), scale=0.74, color=TEMA_ALTIN)
        Entity(parent=f, model="quad", color=Color(.08, .11, .18, .95), scale=(.366, .015),
               origin=(-.5, 0), position=(.192, .140, -.01))
        self.oniz_bar = Entity(parent=f, model="quad", color=TEMA_YESIL, scale=(.20, .015),
                               origin=(-.5, 0), position=(.192, .140, -.02))
        self.oniz_seviye = Yazi(parent=f, text=" ", position=(.192, .114), scale=0.66, color=TEMA_VURGU)
        self.oniz_canli = Yazi(parent=f, text=" ", position=(.192, .040), scale=0.62, color=SOLUK)

        self._son_tur_idx = self.tur.sec
        self._son_kompozisyon = (32.0, 68.0, 0.0, 0.0)
        self._son_oniz_imza = None

        # ---- ALTTA GELİŞMİŞ PARAMETRELER ANAHTARI + EYLEM DÜĞMELERİ ----
        self.btn_gelismis = Dugme(
            parent=f, text="Gelişmiş Parametreler: Kapalı  (28 Mühendislik Ayarı -> Manuel Mod)",
            position=(-.215, -.312), scale=(.72, .036), text_size=0.76,
            color=Color(.12, .16, .24, .95), on_click=self.gelismis_parametre_degistir,
        )
        Dugme(parent=f, text="Göktaşı Çarpışmasıyla Oluştur", position=(-.36, -.382), scale=(.34, .042),
              text_size=0.84, color=Color(.14, .52, .38, .95), on_click=self.olustur)
        Dugme(parent=f, text="Rastgele Yaşam Dünyası", position=(-.01, -.382), scale=(.27, .042),
              text_size=0.82, color=Color(.18, .38, .58, .95), on_click=self.form_rastgele_yasanabilir)
        Dugme(parent=f, text="Seçiliyi Sil", position=(.24, -.382), scale=(.15, .042),
              text_size=0.84, color=Color(.58, .18, .22, .95), on_click=self.sil)
        Dugme(parent=f, text="Kapat", position=(.45, -.382), scale=(.15, .042),
              text_size=0.84, color=TEMA_KART, on_click=self.form_kapat)

    # Açıklama: Gezegen formunda sekme değiştirir
    def form_sekme_sec(self, idx):
        self.aktif_sekme = idx % len(self.sekme_gruplari)
        Kaydirici.aktif = None
        for i, (sb, sg) in enumerate(zip(self.sekme_butonlar, self.sekme_gruplari)):
            aktif = (i == self.aktif_sekme)
            sg.enabled = aktif
            sb.color = Color(.16, .42, .56, .98) if aktif else TEMA_KART
            sb._vurgu.enabled = aktif

    # Açıklama: Temel sekmedeki değerleri gelişmiş parametrelere taşır
    def _temelden_gelismise_aktar(self):
        self.g_cap.ata(self.cap.deger)
        self.g_yogunluk.ata(self.yogunluk.deger)
        self.g_yas.ata(self.yas.deger)
        self.g_ova.ata(self.t_ova.deger)
        self.g_su.ata(self.su_orani.deger)
        self.g_sicak.ata(self.sicak.deger)
        self.g_basinc.ata(self.basinc.deger)
        self.g_ruzgar.ata(self.ruzgar.deger)
        self.g_atm_tip.ata(self.atm_tip.sec)
        self.g_halka.ata(self.halka.sec)
        self.g_uydu.ata(self.uydu_say.sec)
        mag_map = {0: 0.6, 1: 0.15, 2: 0.0}
        self.g_manyetik_g.ata(mag_map.get(self.manyetik.sec, 0.6))

    # Açıklama: Gelişmiş parametreleri temel sekmeye taşır
    def _gelismisten_temele_aktar(self):
        self.cap.ata(self.g_cap.deger)
        self.yogunluk.ata(self.g_yogunluk.deger)
        self.yas.ata(self.g_yas.deger)
        self.t_ova.ata(self.g_ova.deger)
        self.su_orani.ata(self.g_su.deger)
        self.sicak.ata(self.g_sicak.deger)
        self.basinc.ata(self.g_basinc.deger)
        self.ruzgar.ata(self.g_ruzgar.deger)
        self.atm_tip.ata(self.g_atm_tip.sec)
        self.halka.ata(self.g_halka.sec)
        self.uydu_say.ata(self.g_uydu.sec)
        mg = float(self.g_manyetik_g.deger)
        self.manyetik.ata(0 if mg >= 0.45 else (1 if mg >= 0.08 else 2))

    def gelismis_parametre_degistir(self):
        """Gelişmiş Parametreler açıldığında 4 sekmeli 28 ayar görünür ve Tür otomatik 'Manuel' olur."""
        Kaydirici.aktif = None
        self.gelismis_acik = not self.gelismis_acik
        manuel_idx = self.tur_listesi.index("Manuel")
        if self.gelismis_acik:
            self._temelden_gelismise_aktar()
            self.temel_grup.enabled = False
            self.gelismis_grup.enabled = True
            self.tur.ata(manuel_idx)
            self._son_tur_idx = manuel_idx
            self.btn_gelismis.text = "Gelişmiş Parametreler: Açık  (4 Sekme / 28 Ayar - Manuel Mod Aktif)"
            self.btn_gelismis.color = Color(.14, .40, .34, .96)
        else:
            self._gelismisten_temele_aktar()
            self.gelismis_grup.enabled = False
            self.temel_grup.enabled = True
            if self.tur.sec == manuel_idx:
                self.tur.ata(0)
                self._son_tur_idx = 0
            self.btn_gelismis.text = "Gelişmiş Parametreler: Kapalı  (28 Mühendislik Ayarı -> Manuel Mod)"
            self.btn_gelismis.color = Color(.12, .16, .24, .95)
        self._son_oniz_imza = None
        self.form_onizle()

    def _sablon_degerleri_uygula(self, d):
        """28 parametreli sözlüğü hem gelişmiş sekmelere hem temel görünüme uygular."""
        self.g_cap.ata(d["cap"])
        self.g_demir.ata(d["demir"])
        self.g_silikat.ata(d["silikat"])
        self.g_buz.ata(d["buz"])
        self.g_gaz.ata(d["gaz"])
        self.g_yog_mod.ata(d.get("yog_mod", 0))
        self.g_yogunluk.ata(d["yog"])
        self._son_kompozisyon = (float(self.g_demir.deger), float(self.g_silikat.deger), float(self.g_buz.deger), float(self.g_gaz.deger))
        self.g_yas.ata(d["yas"])
        self.g_atm_tip.ata(d["atm_i"])
        self.g_basinc.ata(d["bas"])
        self.g_sicak.ata(d["sic"])
        self.g_sera.ata(d["sera"])
        self.g_bulut.ata(d["bulut"])
        self.g_ozon.ata(d["ozon"])
        self.g_ruzgar.ata(d["ruz"])
        self.g_isik.ata(d["isik"])
        self.g_donus_tip.ata(d["donus_i"])
        self.g_donme.ata(d["donme"])
        self.g_egim.ata(d["egim"])
        self.g_eksantrik.ata(d["eks"])
        self.g_halka.ata(d.get("halka_i", 0))
        self.g_uydu.ata(d.get("uydu_i", 0))
        self.g_manyetik_g.ata(d["mag_g"])
        self.g_kimya.ata(d["kim_i"])
        self.g_su.ata(d["su"])
        self.g_ova.ata(d["ova"])
        self.g_rolyef.ata(d["rolyef"])
        self.g_ic_isi.ata(d["ic_isi"])
        self.g_krater.ata(d["krater"])
        self.g_albedo.ata(d["albedo"])
        self._gelismisten_temele_aktar()

    def _tur_varsayilan_uygula(self, tur):
        """Hazır bir tür seçildiğinde 28 parametrenin tamamına gerçekçi bilimsel şablon uygular."""
        if tur == "Manuel":
            if not self.gelismis_acik:
                self._temelden_gelismise_aktar()
                self.gelismis_acik = True
                self.temel_grup.enabled = False
                self.gelismis_grup.enabled = True
                self.btn_gelismis.text = "Gelişmiş Parametreler: Açık  (4 Sekme / 28 Ayar - Manuel Mod Aktif)"
                self.btn_gelismis.color = Color(.14, .40, .34, .96)
            return
        sablon = {
            "Dünya Benzeri": dict(cap=12800, demir=32, silikat=67, buz=1, gaz=0, yog=5.51, yog_mod=1, yas=4.5,
                                  atm_i=0, bas=1.0, sic=16, sera=1.0, bulut=54, ozon=68, ruz=30, isik=1.0,
                                  donus_i=0, donme=24, egim=23, eks=0.02, halka_i=0, uydu_i=1, mag_g=0.6,
                                  kim_i=0, su=68, ova=72, rolyef=1.0, ic_isi=1.0, krater=0.3, albedo=30),
            "Kayalık":       dict(cap=7600, demir=36, silikat=64, buz=0, gaz=0, yog=5.10, yog_mod=0, yas=4.3,
                                  atm_i=6, bas=0.0, sic=-30, sera=0.0, bulut=0, ozon=0, ruz=0, isik=1.3,
                                  donus_i=0, donme=160, egim=4, eks=0.14, halka_i=0, uydu_i=0, mag_g=0.05,
                                  kim_i=0, su=0, ova=68, rolyef=1.1, ic_isi=0.2, krater=1.8, albedo=14),
            "Okyanus":       dict(cap=15800, demir=22, silikat=50, buz=28, gaz=0, yog=4.45, yog_mod=1, yas=4.1,
                                  atm_i=0, bas=1.8, sic=22, sera=1.3, bulut=72, ozon=75, ruz=60, isik=1.1,
                                  donus_i=0, donme=18, egim=14, eks=0.03, halka_i=0, uydu_i=2, mag_g=0.9,
                                  kim_i=2, su=94, ova=78, rolyef=0.7, ic_isi=1.1, krater=0.1, albedo=26),
            "Çöl":           dict(cap=11200, demir=28, silikat=72, buz=0, gaz=0, yog=4.95, yog_mod=0, yas=4.6,
                                  atm_i=1, bas=0.7, sic=42, sera=1.6, bulut=14, ozon=22, ruz=90, isik=1.3,
                                  donus_i=0, donme=26, egim=25, eks=0.08, halka_i=0, uydu_i=1, mag_g=0.18,
                                  kim_i=1, su=8, ova=76, rolyef=0.9, ic_isi=0.5, krater=0.9, albedo=25),
            "Buz":           dict(cap=9600, demir=12, silikat=34, buz=54, gaz=0, yog=2.65, yog_mod=0, yas=4.5,
                                  atm_i=2, bas=1.2, sic=-138, sera=0.8, bulut=45, ozon=18, ruz=38, isik=0.3,
                                  donus_i=0, donme=38, egim=12, eks=0.06, halka_i=1, uydu_i=1, mag_g=0.22,
                                  kim_i=2, su=58, ova=75, rolyef=0.8, ic_isi=1.4, krater=0.9, albedo=68),
            "Lav":           dict(cap=11000, demir=48, silikat=52, buz=0, gaz=0, yog=6.15, yog_mod=1, yas=1.1,
                                  atm_i=4, bas=4.5, sic=220, sera=3.2, bulut=64, ozon=5, ruz=115, isik=2.3,
                                  donus_i=2, donme=48, egim=6, eks=0.18, halka_i=2, uydu_i=0, mag_g=0.4,
                                  kim_i=4, su=4, ova=64, rolyef=1.4, ic_isi=2.6, krater=0.4, albedo=12),
            "Gaz devi":      dict(cap=98000, demir=3, silikat=7, buz=10, gaz=80, yog=1.25, yog_mod=1, yas=4.5,
                                  atm_i=3, bas=18.0, sic=-95, sera=1.8, bulut=92, ozon=15, ruz=280, isik=0.4,
                                  donus_i=0, donme=10, egim=3, eks=0.05, halka_i=1, uydu_i=4, mag_g=4.2,
                                  kim_i=0, su=0, ova=75, rolyef=1.0, ic_isi=1.8, krater=0.0, albedo=52),
            "Buz devi":      dict(cap=49000, demir=4, silikat=16, buz=58, gaz=22, yog=1.62, yog_mod=1, yas=4.5,
                                  atm_i=3, bas=10.0, sic=-185, sera=1.2, bulut=80, ozon=10, ruz=240, isik=0.2,
                                  donus_i=1, donme=16, egim=62, eks=0.04, halka_i=3, uydu_i=3, mag_g=0.8,
                                  kim_i=2, su=0, ova=75, rolyef=1.0, ic_isi=0.9, krater=0.0, albedo=58),
        }
        if tur in sablon:
            self._sablon_degerleri_uygula(sablon[tur])

    def form_rastgele_yasanabilir(self):
        """Farklı biyokimya, yerçekimi ve morfolojilerde zengin yaşanabilir gezegen senaryosu doldurur."""
        senaryolar = [
            ("Veridia-9",  0, dict(cap=8800, demir=26, silikat=66, buz=8, gaz=0, yog=4.45, yog_mod=1, yas=4.8,
                                   atm_i=0, bas=1.4, sic=21, sera=1.1, bulut=58, ozon=76, ruz=28, isik=0.9,
                                   donus_i=0, donme=28, egim=18, eks=0.02, halka_i=1, uydu_i=1, mag_g=0.7,
                                   kim_i=3, su=72, ova=76, rolyef=0.9, ic_isi=1.1, krater=0.2, albedo=31)),
            ("Titanis-X",  2, dict(cap=17600, demir=24, silikat=52, buz=24, gaz=0, yog=5.60, yog_mod=1, yas=4.3,
                                   atm_i=0, bas=2.2, sic=19, sera=1.3, bulut=68, ozon=82, ruz=65, isik=1.1,
                                   donus_i=0, donme=20, egim=12, eks=0.04, halka_i=0, uydu_i=3, mag_g=1.4,
                                   kim_i=2, su=90, ova=80, rolyef=0.7, ic_isi=1.2, krater=0.1, albedo=25)),
            ("Umbra-4",    1, dict(cap=14400, demir=38, silikat=60, buz=2, gaz=0, yog=6.30, yog_mod=1, yas=5.2,
                                   atm_i=1, bas=4.2, sic=8, sera=2.1, bulut=74, ozon=48, ruz=55, isik=0.4,
                                   donus_i=2, donme=64, egim=8, eks=0.06, halka_i=0, uydu_i=1, mag_g=1.1,
                                   kim_i=3, su=50, ova=74, rolyef=1.0, ic_isi=1.6, krater=0.4, albedo=22)),
            ("Goliath-K",  0, dict(cap=21800, demir=42, silikat=56, buz=2, gaz=0, yog=6.75, yog_mod=1, yas=4.7,
                                   atm_i=0, bas=2.8, sic=24, sera=1.4, bulut=60, ozon=85, ruz=85, isik=1.2,
                                   donus_i=0, donme=14, egim=16, eks=0.03, halka_i=2, uydu_i=2, mag_g=2.4,
                                   kim_i=1, su=56, ova=78, rolyef=0.8, ic_isi=1.4, krater=0.3, albedo=28)),
            ("Aurelia-5",  0, dict(cap=12900, demir=32, silikat=66, buz=2, gaz=0, yog=5.55, yog_mod=1, yas=5.1,
                                   atm_i=0, bas=1.1, sic=17, sera=1.0, bulut=50, ozon=74, ruz=22, isik=1.0,
                                   donus_i=0, donme=24, egim=22, eks=0.01, halka_i=0, uydu_i=2, mag_g=0.8,
                                   kim_i=0, su=66, ova=74, rolyef=1.0, ic_isi=1.0, krater=0.2, albedo=30)),
            ("Sulfuria-3", 0, dict(cap=10400, demir=30, silikat=66, buz=4, gaz=0, yog=4.95, yog_mod=1, yas=4.4,
                                   atm_i=5, bas=1.9, sic=26, sera=1.5, bulut=62, ozon=54, ruz=45, isik=0.8,
                                   donus_i=1, donme=32, egim=28, eks=0.07, halka_i=3, uydu_i=1, mag_g=0.6,
                                   kim_i=5, su=48, ova=72, rolyef=1.1, ic_isi=1.8, krater=0.5, albedo=34)),
        ]
        ad, tur_i, d = random.choice(senaryolar)
        self.ad_giris.text = ad
        hedef_tur_i = self.tur_listesi.index("Manuel") if self.gelismis_acik else tur_i
        self.tur.ata(hedef_tur_i)
        self._son_tur_idx = hedef_tur_i
        self._sablon_degerleri_uygula(d)
        self._son_oniz_imza = None
        self.form_onizle()

    # Açıklama: Formdaki değerleri okuyup fizik ve canlılık analizini yapar
    def _form_veri_topla(self):
        if not self.gelismis_acik:
            self._temelden_gelismise_aktar()

        tur = self.tur.secenekler[self.tur.sec]
        atm_tip = self.g_atm_tip.secenekler[self.g_atm_tip.sec]
        kimya = self.g_kimya.secenekler[self.g_kimya.sec]
        donus_tip = self.g_donus_tip.secenekler[self.g_donus_tip.sec]
        halka_tip = self.g_halka.secenekler[self.g_halka.sec]

        demir = float(self.g_demir.deger)
        silikat = float(self.g_silikat.deger)
        buz = float(self.g_buz.deger)
        gaz_oran = float(self.g_gaz.deger)
        top_k = max(1e-3, demir + silikat + buz + gaz_oran)
        n_fe, n_si, n_buz, n_gaz = (demir / top_k * 100.0, silikat / top_k * 100.0,
                                    buz / top_k * 100.0, gaz_oran / top_k * 100.0)

        cap = float(self.g_cap.deger)
        yog = float(self.g_yogunluk.deger)
        yas = float(self.g_yas.deger)
        su = float(self.g_su.deger)
        ova_orani = float(self.g_ova.deger)
        rolyef = float(self.g_rolyef.deger)
        ic_isi = float(self.g_ic_isi.deger)
        krater_yogunluk = float(self.g_krater.deger)
        albedo = float(self.g_albedo.deger)

        sic = float(self.g_sicak.deger)
        bas = 0.0 if atm_tip == "Yok" else float(self.g_basinc.deger)
        sera = 0.0 if atm_tip == "Yok" else float(self.g_sera.deger)
        bulut_oran = 0.0 if atm_tip == "Yok" else float(self.g_bulut.deger)
        ozon = 0.0 if atm_tip == "Yok" else float(self.g_ozon.deger)
        ruz = 0.0 if atm_tip == "Yok" else float(self.g_ruzgar.deger)
        isik = float(self.g_isik.deger)

        uydu_n = int(self.g_uydu.secenekler[self.g_uydu.sec])
        egim = float(self.g_egim.deger)
        donme = float(self.g_donme.deger)
        eksantriklik = float(self.g_eksantrik.deger)
        manyetik_g = float(self.g_manyetik_g.deger)
        manyetik = "Güçlü" if manyetik_g >= 0.45 else ("Zayıf" if manyetik_g >= 0.08 else "Yok")
        tektonik = "Yüksek" if ic_isi >= 1.6 else ("Yok" if ic_isi < 0.25 else "Orta")

        fiz = astrobiyoloji.fizik_hesapla(cap, yog)
        atm_k = 0.0 if atm_tip == "Yok" or bas < 0.02 else min(0.94, 0.24 + min(0.66, bas * 0.14))

        ham = dict(
            ad=(self.ad_giris.text or "Aether-7").strip()[:18],
            tur_ad=tur,
            yaricap_km=cap / 2.0,
            uydu=uydu_n,
            sicak=sic,
            basinc=bas,
            sera=sera,
            bulut_oran=bulut_oran,
            ozon=ozon,
            ruzgar=ruz,
            atm_tip=atm_tip,
            atm_renk=astrobiyoloji.ATMOSFER_RENK.get(atm_tip, "#7a98b8"),
            atm_k=atm_k,
            gazlar=astrobiyoloji.ATMOSFER_GAZLARI.get(atm_tip, [("Diğer", 100)]),
            cekimi=fiz["cekimi"],
            kutle=fiz["kutle"],
            kacis_kms=fiz["kacis_kms"],
            yogunluk=yog,
            demir=round(n_fe, 1),
            silikat=round(n_si, 1),
            buz=round(n_buz, 1),
            gaz_oran=round(n_gaz, 1),
            yas=yas,
            su_orani=su,
            ova_orani=ova_orani,
            rolyef=rolyef,
            ic_isi=ic_isi,
            krater_yogunluk=krater_yogunluk,
            manyetik=manyetik,
            manyetik_g=manyetik_g,
            kimya=kimya,
            tektonik=tektonik,
            egim=egim,
            donme=donme,
            donus_tip=donus_tip,
            eksantriklik=eksantriklik,
            isik=isik,
            albedo=albedo,
            halka_tip=halka_tip,
        )
        gor = astrobiyoloji.gezegen_sinif_ve_renk(ham)
        ham["sinif_ad"] = gor["sinif"]
        ham["tur_ad"] = gor["sinif"]
        ham["renk"] = gor["renk"]
        ham["palet"] = gor["palet"]
        ham["doku"] = gor["doku"]
        halka_renk_tablo = {
            "Yok": None,
            "Parlak Buz": "#d8ecf8",
            "İnce Kaya": "#9e8e7a",
            "Koyu Karbon": "#5e6472",
        }
        ham["halka"] = halka_renk_tablo.get(halka_tip, gor["renk"])
        bio = astrobiyoloji.analiz_et(ham)
        ham["biyosfer"] = bio
        return ham, fiz, bio

    # Açıklama: Gezegen oluşturulmadan önizlemesini gösterir
    def form_onizle(self):
        if self.tur.sec != self._son_tur_idx:
            self._son_tur_idx = self.tur.sec
            self._tur_varsayilan_uygula(self.tur.secenekler[self.tur.sec])

        # Gelişmiş Sekme 1: Kullanıcı yoğunluk çubuğunu elle çekerse Manuel Yoğunluk moduna geç
        if self.gelismis_acik:
            if Kaydirici.aktif is self.g_yogunluk and self.g_yog_mod.sec == 0:
                self.g_yog_mod.ata(1)
            komp = (round(self.g_demir.deger, 0), round(self.g_silikat.deger, 0),
                    round(self.g_buz.deger, 0), round(self.g_gaz.deger, 0))
            if komp != self._son_kompozisyon:
                self._son_kompozisyon = komp
                if self.g_yog_mod.sec == 0:
                    self.g_yogunluk.ata(astrobiyoloji.kompozisyondan_yogunluk(*komp))
            elif self.g_yog_mod.sec == 0 and Kaydirici.aktif is None:
                hedef_yog = astrobiyoloji.kompozisyondan_yogunluk(*komp)
                if abs(self.g_yogunluk.deger - hedef_yog) > 0.05:
                    self.g_yogunluk.ata(hedef_yog)

        imza = (
            self.tur.sec, self.gelismis_acik, self.aktif_sekme,
            self.halka.sec, self.uydu_say.sec, self.atm_tip.sec, self.manyetik.sec,
            round(self.cap.deger, 0), round(self.yogunluk.deger, 1), round(self.yas.deger, 1), round(self.t_ova.deger, 0),
            round(self.su_orani.deger, 0), round(self.sicak.deger, 0), round(self.basinc.deger, 1), round(self.ruzgar.deger, 0),
            self.g_yog_mod.sec, self.g_atm_tip.sec, self.g_donus_tip.sec, self.g_halka.sec, self.g_uydu.sec, self.g_kimya.sec,
            round(self.g_cap.deger, 0), round(self.g_yogunluk.deger, 2), round(self.g_yas.deger, 1),
            round(self.g_demir.deger, 0), round(self.g_silikat.deger, 0), round(self.g_buz.deger, 0), round(self.g_gaz.deger, 0),
            round(self.g_basinc.deger, 1), round(self.g_sicak.deger, 0), round(self.g_sera.deger, 1),
            round(self.g_bulut.deger, 0), round(self.g_ozon.deger, 0), round(self.g_ruzgar.deger, 0), round(self.g_isik.deger, 1),
            round(self.g_donme.deger, 0), round(self.g_egim.deger, 0), round(self.g_eksantrik.deger, 2), round(self.g_manyetik_g.deger, 1),
            round(self.g_su.deger, 0), round(self.g_ova.deger, 0), round(self.g_rolyef.deger, 1),
            round(self.g_ic_isi.deger, 1), round(self.g_krater.deger, 1), round(self.g_albedo.deger, 0),
        )
        if imza == self._son_oniz_imza:
            return
        self._son_oniz_imza = imza
        v, fiz, bio = self._form_veri_topla()

        # Sekme alt özet satırları
        self.ic_yapi_ozet.text = (
            f"Normalize Kütle: Fe %{v['demir']:.0f} | Si %{v['silikat']:.0f} | Buz %{v['buz']:.0f} | H/He %{v['gaz_oran']:.0f} "
            f"-> g: {fiz['cekimi']:.2f} m/s²"
        )
        self.atm_ozet.text = (
            f"Atmosfer Optiği: Bulut %{v['bulut_oran']:.0f} | Ozon %{v['ozon']:.0f} | Sera {v['sera']:.1f}x | Yıldız Akısı {v['isik']:.1f}x"
        )
        mevsim_s = "Aşırı" if v["egim"] >= 45 else ("Belirgin" if v["egim"] >= 15 else "Hafif")
        self.yorunge_ozet.text = (
            f"Manyetik Kalkan: {v['manyetik']} ({v['manyetik_g']:.1f} G)\n"
            f"Mevsim: {mevsim_s} | Yörünge e={v['eksantriklik']:.2f}"
        )
        self.jeoloji_ozet.text = (
            f"Hipsometri: %{v['ova_orani']:.0f} geniş düz ova + lokal sıradağ\n"
            f"Tektonik: {v['tektonik']} | Albedo: %{v['albedo']:.0f}"
        )

        # Sağ önizleme kartı
        self.oniz_sinif.text = f"Sınıf: {v['sinif_ad']} ({v['kimya']})"
        self.oniz_renk_kare.color = hx(v["renk"])
        self.oniz_esi.text = f"ESI (Dünya Benzerliği): %{bio['esi']}  |  Katalog: 120 Tür"
        self.oniz_fizik.text = (
            f"Kütle: {fiz['kutle']} Dünya | g: {fiz['cekimi']:.2f} m/s² | Kaçış: {fiz['kacis_kms']} km/s\n"
            f"Su: %{v['su_orani']:.0f} | Ova: %{v['ova_orani']:.0f} | Eğim: {v['egim']:.0f}° | {v['donus_tip']}"
        )
        skor = bio["skor"]
        self.oniz_skor_yazi.text = f"YAŞANABİLİRLİK: %{skor}"
        self.oniz_skor_yazi.color = hx(bio["renk"], 1, 1.15)
        self.oniz_bar.scale_x = max(0.006, 0.366 * (skor / 100.0))
        self.oniz_bar.color = hx(bio["renk"], 1, 1.05)
        self.oniz_seviye.text = metni_sar(f"{bio['seviye']}\nBiyokimya: {bio['biyokimya']}", 36)

        turler = bio.get("turler") or []
        if turler:
            satirlar = [f"Evrimleşen Fauna ({len(turler)} tür / 120 katalog):"]
            for t in turler[:4]:
                b_kisa = t["bauplan_ad"].split("(")[0].strip()
                satirlar.append(f"- #{t['id']:03d} {t['ad']} [{b_kisa}]")
            self.oniz_canli.text = "\n".join(satirlar)
        else:
            self.oniz_canli.text = metni_sar(f"Canlı Profili:\n{bio['canli_turu']}", 37)

    # Açıklama: Hakkında ekranını oluşturur
    def hakkinda_kur(self):
        import hakkinda
        h = self.hak = Entity(parent=camera.ui, enabled=False, z=-2)
        panel_cerceve(h, .64, .76, baslik="HAKKINDA", vurgu=TEMA_ALTIN, kapat=self.hakkinda_kapat, z=-1)
        y = .29

        # Açıklama: Hakkında/bilgi kutusuna bir metin satırı ekler
        def satir(t, olcek=1.0, renk=YAZI, bosluk=.04):
            nonlocal y
            Yazi(parent=h, text=t, position=(-.29, y, -1.1), scale=olcek, color=renk)
            y -= bosluk
        satir(hakkinda.PROJE_ADI, 1.05, YAZI, .055)
        satir(hakkinda.OKUL, 0.95, YAZI, .038)
        satir(hakkinda.BIRIM, 0.92, SOLUK, .038)
        if getattr(hakkinda, "BOLUM", ""):
            satir(hakkinda.BOLUM, 0.92, SOLUK, .055)
        else:
            y -= .02
        Entity(parent=h, model="quad", color=TEMA_KENAR, scale=(.56, .002), position=(0, .05, -1.06))
        ALTIN_RGB, SARI_RGB, BEYAZ_RGB = (1, .83, .42), (1, .95, .6), (.93, .92, 1)
        satirlar = ([("PROJE LİDERİ", 1.0, ALTIN_RGB), (hakkinda.PROJE_LIDERI, 1.6, SARI_RGB),
                     (None, 0, None), ("EKİP", 1.0, ALTIN_RGB)]
                    + [(ad, 1.4, BEYAZ_RGB) for ad in hakkinda.EKIP])
        self.kayan = []
        for metin, olcek, rgb in satirlar:
            t = None if metin is None else Yazi(parent=h, text=metin, origin=(0, 0), position=(0, 0, -1.1),
                                                scale=olcek, color=Color(*rgb, 0))
            self.kayan.append((t, olcek, rgb))
        self.kay_t = 0.0
        Dugme(parent=h, text="Kapat", position=(0, -.335, -1.1), scale=(.14, .04),
              color=TEMA_KART, on_click=self.hakkinda_kapat)

    # Açıklama: Gezegen oluşturma formunu açar
    def form_ac(self):
        self.uydu_menusu_kapat()
        self.ayarlar_kapat()
        self.hakkinda_kapat()
        self.sag_panel_grup.enabled = False
        self.alt_cubuk_grup.enabled = False
        self.form.enabled = True
        Kaydirici.gorunur = True
        self._son_oniz_imza = None
        self.form_onizle()
        self._lab_bos_durum_guncelle()

    # Açıklama: Formu kapatır
    def form_kapat(self):
        self.form.enabled = False
        Kaydirici.gorunur = False
        Kaydirici.aktif = None
        if not self.yuzey_modu and not self.gecis_aktif:
            self.sag_panel_grup.enabled = self.panel_acik
            self.alt_cubuk_grup.enabled = True
        self._lab_bos_durum_guncelle()

    # Açıklama: Ayarlar panelini açar
    def ayarlar_ac(self):
        self.uydu_menusu_kapat()
        self.form_kapat()
        self.hakkinda_kapat()
        self.ayar_menu.enabled = True
        self.sag_panel_grup.enabled = False      # yazıları ayar penceresinin üstüne taşmasın
        Kaydirici.gorunur = True
        self.sl_genel_yazi.ata(self.ayar["genel_yazi"])
        self.sl_menu_yazi.ata(self.ust_menu_yazi_olcegi)
        self.sl_kamera.ata(self.kamera_hassasiyet)
        etiket = "Kenarlıksız Tam Ekran" if self.tam_ekran_mod else "Pencere Modu"
        self.btn_ekran_mod.text = f"Ekran Modu: {etiket} (F11)"

    # Açıklama: Ayarlar panelini kapatır
    def ayarlar_kapat(self):
        if not self.ayar_menu.enabled:
            return
        genel_yazi_olcegi_uygula(self.ayar["genel_yazi"])
        self.ayar_menu.enabled = False
        Kaydirici.gorunur = False
        Kaydirici.aktif = None
        if not self.yuzey_modu and not self.gecis_aktif and not self.form.enabled:
            self.sag_panel_grup.enabled = self.panel_acik

    # Açıklama: Seçilen ayarları hemen uygular
    def ayarlar_uygula(self):
        self.ayar["genel_yazi"] = round(float(self.sl_genel_yazi.deger), 2)
        self.ust_menu_yazi_olcegi = round(float(self.sl_menu_yazi.deger), 2)
        self.kamera_hassasiyet = round(float(self.sl_kamera.deger), 2)
        self.ayar["ust_menu_yazi"] = self.ust_menu_yazi_olcegi
        self.ayar["kamera_hassasiyet"] = self.kamera_hassasiyet
        self.ayar["tam_ekran"] = self.tam_ekran_mod
        genel_yazi_olcegi_uygula(self.ayar["genel_yazi"])
        ayarlari_kaydet(self.ayar)
        self.butonlari_yenile()
        self.ayar_menu.enabled = False
        Kaydirici.gorunur = False
        Kaydirici.aktif = None
        if not self.yuzey_modu and not self.gecis_aktif and not self.form.enabled:
            self.sag_panel_grup.enabled = self.panel_acik

    # Açıklama: Hakkında ekranını açar
    def hakkinda_ac(self):
        self.uydu_menusu_kapat()
        self.form_kapat()
        self.ayarlar_kapat()
        self.kay_t = 0.0
        self.hak.enabled = True

    # Açıklama: Hakkında ekranını kapatır
    def hakkinda_kapat(self):
        self.hak.enabled = False

    # Açıklama: Hakkında ekranındaki metni kaydırır
    def kayan_yazi(self, dt):
        self.kay_t += dt * .55
        toplam = len(self.kayan) + 3
        U, a = 7.0, 2.6
        y_ust, y_alt = .04, -.29
        norm = 1 - 1 / (1 + a)
        for i, (t, olcek, rgb) in enumerate(self.kayan):
            if t is None:
                continue
            u = (self.kay_t - i) % toplam
            if u > U:
                t.enabled = False
                continue
            t.enabled = True
            s = 1 / (1 + a * u / U)
            t.position = (0, y_alt + (y_ust - y_alt) * (1 - s) / norm, -1.1)
            t.scale = olcek * s * YAZI_OLCEK
            alfa = min(1, u / .7) * min(1, (U - u) / 2.5)
            t.color = Color(rgb[0], rgb[1], rgb[2], max(0, alfa))

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Hüseyin Solak | KATMAN: Frontend (Üst Gezegen Barı & Açılır Uydu Sekmesi)]
    # KOD BLOĞU : butonlari_yenile(), uydu_menusu_ac_kapa(), uydu_menusu_yenile()
    # NASIL ÇALIŞIR?:
    #   - Üst barda Güneş Sistemi ve tüm gezegen düğmelerini ekran genişliğine sığacak
    #     biçimde dizer; hemen sağında toplam uydu sayısını gösteren "Uydular (29)"
    #     açılır sekmesini oluşturur.
    #   - Sekmeye tıklandığında uydusu olan gezegenleri yan yana sütunlar halinde açar
    #     ve her gezegenin doğal uydularını kendi sütunu altında yukarıdan aşağıya sıralar;
    #     herhangi bir uyduya tıklandığında kamera doğrudan o uyduya odaklanır.
    # -------------------------------------------------------------------------
    def butonlari_yenile(self):
        for b in self.btn:
            destroy(b)
        self.btn = []
        if getattr(self, "ust_sol_bg", None):
            destroy(self.ust_sol_bg)
            self.ust_sol_bg = None

        ana_baslik = "Boş Laboratuvar" if self.lab_modu else "Güneş Sistemi"
        ad = [(ana_baslik, None, "#5fd07a" if self.lab_modu else "#ffd36b")] + [(g.v["ad"], g, g.v["renk"]) for g in self.gezegenler]
        n = len(ad) - 1
        ar = max(1.2, float(window.aspect_ratio))
        sol_x = -ar / 2.0 + 0.022
        sag_sinir = getattr(self, "ust_sag_sinir", ar / 2.0 - 0.54)
        bas_w, uydu_w, bosluk = .124, .142, .006
        kullanilabilir = max(0.42, sag_sinir - sol_x)
        w = min(.086, (kullanilabilir - bas_w - uydu_w - bosluk * (n + 2) - .006) / max(1, n))
        x = sol_x
        yazi_olcek = max(0.66, min(1.25, self.ust_menu_yazi_olcegi * (0.84 if w >= 0.070 else 0.72)))
        gorunur_hud = not (self.yuzey_modu or self.gecis_aktif)

        aktif_ana = self.aktif_ana_gezegen()
        for i, (t, g, renk) in enumerate(ad):
            gw = bas_w if i == 0 else w
            secili = (g is self.secili) or (g is not None and g is aktif_ana)
            renk_btn = Color(.13, .19, .30, .96) if secili else Color(.055, .075, .13, .88)
            b = Dugme(
                parent=camera.ui,
                text=t,
                position=(x + gw / 2.0, .452),
                scale=(gw, .036),
                text_size=yazi_olcek,
                color=renk_btn,
                text_color=hx(renk, 1, 1.25) if secili else YAZI,
                on_click=lambda g=g: self.sec(g, True),
            )
            if secili:
                # Seçili gezegen/sekme altında modern aktif vurgu çizgisi
                cizgi = Entity(parent=b, model="quad", color=hx(renk, 1, 1.2), scale=(0.86, 0.08),
                               position=(0, -0.46, -0.05))
                b._vurgu = cizgi
            b.enabled = gorunur_hud
            self.btn.append(b)
            x += gw + bosluk

        # ---- AŞAĞI AÇILAN UYDULAR SEKMESİ ----
        ayirici = Entity(parent=camera.ui, model="quad", color=TEMA_KENAR, scale=(.0018, .024),
                         position=(x + .001, .452, -.05), enabled=gorunur_hud)
        self.btn.append(ayirici)
        x += .006

        toplam_uydu = sum(len(getattr(g, "uydular", ())) for g in self.gezegenler)
        uydu_secili_mi = bool(self.secili is not None and getattr(self.secili, "uydu_mu", False))
        acik_mi = bool(getattr(self, "uydu_menu_acik", False))
        aktif_sekme = uydu_secili_mi or acik_mi
        if uydu_secili_mi:
            uydu_etiket = f"Uydu: {self.secili.v['ad'][:9]}   "
            uydu_renk = hx(self.secili.v["renk"], 1, 1.25)
        else:
            uydu_etiket = f"Uydular ({toplam_uydu})   "
            uydu_renk = TEMA_VURGU if acik_mi else TEMA_ALTIN

        self.uydu_sekme_x = x + uydu_w / 2.0
        ub = Dugme(
            parent=camera.ui,
            text=uydu_etiket,
            position=(self.uydu_sekme_x, .452),
            scale=(uydu_w, .036),
            text_size=max(0.66, min(1.15, yazi_olcek * 0.96)),
            color=Color(.14, .24, .38, .97) if aktif_sekme else Color(.075, .105, .185, .92),
            text_color=uydu_renk,
            on_click=self.uydu_menusu_ac_kapa,
        )
        ok_v = ([Vec3(-1, -.55, 0), Vec3(1, -.55, 0), Vec3(0, .65, 0)] if acik_mi
                else [Vec3(-1, .55, 0), Vec3(1, .55, 0), Vec3(0, -.65, 0)])
        Entity(parent=ub, model=Mesh(vertices=ok_v, triangles=[(0, 1, 2)]),
               color=uydu_renk, scale=(.038, .15, 1), position=(.39, 0, -.06),
               double_sided=True, unlit=True)
        if aktif_sekme:
            Entity(parent=ub, model="quad", color=uydu_renk, scale=(0.88, 0.08),
                   position=(0, -0.46, -0.05))
        ub.enabled = gorunur_hud
        self.btn.append(ub)
        x += uydu_w + bosluk

        # Yüzen üst-sol kapsül arka planı
        toplam_w = max(0.2, (x - bosluk) - sol_x) + 0.018
        self.ust_sol_kapsul.position = (sol_x + (toplam_w - 0.018) / 2.0, .452, 0)
        self.ust_sol_bg = yuzen_kart(self.ust_sol_kapsul, toplam_w, .054, vurgu=None, z=0.95)
        self.ust_sol_kapsul.enabled = gorunur_hud

        if getattr(self, "uydu_menu_acik", False):
            self.uydu_menusu_yenile()

    def uydu_menusu_ac_kapa(self):
        """Üst bardaki 'Uydular' açılır sekmesini açar veya kapatır."""
        if self.yuzey_modu or self.gecis_aktif:
            return
        self.sag_tik_menu.enabled = False
        self.uydu_menu_acik = not self.uydu_menu_acik
        if not self.uydu_menu_acik:
            self.uydu_menu.enabled = False
        self.butonlari_yenile()

    # Açıklama: Uydu menüsünü kapatır
    def uydu_menusu_kapat(self):
        if getattr(self, "uydu_menu_acik", False):
            self.uydu_menu_acik = False
            self.uydu_menu.enabled = False
            self.butonlari_yenile()

    def uydu_menusu_yenile(self):
        """Hangi gezegende hangi uydular varsa gezegen sütunları altında aşağı doğru sıralar."""
        for e in getattr(self, "uydu_menu_ogeler", ()):
            destroy(e)
        self.uydu_menu_ogeler = []

        if not self.uydu_menu_acik or self.yuzey_modu or self.gecis_aktif:
            self.uydu_menu.enabled = False
            return

        uydulu = [g for g in self.gezegenler if getattr(g, "uydular", [])]
        uydusuz = [g.v["ad"] for g in self.gezegenler if not getattr(g, "uydular", [])]
        ar = max(1.2, float(window.aspect_ratio))
        sol_sinir = -ar / 2.0 + 0.022
        sag_panel_sol = (ar / 2.0 - self.panel_w - 0.028) if self.sag_panel_grup.enabled else (ar / 2.0 - 0.024)
        maks_menu_w = max(0.54, sag_panel_sol - sol_sinir)
        ust_y = 0.416

        if not uydulu:
            menu_w, menu_h = min(0.56, maks_menu_w), 0.135
            cx = max(sol_sinir + menu_w / 2.0, min(sag_panel_sol - menu_w / 2.0, self.uydu_sekme_x))
            cy = ust_y - menu_h / 2.0
            self.uydu_menu.position = (cx, cy, -1.6)
            self.uydu_menu_ogeler.append(yuzen_kart(self.uydu_menu, menu_w, menu_h, vurgu=TEMA_VURGU, z=0.4, collider="box"))
            self.uydu_menu_ogeler.append(Yazi(
                parent=self.uydu_menu, text="GEZEGEN UYDULARI DİZİNİ",
                position=(-menu_w / 2 + .022, menu_h / 2 - .022), scale=.76, color=TEMA_VURGU,
            ))
            mesaj = ("Bu sistemde henüz doğal uydusu olan bir gezegen bulunmuyor.\n"
                     "'+ Yeni Gezegen' penceresinden uydulu gezegenler oluşturabilirsiniz.")
            self.uydu_menu_ogeler.append(Yazi(
                parent=self.uydu_menu, text=mesaj,
                position=(-menu_w / 2 + .022, menu_h / 2 - .058), scale=.66, color=SOLUK,
            ))
            self.uydu_menu_sinir = (cx - menu_w / 2, cx + menu_w / 2, cy - menu_h / 2, cy + menu_h / 2)
            self.uydu_menu.enabled = True
            return

        maks_sutun = min(len(uydulu), 7)
        bloklar = [uydulu[i:i + maks_sutun] for i in range(0, len(uydulu), maks_sutun)]
        pad_x, col_gap = 0.018, 0.010
        col_w = min(0.148, (maks_menu_w - 2 * pad_x - col_gap * (maks_sutun - 1)) / max(1, maks_sutun))
        menu_w = 2 * pad_x + maks_sutun * col_w + (maks_sutun - 1) * col_gap

        cok_blok = len(bloklar) > 1
        gh = 0.028 if cok_blok else 0.031
        uh = 0.022 if cok_blok else 0.025
        u_adim = 0.026 if cok_blok else 0.029
        baslik_h = 0.046
        alt_not_h = 0.034 if uydusuz else 0.014

        blok_yukseklikleri = [gh + 0.008 + max(len(g.uydular) for g in bl) * u_adim for bl in bloklar]
        icerik_h = sum(blok_yukseklikleri) + (len(bloklar) - 1) * 0.016
        menu_h = baslik_h + icerik_h + alt_not_h

        cx = sol_sinir + menu_w / 2.0
        cy = ust_y - menu_h / 2.0
        self.uydu_menu.position = (cx, cy, -1.6)
        self.uydu_menu_ogeler.append(yuzen_kart(self.uydu_menu, menu_w, menu_h, vurgu=TEMA_VURGU, z=0.5, collider="box"))

        toplam_uydu = sum(len(g.uydular) for g in uydulu)
        sol_ic = -menu_w / 2.0 + pad_x
        ust_ic = menu_h / 2.0

        self.uydu_menu_ogeler.append(Yazi(
            parent=self.uydu_menu,
            text=f"GEZEGENLERİN DOĞAL UYDULARI  ({len(uydulu)} Gezegen | {toplam_uydu} Uydu)",
            position=(sol_ic, ust_ic - .016), scale=.74, color=TEMA_VURGU,
        ))
        self.uydu_menu_ogeler.append(Yazi(
            parent=self.uydu_menu,
            text="Odaklanmak istediğiniz uyduyu seçin",
            origin=(.5, 0), position=(menu_w / 2.0 - .095, ust_ic - .024), scale=.63, color=SOLUK,
        ))
        self.uydu_menu_ogeler.append(Dugme(
            parent=self.uydu_menu, text="Kapat",
            position=(menu_w / 2.0 - .044, ust_ic - .024), scale=(.064, .024),
            text_size=.64, color=Color(.42, .16, .20, .92), on_click=self.uydu_menusu_kapat,
        ))
        self.uydu_menu_ogeler.append(Entity(
            parent=self.uydu_menu, model="quad", color=TEMA_KENAR,
            scale=(menu_w - 2 * pad_x, .0015), position=(0, ust_ic - .042, .1),
        ))

        aktif_ana = self.aktif_ana_gezegen()
        y_blok_ust = ust_ic - baslik_h - 0.004

        for bl, bl_h in zip(bloklar, blok_yukseklikleri):
            for c_i, g in enumerate(bl):
                u_list = g.uydular
                col_cx = sol_ic + col_w / 2.0 + c_i * (col_w + col_gap)
                ana_secili = (aktif_ana is g)
                sutun_h = gh + 0.008 + len(u_list) * u_adim + 0.006

                # Sütun arka plan kutusu
                self.uydu_menu_ogeler.append(Entity(
                    parent=self.uydu_menu, model="quad",
                    color=Color(.082, .125, .210, .82) if ana_secili else Color(.044, .060, .108, .72),
                    scale=(col_w + .004, sutun_h),
                    position=(col_cx, y_blok_ust - sutun_h / 2.0 + .004, .32),
                ))

                # Gezegen sütun başlığı (tıklanırsa ana gezegene odaklanır)
                g_renk = hx(g.v["renk"], 1, 1.25)
                gb = Dugme(
                    parent=self.uydu_menu,
                    text=f"{g.v['ad']} ({len(u_list)})",
                    position=(col_cx, y_blok_ust - gh / 2.0),
                    scale=(col_w, gh),
                    text_size=.70 if len(g.v["ad"]) <= 9 else .62,
                    color=Color(.15, .23, .36, .96) if ana_secili else Color(.095, .130, .215, .95),
                    text_color=g_renk,
                    on_click=lambda g=g: self.sec(g, True),
                )
                Entity(parent=gb, model="quad", color=g_renk, scale=(0.94, 0.09),
                       position=(0, -0.46, -0.05))
                self.uydu_menu_ogeler.append(gb)

                # Gezegenin uyduları: yukarıdan aşağıya doğru alt alta sıralanır
                y_u = y_blok_ust - gh - 0.008 - uh / 2.0
                for u in u_list:
                    sec_u = (self.secili is u)
                    u_renk = hx(u.v["renk"], 1, 1.22)
                    ub_u = Dugme(
                        parent=self.uydu_menu,
                        text=f"  {u.v['ad']}",
                        position=(col_cx, y_u),
                        scale=(col_w, uh),
                        text_size=.66 if len(u.v["ad"]) <= 10 else .58,
                        color=Color(.19, .35, .54, .97) if sec_u else Color(.068, .094, .160, .92),
                        text_color=u_renk if sec_u else YAZI,
                        on_click=lambda u=u: self.sec(u, True),
                    )
                    # Sol iç kenarda uydunun kendi renginde dairesel ikon
                    nokta_r = 0.0075
                    Entity(
                        parent=ub_u, model="circle", color=u_renk,
                        scale=(nokta_r / col_w, nokta_r / uh),
                        position=(-0.39, 0, -0.06), unlit=True,
                    )
                    self.uydu_menu_ogeler.append(ub_u)
                    y_u -= u_adim

            y_blok_ust -= bl_h + 0.016

        if uydusuz:
            self.uydu_menu_ogeler.append(Entity(
                parent=self.uydu_menu, model="quad", color=TEMA_KENAR,
                scale=(menu_w - 2 * pad_x, .0014), position=(0, -menu_h / 2.0 + .030, .1),
            ))
            yok_metin = "Doğal uydusu olmayan gezegenler: " + ", ".join(uydusuz[:8])
            self.uydu_menu_ogeler.append(Yazi(
                parent=self.uydu_menu, text=yok_metin,
                position=(sol_ic, -menu_h / 2.0 + .021), scale=.63, color=SOLUK,
            ))

        self.uydu_menu_sinir = (cx - menu_w / 2 - .02, cx + menu_w / 2 + .02,
                                cy - menu_h / 2 - .02, cy + menu_h / 2 + .02)
        self.uydu_menu.enabled = True

    # Açıklama: Yüzeyde gezilen bölgeyi değiştirir
    def bolge_degistir(self):
        if not self.mevcut_bolgeler:
            return
        idx = self.mevcut_bolgeler.index(self.secili_bolge) if self.secili_bolge in self.mevcut_bolgeler else 0
        self.secili_bolge = self.mevcut_bolgeler[(idx + 1) % len(self.mevcut_bolgeler)]
        self.btn_bolge.text = f"Bölge: {self.secili_bolge}"
        if self.secili_bolge == "Otomatik":
            self.st_konum.text = f"Tıklanan nokta: {self.algilanan_bolge or 'Otomatik'}"
        elif self.secili_bolge == "Tümü":
            self.st_konum.text = "Tüm biyomlar tek haritada (özgür keşif)"
        else:
            self.st_konum.text = f"Seçilen bölge: {self.secili_bolge}"

    # Açıklama: Gündüz, gün batımı ve gece arasında geçer
    def zaman_dilimi_degistir(self):
        secenekler = ["Gündüz", "Gün Batımı", "Gece"]
        idx = secenekler.index(self.secili_zaman) if self.secili_zaman in secenekler else 0
        self.secili_zaman = secenekler[(idx + 1) % len(secenekler)]
        self.btn_zaman_dilimi.text = f"Işık: {self.secili_zaman}"

    # Açıklama: 1. ve 3. şahıs kamera arasında geçer
    def kamera_modu_degistir(self):
        self.birinci_sahis = not self.birinci_sahis
        if self.astronot:
            self.astronot.visible = not self.birinci_sahis
        if hasattr(self, "btn_kamera_mod"):
            mod_ad = "1. Şahıs (V)" if self.birinci_sahis else "3. Şahıs (V)"
            self.btn_kamera_mod.text = f"Kamera: {mod_ad}"
        if self.birinci_sahis:
            self.yuzey_pitch = max(-35.0, min(45.0, self.yuzey_pitch - 6.0))
        else:
            self.yuzey_pitch = max(6.0, min(68.0, max(10.0, self.yuzey_pitch)))
        self.yuzey_kamera(0.0, ani=True)

    # Açıklama: Yüzeyde süreli bilgi mesajı gösterir
    def yuzey_bildirim_goster(self, metin, sure=4.5, renk=TEMA_ALTIN):
        self.yuzey_uyari_yazi.text = metin
        self.yuzey_uyari_yazi.color = renk
        self.yuzey_uyari_kart.enabled = True
        self.bildirim_t = sure

    # Açıklama: Keşif platformunun uçuşunu açar/kapatır
    def platform_ucus_degistir(self):
        if not self.yuzey_modu or not self.yuzey_motor or not self.yuzey_motor.platform_kok:
            return
        self.ucus_modu = not self.ucus_modu
        if self.ucus_modu:
            self.astronot_vy = 0.0
            self.yerde_mi = True
            self.kp_btn_uc.text = "Kontrolü Bırak (E)"
            self.kp_baslik.text = "UÇUŞ MODU AKTİF (UZAY GEMİSİ)"
            self.kp_metin.text = "WASD: Uç | Space: Yüksel | Shift/Ctrl: Alçal | Q: Yüzeye İn"
            self.yuzey_bildirim_goster("Platform uçuş kontrolü aktif! Gezegeni boydan boya gezebilirsiniz.", 3.5, TEMA_VURGU)
            if not self.birinci_sahis:
                self.yuzey_dist_h = max(self.yuzey_dist_h, 16.0 if self.yuzey_motor.platform_modu else 11.5)
        else:
            self.kp_btn_uc.text = "Uçuşu Başlat (E)"
            self.kp_baslik.text = "PLATFORM KONTROL PANELİ"
            self.kp_metin.text = "[E] Platformu Uçur (Uzay Gemisi Modu) | [Q] Yüzeye İn"
            if not self.birinci_sahis:
                self.yuzey_dist_h = 8.5

    # Açıklama: Platformu zemine indirir
    def platform_yuzeye_in(self):
        if not self.yuzey_modu or not self.yuzey_motor:
            return
        ok, mesaj = self.yuzey_motor.yuzeye_in_dene()
        if ok:
            self.ucus_modu = False
            self.kp_btn_uc.text = "Uçuşu Başlat (E)"
            self.kp_baslik.text = "PLATFORM KONTROL PANELİ"
            self.kp_metin.text = "[E] Platformu Uçur | Platformdan inip yürüyebilirsiniz"
            if self.astronot:
                pk = self.yuzey_motor.platform_kok.position
                self.astronot.position = pk + Vec3(0, 0.16, 0)
            self.yuzey_bildirim_goster(mesaj, 4.0, TEMA_YESIL)
        else:
            self.yuzey_bildirim_goster(f"UYARI: {mesaj}", 5.0, TEMA_ALTIN)

    # Açıklama: Simülasyonu başlatır veya duraklatır
    def oynat_durdur(self):
        self.calisiyor = not self.calisiyor
        self.btn_oynat.text = "Duraklat" if self.calisiyor else "Başlat"

    # Açıklama: Simülasyon hızını artırır veya azaltır
    def hiz_degis(self, d):
        self.hiz = max(0, min(len(HIZLAR) - 1, self.hiz + d))
        self.hiz_yazi.text = f"{HIZLAR[self.hiz]}x"

    # Açıklama: Bir gezegen veya uyduyu seçip panele aktarır
    def sec(self, g, uzaklik_sifirla=False):
        if getattr(self, "uydu_menu_acik", False):
            self.uydu_menu_acik = False
            self.uydu_menu.enabled = False
        degisti = g is not self.secili
        self.secili = g
        if g is None:
            self.serbest_merkez = Vec3(0, 0, 0)          # "Güneş Sistemi" = merkeze bak
            self.dist_h = self.dmax * 1.7
        elif degisti or uzaklik_sifirla:
            if getattr(g, "uydu_mu", False):
                self.dist_h = max(g.r * 5.8, 0.42)
            else:
                self.dist_h = max(g.r * 5, 2.5)          # aynı gezegene tekrar tıklayınca zoom bozulmaz
        if degisti or g is None or self.pan_ofset.length() > 1e-4:
            self.odak_gecisi_baslat()
        self.uydu_yorungelerini_guncelle()
        self.butonlari_yenile()
        self.panel_yenile()
        if g is not None:
            self.canli()

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Burçin Karakuş | KATMAN: Controller (Yüzey Keşfi, Uçan Platform & Etkileşim)]
    # KOD BLOĞU : bayrak_dik(), numune_topla(), yuzey_modunu_baslat(), yuzey_modunu_aktiflestir()
    # NASIL ÇALIŞIR?:
    #   - yuzey_modunu_baslat(): Uzay kamerasını tıklanan gezegene doğru kübik yavaşlamayla
    #     yaklaştırır ve atmosfer renginde yumuşak geçiş perdesi açar.
    #   - yuzey_modunu_aktiflestir(): yuzey_motoru.GercekciYuzey'i kurar, sırt çantasında
    #     "BOĞAZLIYAN M.Y.O." yazan eklemli astronotu yerleştirir ve yüzey HUD panelini açar.
    #   - platform_ucus_degistir() ve platform_yuzeye_in(): Astronot kontrol konsoluna
    #     yaklaşıp [E]'ye bastığında platformu uzay gemisi gibi uçurur; gaz devlerinde
    #     katı yüzey olmadığı uyarısını gösterir.
    # -------------------------------------------------------------------------
    # ================= YÜZEY, TÜRK BAYRAĞI DİKME VE NUMUNE TOPLAMA =================
    def yuzey_hud_guncelle(self):
        self.yh_envanter.text = (
            f"Dikilen Türk Bayrağı: {self.bayrak_sayisi}\n"
            f"Toplanan Numuneler: Kaya ({self.envanter['Kaya']}) | "
            f"Buz ({self.envanter['Buz']}) | Lav ({self.envanter['Lav']})"
        )

    # Açıklama: Yüzeye Türk bayrağı diker
    def bayrak_dik(self):
        if not self.yuzey_modu or not self.astronot:
            return
        aci = math.radians(self.astronot.rotation_y)
        ileri = Vec3(math.sin(aci), 0, math.cos(aci))
        konum = self.astronot.position + ileri * 1.6
        konum.y = self.yuzey_motor.yurume_yuksekligi(konum.x, konum.z) if self.yuzey_motor else 0.0

        kok = Entity(parent=self.yuzey_kok, position=konum, rotation_y=self.astronot.rotation_y)
        Entity(parent=kok, model="sphere", color=Color(0.55, 0.58, 0.62, 1),
               scale=(0.55, 0.2, 0.55), position=(0, 0.08, 0), unlit=True)
        Entity(parent=kok, model="cube", color=Color(0.88, 0.9, 0.94, 1),
               scale=(0.07, 3.4, 0.07), position=(0, 1.7, 0), unlit=True)
        Entity(parent=kok, model="sphere", color=Color(1.0, 0.84, 0.2, 1),
               scale=(0.18, 0.18, 0.18), position=(0, 3.45, 0), unlit=True)
        kumas = Entity(
            parent=kok,
            model="quad",
            texture=self.bayrak_dokusu,
            scale=(1.65, 1.1),
            position=(0.85, 2.8, 0),
            double_sided=True,
            unlit=True
        )
        self.dikilen_bayraklar.append((kumas, random.uniform(0, 6.28)))
        self.bayrak_sayisi += 1
        self.etkilesim_sesi_cal(1.8)
        self.yuzey_hud_guncelle()
        self.yh_ipucu.text = "Türk Bayrağı yüzeye dikildi!"

    # Açıklama: Oyuncuya en yakın numuneyi bulur
    def en_yakin_numune(self):
        if not self.astronot:
            return None, 999.0
        en_yakin = None
        en_kisa = 999.0
        apos = self.astronot.position
        for item in self.numune_nesneleri:
            if item["toplanmis"]:
                continue
            d = (item["pos"] - apos).length()
            if d < en_kisa:
                en_kisa = d
                en_yakin = item
        return en_yakin, en_kisa

    # Açıklama: Yakındaki numuneyi toplar
    def numune_topla(self):
        if not self.yuzey_modu or not self.astronot:
            return
        hedef, mesafe = self.en_yakin_numune()
        if hedef is not None and mesafe <= 5.0:
            hedef["toplanmis"] = True
            for e in hedef["parcalar"]:
                if e in self.ates_listesi:
                    self.ates_listesi.remove(e)
                destroy(e)
            tur = hedef["tur"]
            self.envanter[tur] = self.envanter.get(tur, 0) + 1
            self.etkilesim_sesi_cal(2.6)
            self.yuzey_hud_guncelle()
            self.yh_ipucu.text = f"+1 {tur} numunesi envantere eklendi!"
        else:
            self.yh_ipucu.text = "Yakında toplanabilir numune yok! Bir kaya, buz veya lava yaklaşın."

    def secili_yuzeye_in(self, g):
        """Bilgi panelindeki kısayol düğmesinden doğrudan seçili gezegen/uydu yüzeyine iner."""
        if g is None:
            return
        self.sag_tik_gezegen = g
        self.mevcut_bolgeler = gezegen_bolgeleri(g.v)
        self.secili_bolge = "Otomatik"
        self.algilanan_bolge = self.mevcut_bolgeler[2] if len(self.mevcut_bolgeler) > 2 else "Otomatik"
        self.algilanan_hit_rgb = None
        self.secili_zaman = "Gündüz"
        self.yuzey_modunu_baslat()

    # Açıklama: Yüzeye iniş geçişini başlatır
    def yuzey_modunu_baslat(self):
        self.uydu_menusu_kapat()
        self.sag_tik_menu.enabled = False
        self.yz.kapat()
        g = self.sag_tik_gezegen
        if not g:
            return

        self.sec(g)
        self.surukle_bitir()
        self.yuzey_surukle = False
        self.hedef_yuzey_gezegen = g
        self.gecis_bas_pos = Vec3(camera.position)
        self.gecis_aktif = True
        self.gecis_t = 0.0
        self.gecis_perde.enabled = True
        self.gecis_perde.color = Color(0, 0, 0, 0)
        self.uydu_yorungelerini_guncelle()
        self._lab_bos_durum_guncelle()

        for b in self.btn:
            b.enabled = False
        for e in (self.ust_sol_kapsul, self.ust_sag_kapsul, self.btn_panel, self.btn_ayar, self.btn_hak, self.btn_cikis, self.yz.ac_btn):
            e.enabled = False
        self.sag_panel_grup.enabled = False
        self.alt_cubuk_grup.enabled = False
        for e in self.dyn:
            e.enabled = False

    # Açıklama: 3B yüzey sahnesini kurup kontrolü oyuncuya verir
    def yuzey_modunu_aktiflestir(self):
        self.yuzey_modu = True
        self.birinci_sahis = False
        self.ucus_modu = False
        if sahne.UZAY_SKY is not None:
            sahne.UZAY_SKY.enabled = False
        self.bildirim_t = 0.0
        self.konsol_panel.enabled = False
        self.yuzey_uyari_kart.enabled = False
        for b in self.btn:
            b.enabled = False
        for e in (self.ust_sol_kapsul, self.ust_sag_kapsul, self.btn_panel, self.btn_ayar, self.btn_hak, self.btn_cikis, self.yz.ac_btn):
            e.enabled = False
        self.sag_panel_grup.enabled = False
        self.alt_cubuk_grup.enabled = False
        g = self.hedef_yuzey_gezegen
        v = g.v

        if self.yuzey_motor:
            self.yuzey_motor.temizle()
            self.yuzey_motor = None
        if self.yuzey_kok:
            destroy(self.yuzey_kok)
        self.yuzey_kok = Entity(position=self.yuzey_merkez)
        self.ates_listesi = []
        self.dikilen_bayraklar = []
        self.envanter = {"Kaya": 0, "Buz": 0, "Lav": 0}
        self.bayrak_sayisi = 0

        # Hibrit seçilen bölge ('Otomatik' / 'Tümü' / belirli bölge) + dış görünüm rengiyle 3B yüzey kur
        bolge = self.secili_bolge if self.secili_bolge in gezegen_bolgeleri(v) else "Otomatik"
        self.yuzey_motor = GercekciYuzey(
            self.yuzey_kok, v,
            bolge=bolge,
            zaman_dilimi=self.secili_zaman,
            algilanan_bolge=self.algilanan_bolge,
            hit_rgb=self.algilanan_hit_rgb,
        )
        self.numune_nesneleri = self.yuzey_motor.numuneler

        # Eklemli Astronot / Gezgin Modeli (Sırt Çantasında "BOĞAZLIYAN M.Y.O." Yazısı)
        bas_pos = self.yuzey_motor.baslangic_konumu()
        self.astronot = Entity(parent=self.yuzey_kok, position=bas_pos)
        giysi_r = Color(0.20, 0.34, 0.56, 1) if v["ad"] == "Dünya" else Color(0.92, 0.94, 0.98, 1)
        pant_r = Color(0.16, 0.20, 0.28, 1) if v["ad"] == "Dünya" else Color(0.84, 0.86, 0.90, 1)
        # Gövde
        Entity(parent=self.astronot, model="cube", color=giysi_r,
               scale=(0.75, 1.0, 0.45), position=(0, 1.25, 0), unlit=True)
        # Turuncu Göğüs Şeridi
        Entity(parent=self.astronot, model="cube", color=Color(1.0, 0.45, 0.1, 1),
               scale=(0.77, 0.22, 0.47), position=(0, 1.4, 0), unlit=True)
        # Sırt Çantası (Yaşam Destek Ünitesi)
        Entity(parent=self.astronot, model="cube", color=Color(0.68, 0.72, 0.78, 1),
               scale=(0.55, 0.75, 0.32), position=(0, 1.3, -0.32), unlit=True)
        Text(parent=self.astronot, text="BOĞAZLIYAN M.Y.O.", origin=(0, 0),
             position=(0, 1.38, -0.49), rotation=(0, 180, 0), scale=2.5, color=Color(1, 0.85, 0.2, 1))

        # Kask ve Vizör
        Entity(parent=self.astronot, model="sphere", color=Color(0.95, 0.96, 0.99, 1),
               scale=(0.66, 0.66, 0.66), position=(0, 2.05, 0), unlit=True)
        Entity(parent=self.astronot, model="sphere", color=Color(0.10, 0.65, 0.88, 1),
               scale=(0.50, 0.40, 0.44), position=(0, 2.05, 0.18), unlit=True)

        # Kollar ve Bacaklar
        self.sol_kol = Entity(parent=self.astronot, model="cube", color=giysi_r,
                              scale=(0.24, 0.8, 0.24), position=(-0.52, 1.2, 0), unlit=True)
        self.sag_kol = Entity(parent=self.astronot, model="cube", color=giysi_r,
                              scale=(0.24, 0.8, 0.24), position=(0.52, 1.2, 0), unlit=True)
        self.sol_bacak = Entity(parent=self.astronot, model="cube", color=pant_r,
                                scale=(0.28, 0.75, 0.28), position=(-0.22, 0.38, 0), unlit=True)
        self.sag_bacak = Entity(parent=self.astronot, model="cube", color=pant_r,
                                scale=(0.28, 0.75, 0.28), position=(0.22, 0.38, 0), unlit=True)

        self.astronot_vy = 0.0
        self.yerde_mi = True
        self.yuzey_yaw = 0.0
        self.yuzey_pitch = 7.0
        self.yuzey_dist = 8.5
        self.yuzey_dist_h = 8.5
        self.yuzey_kam_y = 0.0
        self.yuzey_hizala = False

        sicaklik = v.get("sicak", 15)
        cekimi = v.get("cekimi", YERCEKIMI_TABLOSU.get(v["ad"], 9.81))
        ruzgar = v.get("ruzgar", 10)
        basinc = v.get("basinc", 1.0)
        self.yh_baslik.text = f"YÜZEY KEŞFİ: {v['ad'].upper()}"
        bio_y = self.yuzey_motor.bio
        self.yh_bilgi.text = (
            f"Bölge: {self.yuzey_motor.bolge_etiket} ({self.yuzey_motor.zaman_dilimi})\n"
            f"Sıcaklık: {sicaklik} °C | Yerçekimi: {cekimi:.2f} m/s²\n"
            f"Rüzgar: {ruzgar} km/s | Basınç: {basinc} bar\n"
            f"Yaşam: %{bio_y['skor']} — {bio_y['seviye'][:28]}"
        )
        self.btn_kamera_mod.text = "Kamera: 3. Şahıs (V)"
        self.yuzey_hud_guncelle()
        self.yh_ipucu.text = "WASD: Yürü | Platform Konsolu: E (Uçur) / Q (Yüzeye İn) | V: 1./3. Şahıs | ESC: Yörünge"
        self.yuzey_hud.enabled = True
        self.yuzey_kamera_hazirla()
        if self.yuzey_motor.gaz_yuzeysiz:
            self.yuzey_bildirim_goster(
                f"{v['ad']} bir gaz devidir (katı yüzey yok). Öndeki konsola gidip [E] ile platformu uçurabilirsiniz!",
                5.5, TEMA_VURGU,
            )

    # Açıklama: Yüzeyden uzay görünümüne döner
    def yuzey_modundan_cik(self):
        self.yuzey_modu = False
        self.birinci_sahis = False
        self.ucus_modu = False
        self.bildirim_t = 0.0
        self.konsol_panel.enabled = False
        self.yuzey_uyari_kart.enabled = False
        self.gecis_aktif = False
        self.gecis_perde.enabled = False
        self.yuzey_hud.enabled = False
        if sahne.UZAY_SKY is not None:
            sahne.UZAY_SKY.enabled = True
        try:
            camera.clip_plane_far = 10000.0
        except Exception:
            pass
        if self.yuzey_motor:
            self.yuzey_motor.temizle()
            self.yuzey_motor = None
        if self.yuzey_kok:
            destroy(self.yuzey_kok)
            self.yuzey_kok = None
        self.ates_listesi.clear()
        self.numune_nesneleri = []
        self.dikilen_bayraklar.clear()

        self.sag_panel_grup.enabled = self.panel_acik
        self.alt_cubuk_grup.enabled = True
        for e in (self.ust_sol_kapsul, self.ust_sag_kapsul, self.btn_panel, self.btn_ayar, self.btn_hak, self.btn_cikis, self.yz.ac_btn):
            e.enabled = True
        for b in self.btn:
            b.enabled = True
        self.sec(self.hedef_yuzey_gezegen)
        self.pos_eski = Vec3(camera.position)
        self.pos_w = 0.0
        self.odak_w = 1.0
        self.pan_ofset = Vec3(0, 0, 0)
        if getattr(self.hedef_yuzey_gezegen, "uydu_mu", False):
            self.dist_h = max(self.hedef_yuzey_gezegen.r * 5.8, 0.42)
        else:
            self.dist_h = max(self.hedef_yuzey_gezegen.r * 5, 2.5)
        self.dist = self.dist_h
        self.w_yat = self.w_dik = 0.0
        self.yon_hedef = None
        self.surukle_bitir()
        self._lab_bos_durum_guncelle()

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Elif Özen | KATMAN: Controller (Göktaşı Çarpışmalı Gezegen Doğuşu)]
    # KOD BLOĞU : olustur() ve sil()
    # NASIL ÇALIŞIR?:
    #   - Formdaki 28 parametreyi ve astrobiyoloji analizini toplar; Kepler'in 3. Yasası
    #     (periyot = au^1.5 * 365.25) ile gezegeni dengeli bir yörüngeye yerleştirir.
    #   - Gezegeni başlangıçta 0.0001 ölçeğinde kurup çevresinde 45 adet kızgın göktaşı
    #     (proto-gezegen birikimi / accretion) oluşturur; göktaşları merkeze çarpıp
    #     birleştikçe gezegen gerçek yarıçapına büyür ve JSON dosyasına kaydedilir.
    # -------------------------------------------------------------------------
    def olustur(self):
        v, fiz, bio = self._form_veri_topla()
        # Otomatik dengeli yörünge yerleşimi (AU ayarına gerek yok; boş laboratuvarda yakından başlar)
        if self.lab_modu:
            au_yeni = round(0.75 + len(self.gezegenler) * 1.35 + (len(self.gezegenler) ** 1.35) * 0.45, 2)
        else:
            maks_au = max((float(g.v.get("au", 1.0)) for g in self.gezegenler), default=0.5)
            au_yeni = round(maks_au + 6.5, 2)
        v["au"] = au_yeni
        v["periyot"] = round(max(60.0, (au_yeni ** 1.5) * 365.25), 1)
        v["bilgi"] = (
            f"{v['ad']}, {v['yas']} milyar yıllık bir {v['tur_ad'].lower()} gezegendir (ESI %{bio['esi']}). "
            f"Yerçekimi {fiz['cekimi']:.2f} m/s², su %{v['su_orani']:.0f}, ova %{v['ova_orani']:.0f}. "
            f"Biyosfer: {bio['seviye']} (%{bio['skor']})."
        )

        g = self.ekle(v, True)
        g.govde.scale = 0.0001
        self.sec(g)
        self.form_kapat()
        self._lab_bos_durum_guncelle()

        self.goktaslari = []
        for _ in range(45):
            rastgele_konum = g.govde.world_position + Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)).normalized() * random.uniform(8, 20)
            boyut = random.uniform(0.1, 0.4)
            meteor = Entity(model='sphere', color=Color(.4, .3, .3, 1), scale=boyut, position=rastgele_konum)
            self.goktaslari.append(meteor)

        self.olusum_hedef = g
        self.hedef_final_scale = g.r * 2
        self.olusum_aktif = True

    # Açıklama: Seçili özel gezegeni siler
    def sil(self):
        g = self.secili
        if g is None or not g.ozel:
            return
        if g == self.dunya_ref:
            self.dunya_ref = None
        self.sec(None)
        for u in getattr(g, "uydular", ()):
            et = self.etiketler.pop(u, None)
            if et:
                destroy(et)
        destroy(self.etiketler.pop(g))
        g.sil()
        self.gezegenler.remove(g)
        self.kaydet()
        self.butonlari_yenile()
        self.form_kapat()
        self._lab_bos_durum_guncelle()

    # Açıklama: Farenin arayüz üzerinde olup olmadığını söyler
    def ui_ustunde(self):
        he = mouse.hovered_entity
        return he is not None and he.has_ancestor(camera.ui)

    # Açıklama: Klavye ve fare tuşlarını yorumlar
    def input(self, key):
    # Persormans için Eklenen Ufak bir Kod Parcası    
        if key in ("j", "control+j") and self.ctrl_basili():
            if not hasattr(self, "katman"):
                self.katman = Katman()
            self.katman.degistir()
            return
        if hasattr(self, "katman") and self.katman.enabled:
            if key == "escape":
                self.katman.kapat()
            return
        if key == "f11":
            self.ekran_modu_degistir()
            return
        # Burada da bitiyor
        # Atmosfere iniş animasyonu sırasında hiçbir kamera girdisi alma
        if self.gecis_aktif:
            if key == "escape":
                self.yuzey_modundan_cik()
            return

        if self.yuzey_modu:
            if key == "escape":
                if self.ucus_modu:
                    self.platform_ucus_degistir()
                else:
                    self.yuzey_modundan_cik()
            elif key == "v":
                self.kamera_modu_degistir()
            elif key == "f" and not self.ucus_modu:
                self.bayrak_dik()
            elif key == "q":
                if self.ucus_modu or (self.yuzey_motor and self.astronot and self.yuzey_motor.konsol_mesafe(self.astronot.position) <= 4.2):
                    self.platform_yuzeye_in()
            elif key == "e":
                if self.ucus_modu:
                    self.platform_ucus_degistir()
                elif self.yuzey_motor and self.astronot and self.yuzey_motor.konsol_mesafe(self.astronot.position) <= 4.2:
                    self.platform_ucus_degistir()
                else:
                    self.numune_topla()
            elif key == "scroll up" and not self.birinci_sahis:
                self.yuzey_dist_h = max(3.5, self.yuzey_dist_h * 0.9)
            elif key == "scroll down" and not self.birinci_sahis:
                self.yuzey_dist_h = min(32.0, self.yuzey_dist_h * 1.1)
            elif key == "c":
                self.yuzey_hizala = True
            elif key == "space" and not self.ucus_modu and self.yerde_mi:
                v = self.hedef_yuzey_gezegen.v
                cekim = max(0.85, float(v.get("cekimi", YERCEKIMI_TABLOSU.get(v["ad"], 9.81))))
                oran = max(0.25, cekim / 9.81)
                self.astronot_vy = 7.5 / math.sqrt(oran)
                self.yerde_mi = False
            elif key in ("left mouse down", "right mouse down"):
                # sürükleme sadece arayüz dışında başlarsa kamerayı döndürür
                self.yuzey_surukle = not self.ui_ustunde()
                self.fare_onceki = None
            return

        # ---------------- yörünge (uzay) görünümü ----------------
        if key in ("scroll up", "scroll down") and self.yz.fare_ustunde():
            self.yz.kaydir(-1 if key == "scroll up" else 1)       # yapay zekâ panelinde tekerlek = metni kaydır
            return
        if key == "scroll up":
            self.yakinlas(YAKINLASMA)
        elif key == "scroll down":
            self.yakinlas(1.0 / YAKINLASMA)

        elif key == "left mouse down":
            if not self.ui_ustunde():
                self.sag_tik_menu.enabled = False
                self.uydu_menusu_kapat()
                if self.ctrl_basili():
                    mod = "pan"                       # Ctrl + sol: kaydır (touchpad için)
                elif self.shift_basili() and self.secili:
                    mod = "gezegen"                   # Shift + sol: gezegeni elle çevir
                else:
                    mod = "orbit"                     # sol: kamerayı döndür
                self.surukle_sol = True
                self.surukle_baslat(mod, "left")

        elif key in ("right mouse down", "middle mouse down"):
            if not self.ui_ustunde():
                self.sag_tik_menu.enabled = False
                self.uydu_menusu_kapat()
                if key == "middle mouse down":
                    self.surukle_orta = True
                self.surukle_baslat("pan", "right" if key.startswith("right") else "middle")

        elif key == "left mouse up":
            self.surukle_sol = False
            if self.surukle_tus == "left":
                mod = self.surukle_mod
                tik = self.tiklama_mi()
                self.surukle_bitir()
                if mod == "orbit" and tik:
                    self.gezegen_tiklandi()

        elif key in ("right mouse up", "middle mouse up"):
            tus = "right" if key.startswith("right") else "middle"
            if tus == "middle":
                self.surukle_orta = False
            if self.surukle_tus == tus:
                tik = self.tiklama_mi()
                self.surukle_bitir()
                # sağ tık (sürüklemeden): gezegen menüsü
                if tus == "right" and tik and not self.ui_ustunde():
                    self.sag_tik_menusu()

        elif key in ("r", "home") and self.klavye_serbest():
            self.gorunumu_sifirla()
        elif key == "l" and self.klavye_serbest():
            self.isik_tarafi(True)

        elif key == "escape":
            if self.yz.acik():
                self.yz.kapat()
            elif getattr(self, "uydu_menu_acik", False):
                self.uydu_menusu_kapat()
            elif self.sag_tik_menu.enabled:
                self.sag_tik_menu.enabled = False
            elif self.hak.enabled:
                self.hakkinda_kapat()
            elif self.ayar_menu.enabled:
                self.ayarlar_kapat()
            elif self.form.enabled:
                self.form_kapat()
            else:
                application.quit()

    # ================= bilgi paneli =================
    def panel_yenile(self):
        for e in self.dyn:
            destroy(e)
        self.dyn = []
        ui = self.sag_panel_grup
        g = self.secili
        if g is None:
            self.p_serit.color = TEMA_YESIL if self.lab_modu else TEMA_ALTIN
            if self.lab_modu:
                self.p_ad.text, self.p_ad.color = "Yeni Laboratuvar", TEMA_YESIL
                aciklama = metni_sar(
                    "Sıfırdan kendi yıldız sisteminizi tasarlayabileceğiniz açık laboratuvar. "
                    "Her gezegenin fiziği ve evrimleşebilecek canlı türleri otomatik hesaplanır.", 36)
                self.p_bilgi.text = aciklama
                self.p_stat.position = (self.PX, .16)
                self.p_stat.text = (
                    f"Aktif gezegen: {len(self.gezegenler)}\n"
                    f"Toplam uydu: {sum(len(getattr(x, 'uydular', ())) for x in self.gezegenler)}\n"
                    "İpucu: '+ Yeni Gezegen' ile yaşam dünyası,\nbuz dünyası veya gaz devi kurup yüzeyine inin."
                )
            else:
                self.p_ad.text, self.p_ad.color = getattr(bilgiler, "BASLIK", "Güneş Sistemi"), TEMA_ALTIN
                aciklama = metni_sar(getattr(bilgiler, "ACIKLAMA", "") or " ", 36)
                maddeler = getattr(bilgiler, "MADDELER", [])
                self.p_bilgi.text = aciklama
                satir = len(aciklama.split("\n"))
                self.p_stat.position = (self.PX, max(-.25, .335 - satir * .024 - .03))
                self.p_stat.text = metni_sar("\n".join(f"{b}: {d}" for b, d in maddeler) or " ", 36)
            self.p_atm.enabled = False
            self.canli_grup.enabled = False
            return

        v = g.v
        uydu_mu = bool(getattr(g, "uydu_mu", False))
        bio = astrobiyoloji.analiz_et(v)
        self.p_serit.color = hx(v["renk"])
        self.p_ad.text, self.p_ad.color = v["ad"], hx(v["renk"], 1, 1.15)
        aciklama = metni_sar(v["bilgi"], 36)
        self.p_bilgi.text = aciklama
        satir = len(aciklama.split("\n"))
        self.p_stat.position = (self.PX, max(.09, .335 - satir * .024 - .015))
        km = f"{v['yaricap_km']:,.1f}".replace(",", " ") if v["yaricap_km"] < 20 else f"{v['yaricap_km']:,.0f}".replace(",", " ")
        if uydu_mu:
            cek = v.get("cekimi", 0.0)
            ters_not = " (ters)" if v.get("ters") else ""
            self.p_stat.text = (f"Ana gezegen: {v['ana_gezegen']} | Yarıçap: {km} km\n"
                                f"Periyot: {v['periyot']} gün{ters_not} | g: {cek:.2f} m/s²\n"
                                f"Yaşanabilirlik: %{bio['skor']} ({bio['seviye'][:24]})")
        else:
            self.p_stat.text = (f"Yarıçap: {km} km | Periyot: {v['periyot']} gün | ESI: %{bio['esi']}\n"
                                f"Yaşanabilirlik: %{bio['skor']} | {bio['seviye'][:26]}")
        self.p_atm.enabled = True
        self.p_atm.color = hx(v["renk"], 1, 1.15)
        self.canli_grup.enabled = True

        # Üst sağda hızlı aksiyon düğmeleri: "Yüzeyi Gez" (+ uydu seçiliyse ana gezegene dönüş)
        sag_x = self.panel_w / 2.0 - 0.088
        self.dyn.append(Dugme(
            parent=ui, text="Yüzeyi Gez", position=(sag_x, .358), scale=(.136, .030),
            text_size=0.72, color=Color(.14, .46, .34, .95),
            on_click=lambda g=g: self.secili_yuzeye_in(g),
        ))
        if uydu_mu:
            ana = g.ana_gezegen
            self.dyn.append(Dugme(
                parent=ui, text=f"Geri: {ana.v['ad']}", position=(sag_x - 0.138, .358), scale=(.128, .030),
                text_size=0.68, color=TEMA_KART, on_click=lambda a=ana: self.sec(a, True),
            ))

        top = sum(y for _, y in v["gazlar"])
        bar_w = self.panel_w - 0.055
        x = self.PX
        for i, (a, y) in enumerate(v["gazlar"]):
            c = hx(gezegenler.GAZ_RENK.get(a, PALET[i % len(PALET)])) if hasattr(gezegenler, 'GAZ_RENK') else hx(PALET[i % len(PALET)])
            w = y / top * bar_w
            self.dyn.append(Entity(parent=ui, model="quad", color=c, scale=(w, .014),
                                   origin=(-.5, 0), position=(x, -.016, -.01)))
            x += w
            lx, ly = self.PX + (i % 2) * (bar_w * 0.5), -.038 - (i // 2) * .024
            self.dyn.append(Entity(parent=ui, model="quad", color=c, scale=(.010, .010),
                                   position=(lx + .005, ly - .008, -.01)))
            self.dyn.append(Yazi(parent=ui, text=f"{a} %{y / top * 100:.1f}",
                                 position=(lx + .017, ly), scale=.68, color=YAZI))

        # Alt bölüm: Ana gezegenin etkileşimli uyduları (tek tıkla seç ve odaklan)
        ana_g = g.ana_gezegen if uydu_mu else g
        u_list = getattr(ana_g, "uydular", [])
        if u_list:
            baslik_t = f"{ana_g.v['ad'].upper()} UYDULARI ({len(u_list)} büyük uydu)"
            self.dyn.append(Yazi(parent=ui, text=baslik_t, position=(self.PX, -.266), scale=.68, color=TEMA_ALTIN))
            sutun = 4 if len(u_list) >= 4 else max(1, len(u_list))
            bos = 0.006
            bw = (bar_w - bos * (sutun - 1)) / sutun
            bh = 0.025 if len(u_list) <= 8 else 0.022
            satir_adim = 0.030 if len(u_list) <= 8 else 0.027
            for idx, u in enumerate(u_list):
                r_i, c_i = divmod(idx, sutun)
                bx = self.PX + bw * 0.5 + c_i * (bw + bos)
                by = -.300 - r_i * satir_adim
                sec_u = (self.secili is u)
                btn_c = Color(.18, .32, .48, .96) if sec_u else Color(.08, .11, .18, .92)
                self.dyn.append(Dugme(
                    parent=ui, text=u.v["ad"], position=(bx, by), scale=(bw, bh),
                    text_size=0.62 if len(u.v["ad"]) > 7 else 0.68,
                    color=btn_c,
                    text_color=hx(u.v["renk"], 1, 1.25) if sec_u else YAZI,
                    on_click=lambda u=u: self.sec(u, True),
                ))
        else:
            # Uydusu olmayan gezegenlerde alt bölümde detaylı Biyosfer & Canlı Raporu göster
            self.dyn.append(Yazi(parent=ui, text=f"BİYOSFER RAPORU (%{bio['skor']})", position=(self.PX, -.266), scale=.68, color=hx(bio["renk"], 1, 1.15)))
            rapor_metin = metni_sar(f"{bio['biyokimya']}\n{bio['canli_turu']}", 38)
            self.dyn.append(Yazi(parent=ui, text=rapor_metin, position=(self.PX, -.296), scale=.64, color=YAZI))

    # Açıklama: Paneldeki canlı atmosfer grafiklerini günceller
    def canli(self):
        g = self.secili
        g.canli_guncelle()
        bar_w = self.panel_w - 0.055
        for L, (t, e, y), (ad, _, birim, _, renk) in zip(g.canli, self.satirlar, gezegenler.CANLI if hasattr(gezegenler, 'CANLI') else CANLI):
            t.text = f"{ad}: {bicim(L['v'])} {birim}"
            h = L["h"]
            lo, hi = min(h), max(h)
            r = (hi - lo) or 1
            e.model = Mesh(vertices=[Vec3(self.PX + i / 39 * bar_w, y - .038 + (v - lo) / r * .022, -.02)
                                     for i, v in enumerate(h)], mode="line", thickness=2)

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Hüseyin Solak | KATMAN: Controller (Kutupsuz 3B Trackball Kamera)]
    # KOD BLOĞU : don_kamera(), kamera_yonlendir(), kamera_girdi(), kamera()
    # NASIL ÇALIŞIR?:
    #   - Sol fare sürüklemesiyle kamerayı kendi yerel eksenleri etrafında kutup sınırı
    #     olmadan döndürür ve bırakıldığında üstel sönümlü atalet (inertia) uygular.
    #   - Sağ/orta sürüklemede görüş açısına (vfov) orantılı kaydırma (pan), tekerlekte
    #     ise gezegen yarıçapına duyarlı logaritmik yakınlaşma ve dinamik yakın kesme
    #     düzlemi (clip_plane_near) ayarı yaparak gezegenin içine girilmesini önler.
    # -------------------------------------------------------------------------
    # ================= KAMERA SİSTEMİ (serbest 3B, kutupsuz trackball) =================
    #  Sol sürükle          : kamerayı döndür. Fareyi hangi yöne çekersen sahne o yöne döner (kutup/limit yok)
    #  Sağ veya orta sürükle: görüntüyü kaydır (pan)      |  Ctrl + sol sürükle de aynı işi yapar
    #  Shift + sol sürükle  : seçili gezegeni elle çevir
    #  Tekerlek             : yakınlaş / uzaklaş (gezegenin boyutuna göre sınırlı)
    #  Gezegene çift tık    : odaklan ve yaklaş           |  Sağ tık (sürüklemeden): gezegen menüsü
    #  W / S                : yakınlaş / uzaklaş          |  A / D / Q / E : kaydır
    #  Ok tuşları           : döndür                      |  R veya Home   : görünümü sıfırla
    #  L                    : Güneş'in aydınlattığı (gündüz) tarafa geç

    # Açıklama: Verilen tuşlardan biri basılı mı bakar
    def _tus(self, *adlar):
        return any(held_keys[a] for a in adlar)

    # Açıklama: Shift basılı mı
    def shift_basili(self):
        return self._tus("shift", "left shift", "right shift")

    # Açıklama: Ctrl basılı mı
    def ctrl_basili(self):
        return self._tus("control", "left control", "right control")

    def klavye_serbest(self):
        """Gezegen formu / ayarlar / hakkında penceresi açıkken tuşlar kameraya gitmesin."""
        yz = getattr(self, "yz", None)
        return not (self.form.enabled or self.ayar_menu.enabled or self.hak.enabled or (yz and yz.acik()))

    # Açıklama: Kameranın en fazla yaklaşabileceği mesafe
    def min_mesafe(self):
        return max(0.18, self.secili.r * 1.85) if self.secili else 2.0

    # Açıklama: Kameranın en fazla uzaklaşabileceği mesafe
    def maks_mesafe(self):
        return max(400.0, self.dmax * 4)

    # Açıklama: Kamerayı yakınlaştırır/uzaklaştırır
    def yakinlas(self, oran):
        self.dist_h = max(self.min_mesafe(), min(self.maks_mesafe(), self.dist_h * oran))

    def odaklan(self, g):
        """Çift tık: gezegeni veya uyduyu ortala ve yüzeye yakın bir mesafeye uç."""
        self.sec(g)
        self.dist_h = max(self.min_mesafe(), g.r * 3.0)

    # Açıklama: Kamerayı başlangıç görünümüne döndürür
    def gorunumu_sifirla(self):
        self.yon_hedef = yon_yaw_pitch(25.0, 35.0)
        self.w_yat = self.w_dik = 0.0
        self.dist_h = self.dmax * 1.7 if self.secili is None else max(self.secili.r * 5, 2.5)
        if self.pan_ofset.length() > 1e-4:
            self.odak_gecisi_baslat()

    def isik_tarafi(self, gunduz=True):
        """Kamerayı Güneş'in aydınlattığı (gündüz) ya da karanlık (gece) yüze götürür."""
        g = self.secili
        if g is None:
            return
        p = Vec3(*g.govde.world_position)
        if p.length() < 1e-3:
            return
        f = _norm(p)                                  # Güneş (0,0,0) -> gezegen
        if not gunduz:
            f = f * -1.0
        yukari = Vec3(0, 1, 0)
        if abs(_nokta(f, yukari)) > 0.98:
            yukari = Vec3(0, 0, 1)
        self.yon_hedef = _dikles(f, yukari)
        self.w_yat = self.w_dik = 0.0
        if self.pan_ofset.length() > 1e-4:
            self.odak_gecisi_baslat()

    def odak_gecisi_baslat(self):
        """Odak değişirken kamera hedefi eski noktadan yenisine yumuşakça kayar."""
        self.odak_eski_nokta = Vec3(self.hedef)
        self.odak_w = 0.0
        self.pan_ofset = Vec3(0, 0, 0)

    # Açıklama: Kameranın baktığı noktayı verir
    def odak_noktasi(self):
        if self.secili:
            return Vec3(*self.secili.govde.world_position) + self.pan_ofset
        return self.serbest_merkez + self.pan_ofset

    def vfov(self):
        """Dikey görüş açısı (derece). Kaydırma hızını ekrana oturtmak için lazım."""
        for ad in ("lens", "perspective_lens"):
            try:
                v = getattr(camera, ad).get_vfov()
                if v and v > 1:
                    return v
            except Exception:
                pass
        return camera.fov

    # ---- kamera yönelimi (trackball) ----
    def don_kamera(self, yatay, dikey):
        """Kamerayı KENDİ ekran eksenleri etrafında döndürür (derece).
        yatay: 'yukarı' ekseni etrafında (sahne sağa/sola), dikey: 'sağ' ekseni etrafında (sahne yukarı/aşağı).
        Eksenler kameraya bağlı olduğu için fare yönü her açıda aynı sonucu verir; kutup noktası yoktur."""
        f, u = self.kam_f, self.kam_u
        if yatay:
            f = _don(f, u, yatay)
        if dikey:
            r = _kros(u, f)
            f = _don(f, r, dikey)
            u = _don(u, r, dikey)
        self.kam_f, self.kam_u = _dikles(f, u)

    def kamera_yonlendir(self):
        """camera'yı hedefe, kam_u 'yukarı' olacak şekilde çevirir. Ursina sürümüne göre çalışan yöntemi
        kendisi bulur ve camera.forward / camera.up ile doğrular."""
        h = self.hedef
        d = h - camera.position
        f = _norm(d) if d.length() > 1e-6 else self.kam_f
        u = _norm(self.kam_u - f * _nokta(self.kam_u, f))
        for mod in self._yon_modlari:
            try:
                if mod == 0:
                    camera.look_at(h, up=u)
                elif mod == 1:
                    camera.lookAt(h, u)
                else:
                    camera.lookAt(Vec3(h.x, h.z, h.y), Vec3(u.x, u.z, u.y))
            except Exception:
                continue
            try:
                iyi = _nokta(f, camera.forward) > 0.9995 and _nokta(u, camera.up) > 0.999
            except Exception:
                iyi = False
            if iyi:
                self._yon_modlari = [mod] + [m for m in (0, 1, 2) if m != mod]
                return
        # hiçbiri tutmadı: klasik look_at (yatay ufuk); geçiş bitmişse temel vektörleri kameradan geri oku
        camera.look_at(h)
        if self.pos_w >= 1.0:
            try:
                self.kam_f, self.kam_u = _dikles(Vec3(*camera.forward), Vec3(*camera.up))
            except Exception:
                pass

    # ---- fare sürüklemesi ----
    def surukle_baslat(self, mod, tus):
        self.surukle_mod = mod
        self.surukle_tus = tus
        self.surukle_gecti = False
        self.bas = (mouse.x, mouse.y)
        self.fare_onceki = self.bas
        self.w_yat = self.w_dik = 0.0        # tutunca süren atalet durur
        self.yon_hedef = None

    # Açıklama: Fare sürüklemesini sonlandırır
    def surukle_bitir(self):
        if self.surukle_mod == "orbit" and self.surukle_gecti:
            a, b = self.w_yat, self.w_dik     # fırlatma: yalnızca bilinçli hareketi sürdür
            if math.hypot(a, b) < 30.0:
                a = b = 0.0
            elif abs(a) < 0.3 * abs(b):
                a = 0.0
            elif abs(b) < 0.3 * abs(a):
                b = 0.0
            self.w_yat, self.w_dik = a, b
        else:
            self.w_yat = self.w_dik = 0.0     # sadece tıklama: atalet olmasın
        self.surukle_mod = None
        self.surukle_tus = None
        self.surukle_gecti = False
        self.fare_onceki = None

    # Açıklama: Hareketin sürükleme değil tıklama olup olmadığını söyler
    def tiklama_mi(self):
        return self.bas is not None and abs(mouse.x - self.bas[0]) + abs(mouse.y - self.bas[1]) < SURUKLE_ESIK

    # Açıklama: Farenin son hareket miktarı
    def fare_delta(self):
        mx, my = mouse.x, mouse.y
        if self.fare_onceki is None:
            self.fare_onceki = (mx, my)
        dx = max(-.25, min(.25, mx - self.fare_onceki[0]))
        dy = max(-.25, min(.25, my - self.fare_onceki[1]))
        self.fare_onceki = (mx, my)
        return dx, dy

    # Açıklama: Gezegene tek/çift tıklamayı işler
    def gezegen_tiklandi(self):
        for g in self.tum_cisimler():
            if mouse.hovered_entity in (g.govde, g.bulut, g.atm):
                simdi = time.time()
                if g is self.son_tik_gezegen and simdi - self.son_tik_zamani < 0.4:
                    self.odaklan(g)
                    self.son_tik_zamani = 0.0
                else:
                    self.sec(g)
                    self.son_tik_zamani = simdi
                self.son_tik_gezegen = g
                return

    # Açıklama: Gezegenin sağ tık menüsünü açar
    def sag_tik_menusu(self):
        hedef_g = None
        for g in self.tum_cisimler():
            if mouse.hovered_entity in (g.govde, g.bulut, g.atm):
                hedef_g = g
                break
        if hedef_g is not None:
            self.sag_tik_gezegen = hedef_g
            self.st_baslik.text = hedef_g.v["ad"]
            # Tıklanan 3B noktadan enlem, biyom, dış görünüm rengi ve gündüz/gece otomatik algılama
            hit_pt = getattr(mouse, "world_point", None)
            algilanan, zaman_d, lat, hit_rgb = bolge_algila(hedef_g, hit_pt)
            self.mevcut_bolgeler = gezegen_bolgeleri(hedef_g.v)
            self.algilanan_bolge = algilanan
            self.algilanan_hit_rgb = hit_rgb
            self.secili_bolge = "Otomatik"
            self.secili_zaman = zaman_d
            yon_k = "K" if lat >= 0 else "G"
            self.st_konum.text = f"{abs(lat):.0f}° {yon_k} | {zaman_d} -> {algilanan}"
            self.btn_bolge.text = "Bölge: Otomatik"
            self.btn_zaman_dilimi.text = f"Işık: {zaman_d}"

            ar = window.aspect_ratio
            self.sag_tik_menu.position = (max(-ar / 2 + .23, min(ar / 2 - .23, mouse.x)),
                                          max(-.5 + .29, min(.5 - .29, mouse.y)))
            self.sl_aci.ata(hedef_g.aci)
            self.btn_donme.text = f"Kendi Ekseninde Dönüş: {'Açık' if self.donme_acik else 'Kapalı'}"
            self.sag_tik_menu.enabled = True
        else:
            self.sag_tik_menu.enabled = False

    def gezegeni_cevir(self, g, dx, dy):
        """Shift + sol sürükle: gezegeni kameraya göre elle çevir (eski davranış korundu)."""
        hass = self.kamera_hassasiyet
        try:
            from panda3d.core import Quat, Vec3 as PVec3
            if getattr(g, "q_ok", False):
                g.aci = 0                          # kendi dönüşünü durdur (fıçı etkisini önler)
                g.govde.setQuat(g.egim_q)
                q_cam = g.govde.getQuat(camera)
                dq = Quat()
                dq.setHpr(PVec3(-dx * hass * 250, -dy * hass * 250, 0))
                g.govde.setQuat(camera, q_cam * dq)
                g.egim_q = g.govde.getQuat()
            else:
                g.aci -= dx * 350 * hass
        except Exception:
            g.aci -= dx * 350 * hass

    def kamera_girdi(self, dt):
        """Fare + klavye girdisini kamera yönelimi / kaydırma / yakınlığa çevirir."""
        hass = self.kamera_hassasiyet
        dt = max(dt, 1 / 240)
        dx = dy = 0.0

        # bırakma olayı kaçarsa (pencere dışı vb.) sürüklemeyi güvenle bitir
        if self.surukle_mod is not None:
            if getattr(Kaydirici, "aktif", None) is not None or not held_keys[self.surukle_tus + " mouse"]:
                self.surukle_bitir()

        if self.surukle_mod is not None:
            mx, my = mouse.x, mouse.y
            if not self.surukle_gecti and abs(mx - self.bas[0]) + abs(my - self.bas[1]) > SURUKLE_ESIK:
                self.surukle_gecti = True         # tıklama değil, gerçek sürükleme
            if self.surukle_gecti:
                dx, dy = self.fare_delta()

        if self.surukle_gecti and self.surukle_mod == "orbit":
            yat = dx * DONDUR_HIZ * hass          # sağa sürükle -> sahne sağa döner
            dik = -dy * DONDUR_HIZ * hass         # aşağı sürükle -> sahne aşağı döner
            self.don_kamera(yat, dik)
            self.w_yat += (yat / dt - self.w_yat) * 0.35
            self.w_dik += (dik / dt - self.w_dik) * 0.35
            self.w_yat = max(-720.0, min(720.0, self.w_yat))
            self.w_dik = max(-720.0, min(720.0, self.w_dik))
        elif self.surukle_gecti and self.surukle_mod == "pan":
            # 1 ekran birimi = odak mesafesindeki görünür yükseklik -> imleç sahneyi "tutar"
            olcek = self.dist * 2 * math.tan(math.radians(self.vfov()) / 2) * hass
            sag = _kros(self.kam_u, self.kam_f)
            self.pan_ofset = self.pan_ofset - sag * (dx * olcek) - self.kam_u * (dy * olcek)
        elif self.surukle_gecti and self.surukle_mod == "gezegen":
            if self.secili:
                self.gezegeni_cevir(self.secili, dx, dy)

        # bırakınca dönüş yavaşlayarak devam eder (atalet)
        if not (self.surukle_gecti and self.surukle_mod == "orbit"):
            if abs(self.w_yat) > 1.0 or abs(self.w_dik) > 1.0:
                idt = min(dt, 0.05)
                self.don_kamera(self.w_yat * idt, self.w_dik * idt)
                s = math.exp(-idt * 4.5)
                self.w_yat *= s
                self.w_dik *= s
            else:
                self.w_yat = self.w_dik = 0.0

        # ---- klavye ----
        if self.klavye_serbest():
            hizlan = 3.0 if self.shift_basili() else 1.0
            sag_i = self._tus("d") - self._tus("a")
            yuk = self._tus("e") - self._tus("q")
            ile = self._tus("w") - self._tus("s")
            ok_x = self._tus("right arrow") - self._tus("left arrow")
            ok_y = self._tus("up arrow") - self._tus("down arrow")
            if sag_i or yuk:
                sag = _kros(self.kam_u, self.kam_f)
                self.pan_ofset = self.pan_ofset + (sag * sag_i + self.kam_u * yuk) * (self.dist * 0.8 * hizlan * dt)
            if ile:
                self.yakinlas(math.exp(-ile * 1.6 * hizlan * dt))
            if ok_x or ok_y:
                self.yon_hedef = None
                self.don_kamera(-ok_x * 80 * hizlan * hass * dt, ok_y * 60 * hizlan * hass * dt)

        # ---- görünümü sıfırla / ışığa dön animasyonu ----
        if self.yon_hedef is not None:
            hf, hu = self.yon_hedef
            k = 1 - math.exp(-dt * 7)
            f, u = self.kam_f, self.kam_u
            if _nokta(f, hf) < -0.95:             # tam ters yön: önce yana it, yoksa yol belirsiz kalır
                f = f + u * 0.2
            f = f + (hf - f) * k
            u = u + (hu - u) * k
            self.kam_f, self.kam_u = _dikles(f, u)
            if _nokta(self.kam_f, hf) > 0.99999 and _nokta(self.kam_u, hu) > 0.99999:
                self.kam_f, self.kam_u = hf, hu
                self.yon_hedef = None

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Burçin Karakuş | KATMAN: Controller (1./3. Şahıs Yüzey Kamerası)]
    # KOD BLOĞU : yuzey_kamera(dt, ani)
    # NASIL ÇALIŞIR?:
    #   - [V] tuşuyla astronotun gözünden 1. Şahıs ve dışarıdan takip eden 3. Şahıs
    #     kamera açıları arasında geçiş yapar; camera.setHpr(..., 0.0) ile yatış (roll)
    #     açısını sıfıra kilitleyerek binaların ve ufkun yamuk görünmesini kesin önler.
    #   - Her karede 360° atmosfer kubbesini (gok_kubbe) kameranın tam merkezine taşır.
    # -------------------------------------------------------------------------
    # ---- yüzey kamerası (düz ufuk / sıfır roll garantisi + 3. şahıs / 1. şahıs) ----
    def yuzey_kamera(self, dt, ani=False):
        """Sıfır eğimli (roll=0) yüzey kamerası: binalar ve ufuk her zaman tam dikey görünür."""
        if not self.astronot:
            return
        ow = self.astronot.world_position
        k = 1.0 if ani else 1 - math.exp(-dt * 10)
        self.yuzey_kam_y += (self.astronot.y - self.yuzey_kam_y) * k
        odak = Vec3(ow.x, ow.y - self.astronot.y + self.yuzey_kam_y, ow.z)
        ry = math.radians(self.yuzey_yaw)
        rp = math.radians(self.yuzey_pitch)

        if self.birinci_sahis:
            camera.position = odak + Vec3(0, 1.85, 0)
            ileri = Vec3(-math.sin(ry) * math.cos(rp), -math.sin(rp), math.cos(ry) * math.cos(rp))
            camera.look_at(camera.position + ileri * 10.0)
        else:
            ofset = Vec3(math.sin(ry) * math.cos(rp), math.sin(rp), -math.cos(ry) * math.cos(rp)) * self.yuzey_dist
            camera.position = odak + Vec3(0, 2.0, 0) + ofset
            camera.look_at(odak + Vec3(0, 1.8, 0))
        # Ufuk eğilmesini ve yamuk bina görünümünü kesin olarak sıfırla
        try:
            camera.setHpr(camera.getH(), camera.getP(), 0.0)
        except Exception:
            camera.rotation_z = 0.0
        # Sonsuz 360° atmosfer kubbesini her karede tam kameranın merkezine kilitle (1. ve 3. şahıs)
        if self.yuzey_motor and self.yuzey_kok and self.yuzey_motor.gok_kubbe is not None:
            kam_yerel = camera.world_position - self.yuzey_kok.world_position
            self.yuzey_motor.gok_kubbe.position = kam_yerel
            self.yuzey_motor.gok_kubbe.setShaderInput("irtifa", max(0.0, float(kam_yerel.y)))
            if self.yuzey_motor.halka_ent is not None:
                self.yuzey_motor.halka_ent.position = Vec3(kam_yerel.x, kam_yerel.y + 55.0, kam_yerel.z + 95.0)

    def yuzey_kamera_hazirla(self):
        """Yüzeye inince kamera düz ufukla karakterin tam arkasına yerleşir."""
        self.yuzey_yaw = -self.astronot.rotation_y
        self.yuzey_pitch = 9.0
        self.yuzey_dist = self.yuzey_dist_h = 8.5
        self.yuzey_kam_y = self.astronot.y
        self.yuzey_hizala = False
        self.yuzey_surukle = False
        self.fare_onceki = None
        try:
            camera.clip_plane_near = 0.1
            camera.clip_plane_far = 1400.0
            camera.setHpr(0.0, 0.0, 0.0)
        except Exception:
            pass
        self.yakin_kesme = 0.1
        self.yuzey_kamera(0.0, ani=True)

    @staticmethod
    def aci_yaklas(a, b, k):
        """a açısını b'ye (en kısa yoldan) k oranında yaklaştırır."""
        return a + (((b - a + 180) % 360) - 180) * min(1.0, k)

    # ---- gezegen dönüşü (sağ tık menüsünde) ----
    def donus_kur(self):
        m = self.sag_tik_menu
        dugme_renk = TEMA_KART
        Yazi(parent=m, text="GEZEGEN DÖNÜŞÜ", position=(-.195, .022), scale=.76, color=SOLUK)
        self.btn_donme = Dugme(parent=m, text="Kendi Ekseninde Dönüş: Açık", position=(0, -.026), scale=(.39, .034),
                               text_size=0.84, color=dugme_renk, on_click=self.donme_ac_kapa)
        self.sl_donme = Kaydirici(m, -.195, -.092, .39, 0.0, 10.0, 1.0, .25, "Dönüş Hızı", "x", 2)
        self.sl_aci = Kaydirici(m, -.195, -.162, .39, 0.0, 360.0, 0.0, 1.0, "Dönüş Açısı (gün-gece)", "°", 0)
        Dugme(parent=m, text="Gündüz Tarafı", position=(-.099, -.232), scale=(.190, .036),
              text_size=0.84, color=Color(.62, .38, .16, .95), on_click=lambda: self.donus_bak(True))
        Dugme(parent=m, text="Gece Tarafı", position=(.099, -.232), scale=(.190, .036),
              text_size=0.84, color=dugme_renk, on_click=lambda: self.donus_bak(False))

    # Açıklama: Sağ tıklanan gezegenin gündüz veya gece tarafına bakar
    def donus_bak(self, gunduz):
        g = self.sag_tik_gezegen
        if g is None:
            return
        if g is not self.secili:
            self.sec(g)
        self.isik_tarafi(gunduz)
        self.sag_tik_menu.enabled = False

    # Açıklama: Gezegen dönüşünü açar/kapatır
    def donme_ac_kapa(self):
        self.donme_acik = not self.donme_acik
        self.btn_donme.text = f"Kendi Ekseninde Dönüş: {'Açık' if self.donme_acik else 'Kapalı'}"

    # Açıklama: Dönüş göstergesi görünmeli mi
    def donus_gorunur_mu(self):
        return bool(self.sag_tik_menu.enabled and self.sag_tik_gezegen is not None
                    and not self.yuzey_modu and not self.gecis_aktif)

    def donus_guncelle(self):
        """Menüdeki kaydırıcıları etkinleştirir ve 'Dönüş Açısı' kaydırıcısını gezegenle eşler."""
        gorunur = self.donus_gorunur_mu()
        Kaydirici.gorunur = bool(self.form.enabled or self.ayar_menu.enabled or gorunur)
        if not gorunur:
            if Kaydirici.aktif in (self.sl_donme, self.sl_aci):
                Kaydirici.aktif = None
            return
        g = self.sag_tik_gezegen
        if Kaydirici.aktif is self.sl_aci:
            g.aci = self.sl_aci.deger                       # elle saat ayarı
        elif abs(self.sl_aci.deger - g.aci) > .5:
            self.sl_aci.ata(g.aci)

    # Açıklama: Gezegen dönüyor mu
    def donme_aktif_mi(self):
        elle = (Kaydirici.aktif is self.sl_aci) or (self.surukle_mod == "gezegen" and self.surukle_gecti)
        return bool(self.calisiyor and self.donme_acik and not elle)

    # Açıklama: Kamera konumunu her karede hesaplar
    def kamera(self, dt):
        if self.gecis_aktif:
            self.gecis_t += dt * 0.85
            p = min(1.0, self.gecis_t)
            ease = 1.0 - (1.0 - p) ** 3

            hedef_pos = self.hedef_yuzey_gezegen.govde.world_position
            yon = (self.gecis_bas_pos - hedef_pos)
            if yon.length() == 0:
                yon = Vec3(0, 1, -2)
            yon = yon.normalized()
            inis_noktasi = hedef_pos + yon * (self.hedef_yuzey_gezegen.r * 1.05)

            camera.position = lerp(self.gecis_bas_pos, inis_noktasi, ease)
            camera.look_at(hedef_pos)

            atm_c = hx(self.hedef_yuzey_gezegen.v["renk"], max(0.0, (p - 0.55) / 0.45), 0.7)
            self.gecis_perde.color = atm_c

            if p >= 1.0:
                self.gecis_aktif = False
                self.yuzey_modunu_aktiflestir()
                self.yuzey_kamera_hazirla()
            return

        if self.yuzey_modu:
            if self.gecis_perde.enabled:
                yeni_a = max(0.0, self.gecis_perde.color.a - dt * 1.8)
                self.gecis_perde.color = Color(self.gecis_perde.color.r, self.gecis_perde.color.g, self.gecis_perde.color.b, yeni_a)
                if yeni_a <= 0.01:
                    self.gecis_perde.enabled = False

            suruklemede = self.yuzey_surukle and (held_keys["left mouse"] or held_keys["right mouse"])
            if suruklemede:
                dx, dy = self.fare_delta()
                self.yuzey_yaw -= dx * DONDUR_HIZ * self.kamera_hassasiyet
                mn_p, mx_p = (-45.0, 55.0) if self.birinci_sahis else (4.0, 72.0)
                self.yuzey_pitch = max(mn_p, min(mx_p, self.yuzey_pitch - dy * 160 * self.kamera_hassasiyet))
                self.yuzey_hizala = False
            else:
                self.fare_onceki = None

            if self.yuzey_hizala and self.astronot:      # C: kamerayı karakterin arkasına al
                hedef_yaw = -self.astronot.rotation_y
                fark = ((hedef_yaw - self.yuzey_yaw + 180) % 360) - 180
                self.yuzey_yaw += fark * (1 - math.exp(-dt * 8))
                if abs(fark) < .3:
                    self.yuzey_yaw = hedef_yaw
                    self.yuzey_hizala = False

            self.yuzey_dist += (self.yuzey_dist_h - self.yuzey_dist) * (1 - math.exp(-dt * 10))
            self.yuzey_kamera(dt)
            return

        # ---------------- yörünge kamerası ----------------
        self.kamera_girdi(dt)

        # Odak noktası: seçili gezegeni BİREBİR takip eder (gecikme/titreme yok).
        # Sadece odak değişirken kısa, yumuşak bir geçiş yapılır.
        canli = self.odak_noktasi()
        if self.odak_w < 1.0:
            self.odak_w = min(1.0, self.odak_w + dt / 0.6)
            e = self.odak_w * self.odak_w * (3 - 2 * self.odak_w)
            self.hedef = self.odak_eski_nokta + (canli - self.odak_eski_nokta) * e
        else:
            self.hedef = canli

        # Yakınlık: logaritmik (üstel) ve kare hızından bağımsız yumuşatma
        self.dist_h = max(self.min_mesafe(), min(self.maks_mesafe(), self.dist_h))
        self.dist = max(self.dist, 0.01)
        k = 1 - math.exp(-dt * 9)
        self.dist = math.exp(math.log(self.dist) + (math.log(self.dist_h) - math.log(self.dist)) * k)

        # Yakın kesme düzlemi: gezegen yüzeyine yaklaşınca içine girip kırpılmasın
        r = self.secili.r if self.secili else 0.0
        yakin = max(0.03, min(0.3, (self.dist - r) * 0.2))
        if abs(yakin - self.yakin_kesme) > self.yakin_kesme * 0.1:
            try:
                camera.clip_plane_near = yakin
            except Exception:
                pass
            self.yakin_kesme = yakin

        hedef_konum = self.hedef - self.kam_f * self.dist
        if self.pos_w < 1.0:                      # yüzeyden yörüngeye dönüşte yumuşak geçiş
            self.pos_w = min(1.0, self.pos_w + dt / 0.9)
            e = self.pos_w * self.pos_w * (3 - 2 * self.pos_w)
            camera.position = self.pos_eski + (hedef_konum - self.pos_eski) * e
        else:
            camera.position = hedef_konum
        self.kamera_yonlendir()

    # Açıklama: Ana döngü: her karede tüm sistemi günceller
    def update(self):
        dt = time.dt
        if self.son_aspect is None or abs(window.aspect_ratio - self.son_aspect) > 0.005:
            self.arayuz_yerlestir()

        # Ayarlar açıkken genel yazı boyutu kaydırıcısını canlı önizle
        if self.ayar_menu.enabled and Kaydirici.aktif is self.sl_genel_yazi:
            genel_yazi_olcegi_uygula(self.sl_genel_yazi.deger)

        # Gezegen oluşturucu açıkken fizik ve astrobiyoloji önizlemesini anlık güncelle
        if self.form.enabled:
            self.form_onizle()

        if self.yuzey_modu and self.astronot:
            sdt = min(dt, 0.05)        # takılma anlarında karakter ışınlanmasın
            if self.bildirim_t > 0:
                self.bildirim_t -= sdt
                if self.bildirim_t <= 0:
                    self.yuzey_uyari_kart.enabled = False
            if self.yuzey_motor:
                self.yuzey_motor.guncelle(sdt, self.astronot.position)
            v = self.hedef_yuzey_gezegen.v
            cekim = max(0.85, float(v.get("cekimi", YERCEKIMI_TABLOSU.get(v["ad"], 9.81))))
            ruzgar = v.get("ruzgar", 10)

            ileri_x = -math.sin(math.radians(self.yuzey_yaw))
            ileri_z = math.cos(math.radians(self.yuzey_yaw))
            sag_x = math.cos(math.radians(self.yuzey_yaw))
            sag_z = math.sin(math.radians(self.yuzey_yaw))

            giris_z = (1 if (held_keys["w"] or held_keys["up arrow"]) else 0) - (1 if (held_keys["s"] or held_keys["down arrow"]) else 0)
            giris_x = (1 if (held_keys["d"] or held_keys["right arrow"]) else 0) - (1 if (held_keys["a"] or held_keys["left arrow"]) else 0)

            if self.ucus_modu and self.yuzey_motor and self.yuzey_motor.platform_kok is not None:
                # ---- UZAY GEMİSİ GİBİ PLATFORM UÇUŞ MODU ----
                giris_y = (1 if held_keys["space"] else 0) - (1 if (self.shift_basili() or self.ctrl_basili()) else 0)
                yatay = Vec3(ileri_x * giris_z + sag_x * giris_x, 0, ileri_z * giris_z + sag_z * giris_x)
                if yatay.length() > 0:
                    yatay = yatay.normalized()
                ucus_hiz = 34.0 * sdt
                dikey_hiz = 16.0 * sdt
                _, uyari = self.yuzey_motor.platform_ucur(yatay.x * ucus_hiz, giris_y * dikey_hiz, yatay.z * ucus_hiz)
                if uyari:
                    self.yuzey_bildirim_goster(f"UYARI: {uyari}", 3.5, TEMA_ALTIN)
                # Karakter konsolun hemen önünde güverteyle birlikte uçar
                kp = self.yuzey_motor.konsol_konumu()
                self.astronot.position = Vec3(kp.x, self.yuzey_motor.platform_kok.y + 0.16, kp.z - 1.2)
                self.astronot.rotation_y = self.aci_yaklas(self.astronot.rotation_y, -self.yuzey_yaw, 1 - math.exp(-sdt * 10))
                # Platform üzerindeki numunelerin dünya konumlarını da güncel tut
                for n in self.numune_nesneleri:
                    if "yerel_platform" in n:
                        n["pos"] = self.yuzey_motor.platform_kok.position + n["yerel_platform"]
                self.konsol_panel.enabled = True
                self.yh_ipucu.text = f"Uçuş İrtifası: {self.yuzey_motor.platform_kok.y:.1f} m | Konum: ({self.yuzey_motor.platform_kok.x:.0f}, {self.yuzey_motor.platform_kok.z:.0f})"
            else:
                # ---- YAYA KEŞİF MODU ----
                hareket = Vec3(ileri_x * giris_z + sag_x * giris_x, 0, ileri_z * giris_z + sag_z * giris_x)
                eski_pos = Vec3(self.astronot.position)
                if hareket.length() > 0:
                    hareket = hareket.normalized()
                    hiz = 8.5 * sdt
                    yeni_pos = eski_pos + hareket * hiz
                    if self.yuzey_motor:
                        yeni_pos = self.yuzey_motor.sinirla_ve_carpis(eski_pos, yeni_pos)
                    self.astronot.x = yeni_pos.x
                    self.astronot.z = yeni_pos.z
                    hedef_aci = math.degrees(math.atan2(hareket.x, hareket.z))
                    self.astronot.rotation_y = self.aci_yaklas(self.astronot.rotation_y, hedef_aci, 1 - math.exp(-sdt * 14))

                    self.yurume_zamani += sdt * 10.0
                    aci = math.sin(self.yurume_zamani) * 35.0
                    self.sol_bacak.rotation_x = aci
                    self.sag_bacak.rotation_x = -aci
                    self.sol_kol.rotation_x = -aci * 0.8
                    self.sag_kol.rotation_x = aci * 0.8
                else:
                    self.sol_bacak.rotation_x = lerp(self.sol_bacak.rotation_x, 0, sdt * 10)
                    self.sag_bacak.rotation_x = lerp(self.sag_bacak.rotation_x, 0, sdt * 10)
                    self.sol_kol.rotation_x = lerp(self.sol_kol.rotation_x, 0, sdt * 10)
                    self.sag_kol.rotation_x = lerp(self.sag_kol.rotation_x, 0, sdt * 10)

                if ruzgar > 80 and self.yuzey_motor and not self.yuzey_motor.dunya:
                    yeni_pos = Vec3(self.astronot.x + (ruzgar / 2400.0) * sdt, self.astronot.y, self.astronot.z)
                    yeni_pos = self.yuzey_motor.sinirla_ve_carpis(self.astronot.position, yeni_pos)
                    self.astronot.x = yeni_pos.x

                zemin_y = self.yuzey_motor.yurume_yuksekligi(self.astronot.x, self.astronot.z) if self.yuzey_motor else 0.0
                self.astronot_vy -= cekim * 1.6 * sdt
                self.astronot.y += self.astronot_vy * sdt
                if self.astronot.y <= zemin_y:
                    self.astronot.y = zemin_y
                    self.astronot_vy = 0.0
                    self.yerde_mi = True

                # Kontrol konsoluna yakınlık -> Kontrol Paneli otomatik açılır
                konsol_d = self.yuzey_motor.konsol_mesafe(self.astronot.position) if self.yuzey_motor else 999.0
                if konsol_d <= 4.2:
                    self.konsol_panel.enabled = True
                    self.kp_baslik.text = "PLATFORM KONTROL PANELİ"
                    self.kp_metin.text = "[E] Platformu Uzay Gemisi Gibi Uçur | [Q] Yüzeye İn"
                    self.kp_btn_uc.text = "Uçuşu Başlat (E)"
                else:
                    self.konsol_panel.enabled = False

                yakin_numune, mesafe = self.en_yakin_numune()
                if konsol_d <= 4.2:
                    self.yh_ipucu.text = "[E] Kontrol Panelini Kullan: Platformu Uçur | [Q] Yüzeye İn"
                elif yakin_numune is not None and mesafe <= 5.0:
                    self.yh_ipucu.text = f"[E] tuşuna basarak {yakin_numune['tur']} numunesi topla ({mesafe:.1f}m)"
                else:
                    self.yh_ipucu.text = "WASD: Yürü | Platform Konsolu: E (Uçur) | V: 1./3. Şahıs | F: Bayrak | ESC: Yörünge"

            t_simdi = time.time()
            for alev, baz_yuk, faz in self.ates_listesi:
                if alev and alev.enabled:
                    yeni_y = baz_yuk * (0.8 + 0.35 * math.sin(t_simdi * 7.0 + faz))
                    alev.scale_y = yeni_y
                    alev.y = yeni_y * 0.5

            ruzgar_hiz_katsayi = max(2.5, min(12.0, ruzgar * 0.08))
            for kumas, faz in self.dikilen_bayraklar:
                if kumas and kumas.enabled:
                    kumas.rotation_y = math.sin(t_simdi * ruzgar_hiz_katsayi + faz) * 8.0
                    kumas.rotation_z = math.cos(t_simdi * ruzgar_hiz_katsayi * 0.7 + faz) * 2.5

        if self.calisiyor:
            self.T += dt * 30 * HIZLAR[self.hiz]

        self.donus_guncelle()
        donsun = self.donme_aktif_mi()
        donme_dt = dt * self.sl_donme.deger
        for g in self.gezegenler:
            g.guncelle(self.T, donme_dt, donsun)

        self.kamera(dt)

        if self.olusum_aktif:
            merkez_hedef = self.olusum_hedef.govde.world_position
            animasyon_bitti = True
            for m in self.goktaslari:
                if m.enabled:
                    animasyon_bitti = False
                    yon = merkez_hedef - m.world_position
                    mesafe = yon.length()
                    if mesafe < 0.6:
                        m.enabled = False
                        artis = self.hedef_final_scale / len(self.goktaslari)
                        self.olusum_hedef.govde.scale += Vec3(artis, artis, artis)
                    else:
                        m.world_position += yon.normalized() * mesafe * dt * 10
            if animasyon_bitti:
                self.olusum_aktif = False
                self.olusum_hedef.govde.scale = Vec3(self.hedef_final_scale, self.hedef_final_scale, self.hedef_final_scale)
                self.kaydet()
                self.butonlari_yenile()

        alarm_durumu = False
        for t in self.tehditler[:]:
            t_ent = t['ent']
            hedef_pos = t['hedef'].govde.world_position
            yon = (hedef_pos - t_ent.world_position)
            mesafe = yon.length()
            if t['tip'] == 'Kuyruklu Yıldız':
                t_ent.look_at(t['hedef'].govde)
            if mesafe > 0:
                t_ent.world_position += yon.normalized() * t['hiz'] * dt
            if mesafe < 80:
                alarm_durumu = True
                if not t['fuze_kalkti']:
                    t['fuze_kalkti'] = True
                    f_ent = Entity(model='cube', color=Color(1, .2, .1, 1), scale=(0.3, 0.3, 1.5), position=hedef_pos)
                    self.fuzeler.append({'ent': f_ent, 'hedef_tehdit': t, 'hiz': 55})
                    self.fuze_sesi_cal()
            if mesafe < t['hedef'].r + 0.5:
                destroy(t_ent)
                self.tehditler.remove(t)

        for f in self.fuzeler[:]:
            f_ent = f['ent']
            t = f['hedef_tehdit']
            t_ent = t['ent']
            if t not in self.tehditler:
                destroy(f_ent)
                self.fuzeler.remove(f)
                continue
            yon = (t_ent.world_position - f_ent.world_position)
            f_ent.look_at(t_ent)
            mesafe = yon.length()
            if mesafe > 0:
                f_ent.world_position += yon.normalized() * f['hiz'] * dt
            if mesafe < 2.0:
                self.patlama_sesi_cal()
                p_ent = Entity(model='sphere', color=Color(1, .6, .1, 0.8), scale=1, position=t_ent.world_position)
                self.patlamalar.append({'ent': p_ent, 'omur': 1.0, 'maks_omur': 1.0})
                destroy(t_ent)
                destroy(f_ent)
                if t in self.tehditler:
                    self.tehditler.remove(t)
                if f in self.fuzeler:
                    self.fuzeler.remove(f)

        for p in self.patlamalar[:]:
            p['omur'] -= dt
            if p['omur'] <= 0:
                destroy(p['ent'])
                self.patlamalar.remove(p)
            else:
                p['ent'].scale += Vec3(dt * 20, dt * 20, dt * 20)
                p['ent'].color = Color(1, 0.6, 0.1, p['omur'] / p['maks_omur'])

        if alarm_durumu:
            self.alarm_yazi.enabled = True
            self.alarm_yazi.color = Color(1, 0, 0, 1 if (int(time.time() * 6) % 2 == 0) else 0)
            if self.siren_sesi and not self.siren_caliyor:
                self.siren_sesi.play()
                self.siren_caliyor = True
        else:
            self.alarm_yazi.enabled = False
            if self.siren_sesi and self.siren_caliyor:
                self.siren_sesi.stop()
                self.siren_caliyor = False

        sag_panel_sol = (window.aspect_ratio / 2.0 - self.panel_w - 0.02) if self.sag_panel_grup.enabled else 9.0
        modal_acik = bool(self.form.enabled or self.ayar_menu.enabled or self.hak.enabled)
        aktif_ana = self.aktif_ana_gezegen()
        for g, t in self.etiketler.items():
            if modal_acik or self.yuzey_modu or self.gecis_aktif:
                t.enabled = False
                continue
            p = g.govde.position
            uydu_mu = bool(getattr(g, "uydu_mu", False))
            if uydu_mu:
                ana = g.ana_gezegen
                gor_uydu = (aktif_ana is ana) or ((Vec3(*p) - camera.world_position).length() < ana.r * 16.0)
                if not gor_uydu:
                    t.enabled = False
                    continue
            if (Vec3(*p) - camera.world_position).dot(camera.forward) > 0:
                sp = g.govde.screen_position
                y_offset = (0.032 + g.r * 0.02) if uydu_mu else (0.05 + g.r * 0.015)
                tx, ty = sp[0], sp[1] + y_offset
                t.position = (tx, ty)
                gor = (tx < sag_panel_sol) and (abs(ty) < 0.42)
                if gor and getattr(self, "uydu_menu_acik", False):
                    mx0, mx1, my0, my1 = self.uydu_menu_sinir
                    if mx0 <= tx <= mx1 and my0 <= ty <= my1:
                        gor = False
                t.enabled = gor
            else:
                t.enabled = False

        if self.hak.enabled:
            self.kayan_yazi(dt)
        self.canli_t += dt
        if self.canli_t > .5 and self.secili is not None and not self.yuzey_modu and not self.gecis_aktif:
            self.canli_t = 0
            self.canli()


if __name__ == "__main__":
    windows_dpi_ayarla()
    kayitli_ayar = ayarlari_yukle()
    mw, mh = ekran_cozunurlugu()
    tam_ekran = bool(kayitli_ayar.get("tam_ekran", True))

    from panda3d.core import loadPrcFileData
    loadPrcFileData("", "framebuffer-multisample 1\nmultisamples 4")
    if tam_ekran:
        loadPrcFileData("", f"win-size {mw} {mh}\nwin-origin 0 0\nundecorated 1")
    else:
        pw, ph = int(mw * 0.88), int(mh * 0.86)
        loadPrcFileData("", f"win-size {pw} {ph}\nwin-origin {(mw - pw) // 2} {max(24, (mh - ph) // 2)}")

    app = Ursina(
        title="Samanyolu 3B Gezegen Laboratuvarı",
        borderless=tam_ekran,
        fullscreen=False,
        size=(mw, mh) if tam_ekran else (int(mw * 0.88), int(mh * 0.86)),
    )
    ekran_modu_uygula(tam_ekran)

    try:
        from panda3d.core import AntialiasAttrib
        application.base.render.setAntialias(AntialiasAttrib.MAuto)
    except Exception:
        pass
    print("Gezegenler hazırlanıyor, birkaç saniye sürebilir...")
    uygulama = Uygulama()
    Acilis(uygulama)
    app.run()
