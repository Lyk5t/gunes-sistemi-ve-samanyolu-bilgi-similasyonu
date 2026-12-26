"""30 Bölümlük Galaktik Kargo Rotası, Zorluk Eğrisi, Yükseltme ve Kayıt Sistemi.

Her bölümün varış gezegeni bir sonraki bölümün kalkış gezegenidir; böylece Bölüm 1'den
Bölüm 30'a kadar kesintisiz bir gezegenler arası kargo seferi oluşur.
"""
# =============================================================================
# PROJE      : Samanyolu 3B — Gezegen Savaşı: Galaktik Kargo Seferi
# MODÜL      : bolumler.py — 30 Bölümlük Gezegen Zinciri, Dalga/Boss ve Kayıt Backend'i
# GELİŞTİRİCİ: Sıla Nur Çetinol (Gezegen Savaşı Modülü Sorumlusu)
# KATMAN     : Saf Backend (Veri Modeli, Zorluk Eğrisi ve Kalıcı JSON Kayıt Katmanı)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) Kesintisiz Rota (GEZEGEN_ZINCIRI): 31 duraktan oluşur; Bölüm b'de Durak[b-1]'den
#      kalkılıp Durak[b]'ye inilir. Böylece Dünya'dan başlayan Kuantum Koloni Çekirdeği
#      kargosu 30. bölümde Kepler-442 Başkentine kesintisiz zincirle ulaşır.
#   2) Dinamik Zorluk & Boss Üretimi (bolum_verisi): Bölüm ilerledikçe zorluk katsayısını
#      1.0'dan 3.9'a çıkarır, 4 düşman sınıfının (Scout, Interceptor, Bomber, Cruiser)
#      dalga sayılarını hesaplar ve her 5 bölümde bir (5, 10, 15, 20, 25, 30) özel
#      Amiral Gemisi (Boss) filosunu devreye sokar.
#   3) Hangar Kayıt Sistemi (kayit_yukle / kayit_sakla): Açık bölümleri, kazanılan krediyi,
#      skoru ve 4 gemi yükseltme seviyesini (Zırh, Silah, Kalkan, Motor) savas_kayit.json
#      dosyasında kalıcı olarak saklar.
# =============================================================================
import json
import os

KAYIT_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "savas_kayit.json")

