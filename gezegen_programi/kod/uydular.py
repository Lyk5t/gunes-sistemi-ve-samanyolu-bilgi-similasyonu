"""Güneş Sistemi'ndeki 8 ana gezegenin 29 büyük ve adlandırılmış uydusu.

Her uydu kendi bilimsel verileri, dokusu, yörüngesi, bilgi paneli ve gezilebilir
3B yüzey biyomuyla bağımsız bir gök cismi olarak tanımlanır.
"""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : uydular.py — 29 Doğal Uydu Bilimsel Veri Kataloğu ve Üreteci
# GELİŞTİRİCİ: Hüseyin Solak (Proje Lideri)
# KATMAN     : Backend (Astronomik Veri Modeli Katmanı)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) UYDU_KATALOGU sözlüğünde Dünya (1), Mars (2), Jüpiter (6), Satürn (10),
#      Uranüs (6) ve Neptün (4) olmak üzere toplam 29 büyük doğal uydunun gerçek
#      yarıçap (km), yörünge periyodu (gün), yörünge eğikliği, ters dönüş (retrograd),
#      yerçekimi (m/s²), sıcaklık, atmosfer gazları ve yüzey biyom tipini (regolit,
#      lav, buz, sıvı metan) tutar.
#   2) gezegen_uydulari() fonksiyonu ana gezegenler için katalog verisini döndürür;
#      kullanıcının Yeni Gezegen Laboratuvarı'nda ürettiği özel gezegenler için ise
#      gezegendeki sıcaklığa göre buzlu veya kayalık doğal uyduları prosedürel üretir.
# =============================================================================

