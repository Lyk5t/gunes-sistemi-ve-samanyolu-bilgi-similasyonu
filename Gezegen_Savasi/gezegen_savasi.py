"""Samanyolu 3B — Gezegen Savaşı: 30 Bölümlük Galaktik Kargo Seferi.

Özellikler:
  - 3B Gezegen yüzeyindeki üsten gerçekçi kalkış, bulutları yarma ve atmosferden uzaya kesintisiz çıkış
  - 30 bölüm boyunca zorlaşan 5 farklı 3B düşman sınıfı ve Amiral Gemisi (Boss) savaşları
  - Hedef gezegene ateşli atmosfer girişi (plazma re-entry), bulut altı yaklaşım ve piste yumuşak iniş
  - Hangar gemi/kargo yükseltmeleri, taktik radar, hedef önleme nişangâhı ve otomatik bölüm kaydı
"""
# =============================================================================
# PROJE      : Samanyolu 3B — Gezegen Savaşı: Galaktik Kargo Seferi
# MODÜL      : gezegen_savasi.py — Ana 3B Oyun Döngüsü, FSM, Uçuş ve Otomatik Kilit Motoru
# GELİŞTİRİCİ: Sıla Nur Çetinol (Gezegen Savaşı Modülü Sorumlusu)
# KATMAN     : Controller (Oyun Fiziği, 5 Aşamalı Durum Makinesi, Yapay Zekâ ve Atış Kontrol)
#              & Frontend (Kokpit HUD, Taktik Radar, Bölüm Seçici ve Hangar Arayüzü)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) 5 Aşamalı Sonlu Durum Makinesi (Finite State Machine - FSM):
#      Oyunu ASAMA_MENU -> ASAMA_KALKIS -> ASAMA_SAVAS -> ASAMA_INIS -> ASAMA_SONUC
#      durumları arasında yükleme ekranı olmadan tek kesintisiz 3B sahnede yönetir.
#   2) Gerçekçi Gezegen Kalkışı ve İnişi:
#      - Kalkışta (_kalkis_guncelle): Pistten havalanır, iniş takımlarını katlar, bulutları
#        yararak gökyüzü shader'ındaki uzay_k değerini 0'dan 1'e çıkarıp yörüngeye oturur.
#      - İnişte (_inis_guncelle): Yörüngeden hedef gezegene dalarken parabolik Re-entry
#        plazma ısı kalkanını yakar, bulut altına inince iniş takımlarını açar ve fren
#        manevrasıyla (flare) hedef gezegenin pistine teker koyar.
#   3) Histerezisli Otomatik Hedef Kilitleme ve Gimbal Balistik Önleme:
#      - Düşman hızlarını düşürmeden 30. bölümde dahi akıcı savaşabilmek için yakına gelen
#        (<175m) veya nişangâh konisine giren düşmanlara otomatik kilitlenir ([OTO-KİLİT]).
#      - Ateş edildiğinde düşmanın hız vektöründen gelecekteki konumunu hesaplar (Velocity
#        Lead Prediction) ve plazma mermilerini havada hedefe yönlendirir.
# =============================================================================
import ctypes
import math
import os
import random
import sys
import time as pytime

from panda3d.core import loadPrcFileData


def _windows_dpi_ve_ekran():
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        try:
            u32 = ctypes.windll.user32
            w, h = int(u32.GetSystemMetrics(0)), int(u32.GetSystemMetrics(1))
            if w >= 800 and h >= 600:
                return w, h
        except Exception:
            pass
    return 1366, 768


EKRAN_W, EKRAN_H = _windows_dpi_ve_ekran()
if os.environ.get("GEZEGEN_SAVASI_TEST_COZ"):
    parca = os.environ["GEZEGEN_SAVASI_TEST_COZ"].split("x")
    EKRAN_W, EKRAN_H = int(parca[0]), int(parca[1])

loadPrcFileData("", f"win-size {EKRAN_W} {EKRAN_H}\nwin-origin 0 0\nundecorated 1")
loadPrcFileData("", "background-color 0.01 0.015 0.04 1\nframebuffer-multisample 1\nmultisamples 4\nsync-video true")
if os.environ.get("GEZEGEN_SAVASI_SESSIZ"):
    loadPrcFileData("", "audio-library-name null")

from ursina import Button, Entity, Mesh, Text, Ursina, Vec2, Vec3, application, camera, destroy, held_keys, mouse, time, window
from ursina.color import Color

import bolumler
import grafik_3b
from ses_efekt import SesYoneticisi


# =====================================================================
#  TEMA VE MODERN ARAYÜZ YARDIMCILARI
# =====================================================================
C_PANEL = Color(0.030, 0.044, 0.086, 0.92)
C_KART = Color(0.058, 0.084, 0.148, 0.92)
C_KENAR = Color(0.24, 0.50, 0.76, 0.40)
C_CYAN = Color(0.20, 0.82, 1.00, 1.0)
C_ALTIN = Color(0.98, 0.78, 0.28, 1.0)
C_YESIL = Color(0.22, 0.86, 0.56, 1.0)
C_KIRMIZI = Color(0.94, 0.24, 0.30, 1.0)
C_MOR = Color(0.72, 0.38, 1.00, 1.0)
C_METIN = Color(0.93, 0.96, 1.00, 1.0)
C_SOLUK = Color(0.60, 0.70, 0.84, 1.0)


def cam_kart(ebeveyn, w, h, vurgu=C_CYAN, z=0.5, collider=None):
    kw = {"collider": collider} if collider else {}
    bg = Entity(parent=ebeveyn, model="quad", color=C_PANEL, scale=(w, h), position=(0, 0, z), **kw)
    cz = z - 0.04
    if vurgu is not None:
        Entity(parent=ebeveyn, model="quad", color=vurgu, scale=(w, 0.0032), position=(0, h / 2 - 0.0016, cz))
    Entity(parent=ebeveyn, model="quad", color=C_KENAR, scale=(w, 0.0016), position=(0, -h / 2 + 0.0008, cz))
    Entity(parent=ebeveyn, model="quad", color=C_KENAR, scale=(0.0016, h), position=(-w / 2 + 0.0008, 0, cz))
    Entity(parent=ebeveyn, model="quad", color=C_KENAR, scale=(0.0016, h), position=(w / 2 - 0.0008, 0, cz))
    return bg


def dugme_yap(ebeveyn, metin, pos, olcek, renk=C_KART, yazi_boyut=0.78, yazi_renk=C_METIN, tikla=None):
    b = Button(
        parent=ebeveyn,
        text=metin,
        position=pos,
        scale=olcek,
        color=renk,
        text_size=yazi_boyut,
        highlight_scale=1.0,
        pressed_scale=1.0,
        radius=0.12,
        on_click=tikla,
    )
    b.highlight_color = Color(min(1, renk.r + 0.12), min(1, renk.g + 0.14), min(1, renk.b + 0.18), min(1, renk.a + 0.05))
    b.pressed_color = Color(max(0, renk.r - 0.05), max(0, renk.g - 0.05), max(0, renk.b - 0.05), renk.a)
    if b.text_entity:
        b.text_entity.color = yazi_renk
    return b


def sinirla(x, a, b):
    return max(a, min(b, x))


