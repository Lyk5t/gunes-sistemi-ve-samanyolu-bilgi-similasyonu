"""Bilimsel Astrobiyoloji, İç Kompozisyon Fiziği ve 120 Türlük Evrim Kataloğu.

26 gezegen mühendisliği parametresini destekler:
  - İç Kompozisyon: Demir çekirdek %, Silikat manto %, Su/Buz %, Hidrojen-Helyum zarfı %
  - Fizik & ESI: Yoğunluk, Kütle, Yüzey Yerçekimi, Kaçış Hızı ve Dünya Benzerlik İndeksi (ESI)
  - Atmosfer & İklim: Gaz bileşimi, Basınç, Sıcaklık, Sera katsayısı, Bulut %, Ozon %, Rüzgâr
  - Yörünge & Dönüş: Gün uzunluğu, Dönüş yönü / Gelgit kilidi, Eksen eğikliği, Dışmerkezlik, Manyetik alan (Gauss)
  - Jeoloji & Yüzey: Yüzey kimyası, Su/Okyanus %, Ova/Düzlük %, Dağ rölyefi, Tektonik iç ısı, Albedo, Yıldız ışığı

12 Temel Vücut Planı (Bauplan) x 10 Ekolojik Niş = 120 Benzersiz Canlı Türü Arketipi üretir.
"""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : astrobiyoloji.py — Gezegen Mühendisliği Fiziği, ESI ve 120 Tür Evrim Motoru
# GELİŞTİRİCİ: Elif Özen (Yeni Gezegen Oluşturma & Astrobiyoloji Laboratuvarı Sorumlusu)
# KATMAN     : Saf Backend (Grafik motorundan %100 bağımsız Astrofizik ve Biyosfer Hesaplama)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) İç Yapı Fiziği: Demir çekirdek, Silikat manto, Yüksek basınçlı Buz ve H/He Gaz
#      yüzdelerinden gezegenin ortalama yoğunluğunu (g/cm³), küresel hacimden kütlesini,
#      Newton çekim yasasıyla yüzey yerçekimini (g = G*M/R²) ve kaçış hızını hesaplar.
#   2) ESI (Earth Similarity Index): Yarıçap, yoğunluk, kaçış hızı ve yüzey sıcaklığını
#      ağırlıklı geometrik ortalamayla Dünya'ya kıyaslayıp %0-%100 arası indeks üretir.
#   3) 120 Türlük Evrim Matrisi: 12 Temel Vücut Planı (Bauplan) ile 10 Ekolojik Nişi
#      çaprazlayarak 120 benzersiz canlı DNA şablonu oluşturur ve gezegenin yerçekimi,
#      su oranı, yıldız ışığı ve yüzey kimyasına en uygun türleri deterministik seçer.
# =============================================================================
import math

ATMOSFER_GAZLARI = {
    "Yok": [("Diğer", 100)],
    "Oksijen-Azot": [("Azot", 76), ("Oksijen", 22), ("Argon", 1.5), ("Diğer", 0.5)],
    "CO2 Sera": [("Karbondioksit", 92), ("Azot", 6), ("Diğer", 2)],
    "Azot-Metan": [("Azot", 90), ("Metan", 8), ("Hidrojen", 2)],
    "Hidrojen-Helyum": [("Hidrojen", 86), ("Helyum", 13), ("Metan", 1)],
    "Kükürt/Volkanik": [("Karbondioksit", 68), ("Diğer", 28), ("Azot", 4)],
    "Amonyak-Azot": [("Azot", 74), ("Diğer", 22), ("Hidrojen", 4)],
}

ATMOSFER_RENK = {
    "Yok": "#667080",
    "Oksijen-Azot": "#5aa9ff",
    "CO2 Sera": "#e6a45c",
    "Azot-Metan": "#e8a84e",
    "Hidrojen-Helyum": "#9cc8f0",
    "Kükürt/Volkanik": "#d88a3c",
    "Amonyak-Azot": "#b89ce8",
}

YUZEY_KIMYALARI = [
    "Silikat-Kaya",
    "Demir Oksit",
    "Su Buzu",
    "Karbon / Organik",
    "Bazalt-Volkanik",
    "Kükürt-Tuz",
]

# =====================================================================
#  12 TEMEL VÜCUT PLANI (BAUPLAN) x 10 EKOLOJİK NİŞ = 120 CANLI TÜRÜ
# =====================================================================
BAUPLANLAR = [
    ("tetrapod",   "Tetrapod (4 Ayaklı)"),
    ("biped",      "Biped (2 Ayaklı Koşucu)"),
    ("hexapod",    "Heksapod (6 Bacaklı)"),
    ("octopod",    "Oktopod (8 Bacaklı Zırhlı)"),
    ("serpentine", "Serpentin (Kıvrılan Solucan/Yılan)"),
    ("aeromanta",  "Aeromanta (Çift Kanatlı Süzücü)"),
    ("quadwing",   "Kuadkanat (4 Kanatlı Uçucu)"),
    ("aerostat",   "Aerostat (Gaz Keseli Balon-Medüz)"),
    ("cephalopod", "Sefalopod (Dokunaçlı Gezgin)"),
    ("radial",     "Radyal (5 Kollu Yıldız Simetrili)"),
    ("aquatic",    "Akuatik (Yüzgeçli Deniz Canlısı)"),
    ("sentient",   "Sentient (Zeki Uygarlık Türü)"),
]