# 31 Duraklık Kesintisiz Gezegen Zinciri (Durak 0 -> Durak 1 = Bölüm 1 ... Durak 29 -> Durak 30 = Bölüm 30)
# Format: (Ad, DokuTipi, AnaRenk, (Koyu, Orta, Acik), AtmRenk, HalkaRenk, GokZenitRGB, GokUfukRGB, ZeminRGB)
GEZEGEN_ZINCIRI = [
    # --- SEKTÖR 1: İÇ GÜNEŞ SİSTEMİ (Bölüm 1-5) ---
    ("Dünya",         "dunya", "#3f8ef2", ("#123876", "#2f78d8", "#6fc488"), "#5aa9ff", None,      (0.10, 0.34, 0.72), (0.52, 0.76, 0.98), (0.20, 0.36, 0.22)),
    ("Ay Üssü",       "kaya",  "#bcb8ae", ("#44423e", "#8c8880", "#d8d4ca"), "#707888", None,      (0.02, 0.03, 0.07), (0.14, 0.16, 0.22), (0.46, 0.45, 0.43)),
    ("Venüs Kapısı",  "gaz",   "#e4b86e", ("#845824", "#cf9e52", "#f6dca4"), "#f0b458", None,      (0.46, 0.26, 0.08), (0.88, 0.62, 0.28), (0.56, 0.38, 0.18)),
    ("Merkür Madeni", "kaya",  "#9e968c", ("#3c3834", "#7e766c", "#c8c0b4"), "#8a8078", None,      (0.04, 0.03, 0.05), (0.24, 0.20, 0.18), (0.42, 0.38, 0.34)),
    ("Phobos İskelesi","kaya", "#a68974", ("#423228", "#846854", "#c6a892"), "#9c7a64", None,      (0.05, 0.03, 0.04), (0.28, 0.18, 0.14), (0.44, 0.33, 0.26)),
    ("Mars Kolonisi", "kaya",  "#cf623c", ("#5c2212", "#b84e2c", "#eb9c74"), "#e27e52", None,      (0.36, 0.14, 0.08), (0.82, 0.46, 0.28), (0.62, 0.28, 0.16)),

    # --- SEKTÖR 2: ASTEROİT KUŞAĞI & JÜPİTER (Bölüm 6-10) ---
    ("Ceres İstasyonu","kaya", "#8e929a", ("#363a40", "#72767e", "#b8bec6"), "#788496", None,      (0.03, 0.05, 0.09), (0.18, 0.22, 0.28), (0.38, 0.40, 0.44)),
    ("Io Volkanı",    "lav",   "#e8c24e", ("#5c240c", "#cf9428", "#faf08c"), "#f2b844", None,      (0.38, 0.18, 0.05), (0.86, 0.56, 0.16), (0.42, 0.26, 0.10)),
    ("Europa Buzulu", "buz",   "#d2e4f4", ("#5c748c", "#a8c6de", "#f2f8ff"), "#8cc8ff", None,      (0.08, 0.20, 0.38), (0.46, 0.68, 0.88), (0.74, 0.84, 0.94)),
    ("Ganymede Limanı","kaya", "#a89c8c", ("#484038", "#887c6e", "#cec2b2"), "#8ab2d8", None,      (0.06, 0.12, 0.22), (0.30, 0.42, 0.56), (0.48, 0.44, 0.38)),
    ("Jüpiter Kalesi","gaz",   "#d89e6c", ("#6e3e24", "#c68c5a", "#f4e0c6"), "#e6ae7a", "#b89c7c", (0.34, 0.18, 0.10), (0.82, 0.56, 0.36), (0.52, 0.34, 0.22)),

    # --- SEKTÖR 3: HALKALI DEVLER (Bölüm 11-15) ---
    ("Enceladus Gayzer","buz", "#eaf6ff", ("#6e8ca8", "#c2def2", "#ffffff"), "#9cd8ff", None,      (0.10, 0.26, 0.46), (0.58, 0.80, 0.96), (0.82, 0.90, 0.98)),
    ("Titan Denizleri","gaz",  "#e2a246", ("#6e4212", "#cc8c32", "#f6ce7e"), "#f0ad48", None,      (0.42, 0.24, 0.06), (0.86, 0.58, 0.22), (0.48, 0.34, 0.14)),
    ("Satürn Halkası","gaz",   "#e4cf96", ("#846e42", "#d0ba80", "#f8eed0"), "#ebd8a0", "#e8dcc2", (0.32, 0.26, 0.14), (0.80, 0.70, 0.48), (0.56, 0.48, 0.32)),
    ("Miranda Kanyonu","buz",  "#c2ccd8", ("#505864", "#9ca6b4", "#e4ecf4"), "#98b4d0", None,      (0.06, 0.14, 0.26), (0.36, 0.48, 0.62), (0.64, 0.70, 0.78)),
    ("Uranüs Geçidi", "gaz",   "#74d2dc", ("#2c7884", "#62c2cc", "#c4f2f6"), "#84e2ec", "#667482", (0.08, 0.34, 0.42), (0.44, 0.80, 0.86), (0.36, 0.66, 0.72)),

    # --- SEKTÖR 4: KUIPER & DIŞ SINIR (Bölüm 16-20) ---
    ("Triton Buzulu", "buz",   "#d6c8d2", ("#5c4e58", "#b4a4b0", "#f4eaf0"), "#a8c8f0", None,      (0.08, 0.16, 0.34), (0.44, 0.58, 0.82), (0.72, 0.68, 0.76)),
    ("Neptün Fırtınası","gaz", "#4672e8", ("#18308c", "#3860d6", "#88aeff"), "#6292ff", "#526488", (0.06, 0.16, 0.52), (0.32, 0.54, 0.94), (0.22, 0.38, 0.74)),
    ("Plüton Karakolu","buz",  "#c6b29e", ("#524236", "#9e8a76", "#e4d4c4"), "#88a8d4", None,      (0.04, 0.08, 0.18), (0.26, 0.34, 0.50), (0.58, 0.50, 0.44)),
    ("Eris Sınırı",   "buz",   "#dce4ee", ("#626c78", "#b4beca", "#f4f8fc"), "#9cb8dc", None,      (0.03, 0.07, 0.16), (0.24, 0.34, 0.48), (0.74, 0.78, 0.84)),
    ("Oort Sıçrama Ağı","kaya","#7e889e", ("#2c3240", "#646e84", "#aeb8ce"), "#6c92d8", "#7498c8", (0.03, 0.06, 0.16), (0.20, 0.34, 0.58), (0.34, 0.38, 0.48)),

    # --- SEKTÖR 5: YAKIN YILDIZ SİSTEMLERİ (Bölüm 21-25) ---
    ("Proxima-b",     "ekzo",  "#c86448", ("#4c1e16", "#a44a32", "#e29874"), "#e67c58", None,      (0.32, 0.10, 0.12), (0.78, 0.38, 0.30), (0.46, 0.24, 0.20)),
    ("Barnard Kalderası","lav","#df5828", ("#381208", "#a83816", "#f69844"), "#f26c34", None,      (0.36, 0.08, 0.04), (0.88, 0.36, 0.14), (0.24, 0.14, 0.12)),
    ("Sirius Kristali","buz",  "#88c8ff", ("#245288", "#5ca2e2", "#d6eeff"), "#74beff", "#a8dcff", (0.08, 0.28, 0.64), (0.48, 0.78, 1.00), (0.58, 0.78, 0.96)),
    ("Tau Ceti Okyanusu","dunya","#2888b8",("#0c3658","#1e72a4","#72cce2"),  "#4cc2e8", None,      (0.06, 0.32, 0.54), (0.38, 0.78, 0.92), (0.16, 0.42, 0.38)),
    ("Trappist-1e",   "ekzo",  "#3c9472", ("#163e32", "#327c5e", "#8cd2b0"), "#58d4a4", "#78c8b0", (0.08, 0.32, 0.28), (0.38, 0.78, 0.66), (0.18, 0.40, 0.32)),

    # --- SEKTÖR 6: GALAKTİK MERKEZ & SON TESLİMAT (Bölüm 26-30) ---
    ("Vega Prime",    "ekzo",  "#5c84e8", ("#1e2e74", "#4668cc", "#9cb8ff"), "#78a2ff", "#98b8ff", (0.10, 0.20, 0.58), (0.46, 0.64, 0.98), (0.28, 0.36, 0.62)),
    ("Altair Kalesi", "kaya",  "#b88854", ("#4e341a", "#986c3c", "#deb47e"), "#d89c58", None,      (0.28, 0.18, 0.08), (0.74, 0.54, 0.30), (0.52, 0.38, 0.22)),
    ("Cygnus Magma",  "lav",   "#e84824", ("#2e0c08", "#9e2814", "#f8843c"), "#ff5e2c", "#b84a2c", (0.34, 0.06, 0.04), (0.90, 0.30, 0.12), (0.20, 0.10, 0.08)),
    ("Orion Kapısı",  "ekzo",  "#7c62d8", ("#2a1c64", "#5e46b8", "#b49eff"), "#9a7eff", "#c2aeff", (0.18, 0.10, 0.44), (0.56, 0.42, 0.88), (0.32, 0.24, 0.52)),
    ("Kepler-442 Başkent","dunya","#38b884",("#104438","#288e68","#84e4b4"), "#52dca8", "#a4f0d0", (0.08, 0.38, 0.46), (0.44, 0.86, 0.84), (0.18, 0.46, 0.32)),
]