UYDU_KATALOGU = {
    "Dünya": [
        {
            "ad": "Ay", "renk": "#c6c3ba", "palet": ("#52504c", "#98958e", "#dad7ce"),
            "yaricap_km": 1737, "uzaklik_r": 4.2, "periyot": 27.32, "egim": 5.1, "ters": False,
            "au": 1.0, "sicak": -20, "basinc": 3e-15, "ruzgar": 0, "cekimi": 1.62,
            "atm_renk": "#909098", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Argon", 40), ("Helyum", 35), ("Neon", 20), ("Diğer", 5)],
            "bilgi": "Dünya’nın tek doğal uydusu. Çarpma kraterleri, koyu bazalt denizleri ve ince tozlu regolit örtüsüyle kaplıdır.",
        },
    ],
    "Mars": [
        {
            "ad": "Phobos", "renk": "#9e8b7a", "palet": ("#42372f", "#7d6d5f", "#b6a493"),
            "yaricap_km": 11.2, "uzaklik_r": 2.4, "periyot": 0.32, "egim": 1.1, "ters": False,
            "au": 1.524, "sicak": -40, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.0057,
            "atm_renk": "#8a7a6c", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Mars’ın daha büyük ve içteki uydusu. Dev Stickney krateri ve çok düşük yerçekimiyle tanınır.",
        },
        {
            "ad": "Deimos", "renk": "#b5a492", "palet": ("#4c4239", "#8c7d6e", "#c8b8a6"),
            "yaricap_km": 6.2, "uzaklik_r": 3.7, "periyot": 1.26, "egim": 1.8, "ters": False,
            "au": 1.524, "sicak": -40, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.003,
            "atm_renk": "#9a8b7c", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Mars’ın dıştaki küçük uydusu. Tozla yumuşatılmış kraterlere ve pürüzsüz tepelere sahiptir.",
        },
    ],
    "Jüpiter": [
        {
            "ad": "Amalthea", "renk": "#b86446", "palet": ("#522417", "#9a4a31", "#cf8366"),
            "yaricap_km": 83.5, "uzaklik_r": 2.0, "periyot": 0.50, "egim": 0.4, "ters": False,
            "au": 5.203, "sicak": -150, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.02,
            "atm_renk": "#b86446", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Jüpiter’in kırmızımsı iç uydusu. Io’dan saçılan kükürt tozlarıyla kızıl renk kazanmıştır.",
        },
        {
            "ad": "Io", "renk": "#e8cf68", "palet": ("#6b310e", "#d6b348", "#faf09e"),
            "yaricap_km": 1822, "uzaklik_r": 2.6, "periyot": 1.77, "egim": 0.05, "ters": False,
            "au": 5.203, "sicak": -130, "basinc": 1e-9, "ruzgar": 2, "cekimi": 1.80,
            "atm_renk": "#f0c858", "atm_k": 0.14, "doku": "kaya", "yuzey_tip": "lav",
            "gazlar": [("Diğer", 90), ("Oksijen", 6), ("Sodyum", 4)],
            "bilgi": "Güneş Sistemi’nin volkanik açıdan en aktif cismi. Yüzeyinde yüzlerce aktif yanardağ ve lav gölü vardır.",
        },
        {
            "ad": "Europa", "renk": "#d9cfc2", "palet": ("#6b6359", "#bfb5a6", "#f2ece2"),
            "yaricap_km": 1561, "uzaklik_r": 3.3, "periyot": 3.55, "egim": 0.5, "ters": False,
            "au": 5.203, "sicak": -160, "basinc": 1e-12, "ruzgar": 0, "cekimi": 1.31,
            "atm_renk": "#bfe4ff", "atm_k": 0.06, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Oksijen", 98), ("Diğer", 2)],
            "bilgi": "Pürüzsüz, kızıl çatlaklı buz kabuğu altında küresel bir tuzlu su okyanusu barındırdığı düşünülen uydu.",
        },
        {
            "ad": "Ganymede", "renk": "#a99e8e", "palet": ("#4d463e", "#8e8374", "#ccc2b2"),
            "yaricap_km": 2634, "uzaklik_r": 4.2, "periyot": 7.15, "egim": 0.2, "ters": False,
            "au": 5.203, "sicak": -163, "basinc": 1e-11, "ruzgar": 0, "cekimi": 1.43,
            "atm_renk": "#9cc4e8", "atm_k": 0.04, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Oksijen", 95), ("Diğer", 5)],
            "bilgi": "Güneş Sistemi’nin en büyük uydusu; Merkür’den bile büyüktür ve kendi manyetik alanına sahiptir.",
        },
        {
            "ad": "Callisto", "renk": "#7f7568", "palet": ("#35302a", "#6b6156", "#a89d8e"),
            "yaricap_km": 2410, "uzaklik_r": 5.2, "periyot": 16.69, "egim": 0.2, "ters": False,
            "au": 5.203, "sicak": -139, "basinc": 1e-12, "ruzgar": 0, "cekimi": 1.24,
            "atm_renk": "#8a8278", "atm_k": 0.02, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Karbondioksit", 92), ("Oksijen", 8)],
            "bilgi": "Güneş Sistemi’nin en yoğun kraterli antik yüzeylerinden birine sahip buz ve kaya uydusu.",
        },
        {
            "ad": "Himalia", "renk": "#8c867e", "palet": ("#3d3a36", "#746e66", "#ada79e"),
            "yaricap_km": 85, "uzaklik_r": 6.4, "periyot": 250.6, "egim": 27.5, "ters": False,
            "au": 5.203, "sicak": -150, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.06,
            "atm_renk": "#807a72", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Jüpiter’in dış düzensiz uydu grubunun en büyük üyesi; koyu renkli karbonlu kaya yapısındadır.",
        },
    ],
    "Satürn": [
        {
            "ad": "Janus", "renk": "#b8b2a6", "palet": ("#54504a", "#969086", "#d2ccc0"),
            "yaricap_km": 89.5, "uzaklik_r": 2.9, "periyot": 0.69, "egim": 0.2, "ters": False,
            "au": 9.537, "sicak": -195, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.016,
            "atm_renk": "#b0aaa0", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Satürn’ün halkalarının hemen dışında dönen, gözenekli buzdan oluşan küçük uydu.",
        },
        {
            "ad": "Mimas", "renk": "#d4d2cc", "palet": ("#63615c", "#b0aea8", "#ebeae4"),
            "yaricap_km": 198, "uzaklik_r": 3.4, "periyot": 0.94, "egim": 1.6, "ters": False,
            "au": 9.537, "sicak": -209, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.064,
            "atm_renk": "#d0d8e0", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Çapının üçte biri genişliğindeki dev Herschel krateri nedeniyle tanınan buzlu uydu.",
        },
        {
            "ad": "Enceladus", "renk": "#eef6ff", "palet": ("#859eb5", "#cce0f0", "#ffffff"),
            "yaricap_km": 252, "uzaklik_r": 3.9, "periyot": 1.37, "egim": 0.02, "ters": False,
            "au": 9.537, "sicak": -198, "basinc": 1e-10, "ruzgar": 5, "cekimi": 0.113,
            "atm_renk": "#cceeff", "atm_k": 0.12, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Su buharı", 91), ("Azot", 4), ("Karbondioksit", 3), ("Metan", 2)],
            "bilgi": "Güneş ışığını neredeyse tamamen yansıtan parlak buz dünyası; güney kutbundan uzaya su buharı gayzerleri püskürtür.",
        },
        {
            "ad": "Tethys", "renk": "#dde2e6", "palet": ("#6e747a", "#bbc2c8", "#f3f6f8"),
            "yaricap_km": 531, "uzaklik_r": 4.4, "periyot": 1.89, "egim": 1.1, "ters": False,
            "au": 9.537, "sicak": -187, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.146,
            "atm_renk": "#d0dce6", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Neredeyse saf su buzundan oluşan, 2.000 km uzunluğunda Ithaca Chasma kanyonuna sahip uydu.",
        },
        {
            "ad": "Dione", "renk": "#d6d8dc", "palet": ("#63676e", "#b4b8be", "#eef0f4"),
            "yaricap_km": 561, "uzaklik_r": 4.9, "periyot": 2.74, "egim": 0.02, "ters": False,
            "au": 9.537, "sicak": -186, "basinc": 1e-12, "ruzgar": 0, "cekimi": 0.232,
            "atm_renk": "#c8d4e0", "atm_k": 0.02, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Oksijen", 100)],
            "bilgi": "Parlak buz uçurumları ve derin tektonik kırıklarıyla öne çıkan orta boy Satürn uydusu.",
        },
        {
            "ad": "Rhea", "renk": "#c9c7c2", "palet": ("#595752", "#a5a39c", "#e4e2dc"),
            "yaricap_km": 764, "uzaklik_r": 5.5, "periyot": 4.52, "egim": 0.3, "ters": False,
            "au": 9.537, "sicak": -174, "basinc": 1e-12, "ruzgar": 0, "cekimi": 0.264,
            "atm_renk": "#c4ccd4", "atm_k": 0.02, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Oksijen", 70), ("Karbondioksit", 30)],
            "bilgi": "Satürn’ün ikinci büyük uydusu; yoğun kraterli, buz açısından zengin parlak bir kabuğa sahiptir.",
        },
        {
            "ad": "Titan", "renk": "#e2a94f", "palet": ("#784c18", "#d4963c", "#f6d288"),
            "yaricap_km": 2575, "uzaklik_r": 6.3, "periyot": 15.95, "egim": 0.3, "ters": False,
            "au": 9.537, "sicak": -179, "basinc": 1.45, "ruzgar": 18, "cekimi": 1.35,
            "atm_renk": "#f0b454", "atm_k": 0.78, "doku": "gaz", "yuzey_tip": "metan",
            "gazlar": [("Azot", 94.2), ("Metan", 5.6), ("Hidrojen", 0.2)],
            "bilgi": "Kalın turuncu atmosfere ve yüzeyinde sıvı metan-etan göllerine sahip Güneş Sistemi’ndeki tek uydu.",
        },
        {
            "ad": "Hyperion", "renk": "#b59d82", "palet": ("#544535", "#998268", "#d4be9f"),
            "yaricap_km": 135, "uzaklik_r": 7.1, "periyot": 21.28, "egim": 0.4, "ters": False,
            "au": 9.537, "sicak": -180, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.02,
            "atm_renk": "#a89278", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Kaotik dönüşü ve derin kraterli süngerimsi görünümüyle bilinen düzensiz buz uydusu.",
        },
        {
            "ad": "Iapetus", "renk": "#aba59a", "palet": ("#2b2520", "#8d867a", "#ebe7df"),
            "yaricap_km": 735, "uzaklik_r": 7.9, "periyot": 79.32, "egim": 15.5, "ters": False,
            "au": 9.537, "sicak": -143, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.223,
            "atm_renk": "#a8a298", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Bir yarımküresi kömür kadar koyu, diğer yarımküresi kar kadar parlak iki tonlu dev ekvator sırtlı uydu.",
        },
        {
            "ad": "Phoebe", "renk": "#706b66", "palet": ("#292624", "#5c5752", "#948e88"),
            "yaricap_km": 106.5, "uzaklik_r": 8.9, "periyot": 550.3, "egim": 175.0, "ters": True,
            "au": 9.537, "sicak": -198, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.049,
            "atm_renk": "#68625d", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Satürn etrafında ters yönde dönen, Kuiper Kuşağı kökenli koyu renkli dış uydu.",
        },
    ],
    "Uranüs": [
        {
            "ad": "Puck", "renk": "#8a8d94", "palet": ("#3a3d42", "#72757c", "#abafb8"),
            "yaricap_km": 81, "uzaklik_r": 2.1, "periyot": 0.76, "egim": 0.3, "ters": False,
            "au": 19.19, "sicak": -209, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.028,
            "atm_renk": "#7e8690", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Uranüs’ün iç uydularının en büyüğü; koyu karbonlu kaya ve buz karışımından oluşur.",
        },
        {
            "ad": "Miranda", "renk": "#c6ccd4", "palet": ("#575c63", "#a2a8b2", "#e2e7ee"),
            "yaricap_km": 236, "uzaklik_r": 2.7, "periyot": 1.41, "egim": 4.2, "ters": False,
            "au": 19.19, "sicak": -187, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.079,
            "atm_renk": "#b8c6d4", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Diğer", 100)],
            "bilgi": "20 km yüksekliğindeki Verona Rupes buz uçurumu ve yama işi kanyonlarıyla bilinen uydu.",
        },
        {
            "ad": "Ariel", "renk": "#d4dbe2", "palet": ("#636a72", "#b4bcc4", "#eef3f8"),
            "yaricap_km": 579, "uzaklik_r": 3.4, "periyot": 2.52, "egim": 0.26, "ters": False,
            "au": 19.19, "sicak": -213, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.269,
            "atm_renk": "#c4d4e2", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Uranüs’ün en parlak uydusu; geniş donmuş vadiler ve genç buz düzlükleriyle kaplıdır.",
        },
        {
            "ad": "Umbriel", "renk": "#7a7c82", "palet": ("#2f3136", "#64666c", "#9c9fa8"),
            "yaricap_km": 585, "uzaklik_r": 4.1, "periyot": 4.14, "egim": 0.13, "ters": False,
            "au": 19.19, "sicak": -198, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.23,
            "atm_renk": "#70757d", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Uranüs’ün en karanlık büyük uydusu; antik kraterli yüzeyi koyu organik maddelerle örtülüdür.",
        },
        {
            "ad": "Titania", "renk": "#c8c4be", "palet": ("#595550", "#a6a19a", "#e4e0d8"),
            "yaricap_km": 788, "uzaklik_r": 4.9, "periyot": 8.71, "egim": 0.34, "ters": False,
            "au": 19.19, "sicak": -203, "basinc": 1e-11, "ruzgar": 0, "cekimi": 0.379,
            "atm_renk": "#bcc6d0", "atm_k": 0.02, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Karbondioksit", 100)],
            "bilgi": "Uranüs’ün en büyük uydusu; yüzlerce kilometrelik fay hatları ve buz kanyonlarıyla kesilmiştir.",
        },
        {
            "ad": "Oberon", "renk": "#b3a8a0", "palet": ("#4d4641", "#92877e", "#d0c5bc"),
            "yaricap_km": 761, "uzaklik_r": 5.8, "periyot": 13.46, "egim": 0.06, "ters": False,
            "au": 19.19, "sicak": -198, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.346,
            "atm_renk": "#a8a09a", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Uranüs’ün en dış büyük uydusu; eski kraterlerin tabanında koyu buz-kaya birikintileri bulunur.",
        },
    ],
    "Neptün": [
        {
            "ad": "Larissa", "renk": "#8c9099", "palet": ("#3a3d45", "#747882", "#aeb3bd"),
            "yaricap_km": 97, "uzaklik_r": 2.2, "periyot": 0.55, "egim": 0.2, "ters": False,
            "au": 30.07, "sicak": -220, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.03,
            "atm_renk": "#7e8490", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Neptün’ün iç yörüngesinde dönen, kraterli ve koyu renkli küçük uydusu.",
        },
        {
            "ad": "Proteus", "renk": "#848892", "palet": ("#363840", "#6c707a", "#a6abb5"),
            "yaricap_km": 210, "uzaklik_r": 2.9, "periyot": 1.12, "egim": 0.04, "ters": False,
            "au": 30.07, "sicak": -222, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.07,
            "atm_renk": "#7a808c", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Neptün’ün ikinci büyük uydusu; küresel olmaya yetmeyecek kütledeki en büyük düzensiz uydulardandır.",
        },
        {
            "ad": "Triton", "renk": "#d8ccd0", "palet": ("#6b5e63", "#bdaeb4", "#f5eaee"),
            "yaricap_km": 1353, "uzaklik_r": 4.1, "periyot": 5.88, "egim": 156.8, "ters": True,
            "au": 30.07, "sicak": -235, "basinc": 1.4e-5, "ruzgar": 8, "cekimi": 0.779,
            "atm_renk": "#b8d6f5", "atm_k": 0.16, "doku": "kaya", "yuzey_tip": "buz",
            "gazlar": [("Azot", 99.9), ("Metan", 0.1)],
            "bilgi": "Neptün etrafında ters yönde dönen en büyük uydu; donmuş azot ovaları ve aktif buz gayzerleriyle ünlüdür.",
        },
        {
            "ad": "Nereid", "renk": "#a0a6b0", "palet": ("#454952", "#848a94", "#c2c8d2"),
            "yaricap_km": 170, "uzaklik_r": 5.6, "periyot": 360.1, "egim": 7.1, "ters": False,
            "au": 30.07, "sicak": -223, "basinc": 0.0, "ruzgar": 0, "cekimi": 0.071,
            "atm_renk": "#9098a4", "atm_k": 0.0, "doku": "kaya", "yuzey_tip": "regolit",
            "gazlar": [("Diğer", 100)],
            "bilgi": "Güneş Sistemi’ndeki en basık eliptik yörüngelerden birine sahip dış Neptün uydusu.",
        },
    ],
}