NISLER = [
    ("otcul",      "Ova Otçulu",         dict(boyut=1.15, sirt="horguclu",  bas="boynuz",   kuyruk="uzun",    davranis="otcul")),
    ("yirtici",    "Zirve Avcısı",       dict(boyut=1.25, sirt="dikenli",   bas="cene",     kuyruk="kamci",   davranis="avci")),
    ("kosucu",     "Bozkır Koşucusu",    dict(boyut=0.92, sirt="yelken",    bas="ibik",     kuyruk="yelpaze", davranis="urkek")),
    ("zirhli",     "Ağır Zırhlı",        dict(boyut=1.35, sirt="plakali",   bas="kalkan",   kuyruk="topuz",   davranis="sakin")),
    ("biyolumin",  "Gece Işıldayanı",    dict(boyut=1.05, sirt="isikli",    bas="fener",    kuyruk="catalli", davranis="merakli")),
    ("megafauna",  "Dev Megafauna",      dict(boyut=1.95, sirt="yelken",    bas="tac",      kuyruk="uzun",    davranis="sakin")),
    ("suru",       "Cüce Sürü Canlısı",  dict(boyut=0.62, sirt="duz",       bas="anten",    kuyruk="kisa",    davranis="urkek")),
    ("kristal",    "Mineral Sırtlı",     dict(boyut=1.18, sirt="kristal",   bas="siklop",   kuyruk="topuz",   davranis="sakin")),
    (" suzucu",    "Fırtına Süzücüsü",   dict(boyut=1.10, sirt="zarli",     bas="gaga",     kuyruk="yelpaze", davranis="gezgin")),
    ("termofil",   "Jeotermal Uyumlu",   dict(boyut=1.00, sirt="dikenli",   bas="cokgoz",   kuyruk="catalli", davranis="merakli")),
]

# 12 x 10 = 120 özel Türkçe bilimsel tür adı
_OZEL_ADLAR = {
    "tetrapod":   ["Ova Boynuzlusu", "Kılıç-Çeneli Avcı", "Yelken-Sırtlı Bozkır Geyiği", "Kaya-Sırtlı Ankilopod",
                   "Gece-Parlayan Orman Gezgini", "Dev Plato Titanı", "Çevik Çayır Sürüsü", "Silikat-Zırhlı Tekgöz",
                   "Rüzgâr-Yeleli Vadi Koşucusu", "Kaldera Sırt-Dikenlisi"],
    "biped":      ["Uzun-Gagalı Çayır Yürüyücüsü", "Keskin-Pençeli Alfa Raptor", "İbikli Kumul Koşucusu", "Kemik-Miğferli İkiayaklı",
                   "Fosforlu Alacakaranlık Avcısı", "Dev Strider Kuş-Devası", "Cüce Sıçrayan Sürücül", "Obsidyen-Taçlı İkiayaklı",
                   "Yelpaze-Kuyruk Planörcü", "Kükürt-Vadisi İkiayaklısı"],
    "hexapod":    ["Altı-Bacaklı Yaprak Biçici", "Çift-Kıskaçlı Mızrak Böceği", "Bozkır Çekirge-Atı", "Kale-Kabuklu Altıayak",
                   "Neon-Sırtlı Mağara Heksapodu", "Dev Kanyon Yürüyen-Kalesi", "Cüce Koloni İşçisi", "Kuvars-Kabuklu Madenci",
                   "Zar-Sırtlı Rüzgâr Böceği", "Magma-Kenarı Termo-Böcek"],
    "octopod":    ["Sekiz-Ayaklı Yosun Tırmıkçısı", "Pusu Örümcek-Yengeci", "Düzlük Kayıcı Oktopod", "Bazalt-Kubbeli Ağır Yengeç",
                   "Derin-Gölge Biyo-Örümceği", "Dev Zırhlı Krater Örümceği", "Hızlı Çakıl Yengeci", "Kristal-Sırtlı Sekizayak",
                   "Yassı Fırtına Tutunucusu", "Hidrotermal Baca Yengeci"],
    "serpentine": ["Çayır-Yüzen Otçul Yılan", "Boğucu Alfa Kum-Ejderi", "Kumul S-Kıvrılanı", "Plaka-Zırhlı Kaya Solucanı",
                   "Işıklı Şerit-Yılan", "Dev Levha-Yaran Leviathan", "İnce Toprak-Sürü Solucanı", "Mermer-Pullu Kanyon Yılanı",
                   "Hava-Akımı Süzülen Engerek", "Volkanik Kül Solucanı"],
    "aeromanta":  ["Gökyüzü Plankton Süzücüsü", "Dalıcı Bulut Kartalı", "Alçak-Ova Rüzgâr Mantası", "Kalın-Kanatlı Fırtına Kalkanı",
                   "Aurora-Kanatlı Gece Mantası", "Dev Gökyüzü Balina-Mantası", "Sürü Kırlangıç-Mantası", "Prizma-Kanatlı Işık Süzücü",
                   "Jet-Akımı Süper Planörü", "Termal-Buhar Yükselicisi"],
    "quadwing":   ["Dört-Kanatlı Polen Süzücü", "Çift-Zarlı Gök Mızrakçısı", "Hızlı Vadi Yusufçuğu", "Kabuk-Göğüslü Dörtkanat",
                   "Biyolüminesans Fener-Sineği", "Dev İmparator Ejder-Sineği", "Mikro-Bulut Sürü Uçucusu", "Mika-Kanatlı Parlak Uçucu",
                   "Kasırga-Dengeli Dörtkanat", "Kaldera Duman Uçucusu"],
    "aerostat":   ["Hidrojen-Keseli Bulut Otçulu", "Elektrik-Dokunaçlı Avcı Medüz", "Alize-Rüzgârı Balon Gezgini", "Zırh-Kubbeli Hava Şamandırası",
                   "Gece-Feneri Gök Denizanası", "Dev Stratosfer Zeplin-Medüzü", "Mini Gaz-Keseli Sürü Küresi", "Silikat-Ağlı Yüzen Kristal",
                   "Jet-Kuşağı Fırtına Balonu", "Metan-Pusu Yüzen Medüzü"],
    "cephalopod": ["Yosun-Emici Kara Ahtapotu", "Kamçı-Kollu Pusu Sefalopodu", "Yaylanan Bozkır Mürekkepbalığı", "Kabuklu Nautilus Gezgini",
                   "Kromofor-Işıklı Gece Ahtapotu", "Dev Dokunaçlı Kraken-Gezgin", "Cüce Kıyı Polip-Gezgini", "Mineral-Kabuklu Amonit",
                   "Yelken-Mantolu Rüzgâr Ahtapotu", "Termal-Çamur Dokunaçlısı"],
    "radial":     ["Beş-Kollu Çayır Yıldızı", "Döner-Bıçaklı Çark Avcısı", "Yuvarlanan Bozkır Yıldızı", "Kubbe-Merkezli Zırh Yıldızı",
                   "Yıldız-Işığı Biyo-Ekinoderm", "Dev Monolit Denizyıldızı-Gezgin", "Küçük Kıyı Yıldız-Sürüsü", "Geometrik Kristal Yıldız",
                   "Rüzgâr-Çarkı Süzülen Radyal", "Kükürt-Gülü Radyal Koloni"],
    "aquatic":    ["Alg-Süzücü Balina-Balığı", "Keskin-Yüzgeçli Okyanus Avcısı", "Uçan-Yüzgeçli Dalga Yarışçısı", "Zırh-Başlı Dunkleosteus",
                   "Abisal Fener-Leviathanı", "Dev Okyanus İmparator-Balinası", "Gümüş-Sürü Mercan Balığı", "Sedef-Plakalı Resif Yüzücüsü",
                   "Köpük-Sıçrayan Kanatlı Yunus", "Buz-Altı Hidrotermal Yüzücü"],
    "sentient":   ["Barışçıl Ova Kolonisti", "Avcı-Klan Savaşçı Soyu", "Uzun-Bacaklı Bozkır Bilgesi", "Ağır-Yerçekimi Zırhlı Mühendisi",
                   "Biyo-Işıklı Telepatik Soy", "Uzun-Boylu Düşük-g Elçisi", "Çevik Komünal Gözlemci", "Silikat-Simbiyotik Tekno-Tür",
                   "Atmosfer-Gezgini Kubbe Halkı", "Jeotermal-Kubbe Uygarlığı"],
}