def yumusak_adim(t):
    t = sinirla(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# =====================================================================
#  ANA 3B UZAY SAVAŞI VE KARGO ESKORT OYUNU
# =====================================================================
class GezegenSavasiOyunu(Entity):
    ASAMA_MENU = "menu"
    ASAMA_KALKIS = "kalkis"
    ASAMA_SAVAS = "savas"
    ASAMA_INIS = "inis"
    ASAMA_SONUC = "sonuc"

    def __init__(self):
        super().__init__()
        self.tam_ekran = True
        self.kayit = bolumler.kayit_yukle()
        self.ses = SesYoneticisi(application.base)
        self.sun_dir = Vec3(0.45, 0.52, -0.72).normalized()

        self.asama = self.ASAMA_MENU
        self.duraklatildi = False
        self.birinci_sahis = False
        self.zaman_toplam = 0.0
        self.asama_t = 0.0
        self.sarsinti = 0.0

        # Sahne kökleri ve dinamik listeler
        self.sahne_kok = Entity()
        self.kalkis_yuzey = None
        self.hedef_yuzey = None
        self.kalkis_gezegen = None
        self.hedef_gezegen = None
        self.inis_halkasi = None
        self.gemi = None

        self.dusmanlar = []
        self.mermiler = []
        self.fuzeler = []
        self.asteroitler = []
        self.kapsuller = []
        self.efektler = []
        self.hiz_cizgileri = []

        # 360° Kesintisiz Atmosfer <-> Derin Uzay Gökyüzü Kubbesi
        self.gok_kubbe = Entity(
            model="sphere",
            scale=3800.0,
            shader=grafik_3b.shader_al("gok"),
            double_sided=True,
        )
        self.gok_kubbe.setShaderInput("zenit_col", Vec3(0.08, 0.28, 0.65))
        self.gok_kubbe.setShaderInput("ufuk_col", Vec3(0.45, 0.72, 0.95))
        self.gok_kubbe.setShaderInput("sun_dir", self.sun_dir)
        self.gok_kubbe.setShaderInput("uzay_k", 1.0)
        self.gok_kubbe.setShaderInput("zaman", 0.0)
        try:
            self.gok_kubbe.setBin("background", 10)
            self.gok_kubbe.setDepthWrite(False)
        except Exception:
            pass

        # Hız hissi veren uzay/atmosfer akış çizgileri
        R = random.Random(77)
        for _ in range(36):
            ang = R.uniform(0, 6.283)
            rad = R.uniform(7.0, 34.0)
            hc = Entity(
                model="cube",
                scale=(0.06, 0.06, 2.8),
                color=Color(0.65, 0.88, 1.0, 0.25),
                position=(math.cos(ang) * rad, math.sin(ang) * rad, R.uniform(10, 120)),
                unlit=True,
                enabled=False,
            )
            self.hiz_cizgileri.append([hc, math.cos(ang) * rad, math.sin(ang) * rad, R.uniform(12, 130)])

        # Aktif bölüm ve oyuncu istatistikleri
        self.bolum = bolumler.bolum_verisi(self.kayit["secili_bolum"])
        self._oyuncu_stat_hesapla()
        self.nisan_x = 0.0
        self.nisan_y = 0.0
        self.gemi_pitch = 0.0
        self.gemi_yaw = 0.0
        self.gemi_roll = 0.0
        self.tono_t = 0.0
        self.tono_yon = 1.0
        self.ates_cd = 0.0
        self.fuze_cd = 0.0
        self.emp_cd = 0.0
        self.kalkan_bekleme = 0.0
        self.gemi_flas = 0.0
        self.kilitli_hedef = None

        self._hud_kur()
        self._ana_menu_kur()
        self._bolum_secici_kur()
        self._sonuc_ve_hangar_kur()
        self._duraklat_menu_kur()

        self._menu_arkaplan_sahnesi_kur()
        self.ana_menuyu_ac()

    # =====================================================================
    #  YÜKSELTMELER VE İSTATİSTİKLER
    # =====================================================================
    def _oyuncu_stat_hesapla(self):
        y = self.kayit["yukseltmeler"]
        self.maks_zirh = 140.0 + (y["zirh"] - 1) * 32.0
        self.maks_kargo = 150.0 + (y["zirh"] - 1) * 35.0
        self.maks_kalkan = 100.0 + (y["kalkan"] - 1) * 28.0
        self.kalkan_yenileme = 11.0 + (y["kalkan"] - 1) * 2.8
        self.lazer_hasar = 20.0 + (y["silah"] - 1) * 6.5
        self.lazer_aralik = max(0.085, 0.155 - (y["silah"] - 1) * 0.007)
        self.fuze_hasar = 95.0 + (y["silah"] - 1) * 24.0
        self.maks_fuze = 4 + (y["motor"] - 1) // 2 + 1
        self.baz_hiz = 54.0 + (y["motor"] - 1) * 3.5

        self.zirh = self.maks_zirh
        self.kargo_hp = self.maks_kargo
        self.kalkan = self.maks_kalkan
        self.fuze_adet = self.maks_fuze
        self.fuze_dolum_t = 0.0

    # =====================================================================
    #  ARAYÜZ (HUD, RADAR, ANA MENÜ, BÖLÜM SEÇİCİ, HANGAR)
    # =====================================================================
    def _hud_kur(self):
        ar = max(1.3, float(window.aspect_ratio))
        sol = -ar / 2.0
        sag = ar / 2.0

        self.hud = Entity(parent=camera.ui, enabled=False)

        # 1) Sol Üst Durum & Kargo Bütünlüğü Kartı
        self.sol_kart = Entity(parent=self.hud, position=(sol + 0.225, 0.375, 0))
        cam_kart(self.sol_kart, 0.41, 0.21, vurgu=C_CYAN, z=0.5)
        self.txt_bolum = Text(parent=self.sol_kart, text="BÖLÜM 1 / 30", position=(-0.188, 0.088), scale=0.80, color=C_ALTIN)
        self.txt_rota = Text(parent=self.sol_kart, text="Dünya -> Ay Üssü", position=(-0.188, 0.058), scale=0.64, color=C_METIN)

        self.bar_kalkan = self._bar_satiri(self.sol_kart, "Kalkan", 0.015, C_CYAN)
        self.bar_zirh = self._bar_satiri(self.sol_kart, "Gemi Zırhı", -0.028, C_YESIL)
        self.bar_kargo = self._bar_satiri(self.sol_kart, "Kargo", -0.071, C_ALTIN)

        # 2) Üst Orta Rota İlerleme ve Boss Kartı
        self.ust_kart = Entity(parent=self.hud, position=(0.0, 0.435, 0))
        cam_kart(self.ust_kart, 0.56, 0.088, vurgu=C_ALTIN, z=0.5)
        self.txt_ilerleme = Text(parent=self.ust_kart, text="ROTA İLERLEMESİ: %0", origin=(0, 0),
                                 position=(0, 0.020), scale=0.68, color=C_METIN)
        Entity(parent=self.ust_kart, model="quad", color=Color(0.08, 0.12, 0.20, 0.95),
               scale=(0.50, 0.015), origin=(-0.5, 0), position=(-0.25, -0.014, 0.1))
        self.bar_rota = Entity(parent=self.ust_kart, model="quad", color=C_ALTIN,
                               scale=(0.01, 0.015), origin=(-0.5, 0), position=(-0.25, -0.014, 0.05))

        # Boss Sağlık Barı (yalnızca Boss sahnedeyken görünür)
        self.boss_kart = Entity(parent=self.hud, position=(0.0, 0.340, 0), enabled=False)
        cam_kart(self.boss_kart, 0.56, 0.074, vurgu=C_KIRMIZI, z=0.5)
        self.txt_boss = Text(parent=self.boss_kart, text="BOSS", origin=(0, 0),
                             position=(0, 0.016), scale=0.68, color=C_KIRMIZI)
        Entity(parent=self.boss_kart, model="quad", color=Color(0.10, 0.06, 0.08, 0.95),
               scale=(0.50, 0.015), origin=(-0.5, 0), position=(-0.25, -0.014, 0.1))
        self.bar_boss = Entity(parent=self.boss_kart, model="quad", color=C_KIRMIZI,
                               scale=(0.50, 0.015), origin=(-0.5, 0), position=(-0.25, -0.014, 0.05))

        # 3) Sağ Üst Taktik Sensör Radarı & Cephane Kartı
        self.sag_kart = Entity(parent=self.hud, position=(sag - 0.175, 0.335, 0))
        cam_kart(self.sag_kart, 0.31, 0.29, vurgu=C_CYAN, z=0.5)
        Text(parent=self.sag_kart, text="TAKTİK SENSÖR RADARI", origin=(0, 0),
             position=(0, 0.122), scale=0.62, color=C_CYAN)
        self.radar_daire = Entity(parent=self.sag_kart, model="circle", color=Color(0.04, 0.09, 0.16, 0.92),
                                  scale=0.145, position=(0, 0.025, 0.1))
        cember_v = [Vec3(math.cos(i / 48 * 6.283) * 0.073, math.sin(i / 48 * 6.283) * 0.073, 0) for i in range(49)]
        Entity(parent=self.sag_kart, model=Mesh(vertices=cember_v, mode="line", thickness=1.5),
               color=C_KENAR, position=(0, 0.025, 0.05))
        Entity(parent=self.sag_kart, model="circle", color=C_CYAN, scale=0.009, position=(0, 0.025, 0.02))
        self.radar_noktalar = [
            Entity(parent=self.sag_kart, model="circle", scale=0.008, color=C_KIRMIZI, enabled=False, z=0.01)
            for _ in range(22)
        ]
        self.txt_cephane = Text(parent=self.sag_kart, text="Füze: 5/5 | EMP (E): Hazır", origin=(0, 0),
                                position=(0, -0.078), scale=0.62, color=C_ALTIN)
        self.txt_kredi_hud = Text(parent=self.sag_kart, text="Kredi: 0 | Kamera: 3. Şahıs (V)", origin=(0, 0),
                                  position=(0, -0.112), scale=0.58, color=C_SOLUK)

        # 4) Uçuş Nişangâhı ve Otomatik Gimbal Hedef Kilit Göstergesi
        self.nisangah = Entity(parent=self.hud, position=(0, 0, -0.1))
        halka_v = [Vec3(math.cos(i / 32 * 6.283) * 0.024, math.sin(i / 32 * 6.283) * 0.024, 0) for i in range(33)]
        dis_halka_v = [Vec3(math.cos(i / 40 * 6.283) * 0.068, math.sin(i / 40 * 6.283) * 0.068, 0) for i in range(41)]
        self.nisan_halka = Entity(parent=self.nisangah, model=Mesh(vertices=halka_v, mode="line", thickness=1.8), color=C_CYAN)
        self.nisan_koni = Entity(parent=self.nisangah, model=Mesh(vertices=dis_halka_v, mode="line", thickness=1.0),
                                 color=Color(0.20, 0.82, 1.0, 0.28))
        Entity(parent=self.nisangah, model="circle", scale=0.004, color=C_ALTIN)

        # Nişangâhtan kilitli düşmana uzanan Gimbal Atış Kontrol Hattı
        self.kilit_cizgi = Entity(parent=self.hud, model="quad", color=Color(0.22, 0.95, 0.62, 0.45),
                                  scale=(0.01, 0.0022), enabled=False, z=-0.12)

        elmas_v = [Vec3(0, 0.028, 0), Vec3(0.028, 0, 0), Vec3(0, -0.028, 0), Vec3(-0.028, 0, 0), Vec3(0, 0.028, 0)]
        ic_elmas_v = [Vec3(0, 0.018, 0), Vec3(0.018, 0, 0), Vec3(0, -0.018, 0), Vec3(-0.018, 0, 0), Vec3(0, 0.018, 0)]
        self.kilit_kutu = Entity(parent=self.hud, enabled=False, z=-0.15)
        self.kilit_dis = Entity(parent=self.kilit_kutu, model=Mesh(vertices=elmas_v, mode="line", thickness=2.2), color=C_YESIL)
        self.kilit_ic = Entity(parent=self.kilit_kutu, model=Mesh(vertices=ic_elmas_v, mode="line", thickness=1.4), color=C_ALTIN)
        self.txt_kilit = Text(parent=self.kilit_kutu, text="", origin=(0, 0), position=(0, 0.042), scale=0.58, color=C_YESIL)

        # 5) Alt Sinematik Durum / İkaz Bandı
        self.alt_bant = Entity(parent=self.hud, position=(0, -0.432, 0))
        cam_kart(self.alt_bant, 0.96, 0.072, vurgu=None, z=0.5)
        self.txt_durum = Text(parent=self.alt_bant, text=" ", origin=(0, 0), position=(0, 0.012), scale=0.72, color=C_ALTIN)
        self.txt_ipucu = Text(
            parent=self.alt_bant,
            text="Oto-Kilit Aktif | Sol Tık: Kilitli Lazer | Sağ Tık/F: Füze | Q: Hedef Değiştir | Shift: Turbo | Space: Tono | E: EMP",
            origin=(0, 0), position=(0, -0.016), scale=0.54, color=C_SOLUK,
        )

    def _bar_satiri(self, ebeveyn, etiket, y, renk):
        Text(parent=ebeveyn, text=etiket, position=(-0.188, y + 0.010), scale=0.60, color=C_SOLUK)
        Entity(parent=ebeveyn, model="quad", color=Color(0.08, 0.11, 0.18, 0.95),
               scale=(0.21, 0.014), origin=(-0.5, 0), position=(-0.055, y, 0.1))
        dolu = Entity(parent=ebeveyn, model="quad", color=renk,
                      scale=(0.21, 0.014), origin=(-0.5, 0), position=(-0.055, y, 0.05))
        yazi = Text(parent=ebeveyn, text="100%", position=(0.160, y + 0.009), scale=0.56, color=renk)
        return (dolu, yazi)

    def _ana_menu_kur(self):
        self.menu_ui = Entity(parent=camera.ui, enabled=False, z=-1)
        kart = Entity(parent=self.menu_ui, position=(-0.32, 0.02, 0))
        cam_kart(kart, 0.62, 0.76, vurgu=C_CYAN, z=0.6)

        Text(parent=kart, text="SAMANYOLU 3B", position=(-0.27, 0.325), scale=1.42, color=C_CYAN)
        Text(parent=kart, text="GEZEGEN SAVAŞI: GALAKTİK KARGO SEFERİ", position=(-0.27, 0.268), scale=0.72, color=C_ALTIN)
        self.txt_menu_ozet = Text(
            parent=kart,
            text="",
            position=(-0.27, 0.210),
            scale=0.64,
            color=C_METIN,
        )

        self.btn_devam = dugme_yap(
            kart, "Seferi Sürdür (Bölüm 1 / 30)", (0, 0.055), (0.52, 0.052),
            renk=Color(0.12, 0.48, 0.36, 0.96), yazi_boyut=0.84, tikla=self.secili_bolumu_baslat,
        )
        dugme_yap(
            kart, "Bölüm Seç (1 - 30 Rota Haritası)", (0, -0.015), (0.52, 0.048),
            renk=Color(0.14, 0.34, 0.56, 0.96), yazi_boyut=0.80, tikla=self.bolum_secici_ac,
        )
        dugme_yap(
            kart, "Hangar & Gemi Yükseltmeleri", (0, -0.082), (0.52, 0.048),
            renk=Color(0.28, 0.22, 0.48, 0.96), yazi_boyut=0.80, tikla=lambda: self.sonuc_ekrani_ac(sadece_hangar=True),
        )
        dugme_yap(
            kart, "Yeni Sefer Başlat (Bölüm 1'den)", (0, -0.149), (0.52, 0.046),
            renk=C_KART, yazi_boyut=0.76, tikla=self.yeni_sefer_baslat,
        )
        dugme_yap(
            kart, "Çıkış", (0, -0.216), (0.52, 0.044),
            renk=Color(0.52, 0.16, 0.20, 0.95), yazi_boyut=0.78, tikla=application.quit,
        )
        Text(
            parent=kart,
            text="Görev: Kuantum Koloni Çekirdeğini Dünya'dan alıp 30 gezegen durağı boyunca\ndüşman pusularını ve Amiral Gemilerini yararak Kepler-442 Başkentine ulaştırın.",
            position=(-0.27, -0.282), scale=0.58, color=C_SOLUK,
        )

    def _bolum_secici_kur(self):
        self.secici_ui = Entity(parent=camera.ui, enabled=False, z=-1.5)
        cam_kart(self.secici_ui, 1.18, 0.82, vurgu=C_ALTIN, z=0.6, collider="box")
        Text(parent=self.secici_ui, text="GALAKTİK KARGO ROTASI — 30 BÖLÜM SEÇİMİ",
             position=(-0.55, 0.372), scale=0.92, color=C_ALTIN)
        self.bolum_butonlari = []
        for idx in range(30):
            b_no = idx + 1
            satir = idx // 5
            sutun = idx % 5
            bx = -0.44 + sutun * 0.22
            by = 0.245 - satir * 0.092
            bv = bolumler.bolum_verisi(b_no)
            etiket = f"{b_no}. {bv['hedef']['ad'][:13]}" + (" [BOSS]" if bv["boss"] else "")
            btn = dugme_yap(
                self.secici_ui, etiket, (bx, by), (0.205, 0.072),
                renk=C_KART, yazi_boyut=0.62,
                tikla=lambda n=b_no: self._bolum_sec_ve_baslat(n),
            )
            self.bolum_butonlari.append((b_no, btn, bv))

        dugme_yap(self.secici_ui, "Geri Dön", (0, -0.345), (0.24, 0.048),
                  renk=C_KART, yazi_boyut=0.80, tikla=self.ana_menuyu_ac)

    def _sonuc_ve_hangar_kur(self):
        self.sonuc_ui = Entity(parent=camera.ui, enabled=False, z=-1.5)
        cam_kart(self.sonuc_ui, 1.06, 0.80, vurgu=C_YESIL, z=0.6, collider="box")
        self.txt_sonuc_baslik = Text(parent=self.sonuc_ui, text="BÖLÜM TAMAMLANDI",
                                     position=(-0.49, 0.358), scale=1.05, color=C_YESIL)
        self.txt_sonuc_aciklama = Text(parent=self.sonuc_ui, text="",
                                       position=(-0.49, 0.285), scale=0.68, color=C_METIN)
        self.txt_hangar_kredi = Text(parent=self.sonuc_ui, text="Kredi: 0",
                                     position=(-0.49, 0.165), scale=0.82, color=C_ALTIN)

        self.yukselt_satirlari = {}
        alanlar = [
            ("zirh",   "Gövde & Kargo Zırhı",   "Gemi ve kargo dayanıklılığını artırır",  0.095),
            ("silah",  "Plazma Lazer & Füze",   "Lazer hasarını, atış hızını ve füzeyi güçlendirir", 0.015),
            ("kalkan", "Kuantum Enerji Kalkanı","Kalkan kapasitesini ve yenilenme hızını artırır",   -0.065),
            ("motor",  "İyon Motoru & Cephane", "Uçuş hızını ve maksimum füze sayısını artırır",     -0.145),
        ]
        for kod, ad, aciklama, sy in alanlar:
            Text(parent=self.sonuc_ui, text=ad, position=(-0.49, sy + 0.016), scale=0.72, color=C_CYAN)
            Text(parent=self.sonuc_ui, text=aciklama, position=(-0.49, sy - 0.012), scale=0.56, color=C_SOLUK)
            lbl = Text(parent=self.sonuc_ui, text="Sv. 1/10", position=(0.06, sy + 0.005), scale=0.70, color=C_ALTIN)
            btn = dugme_yap(
                self.sonuc_ui, "Yükselt (110 Kr)", (0.34, sy), (0.26, 0.052),
                renk=Color(0.14, 0.42, 0.56, 0.96), yazi_boyut=0.68,
                tikla=lambda k=kod: self.yukseltme_satin_al(k),
            )
            self.yukselt_satirlari[kod] = (lbl, btn)

        self.btn_sonraki = dugme_yap(
            self.sonuc_ui, "Sonraki Bölüme Kalkış Yap", (-0.17, -0.315), (0.38, 0.056),
            renk=Color(0.14, 0.52, 0.38, 0.96), yazi_boyut=0.82, tikla=self.sonraki_bolume_gec,
        )
        dugme_yap(
            self.sonuc_ui, "Ana Menü", (0.24, -0.315), (0.24, 0.056),
            renk=C_KART, yazi_boyut=0.80, tikla=self.ana_menuyu_ac,
        )

    def _duraklat_menu_kur(self):
        self.duraklat_ui = Entity(parent=camera.ui, enabled=False, z=-1.8)
        cam_kart(self.duraklat_ui, 0.50, 0.46, vurgu=C_CYAN, z=0.5, collider="box")
        Text(parent=self.duraklat_ui, text="OYUN DURAKLATILDI", origin=(0, 0),
             position=(0, 0.165), scale=0.92, color=C_CYAN)
        dugme_yap(self.duraklat_ui, "Devam Et (ESC)", (0, 0.070), (0.38, 0.050),
                  renk=Color(0.14, 0.48, 0.36, 0.96), tikla=self.duraklat_degistir)
        dugme_yap(self.duraklat_ui, "Bölümü Yeniden Başlat", (0, 0.002), (0.38, 0.048),
                  renk=Color(0.16, 0.36, 0.56, 0.96), tikla=self.secili_bolumu_baslat)
        dugme_yap(self.duraklat_ui, "Ana Menüye Dön", (0, -0.066), (0.38, 0.048),
                  renk=C_KART, tikla=self.ana_menuyu_ac)
        dugme_yap(self.duraklat_ui, "Masaüstüne Çık", (0, -0.134), (0.38, 0.046),
                  renk=Color(0.52, 0.16, 0.20, 0.95), tikla=application.quit)

    # =====================================================================
    #  SAHNE TEMİZLEME VE KURULUM (MENU / KALKIŞ / SAVAŞ / İNİŞ)
    # =====================================================================
    def _sahneyi_temizle(self):
        for lst in (self.dusmanlar, self.mermiler, self.fuzeler, self.asteroitler, self.kapsuller, self.efektler):
            for o in lst:
                ent = o["ent"] if isinstance(o, dict) else o
                if ent:
                    destroy(ent)
            lst.clear()
        for hc, *_ in self.hiz_cizgileri:
            hc.enabled = False
        for attr in ("kalkis_yuzey", "hedef_yuzey", "kalkis_gezegen", "hedef_gezegen", "inis_halkasi", "gemi"):
            obj = getattr(self, attr, None)
            if obj is not None:
                destroy(obj)
                setattr(self, attr, None)

    def _menu_arkaplan_sahnesi_kur(self):
        self._sahneyi_temizle()
        bv = bolumler.bolum_verisi(self.kayit["secili_bolum"])
        self.gok_kubbe.setShaderInput("uzay_k", 1.0)
        self.kalkis_gezegen = grafik_3b.gezegen_3b_kur(self.sahne_kok, bv["hedef"], 22.0, Vec3(24, -4, 62), self.sun_dir)
        self.gemi = grafik_3b.oyuncu_gemisi_kur(self.sahne_kok, self.sun_dir)
        self.gemi.inis_kok.enabled = False
        self.gemi.position = Vec3(8.5, -1.5, 16.0)
        self.gemi.rotation = Vec3(-8, -28, 12)
        camera.position = Vec3(0, 0, 0)
        camera.rotation = Vec3(0, 0, 0)
        camera.fov = 68

    def ana_menuyu_ac(self):
        self.duraklatildi = False
        self.asama = self.ASAMA_MENU
        self.hud.enabled = False
        self.secici_ui.enabled = False
        self.sonuc_ui.enabled = False
        self.duraklat_ui.enabled = False
        self._menu_arkaplan_sahnesi_kur()

        b_no = self.kayit["secili_bolum"]
        bv = bolumler.bolum_verisi(b_no)
        self.btn_devam.text = f"Seferi Başlat: Bölüm {b_no}/30 ({bv['kalkis']['ad']} -> {bv['hedef']['ad']})"
        self.txt_menu_ozet.text = (
            f"Açık Bölüm: {self.kayit['acik_bolum']} / 30  |  Kredi: {self.kayit['kredi']}  |  Toplam Skor: {self.kayit['skor']}\n"
            f"Aktif Sektör: {bv['sektor']}"
        )
        self.menu_ui.enabled = True

    def bolum_secici_ac(self):
        self.menu_ui.enabled = False
        acik = self.kayit["acik_bolum"]
        for b_no, btn, bv in self.bolum_butonlari:
            kilitsiz = (b_no <= acik)
            if kilitsiz:
                renk = Color(0.45, 0.16, 0.22, 0.96) if bv["boss"] else Color(0.12, 0.28, 0.46, 0.96)
                if b_no == self.kayit["secili_bolum"]:
                    renk = Color(0.16, 0.52, 0.38, 0.98)
                btn.color = renk
                btn.text = f"{b_no}. {bv['hedef']['ad'][:13]}" + (" [BOSS]" if bv["boss"] else "")
            else:
                btn.color = Color(0.06, 0.08, 0.13, 0.75)
                btn.text = f"{b_no}. KİLİTLİ"
            btn.highlight_color = btn.color
        self.secici_ui.enabled = True

    def _bolum_sec_ve_baslat(self, b_no):
        if b_no > self.kayit["acik_bolum"]:
            return
        self.kayit["secili_bolum"] = b_no
        bolumler.kayit_sakla(self.kayit)
        self.secili_bolumu_baslat()

    def yeni_sefer_baslat(self):
        self.kayit["secili_bolum"] = 1
        bolumler.kayit_sakla(self.kayit)
        self.secili_bolumu_baslat()

    # =====================================================================
    #  AŞAMA 1: GEZEGENDEN GERÇEKÇİ KALKIŞ — GELİŞTİRİCİ: SILA NUR ÇETİNOL
    #  NASIL ÇALIŞIR?:
    #    - 6,6 saniyelik 3 fazlı fiziksel sekans:
    #      Faz 1 (0 - 1.5 sn): Pistte tam güç itici ateşleme, kamera sarsıntısı ve yükseliş.
    #      Faz 2 (1.5 - 4.5 sn): İniş takımlarının gövde içine katlanması, 3B bulutların
    #        içinden stratosfere tırmanış, atmosferin incelip uzay yıldızlarının belirmesi.
    #      Faz 3 (4.5 - 6.6 sn): Yörünge düzlemine hizalanma ve savaş koridoruna geçiş.
    # =====================================================================
    #  AŞAMA 1: GEZEGENDEN GERÇEKÇİ KALKIŞ & ATMOSFERDEN UZAYA ÇIKIŞ
    # =====================================================================
    def secili_bolumu_baslat(self):
        self.duraklatildi = False
        self.menu_ui.enabled = False
        self.secici_ui.enabled = False
        self.sonuc_ui.enabled = False
        self.duraklat_ui.enabled = False

        self._sahneyi_temizle()
        self.bolum = bolumler.bolum_verisi(self.kayit["secili_bolum"])
        self._oyuncu_stat_hesapla()

        # Kalkış gezegeninin 3B yüzeyi, üssü, bulutları ve atmosfer gökyüzü
        kv = self.bolum["kalkis"]
        hv = self.bolum["hedef"]
        self.gok_kubbe.setShaderInput("zenit_col", Vec3(*kv["zenit"]))
        self.gok_kubbe.setShaderInput("ufuk_col", Vec3(*kv["ufuk"]))
        self.gok_kubbe.setShaderInput("uzay_k", 0.0)

        self.kalkis_yuzey = grafik_3b.uzay_ussu_ve_yuzey_kur(self.sahne_kok, kv, self.sun_dir)
        self.kalkis_gezegen = grafik_3b.gezegen_3b_kur(
            self.sahne_kok, kv, 105.0, Vec3(0, -145, -180), self.sun_dir
        )
        self.kalkis_gezegen.enabled = False

        self.hedef_gezegen = grafik_3b.gezegen_3b_kur(
            self.sahne_kok, hv, 130.0, Vec3(0, 0, self.bolum["mesafe"] + 210.0), self.sun_dir
        )
        self.hedef_gezegen.enabled = False

        # Hedef gezegen atmosfer giriş koridoru halkası
        halka_v = [Vec3(math.cos(i / 48 * 6.283) * 24.0, math.sin(i / 48 * 6.283) * 24.0, 0) for i in range(49)]
        self.inis_halkasi = Entity(
            parent=self.sahne_kok,
            model=Mesh(vertices=halka_v, mode="line", thickness=3.0),
            color=C_YESIL,
            position=(0, 0, self.bolum["mesafe"] - 10.0),
            enabled=False,
        )

        # Oyuncu Kargo Savaş Kruvazörü fırlatma pistinde hazır!
        self.gemi = grafik_3b.oyuncu_gemisi_kur(self.sahne_kok, self.sun_dir)
        self.gemi.position = Vec3(0.0, 2.25, 0.0)
        self.gemi.rotation = Vec3(0.0, 0.0, 0.0)
        self.gemi.inis_kok.enabled = True
        self.gemi.reentry_ent.enabled = False

        # Koridor asteroitlerini hazırla (uzaya çıkınca görünür)
        self._asteroit_kusagi_kur()

        # Dalga ve savaş durumları
        self.dalga_idx = 0
        self.boss_dogdu = False
        self.koridor_z = 0.0
        self.nisan_x = self.nisan_y = 0.0
        self.gemi_pitch = self.gemi_yaw = self.gemi_roll = 0.0
        self.tono_t = 0.0
        self.ates_cd = self.fuze_cd = self.emp_cd = 0.0
        self.kilitli_hedef = None

        self.asama = self.ASAMA_KALKIS
        self.asama_t = 0.0
        self.hud.enabled = True
        self.boss_kart.enabled = False
        self.txt_bolum.text = f"BÖLÜM {self.bolum['no']} / 30"
        self.txt_rota.text = f"{kv['ad']} -> {hv['ad']}"
        self.txt_durum.text = f"KALKIŞ PROSEDÜRÜ: {kv['ad'].upper()} ÜSSÜNDEN YÖRÜNGEYE ÇIKILIYOR... ([Tab]: Geç)"
        self.txt_durum.color = C_CYAN
        self.ses.cal("itici", 0.65, 0.95)
        self._hud_guncelle()
        self._kalkis_guncelle(0.0)

    def _asteroit_kusagi_kur(self):
        R = random.Random(self.bolum["no"] * 197 + 13)
        mes = self.bolum["mesafe"]
        for i in range(self.bolum["asteroit"]):
            az = R.uniform(140.0, mes - 95.0)
            ax = R.uniform(-110.0, 110.0)
            ay = R.uniform(-65.0, 65.0)
            # Tam merkez kalkış ekseninde ilk 200m'de engel olmasın
            if az < 220.0 and math.hypot(ax, ay) < 20.0:
                ax += 28.0
            sc = R.uniform(2.4, 7.2)
            ent = grafik_3b.asteroit_kur(self.sahne_kok, sc, self.sun_dir, varyant=i)
            ent.position = Vec3(ax, ay, az)
            ent.rotation = Vec3(R.uniform(0, 360), R.uniform(0, 360), R.uniform(0, 360))
            ent.enabled = False
            self.asteroitler.append({
                "ent": ent,
                "r": sc * 1.05,
                "hp": sc * 18.0,
                "rot_hiz": Vec3(R.uniform(-28, 28), R.uniform(-28, 28), R.uniform(-18, 18)),
            })

    def _kalkis_guncelle(self, dt):
        self.asama_t += dt
        t = self.asama_t
        SURE = 6.6

        if t < 1.5:
            # 1) Pist üzerinde itici ateşleme ve dikey yükselme (Liftoff)
            u = yumusak_adim(t / 1.5)
            self.gemi.position = Vec3(0.0, 2.25 + u * 16.0, u * 18.0)
            self.gemi.rotation = Vec3(-u * 36.0, 0.0, 0.0)
            self.sarsinti = 0.22 * u
            alev_boy = 1.1 + u * 1.1
        elif t < 4.5:
            # 2) İniş takımları katlanır, gemi bulut tabakalarını yararak stratosfere tırmanır
            u = (t - 1.5) / 3.0
            eu = yumusak_adim(u)
            if self.gemi.inis_kok.enabled and u > 0.18:
                self.gemi.inis_kok.enabled = False
            yuk = 18.25 + u * 285.0
            ileri = 18.0 + u * 210.0
            self.gemi.position = Vec3(0.0, yuk, ileri)
            self.gemi.rotation = Vec3(-36.0 + eu * 12.0, 0.0, math.sin(t * 2.5) * 3.0)
            uzay_gecis = yumusak_adim(max(0.0, (u - 0.10) / 0.90)) * 0.90
            self.gok_kubbe.setShaderInput("uzay_k", uzay_gecis)
            self.kalkis_yuzey.arazi.setShaderInput("gorunurluk", max(0.0, 1.0 - u * 1.25))
            self.sarsinti = 0.25 * (1.0 - u * 0.5)
            alev_boy = 2.3
            if u > 0.45 and not self.kalkis_gezegen.enabled:
                self.kalkis_gezegen.enabled = True
                self.hedef_gezegen.enabled = True
            if self.kalkis_gezegen.enabled:
                self.kalkis_gezegen.position = Vec3(-35.0, yuk - 220.0 - u * 70.0, ileri - 210.0)
        else:
            # 3) Yörüngeye oturma ve uzay savaş koridoruna hizalanma
            u = min(1.0, (t - 4.5) / (SURE - 4.5))
            eu = yumusak_adim(u)
            self.kalkis_yuzey.enabled = False
            self.kalkis_gezegen.enabled = True
            self.hedef_gezegen.enabled = True
            self.gok_kubbe.setShaderInput("uzay_k", 0.90 + 0.10 * eu)

            # Koordinat sistemini yörünge koridoru merkezine (y -> 0, z -> 30) yumuşakça oturt
            y_simdi = (1.0 - eu) * 303.0
            z_simdi = (1.0 - eu) * 228.0 + eu * 25.0
            self.gemi.position = Vec3(0.0, y_simdi, z_simdi)
            self.gemi.rotation = Vec3(-24.0 * (1.0 - eu), 0.0, 0.0)
            self.kalkis_gezegen.position = Vec3(-42.0, y_simdi - 165.0, z_simdi - 245.0)
            alev_boy = 1.8

        for ae in self.gemi.alevler:
            ae.scale_z = alev_boy * (0.9 + 0.18 * math.sin(self.zaman_toplam * 38.0))

        # Sinematik Kalkış Kamerası (pist, kuleler, gemi ve ufuk sıradağları net kadrajda)
        gp = self.gemi.position
        yan = max(0.0, 1.0 - t / 3.0) * 12.5
        yuk_kam = 6.2 if t < 1.8 else 4.5
        kam_hedef = gp + Vec3(yan, yuk_kam, -18.5)
        camera.position = kam_hedef + self._sarsinti_ofset()
        camera.look_at(gp + Vec3(0, 0.4, 8.5))
        camera.fov = 68.0 + min(10.0, t * 1.6)

        if t >= SURE:
            self._uzay_savasina_gec()

    def _uzay_savasina_gec(self):
        if self.kalkis_yuzey:
            self.kalkis_yuzey.enabled = False
        self.gemi.inis_kok.enabled = False
        self.gemi.position = Vec3(0.0, 0.0, 30.0)
        self.gemi.rotation = Vec3(0.0, 0.0, 0.0)
        self.koridor_z = 30.0
        self.kalkis_gezegen.enabled = True
        self.kalkis_gezegen.position = Vec3(-48.0, -145.0, -230.0)
        self.hedef_gezegen.enabled = True
        self.gok_kubbe.setShaderInput("uzay_k", 1.0)
        for ast in self.asteroitler:
            ast["ent"].enabled = True
        for hc, *_ in self.hiz_cizgileri:
            hc.enabled = True
        self.asama = self.ASAMA_SAVAS
        self.asama_t = 0.0
        self.sarsinti = 0.0
        self._sonraki_dalgayi_kontrol_et(zorla=True)

    # =====================================================================
    #  AŞAMA 2: 3B UZAY KORİDORU, KARGO SAVUNMASI VE DÜŞMAN FİLOLARI
    # =====================================================================
    def _sonraki_dalgayi_kontrol_et(self, zorla=False):
        if self.dusmanlar:
            return
        mes = self.bolum["mesafe"]
        oran = self.gemi.z / mes
        dalgalar = self.bolum["dalgalar"]

        if self.dalga_idx < len(dalgalar):
            esik = 0.02 + self.dalga_idx * (0.62 / max(1, len(dalgalar)))
            if zorla or oran >= esik:
                d_veri = dalgalar[self.dalga_idx]
                self.dalga_idx += 1
                self._dalga_uret(d_veri, self.dalga_idx, len(dalgalar))
                return

        if self.bolum["boss"] and not self.boss_dogdu and (zorla or oran >= 0.72):
            self.boss_dogdu = True
            self._boss_uret(self.bolum["boss"])

    def _dalga_uret(self, d_veri, no, toplam):
        R = random.Random(int(self.zaman_toplam * 100) + self.bolum["no"] * 31 + no)
        gz = self.gemi.z
        zorluk = self.bolum["zorluk"]
        hasar_k = 1.0 + (self.bolum["no"] - 1) * 0.055
        liste = (
            [("scout", 44 * zorluk, 0, 13 * hasar_k, 56.0, 2.2)] * d_veri["scout"]
            + [("interceptor", 62 * zorluk, 0, 16 * hasar_k, 68.0, 2.5)] * d_veri["interceptor"]
            + [("bomber", 105 * zorluk, 0, 21 * hasar_k, 44.0, 3.1)] * d_veri["bomber"]
            + [("cruiser", 165 * zorluk, 95 * zorluk, 19 * hasar_k, 34.0, 4.6)] * d_veri["cruiser"]
        )
        for idx, (tip, hp, kalkan, hasar, hiz, yaricap) in enumerate(liste):
            aci = idx * (2.0 * math.pi / max(1, len(liste))) + R.uniform(-0.3, 0.3)
            rad = R.uniform(26.0, 68.0)
            uzak_z = gz + R.uniform(155.0, 245.0) + idx * 12.0
            ent = grafik_3b.dusman_gemisi_kur(self.sahne_kok, tip, self.sun_dir)
            ent.position = Vec3(math.cos(aci) * rad, math.sin(aci) * rad * 0.65, uzak_z)
            ent.rotation_y = 180.0
            self.dusmanlar.append({
                "ent": ent, "tip": tip, "ad": tip.upper(),
                "hp": hp, "maks_hp": hp, "kalkan": kalkan, "maks_kalkan": kalkan,
                "hasar": hasar, "hiz": hiz, "r": yaricap,
                "vel": Vec3(0, 0, 0),
                "ates_t": R.uniform(0.6, 2.2), "fuze_t": R.uniform(2.5, 5.0),
                "faz": R.uniform(0, 6.28), "flas": 0.0, "boss_mu": False,
            })

        patron_not = " (Öncü Filo)" if self.bolum["boss"] else ""
        self.txt_durum.text = f"ALARM: DÜŞMAN SALDIRI DALGASI {no}/{toplam}{patron_not} — KARGOYU KORUYUN!"
        self.txt_durum.color = C_KIRMIZI

    def _boss_uret(self, b_veri):
        gz = self.gemi.z
        ent = grafik_3b.dusman_gemisi_kur(self.sahne_kok, "boss", self.sun_dir)
        ent.position = Vec3(0.0, 8.0, gz + 230.0)
        ent.rotation_y = 180.0
        self.dusmanlar.append({
            "ent": ent, "tip": "boss", "ad": b_veri["ad"],
            "hp": float(b_veri["hp"]), "maks_hp": float(b_veri["hp"]),
            "kalkan": float(b_veri["kalkan"]), "maks_kalkan": float(b_veri["kalkan"]),
            "hasar": 20.0 + b_veri["seviye"] * 4.0,
            "hiz": 30.0, "r": 8.5,
            "vel": Vec3(0, 0, 0),
            "ates_t": 1.2, "fuze_t": 3.2, "eskort_t": 11.0,
            "faz": 0.0, "flas": 0.0, "boss_mu": True,
        })
        # Yan eskortlar
        self._dalga_uret(
            {"scout": b_veri["eskort_scout"], "interceptor": b_veri["eskort_inter"], "bomber": 0, "cruiser": 0},
            1, 1,
        )
        self.boss_kart.enabled = True
        self.txt_boss.text = b_veri["ad"]
        self.txt_durum.text = f"UYARI: {b_veri['ad']} SAVAŞ ALANINA GİRDİ!"
        self.txt_durum.color = C_KIRMIZI
        self.ses.cal("itici", 0.7, 0.65)

    def _savas_guncelle(self, dt):
        # 1) Oyuncu uçuş ve yönlendirme kontrolü
        mx = sinirla(mouse.x * 1.45, -0.55, 0.55)
        my = sinirla(mouse.y * 1.55, -0.42, 0.42)
        ok_x = (1.0 if held_keys["right arrow"] else 0.0) - (1.0 if held_keys["left arrow"] else 0.0)
        ok_y = (1.0 if held_keys["up arrow"] else 0.0) - (1.0 if held_keys["down arrow"] else 0.0)
        if abs(ok_x) > 0.01 or abs(ok_y) > 0.01:
            self.nisan_x = sinirla(self.nisan_x + ok_x * dt * 0.75, -0.55, 0.55)
            self.nisan_y = sinirla(self.nisan_y + ok_y * dt * 0.75, -0.42, 0.42)
        else:
            self.nisan_x += (mx - self.nisan_x) * min(1.0, dt * 12.0)
            self.nisan_y += (my - self.nisan_y) * min(1.0, dt * 12.0)

        self.nisangah.position = (self.nisan_x * 0.62, self.nisan_y * 0.62, -0.1)

        strafe_x = (1.0 if held_keys["d"] else 0.0) - (1.0 if held_keys["a"] else 0.0)
        gaz = (1.0 if held_keys["w"] else 0.0) - (0.55 if held_keys["s"] else 0.0)
        turbo = bool(held_keys["left shift"] or held_keys["right shift"])

        # Düşman dalgası varken çatışma hızında uç, koridor temizken yüksek seyir hızıyla hedef gezegene ilerle
        catisma_var = len(self.dusmanlar) > 0
        hiz_carpan = (1.55 if turbo else 1.0) * (1.0 + 0.35 * gaz)
        ileri_hiz = (self.baz_hiz * (0.42 if catisma_var else 1.35)) * hiz_carpan

        # Hedef gezegene varış kapısında düşman kalmışsa koridor son sınırda bekler
        maks_z = (self.bolum["mesafe"] - 35.0) if catisma_var else (self.bolum["mesafe"] + 5.0)

        hedef_yaw = self.nisan_x * 42.0 + strafe_x * 10.0
        hedef_pitch = -self.nisan_y * 34.0
        hedef_roll = -(self.nisan_x * 38.0 + strafe_x * 26.0)

        self.gemi_yaw += (hedef_yaw - self.gemi_yaw) * min(1.0, dt * 7.5)
        self.gemi_pitch += (hedef_pitch - self.gemi_pitch) * min(1.0, dt * 7.5)
        self.gemi_roll += (hedef_roll - self.gemi_roll) * min(1.0, dt * 8.0)

        tono_ek_roll = 0.0
        tono_vx = 0.0
        if self.tono_t > 0.0:
            self.tono_t = max(0.0, self.tono_t - dt)
            p_tono = 1.0 - (self.tono_t / 0.55)
            tono_ek_roll = self.tono_yon * p_tono * 360.0
            tono_vx = self.tono_yon * 52.0 * math.sin(p_tono * math.pi)

        vx = (math.sin(math.radians(self.gemi_yaw)) * self.baz_hiz * 0.95 + strafe_x * 34.0 + tono_vx)
        vy = (-math.sin(math.radians(self.gemi_pitch)) * self.baz_hiz * 0.90)

        nx = sinirla(self.gemi.x + vx * dt, -92.0, 92.0)
        ny = sinirla(self.gemi.y + vy * dt, -52.0, 52.0)
        nz = min(maks_z, self.gemi.z + ileri_hiz * dt)
        self.gemi.position = Vec3(nx, ny, nz)
        self.gemi.rotation = Vec3(self.gemi_pitch, self.gemi_yaw, self.gemi_roll + tono_ek_roll)

        # Motor alevi ve hasar flaşı
        alev_s = (2.4 if turbo else 1.45) * (0.9 + 0.15 * math.sin(self.zaman_toplam * 35.0))
        for ae in self.gemi.alevler:
            ae.scale_z = alev_s
        if self.gemi_flas > 0.0:
            self.gemi_flas = max(0.0, self.gemi_flas - dt * 4.5)
            self.gemi.govde_ent.setShaderInput("hit_flash", self.gemi_flas)
            self.gemi.kargo_ent.setShaderInput("hit_flash", self.gemi_flas)

        # Enerji kalkanı görseli ve otomatik yenilenme
        self.kalkan_bekleme = max(0.0, self.kalkan_bekleme - dt)
        if self.kalkan_bekleme <= 0.0 and self.kalkan < self.maks_kalkan:
            self.kalkan = min(self.maks_kalkan, self.kalkan + self.kalkan_yenileme * dt)
        if self.gemi.kalkan_ent.enabled:
            self.gemi.kalkan_ent.setShaderInput("zaman", self.zaman_toplam)
            kal_yog = getattr(self, "_kalkan_parlama", 0.0) - dt * 1.8
            self._kalkan_parlama = max(0.0, kal_yog)
            if self._kalkan_parlama <= 0.02:
                self.gemi.kalkan_ent.enabled = False
            else:
                self.gemi.kalkan_ent.setShaderInput("yogunluk", self._kalkan_parlama)

        # Silah bekleme süreleri ve sürekli lazer ateşi
        self.ates_cd = max(0.0, self.ates_cd - dt)
        self.fuze_cd = max(0.0, self.fuze_cd - dt)
        self.emp_cd = max(0.0, self.emp_cd - dt)
        if self.fuze_adet < self.maks_fuze:
            self.fuze_dolum_t += dt
            if self.fuze_dolum_t >= 7.5:
                self.fuze_dolum_t = 0.0
                self.fuze_adet += 1

        self._hedef_kilidi_guncelle()
        ates_basili = bool(
            held_keys["left mouse"] or held_keys["j"]
            or held_keys["left control"] or held_keys["right control"]
        )
        if ates_basili and self.ates_cd <= 0.0:
            self._oyuncu_lazer_atesle()

        # 2) Kamera takibi (3. Şahıs sinematik veya 1. Şahıs kokpit)
        self._savas_kamerasi_guncelle(dt, turbo)

        # 3) Hız çizgileri, asteroitler, mermiler, füzeler, düşmanlar ve kapsüller
        self._hiz_cizgileri_guncelle(dt, ileri_hiz)
        self._asteroitleri_guncelle(dt)
        self._dusmanlari_guncelle(dt)
        self._mermileri_guncelle(dt)
        self._fuzeleri_guncelle(dt)
        self._kapsulleri_guncelle(dt)
        self._efektleri_guncelle(dt)

        # 4) Dalga kontrolü ve Hedef Gezegene Giriş koşulu
        self._sonraki_dalgayi_kontrol_et(zorla=False)
        tum_dalgalar_bitti = (
            self.dalga_idx >= len(self.bolum["dalgalar"])
            and (not self.bolum["boss"] or self.boss_dogdu)
            and len(self.dusmanlar) == 0
        )
        if tum_dalgalar_bitti:
            self.inis_halkasi.enabled = True
            self.inis_halkasi.rotation_z += dt * 45.0
            if self.bolum["mesafe"] - self.gemi.z < 240.0:
                self.txt_durum.text = f"KORİDOR TEMİZ! {self.bolum['hedef']['ad'].upper()} ATMOSFER GİRİŞ KAPISINA İLERLEYİN!"
                self.txt_durum.color = C_YESIL
            if self.gemi.z >= self.bolum["mesafe"] - 12.0:
                self._inis_asamasina_gec()

    def _savas_kamerasi_guncelle(self, dt, turbo):
        gp = self.gemi.position
        if self.birinci_sahis:
            ileri = self.gemi.forward
            yukari = self.gemi.up
            camera.position = gp + yukari * 0.65 + ileri * 1.45 + self._sarsinti_ofset() * 0.5
            camera.rotation = self.gemi.rotation
            hedef_fov = 78.0 if turbo else 72.0
        else:
            hedef_pos = gp + Vec3(-self.gemi_yaw * 0.10, 4.0 - self.gemi_pitch * 0.08, -15.8 if not turbo else -17.5)
            camera.position += (hedef_pos - camera.position) * min(1.0, dt * 10.0)
            camera.position += self._sarsinti_ofset()
            bakis = gp + Vec3(self.nisan_x * 16.0, self.nisan_y * 12.0 + 1.0, 38.0)
            camera.look_at(bakis)
            camera.rotation_z = self.gemi_roll * 0.22
            hedef_fov = 78.0 if turbo else 69.0
        camera.fov += (hedef_fov - camera.fov) * min(1.0, dt * 6.0)

    def _hiz_cizgileri_guncelle(self, dt, hiz):
        gz = self.gemi.z
        gx, gy = self.gemi.x, self.gemi.y
        for kayit in self.hiz_cizgileri:
            hc, ox, oy, oz = kayit
            oz -= (hiz * 1.8 + 45.0) * dt
            if oz < -12.0:
                oz += 140.0
            kayit[3] = oz
            hc.position = Vec3(gx + ox, gy + oy, gz + oz)
            hc.scale_z = 1.8 + hiz * 0.045

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Sıla Nur Çetinol | KATMAN: Controller (Otomatik Hedef Kilitleme & Gimbal)]
    # KOD BLOĞU : _hedef_kilidi_guncelle(), _oyuncu_lazer_atesle(), _mermileri_guncelle()
    # NASIL ÇALIŞIR?:
    #   1) _hedef_kilidi_guncelle(): Kameranın önündeki (dot > 3.0) düşmanların hem ekran
    #      merkezine uzaklığını (mes_ekran < 0.42) hem de gemiye 3B yakınlığını (< 175m)
    #      tarar. Ağırlıklı puanlama yapar ve mevcut hedefe -0.22 histerezis (yapışkan kilit)
    #      bonusu vererek yüksek hızlı düşmanlar manevra yaparken kilidin titremesini önler.
    #   2) _oyuncu_lazer_atesle(): Kilitli düşmanın anlık hız vektörünü (vel) ve merminin
    #      uçuş süresini (t_ucus = mesafe / mermi_hiz) çarparak düşmanın gelecekte olacağı
    #      noktaya (ileri_hedef) otomatik balistik önlemeli Gimbal lazer ateşler.
    #   3) _mermileri_guncelle(): Kilitli plazma mermilerine havada açısal takip düzeltmesi
    #      uygulayarak yüksek hızlı düşmanlara karşı %100 adil vuruş hassasiyeti sağlar.
    # -------------------------------------------------------------------------
    def _hedef_kilidi_guncelle(self):
        """Yakına gelen veya nişangâh yakalama konisine giren hızlı düşmanlara otomatik kilitlenir."""
        nx, ny = self.nisangah.x, self.nisangah.y
        gp = self.gemi.position
        onceki = self.kilitli_hedef

        adaylar = []
        for d in self.dusmanlar:
            ent = d["ent"]
            fark_kam = ent.position - camera.world_position
            ileri_izdusum = fark_kam.dot(camera.forward)
            mes_3b = (ent.position - gp).length()
            if ileri_izdusum <= 3.0 or mes_3b > 365.0:
                continue
            sp = ent.screen_position
            if abs(sp[0]) > 0.88 or abs(sp[1]) > 0.48:
                continue
            mes_ekran = math.hypot(sp[0] - nx, sp[1] - ny)
            # Nişangâh konisindeyse (< 0.42) VEYA geminin yakın menziline (< 175m) girmişse otomatik yakala!
            if mes_ekran < 0.42 or mes_3b < 175.0:
                skor = mes_ekran * 0.72 + (mes_3b / 340.0) * 0.28
                if d is onceki:
                    # Yapışkan kilit (histerezis): hızlı manevra yapan hedeften kilit kopmasın
                    skor -= 0.22
                adaylar.append((skor, mes_ekran, mes_3b, sp, d))

        # Mevcut kilit hala ekrandaysa ve yeni çok yakın bir nişangâh hedefi yoksa koru
        en_iyi = None
        en_sp = None
        en_mes = 0.0
        if adaylar:
            adaylar.sort(key=lambda x: x[0])
            _, _, en_mes, en_sp, en_iyi = adaylar[0]
        elif onceki in self.dusmanlar:
            ent = onceki["ent"]
            fark_kam = ent.position - camera.world_position
            mes_3b = (ent.position - gp).length()
            sp = ent.screen_position
            if fark_kam.dot(camera.forward) > 3.0 and mes_3b < 370.0 and math.hypot(sp[0] - nx, sp[1] - ny) < 0.56:
                en_iyi = onceki
                en_sp = sp
                en_mes = mes_3b

        if en_iyi is not None and en_iyi is not onceki:
            self.ses.cal("kalkan", 0.16, 1.85)

        self.kilitli_hedef = en_iyi
        if en_iyi is not None and en_sp is not None:
            self.kilit_kutu.position = (en_sp[0], en_sp[1], -0.15)
            self.kilit_ic.rotation_z = (self.zaman_toplam * 95.0) % 360.0
            yuzde = int(max(0.0, (en_iyi["hp"] + en_iyi["kalkan"]) / max(1.0, en_iyi["maks_hp"] + en_iyi["maks_kalkan"])) * 100)
            self.txt_kilit.text = f"[OTO-KİLİT] {en_iyi['ad']} %{yuzde} ({int(en_mes)}m)"
            self.kilit_kutu.enabled = True
            self.nisan_halka.color = C_YESIL
            self.nisan_koni.color = Color(0.22, 0.92, 0.58, 0.42)

            # Nişangâhtan kilitli hedefe uzanan Gimbal bağlantı hattı
            dx = en_sp[0] - nx
            dy = en_sp[1] - ny
            uzunluk = math.hypot(dx, dy)
            if uzunluk > 0.032:
                self.kilit_cizgi.position = ((nx + en_sp[0]) * 0.5, (ny + en_sp[1]) * 0.5, -0.12)
                self.kilit_cizgi.scale_x = max(0.005, uzunluk - 0.045)
                self.kilit_cizgi.rotation_z = -math.degrees(math.atan2(dy, dx))
                self.kilit_cizgi.enabled = True
            else:
                self.kilit_cizgi.enabled = False
        else:
            self.kilit_kutu.enabled = False
            self.kilit_cizgi.enabled = False
            self.nisan_halka.color = C_CYAN
            self.nisan_koni.color = Color(0.20, 0.82, 1.0, 0.28)

    def hedef_kilidi_degistir(self):
        """Q tuşu: Görüş alanındaki diğer düşmanlar arasında otomatik kilidi sırayla değiştirir."""
        if not self.dusmanlar:
            return
        gorunurler = [
            d for d in self.dusmanlar
            if (d["ent"].position - camera.world_position).dot(camera.forward) > 3.0
        ]
        if not gorunurler:
            return
        if self.kilitli_hedef in gorunurler:
            idx = (gorunurler.index(self.kilitli_hedef) + 1) % len(gorunurler)
            self.kilitli_hedef = gorunurler[idx]
        else:
            self.kilitli_hedef = gorunurler[0]
        self.ses.cal("kalkan", 0.20, 1.75)

    def _oyuncu_lazer_atesle(self):
        self.ates_cd = self.lazer_aralik
        self.ses.cal("lazer", 0.36, random.uniform(0.94, 1.08))

        mermi_hiz = 310.0
        kilit = self.kilitli_hedef if (self.kilitli_hedef in self.dusmanlar) else None
        if kilit is not None:
            # Tam Balistik Önleme (Velocity Lead Prediction): düşmanın hızına göre gelecekteki konumuna nişan al
            h_pos = kilit["ent"].position
            t_ucus = (h_pos - self.gemi.position).length() / mermi_hiz
            ileri_hedef = h_pos + kilit.get("vel", Vec3(0, 0, 0)) * (t_ucus * 0.88)
        else:
            ileri_hedef = self.gemi.position + self.gemi.forward * 140.0 + Vec3(self.nisan_x * 38.0, self.nisan_y * 30.0, 0)

        mermi_renk = Color(0.22, 0.98, 0.76, 1.0) if kilit is not None else Color(0.25, 0.92, 1.0, 1.0)
        for yan in (-2.45, 2.45):
            cikis = self.gemi.position + self.gemi.right * yan + self.gemi.forward * 2.2
            yon = (ileri_hedef - cikis).normalized()
            m_ent = Entity(
                parent=self.sahne_kok,
                model="cube",
                scale=(0.20, 0.20, 3.0),
                color=mermi_renk,
                position=cikis,
                unlit=True,
            )
            m_ent.look_at(cikis + yon * 10.0)
            self.mermiler.append({
                "ent": m_ent,
                "yon": yon,
                "hiz": mermi_hiz,
                "hasar": self.lazer_hasar,
                "hedef": kilit,
                "omur": 1.65,
                "oyuncu": True,
            })

    def fuze_atesle(self):
        if self.asama != self.ASAMA_SAVAS or self.duraklatildi:
            return
        if self.fuze_cd > 0.0 or self.fuze_adet <= 0:
            return
        hedef = self.kilitli_hedef
        if hedef is None and self.dusmanlar:
            hedef = min(self.dusmanlar, key=lambda d: (d["ent"].position - self.gemi.position).length())
        self.fuze_adet -= 1
        self.fuze_cd = 0.65
        self.ses.cal("fuze", 0.55, 1.0)

        cikis = self.gemi.position + Vec3(0, -0.35, 2.0)
        f_ent = Entity(parent=self.sahne_kok, model="sphere", scale=(0.35, 0.35, 1.6),
                       color=Color(1.0, 0.76, 0.22, 1.0), position=cikis, unlit=True)
        self.fuzeler.append({
            "ent": f_ent,
            "yon": self.gemi.forward,
            "hiz": 135.0,
            "hasar": self.fuze_hasar,
            "hedef": hedef,
            "omur": 4.2,
            "oyuncu": True,
        })

    def kalkan_darbesi_kullan(self):
        if self.asama != self.ASAMA_SAVAS or self.duraklatildi or self.emp_cd > 0.0:
            return
        self.emp_cd = 12.0
        self.kalkan = min(self.maks_kalkan, self.kalkan + self.maks_kalkan * 0.45)
        self.gemi.kalkan_ent.enabled = True
        self._kalkan_parlama = 0.95
        self.ses.cal("kalkan", 0.65, 1.0)
        self._patlama_olustur(self.gemi.position, C_CYAN, boyut=18.0, hizli=True)

        # Yakındaki düşman füzelerini imha et ve yakın düşmanlara EMP hasarı ver
        for f in self.fuzeler[:]:
            if not f["oyuncu"] and (f["ent"].position - self.gemi.position).length() < 95.0:
                self._patlama_olustur(f["ent"].position, C_ALTIN, 3.5)
                destroy(f["ent"])
                self.fuzeler.remove(f)
        for d in self.dusmanlar[:]:
            mes = (d["ent"].position - self.gemi.position).length()
            if mes < 75.0:
                self._dusmana_hasar_ver(d, 42.0)

    def _dusmanlari_guncelle(self, dt):
        gp = self.gemi.position
        boss_aktif = None
        for d in self.dusmanlar[:]:
            ent = d["ent"]
            eski_pos = Vec3(ent.position)
            if d["flas"] > 0.0:
                d["flas"] = max(0.0, d["flas"] - dt * 5.0)
                ent.govde_ent.setShaderInput("hit_flash", d["flas"])
            if ent.kalkan_ent is not None:
                ent.kalkan_ent.enabled = d["kalkan"] > 1.0
                if ent.kalkan_ent.enabled:
                    ent.kalkan_ent.setShaderInput("zaman", self.zaman_toplam)

            tip = d["tip"]
            fark = gp - ent.position
            mes = fark.length()

            if d["boss_mu"]:
                boss_aktif = d
                hedef_z = gp.z + 115.0
                hx = math.sin(self.zaman_toplam * 0.55) * 34.0
                hy = 8.0 + math.cos(self.zaman_toplam * 0.42) * 14.0
                hedef_konum = Vec3(hx, hy, hedef_z)
                ent.position += (hedef_konum - ent.position) * min(1.0, dt * 1.6)
                ent.look_at(gp)
                d["eskort_t"] -= dt
                if d["eskort_t"] <= 0.0 and len(self.dusmanlar) < 6:
                    d["eskort_t"] = 13.0
                    self._dalga_uret({"scout": 2, "interceptor": 1, "bomber": 0, "cruiser": 0}, 1, 1)
            elif tip == "cruiser":
                hedef_z = gp.z + 92.0 + math.sin(self.zaman_toplam * 0.7 + d["faz"]) * 14.0
                hx = math.cos(self.zaman_toplam * 0.5 + d["faz"]) * 38.0
                hy = math.sin(self.zaman_toplam * 0.6 + d["faz"]) * 20.0
                ent.position += (Vec3(hx, hy, hedef_z) - ent.position) * min(1.0, dt * 1.8)
                ent.look_at(gp)
            elif tip == "bomber":
                hedef_z = gp.z + 82.0
                hx = math.sin(self.zaman_toplam * 0.9 + d["faz"]) * 46.0
                hy = math.cos(self.zaman_toplam * 0.8 + d["faz"]) * 24.0
                ent.position += (Vec3(hx, hy, hedef_z) - ent.position) * min(1.0, dt * 2.2)
                ent.look_at(gp)
            else:
                # Scout & Interceptor: dinamik it dalaşı (dogfight) yörüngesi
                menzil_z = 48.0 if tip == "interceptor" else 62.0
                salinim_r = 32.0 if tip == "interceptor" else 44.0
                hiz_f = 1.65 if tip == "interceptor" else 1.25
                hx = gp.x * 0.45 + math.cos(self.zaman_toplam * hiz_f + d["faz"]) * salinim_r
                hy = gp.y * 0.45 + math.sin(self.zaman_toplam * (hiz_f * 1.2) + d["faz"]) * (salinim_r * 0.65)
                hz = gp.z + menzil_z + math.sin(self.zaman_toplam * 0.9 + d["faz"]) * 22.0
                yon_h = Vec3(hx, hy, hz) - ent.position
                if yon_h.length() > 0.1:
                    ent.position += yon_h.normalized() * min(yon_h.length(), d["hiz"] * dt)
                ent.look_at(gp)
                ent.rotation_z = math.sin(self.zaman_toplam * 2.0 + d["faz"]) * 24.0

            if dt > 1e-4:
                d["vel"] = (ent.position - eski_pos) * (1.0 / dt)

            # Düşman lazer atışı
            d["ates_t"] -= dt
            if d["ates_t"] <= 0.0 and mes < 230.0:
                aralik = 0.75 if d["boss_mu"] else (1.15 if tip in ("interceptor", "cruiser") else 1.75)
                d["ates_t"] = aralik * random.uniform(0.85, 1.25)
                sapma = Vec3(random.uniform(-2.6, 2.6), random.uniform(-2.2, 2.2), 0)
                yon_m = ((gp + sapma) - ent.position).normalized()
                say = 2 if tip in ("cruiser", "boss") else 1
                for s_i in range(say):
                    ofs = ent.right * ((s_i - 0.5) * 3.2) if say == 2 else Vec3(0, 0, 0)
                    me = Entity(parent=self.sahne_kok, model="cube", scale=(0.22, 0.22, 2.6),
                                color=Color(1.0, 0.24, 0.26, 1.0), position=ent.position + ofs, unlit=True)
                    me.look_at(me.position + yon_m * 10.0)
                    self.mermiler.append({
                        "ent": me, "yon": yon_m, "hiz": 135.0,
                        "hasar": d["hasar"], "omur": 2.4, "oyuncu": False,
                    })

            # Bomber ve Boss güdümlü torpido atışı
            if tip in ("bomber", "boss"):
                d["fuze_t"] -= dt
                if d["fuze_t"] <= 0.0 and mes < 240.0:
                    d["fuze_t"] = (4.2 if d["boss_mu"] else 5.6) * random.uniform(0.9, 1.2)
                    fe = Entity(parent=self.sahne_kok, model="sphere", scale=(0.45, 0.45, 1.8),
                                color=Color(1.0, 0.36, 0.14, 1.0), position=ent.position, unlit=True)
                    self.fuzeler.append({
                        "ent": fe,
                        "yon": (gp - ent.position).normalized(),
                        "hiz": 78.0,
                        "hasar": d["hasar"] * 1.45,
                        "hedef": "oyuncu",
                        "omur": 4.8,
                        "oyuncu": False,
                    })

            # Yakın çarpışma kontrolü
            if mes < d["r"] + 2.6:
                self._oyuncuya_hasar_ver(22.0, kargo_orani=0.45)
                self._dusmana_hasar_ver(d, 55.0)

        if boss_aktif is not None:
            oran_b = max(0.0, (boss_aktif["hp"] + boss_aktif["kalkan"]) / max(1.0, boss_aktif["maks_hp"] + boss_aktif["maks_kalkan"]))
            self.bar_boss.scale_x = max(0.005, 0.50 * oran_b)
        else:
            self.boss_kart.enabled = False

    def _mermileri_guncelle(self, dt):
        gp = self.gemi.position
        for m in self.mermiler[:]:
            m["omur"] -= dt
            if m["omur"] <= 0.0:
                destroy(m["ent"])
                self.mermiler.remove(m)
                continue
            if m["oyuncu"]:
                # Otomatik kilitli hedef yaşıyorsa plazma atışı havada hedef manevrasını aktif takip eder!
                hd = m.get("hedef")
                if hd in self.dusmanlar and hd["ent"]:
                    fark_h = hd["ent"].position - m["ent"].position
                    if fark_h.length() > 0.5:
                        ist_yon = fark_h.normalized()
                        m["yon"] = (m["yon"] + ist_yon * (dt * 15.0)).normalized()
                        m["ent"].look_at(m["ent"].position + m["yon"] * 8.0)

            m["ent"].position += m["yon"] * (m["hiz"] * dt)
            mp = m["ent"].position

            if m["oyuncu"]:
                vuruldu = False
                for d in self.dusmanlar[:]:
                    if (mp - d["ent"].position).length() <= d["r"] + 2.3:
                        self._dusmana_hasar_ver(d, m["hasar"])
                        self._patlama_olustur(mp, C_CYAN, 2.2, hizli=True)
                        vuruldu = True
                        break
                if not vuruldu:
                    # Düşman torpidosunu havada vurabilme!
                    for f in self.fuzeler[:]:
                        if not f["oyuncu"] and (mp - f["ent"].position).length() < 2.2:
                            self._patlama_olustur(f["ent"].position, C_ALTIN, 3.8)
                            destroy(f["ent"])
                            self.fuzeler.remove(f)
                            vuruldu = True
                            break
                if not vuruldu:
                    for ast in self.asteroitler[:]:
                        if ast["ent"].enabled and (mp - ast["ent"].position).length() <= ast["r"] + 0.8:
                            ast["hp"] -= m["hasar"]
                            self._patlama_olustur(mp, C_ALTIN, 2.0, hizli=True)
                            if ast["hp"] <= 0.0:
                                self._asteroit_parcala(ast)
                            vuruldu = True
                            break
                if vuruldu:
                    destroy(m["ent"])
                    self.mermiler.remove(m)
            else:
                if (mp - gp).length() <= 3.0:
                    if self.tono_t <= 0.05:
                        self._oyuncuya_hasar_ver(m["hasar"], kargo_orani=0.38)
                    destroy(m["ent"])
                    self.mermiler.remove(m)

    def _fuzeleri_guncelle(self, dt):
        gp = self.gemi.position
        for f in self.fuzeler[:]:
            f["omur"] -= dt
            if f["omur"] <= 0.0:
                destroy(f["ent"])
                self.fuzeler.remove(f)
                continue

            ent = f["ent"]
            if f["oyuncu"]:
                hd = f["hedef"]
                if hd in self.dusmanlar and hd["ent"]:
                    ist = (hd["ent"].position - ent.position).normalized()
                    f["yon"] = (f["yon"] + ist * (dt * 6.5)).normalized()
                ent.position += f["yon"] * (f["hiz"] * dt)
                ent.look_at(ent.position + f["yon"] * 5.0)
                for d in self.dusmanlar[:]:
                    if (ent.position - d["ent"].position).length() <= d["r"] + 2.0:
                        self._dusmana_hasar_ver(d, f["hasar"])
                        self._patlama_olustur(ent.position, C_ALTIN, 6.5)
                        self.ses.cal("patlama", 0.55, 1.1)
                        destroy(ent)
                        self.fuzeler.remove(f)
                        break
            else:
                # Düşman torpidosu: oyuncu fıçı tonosu yaparsa kilit kırılır!
                if self.tono_t <= 0.0:
                    ist = (gp - ent.position).normalized()
                    f["yon"] = (f["yon"] + ist * (dt * 2.6)).normalized()
                ent.position += f["yon"] * (f["hiz"] * dt)
                ent.look_at(ent.position + f["yon"] * 5.0)
                if (ent.position - gp).length() <= 3.4:
                    if self.tono_t <= 0.05:
                        self._oyuncuya_hasar_ver(f["hasar"], kargo_orani=0.55)
                        self._patlama_olustur(ent.position, C_KIRMIZI, 6.0)
                        self.ses.cal("patlama", 0.65, 0.95)
                    destroy(ent)
                    self.fuzeler.remove(f)

    def _asteroitleri_guncelle(self, dt):
        gp = self.gemi.position
        for ast in self.asteroitler[:]:
            ent = ast["ent"]
            if not ent.enabled:
                continue
            ent.rotation += ast["rot_hiz"] * dt
            if (ent.position - gp).length() <= ast["r"] + 2.3:
                self._oyuncuya_hasar_ver(24.0, kargo_orani=0.45)
                self._asteroit_parcala(ast)

    def _asteroit_parcala(self, ast):
        konum = ast["ent"].position
        self._patlama_olustur(konum, Color(0.85, 0.68, 0.42, 1), ast["r"] * 1.8)
        self.ses.cal("patlama", 0.45, 1.2)
        if random.random() < 0.48:
            self._kapsul_dusur(konum)
        destroy(ast["ent"])
        if ast in self.asteroitler:
            self.asteroitler.remove(ast)

    def _kapsul_dusur(self, konum):
        ke = Entity(parent=self.sahne_kok, model="sphere", scale=1.8,
                    color=C_YESIL, position=konum, unlit=True)
        self.kapsuller.append({"ent": ke, "omur": 14.0})

    def _kapsulleri_guncelle(self, dt):
        gp = self.gemi.position
        for k in self.kapsuller[:]:
            k["omur"] -= dt
            if k["omur"] <= 0.0:
                destroy(k["ent"])
                self.kapsuller.remove(k)
                continue
            ent = k["ent"]
            mes = (gp - ent.position).length()
            if mes < 36.0:
                # Manyetik çekim: yakın kapsüller gemiye doğru çekilir
                ent.position += (gp - ent.position).normalized() * (dt * 42.0)
            if mes < 4.0:
                self.kalkan = min(self.maks_kalkan, self.kalkan + 35.0)
                self.zirh = min(self.maks_zirh, self.zirh + 22.0)
                self.kargo_hp = min(self.maks_kargo, self.kargo_hp + 20.0)
                self.ses.cal("kalkan", 0.45, 1.35)
                destroy(ent)
                self.kapsuller.remove(k)

    def _dusmana_hasar_ver(self, d, miktar):
        if d not in self.dusmanlar:
            return
        d["flas"] = 0.85
        if d["kalkan"] > 0.0:
            emilen = min(d["kalkan"], miktar)
            d["kalkan"] -= emilen
            miktar -= emilen
        d["hp"] -= miktar
        if d["hp"] <= 0.0:
            konum = d["ent"].position
            boy = 18.0 if d["boss_mu"] else (10.0 if d["tip"] == "cruiser" else 5.5)
            self._patlama_olustur(konum, C_KIRMIZI if d["boss_mu"] else C_ALTIN, boy)
            self.ses.cal("patlama", 0.75 if d["boss_mu"] else 0.50, 0.8 if d["boss_mu"] else 1.05)
            if d["boss_mu"] or random.random() < 0.30:
                self._kapsul_dusur(konum)
            puan = 500 if d["boss_mu"] else (140 if d["tip"] == "cruiser" else 55)
            self.kayit["skor"] += puan
            if self.kilitli_hedef is d:
                self.kilitli_hedef = None
            destroy(d["ent"])
            self.dusmanlar.remove(d)

    def _oyuncuya_hasar_ver(self, miktar, kargo_orani=0.40):
        if self.asama != self.ASAMA_SAVAS:
            return
        self.kalkan_bekleme = 3.6
        self.sarsinti = min(0.65, self.sarsinti + 0.24)
        if self.kalkan > 0.0:
            emilen = min(self.kalkan, miktar)
            self.kalkan -= emilen
            miktar -= emilen
            self.gemi.kalkan_ent.enabled = True
            self._kalkan_parlama = 0.75
            self.ses.cal("kalkan", 0.45, 0.95)
        if miktar > 0.0:
            self.gemi_flas = 0.9
            self.zirh = max(0.0, self.zirh - miktar * (1.0 - kargo_orani * 0.45))
            self.kargo_hp = max(0.0, self.kargo_hp - miktar * kargo_orani)
            if self.zirh <= 0.0 or self.kargo_hp <= 0.0:
                self._oyun_kaybedildi()

    def _patlama_olustur(self, konum, renk, boyut=5.0, hizli=False):
        kure = Entity(parent=self.sahne_kok, model="sphere", scale=0.4,
                      color=Color(renk.r, renk.g, renk.b, 0.9), position=konum, unlit=True)
        halka_v = [Vec3(math.cos(i / 28 * 6.283), math.sin(i / 28 * 6.283), 0) for i in range(29)]
        halka = Entity(parent=self.sahne_kok, model=Mesh(vertices=halka_v, mode="line", thickness=2.5),
                       color=Color(1.0, 0.92, 0.70, 0.95), position=konum, scale=0.3, billboard=True, unlit=True)
        self.efektler.append({
            "kure": kure, "halka": halka,
            "t": 0.0, "sure": 0.28 if hizli else 0.58,
            "boyut": boyut, "renk": renk,
        })

    def _efektleri_guncelle(self, dt):
        for ef in self.efektler[:]:
            ef["t"] += dt
            u = ef["t"] / ef["sure"]
            if u >= 1.0:
                destroy(ef["kure"])
                destroy(ef["halka"])
                self.efektler.remove(ef)
                continue
            sc = ef["boyut"] * (1.0 - (1.0 - u) ** 2.4)
            alfa = max(0.0, 1.0 - u)
            ef["kure"].scale = sc
            ef["kure"].color = Color(ef["renk"].r, ef["renk"].g, ef["renk"].b, alfa * 0.75)
            ef["halka"].scale = sc * 1.45
            ef["halka"].color = Color(1.0, 0.92, 0.72, alfa)

    # =====================================================================
    #  AŞAMA 3: HEDEF GEZEGENE ATEŞLİ ATMOSFER GİRİŞİ & ÜSSE İNİŞ — SILA NUR ÇETİNOL
    #  NASIL ÇALIŞIR?:
    #    - 7,4 saniyelik 3 fazlı gerçekçi gezegen inişi:
    #      Faz 1 (0 - 2.6 sn): Yörüngeden atmosfere dalış; sürtünme nedeniyle gemi burnunda
    #        turuncu-beyaz Re-entry Plazma Şok Kalkanı parlar, uzaydan atmosfere geçilir.
    #      Faz 2 (2.6 - 5.2 sn): Plazma sönümlenir, bulut katmanlarının altına inilir,
    #        hedef gezegenin 3B uzay üssü belirir ve 3'lü iniş takımları otomatik açılır.
    #      Faz 3 (5.2 - 7.4 sn): Burun yukarı frenleme (flare) manevrasıyla piste teker
    #        konur, kargo sağlığına göre kredi ödülü hesaplanıp JSON kaydı güncellenir.
    # =====================================================================
    #  AŞAMA 3: HEDEF GEZEGENE ATEŞLİ ATMOSFER GİRİŞİ & ÜSSE KUSURSUZ İNİŞ
    # =====================================================================
    def _inis_asamasina_gec(self):
        self.asama = self.ASAMA_INIS
        self.asama_t = 0.0
        self.kilit_kutu.enabled = False
        self.kilit_cizgi.enabled = False
        self.boss_kart.enabled = False
        if self.inis_halkasi:
            self.inis_halkasi.enabled = False
        for lst in (self.mermiler, self.fuzeler, self.kapsuller):
            for o in lst:
                destroy(o["ent"])
            lst.clear()
        for ast in self.asteroitler:
            ast["ent"].enabled = False
        for hc, *_ in self.hiz_cizgileri:
            hc.enabled = False

        # Hedef gezegenin atmosfer renkleri ve 3B iniş üssü hazırlanır
        hv = self.bolum["hedef"]
        self.gok_kubbe.setShaderInput("zenit_col", Vec3(*hv["zenit"]))
        self.gok_kubbe.setShaderInput("ufuk_col", Vec3(*hv["ufuk"]))
        self.hedef_yuzey = grafik_3b.uzay_ussu_ve_yuzey_kur(self.sahne_kok, hv, self.sun_dir)
        self.hedef_yuzey.enabled = False

        # Gemi yörüngede hedef gezegenin üst atmosfer sınırında hizalanır
        self.inis_bas_pos = Vec3(self.gemi.x, self.gemi.y, self.gemi.z)
        self.gemi.reentry_ent.enabled = True
        self.txt_durum.text = f"ATMOSFERE GİRİŞ (RE-ENTRY): {hv['ad'].upper()} İNİŞ PİSTİNE ALÇALINIYOR... ([Tab]: Geç)"
        self.txt_durum.color = C_ALTIN
        self.ses.cal("itici", 0.72, 1.05)

    def _inis_guncelle(self, dt):
        self.asama_t += dt
        t = self.asama_t
        SURE = 7.4

        if t < 2.6:
            # 1) Yörünge Dalışı & Ateşli Plazma Re-entry (Isı kalkanı parlar, uzay -> atmosfer geçişi başlar!)
            u = t / 2.6
            eu = yumusak_adim(u)
            # Gezegene yaklaşırken gemi merkeze süzülür ve atmosfer içine dalar
            self.gemi.position = Vec3(
                self.inis_bas_pos.x * (1.0 - eu),
                self.inis_bas_pos.y * (1.0 - eu) + 235.0 * eu,
                self.inis_bas_pos.z + u * 95.0,
            )
            self.gemi.rotation = Vec3(18.0 * math.sin(u * math.pi * 0.8), 0.0, math.sin(t * 5.0) * 3.5)
            plazma_guc = math.sin(min(1.0, u * 1.15) * math.pi * 0.85) * 0.92
            self.gemi.reentry_ent.enabled = True
            self.gemi.reentry_ent.setShaderInput("yogunluk", plazma_guc)
            self.gemi.reentry_ent.setShaderInput("zaman", self.zaman_toplam)
            self.gok_kubbe.setShaderInput("uzay_k", 1.0 - eu * 0.78)
            self.sarsinti = 0.28 * plazma_guc
            alev_s = 1.6

            camera.position = self.gemi.position + Vec3(8.5 * (1.0 - u * 0.4), 5.0, -17.5) + self._sarsinti_ofset()
            camera.look_at(self.gemi.position + Vec3(0, -1.0, 22.0))

        elif t < 5.2:
            # 2) Bulut Katmanlarının Altına Alçalış & Hedef Uzay Üssünün Belirmesi + İniş Takımlarının Açılması!
            u = (t - 2.6) / 2.6
            eu = yumusak_adim(u)
            if self.hedef_gezegen.enabled:
                self.hedef_gezegen.enabled = False
            if self.kalkis_gezegen.enabled:
                self.kalkis_gezegen.enabled = False
            if not self.hedef_yuzey.enabled:
                self.hedef_yuzey.enabled = True

            self.gok_kubbe.setShaderInput("uzay_k", max(0.0, 0.22 * (1.0 - eu)))
            self.hedef_yuzey.arazi.setShaderInput("gorunurluk", min(1.0, 0.25 + eu * 0.85))

            plazma_kalan = max(0.0, (0.35 - u) * 2.2)
            self.gemi.reentry_ent.enabled = plazma_kalan > 0.02
            if self.gemi.reentry_ent.enabled:
                self.gemi.reentry_ent.setShaderInput("yogunluk", plazma_kalan)
                self.gemi.reentry_ent.setShaderInput("zaman", self.zaman_toplam)

            # Bulutlardan (y=215, z=-160) iniş pistinin yaklaşma koridoruna (y=18, z=-24) süzülüş
            gy = 215.0 * (1.0 - eu) + 16.0 * eu
            gz = -175.0 * (1.0 - eu) - 20.0 * eu
            self.gemi.position = Vec3(0.0, gy, gz)
            self.gemi.rotation = Vec3(20.0 * (1.0 - eu) + 4.0 * eu, 0.0, 0.0)

            if u > 0.45 and not self.gemi.inis_kok.enabled:
                self.gemi.inis_kok.enabled = True
                self.txt_durum.text = f"İNİŞ TAKIMLARI AÇILDI — {self.bolum['hedef']['ad'].upper()} PİSTİNE KİLİTLENDİ!"
                self.txt_durum.color = C_YESIL

            self.sarsinti = 0.06 * (1.0 - eu)
            alev_s = 1.15
            camera.position = self.gemi.position + Vec3(9.5 * eu + 4.0, 5.2, -16.5) + self._sarsinti_ofset()
            camera.look_at(Vec3(0.0, gy * 0.45 + 2.0, gz + 26.0))

        else:
            # 3) Fren İticileri (Flare) ve Piste Tereyağı Gibi Yumuşak Konma (Touchdown!)
            u = min(1.0, (t - 5.2) / (SURE - 5.2))
            eu = yumusak_adim(u)
            if self.hedef_gezegen.enabled:
                self.hedef_gezegen.enabled = False
            if self.kalkis_gezegen.enabled:
                self.kalkis_gezegen.enabled = False
            if not self.hedef_yuzey.enabled:
                self.hedef_yuzey.enabled = True
            self.hedef_yuzey.arazi.setShaderInput("gorunurluk", 1.0)
            self.gemi.reentry_ent.enabled = False
            self.gemi.inis_kok.enabled = True
            self.gok_kubbe.setShaderInput("uzay_k", 0.0)

            gy = 16.0 * (1.0 - eu) + 2.25 * eu
            gz = -20.0 * (1.0 - eu) + 0.0 * eu
            flare_pitch = -8.0 * math.sin(u * math.pi)
            self.gemi.position = Vec3(0.0, gy, gz)
            self.gemi.rotation = Vec3(flare_pitch, 0.0, 0.0)
            alev_s = max(0.15, 1.1 * (1.0 - eu))
            self.sarsinti = 0.0

            camera.position = Vec3(18.5, gy * 0.65 + 9.5, gz - 21.0)
            camera.look_at(Vec3(0.0, gy * 0.50 + 0.8, gz + 2.5))

        for ae in self.gemi.alevler:
            ae.scale_z = alev_s

        if t >= SURE:
            self._bolum_kazanildi()

    # =====================================================================
    #  BÖLÜM SONUCU, ZAFER VE HANGAR YÜKSELTMELERİ
    # =====================================================================
    def _bolum_kazanildi(self):
        self.asama = self.ASAMA_SONUC
        self.hud.enabled = False
        self.ses.cal("zafer", 0.65, 1.0)

        b_no = self.bolum["no"]
        kargo_oran = self.kargo_hp / max(1.0, self.maks_kargo)
        bonus = int(self.bolum["odul"] * (0.5 + 0.5 * kargo_oran))
        self.kayit["kredi"] += bonus
        self.kayit["skor"] += bonus * 3

        if b_no < 30:
            self.kayit["acik_bolum"] = max(self.kayit["acik_bolum"], b_no + 1)
            self.kayit["secili_bolum"] = b_no + 1
        bolumler.kayit_sakla(self.kayit)
        self.sonuc_ekrani_ac(kazandi=True, odul=bonus, final_mi=(b_no == 30))

    def _oyun_kaybedildi(self):
        self.asama = self.ASAMA_SONUC
        self.hud.enabled = False
        self._patlama_olustur(self.gemi.position, C_KIRMIZI, 16.0)
        self.ses.cal("patlama", 0.85, 0.75)
        self.gemi.enabled = False
        self.sonuc_ekrani_ac(kazandi=False, odul=0, final_mi=False)

    def sonuc_ekrani_ac(self, kazandi=True, odul=0, final_mi=False, sadece_hangar=False):
        self.menu_ui.enabled = False
        self.secici_ui.enabled = False
        self.duraklat_ui.enabled = False

        if sadece_hangar:
            self.txt_sonuc_baslik.text = "HANGAR — KARGO KRUVAZÖRÜ YÜKSELTMELERİ"
            self.txt_sonuc_baslik.color = C_CYAN
            self.txt_sonuc_aciklama.text = (
                f"Seçili Görev: Bölüm {self.kayit['secili_bolum']} / 30\n"
                "Kazandığınız kredilerle savaş geminizin zırh, silah, kalkan ve motor sistemlerini geliştirin."
            )
            self.btn_sonraki.text = f"Bölüm {self.kayit['secili_bolum']}'e Kalkış Yap"
        elif final_mi and kazandi:
            self.txt_sonuc_baslik.text = "BÜYÜK GALAKTİK ZAFER! 30. BÖLÜM KARGO TESLİM EDİLDİ!"
            self.txt_sonuc_baslik.color = C_ALTIN
            self.txt_sonuc_aciklama.text = (
                f"Tebrikler Kaptan! Kuantum Koloni Çekirdeğini Dünya'dan Kepler-442 Başkentine ulaştırdınız!\n"
                f"Kargo Sağlığı: %{int(self.kargo_hp / self.maks_kargo * 100)}  |  Ödül: +{odul} Kredi  |  Toplam Skor: {self.kayit['skor']}"
            )
            self.btn_sonraki.text = "Bölüm 30'u Tekrar Oyna"
        elif kazandi:
            self.txt_sonuc_baslik.text = f"BÖLÜM {self.bolum['no']} TAMAMLANDI — {self.bolum['hedef']['ad'].upper()} İNİŞİ BAŞARILI!"
            self.txt_sonuc_baslik.color = C_YESIL
            self.txt_sonuc_aciklama.text = (
                f"Kargo Sağlığı: %{int(self.kargo_hp / self.maks_kargo * 100)}  |  Kazanılan Ödül: +{odul} Kredi\n"
                f"Sıradaki Rota (Bölüm {self.kayit['secili_bolum']}/30): {self.bolum['hedef']['ad']} üssünden kalkışa hazır."
            )
            self.btn_sonraki.text = f"Bölüm {self.kayit['secili_bolum']}'e Kalkış Yap"
        else:
            neden = "Kargo konteyneri imha edildi!" if self.kargo_hp <= 0.0 else "Savaş gemisi ağır hasarla yok oldu!"
            self.txt_sonuc_baslik.text = f"GÖREV BAŞARISIZ — BÖLÜM {self.bolum['no']}"
            self.txt_sonuc_baslik.color = C_KIRMIZI
            self.txt_sonuc_aciklama.text = f"{neden}\nHangardan geminizi güçlendirip aynı bölümden tekrar kalkış yapabilirsiniz."
            self.btn_sonraki.text = f"Bölüm {self.bolum['no']}'i Tekrar Dene"

        self._hangar_butonlarini_yenile()
        self.sonuc_ui.enabled = True

    def _hangar_butonlarini_yenile(self):
        self.txt_hangar_kredi.text = f"Mevcut Kredi: {self.kayit['kredi']} Kr"
        for kod, (lbl, btn) in self.yukselt_satirlari.items():
            sv = self.kayit["yukseltmeler"][kod]
            lbl.text = f"Sv. {sv} / 10"
            if sv >= 10:
                btn.text = "MAKSİMUM"
                btn.color = Color(0.12, 0.36, 0.24, 0.85)
            else:
                mal = bolumler.yukseltme_maliyeti(sv)
                yeter = self.kayit["kredi"] >= mal
                btn.text = f"Yükselt ({mal} Kr)"
                btn.color = Color(0.14, 0.44, 0.58, 0.96) if yeter else Color(0.10, 0.12, 0.18, 0.80)
            btn.highlight_color = btn.color

    def yukseltme_satin_al(self, kod):
        sv = self.kayit["yukseltmeler"][kod]
        if sv >= 10:
            return
        mal = bolumler.yukseltme_maliyeti(sv)
        if self.kayit["kredi"] < mal:
            return
        self.kayit["kredi"] -= mal
        self.kayit["yukseltmeler"][kod] = sv + 1
        bolumler.kayit_sakla(self.kayit)
        self.ses.cal("kalkan", 0.55, 1.3)
        self._hangar_butonlarini_yenile()

    def sonraki_bolume_gec(self):
        self.secili_bolumu_baslat()

    # =====================================================================
    #  HUD & RADAR GÜNCELLEME + GİRDİ YÖNETİMİ
    # =====================================================================
    def _hud_guncelle(self):
        self.nisangah.enabled = (self.asama == self.ASAMA_SAVAS)
        for (dolu, yazi), val, maks in (
            (self.bar_kalkan, self.kalkan, self.maks_kalkan),
            (self.bar_zirh, self.zirh, self.maks_zirh),
            (self.bar_kargo, self.kargo_hp, self.maks_kargo),
        ):
            oran = sinirla(val / max(1.0, maks), 0.0, 1.0)
            dolu.scale_x = max(0.004, 0.21 * oran)
            yazi.text = f"%{int(round(oran * 100))}"

        if self.asama == self.ASAMA_KALKIS:
            r_oran = 0.02
            self.txt_ilerleme.text = f"KALKIŞ: {self.bolum['kalkis']['ad'].upper()} ATMOSFERİ"
        elif self.asama == self.ASAMA_INIS:
            r_oran = 1.0
            self.txt_ilerleme.text = f"İNİŞ: {self.bolum['hedef']['ad'].upper()} ÜSSÜ"
        else:
            r_oran = sinirla(self.gemi.z / max(1.0, self.bolum["mesafe"]), 0.0, 1.0)
            kalan_d = len(self.dusmanlar)
            ek = f" | Düşman: {kalan_d}" if kalan_d > 0 else " | Koridor Açık"
            self.txt_ilerleme.text = f"ROTA: %{int(r_oran * 100)}{ek}"
        self.bar_rota.scale_x = max(0.006, 0.50 * r_oran)

        emp_str = "Hazır" if self.emp_cd <= 0.05 else f"{self.emp_cd:.0f}sn"
        self.txt_cephane.text = f"Füze (F/Sağ): {self.fuze_adet}/{self.maks_fuze} | EMP (E): {emp_str}"
        kam_ad = "1. Şahıs" if self.birinci_sahis else "3. Şahıs"
        self.txt_kredi_hud.text = f"Kredi: {self.kayit['kredi']} | Skor: {self.kayit['skor']} | {kam_ad} (V)"

        # Taktik Radar Noktaları
        for nk in self.radar_noktalar:
            nk.enabled = False
        if self.gemi is not None and self.asama == self.ASAMA_SAVAS:
            gp = self.gemi.position
            idx = 0
            for d in self.dusmanlar:
                if idx >= len(self.radar_noktalar):
                    break
                fark = d["ent"].position - gp
                rx = sinirla(fark.x / 120.0, -1.0, 1.0) * 0.064
                ry = sinirla((fark.z - 40.0) / 170.0, -1.0, 1.0) * 0.064
                nk = self.radar_noktalar[idx]
                nk.position = (rx, 0.025 + ry, 0.01)
                nk.color = C_MOR if d["boss_mu"] else C_KIRMIZI
                nk.scale = 0.013 if d["boss_mu"] else 0.008
                nk.enabled = True
                idx += 1
            for f in self.fuzeler:
                if f["oyuncu"] or idx >= len(self.radar_noktalar):
                    continue
                fark = f["ent"].position - gp
                rx = sinirla(fark.x / 120.0, -1.0, 1.0) * 0.064
                ry = sinirla((fark.z - 40.0) / 170.0, -1.0, 1.0) * 0.064
                nk = self.radar_noktalar[idx]
                nk.position = (rx, 0.025 + ry, 0.01)
                nk.color = C_ALTIN
                nk.scale = 0.007
                nk.enabled = True
                idx += 1

    def _sarsinti_ofset(self):
        if self.sarsinti <= 0.001:
            return Vec3(0, 0, 0)
        s = self.sarsinti
        return Vec3(random.uniform(-s, s), random.uniform(-s, s), 0.0)

    def duraklat_degistir(self):
        if self.asama not in (self.ASAMA_KALKIS, self.ASAMA_SAVAS, self.ASAMA_INIS):
            return
        self.duraklatildi = not self.duraklatildi
        self.duraklat_ui.enabled = self.duraklatildi

    def ekran_modu_degistir(self):
        self.tam_ekran = not self.tam_ekran
        try:
            if self.tam_ekran:
                window.borderless = True
                window.size = Vec2(EKRAN_W, EKRAN_H)
                window.position = Vec2(0, 0)
            else:
                pw, ph = int(EKRAN_W * 0.88), int(EKRAN_H * 0.86)
                window.borderless = False
                window.size = Vec2(pw, ph)
                window.position = Vec2((EKRAN_W - pw) // 2, max(24, (EKRAN_H - ph) // 2))
        except Exception:
            pass

    def input(self, key):
        if key == "f11":
            self.ekran_modu_degistir()
            return
        if key == "escape":
            if self.asama in (self.ASAMA_KALKIS, self.ASAMA_SAVAS, self.ASAMA_INIS):
                self.duraklat_degistir()
            elif self.secici_ui.enabled or self.sonuc_ui.enabled:
                self.ana_menuyu_ac()
            return

        if self.duraklatildi:
            return

        if key == "tab":
            if self.asama == self.ASAMA_KALKIS:
                self._uzay_savasina_gec()
            elif self.asama == self.ASAMA_INIS:
                self._bolum_kazanildi()
            return

        if self.asama == self.ASAMA_SAVAS:
            if key in ("right mouse down", "f"):
                self.fuze_atesle()
            elif key == "q":
                self.hedef_kilidi_degistir()
            elif key in ("e", "r"):
                self.kalkan_darbesi_kullan()
            elif key == "space" and self.tono_t <= 0.0:
                self.tono_t = 0.55
                self.tono_yon = 1.0 if held_keys["d"] or self.nisan_x >= 0 else -1.0
                self.ses.cal("itici", 0.35, 1.55)
            elif key == "v":
                self.birinci_sahis = not self.birinci_sahis
                if self.gemi:
                    self.gemi.visible = not self.birinci_sahis

    def update(self):
        dt = min(time.dt, 0.05)
        if self.duraklatildi:
            return
        self.zaman_toplam += dt
        self.sarsinti = max(0.0, self.sarsinti - dt * 1.2)

        if self.asama == self.ASAMA_MENU:
            if self.kalkis_gezegen:
                self.kalkis_gezegen.govde.rotation_y += dt * 4.5
            if self.gemi:
                self.gemi.y = -1.5 + math.sin(self.zaman_toplam * 1.6) * 0.28
                for ae in self.gemi.alevler:
                    ae.scale_z = 1.3 + 0.15 * math.sin(self.zaman_toplam * 28.0)
        elif self.asama == self.ASAMA_KALKIS:
            self._kalkis_guncelle(dt)
            self._hud_guncelle()
        elif self.asama == self.ASAMA_SAVAS:
            if self.hedef_gezegen:
                self.hedef_gezegen.govde.rotation_y += dt * 3.0
            if self.kalkis_gezegen:
                self.kalkis_gezegen.govde.rotation_y += dt * 2.5
            self._savas_guncelle(dt)
            self._hud_guncelle()
        elif self.asama == self.ASAMA_INIS:
            self._inis_guncelle(dt)
            self._hud_guncelle()

        # 360° atmosfer/uzay kubbesi her karede kamerayı takip eder
        self.gok_kubbe.position = camera.world_position
        self.gok_kubbe.setShaderInput("zaman", self.zaman_toplam)


def baslat():
    app = Ursina(
        title="Samanyolu 3B - Gezegen Savaşı: Galaktik Kargo Seferi",
        borderless=True,
        fullscreen=False,
        size=(EKRAN_W, EKRAN_H),
    )
    window.color = Color(0.01, 0.015, 0.04, 1.0)
    window.fps_counter.enabled = False
    window.entity_counter.enabled = False
    window.collider_counter.enabled = False
    window.exit_button.visible = False
    try:
        from panda3d.core import AntialiasAttrib
        application.base.render.setAntialias(AntialiasAttrib.MAuto)
    except Exception:
        pass
    oyun = GezegenSavasiOyunu()
    return app, oyun


if __name__ == "__main__":
    app, _oyun = baslat()
    app.run()