def gezegen_uydulari(gezegen_adi, gezegen_v=None):
    """Verilen ana gezegen (veya özel gezegen) için tam veri sözlüklü uydu listesini döndürür."""
    sonuc = []
    if gezegen_adi in UYDU_KATALOGU:
        for ham in UYDU_KATALOGU[gezegen_adi]:
            v = dict(ham)
            v["ana_gezegen"] = gezegen_adi
            v["uydu_mu"] = True
            v["uydu"] = 0
            v["halka"] = None
            sonuc.append(v)
        return sonuc

    # Özel oluşturulan gezegenler için istenen sayıda etkileşimli uydu üret
    if gezegen_v and int(gezegen_v.get("uydu", 0)) > 0:
        import random
        adet = max(0, min(4, int(gezegen_v.get("uydu", 0))))
        r = random.Random(sum(map(ord, gezegen_adi)) * 131 + adet)
        ekler = ["Alpha", "Beta", "Gamma", "Delta"]
        sic = float(gezegen_v.get("sicak", 0.0))
        au = float(gezegen_v.get("au", 2.0))
        for i in range(adet):
            buzlu = sic < -30.0
            tip = "buz" if buzlu else "regolit"
            pal = ("#6b7e92", "#b8cde0", "#eef6ff") if buzlu else ("#4a4642", "#8e887f", "#d0cac0")
            renk = "#c8ddf0" if buzlu else "#b8b2a8"
            km = round(r.uniform(320.0, 1950.0))
            cek = round(max(0.12, min(2.2, km / 1100.0)), 2)
            sonuc.append({
                "ad": f"{gezegen_adi[:10]}-{ekler[i]}",
                "ana_gezegen": gezegen_adi,
                "uydu_mu": True,
                "uydu": 0,
                "halka": None,
                "renk": renk,
                "palet": pal,
                "yaricap_km": km,
                "uzaklik_r": 2.7 + i * 1.15,
                "periyot": round(2.5 + i * 7.8 + r.uniform(0.5, 4.0), 1),
                "egim": round(r.uniform(0.5, 14.0), 1),
                "ters": False,
                "au": au,
                "sicak": round(sic - 22.0),
                "basinc": 0.0,
                "ruzgar": 0,
                "cekimi": cek,
                "atm_renk": renk,
                "atm_k": 0.0,
                "doku": "kaya",
                "yuzey_tip": tip,
                "gazlar": [("Diğer", 100)],
                "bilgi": f"{gezegen_adi} yörüngesinde dönen {'buz kabuklu' if buzlu else 'kraterli kayalık'} doğal uydu.",
            })
    return sonuc