TUR_KATALOGU = []
for b_idx, (b_kod, b_etiket) in enumerate(BAUPLANLAR):
    for n_idx, (n_kod, n_etiket, mod) in enumerate(NISLER):
        tur_no = b_idx * 10 + n_idx + 1
        ad_tr = _OZEL_ADLAR[b_kod][n_idx]
        TUR_KATALOGU.append({
            "id": tur_no,
            "ad": ad_tr,
            "bauplan": b_kod,
            "bauplan_ad": b_etiket,
            "nis": n_kod.strip(),
            "nis_ad": n_etiket,
            "boyut": mod["boyut"],
            "sirt": mod["sirt"],
            "bas": mod["bas"],
            "kuyruk": mod["kuyruk"],
            "davranis": mod["davranis"],
        })


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Elif Özen | KATMAN: Backend (Gezegen İç Yapı ve Kütleçekim Fiziği)]
# KOD BLOĞU : kompozisyondan_yogunluk(...), fizik_hesapla(...), esi_hesapla(...)
# NASIL ÇALIŞIR?:
#   - kompozisyondan_yogunluk(): 4 iç katman yüzdesini normalize eder, maddelerin
#     fiziksel öz ağırlıklarıyla (Fe: 7.95, Si: 3.95, Buz: 1.45, H/He: 0.85 g/cm³)
#     çarpar; gaz zarfı %25'i aşarsa atmosfer şişmesi nedeniyle yoğunluğu düşürür.
#   - fizik_hesapla(): V = (4/3)*pi*R³ hacminden kütleyi (kg ve Dünya kütlesi),
#     g = G*M/R² formülüyle yüzey yerçekimini (m/s²) ve v_e = karekök(2*G*M/R) ile
#     atmosfer tutma kapasitesini belirleyen kaçış hızını (km/s) hesaplar.
#   - esi_hesapla(): Astrofizik literatüründeki 4 parametreli Dünya Benzerlik İndeksi
#     denklemini (ağırlıklar: yarıçap 0.57, yoğunluk 1.07, kaçış hızı 0.70, K sıcaklık 5.58)
#     çalıştırarak %0 ile %100 arasında bilimsel benzerlik puanı döndürür.
# -----------------------------------------------------------------------------
def kompozisyondan_yogunluk(demir, silikat, buz, gaz):
    """Gezegenin iç yapı yüzdelerinden ortalama yoğunluk (g/cm³) hesaplar."""
    d, s, b, g = max(0.0, float(demir)), max(0.0, float(silikat)), max(0.0, float(buz)), max(0.0, float(gaz))
    top = d + s + b + g
    if top < 1e-3:
        return 5.5
    d, s, b, g = d / top, s / top, b / top, g / top
    # Demir ~7.9, Silikat ~3.9, Yüksek basınçlı Buz/Su ~1.45, H/He gaz zarfı ~0.85 g/cm³
    yog = d * 7.95 + s * 3.95 + b * 1.45 + g * 0.85
    # Büyük gaz oranı gezegeni şişirip ortalama yoğunluğu düşürür
    if g > 0.25:
        yog *= (1.0 - 0.32 * min(1.0, (g - 0.25) / 0.65))
    return round(max(0.5, min(13.5, yog)), 2)


def fizik_hesapla(cap_km, yogunluk_gcm3):
    """Çap (km) ve ortalama yoğunluktan kütle, yerçekimi, kaçış hızı ve Dünya Benzerlik İndeksi (ESI) bileşenlerini hesaplar."""
    r_m = max(100.0, float(cap_km) * 0.5) * 1000.0
    rho = max(0.3, float(yogunluk_gcm3)) * 1000.0
    hacim = (4.0 / 3.0) * math.pi * (r_m ** 3)
    kutle_kg = hacim * rho
    kutle_dunya = kutle_kg / 5.9722e24
    g = 6.6743e-11 * kutle_kg / (r_m * r_m)
    kacis_kms = math.sqrt(2.0 * 6.6743e-11 * kutle_kg / r_m) / 1000.0
    return {
        "kutle": round(kutle_dunya, 2 if kutle_dunya < 10 else 1),
        "cekimi": round(max(0.05, min(60.0, g)), 2),
        "kacis_kms": round(kacis_kms, 2),
    }


