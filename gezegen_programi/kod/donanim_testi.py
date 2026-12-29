"""Donanım ve responsive (ekran uyumu) testi: 100 üzerinden puan verir."""
import ctypes
import os
import platform
import time

from ursina import Entity, application, camera, window
from ursina.color import Color

from arayuz import (TEMA_ALTIN, TEMA_METIN, TEMA_SOLUK, TEMA_TEHLIKE, TEMA_VURGU, TEMA_YESIL,
                    Dugme, Yazi, panel_cerceve)

OLCUM_SURESI = 3.0      # saniye
ISINMA_SURESI = 0.5     # ilk kareler ölçüme katılmaz
ORANLAR = [("5:4", 5 / 4), ("4:3", 4 / 3), ("16:10", 16 / 10), ("16:9", 16 / 9), ("21:9", 21 / 9)]


def ram_gb():
    """Toplam RAM (GB). Okunamazsa None. Ek kütüphane gerektirmez."""
    try:
        if os.name == "nt":
            class Bellek(ctypes.Structure):
                _fields_ = [("boyut", ctypes.c_ulong), ("yuk", ctypes.c_ulong)] + \
                           [(f"a{i}", ctypes.c_ulonglong) for i in range(7)]
            b = Bellek()
            b.boyut = ctypes.sizeof(b)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(b)):
                return None
            return b.a0 / 1024 ** 3
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (OSError, ValueError, AttributeError):
        return None


def ekran_karti():
    """(ad, OpenGL sürümü, shader desteği) döndürür."""
    try:
        gsg = application.base.win.getGsg()
        return (gsg.getDriverRenderer() or "Bilinmiyor", gsg.getDriverVersion() or "?",
                bool(gsg.getSupportsBasicShaders()))
    except Exception:
        return "Bilinmiyor", "?", False


def ram_puani(gb):
    if gb is None:
        return 12
    # Sınırlar paydaki düşüm (ekran kartına ayrılan bellek) için biraz düşük tutulur
    return 25 if gb >= 15 else 22 if gb >= 7 else 14 if gb >= 3.5 else 6


def kart_puani(ad, shader):
    a = ad.lower()
    if not shader or any(s in a for s in ("llvmpipe", "gdi generic", "basic render", "softpipe", "swiftshader")):
        return 5, "yazılımsal (sürücü eksik olabilir)"
    if any(s in a for s in ("geforce", "rtx", "gtx", "quadro", "radeon rx", "radeon pro", "intel(r) arc")):
        return 30, "harici"
    if any(s in a for s in ("intel", "radeon(tm) graphics", "vega", "uhd", "iris")):
        return 20, "dahili"
    return 18, "türü tanınamadı"


def islemci_puani(n):
    return 15 if n >= 8 else 11 if n >= 4 else 7 if n >= 2 else 3


def fps_puani(fps):
    return 20 if fps >= 55 else 16 if fps >= 40 else 12 if fps >= 30 else 7 if fps >= 20 else 2


def responsive_testi(uyg):
    """Üst ve alt çubukların farklı en-boy oranlarında çakışıp çakışmadığını hesaplar.

    main.py içindeki arayuz_yerlestir / butonlari_yenile ölçülerini esas alır.
    """
    sag_butonlar = [uyg.btn_cikis, uyg.btn_hak, uyg.btn_ayar, uyg.btn_panel]
    if getattr(uyg.yz, "ac_btn", None):
        sag_butonlar.append(uyg.yz.ac_btn)
    sag_w = sum(b.scale_x for b in sag_butonlar) + .007 * (len(sag_butonlar) - 1)
    n = len(uyg.gezegenler)
    ipucu_w = uyg.alt_ipucu.width * uyg.alt_ipucu.scale_x
    zaman_yari = .285 / 2

    sonuc = []
    for ad, ar in ORANLAR:
        sorunlar = []
        kullanilabilir = max(.42, ar - .022 - .024 - sag_w - .022)
        if n:
            w = min(.086, (kullanilabilir - .124 - .142 - .006 * (n + 2) - .006) / n)
            if w < .045:
                sorunlar.append("gezegen düğmeleri çok dar")
        if -ar / 2 + .236 + .435 / 2 > -zaman_yari:
            sorunlar.append("sol alt çubuk çakışıyor")
        if ar / 2 - .020 - ipucu_w < zaman_yari:
            sorunlar.append("kısayol yazısı çakışıyor")
        sonuc.append((ad, sorunlar))
    return sonuc