SEKTOR_ADLARI = [
    "Sektör 1: İç Güneş Sistemi",
    "Sektör 2: Asteroit & Jüpiter Hattı",
    "Sektör 3: Halkalı Devler Koridoru",
    "Sektör 4: Kuiper & Dış Sınır",
    "Sektör 5: Yakın Yıldız Sistemleri",
    "Sektör 6: Galaktik Merkez",
]

BOSS_TABLOSU = {
    5:  ("MARS ABLUKA KORVETİ 'ARES-I'",       520,  180, 1),
    10: ("JÜPİTER FIRTINA FIRKATEYNİ 'ZEUS'",  920,  340, 2),
    15: ("SATÜRN HALKA KRUVAZÖRÜ 'KRONOS'",    1380, 520, 3),
    20: ("DIŞ SINIR TAŞIYICISI 'NEMESIS'",     1900, 740, 4),
    25: ("YILDIZLARARASI YIKICI 'APOPHIS'",    2550, 980, 5),
    30: ("İMPARATORLUK DREADNOUGHT 'OMEGA'",   3400, 1350, 6),
}


def _gezegen_sozluk(kayit):
    ad, tip, renk, palet, atm_renk, halka, zenit, ufuk, zemin = kayit
    return {
        "ad": ad,
        "tip": tip,
        "renk": renk,
        "palet": palet,
        "atm_renk": atm_renk,
        "halka": halka,
        "zenit": zenit,
        "ufuk": ufuk,
        "zemin": zemin,
    }