def esi_hesapla(yaricap_km, yogunluk, kacis_kms, sicak_c):
    """Bilimsel Earth Similarity Index (ESI — Dünya Benzerlik İndeksi, %0-%100) formülü."""
    r_e, d_e, v_e, t_e = 6371.0, 5.51, 11.19, 288.15
    r = max(100.0, float(yaricap_km))
    d = max(0.3, float(yogunluk))
    ve = max(0.1, float(kacis_kms))
    tk = max(20.0, float(sicak_c) + 273.15)

    # Açıklama: Tek bir özelliğin Dünya benzerlik puanını hesaplar
    def _parca(x, xe, w):
        return max(0.0, 1.0 - abs((x - xe) / (x + xe))) ** (w / 4.0)

    esi = _parca(r, r_e, 0.57) * _parca(d, d_e, 1.07) * _parca(ve, v_e, 0.70) * _parca(tk, t_e, 5.58)
    return int(round(max(0.0, min(100.0, esi * 100.0))))


# Açıklama: Gaz oranları ve basınca göre atmosfer tipini belirler
def atmosfer_tipi_bul(v):
    if v.get("atm_tip"):
        return v["atm_tip"]
    basinc = float(v.get("basinc", 0.0))
    atm_k = float(v.get("atm_k", 0.0))
    if basinc < 1e-4 and atm_k < 0.05:
        return "Yok"
    gazlar = dict(v.get("gazlar", []))
    if gazlar.get("Oksijen", 0) >= 12:
        return "Oksijen-Azot"
    if gazlar.get("Hidrojen", 0) >= 60:
        return "Hidrojen-Helyum"
    if gazlar.get("Metan", 0) >= 3 and gazlar.get("Azot", 0) >= 50:
        return "Azot-Metan"
    if gazlar.get("Karbondioksit", 0) >= 50:
        return "CO2 Sera"
    return "Kükürt/Volkanik"


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Elif Özen | KATMAN: Backend (Gezegen Sınıflandırma ve Evrim Seçimi)]
# KOD BLOĞU : gezegen_sinif_ve_renk(...), _ekosistem_turleri_sec(...), analiz_et(...)
# NASIL ÇALIŞIR?:
#   - gezegen_sinif_ve_renk(): Kullanıcı gelişmiş mühendislik ayarlarını açıp "Manuel"
#     moda geçtiğinde; gaz zarfı, sıcaklık, su yüzdesi ve iç ısıya bakarak gezegenin
#     gerçek sınıfını (Gaz devi, Buz devi, Lav, Okyanus, Buz, Dünya Benzeri, Çöl, Kayalık)
#     ve pembe gibi yapay renkler barındırmayan bilimsel renk paletini otomatik belirler.
#   - _ekosistem_turleri_sec(): Düşük yerçekiminde (<6.2 m/s²) iki ayaklı koşucu ve
#     uçucu türleri; yüksek yerçekiminde (>13.5 m/s²) 6-8 bacaklı basık zırhlı türleri;
#     okyanus dünyalarında yüzgeçli/dokunaçlı türleri 120 türlük katalogdan seçer.
#   - analiz_et(): Tüm 26-28 parametreyi birleştirip yaşanabilirlik yüzdesini (%0-100),
#     biyokimya tipini (Karbon-Su, Sıvı Metan, Kemosentetik, Hipertermofil) ve zeki
#     uygarlık durumunu (%80+ skor, >=3.8 milyar yıl yaş, Oksijen-Azot, manyetik kalkan) üretir.
# -----------------------------------------------------------------------------
def gezegen_sinif_ve_renk(v):
    """Fiziksel ve kimyasal özelliklerden gerçekçi gezegen sınıfını, rengini, paletini ve doku tipini üretir."""
    tur = v.get("tur_ad", "Kayalık")
    cap = float(v.get("yaricap_km", 6371.0)) * 2.0
    yog = float(v.get("yogunluk", 5.5))
    sic = float(v.get("sicak", 15.0))
    su = float(v.get("su_orani", 0.0))
    bas = float(v.get("basinc", 1.0))
    gaz_zarf = float(v.get("gaz_oran", 0.0))
    atm = atmosfer_tipi_bul(v)
    kimya = v.get("kimya", "Silikat-Kaya")
    tektonik_isi = float(v.get("ic_isi", 1.0)) if "ic_isi" in v else (2.0 if v.get("tektonik") == "Yüksek" else 1.0)

    if tur == "Manuel":
        if gaz_zarf >= 35.0 or (cap >= 45000 and yog <= 2.4) or (atm == "Hidrojen-Helyum" and bas >= 6.0 and yog <= 2.5):
            sinif = "Buz devi" if (sic <= -110.0 and cap < 75000 and gaz_zarf < 65.0) else "Gaz devi"
        elif sic >= 180.0 or (kimya == "Bazalt-Volkanik" and sic >= 95.0 and tektonik_isi >= 1.8):
            sinif = "Lav"
        elif su >= 82.0 and -15.0 <= sic <= 75.0:
            sinif = "Okyanus"
        elif (sic <= -30.0 and (su >= 20.0 or kimya == "Su Buzu")) or (kimya == "Su Buzu" and sic <= 0.0):
            sinif = "Buz"
        elif su >= 25.0 and -15.0 <= sic <= 65.0 and bas >= 0.15:
            sinif = "Dünya Benzeri"
        elif kimya in ("Demir Oksit", "Kükürt-Tuz") or (su <= 15.0 and sic >= 15.0 and bas >= 0.05):
            sinif = "Çöl"
        else:
            sinif = "Kayalık"
    else:
        sinif = tur

    if sinif == "Gaz devi":
        if sic >= 120.0:
            renk, pal = "#c97448", ("#5c2814", "#b55d34", "#e8a878")
        elif atm == "Hidrojen-Helyum" and sic <= -130.0:
            renk, pal = "#e2cf9a", ("#8c7448", "#d4be84", "#f5ebd0")
        else:
            renk, pal = "#d8a472", ("#6e442b", "#c99a6a", "#f2e4cc")
        doku = "gaz"
    elif sinif == "Buz devi":
        if sic <= -195.0:
            renk, pal = "#4c78e8", ("#1a3699", "#3c62db", "#88a8ff")
        else:
            renk, pal = "#78d2dc", ("#549fa8", "#88d4dc", "#c8f2f5")
        doku = "gaz"
    elif sinif == "Okyanus":
        renk, pal = "#2c78c8", ("#103668", "#266db8", "#7cc2e8")
        doku = "dunya"
    elif sinif == "Dünya Benzeri":
        if kimya == "Demir Oksit":
            renk, pal = "#5c8c78", ("#384e3c", "#588868", "#a8c8b4")
        elif kimya == "Karbon / Organik":
            renk, pal = "#3c8468", ("#1d4438", "#387c5e", "#8cc4a6")
        elif kimya == "Kükürt-Tuz":
            renk, pal = "#689872", ("#3d5c3a", "#789e58", "#c8d89c")
        else:
            renk, pal = "#4a94e8", ("#245c96", "#468cd8", "#96c8f2")
        doku = "dunya"
    elif sinif == "Buz":
        if atm == "Azot-Metan" and bas >= 0.4:
            renk, pal = "#dba04a", ("#744a18", "#cc8f38", "#f2ce84")
            doku = "gaz"
        else:
            renk, pal = "#cde2f2", ("#6c869c", "#b8d2e6", "#f0f7fc")
            doku = "kaya"
    elif sinif == "Lav":
        renk, pal = "#d85a2a", ("#38160d", "#a83e1c", "#f09648")
        doku = "kaya"
    elif sinif == "Çöl":
        if atm == "CO2 Sera" and bas >= 8.0:
            renk, pal = "#dfb874", ("#966d32", "#d4ab62", "#f4e0b2")
            doku = "gaz"
        elif kimya == "Kükürt-Tuz":
            renk, pal = "#d6b85c", ("#6e581e", "#bfa044", "#f0dc8c")
            doku = "kaya"
        else:
            renk, pal = "#d47242", ("#5c2a16", "#be5b32", "#e8a478")
            doku = "kaya"
    else:
        if kimya == "Demir Oksit":
            renk, pal = "#b86442", ("#4e2618", "#9c5234", "#d69272")
        elif kimya == "Karbon / Organik":
            renk, pal = "#68645e", ("#282624", "#56524c", "#8e8980")
        elif kimya == "Bazalt-Volkanik":
            renk, pal = "#786a62", ("#2e2622", "#665850", "#a6948a")
        elif kimya == "Kükürt-Tuz":
            renk, pal = "#c4b268", ("#594e24", "#a3924c", "#dfd08e")
        elif kimya == "Su Buzu":
            renk, pal = "#b8cad8", ("#546674", "#98aec0", "#dce8f2")
        else:
            renk, pal = "#a29c92", ("#423f3a", "#888279", "#c8c2b6")
        doku = "kaya"

    return {"sinif": sinif, "renk": renk, "palet": pal, "doku": doku}