class DonanimPaneli(Entity):
    def __init__(self, uyg, bitince=None):
        super().__init__(parent=camera.ui, z=-30, enabled=False)
        self.uyg, self.bitince = uyg, bitince
        Entity(parent=self, model="quad", color=Color(0, 0, 0, .6), scale=(4, 2), z=.5, collider="box")
        panel_cerceve(self, .90, .74, baslik="DONANIM & RESPONSIVE TESTİ", vurgu=TEMA_VURGU,
                      kapat=self.kapat, z=.3)
        self.puan_yazi = Yazi(parent=self, text=" ", origin=(0, 0), position=(0, .255), scale=1.9)
        self.rapor = Yazi(parent=self, text=" ", position=(-.415, .195), scale=.76, color=TEMA_METIN)
        Dugme(parent=self, text="Tekrar Test Et", position=(0, -.325), scale=(.24, .042),
              text_size=.88, color=Color(.14, .48, .66, .96), on_click=self.baslat)
        self._bas = None
        self._kare = 0
        self._olcum_bas = None

    def baslat(self):
        self.enabled = True
        self.puan_yazi.text = "Ölçülüyor..."
        self.puan_yazi.color = TEMA_SOLUK
        self.rapor.text = "Kare hızı ölçülüyor, lütfen birkaç saniye bekleyin."
        self._bas = time.perf_counter()
        self._olcum_bas = None
        self._kare = 0

    def kapat(self):
        self._bas = None
        self.enabled = False

    def update(self):
        if self._bas is None:
            return
        simdi = time.perf_counter()
        if self._olcum_bas is None:
            if simdi - self._bas >= ISINMA_SURESI:
                self._olcum_bas = simdi
            return
        self._kare += 1
        if simdi - self._olcum_bas >= OLCUM_SURESI:
            fps = self._kare / (simdi - self._olcum_bas)
            self._bas = None
            self.sonuc_goster(fps)

    def sonuc_goster(self, fps):
        gb = ram_gb()
        ad, gl, shader = ekran_karti()
        cekirdek = os.cpu_count() or 1
        p_kart, tur = kart_puani(ad, shader)
        p_ram, p_cpu, p_fps = ram_puani(gb), islemci_puani(cekirdek), fps_puani(fps)
        oranlar = responsive_testi(self.uyg)
        gecen = sum(not s for _, s in oranlar)
        p_resp = round(10 * gecen / len(oranlar))
        puan = p_kart + p_ram + p_cpu + p_fps + p_resp

        if puan >= 85:
            derece, renk = "Mükemmel", TEMA_YESIL
        elif puan >= 70:
            derece, renk = "İyi", TEMA_YESIL
        elif puan >= 50:
            derece, renk = "Orta", TEMA_ALTIN
        else:
            derece, renk = "Zayıf", TEMA_TEHLIKE
        self.puan_yazi.text = f"{puan} / 100  -  {derece}"
        self.puan_yazi.color = renk

        satirlar = [
            f"Ekran kartı ({p_kart}/30): {ad[:46]}",
            f"    Tür: {tur}   OpenGL: {gl[:28]}",
            f"RAM ({p_ram}/25): " + (f"{gb:.1f} GB" if gb else "okunamadı"),
            f"İşlemci ({p_cpu}/15): {cekirdek} iş parçacığı  {platform.machine()}",
            f"Kare hızı ({p_fps}/20): {fps:.0f} FPS",
            f"Responsive ({p_resp}/10): {gecen}/{len(oranlar)} ekran oranı sorunsuz",
        ]
        for ad_oran, sorun in oranlar:
            satirlar.append(f"    {ad_oran}: " + (", ".join(sorun) if sorun else "uygun"))
        satirlar.append(f"Pencere: {int(window.size[0])} x {int(window.size[1])}")
        self.rapor.text = "\n".join(satirlar)
        if self.bitince:
            self.bitince(puan)