def bolum_verisi(bolum_no):
    """1..30 arası bölüm numarası için tüm gezegen, mesafe, düşman dalgası ve Boss verisini döndürür."""
    b = max(1, min(30, int(bolum_no)))
    sektor_idx = (b - 1) // 5
    kalkis = _gezegen_sozluk(GEZEGEN_ZINCIRI[b - 1])
    hedef = _gezegen_sozluk(GEZEGEN_ZINCIRI[b])

    # Zorluk katsayısı: Bölüm 1'de 1.0 -> Bölüm 30'da ~3.9
    zorluk = round(1.0 + (b - 1) * 0.10, 2)
    mesafe = 1150.0 + b * 65.0
    asteroit_sayisi = 16 + int(b * 1.4) + (12 if sektor_idx == 1 else 0)

    # Her bölümde 3 dalga (Boss bölümlerinde 2 öncü dalga + Dev Boss Filosu)
    dalgalar = []
    dalga_adet = 2 if b in BOSS_TABLOSU else 3
    for d_i in range(dalga_adet):
        scout = 2 + (b // 3) + (1 if d_i > 0 else 0)
        scout = min(7, scout)
        inter = 0 if b < 3 else min(5, 1 + (b - 3) // 4 + (1 if d_i == 2 else 0))
        bomber = 0 if b < 6 else min(4, 1 + (b - 6) // 6 + (1 if d_i >= 1 and b >= 12 else 0))
        cruiser = 0 if b < 11 else min(3, 1 + (b - 11) // 8 if d_i >= 1 else (1 if b >= 22 else 0))
        dalgalar.append({
            "scout": scout,
            "interceptor": inter,
            "bomber": bomber,
            "cruiser": cruiser,
        })

    boss = None
    if b in BOSS_TABLOSU:
        b_ad, b_hp, b_sh, b_lvl = BOSS_TABLOSU[b]
        boss = {
            "ad": b_ad,
            "hp": b_hp,
            "kalkan": b_sh,
            "seviye": b_lvl,
            "eskort_scout": 2 + b_lvl // 2,
            "eskort_inter": 1 + b_lvl // 2,
        }

    odul = 120 + b * 35 + (180 if boss else 0)
    return {
        "no": b,
        "sektor": SEKTOR_ADLARI[sektor_idx],
        "kalkis": kalkis,
        "hedef": hedef,
        "zorluk": zorluk,
        "mesafe": mesafe,
        "asteroit": asteroit_sayisi,
        "dalgalar": dalgalar,
        "boss": boss,
        "odul": odul,
        "brifing": f"Kargo Aşaması {b}/30: {kalkis['ad']} -> {hedef['ad']}",
    }


VARSAYILAN_KAYIT = {
    "acik_bolum": 1,
    "secili_bolum": 1,
    "kredi": 0,
    "skor": 0,
    "yukseltmeler": {
        "zirh": 1,     # Geminin ve kargonun maksimum dayanıklılığı
        "silah": 1,    # Plazma lazer hasarı ve atış hızı
        "kalkan": 1,   # Enerji kalkanı kapasitesi ve yenilenme hızı
        "motor": 1,    # Uçuş hızı, turbo ve güdümlü füze kapasitesi
    },
}


def kayit_yukle():
    veri = json.loads(json.dumps(VARSAYILAN_KAYIT))
    if os.path.exists(KAYIT_DOSYASI):
        try:
            with open(KAYIT_DOSYASI, "r", encoding="utf-8") as f:
                okunan = json.load(f)
            veri["acik_bolum"] = max(1, min(30, int(okunan.get("acik_bolum", 1))))
            veri["secili_bolum"] = max(1, min(veri["acik_bolum"], int(okunan.get("secili_bolum", veri["acik_bolum"]))))
            veri["kredi"] = max(0, int(okunan.get("kredi", 0)))
            veri["skor"] = max(0, int(okunan.get("skor", 0)))
            if isinstance(okunan.get("yukseltmeler"), dict):
                for k in veri["yukseltmeler"]:
                    veri["yukseltmeler"][k] = max(1, min(10, int(okunan["yukseltmeler"].get(k, 1))))
        except Exception:
            pass
    return veri


def kayit_sakla(veri):
    try:
        with open(KAYIT_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def yukseltme_maliyeti(seviye):
    return 110 + (int(seviye) - 1) * 95