def _ekosistem_turleri_sec(v, skor, tur_sinif, uygarlik=False):
    """Gezegenin fizik, atmosfer, ışık ve kimyasına göre 120 tür kataloğundan 2-4 uyumlu tür seçer."""
    ad = v.get("ad", "Gezegen")
    cekimi = float(v.get("cekimi", 9.81))
    basinc = float(v.get("basinc", 1.0))
    sicak = float(v.get("sicak", 15.0))
    su = float(v.get("su_orani", 50.0))
    isik = float(v.get("isik", 1.0))
    ruzgar = float(v.get("ruzgar", 20.0))
    kimya = v.get("kimya", "Silikat-Kaya")
    ic_isi = float(v.get("ic_isi", 1.0))

    # Uygun bauplan havuzu (gezegen fiziğine göre ağırlıklı)
    uygun_b = []
    if tur_sinif in ("Gaz devi", "Buz devi"):
        uygun_b = ["aerostat", "aeromanta"]
    elif su >= 84.0 or tur_sinif == "Okyanus":
        uygun_b = ["aquatic", "aeromanta", "cephalopod", "radial"]
    else:
        if cekimi < 6.2:
            uygun_b.extend(["biped", "aeromanta", "quadwing", "tetrapod"])
            if basinc >= 1.2:
                uygun_b.append("aerostat")
        elif cekimi > 13.5:
            uygun_b.extend(["octopod", "hexapod", "serpentine", "radial", "cephalopod"])
        else:
            uygun_b.extend(["tetrapod", "biped", "hexapod", "serpentine", "aeromanta", "quadwing"])
        if su >= 40.0 and "cephalopod" not in uygun_b:
            uygun_b.append("cephalopod")
        if basinc >= 2.2 and "aerostat" not in uygun_b:
            uygun_b.append("aerostat")

    # Gezegen şartlarına uygun niş indeksleri (0..9)
    tercih_nis = []
    if isik <= 0.55 or v.get("atm_tip") in ("CO2 Sera", "Azot-Metan"):
        tercih_nis.append(4)   # biyolumin
    if kimya in ("Bazalt-Volkanik", "Kükürt-Tuz", "Demir Oksit") or ic_isi >= 1.6:
        tercih_nis.extend([7, 9])  # kristal / termofil
    if cekimi < 6.0:
        tercih_nis.extend([5, 2, 8])  # megafauna / kosucu / suzucu
    elif cekimi > 13.5:
        tercih_nis.extend([3, 7])     # zirhli / kristal
    if ruzgar >= 90.0:
        tercih_nis.append(8)   # firtina suzucusu
    tercih_nis.extend([0, 1, 2, 6])  # otcul, yirtici, kosucu, suru

    # Deterministik tohum ile 3-4 farklı bauplan+niş kombinasyonu seç
    tohum = sum((i + 1) * ord(c) for i, c in enumerate(f"{ad}|{kimya}|{int(cekimi*10)}|{int(su)}|{int(sicak)}"))
    secilenler = []
    kullanilan_b = set()
    hedef_adet = 1 if tur_sinif in ("Gaz devi", "Buz devi") else (4 if skor >= 65 else (3 if skor >= 40 else 2))

    for k in range(len(uygun_b) * 3):
        if len(secilenler) >= hedef_adet:
            break
        b_kod = uygun_b[(tohum + k * 3) % len(uygun_b)]
        if b_kod in kullanilan_b and len(uygun_b) > len(kullanilan_b):
            continue
        n_idx = tercih_nis[(tohum // 7 + k * 5) % len(tercih_nis)]
        b_idx = next(i for i, x in enumerate(BAUPLANLAR) if x[0] == b_kod)
        kayit = dict(TUR_KATALOGU[b_idx * 10 + n_idx])
        secilenler.append(kayit)
        kullanilan_b.add(b_kod)

    if uygarlik and ad != "Dünya":
        # Zeki uygarlık adayı ise 12. Bauplan (Sentient) içinden gezegene uygun yerli uygarlık türünü de ekle
        s_nis = 3 if cekimi > 13.5 else (5 if cekimi < 6.0 else (4 if isik <= 0.55 else (tohum % 10)))
        secilenler.append(dict(TUR_KATALOGU[11 * 10 + s_nis]))

    return secilenler


def analiz_et(v):
    """26 parametreli gezegen veya uydu verisine göre ESI, yaşanabilirlik ve 120 türden ekosistem döndürür."""
    ad = v.get("ad", "Gezegen")
    tur = v.get("tur_ad") or ("Gaz devi" if v.get("doku") == "gaz" and not v.get("uydu_mu") else "Kayalık")
    if tur == "Manuel":
        tur = gezegen_sinif_ve_renk(v)["sinif"]
    if ad == "Dünya":
        tur = "Dünya Benzeri"
    elif ad in ("Jüpiter", "Satürn"):
        tur = "Gaz devi"
    elif ad in ("Uranüs", "Neptün"):
        tur = "Buz devi"

    yaricap_km = float(v.get("yaricap_km", 6371.0))
    yogunluk = float(v.get("yogunluk", 5.5))
    sicak = float(v.get("sicak", 15.0))
    basinc = float(v.get("basinc", 1.0))
    cekimi = float(v.get("cekimi", 9.81))
    kacis = float(v.get("kacis_kms", 11.2))
    ruzgar = float(v.get("ruzgar", 10.0))
    yas = float(v.get("yas", 4.5))
    egim = float(v.get("egim", 23.4))
    donme = float(v.get("donme", 24.0))
    donus_tip = v.get("donus_tip", "Düz")
    eksantriklik = float(v.get("eksantriklik", 0.02))
    isik = float(v.get("isik", 1.0))
    kimya = v.get("kimya", "Silikat-Kaya")
    ic_isi = float(v.get("ic_isi", 1.0)) if "ic_isi" in v else (1.8 if v.get("tektonik") == "Yüksek" else (0.1 if v.get("tektonik") == "Yok" else 1.0))
    albedo = float(v.get("albedo", 30.0))
    sera = float(v.get("sera", 1.0))
    ozon = float(v.get("ozon", 60.0))
    atm_tip = atmosfer_tipi_bul(v)

    esi = 100 if ad == "Dünya" else esi_hesapla(yaricap_km, yogunluk, kacis, sicak)

    # Manyetik alan (Gauss veya eski etiket)
    if "manyetik_g" in v:
        mg = float(v["manyetik_g"])
        manyetik = "Güçlü" if mg >= 0.45 else ("Zayıf" if mg >= 0.08 else "Yok")
    else:
        manyetik = v.get("manyetik") or ("Güçlü" if ad in ("Dünya", "Jüpiter", "Satürn", "Uranüs", "Neptün", "Ganymede") else ("Zayıf" if ad in ("Merkür", "Europa", "Titan") else "Yok"))

    su_orani = v.get("su_orani")
    if su_orani is None:
        su_orani = 71.0 if ad == "Dünya" else (55.0 if ad in ("Europa", "Enceladus", "Ganymede", "Titan", "Triton") else (92.0 if tur == "Okyanus" else (65.0 if tur == "Dünya Benzeri" else (45.0 if tur == "Buz" else (8.0 if tur == "Çöl" else 0.0)))))
    su_orani = max(0.0, min(100.0, float(su_orani)))

    # 1) Gaz / Buz devleri
    if tur in ("Gaz devi", "Buz devi"):
        if -45.0 <= sicak <= 85.0 and yas >= 1.2:
            turler = _ekosistem_turleri_sec(v, 26, tur, False)
            t_list = ", ".join(f"#{t['id']} {t['ad']}" for t in turler)
            return {
                "skor": 26, "esi": esi,
                "seviye": "Üst Bulut Aerostat Ekosistemi",
                "biyokimya": "Aerosol / Hidrojen Kaldırma Keseli",
                "canli_turu": f"Bulut katmanlarında süzülen gaz keseli canlılar: {t_list}.",
                "anatomi": "Katı yüzey olmadığından yaşam tamamen hidrojen/helyum kaldırma keseli aerostatlardan oluşur.",
                "flora_tip": "yok", "fauna_tip": "suzulen", "turler": turler,
                "toplam_katalog": len(TUR_KATALOGU), "renk": "#7ad8ff",
                "ozet": f"ESI %{esi}. İlıman bulut kuşaklarında gaz keseli aerostat türleri süzülür.",
            }
        return {
            "skor": 4 if ad in ("Jüpiter", "Satürn") else 2, "esi": esi,
            "seviye": "Yaşamsız (Gaz/Buz Devi)", "biyokimya": "Yok",
            "canli_turu": "Katı yüzey yok; aşırı fırtına ve basınç nedeniyle makro-yaşam oluşmaz.",
            "anatomi": "Ezici derin atmosfer basıncı.", "flora_tip": "yok", "fauna_tip": "yok",
            "turler": [], "toplam_katalog": len(TUR_KATALOGU), "renk": "#9098a8",
            "ozet": "Katı yüzeyin olmaması ve aşırı basınç nedeniyle yaşam beklenmez.",
        }

    # 2) Kriyojenik Metan / Amonyak Yaşamı
    if atm_tip in ("Azot-Metan", "Amonyak-Azot") and -200.0 <= sicak <= -95.0 and basinc >= 0.35 and yas >= 1.2:
        skor = min(62, (40 if su_orani >= 25 else 30) + (8 if manyetik != "Yok" else 0) + int(ic_isi * 5))
        turler = _ekosistem_turleri_sec(v, skor, "Buz", False)[:2] if basinc >= 1.0 else []
        t_not = (" Türler: " + ", ".join(f"#{t['id']} {t['ad']}" for t in turler)) if turler else ""
        return {
            "skor": skor, "esi": esi,
            "seviye": "Kriyojenik Metan Ekosistemi",
            "biyokimya": "Sıvı Metan / Azotozom Zarı",
            "canli_turu": f"Sıvı hidrokarbon göllerinde yaşayan kriyojenik koloniler.{t_not}",
            "anatomi": "Su yerine sıvı metan/amonyak çözücüsü kullanan soğuğa dirençli esnek zarlı yapı.",
            "flora_tip": "mikrop",
            "fauna_tip": "suzulen" if turler else "yok",
            "turler": turler, "toplam_katalog": len(TUR_KATALOGU), "renk": "#f0b454",
            "ozet": "Sıvı metan denizleri ve kalın atmosfer egzotik kriyojenik yaşamı destekler.",
        }

    # 3) Buz Altı Hidrotermal Okyanus Yaşamı
    if (tur == "Buz" or v.get("yuzey_tip") == "buz" or sicak < -25.0) and (su_orani >= 25.0 or kimya == "Su Buzu") and sicak >= -220.0:
        skor = min(66, (34 if yas >= 1.5 else 18) + (8 if manyetik != "Yok" else 0) + int(ic_isi * 9))
        return {
            "skor": skor, "esi": esi,
            "seviye": "Buz Altı Hidrotermal Yaşam",
            "biyokimya": "Kemosentetik (Karbon-Su)",
            "canli_turu": "Buz kabuğu altındaki sıcak jeotermal bacalarda yaşayan kemosentetik koloniler, kör kabuklular ve biyolüminesans yüzücüler.",
            "anatomi": "Güneş ışığından bağımsız jeotermal beslenme ve antifriz proteinleri.",
            "flora_tip": "mikrop", "fauna_tip": "yok", "turler": [],
            "toplam_katalog": len(TUR_KATALOGU), "renk": "#6fd8ff",
            "ozet": "Derin buz kabuğu altındaki sıvı okyanus ve iç ısı kemosentetik yaşamı besler.",
        }

    # 4) Hipertermofil Volkanik Yaşam
    if (tur == "Lav" or sicak > 105.0) and sicak <= 245.0 and basinc >= 0.4 and su_orani >= 4.0 and yas >= 0.8:
        return {
            "skor": 25, "esi": esi,
            "seviye": "Hipertermofil Volkanik Yaşam",
            "biyokimya": "Kükürt / Silikat-Dirençli Arkea",
            "canli_turu": "Sıcak volkanik buhar bacalarında kükürt işleyen mineral kabuklu ekstremofil koloniler.",
            "anatomi": "Yüksek ısıya dayanıklı silikat-mineral zırhlı mikrobiyal kümeler.",
            "flora_tip": "mikrop", "fauna_tip": "yok", "turler": [],
            "toplam_katalog": len(TUR_KATALOGU), "renk": "#ff8844",
            "ozet": "Yalnızca jeotermal bacalarda ısıya dayanıklı hipertermofil mikroplar yaşayabilir.",
        }

    # 5) Karbon-Su Makro-Biyosfer Skoru (26 parametre etkili!)
    t_puan = max(0.0, 1.0 - abs(sicak - 18.0) / 58.0) if (-18.0 <= sicak <= 76.0) else 0.0
    su_puan = 0.0 if su_orani <= 2.0 else (su_orani / 15.0 * 0.55 if su_orani < 15.0 else (1.0 if su_orani <= 85.0 else 0.92))
    if atm_tip == "Yok" or basinc < 0.03:
        atm_puan = 0.0
    else:
        p_skor = 1.0 if (0.25 <= basinc <= 6.0) else (0.65 if (0.06 <= basinc <= 24.0) else 0.25)
        gaz_k = {"Oksijen-Azot": 1.0, "CO2 Sera": 0.64, "Amonyak-Azot": 0.54, "Azot-Metan": 0.50, "Hidrojen-Helyum": 0.42, "Kükürt/Volkanik": 0.36}.get(atm_tip, 0.4)
        atm_puan = p_skor * gaz_k

    g_puan = (1.0 - max(0.0, abs(cekimi - 9.8) - 4.5) / 24.0) if (1.8 <= cekimi <= 20.0) else (0.55 if 0.5 <= cekimi <= 35.0 else 0.15)
    mag_puan = {"Güçlü": 1.0, "Zayıf": 0.68, "Yok": 0.30}.get(manyetik, 0.5)

    ham = t_puan * 0.33 + su_puan * 0.27 + atm_puan * 0.22 + g_puan * 0.09 + mag_puan * 0.09
    # Gelişmiş 26 parametre katkıları
    if 0.5 <= ic_isi <= 1.8:
        ham += 0.05
    elif ic_isi < 0.15:
        ham -= 0.05
    if kimya == "Karbon / Organik":
        ham += 0.04
    if egim >= 60.0:
        ham -= 0.06
    if donus_tip == "Gelgit Kilitli" or donme >= 240.0:
        ham -= 0.07
    if eksantriklik >= 0.35:
        ham -= 0.07
    if isik >= 2.0 and (manyetik == "Yok" or ozon < 20.0):
        ham -= 0.13
    if sera >= 3.8 and sicak > 45.0:
        ham -= 0.08
    if albedo >= 80.0:
        ham -= 0.04

    if t_puan <= 0.02 or su_puan <= 0.02:
        ham *= 0.14
    elif atm_puan <= 0.02:
        ham *= 0.22

    skor = 100 if ad == "Dünya" else int(round(max(0.0, min(100.0, ham * 100.0))))

    if skor < 15 or yas < 0.35:
        neden = "çok genç oluşum yaşı" if yas < 0.35 else ("sıvı su eksikliği" if su_puan < 0.1 else ("aşırı sıcaklık" if t_puan < 0.1 else "yetersiz atmosfer basıncı"))
        return {
            "skor": skor, "esi": esi, "seviye": "Steril / Yaşam Yok",
            "biyokimya": "Prebiyotik Kimya" if yas < 0.35 and skor >= 35 else "Yok",
            "canli_turu": f"Canlı oluşmadı (engel: {neden}).",
            "anatomi": f"ESI %{esi}. Yüzey sterildir.",
            "flora_tip": "yok", "fauna_tip": "yok", "turler": [],
            "toplam_katalog": len(TUR_KATALOGU), "renk": "#9098a8",
            "ozet": f"Yaşanabilirlik %{skor}, ESI %{esi}. {neden.capitalize()} nedeniyle yüzey sterildir.",
        }

    if skor < 36 or yas < 1.5:
        return {
            "skor": skor, "esi": esi, "seviye": "Tek Hücreli Stromatolit Yaşamı",
            "biyokimya": "Fotosentetik / Anaerobik Mikrop",
            "canli_turu": "Sığ sularda stromatolit kubbeleri, alg örtüleri ve mikrobiyal biyofilmler.",
            "anatomi": "Çok hücreli hayvan evrimi için henüz erken aşama.",
            "flora_tip": "mikrop", "fauna_tip": "yok", "turler": [],
            "toplam_katalog": len(TUR_KATALOGU), "renk": "#a0d468",
            "ozet": f"Yaşanabilirlik %{skor}, ESI %{esi}. Sığ kıyılarda stromatolit kolonileri gelişmiştir.",
        }

    uygarlik = (skor >= 80 and yas >= 3.8 and atm_tip == "Oksijen-Azot" and 18.0 <= su_orani <= 86.0 and manyetik != "Yok")
    turler = _ekosistem_turleri_sec(v, skor, tur, uygarlik=uygarlik)

    los_veya_biyo = (sicak < 5.0 or isik <= 0.55 or atm_tip in ("CO2 Sera", "Azot-Metan", "Amonyak-Azot") or basinc > 4.0)
    if uygarlik and ad != "Dünya":
        flora_tip = "uygarlik"
    elif los_veya_biyo:
        flora_tip = "biyolumin"
    elif atm_tip == "Oksijen-Azot" and 2.0 <= sicak <= 38.0 and su_orani >= 25.0:
        flora_tip = "karasal_orman"
    else:
        flora_tip = "uzayli_orman"

    fauna_tip = "deniz" if su_orani >= 84.0 else ("suzulen" if cekimi < 6.0 else ("kabuklu_agir" if cekimi > 13.5 else "yuruyen_hafif"))
    seviye = ("Gelişmiş Teknolojik Uygarlık (Dünya)" if ad == "Dünya" else "Gelişmiş Biyosfer & Zeki Uygarlık Adayı") if uygarlik else ("Zengin Çok Türlü Ekosistem" if skor >= 60 and yas >= 2.5 else "İlkel Çok Hücreli Ekosistem")
    renk = "#4de1a8" if uygarlik else ("#5fd07a" if skor >= 60 else "#8fd460")

    if ad == "Dünya":
        canli_metin = "Milyonlarca karbon-su tabanlı kara, deniz ve hava türü ile teknolojik insan uygarlığı."
    else:
        tur_etiketleri = [f"#{t['id']} {t['ad']} ({t['bauplan_ad'].split()[0]})" for t in turler]
        ek_not = []
        if donus_tip == "Gelgit Kilitli":
            ek_not.append("alacakaranlık kuşağı uyumlu")
        if egim >= 55.0:
            ek_not.append("aşırı mevsim göçmeni")
        not_str = f" [{', '.join(ek_not)}]" if ek_not else ""
        canli_metin = f"Evrimleşen türler ({len(turler)}/{len(TUR_KATALOGU)} katalog): " + ", ".join(tur_etiketleri) + not_str + "."

    biyokimya = "Karbon–Su (Oksijenli)" if atm_tip == "Oksijen-Azot" else f"Karbon–Su ({atm_tip} Uyarlı)"
    return {
        "skor": skor, "esi": esi, "seviye": seviye, "biyokimya": biyokimya,
        "canli_turu": canli_metin,
        "anatomi": f"ESI %{esi} | g: {cekimi:.1f} m/s² | Basınç: {basinc:.2f} bar | Su: %{su_orani:.0f}",
        "flora_tip": flora_tip, "fauna_tip": fauna_tip,
        "turler": turler, "toplam_katalog": len(TUR_KATALOGU),
        "renk": renk,
        "ozet": f"Yaşanabilirlik %{skor} (ESI %{esi}). {canli_metin}",
    }
