"""Harici ses dosyası gerektirmeyen prosedürel uzay savaş ses sentezleyicisi.

Çalışma anında hafif WAV efektlerini (lazer, füze, patlama, kalkan, kalkış/iniş iticisi, zafer)
bellekte sentezleyip geçici ses önbelleğinden Panda3D aracılığıyla düşük gecikmeyle çalar.
"""
# =============================================================================
# PROJE      : Samanyolu 3B — Gezegen Savaşı: Galaktik Kargo Seferi
# MODÜL      : ses_efekt.py — Matematiksel Savaş ve İtici Ses Sentezleyicisi
# GELİŞTİRİCİ: Sıla Nur Çetinol (Gezegen Savaşı Modülü Sorumlusu)
# KATMAN     : Backend (Sayısal Ses Sentezi ve Önbellek Yöneticisi)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   - Harici hiçbir ses dosyasına bağımlı kalmadan ilk açılışta 6 farklı WAV sesini
#     22.050 Hz 16-bit PCM dalga matematiğiyle üretip _ses_onbellek klasörüne yazar:
#       1) lazer  : 980 Hz -> 280 Hz frekans süpürmeli (frequency sweep) plazma darbesi
#       2) fuze   : Yükselen türbin frekansı + alçak geçiren filtreli roket yakıt gürültüsü
#       3) patlama: Düşük frekanslı bas şoku + filtrelenmiş yıkım gürültüsü
#       4) kalkan : Çift harmonikli elektromanyetik rezonans çınlaması
#       5) itici  : Sinüs zarflı atmosfer kalkış/re-entry motor gürlemesi
#       6) zafer  : Do-Mi-Sol-Do (C5) majör arpej akoru
# =============================================================================
import math
import os
import random
import struct
import wave

SES_KLASOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ses_onbellek")


def _wav_yaz(yol, ornekler, sr=22050):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    ham = bytearray()
    for v in ornekler:
        iv = max(-32767, min(32767, int(v * 32767.0)))
        ham.extend(struct.pack("<h", iv))
    with wave.open(yol, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(ham))


def sesleri_hazirla():
    """Tüm oyun seslerini ilk açılışta milisaniyeler içinde üretir."""
    os.makedirs(SES_KLASOR, exist_ok=True)
    sr = 22050
    dosyalar = {}

    # 1) Plazma Lazer
    p_lazer = os.path.join(SES_KLASOR, "lazer.wav")
    if not os.path.exists(p_lazer):
        n = int(sr * 0.13)
        orn = []
        faz = 0.0
        for i in range(n):
            t = i / sr
            zarf = (1.0 - i / n) ** 1.7
            frek = 980.0 - 700.0 * (i / n)
            faz += 2.0 * math.pi * frek / sr
            orn.append((math.sin(faz) * 0.72 + math.sin(faz * 2.03) * 0.28) * zarf * 0.55)
        _wav_yaz(p_lazer, orn, sr)
    dosyalar["lazer"] = p_lazer

    # 2) Güdümlü Füze Fırlatma
    p_fuze = os.path.join(SES_KLASOR, "fuze.wav")
    if not os.path.exists(p_fuze):
        R = random.Random(7)
        n = int(sr * 0.34)
        orn = []
        faz = 0.0
        prev = 0.0
        for i in range(n):
            u = i / n
            zarf = min(1.0, u * 8.0) * ((1.0 - u) ** 1.2)
            frek = 210.0 + 460.0 * u
            faz += 2.0 * math.pi * frek / sr
            gur = R.uniform(-1.0, 1.0)
            prev = prev * 0.72 + gur * 0.28
            orn.append((prev * 0.65 + math.sin(faz) * 0.35) * zarf * 0.65)
        _wav_yaz(p_fuze, orn, sr)
    dosyalar["fuze"] = p_fuze

    # 3) Uzay Patlaması
    p_pat = os.path.join(SES_KLASOR, "patlama.wav")
    if not os.path.exists(p_pat):
        R = random.Random(19)
        n = int(sr * 0.55)
        orn = []
        lp = 0.0
        for i in range(n):
            u = i / n
            t = i / sr
            zarf = (1.0 - u) ** 2.1
            lp = lp * 0.88 + R.uniform(-1.0, 1.0) * 0.12
            alt = math.sin(2.0 * math.pi * (82.0 - 48.0 * u) * t) * 0.55
            orn.append(max(-1.0, min(1.0, (lp * 1.4 + alt) * zarf * 0.85)))
        _wav_yaz(p_pat, orn, sr)
    dosyalar["patlama"] = p_pat

    # 4) Enerji Kalkanı / Darbe
    p_kal = os.path.join(SES_KLASOR, "kalkan.wav")
    if not os.path.exists(p_kal):
        n = int(sr * 0.28)
        orn = []
        for i in range(n):
            t = i / sr
            u = i / n
            zarf = min(1.0, u * 10.0) * (1.0 - u) ** 1.4
            s = math.sin(2.0 * math.pi * (320.0 + 260.0 * u) * t) + 0.5 * math.sin(2.0 * math.pi * 640.0 * t)
            orn.append(s * 0.38 * zarf)
        _wav_yaz(p_kal, orn, sr)
    dosyalar["kalkan"] = p_kal

    # 5) Atmosfer Giriş / Kalkış İticisi (Roar)
    p_itici = os.path.join(SES_KLASOR, "itici.wav")
    if not os.path.exists(p_itici):
        R = random.Random(33)
        n = int(sr * 0.95)
        orn = []
        lp = 0.0
        for i in range(n):
            u = i / n
            t = i / sr
            zarf = math.sin(u * math.pi) ** 0.75
            lp = lp * 0.91 + R.uniform(-1.0, 1.0) * 0.09
            turbin = math.sin(2.0 * math.pi * (95.0 + 55.0 * u) * t) * 0.35
            orn.append((lp * 1.3 + turbin) * zarf * 0.65)
        _wav_yaz(p_itici, orn, sr)
    dosyalar["itici"] = p_itici

    # 6) Bölüm Tamamlandı / Zafer Akoru
    p_zaf = os.path.join(SES_KLASOR, "zafer.wav")
    if not os.path.exists(p_zaf):
        n = int(sr * 0.75)
        orn = []
        notalar = (261.63, 329.63, 392.00, 523.25)
        for i in range(n):
            t = i / sr
            u = i / n
            zarf = min(1.0, u * 12.0) * ((1.0 - u) ** 1.1)
            idx = min(3, int(u * 4.2))
            f = notalar[idx]
            s = math.sin(2.0 * math.pi * f * t) * 0.6 + math.sin(2.0 * math.pi * f * 1.5 * t) * 0.25
            orn.append(s * zarf * 0.50)
        _wav_yaz(p_zaf, orn, sr)
    dosyalar["zafer"] = p_zaf

    return dosyalar


class SesYoneticisi:
    def __init__(self, base_app):
        self.base = base_app
        self.sfx = {}
        try:
            from panda3d.core import Filename
            yollar = sesleri_hazirla()
            for k, yol in yollar.items():
                s = self.base.loader.loadSfx(Filename.fromOsSpecific(yol))
                self.sfx[k] = s
        except Exception:
            self.sfx = {}

    def cal(self, ad, ses_seviyesi=0.55, hiz=1.0):
        s = self.sfx.get(ad)
        if s is None:
            return
        try:
            s.setVolume(max(0.0, min(1.0, float(ses_seviyesi))))
            s.setPlayRate(max(0.4, min(2.4, float(hiz))))
            s.play()
        except Exception:
            pass
