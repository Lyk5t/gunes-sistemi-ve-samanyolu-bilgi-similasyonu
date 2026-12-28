"""GPU ağırlıklı gerçekçi gezegen yüzeyi motoru (Ursina + Panda3D + GLSL 1.40).

Özellikler:
  - Hibrit iniş sistemi: Gezegen üzerinde tıklanan 3B noktanın enlemi, doku/okyanus maskesi
    ve Güneş'e göre gündüz/gün batımı/gece durumu otomatik algılanır; sağ tık menüsünden de
    manuel değiştirilebilir.
  - Dünya bölgeleri:
      * Ilıman Kıyı Şehri : teraslı modern bloklar, cam kuleler, güneş panelleri, sahil iskelesi,
                            yaya geçitleri, temas gölgesi (AO) ve gece yanan pencere/sokak ışıkları.
      * Kutup Buzulu      : şehir yok; buzullar, buzdağları, kar yağışı, gece gökte Aurora Borealis.
      * Dağlık Doğa       : şehir yok; yeşil yaylalar, çam koruları, kayalık dağlar ve göl.
      * Açık Okyanus      : uçsuz bucaksız hareketli GLSL deniz üzerinde deniz araştırma platformu.
  - Diğer gezegenler: Merkür kraterleri, Venüs volkanik sis, Mars kanyon/kutup buz örtüsü,
    gaz/buz devlerinde akan bulut denizi üstünde keşif platformu (Satürn'de dev halkalar).
  - Tüm geometri birleştirilmiş (batched) mesh'lerdir -> minimum draw call, yük ekran kartında (GPU).
"""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : yuzey_motoru.py — 3B Açık Dünya Gezegen Yüzeyi, Atmosfer ve LOD Motoru
# GELİŞTİRİCİ: Burçin Karakuş
# KATMAN     : Frontend (7 Özel GLSL 1.40 Gölgelendirici + Prosedürel 3B Açık Dünya)
#              & Controller (Dinamik Chunk Streaming, Biyom Algılama ve Uçan Platform)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) Uzay-Yüzey Tutarlılığı (bolge_algila): Kullanıcının uzaydan gezegen küresi üzerinde
#      sağ tıkladığı 3B noktayı gezegenin yerel eksenine çevirir, tam enlem-boylam (UV)
#      pikselinden gerçek doku rengini, şehir/okyanus maskesini ve Güneş açısını okuyarak
#      dışarıdan görünen yerle yüzeye inilen yerin birebir aynı olmasını sağlar.
#   2) Sonsuz 360° Atmosfer (SkyDome): Gökyüzü kubbesi arka plan katmanında (background bin)
#      derinlik yazımı kapalı olarak her karede kamerayı takip eder; atmosfer tüm gezegeni sarar.
#   3) 7x7 Chunk Streaming ve 3 Kademeli LOD: 9 km x 9 km gezegen yüzeyini tek seferde
#      belleğe yüklemek yerine oyuncunun çevresinde 96x96 metrelik parçaları (chunk)
#      yakında yüksek (29x29), uzakta düşük (9x9 + 14m etek/skirt) çözünürlükle akıtır.
#   4) Hipsometrik Jeomorfoloji: Yüzeyin %70'inden fazlasını yürünür/uçulur geniş düz ovalar,
#      yalnızca tektonik kuşakları keskin Ridged Multifractal sıradağlar olarak şekillendirir.
# =============================================================================
import math
import random
import time

from ursina import Entity, Mesh, Shader, Texture, Vec2, Vec3, destroy, scene
from ursina.color import Color

import astrobiyoloji
import canli_motoru
import dokular
from dokular import PALET, hex_rgb, ton

CHUNK_BOYUT = 96.0      # her arazi parçası (chunk) 96m x 96m
CHUNK_YARICAP = 3       # oyuncu etrafında 7x7 = 672m x 672m aktif görüş alanı (Frustum + LOD)
LOD_COZ = (29, 15, 9)   # LOD 0 (yakın: ~3.4m), LOD 1 (orta: ~6.8m), LOD 2 (uzak: 12m + skirt)
GEZEGEN_SINIR = 4500.0  # 9 km x 9 km kesintisiz gezegen keşfi
SU_SEVIYE = 0.0
SEHIR_Y = 3.2           # Dünya kıyı şehri platosunun yüksekliği

KAYALIK = {"Merkür", "Venüs", "Dünya", "Mars"}
GAZ_DEVLERI = {"Jüpiter", "Satürn", "Uranüs", "Neptün"}


# Açıklama: Gezegen gaz devi mi
def gaz_devi_mi(v):
    if v.get("uydu_mu"):
        return False
    tur_ad = v.get("tur_ad")
    if tur_ad in ("Gaz devi", "Buz devi"):
        return True
    if tur_ad in ("Dünya Benzeri", "Kayalık", "Okyanus", "Çöl", "Buz", "Lav"):
        return False
    ad = v["ad"]
    if ad in KAYALIK:
        return False
    if ad in GAZ_DEVLERI:
        return True
    return v.get("doku") == "gaz"


def gezegen_bolgeleri(v):
    """Gezegen veya uydu için mantıklı ve tutarlı iniş bölgelerinin listesini döndürür.
    En başta her zaman 'Otomatik' (tıklanan noktaya birebir iniş) ve 'Tümü' (tüm biyomlar) bulunur.
    """
    ad = v["ad"]
    if v.get("uydu_mu"):
        tip = v.get("yuzey_tip", "regolit")
        if tip == "lav":
            return ["Otomatik", "Tümü", "Lav Gölü & Kaldera", "Kükürt Ovası"]
        if tip == "metan":
            return ["Otomatik", "Tümü", "Metan Denizi Kıyısı", "Turuncu Kumul & Buz"]
        if tip == "buz":
            return ["Otomatik", "Tümü", "Buzul Ovası", "Çatlaklı Buz Kanyonu"]
        return ["Otomatik", "Tümü", "Krater Vadisi", "Tozlu Regolit Ovası"]
    if ad == "Dünya":
        return ["Otomatik", "Tümü", "Ilıman Kıyı Şehri", "Kutup Buzulu", "Dağlık Doğa & Yayla", "Açık Okyanus"]
    if ad == "Mars":
        return ["Otomatik", "Tümü", "Kızıl Kanyon & Kumul", "Kutup Buz Örtüsü", "Volkanik Krater"]
    if ad == "Jüpiter":
        return ["Otomatik", "Tümü", "Bulut Üstü Platform", "Büyük Kırmızı Leke", "Derin Kayalık Çekirdek"]
    if gaz_devi_mi(v):
        return ["Otomatik", "Tümü", "Bulut Üstü Platform", "Fırtına Kuşağı"]
    return ["Otomatik", "Tümü", "Doğal Arazi", "Kutup Bölgesi", "Krater Vadisi"]


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Burçin Karakuş | KATMAN: Controller (Küresel Işın İzleme & Biyom Algılama)]
# KOD BLOĞU : bolge_algila(gezegen, hit_world_pos)
# NASIL ÇALIŞIR?:
#   1) Tıklanan noktanın yüzey normali (n_world) ile Güneş yönünün (sun_dir_w) skaler
#      çarpımından (dot product) Gündüz (>0.22), Gün Batımı veya Gece durumunu bulur.
#   2) Panda3D getRelativePoint() ile gezegenin o anki eksen eğikliği ve kendi dönüş
#      kuaterniyonunu tersine çevirerek tıklanan noktanın küre üzerindeki yerel (lx,ly,lz)
#      koordinatını sıfır hatayla hesaplar; buradan enlem (asin) ve boylamı (atan2) çıkarır.
#   3) Küre dokusunun (u, v) piksel komşuluğunu tarayarak kutuplarda buzulu, Dünya'nın
#      ışıklı kara bölgelerinde Ilıman Kıyı Şehrini, okyanusta ise Deniz Platformunu seçer.
# -----------------------------------------------------------------------------
def bolge_algila(gezegen, hit_world_pos=None):
    """Gezegende sağ tıklanan 3B noktaya göre (bölge_adı, zaman_dilimi, enlem_derece, hit_rgb) döndürür.
    hit_rgb: tıklanan noktadaki uzay dokusunun gerçek (r,g,b) rengi -> dış görünümle birebir uyum.
    """
    v = gezegen.v
    ad = v["ad"]
    bolgeler = gezegen_bolgeleri(v)
    varsayilan_bolge = bolgeler[2] if len(bolgeler) > 2 else bolgeler[0]
    merkez = Vec3(*gezegen.govde.world_position)

    if hit_world_pos is None:
        return varsayilan_bolge, "Gündüz", 25.0, None

    n_world = Vec3(*hit_world_pos) - merkez
    if n_world.length() < 1e-5:
        return varsayilan_bolge, "Gündüz", 25.0, None
    n_world = n_world.normalized()
    sun_dir_w = (-merkez).normalized() if merkez.length() > 1e-4 else Vec3(0, 0, -1)
    ndl = n_world.dot(sun_dir_w)
    if ndl > 0.22:
        zaman_dilimi = "Gündüz"
    elif ndl >= -0.14:
        zaman_dilimi = "Gün Batımı"
    else:
        zaman_dilimi = "Gece"

    # Panda3D getRelativePoint ile kürenin kendi yerel koordinatını 0.0000 hatayla al.
    # Ursina sphere modelinde kutup ekseni Y (+Y = Kuzey, -Y = Güney),
    # UV eşlemesi: u = (0.5 + atan2(z, x)/(2*pi)) % 1.0, v_pil = 0.5 - asin(y)/pi.
    try:
        loc = gezegen.govde.getRelativePoint(scene, Vec3(*hit_world_pos))
        loc_v = Vec3(loc.x, loc.y, loc.z)
        if loc_v.length() > 1e-6:
            loc_v = loc_v.normalized()
            lx, ly, lz = loc_v.x, loc_v.y, loc_v.z
        else:
            lx, ly, lz = n_world.x, n_world.y, n_world.z
    except Exception:
        lx, ly, lz = n_world.x, n_world.y, n_world.z

    lat_rad = math.asin(max(-1.0, min(1.0, ly)))
    lat_deg = math.degrees(lat_rad)
    u = (0.5 + math.atan2(lz, lx) / (2.0 * math.pi)) % 1.0
    v_tex = max(0.0, min(1.0, 0.5 - lat_rad / math.pi))

    # Tıklanan nokta ve etrafındaki küçük pencerede gerçek doku örneklemesi
    hit_rgb = None
    dok = getattr(gezegen.govde, "dok", None)
    renk_img = getattr(dok, "renk", None) if dok else None
    if renk_img is not None:
        try:
            rw, rh = renk_img.size
            cx, cy = int(u * (rw - 1)), int(v_tex * (rh - 1))
            sr = sg = sb = cnt = 0
            for dx in (-3, 0, 3):
                for dy in (-3, 0, 3):
                    px_r = renk_img.getpixel(((cx + dx) % rw, max(0, min(rh - 1, cy + dy))))
                    sr += px_r[0]
                    sg += px_r[1]
                    sb += px_r[2]
                    cnt += 1
            hit_rgb = (sr / (255.0 * cnt), sg / (255.0 * cnt), sb / (255.0 * cnt))
        except Exception:
            hit_rgb = None

    if ad == "Dünya":
        # 1) Gerçek kutup enlemi (|lat| >= 64°) veya kutup buz kapağı
        if abs(lat_deg) >= 64.0 or (abs(lat_deg) >= 52.0 and hit_rgb and min(hit_rgb) > 0.78):
            return "Kutup Buzulu", zaman_dilimi, lat_deg, hit_rgb
        # 2) Dünya ozel haritası (R: okyanus, G: şehir ışıkları) ±10 px pencerede taranır
        ozel = getattr(dok, "ozel", None) if dok else None
        if ozel is not None:
            try:
                ow, oh = ozel.size
                cx, cy = int(u * (ow - 1)), int(v_tex * (oh - 1))
                okyanus_top = 0
                okyanus_cnt = 0
                maks_sehir = 0
                for dx in range(-6, 7, 2):
                    for dy in range(-6, 7, 2):
                        px = ozel.getpixel(((cx + dx) % ow, max(0, min(oh - 1, cy + dy))))
                        if abs(dx) <= 4 and abs(dy) <= 4:
                            okyanus_top += px[0]
                            okyanus_cnt += 1
                        if px[1] > maks_sehir:
                            maks_sehir = px[1]
                ort_okyanus = okyanus_top / max(1, okyanus_cnt)
                if maks_sehir >= 42 and ort_okyanus < 185:
                    return "Ilıman Kıyı Şehri", zaman_dilimi, lat_deg, hit_rgb
                if ort_okyanus >= 135:
                    return "Açık Okyanus", zaman_dilimi, lat_deg, hit_rgb
                return "Dağlık Doğa & Yayla", zaman_dilimi, lat_deg, hit_rgb
            except Exception:
                pass
        return ("Dağlık Doğa & Yayla" if abs(lat_deg) >= 44.0 else "Ilıman Kıyı Şehri"), zaman_dilimi, lat_deg, hit_rgb

    if v.get("uydu_mu"):
        tip = v.get("yuzey_tip", "regolit")
        if tip == "lav":
            return ("Lav Gölü & Kaldera" if abs(lat_deg) < 38.0 else "Kükürt Ovası"), zaman_dilimi, lat_deg, hit_rgb
        if tip == "metan":
            return ("Metan Denizi Kıyısı" if abs(lat_deg) >= 35.0 else "Turuncu Kumul & Buz"), zaman_dilimi, lat_deg, hit_rgb
        if tip == "buz":
            return ("Çatlaklı Buz Kanyonu" if abs(lat_deg) < 35.0 else "Buzul Ovası"), zaman_dilimi, lat_deg, hit_rgb
        return ("Krater Vadisi" if abs(lat_deg) >= 30.0 else "Tozlu Regolit Ovası"), zaman_dilimi, lat_deg, hit_rgb

    if ad == "Mars":
        if abs(lat_deg) >= 65.0 or (abs(lat_deg) >= 55.0 and hit_rgb and min(hit_rgb) > 0.75):
            return "Kutup Buz Örtüsü", zaman_dilimi, lat_deg, hit_rgb
        return ("Volkanik Krater" if abs(lat_deg) >= 34.0 else "Kızıl Kanyon & Kumul"), zaman_dilimi, lat_deg, hit_rgb

    if ad == "Jüpiter":
        return ("Büyük Kırmızı Leke" if abs(lat_deg) < 28.0 else "Bulut Üstü Platform"), zaman_dilimi, lat_deg, hit_rgb

    if gaz_devi_mi(v):
        return ("Fırtına Kuşağı" if abs(lat_deg) < 28.0 else "Bulut Üstü Platform"), zaman_dilimi, lat_deg, hit_rgb

    if abs(lat_deg) >= 58.0:
        return "Kutup Bölgesi", zaman_dilimi, lat_deg, hit_rgb
    return ("Krater Vadisi" if abs(lat_deg) >= 28.0 else "Doğal Arazi"), zaman_dilimi, lat_deg, hit_rgb


# =====================================================================
#  ORTAK GLSL PARÇALARI (2B gürültü + FBM + ACES ton eşleme)
# =====================================================================
GLSL_ORTAK = """
float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vnoise2(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float fbm2(vec2 p) {
    float s = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        s += a * vnoise2(p);
        p = p * 2.03 + vec2(17.1, 31.7);
        a *= 0.5;
    }
    return s;
}
// Nyquist anti-aliasing'li 6-oktav cok olcekli FBM (yakinda jilet gibi keskin, uzakta sifir titreme)
float fbm_aa(vec2 p, float fp) {
    float s = 0.0;
    float a = 0.5;
    float w_sum = 0.0;
    float freq = 1.0;
    for (int i = 0; i < 6; i++) {
        float nyq = freq * fp;
        if (nyq > 1.15 && i >= 2) break;
        float w = 1.0 - smoothstep(0.25, 1.15, nyq);
        s += vnoise2(p) * a * w;
        w_sum += a * w;
        p = p * 2.07 + vec2(19.3, 37.1);
        freq *= 2.07;
        a *= 0.5;
    }
    return w_sum > 0.001 ? (s / w_sum) : 0.5;
}
float ridged2(vec2 p) {
    float s = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        float n = 1.0 - abs(vnoise2(p) * 2.0 - 1.0);
        s += n * n * a;
        p = p * 2.12 + vec2(11.3, 27.9);
        a *= 0.5;
    }
    return s;
}
vec3 aces(vec3 x) {
    x *= 0.88;
    vec3 c = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    return pow(c, vec3(1.0 / 2.2));
}
"""

# =====================================================================
#  1) ARAZİ GÖLGELENDİRİCİSİ — GELİŞTİRİCİ: BURÇİN KARAKUŞ (Frontend / GPU)
#  NASIL ÇALIŞIR?:
#    - dFdx ve dFdy ekran uzayı türevleriyle pikselin arazide kapladığı ayak izini (fp)
#      ölçer; Nyquist sınırını aşan yüksek frekanslı gürültü oktavlarını otomatik süzerek
#      (fbm_aa) yakında santimetre keskinliğinde kum/çim/regolit detayı verirken uzakta
#      piksellenme ve titremeyi (aliasing) tamamen yok eder.
#    - Eğim (slope) ve yüksekliğe göre çim, kum, kaya ve dağ karı katmanlarını karıştırır.
# =====================================================================
VS_ARAZI = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform vec2 chunk_xz;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 lp;
out vec3 ln;
out vec3 vcol;
out float dist_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = vec3(p3d_Vertex.x + chunk_xz.x, p3d_Vertex.y, p3d_Vertex.z + chunk_xz.y);
    ln = normalize(p3d_Normal);
    vcol = p3d_Color.rgb;
    dist_v = length((p3d_ModelViewMatrix * p3d_Vertex).xyz);
}"""

FS_ARAZI = """#version 140
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform vec3 amb_col;
uniform vec3 fog_col;
uniform float fog_near;
uniform float fog_far;
uniform float biyom;       // 0:Dünya/Ekzogezegen, 1:Merkür, 2:Venüs, 3:Mars, 4:Buz/Kutup, 5:Lav
uniform float tumu_modu;   // 1.0: geniş enlem geçişli tüm gezegen haritası
uniform float ozel_renk_k; // 0.0: klasik Dünya paleti, 1.0: gezegenin kendi kimya/ışık/biyom paleti
uniform float zaman;
uniform vec3 col_a;
uniform vec3 col_b;
uniform vec3 col_c;
in vec3 lp;
in vec3 ln;
in vec3 vcol;
in float dist_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
// Yüksek çözünürlüklü çok ölçekli yüzey mikro yükseklik fonksiyonu (fwidth AA destekli)
float yuzey_mikro(vec2 xz, float b, float slope, float fp) {
    if (b < 0.5) {
        // Dünya: yakından keskin çim lifi/toprak granülü, yalnızca dik yamaçta kaya tabakası
        float yumusak = fbm_aa(xz * 0.65, fp * 0.65) * 0.58 + fbm_aa(xz * 3.8, fp * 3.8) * 0.42;
        float dik_kaya = ridged2(xz * 0.45) * 0.65 + fbm_aa(xz * 2.6, fp * 2.6) * 0.35;
        return mix(yumusak, dik_kaya, smoothstep(0.18, 0.42, slope));
    }
    if (b < 1.5) {
        // Merkür / Ay: siyah beneksiz, ince yüksek çözünürlüklü regolit tozu + mikro çakıl
        float taban_toz = fbm_aa(xz * 0.72, fp * 0.72);
        float ince_cakil = fbm_aa(xz * 4.6, fp * 4.6);
        float sirt = ridged2(xz * 0.28) * 0.25;
        return taban_toz * 0.52 + ince_cakil * 0.38 + sirt * 0.10;
    }
    if (b < 2.5) {
        // Venüs: yoğun volkanik toz + keskin pürüzlü bazalt kabuk
        return fbm_aa(xz * 0.55, fp * 0.55) * 0.58 + fbm_aa(xz * 3.4, fp * 3.4) * 0.42;
    }
    if (b < 3.5) {
        // Mars: keskin rüzgâr kumul dalgaları (ripple) + ince kızıl kum taneleri + dik kanyon kayası
        float dalga = 0.5 + 0.5 * sin(xz.x * 1.45 + xz.y * 0.65 + fbm2(xz * 0.12) * 5.2);
        float ince_dalga = 0.5 + 0.5 * sin(xz.x * 4.2 + xz.y * 1.8 + fbm2(xz * 0.45) * 3.0);
        float kum = dalga * 0.36 + ince_dalga * 0.16 + fbm_aa(xz * 3.8, fp * 3.8) * 0.48;
        float kanyon_kaya = ridged2(xz * 0.42) * 0.60 + fbm_aa(xz * 2.8, fp * 2.8) * 0.40;
        return mix(kum, kanyon_kaya, smoothstep(0.20, 0.44, slope));
    }
    if (b < 4.5) {
        // Kutup / Kar: rüzgârla şekillenmiş kar sırtları + ince kar kristalleri
        float kar_sirt = 0.5 + 0.5 * sin(xz.x * 0.52 + fbm2(xz * 0.14) * 3.8);
        return kar_sirt * 0.38 + fbm_aa(xz * 0.75, fp * 0.75) * 0.36 + fbm_aa(xz * 4.5, fp * 4.5) * 0.26;
    }
    // Lav / Jüpiter Derin Çekirdek: keskin bazalt kabuk + ince taş greni
    return ridged2(xz * 0.36) * 0.52 + fbm_aa(xz * 2.8, fp * 2.8) * 0.48;
}
void main() {
    vec3 N0 = normalize(ln);
    vec2 xz = lp.xz;
    float h = lp.y;
    float slope = 1.0 - clamp(N0.y, 0.0, 1.0);

    // Ekran uzayı piksel ayak izi (Nyquist anti-aliasing için)
    float fp = max(length(dFdx(xz)), length(dFdy(xz)));
    fp = clamp(fp, 0.002, 4.0);

    float detail_w = 1.0 - smoothstep(26.0, 140.0, dist_v);
    float close_w  = 1.0 - smoothstep(6.0, 42.0, dist_v);
    float n_macro = fbm2(xz * 0.028);
    float n_mid   = fbm_aa(xz * 0.22, fp * 0.22);
    float m0      = yuzey_mikro(xz, biyom, slope, fp);

    // Yakın mesafe yüksek çözünürlüklü mikro-gren (santimetre ölçeğinde keskin kum/toz/çim)
    float tane_orta = fbm_aa(xz * 5.2, fp * 5.2);
    float tane_ince = fbm_aa(xz * 19.5, fp * 19.5);
    float tane = tane_orta * 0.55 + tane_ince * 0.45;

    // Mesafeye uyarlanabilir analitik bump normali (yakında 1.5 cm keskinlik, uzakta sıfır titreme)
    float eps = clamp(dist_v * 0.0020, 0.016, 0.26);
    float gx = yuzey_mikro(xz + vec2(eps, 0.0), biyom, slope, fp) - m0;
    float gz = yuzey_mikro(xz + vec2(0.0, eps), biyom, slope, fp) - m0;
    // Yakında ek mikro-tane normal keskinliği
    float mgx = (fbm_aa((xz + vec2(eps, 0.0)) * 7.5, fp * 7.5) - fbm_aa(xz * 7.5, fp * 7.5)) * close_w;
    float mgz = (fbm_aa((xz + vec2(0.0, eps)) * 7.5, fp * 7.5) - fbm_aa(xz * 7.5, fp * 7.5)) * close_w;

    float bump_guc = (biyom > 3.5 && biyom < 4.5) ? 1.15 :
                     (biyom < 0.5 ? (1.25 + 1.65 * smoothstep(0.18, 0.42, slope)) : 1.85);
    vec2 grad = (vec2(gx, gz) + vec2(mgx, mgz) * 0.35) / max(eps * 4.2, 0.14);
    vec3 N = normalize(N0 - vec3(grad.x, 0.0, grad.y) * (bump_guc * (0.28 + 0.72 * detail_w) * 0.26));

    float strata = 0.5 + 0.5 * sin(h * 3.0 + n_mid * 3.5);
    vec3 alb = mix(col_a, col_b, clamp(n_macro * 1.1, 0.0, 1.0));
    vec3 emit = vec3(0.0);

    if (biyom < 0.5) {
        // DÜNYA veya ÖZEL EKZOGEZEGEN: ozel_renk_k=1 ise Dünya kopyası değil, kendi kimya/flora paleti!
        vec3 kum    = mix(vec3(0.77, 0.70, 0.54), col_c * 0.92, ozel_renk_k) * (0.91 + 0.18 * tane);
        vec3 cim1   = mix(vec3(0.16, 0.31, 0.12), col_a * 0.95, ozel_renk_k);
        vec3 cim2   = mix(vec3(0.25, 0.40, 0.16), col_b * 0.98, ozel_renk_k);
        vec3 toprak = mix(vec3(0.32, 0.25, 0.19), col_a * 0.68 + vec3(0.10, 0.08, 0.06), ozel_renk_k);
        vec3 kaya   = mix(vec3(0.28, 0.27, 0.26), vec3(0.47, 0.45, 0.42), m0 * 0.60 + strata * 0.40);
        kaya = mix(kaya, col_a * 0.55 + vec3(0.16, 0.15, 0.15), ozel_renk_k * 0.65);
        vec3 kar    = vec3(0.91, 0.94, 0.98);
        vec3 c = mix(cim1, cim2, clamp(n_mid * 0.65 + tane * 0.35, 0.0, 1.0));
        c = mix(c, toprak, smoothstep(0.56, 0.84, n_macro) * 0.34);
        c = mix(c, kum, 1.0 - smoothstep(0.15, 2.3, h));
        c = mix(c, kaya, smoothstep(0.18, 0.40, slope));
        float kar_m = smoothstep(17.5, 25.0, h + (n_macro - 0.5) * 4.0) * (1.0 - smoothstep(0.34, 0.56, slope));
        c = mix(c, kar, kar_m);
        alb = c;
    } else if (biyom < 1.5) {
        // MERKÜR: ince taneli doğal gri-bej regolit tozu (siyah benek yok, yüksek çözünürlük)
        vec3 toz_koyu = col_a * 0.92;
        vec3 toz_orta = col_b * 1.00;
        vec3 toz_acik = col_c * 0.98;
        vec3 taban = mix(toz_koyu, toz_orta, clamp(n_macro * 0.65 + n_mid * 0.35, 0.0, 1.0));
        alb = mix(taban, toz_acik, clamp(smoothstep(-3.0, 9.0, h) * 0.38 + m0 * 0.36 + tane * 0.26, 0.0, 1.0));
        alb = mix(alb, col_a * 0.78, smoothstep(0.22, 0.48, slope));
    } else if (biyom < 2.5) {
        // VENÜS: sıcak volkanik toz + derin çatlaklarda ince kor parıltısı
        alb = mix(col_a * 0.86, col_b * 1.04, n_mid * 0.55 + m0 * 0.45);
        float catlak = smoothstep(0.76, 0.90, ridged2(xz * 0.14 + 3.0)) * (1.0 - smoothstep(-2.0, 2.5, h));
        emit = vec3(1.1, 0.32, 0.04) * catlak * (0.65 + 0.25 * sin(zaman * 1.8 + xz.x * 0.2));
    } else if (biyom < 3.5) {
        // MARS: keskin kızıl kumul dalgaları + ince kum + dik kanyon kayası
        vec3 kum_c = mix(col_b, col_c, clamp(m0 * 0.55 + n_macro * 0.45, 0.0, 1.0));
        vec3 kanyon_kaya = mix(col_a * 0.72, col_b * 0.94, strata * 0.58 + m0 * 0.42);
        alb = mix(kum_c, kanyon_kaya, smoothstep(0.18, 0.42, slope));
    } else if (biyom < 4.5) {
        // KUTUP / BUZUL: temiz parlak beyaz kar + soğuk mavi buz gölgeleri
        vec3 buz_mavi = vec3(0.68, 0.82, 0.94);
        vec3 kar_beyaz = vec3(0.92, 0.96, 1.0);
        alb = mix(buz_mavi, kar_beyaz, 0.55 + 0.42 * m0);
        alb = mix(alb, vec3(0.32, 0.38, 0.46), smoothstep(0.28, 0.52, slope));
    } else {
        // LAV / DERİN ÇEKİRDEK: koyu bazalt kabuk + parlayan magma damarları
        alb = mix(vec3(0.10, 0.08, 0.07), vec3(0.25, 0.17, 0.14), m0 * 0.62 + strata * 0.38);
        float lav = smoothstep(0.70, 0.86, ridged2(xz * 0.14)) * (1.0 - smoothstep(-1.5, 3.8, h));
        emit = vec3(1.45, 0.36, 0.03) * lav * (0.8 + 0.2 * sin(zaman * 2.5 + xz.y * 0.3));
    }

    // Geniş gezegen enlem geçişi (kuzey/güney uzak bölgelerde doğal kutup kuşağı)
    if (tumu_modu > 0.5 && biyom < 3.8) {
        float kutup_m = smoothstep(260.0, 420.0, abs(xz.y) + (n_macro - 0.5) * 65.0);
        vec3 buz_c = mix(vec3(0.70, 0.84, 0.95), vec3(0.92, 0.96, 1.0), 0.55 + 0.40 * m0);
        alb = mix(alb, buz_c, kutup_m * (1.0 - 0.45 * smoothstep(0.24, 0.48, slope)));
    }

    // Yakın mesafe ince mikro-tane kontrastı (keskin, doğal, anti-aliased)
    alb *= (0.90 + 0.20 * tane * (0.35 + 0.65 * close_w));

    vec3 L = normalize(sun_dir);
    float ndl = max(dot(N, L), 0.0);
    float hemi = 0.5 + 0.5 * N.y;
    vec3 lit = alb * (amb_col * (0.58 + 0.42 * hemi) + sun_col * ndl * 1.38) + emit;

    // Kutup kar parıltısı (yakında hafif güneş ışıltısı)
    if (biyom > 3.5 && biyom < 4.5) {
        float parilti = smoothstep(0.86, 0.96, tane_ince) * close_w * ndl;
        lit += sun_col * parilti * 0.45;
    }

    // Atmosferik derinlik sisi (Aerial Perspective — ufukla pürüzsüz bütünleşir)
    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    vec3 out_col = mix(aces(lit), fog_col, fog);
    fragColor = vec4(out_col, 1.0);
}"""

# =====================================================================
#  2) GÖKYÜZÜ KUBBESİ SHADER'I (Rayleigh + Güneş + Bulut + Yıldız + Aurora)
# =====================================================================
VS_GOK = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
out vec3 dir_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    dir_v = normalize(p3d_Vertex.xyz);
}"""

FS_GOK = """#version 140
uniform vec3 zenit_col;
uniform vec3 ufuk_col;
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform float sun_size;
uniform float yildiz_k;
uniform float bulut_k;
uniform float aurora_k;
uniform vec3 bulut_col;
uniform float zaman;
uniform float irtifa;        // Oyuncu yüksekliği: yükseldikçe atmosfer uzaya doğru derinleşir
in vec3 dir_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
void main() {
    vec3 d = normalize(dir_v);
    float h = clamp(d.y, 0.0, 1.0);
    float uzay_k = clamp((irtifa - 55.0) / 260.0, 0.0, 0.65);
    vec3 zen_eff = mix(zenit_col, zenit_col * 0.24 + vec3(0.01, 0.02, 0.05), uzay_k);
    vec3 ufk_eff = mix(ufuk_col, ufuk_col * 0.82, uzay_k * 0.5);
    vec3 c = mix(ufk_eff, zen_eff, pow(h, 0.48));

    // Ufuk çizgisinde ince Rayleigh atmosfer saçılma kuşağı (tüm gezegeni 360° sarar)
    float atm_bant = exp(-abs(d.y) * 9.5) * (1.0 - yildiz_k * 0.72);
    c += ufk_eff * atm_bant * 0.18;

    if (d.y < 0.0) {
        c = mix(ufk_eff, ufk_eff * 0.58, clamp(-d.y * 2.5, 0.0, 1.0));
    }

    // Yıldızlar (ince nokta şeklinde, yükseldikçe atmosfer inceldiği için belirginleşir)
    float yld_eff = max(yildiz_k, uzay_k * 0.85 * smoothstep(0.10, 0.55, d.y));
    if (yld_eff > 0.01 && d.y > -0.02) {
        vec2 suv = vec2(atan(d.z, d.x), asin(clamp(d.y, -1.0, 1.0))) * 150.0;
        vec2 cell = floor(suv);
        vec2 f = fract(suv) - 0.5;
        float st = hash21(cell);
        float nokta = smoothstep(0.24, 0.02, length(f));
        float sp = smoothstep(0.986, 0.999, st) * nokta * smoothstep(0.0, 0.16, d.y);
        c += vec3(0.95, 0.97, 1.0) * sp * yld_eff * 1.9;
    }

    // Kutup Işıkları (Aurora Borealis — Dünya Kutup gecesinde/alacakaranlığında)
    if (aurora_k > 0.01 && d.y > 0.05) {
        vec2 auv = d.xz / (d.y + 0.35);
        float serit = sin(auv.x * 2.8 + fbm2(auv * 1.2 + vec2(zaman * 0.04, 0.0)) * 5.0);
        float mask = smoothstep(0.35, 0.95, serit) * smoothstep(0.06, 0.32, d.y) * (1.0 - smoothstep(0.55, 0.92, d.y));
        vec3 a_col = mix(vec3(0.10, 0.92, 0.56), vec3(0.28, 0.52, 0.98), clamp(d.y * 1.8, 0.0, 1.0));
        c += a_col * mask * aurora_k * 0.65;
    }

    // Güneş diski ve atmosferik hale (sadece ufuk üstündeyse veya çok yakınsa)
    vec3 L = normalize(sun_dir);
    if (L.y > -0.15) {
        float sd = max(dot(d, L), 0.0);
        float gor = smoothstep(-0.15, 0.08, L.y);
        float halo = pow(sd, 10.0) * 0.38 + pow(sd, 85.0) * 0.90;
        float disk = smoothstep(1.0 - sun_size * 0.0045, 1.0 - sun_size * 0.0022, sd);
        c += sun_col * (halo * (1.0 - 0.5 * yildiz_k) + disk * 2.2) * gor;
    }

    // Hareketli GPU bulut katmanı
    if (bulut_k > 0.01 && d.y > 0.03) {
        vec2 cuv = d.xz / (d.y + 0.16) * 0.52 + vec2(zaman * 0.007, zaman * 0.0025);
        float b = fbm2(cuv) * 0.65 + fbm2(cuv * 2.4 - vec2(zaman * 0.004, 0.0)) * 0.35;
        float mask = smoothstep(0.46, 0.78, b) * smoothstep(0.03, 0.22, d.y) * bulut_k;
        float sd = max(dot(d, L), 0.0);
        vec3 bc = bulut_col * (0.72 + 0.36 * pow(sd, 3.0));
        c = mix(c, bc, clamp(mask, 0.0, 0.92));
    }

    fragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}"""

# =====================================================================
#  3) DENİZ / OKYANUS SHADER'I (dalga + Fresnel + Güneş/Ay yansıması)
# =====================================================================
VS_SU = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform vec2 takip_xz;
in vec4 p3d_Vertex;
out vec3 lp;
out vec3 vv;
out float dist_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = vec3(p3d_Vertex.x + takip_xz.x, p3d_Vertex.y, p3d_Vertex.z + takip_xz.y);
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    dist_v = length(vv);
}"""

FS_SU = """#version 140
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform vec3 ufuk_col;
uniform vec3 fog_col;
uniform float fog_near;
uniform float fog_far;
uniform float zaman;
uniform mat4 p3d_ViewMatrix;
in vec3 lp;
in vec3 vv;
in float dist_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
void main() {
    vec2 p1 = lp.xz * 0.26 + vec2(zaman * 0.42, zaman * 0.24);
    vec2 p2 = lp.xz * 0.68 - vec2(zaman * 0.30, zaman * 0.50);
    float w1 = fbm2(p1);
    float w2 = vnoise2(p2);
    vec3 N = normalize(vec3((w1 - 0.5) * 0.24 + (w2 - 0.5) * 0.11, 1.0, (w2 - 0.5) * 0.24 - (w1 - 0.5) * 0.11));

    vec3 Nv = normalize(mat3(p3d_ViewMatrix) * N);
    vec3 Lv = normalize(mat3(p3d_ViewMatrix) * normalize(sun_dir));
    vec3 Vv = normalize(-vv);

    float fres = pow(1.0 - max(dot(Nv, Vv), 0.0), 4.0);
    float spec = pow(max(dot(Nv, normalize(Lv + Vv)), 0.0), 130.0);

    vec3 derin = vec3(0.015, 0.11, 0.24) * (0.35 + 0.65 * length(ufuk_col));
    vec3 sig   = vec3(0.04, 0.30, 0.42) * (0.35 + 0.65 * length(ufuk_col));
    vec3 base  = mix(derin, sig, clamp(w1 * 0.65, 0.0, 1.0));
    vec3 col   = mix(base, ufuk_col * 0.95, 0.18 + 0.68 * fres) + sun_col * spec * 1.7;

    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    fragColor = vec4(mix(aces(col), fog_col, fog), 0.94);
}"""

# =====================================================================
#  4) YÜKSEK DETAYLI MODERN BİNA SHADER'I (AO + pencereler + gece ışıkları)
# =====================================================================
VS_BINA = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 lp;
out vec3 ln;
out vec3 vcol;
out vec3 vv;
out float dist_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = p3d_Vertex.xyz;
    ln = normalize(p3d_Normal);
    vcol = p3d_Color.rgb;
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    dist_v = length(vv);
}"""

FS_BINA = """#version 140
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform vec3 amb_col;
uniform vec3 fog_col;
uniform float fog_near;
uniform float fog_far;
uniform float gece_k;      // 0: gündüz, 0.5: gün batımı, 1: gece
uniform mat4 p3d_ViewMatrix;
in vec3 lp;
in vec3 ln;
in vec3 vcol;
in vec3 vv;
in float dist_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
void main() {
    vec3 N = normalize(ln);
    vec3 L = normalize(sun_dir);
    float ndl = max(dot(N, L), 0.0);
    vec3 alb = vcol;
    vec3 emit = vec3(0.0);
    float cam_m = 0.0;

    // Zemin temas gölgesi (Contact AO): binalar zemine gerçekçi oturur
    float h_rel = max(0.0, lp.y - 3.2);
    float ao = 0.62 + 0.38 * smoothstep(0.0, 2.2, h_rel);

    if (abs(N.y) < 0.5) {
        float u = abs(N.x) > 0.5 ? lp.z : lp.x;
        float v = h_rel;
        float kat_v = fract(v / 3.3);
        float sut_u = fract(u / 2.4);
        // Pencere çerçevesi + balkon/kat bandı
        float pencere = step(0.15, sut_u) * step(sut_u, 0.85) * step(0.24, kat_v) * step(kat_v, 0.84);
        float kat_cizgi = 1.0 - step(0.08, kat_v);
        if (v < 3.1) {
            pencere = step(0.10, sut_u) * step(sut_u, 0.90) * step(0.12, v / 3.1) * step(v / 3.1, 0.86);
        }
        vec2 oda_id = floor(vec2(u / 2.4, v / 3.3)) + floor(lp.xz * 0.12);
        float r_id = hash21(oda_id);
        vec3 cam_renk = mix(vec3(0.11, 0.21, 0.34), vec3(0.20, 0.34, 0.48), r_id);
        vec3 cephe = vcol * (0.93 + 0.10 * vnoise2(vec2(u, v) * 2.2)) * (1.0 - 0.14 * kat_cizgi);
        alb = mix(cephe, cam_renk, pencere);
        cam_m = pencere;

        // Gece ve gün batımında rastgele pencerelerde sıcak iç mekan ışığı
        if (gece_k > 0.05 && pencere > 0.5) {
            float isik_acik = step(0.42, r_id);
            vec3 ic_renk = mix(vec3(1.0, 0.78, 0.42), vec3(0.88, 0.94, 1.0), step(0.82, r_id));
            emit = ic_renk * isik_acik * gece_k * (0.95 + 0.25 * (1.0 - kat_v));
        }
    } else {
        // Çatı betonu + ince çakıl dokusu
        alb = vcol * 0.70 * (0.90 + 0.18 * vnoise2(lp.xz * 1.5));
    }

    vec3 lit = alb * ao * (amb_col * (0.65 + 0.35 * max(N.y, 0.0)) + sun_col * ndl * 1.28) + emit;

    if (cam_m > 0.5) {
        vec3 Nv = normalize(mat3(p3d_ViewMatrix) * N);
        vec3 Lv = normalize(mat3(p3d_ViewMatrix) * L);
        vec3 Vv = normalize(-vv);
        float fres = pow(1.0 - max(dot(Nv, Vv), 0.0), 3.0);
        float spec = pow(max(dot(Nv, normalize(Lv + Vv)), 0.0), 56.0);
        lit += vec3(0.32, 0.54, 0.78) * fres * (0.45 * (1.0 - 0.65 * gece_k)) + sun_col * spec * 0.95;
    }

    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    fragColor = vec4(mix(aces(lit), fog_col, fog), 1.0);
}"""

# =====================================================================
#  5) GENEL IŞIKLANDIRILMIŞ NESNE SHADER'I (yollar, kayalar, ağaç, lamba, platform)
# =====================================================================
VS_NESNE = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 lp;
out vec3 ln;
out vec4 vcol;
out float dist_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = p3d_Vertex.xyz;
    ln = normalize(p3d_Normal);
    vcol = p3d_Color;
    dist_v = length((p3d_ModelViewMatrix * p3d_Vertex).xyz);
}"""

FS_NESNE = """#version 140
uniform vec4 p3d_ColorScale;
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform vec3 amb_col;
uniform vec3 fog_col;
uniform float fog_near;
uniform float fog_far;
uniform float gece_k;
in vec3 lp;
in vec3 ln;
in vec4 vcol;
in float dist_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
void main() {
    vec3 N = normalize(ln);
    vec3 L = normalize(sun_dir);
    float ndl = max(dot(N, L), 0.0);
    float micro = 0.92 + 0.16 * vnoise2(lp.xz * 2.2 + lp.y * 1.7);
    vec3 alb = vcol.rgb * p3d_ColorScale.rgb * micro;
    // Parlak lamba başlıkları (r>0.95, g>0.90) gece ve gün batımında kendinden parlar
    float lamba_m = step(0.95, vcol.r) * step(0.88, vcol.g);
    vec3 emit = alb * lamba_m * (0.45 + 1.35 * gece_k);
    vec3 lit = alb * (amb_col * (0.60 + 0.40 * max(N.y, 0.0)) + sun_col * ndl * 1.25) + emit;

    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    fragColor = vec4(mix(aces(lit), fog_col, fog), vcol.a * p3d_ColorScale.a);
}"""

# =====================================================================
#  6) GEZEGENE ÖZEL GERÇEKÇİ KAYA SHADER'I (Triplanar Ridged FBM + Stil)
# =====================================================================
FS_KAYA = """#version 140
uniform vec4 p3d_ColorScale;
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform vec3 amb_col;
uniform vec3 fog_col;
uniform vec3 ust_renk;
uniform float fog_near;
uniform float fog_far;
uniform float kaya_stil;   // 0:Dünya granit, 1:Merkür bazalt, 2:Venüs lav, 3:Mars kumtaşı, 4:Buzul, 5:Magma
in vec3 lp;
in vec3 ln;
in vec4 vcol;
in float dist_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
float tri_kaya(vec3 p, vec3 bw) {
    float f = fbm2(p.yz) * bw.x + fbm2(p.xz) * bw.y + fbm2(p.xy) * bw.z;
    float r = ridged2(p.yz * 0.85) * bw.x + ridged2(p.xz * 0.85) * bw.y + ridged2(p.xy * 0.85) * bw.z;
    return f * 0.65 + r * 0.35;
}
void main() {
    vec3 N0 = normalize(ln);
    vec3 bw = pow(abs(N0), vec3(4.0));
    bw /= max(bw.x + bw.y + bw.z, 0.0001);

    vec3 olcek = (kaya_stil > 2.5 && kaya_stil < 3.5) ? vec3(0.55, 1.55, 0.55) :
                 (kaya_stil > 3.5 && kaya_stil < 4.5) ? vec3(0.45, 0.85, 0.45) :
                 vec3(0.82, 0.82, 0.82);
    vec3 p = lp * olcek;
    float h0 = tri_kaya(p, bw);
    float eps = clamp(dist_v * 0.0020, 0.018, 0.12);
    float gx = tri_kaya(p + vec3(eps, 0.0, 0.0), bw) - h0;
    float gy = tri_kaya(p + vec3(0.0, eps, 0.0), bw) - h0;
    float gz = tri_kaya(p + vec3(0.0, 0.0, eps), bw) - h0;
    float bump_k = (kaya_stil > 3.5 && kaya_stil < 4.5) ? 1.9 : 2.8;
    vec3 N = normalize(N0 - (vec3(gx, gy, gz) / max(eps * 14.0, 0.45)) * bump_k);
    float ince_tas = vnoise2(lp.xz * 12.0 + lp.y * 9.0) * (1.0 - smoothstep(8.0, 45.0, dist_v));

    vec3 taban = vcol.rgb * p3d_ColorScale.rgb * (0.92 + 0.16 * ince_tas);
    vec3 koyu = taban * 0.68;
    vec3 acik = taban * 1.15;
    vec3 alb = mix(koyu, acik, clamp(h0 * 1.15, 0.0, 1.0));
    vec3 emit = vec3(0.0);

    if (kaya_stil > 2.5 && kaya_stil < 3.5) {
        // Mars: yatay sedimanter rüzgâr katmanları
        float strata = 0.5 + 0.5 * sin(lp.y * 5.2 + h0 * 3.4);
        alb *= 0.80 + 0.34 * strata;
    } else if (kaya_stil > 1.5 && kaya_stil < 2.5 || kaya_stil > 4.5) {
        // Venüs / Lav / Jüpiter Çekirdek: çatlaklarda sıcak magma ışıması
        float kor = smoothstep(0.72, 0.88, h0) * (1.0 - smoothstep(0.4, 0.85, N.y));
        emit = vec3(1.2, 0.30, 0.03) * kor * (kaya_stil > 4.5 ? 0.90 : 0.40);
    } else if (kaya_stil > 3.5 && kaya_stil < 4.5) {
        // Kutup / Buzul: mavi-beyaz buz katmanları
        alb = mix(vec3(0.55, 0.78, 0.94), vec3(0.92, 0.96, 1.0), clamp(h0 * 1.05, 0.0, 1.0));
    } else if (kaya_stil > 0.5 && kaya_stil < 1.5) {
        // Merkür: ince çukurlu bazalt taş greni
        float cukur = smoothstep(0.60, 0.82, vnoise2(lp.xz * 3.5 + lp.y * 2.5));
        alb *= 0.88 + 0.20 * cukur;
    }

    alb *= 0.84 + 0.24 * smoothstep(0.18, 0.78, h0);
    float toz_m = smoothstep(0.56, 0.88, N.y) * smoothstep(0.24, 0.74, fbm2(lp.xz * 0.65));
    alb = mix(alb, ust_renk, toz_m * 0.45);

    vec3 L = normalize(sun_dir);
    float ndl = max(dot(N, L), 0.0);
    float hemi = 0.5 + 0.5 * N.y;
    vec3 lit = alb * (amb_col * (0.68 + 0.32 * hemi) + sun_col * ndl * 1.35) + emit;
    if (kaya_stil > 3.5 && kaya_stil < 4.5) {
        lit += sun_col * pow(max(dot(N, normalize(L + vec3(0.0, 0.6, 0.8))), 0.0), 32.0) * 0.40;
    }

    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    fragColor = vec4(mix(aces(lit), fog_col, fog), 1.0);
}"""

# =====================================================================
#  7) GAZ / BUZ DEVİ ÇOK KATMANLI BULUT DENİZİ + ŞİMŞEK SHADER'I
# =====================================================================
VS_BULUT_DENIZ = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform vec2 takip_xz;
in vec4 p3d_Vertex;
out vec3 lp;
out float dist_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = vec3(p3d_Vertex.x + takip_xz.x, p3d_Vertex.y, p3d_Vertex.z + takip_xz.y);
    dist_v = length((p3d_ModelViewMatrix * p3d_Vertex).xyz);
}"""

FS_BULUT_DENIZ = """#version 140
uniform vec3 col_a;
uniform vec3 col_b;
uniform vec3 col_c;
uniform vec3 fog_col;
uniform float fog_near;
uniform float fog_far;
uniform float zaman;
uniform float hiz;
uniform float katman_a;
uniform float simsek_k;
in vec3 lp;
in float dist_v;
out vec4 fragColor;
""" + GLSL_ORTAK + """
void main() {
    vec2 p = lp.xz * 0.016 + vec2(zaman * 0.045 * hiz, zaman * 0.008);
    float q1 = fbm2(p * 1.3 + vec2(0.0, zaman * 0.018));
    float q2 = fbm2(p * 2.6 + vec2(q1 * 1.8, -q1 * 1.4));
    float bant = 0.5 + 0.5 * sin(lp.z * 0.032 + q1 * 5.2);
    float girdap = fbm2(p * 3.8 + vec2(q2 * 2.4, q1 * 1.6));
    vec3 c = mix(col_a, col_b, bant);
    c = mix(c, col_c, smoothstep(0.38, 0.84, girdap) * 0.85);
    // Bulut kabarıklık gölgesi
    float kabarik = smoothstep(0.28, 0.78, q2);
    c *= 0.72 + 0.45 * kabarik;

    // Bulut içi fırtına şimşekleri (gaz devlerinde atmosfer derinliği)
    if (simsek_k > 0.05) {
        vec2 hucre = floor(lp.xz * 0.018);
        float t_adim = floor(zaman * 2.2 + hash21(hucre) * 10.0);
        float cak = smoothstep(0.955, 0.995, hash21(hucre + vec2(t_adim, t_adim * 0.37)));
        float nokta = smoothstep(0.45, 0.05, length(fract(lp.xz * 0.018) - 0.5));
        c += vec3(0.75, 0.88, 1.0) * cak * nokta * simsek_k * 2.2;
    }

    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    float alfa = katman_a < 0.99 ? clamp(smoothstep(0.32, 0.78, q2) * katman_a, 0.0, 0.92) : 1.0;
    fragColor = vec4(mix(aces(c * 1.18), fog_col, fog), alfa);
}"""

_SHADER_KAYNAK = {
    "arazi": (VS_ARAZI, FS_ARAZI),
    "gok": (VS_GOK, FS_GOK),
    "su": (VS_SU, FS_SU),
    "bina": (VS_BINA, FS_BINA),
    "nesne": (VS_NESNE, FS_NESNE),
    "kaya": (VS_NESNE, FS_KAYA),
    "bulut_deniz": (VS_BULUT_DENIZ, FS_BULUT_DENIZ),
}
_SHADERLER = {}


# Açıklama: Yüzey gölgelendiricisini hazırlar
def _shader(ad):
    if ad not in _SHADERLER:
        vs, fs = _SHADER_KAYNAK[ad]
        _SHADERLER[ad] = Shader(language=Shader.GLSL, vertex=vs, fragment=fs)
    return _SHADERLER[ad]


# =====================================================================
#  YARDIMCI GEOMETRİ BİRLEŞTİRİCİ (MeshToplayici) — GELİŞTİRİCİ: BURÇİN KARAKUŞ
#  NASIL ÇALIŞIR?:
#    - Yüzlerce bina, cadde, ağaç, sokak lambası ve gezegene özgü organik kayayı ayrı
#      Entity nesneleri yapmak yerine köşe/normal/renk dizilerinde birleştirip TEK BİR
#      GPU Mesh'i olarak gönderir (Mesh Batching -> minimum Draw Call, maksimum FPS).
#    - kaya() metodu her gezegenin fiziksel şartına göre 6 farklı morfoloji üretir:
#      Mars'ta rüzgâr aşındırmalı katmanlı kumtaşı, Merkür'de keskin krater bazaltı,
#      Venüs'te yüksek basınç altında yassılaşmış lav kubbesi, Dünya'da yuvarlak granit.
# =====================================================================
class MeshToplayici:
    """Çok sayıda kutu, kaya, buzdağı vb. şekli tek bir GPU Mesh'inde birleştirir."""

    # Açıklama: Nesneyi kurar
    def __init__(self):
        self.v, self.n, self.c, self.t = [], [], [], []

    # Açıklama: Ağa renkli bir kutu ekler
    def kutu(self, cx, cy, cz, sx, sy, sz, renk):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        col = Color(*renk, 1.0) if len(renk) == 3 else Color(*renk)
        yuzler = [
            ((0, 1, 0),  [(-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz)]),
            ((0, -1, 0), [(-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz)]),
            ((0, 0, 1),  [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
            ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
            ((1, 0, 0),  [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
            ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ]
        for norm, koseler in yuzler:
            b = len(self.v)
            nv = Vec3(*norm)
            for kx, ky, kz in koseler:
                self.v.append(Vec3(cx + kx, cy + ky, cz + kz))
                self.n.append(nv)
                self.c.append(col)
            self.t.append((b, b + 1, b + 2))
            self.t.append((b, b + 2, b + 3))

    def kaya(self, cx, cy, cz, rx, ry, rz, renk, R, detay=1, stil="doga_granit"):
        """Gezegen şartlarına göre farklılaşan, smooth-normalli organik 3B kaya/buzul/lav oluşumu."""
        col = Color(*renk, 1.0) if len(renk) == 3 else Color(*renk)
        en = 8 if detay >= 1 else 6
        boy = 12 if detay >= 1 else 9
        f1, f2, f3 = R.uniform(0, 6.283), R.uniform(0, 6.283), R.uniform(0, 6.283)
        rot = R.uniform(0, 6.283)
        cr, sr = math.cos(rot), math.sin(rot)
        egik_x, egik_z = R.uniform(-0.14, 0.14), R.uniform(-0.14, 0.14)

        pts = []
        for i in range(en + 1):
            theta = math.pi * i / en
            st, ct = math.sin(theta), math.cos(theta)
            for j in range(boy):
                phi = 2.0 * math.pi * j / boy
                nx0, ny0, nz0 = st * math.cos(phi), ct, st * math.sin(phi)

                if stil == "ruzgar_kumtasi":
                    # Mars: rüzgârla yumuşakça aşınmış, yatay katmanlı sedimanter kumtaşı
                    kat = 1.0 + 0.10 * math.sin(ny0 * 7.0 + f1) + 0.13 * math.cos(nx0 * 2.5 + nz0 * 2.2 + f2)
                    alt_oy = 0.88 + 0.16 * _smoothstep(-0.45, 0.25, ny0)
                    d = kat * alt_oy
                    ny_s = ny0 * 0.82
                elif stil == "krater_bazalt":
                    # Merkür: havasız ortamda keskin kırıklı, parçalanmış köşeli bazalt
                    d = 1.0 + 0.22 * abs(math.sin(nx0 * 3.1 + f1)) - 0.14 * abs(math.cos(nz0 * 3.4 + f2)) + 0.10 * math.sin(ny0 * 4.0 + f3)
                    ny_s = ny0
                elif stil == "volkanik_lav":
                    # Venüs: yüksek basınç altında yassılaşmış bazalt levha / lav kubbesi
                    d = 1.0 + 0.18 * math.sin(nx0 * 2.0 + f1) * math.cos(nz0 * 2.0 + f2) + 0.08 * math.sin(ny0 * 5.0 + f3)
                    ny_s = ny0 * 0.55
                elif stil == "buzul_kristal":
                    # Kutup / Buz: dikey sırtlı, kristal kesitli buzul kütlesi
                    sirt = 1.0 + 0.22 * math.cos(phi * 5.0 + f1) * (1.0 - abs(ny0) * 0.5)
                    d = sirt * (1.05 - 0.25 * max(0.0, ny0))
                    ny_s = ny0 * 1.35
                elif stil == "magma_bazalt":
                    # Lav / Jüpiter Derin Çekirdek: sütunlu obsidyen / bazalt oluşumu
                    d = 1.0 + 0.18 * math.cos(phi * 6.0 + f2) + 0.08 * math.sin(ny0 * 3.5 + f3)
                    ny_s = ny0 * 1.15
                else:
                    # Dünya: su ve yağmurla yuvarlaklaşmış organik nehir/dağ graniti
                    d = (1.0
                         + 0.14 * math.sin(nx0 * 2.2 + f1) * math.cos(nz0 * 2.0 + f2)
                         + 0.09 * math.sin(ny0 * 2.8 + nx0 * 1.8 + f3))
                    ny_s = (-0.2 + (ny0 + 0.2) * 0.55) if ny0 < -0.2 else ny0

                lx = nx0 * rx * d + ny_s * rx * egik_x
                ly = ny_s * ry * d
                lz = nz0 * rz * d + ny_s * rz * egik_z
                pts.append(Vec3(cx + lx * cr - lz * sr, cy + ly, cz + lx * sr + lz * cr))

        tris_l = []
        n_acc = [Vec3(0, 0, 0) for _ in pts]
        for i in range(en):
            for j in range(boy):
                jn = (j + 1) % boy
                a, b = i * boy + j, i * boy + jn
                c, d_ = (i + 1) * boy + j, (i + 1) * boy + jn
                if i > 0:
                    tris_l.append((a, c, b))
                if i < en - 1:
                    tris_l.append((b, c, d_))

        for i0, i1, i2 in tris_l:
            fn = (pts[i1] - pts[i0]).cross(pts[i2] - pts[i0])
            n_acc[i0] += fn
            n_acc[i1] += fn
            n_acc[i2] += fn

        base_idx = len(self.v)
        for p, na in zip(pts, n_acc):
            nv = na.normalized() if na.length() > 1e-6 else Vec3(0, 1, 0)
            self.v.append(p)
            self.n.append(nv)
            self.c.append(col)
        for i0, i1, i2 in tris_l:
            self.t.append((base_idx + i0, base_idx + i1, base_idx + i2))

    def cam_agaci(self, ax, ay, az, olcek=1.0):
        """Doğal çok katmanlı koyu yeşil çam silüeti (abartısız ve tutarlı)."""
        s = olcek
        self.kutu(ax, ay + 1.1 * s, az, 0.30 * s, 2.2 * s, 0.30 * s, (0.28, 0.20, 0.14))
        self.kutu(ax, ay + 2.5 * s, az, 2.4 * s, 1.2 * s, 2.4 * s, (0.12, 0.25, 0.12))
        self.kutu(ax, ay + 3.5 * s, az, 1.8 * s, 1.1 * s, 1.8 * s, (0.15, 0.30, 0.14))
        self.kutu(ax, ay + 4.4 * s, az, 1.15 * s, 1.0 * s, 1.15 * s, (0.18, 0.34, 0.16))
        self.kutu(ax, ay + 5.1 * s, az, 0.55 * s, 0.7 * s, 0.55 * s, (0.21, 0.38, 0.18))

    # Açıklama: Toplanan verilerden 3B model üretir
    def olustur(self):
        if not self.v:
            return None
        return Mesh(vertices=self.v, normals=self.n, colors=self.c, triangles=self.t)


# Açıklama: Arazi için 2B gürültü üreteci
class _Gurultu2D:
    # Açıklama: Nesneyi kurar
    def __init__(self, R, n=64):
        self.n = n
        self.t = [[R.random() for _ in range(n)] for _ in range(n)]

    # Açıklama: Noktadaki gürültü değerini hesaplar
    def al(self, x, y):
        n, t = self.n, self.t
        xi, yi = math.floor(x), math.floor(y)
        fx, fy = x - xi, y - yi
        fx = fx * fx * (3.0 - 2.0 * fx)
        fy = fy * fy * (3.0 - 2.0 * fy)
        a, b = t[xi % n][yi % n], t[(xi + 1) % n][yi % n]
        c, d = t[xi % n][(yi + 1) % n], t[(xi + 1) % n][(yi + 1) % n]
        return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy

    # Açıklama: Katmanlı gürültü ile doğal arazi detayı üretir
    def fbm(self, x, y, oktav=4):
        s, a, f, tot = 0.0, 1.0, 1.0, 0.0
        for _ in range(oktav):
            s += a * self.al(x * f + 37.0, y * f + 71.0)
            tot += a
            a *= 0.5
            f *= 2.05
        return s / tot


# Açıklama: Yumuşak geçiş fonksiyonu
def _smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


class GercekciYuzey:
    """Seçilen gezegen, bölge ve gündüz/gece durumuna göre GPU ağırlıklı 3B yüzey kurar."""

    # Açıklama: Nesneyi kurar
    def __init__(self, kok, v, bolge=None, zaman_dilimi="Gündüz", algilanan_bolge=None, hit_rgb=None):
        self.kok = kok
        self.v = v
        self.ad = v["ad"]
        secim = bolge or "Otomatik"
        self.tumu_modu = (secim == "Tümü")
        self.otomatik_modu = (secim == "Otomatik")
        self.hit_rgb = hit_rgb if self.otomatik_modu else None

        if self.otomatik_modu:
            self.bolge = algilanan_bolge or (gezegen_bolgeleri(v)[2] if len(gezegen_bolgeleri(v)) > 2 else "Doğal Arazi")
            self.bolge_etiket = f"Otomatik ({self.bolge})"
        elif self.tumu_modu:
            self.bolge = "Tümü"
            self.bolge_etiket = "Tümü (Tüm Gezegen)"
        else:
            self.bolge = secim
            self.bolge_etiket = secim

        self.zaman_dilimi = zaman_dilimi or "Gündüz"
        self.bio = astrobiyoloji.analiz_et(v)
        self.cekirdek_modu = ("Çekirdek" in self.bolge)
        self.gaz = gaz_devi_mi(v) and not self.cekirdek_modu
        self.gaz_yuzeysiz = self.gaz
        self.dunya = (self.ad == "Dünya")
        self.sehir_var = (self.dunya and (self.bolge == "Ilıman Kıyı Şehri" or self.tumu_modu))
        su_y = float(v.get("su_orani", 0.0))
        self.okyanus_modu = (self.dunya and self.bolge == "Açık Okyanus") or (
            not self.dunya and not self.gaz and (v.get("tur_ad") == "Okyanus" or su_y >= 84.0)
        )
        self.kutup_modu = ("Kutup" in self.bolge)
        self.metan_denizi = (v.get("yuzey_tip") == "metan" and ("Metan" in self.bolge or self.tumu_modu))
        self.ozel_su_var = (not self.dunya and not self.gaz and not self.okyanus_modu and not self.kutup_modu and su_y >= 20.0)
        self.platform_modu = self.gaz or self.okyanus_modu

        self._tohum = sum(map(ord, self.ad + self.bolge)) * 997 + 19
        self.R = random.Random(self._tohum)
        self.gur = _Gurultu2D(self.R)
        self.engeller = []
        self.numuneler = []
        self.zamanli_shaderlar = []
        self.parcaciklar = []
        self.canli_sistemi = None
        self.canlilar = []
        self.parcalar = []
        self.arazi_chunklar = {}       # (cx, cz) -> {"ent": Entity, "lod": int}
        self.kaya_chunklar = {}        # (cx, cz) -> Entity | None
        self.son_chunk = None
        self.gok_kubbe = None
        self.halka_ent = None
        self.su_ent = None
        self.bulut_katmanlari = []
        self.platform_kok = None
        self.konsol_yerel = Vec3(0, 0, 0)
        self.platform_yari = 11.2 if self.platform_modu else 4.6

        self._biyom_hazirla()
        self._gokyuzu_kur()
        if self.gaz:
            self._gaz_platformu_kur()
            if self.bio.get("fauna_tip") == "suzulen":
                self._biyosfer_ve_canlilar_kur(sadece_hava=True)
        elif self.okyanus_modu:
            self._okyanus_platformu_kur()
            if not self.dunya:
                self._biyosfer_ve_canlilar_kur(sadece_hava=True)
        else:
            self._arazi_kur()
            if self.sehir_var:
                self._dunya_sehir_ve_deniz_kur()
                if self.tumu_modu:
                    self._kutup_buzullari_kur(sadece_kuzey=True)
            elif self.dunya and not self.kutup_modu:
                self._dunya_doga_kur()
            elif self.kutup_modu or v.get("yuzey_tip") == "buz" or v.get("tur_ad") == "Buz":
                self._kutup_buzullari_kur()
            elif self.metan_denizi or self.ozel_su_var:
                self._su_kur(-440.0, 440.0)
            if not self.dunya and self.bio.get("skor", 0) >= 18:
                self._biyosfer_ve_canlilar_kur(sadece_hava=False)
            self._cevre_ve_numuneler_kur()
            self._kayalik_ucan_platform_kur()
        self._hava_parcaciklari_kur()

    # ---------- biyom, ışık ve zaman dilimi ----------
    def _biyom_hazirla(self):
        v, ad = self.v, self.ad
        au = max(0.25, float(v.get("au", 1.0)))
        atm_k = float(v.get("atm_k", 0.3))
        sicak = float(v.get("sicak", 15.0))
        bilgi = v.get("bilgi", "").lower()

        ana = hex_rgb(v["renk"])
        if v.get("palet"):
            pal = tuple(hex_rgb(c) for c in v["palet"])
        elif ad in PALET:
            pal = tuple(hex_rgb(c) for c in PALET[ad])
        else:
            pal = (ton(ana, 0.45), ana, ton(ana, 1.35))
        self.col_a = Vec3(*(c / 255.0 for c in pal[0]))
        self.col_b = Vec3(*(c / 255.0 for c in pal[1]))
        self.col_c = Vec3(*(c / 255.0 for c in pal[2]))
        # 'Otomatik' inişte tıklanan pikselin gerçek dış görünüm rengini yüzeye harmanla!
        if self.hit_rgb is not None and not self.dunya:
            hr = Vec3(*self.hit_rgb)
            self.col_b = self.col_b * 0.42 + hr * 0.58
            self.col_a = self.col_a * 0.45 + (hr * 0.52) * 0.55
            self.col_c = self.col_c * 0.45 + Vec3(min(1, hr.x * 1.25), min(1, hr.y * 1.25), min(1, hr.z * 1.25)) * 0.55
        self.aurora_k = 0.0
        self.gece_k = 1.0 if self.zaman_dilimi == "Gece" else (0.55 if self.zaman_dilimi == "Gün Batımı" else 0.0)

        if self.dunya:
            self.biyom = 4.0 if self.kutup_modu else 0.0
            self.gen = 16.0 if self.kutup_modu else 28.0
            self.olcek, self.krater_n = 58.0, 0
            if self.zaman_dilimi == "Gece":
                self.zenit = Vec3(0.015, 0.025, 0.065)
                self.ufuk = Vec3(0.04, 0.065, 0.13)
                self.sun_dir = Vec3(0.40, 0.32, 0.85).normalized()  # ay ışığı
                self.sun_col = Vec3(0.22, 0.30, 0.48)
                self.amb_col = Vec3(0.09, 0.12, 0.20)
                self.yildiz_k, self.bulut_k = 0.92, 0.25
                self.bulut_col = Vec3(0.16, 0.20, 0.30)
                self.aurora_k = 1.0 if self.kutup_modu else 0.0
            elif self.zaman_dilimi == "Gün Batımı":
                self.zenit = Vec3(0.16, 0.22, 0.46)
                self.ufuk = Vec3(0.92, 0.48, 0.26)
                self.sun_dir = Vec3(0.62, 0.14, 0.77).normalized()
                self.sun_col = Vec3(1.15, 0.62, 0.32)
                self.amb_col = Vec3(0.30, 0.22, 0.26)
                self.yildiz_k, self.bulut_k = 0.18, 0.60
                self.bulut_col = Vec3(0.96, 0.62, 0.44)
                self.aurora_k = 0.45 if self.kutup_modu else 0.0
            else:
                self.zenit = Vec3(0.14, 0.38, 0.76)
                self.ufuk = Vec3(0.66, 0.81, 0.95)
                self.sun_dir = Vec3(0.54, 0.56, 0.62).normalized()
                self.sun_col = Vec3(1.0, 0.96, 0.88)
                self.amb_col = Vec3(0.32, 0.42, 0.56)
                self.yildiz_k, self.bulut_k = 0.0, 0.62
                self.bulut_col = Vec3(0.96, 0.97, 0.99)
            self.fog_near, self.fog_far = (36.0, 155.0) if self.kutup_modu else (58.0, 225.0)
        elif ad == "Merkür":
            self.biyom = 1.0
            self.gen, self.olcek, self.krater_n = 11.0, 48.0, 18
            self.zenit, self.ufuk = Vec3(0.01, 0.01, 0.02), Vec3(0.02, 0.02, 0.03)
            self.sun_dir = Vec3(0.60, 0.48 if self.gece_k < 0.8 else 0.10, 0.64).normalized()
            self.sun_col = Vec3(1.25, 1.18, 1.05) * (0.25 if self.gece_k > 0.8 else 1.0)
            self.amb_col = Vec3(0.08, 0.08, 0.10)
            self.fog_near, self.fog_far = 95.0, 250.0
            self.yildiz_k, self.bulut_k, self.bulut_col = 1.0, 0.0, Vec3(0.8, 0.8, 0.8)
        elif ad == "Venüs":
            self.biyom = 2.0
            self.gen, self.olcek, self.krater_n = 18.0, 62.0, 2
            k_g = 0.42 if self.gece_k > 0.8 else 1.0
            self.zenit = Vec3(0.52, 0.30, 0.08) * k_g
            self.ufuk = Vec3(0.84, 0.56, 0.20) * k_g
            self.sun_dir = Vec3(0.35, 0.72, 0.58).normalized()
            self.sun_col = Vec3(1.0, 0.68, 0.32) * k_g
            self.amb_col = Vec3(0.42, 0.28, 0.12) * k_g
            self.fog_near, self.fog_far = 16.0, 95.0
            self.yildiz_k, self.bulut_k, self.bulut_col = 0.0, 0.95, Vec3(0.92, 0.66, 0.28) * k_g
        elif ad == "Mars":
            self.biyom = 4.0 if self.kutup_modu else 3.0
            self.gen, self.olcek = 17.0, 60.0
            self.krater_n = 16 if "Krater" in self.bolge else 8
            k_g = 0.28 if self.gece_k > 0.8 else (0.72 if self.gece_k > 0.3 else 1.0)
            self.zenit = Vec3(0.34, 0.18, 0.12) * k_g
            self.ufuk = Vec3(0.76, 0.47, 0.31) * k_g
            self.sun_dir = Vec3(0.58, 0.44 if self.gece_k < 0.3 else 0.14, 0.68).normalized()
            self.sun_col = Vec3(1.0, 0.86, 0.72) * k_g
            self.amb_col = Vec3(0.34, 0.22, 0.16) * max(0.35, k_g)
            self.fog_near, self.fog_far = 36.0, 170.0
            self.yildiz_k = 0.85 if self.gece_k > 0.8 else 0.08
            self.bulut_k, self.bulut_col = 0.18, Vec3(0.82, 0.58, 0.44) * k_g
        elif self.cekirdek_modu:
            # Jüpiter Derin Kayalık Çekirdek (Simülasyon): yüksek basınçlı bazalt + kızıl/altın magma + yoğun atmosfer
            self.biyom = 5.0
            self.gen, self.olcek, self.krater_n = 20.0, 56.0, 7
            self.zenit = Vec3(0.32, 0.16, 0.08)
            self.ufuk = Vec3(0.76, 0.42, 0.20)
            self.sun_dir = Vec3(0.42, 0.58, 0.68).normalized()
            self.sun_col = Vec3(1.0, 0.72, 0.42)
            self.amb_col = Vec3(0.38, 0.22, 0.14)
            self.fog_near, self.fog_far = 28.0, 145.0
            self.yildiz_k, self.bulut_k, self.bulut_col = 0.0, 0.92, Vec3(0.86, 0.56, 0.34)
        elif self.gaz:
            self.biyom, self.gen, self.olcek, self.krater_n = 4.0, 0.0, 50.0, 0
            ar = hex_rgb(v.get("atm_renk", v["renk"]))
            base = Vec3(*(c / 255.0 for c in ar))
            if "Kırmızı Leke" in self.bolge:
                self.col_a = Vec3(0.45, 0.14, 0.08)
                self.col_b = Vec3(0.78, 0.32, 0.18)
                self.col_c = Vec3(0.95, 0.68, 0.44)
                base = Vec3(0.84, 0.42, 0.24)
            k_g = 0.35 if self.gece_k > 0.8 else 1.0
            self.zenit = base * (0.42 * k_g)
            self.ufuk = Vec3(min(1, base.x * 0.95 + 0.12), min(1, base.y * 0.95 + 0.12), min(1, base.z * 0.95 + 0.12)) * k_g
            self.sun_dir = Vec3(0.45, 0.52, 0.72).normalized()
            self.sun_col = Vec3(1.0, 0.95, 0.86) * max(0.45, min(1.1, 1.1 / (au ** 0.28))) * k_g
            self.amb_col = (base * 0.42 + Vec3(0.08, 0.08, 0.10)) * max(0.4, k_g)
            self.fog_near, self.fog_far = 30.0, 150.0
            self.yildiz_k = 0.55 if self.gece_k > 0.8 else 0.0
            self.bulut_k, self.bulut_col = 0.85, self.col_c * k_g
        else:
            ytip = v.get("yuzey_tip")
            tur_ad = v.get("tur_ad")
            if tur_ad == "Dünya Benzeri" or (not v.get("uydu_mu") and self.bio.get("skor", 0) >= 50 and float(v.get("su_orani", 0)) >= 25 and not self.kutup_modu):
                self.biyom = 0.0
                self.gen, self.olcek, self.krater_n = 22.0, 58.0, 0
                # Özel gezegenlerin 3B zemini Dünya kopyası değil, kendi kimya/ışık/atmosferine özgü!
                kimya = v.get("kimya", "Silikat-Kaya")
                isik = float(v.get("isik", 1.0))
                atm_tip = v.get("atm_tip", "Oksijen-Azot")
                if isik <= 0.55 or atm_tip == "CO2 Sera":
                    self.col_a = Vec3(0.24, 0.12, 0.28)
                    self.col_b = Vec3(0.36, 0.22, 0.42)
                    self.col_c = Vec3(0.56, 0.48, 0.62)
                elif kimya == "Demir Oksit":
                    self.col_a = Vec3(0.38, 0.24, 0.14)
                    self.col_b = Vec3(0.54, 0.34, 0.18)
                    self.col_c = Vec3(0.76, 0.58, 0.40)
                elif kimya == "Karbon / Organik":
                    self.col_a = Vec3(0.08, 0.24, 0.22)
                    self.col_b = Vec3(0.16, 0.38, 0.32)
                    self.col_c = Vec3(0.52, 0.62, 0.56)
                elif kimya == "Bazalt-Volkanik":
                    self.col_a = Vec3(0.18, 0.16, 0.15)
                    self.col_b = Vec3(0.34, 0.30, 0.20)
                    self.col_c = Vec3(0.58, 0.50, 0.38)
                elif kimya == "Kükürt-Tuz":
                    self.col_a = Vec3(0.28, 0.32, 0.14)
                    self.col_b = Vec3(0.52, 0.56, 0.24)
                    self.col_c = Vec3(0.84, 0.80, 0.44)
                else:
                    self.col_a = Vec3(0.14, 0.32, 0.24)
                    self.col_b = Vec3(0.32, 0.46, 0.24)
                    self.col_c = Vec3(0.76, 0.66, 0.46)
            elif tur_ad == "Çöl":
                self.biyom = 3.0
                self.gen, self.olcek, self.krater_n = 15.0, 56.0, 5
            elif tur_ad == "Buz":
                self.biyom = 4.0
                self.gen, self.olcek, self.krater_n = 15.0, 54.0, 6
            elif tur_ad == "Lav" or ytip == "lav":
                self.biyom = 5.0
                self.gen, self.olcek, self.krater_n = 16.0, 52.0, 6
            elif ytip == "metan":
                self.biyom = 2.0
                self.gen, self.olcek, self.krater_n = 15.0, 56.0, 3
            elif ytip == "buz":
                self.biyom = 4.0
                self.gen, self.olcek, self.krater_n = (19.0 if "Kanyon" in self.bolge else 13.0), 54.0, 9
            elif ytip == "regolit":
                self.biyom = 1.0
                self.gen, self.olcek, self.krater_n = 13.0, 48.0, (20 if "Krater" in self.bolge else 13)
            elif self.kutup_modu or sicak <= -35 or "buz" in bilgi:
                self.biyom = 4.0
                self.gen, self.olcek, self.krater_n = 15.0, 55.0, (14 if "Krater" in self.bolge else 7)
            elif sicak >= 140 or "lav" in bilgi:
                self.biyom = 5.0
                self.gen, self.olcek, self.krater_n = 15.0, 55.0, (14 if "Krater" in self.bolge else 7)
            else:
                self.biyom = 3.0 if atm_k > 0.15 else 1.0
                self.gen, self.olcek, self.krater_n = 15.0, 55.0, (14 if "Krater" in self.bolge else 7)
            ar = hex_rgb(v.get("atm_renk", v["renk"]))
            base = Vec3(*(c / 255.0 for c in ar))
            k_g = 0.30 if self.gece_k > 0.8 else 1.0
            if atm_k < 0.12:
                self.zenit, self.ufuk = Vec3(0.01, 0.015, 0.03), Vec3(0.03, 0.04, 0.06)
                self.yildiz_k, self.bulut_k = 0.98, 0.0
                self.fog_near, self.fog_far = 85.0, 240.0
            else:
                self.zenit = base * (0.45 * k_g)
                self.ufuk = Vec3(min(1, base.x * 0.85 + 0.12), min(1, base.y * 0.85 + 0.12), min(1, base.z * 0.85 + 0.12)) * k_g
                self.yildiz_k = 0.80 if self.gece_k > 0.8 else max(0.0, 0.35 - atm_k)
                if "bulut_oran" in v:
                    self.bulut_k = max(0.0, min(0.95, float(v["bulut_oran"]) / 100.0))
                else:
                    self.bulut_k = min(0.85, atm_k * 0.95)
                self.fog_near, self.fog_far = (22.0, 125.0) if ytip == "metan" else (34.0, 175.0)
            self.sun_dir = Vec3(0.55, 0.50, 0.66).normalized()
            self.sun_col = Vec3(1.0, 0.94, 0.85) * max(0.50, min(1.2, 1.15 / (au ** 0.3))) * k_g
            self.amb_col = self.ufuk * 0.35 + Vec3(0.14, 0.14, 0.16)
            self.bulut_col = self.col_c * k_g

        self.sun_size = max(1.2, min(18.0, 5.2 / (au ** 0.65)))
        # Gezegen şartlarına özel kaya şekli + GPU kaya stili (her gezegen benzersiz!)
        if self.kutup_modu or self.biyom == 4.0:
            self.kaya_stil_ad, self.kaya_stil_kod = "buzul_kristal", 4.0
        elif self.ad == "Mars":
            self.kaya_stil_ad, self.kaya_stil_kod = "ruzgar_kumtasi", 3.0
        elif self.ad == "Merkür":
            self.kaya_stil_ad, self.kaya_stil_kod = "krater_bazalt", 1.0
        elif self.ad == "Venüs":
            self.kaya_stil_ad, self.kaya_stil_kod = "volkanik_lav", 2.0
        elif self.cekirdek_modu or self.biyom == 5.0:
            self.kaya_stil_ad, self.kaya_stil_kod = "magma_bazalt", 5.0
        elif self.dunya:
            self.kaya_stil_ad, self.kaya_stil_kod = "doga_granit", 0.0
        else:
            self.kaya_stil_ad = "krater_bazalt" if atm_k < 0.15 else "ruzgar_kumtasi"
            self.kaya_stil_kod = 1.0 if atm_k < 0.15 else 3.0

        self.ust_renk = (
            Vec3(0.88, 0.93, 0.98) if (self.kutup_modu or self.biyom == 4.0)
            else (self.col_c if self.ad == "Mars"
                  else (Vec3(0.24, 0.38, 0.16) if self.dunya else self.col_c))
        )
        cekimi = max(1.5, float(v.get("cekimi", 9.81)))
        yercekimi_basiklik = max(0.55, min(1.35, (9.81 / cekimi) ** 0.22))
        self.ova_orani = max(0.25, min(0.92, float(v.get("ova_orani", 72.0)) / 100.0))
        self.rolyef_k = max(0.20, min(2.50, float(v.get("rolyef", 1.0)))) * yercekimi_basiklik
        krater_carpan = float(v.get("krater_yogunluk", 1.0))
        self.krater_olasilik = min(0.85, (self.krater_n * krater_carpan) / 24.0) if self.krater_n > 0 else 0.0
        self._krater_cache = {}

    def _hucre_krater(self, hx, hz):
        """Sonsuz gezegende her 78m'lik hücre için deterministik tek çarpma krateri (O(1))."""
        key = (hx, hz)
        if key in self._krater_cache:
            return self._krater_cache[key]
        hval = ((hx * 374761393) ^ (hz * 668265263) ^ self._tohum) & 0xFFFFFFFF
        hval = ((hval ^ (hval >> 13)) * 1274126177) & 0xFFFFFFFF
        u0 = (hval & 0xFFFF) / 65535.0
        if u0 > self.krater_olasilik:
            res = None
        else:
            u1 = ((hval >> 16) & 0xFF) / 255.0
            u2 = ((hval >> 24) & 0xFF) / 255.0
            u3 = (((hval * 2654435761) >> 20) & 0xFF) / 255.0
            cx = (hx + 0.18 + 0.64 * u1) * 78.0
            cz = (hz + 0.18 + 0.64 * u2) * 78.0
            r = 10.0 + u3 * 20.0
            res = None if math.hypot(cx, cz) < r + 14.0 else (cx, cz, r)
        if len(self._krater_cache) > 4096:
            self._krater_cache.clear()
        self._krater_cache[key] = res
        return res

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Burçin Karakuş | KATMAN: Matematiksel Arazi Jeomorfolojisi]
    # KOD BLOĞU : _jeomorfoloji_yukseklik(x, z) ve platform_ucur(...)
    # NASIL ÇALIŞIR?:
    #   - Gerçek gezegenlerin hipsometrik eğrisini (geniş düz ovalar + dar dağ kuşakları)
    #     modeller: ~320m ölçekli makro tektonik harita üretir, eşik değerin altında
    #     kalan %70+ alanı ±1.1m hafif dalgalı geniş ova olarak tutar, yalnızca
    #     tektonik fay hatlarında Ridged Multifractal sıradağlar ve düz tavanlı
    #     platolar (mesa) yükseltir.
    #   - platform_ucur() ve yuzeye_in_dene(): Uçan keşif platformunu uzay gemisi
    #     gibi 3 eksende hareket ettirir; gaz devlerinde katı yüzey bulunmadığı için
    #     iniş denemesini fiziksel uyarıyla engeller.
    # -------------------------------------------------------------------------
    def _jeomorfoloji_yukseklik(self, x, z, su_havzasi=False):
        """Hipsometrik eğri + geniş düz ova maskesi + yüksek platolar + lokalize Ridged sıradağlar."""
        s = self.olcek
        # 1) Makro kıtasal / tektonik bölge haritası (~320m ölçekli geniş coğrafi kuşaklar)
        m_bolge = self.gur.fbm(x / (s * 5.4) + 13.7, z / (s * 5.4) + 29.1, 3)

        # 2) Geniş düz ova katmanı: yüzlerce metre boyunca yürünür/uçulur hafif dalgalı düzlük (±1.1m)
        ova_mikro = (self.gur.fbm(x / (s * 1.9), z / (s * 1.9), 3) - 0.5) * 2.1

        # 3) Yükseltilmiş düz tavanlı platolar (mesa / yayla)
        esik_dag = 0.42 + self.ova_orani * 0.25   # varsayılan %72 ovada ~0.60 -> yüzeyin %70+'sı düz ova!
        plato_m = _smoothstep(esik_dag - 0.11, esik_dag - 0.03, m_bolge) * (1.0 - _smoothstep(esik_dag + 0.04, esik_dag + 0.12, m_bolge))
        plato_h = plato_m * (4.2 * self.rolyef_k)

        # 4) Yalnızca tektonik kuşaklar boyunca yükselen keskin Ridged Multifractal sıradağlar
        dag_m = _smoothstep(esik_dag - 0.02, min(0.93, esik_dag + 0.17), m_bolge)
        if dag_m > 0.001:
            r1 = 1.0 - abs(self.gur.al(x / (s * 1.35) + 5.2, z / (s * 1.35) + 8.4) * 2.0 - 1.0)
            r2 = 1.0 - abs(self.gur.al(x / (s * 0.62) + 19.1, z / (s * 0.62) + 3.7) * 2.0 - 1.0)
            ridged = (r1 * r1 * 0.68 + r2 * r2 * 0.32)
            dag_h = ridged * self.gen * 1.45 * self.rolyef_k * (dag_m * dag_m)
        else:
            dag_h = 0.0

        h = ova_mikro + plato_h + dag_h

        # Su içeren dünyalarda alçak makro havzaları yumuşak göl/iç deniz çanağına indir
        if su_havzasi:
            havza_m = 1.0 - _smoothstep(0.30, 0.43, m_bolge)
            h = (h + 2.1) * (1.0 - havza_m) + (-2.2 + ova_mikro * 0.3) * havza_m
            # Başlangıç çevresini (d0 < 26m) her zaman kuru düz kıyı ovasında tut
            d0 = math.hypot(x, z)
            if d0 < 28.0:
                kuru_m = 1.0 - _smoothstep(10.0, 28.0, d0)
                h = h * (1.0 - kuru_m) + max(1.8, h) * kuru_m
        else:
            d0 = math.hypot(x, z)
            if d0 < 20.0:
                h *= _smoothstep(3.0, 20.0, d0) * 0.80 + 0.20
        return h

    # ---------- arazi yüksekliği ----------
    def yukseklik(self, x, z):
        if self.okyanus_modu:
            return 2.0
        if self.platform_modu:
            return 0.0
        if self.sehir_var:
            # Kıyı şehri: geniş düz kıyı ovası + uzakta kuzey sıradağları
            dogal_kara = 2.4 + self._jeomorfoloji_yukseklik(x, z, su_havzasi=False) * 0.85
            kuzey_dag = _smoothstep(95.0, 220.0, z) * 14.0 * self.gur.fbm(x / 85.0, z / 85.0, 3)
            deniz_m = 1.0 - _smoothstep(-54.0, -24.0, z)
            dogal = (dogal_kara + kuzey_dag) * (1.0 - deniz_m) + (-3.4) * deniz_m
            sx = 1.0 - _smoothstep(38.0, 58.0, abs(x))
            sz = _smoothstep(-32.0, -21.0, z) * (1.0 - _smoothstep(32.0, 54.0, z))
            sehir_m = sx * sz
            return dogal * (1.0 - sehir_m) + SEHIR_Y * sehir_m

        if (self.dunya and not self.kutup_modu) or self.ozel_su_var:
            return self._jeomorfoloji_yukseklik(x, z, su_havzasi=True)

        h = self._jeomorfoloji_yukseklik(x, z, su_havzasi=False)
        if self.krater_olasilik > 0.0:
            hx0 = int(math.floor(x / 78.0))
            hz0 = int(math.floor(z / 78.0))
            for ox in (-1, 0, 1):
                for oz in (-1, 0, 1):
                    kr = self._hucre_krater(hx0 + ox, hz0 + oz)
                    if kr is None:
                        continue
                    cx, cz, r = kr
                    dx, dz = x - cx, z - cz
                    if abs(dx) < r * 1.35 and abs(dz) < r * 1.35:
                        d = math.hypot(dx, dz)
                        if d < r * 1.35:
                            q = d / r
                            # Gerçekçi düz tabanlı (flat-floored) krater profili
                            if q < 1.0:
                                cukur = min(1.0, (1.0 - q * q) * 1.25)
                                h -= cukur * r * 0.16
                            else:
                                h += r * 0.045 * (1.0 - (q - 1.0) / 0.35)
        return h

    # Açıklama: Oyuncunun iniş noktası
    def baslangic_konumu(self):
        if self.okyanus_modu:
            return Vec3(0.0, 2.0, -8.0)
        if self.platform_modu:
            return Vec3(0.0, 0.0, -8.0)
        if self.sehir_var:
            return Vec3(0.0, SEHIR_Y + 0.18, -11.0)
        return Vec3(0.0, self.yukseklik(0.0, 0.0), 0.0)

    # Açıklama: Harita sınırı ve çarpışma kontrolü
    def sinirla_ve_carpis(self, eski_pos, yeni_pos, yari_cap=0.55):
        if self.platform_modu and self.platform_kok is not None:
            px, pz = self.platform_kok.x, self.platform_kok.z
            lim = self.platform_yari
            yeni_pos.x = max(px - lim, min(px + lim, yeni_pos.x))
            yeni_pos.z = max(pz - lim, min(pz + lim, yeni_pos.z))
            return yeni_pos

        lim = GEZEGEN_SINIR
        yeni_pos.x = max(-lim, min(lim, yeni_pos.x))
        yeni_pos.z = max(-lim, min(lim, yeni_pos.z))

        for x0, x1, z0, z1 in self.engeller:
            if (x0 - yari_cap) < yeni_pos.x < (x1 + yari_cap) and (z0 - yari_cap) < yeni_pos.z < (z1 + yari_cap):
                if not ((x0 - yari_cap) < eski_pos.x < (x1 + yari_cap)):
                    yeni_pos.x = eski_pos.x
                if not ((z0 - yari_cap) < eski_pos.z < (z1 + yari_cap)):
                    yeni_pos.z = eski_pos.z
        iskelede = self.sehir_var and (-4.2 < yeni_pos.x < 4.2 and -42.0 < yeni_pos.z < -20.0)
        if self.dunya and not self.kutup_modu and not iskelede and self.yukseklik(yeni_pos.x, yeni_pos.z) < SU_SEVIYE - 0.35:
            yeni_pos.x, yeni_pos.z = eski_pos.x, eski_pos.z
        return yeni_pos

    def yurume_yuksekligi(self, x, z):
        """Karakterin ayak yüksekliği (platform güvertesi, iskele veya arazi)."""
        if self.platform_kok is not None:
            px, py, pz = self.platform_kok.x, self.platform_kok.y, self.platform_kok.z
            lim = self.platform_yari + 0.6
            if self.platform_modu or (abs(x - px) <= lim and abs(z - pz) <= lim):
                return py + 0.14
        if self.sehir_var:
            if -4.5 < x < 4.5 and -42.5 < z < -20.0:
                return SEHIR_Y + 0.16
            if -36.5 < x < 36.5 and -24.5 < z < 34.0:
                return SEHIR_Y + 0.16
        return self.yukseklik(x, z)

    def konsol_konumu(self):
        """Kontrol konsolunun yerel (yuzey_kok) koordinatındaki konumu."""
        if self.platform_kok is None:
            return Vec3(9999, 0, 9999)
        return self.platform_kok.position + self.konsol_yerel

    # Açıklama: Oyuncunun platform konsoluna uzaklığı
    def konsol_mesafe(self, pos):
        if self.platform_kok is None:
            return 9999.0
        kp = self.konsol_konumu()
        return math.hypot(pos.x - kp.x, pos.z - kp.z) + abs(pos.y - kp.y) * 0.4

    def platform_ucur(self, dx, dy, dz):
        """Platformu uzay gemisi gibi tüm gezegen boyunca kesintisiz hareket ettirir."""
        if self.platform_kok is None:
            return False, None
        nx = max(-GEZEGEN_SINIR, min(GEZEGEN_SINIR, self.platform_kok.x + dx))
        nz = max(-GEZEGEN_SINIR, min(GEZEGEN_SINIR, self.platform_kok.z + dz))
        if self.gaz_yuzeysiz:
            min_y = -6.0
        elif self.okyanus_modu:
            min_y = 2.0
        else:
            min_y = self.yukseklik(nx, nz) + 0.25
            if self.sehir_var and -38 < nx < 38 and -24 < nz < 36:
                min_y = max(min_y, SEHIR_Y + 0.25)
        ny = max(min_y, min(280.0, self.platform_kok.y + dy))
        bildirim = None
        if self.gaz_yuzeysiz and dy < -0.01 and ny <= min_y + 0.05:
            bildirim = f"{self.ad} bir gaz devidir; inilebilecek katı yüzey yoktur! Atmosferde uçuluyor."
        self.platform_kok.position = Vec3(nx, ny, nz)
        return True, bildirim

    def yuzeye_in_dene(self):
        """Platformu en yakın yüzeye indirmeye çalışır; gaz devlerinde net uyarı döndürür."""
        if self.gaz_yuzeysiz:
            return False, f"{self.ad} bir gaz devidir; inilebilecek katı bir yüzey bulunmamaktadır!"
        if self.okyanus_modu:
            self.platform_kok.y = 2.0
            return True, "Platform deniz seviyesine (2 m) indirildi."
        px, pz = self.platform_kok.x, self.platform_kok.z
        kose_y = [self.yukseklik(px + dx, pz + dz) for dx in (-4.4, 0.0, 4.4) for dz in (-4.4, 0.0, 4.4)]
        hedef_y = max(kose_y) + 0.45
        if self.sehir_var and -38 < px < 38 and -24 < pz < 36:
            hedef_y = max(hedef_y, SEHIR_Y + 0.32)
        self.platform_kok.y = hedef_y
        return True, "Platform yüzeye indirildi. Platformdan inip yürüyerek gezebilirsiniz."

    # ---------- kamerayı takip eden sonsuz atmosfer / gökyüzü kubbesi ----------
    def _gokyuzu_kur(self):
        # 1. ve 3. şahıs oyunlardaki SkyDome: background bin + depthTest/Write kapalı + her kare kamera takibi
        gok = Entity(parent=self.kok, model="sphere", scale=1000, double_sided=True, shader=_shader("gok"))
        gok.setShaderInput("zenit_col", self.zenit)
        gok.setShaderInput("ufuk_col", self.ufuk)
        gok.setShaderInput("sun_dir", self.sun_dir)
        gok.setShaderInput("sun_col", self.sun_col)
        gok.setShaderInput("sun_size", float(self.sun_size))
        gok.setShaderInput("yildiz_k", float(self.yildiz_k))
        gok.setShaderInput("bulut_k", float(self.bulut_k))
        gok.setShaderInput("aurora_k", float(self.aurora_k))
        gok.setShaderInput("bulut_col", self.bulut_col)
        gok.setShaderInput("zaman", 0.0)
        gok.setShaderInput("irtifa", 0.0)
        gok.setBin("background", 0)
        gok.setDepthWrite(False)
        gok.setDepthTest(False)
        self.gok_kubbe = gok
        self.zamanli_shaderlar.append(gok)
        self.parcalar.append(gok)

        if self.ad == "Satürn" or (self.gaz and self.v.get("halka")):
            pts, uvs, tris = [], [], []
            n_seg = 96
            ic, dis = 260.0, 460.0
            for i in range(n_seg):
                a = 2.0 * math.pi * i / n_seg
                ca, sa = math.cos(a), math.sin(a)
                pts.extend((Vec3(ca * ic, 0, sa * ic), Vec3(ca * dis, 0, sa * dis)))
                uvs.extend(((0.0, 0.5), (1.0, 0.5)))
            for i in range(n_seg):
                a, b = i * 2, (i * 2 + 2) % (n_seg * 2)
                tris.extend(((a, a + 1, b + 1), (a, b + 1, b)))
            h_img = dokular.halka_seridi(self.v.get("halka") or "#e0c896")
            halka = Entity(
                parent=self.kok,
                model=Mesh(vertices=pts, triangles=tris, uvs=uvs),
                texture=Texture(h_img),
                position=(0, 55, 95),
                rotation=(26, 18, -22),
                color=Color(1, 0.96, 0.88, 0.72),
                double_sided=True,
                unlit=True,
            )
            halka.setBin("background", 1)
            halka.setDepthWrite(False)
            halka.setDepthTest(False)
            self.halka_ent = halka
            self.parcalar.append(halka)

    # Açıklama: Nesneye ortak ışık bilgisini aktarır
    def _ortak_isik_ver(self, e, gece_ekle=True):
        e.setShaderInput("sun_dir", self.sun_dir)
        e.setShaderInput("sun_col", self.sun_col)
        e.setShaderInput("amb_col", self.amb_col)
        e.setShaderInput("fog_col", self.ufuk)
        e.setShaderInput("fog_near", float(self.fog_near))
        e.setShaderInput("fog_far", float(self.fog_far))
        if gece_ekle:
            e.setShaderInput("gece_k", float(self.gece_k))

    # -------------------------------------------------------------------------
    # [GELİŞTİRİCİ: Burçin Karakuş | KATMAN: 1./3. Şahıs Açık Dünya Render Mekanizması]
    # KOD BLOĞU : _chunk_olustur(...) ve _chunk_akisi_guncelle(...)
    # NASIL ÇALIŞIR?:
    #   - Oyuncunun bulunduğu (pcx, pcz) merkezli 7x7 = 49 parçalık (672m x 672m)
    #     aktif pencereyi yönetir; menzil dışına çıkan uzak parçaları destroy() ile
    #     ekran kartı belleğinden siler (VRAM sabit kalır).
    #   - Yakın halkada LOD 0 (29x29 ızgara), orta halkada LOD 1 (15x15), uzak halkada
    #     LOD 2 (9x9) üretir; farklı LOD'lu komşular arasında çatlak görünmemesi için
    #     her parçanın 4 kenarına -14 metre aşağı inen etek (skirt) üçgenleri örer.
    #   - Ani kare düşüşünü (frame spike) önlemek için kare başına en fazla butce=2
    #     yeni parça inşa eder.
    # -------------------------------------------------------------------------
    # ---------- 1./3. Şahıs Açık Dünya LOD Chunk Streaming + Frustum Culling ----------
    def _arazi_kur(self):
        # İlk açılışta oyuncu etrafındaki (0, 0) 7x7 chunk penceresini LOD 0/1/2 ile kur
        self._chunk_akisi_guncelle(0.0, 0.0, butce=999)

    # Açıklama: Uzaklığa göre zemin ayrıntı düzeyini seçer
    def _chunk_lod_hesapla(self, cx, cz, pcx, pcz):
        d = max(abs(cx - pcx), abs(cz - pcz))
        if d <= 1:
            return 0
        if d == 2:
            return 1
        return 2

    def _chunk_olustur(self, cx, cz, lod):
        """Verilen (cx, cz) parçası için seçili LOD çözünürlüğünde + etekli (skirt) GPU mesh üretir."""
        n = LOD_COZ[lod]
        x0 = cx * CHUNK_BOYUT
        z0 = cz * CHUNK_BOYUT
        adim = CHUNK_BOYUT / (n - 1)
        yuk = [[self.yukseklik(x0 + i * adim, z0 + j * adim) for j in range(n)] for i in range(n)]

        verts, norms, cols, tris = [], [], [], []
        c_beyaz = Color(0.86, 0.86, 0.86, 1.0)
        for i in range(n):
            lx = i * adim
            for j in range(n):
                lz = j * adim
                h = yuk[i][j]
                # Sınır kenarlarında gerçek komşu yüksekliğini kullanarak chunk geçişinde 0 normal kırığı!
                if i == 0:
                    h_l = self.yukseklik(x0 - adim, z0 + lz)
                else:
                    h_l = yuk[i - 1][j]
                if i == n - 1:
                    h_r = self.yukseklik(x0 + CHUNK_BOYUT + adim, z0 + lz)
                else:
                    h_r = yuk[i + 1][j]
                if j == 0:
                    h_d = self.yukseklik(x0 + lx, z0 - adim)
                else:
                    h_d = yuk[i][j - 1]
                if j == n - 1:
                    h_u = self.yukseklik(x0 + lx, z0 + CHUNK_BOYUT + adim)
                else:
                    h_u = yuk[i][j + 1]
                nv = Vec3(-(h_r - h_l) / (2.0 * adim), 1.0, -(h_u - h_d) / (2.0 * adim)).normalized()
                verts.append(Vec3(lx, h, lz))
                norms.append(nv)
                cols.append(c_beyaz)

        for i in range(n - 1):
            row = i * n
            nrow = row + n
            for j in range(n - 1):
                a = row + j
                b = nrow + j
                tris.append((a, a + 1, b))
                tris.append((a + 1, b + 1, b))

        # Farklı LOD'lu komşu chunk'lar arasında çatlak/delik oluşmasını engelleyen -14m etek (skirt)
        skirt_derin = 14.0
        kenarlar = [
            [(0, j) for j in range(n)],
            [(n - 1, j) for j in range(n)],
            [(i, 0) for i in range(n)],
            [(i, n - 1) for i in range(n)],
        ]
        for kenar in kenarlar:
            bas = len(verts)
            for idx_k, (ki, kj) in enumerate(kenar):
                ust_i = ki * n + kj
                v_ust = verts[ust_i]
                verts.append(Vec3(v_ust.x, v_ust.y - skirt_derin, v_ust.z))
                norms.append(norms[ust_i])
                cols.append(c_beyaz)
                if idx_k > 0:
                    u0 = kenar[idx_k - 1][0] * n + kenar[idx_k - 1][1]
                    u1 = ust_i
                    s0 = bas + idx_k - 1
                    s1 = bas + idx_k
                    tris.append((u0, u1, s0))
                    tris.append((u1, s1, s0))

        arazi = Entity(
            parent=self.kok,
            position=(x0, 0.0, z0),
            model=Mesh(vertices=verts, normals=norms, colors=cols, triangles=tris),
            shader=_shader("arazi"),
            double_sided=True,
        )
        self._ortak_isik_ver(arazi, gece_ekle=False)
        arazi.setShaderInput("chunk_xz", Vec2(float(x0), float(z0)))
        arazi.setShaderInput("biyom", float(self.biyom))
        arazi.setShaderInput("tumu_modu", 1.0 if self.tumu_modu else 0.0)
        arazi.setShaderInput("ozel_renk_k", 0.0 if self.dunya else 1.0)
        arazi.setShaderInput("zaman", time.time() % 5000.0)
        arazi.setShaderInput("col_a", self.col_a)
        arazi.setShaderInput("col_b", self.col_b)
        arazi.setShaderInput("col_c", self.col_c)
        return arazi

    def _chunk_kayalari_olustur(self, cx, cz):
        """Her (cx, cz) parçasına özgü deterministik doğal kayaları (veya Dünya ağaç/buzullarını) üretir."""
        seed = ((cx * 73856093) ^ (cz * 19349663) ^ self._tohum) & 0xFFFFFFFF
        cr = random.Random(seed)
        x0, z0 = cx * CHUNK_BOYUT, cz * CHUNK_BOYUT
        kaya_t = MeshToplayici()
        c1 = (self.col_a.x * 0.95, self.col_a.y * 0.95, self.col_a.z * 0.95)
        c2 = (self.col_b.x * 0.88, self.col_b.y * 0.88, self.col_b.z * 0.88)
        sayi = 4 if self.dunya else 6
        eklendi = False
        for _ in range(sayi):
            rx = x0 + cr.uniform(4.0, CHUNK_BOYUT - 4.0)
            rz = z0 + cr.uniform(4.0, CHUNK_BOYUT - 4.0)
            if self.sehir_var and -48 < rx < 48 and -46 < rz < 42:
                continue
            if math.hypot(rx, rz) < 14.0 or math.hypot(rx - 8.0, rz - 2.0) < 9.0:
                continue
            ry_zemin = self.yukseklik(rx, rz)
            if self.dunya and not self.kutup_modu and ry_zemin < SU_SEVIYE + 0.35:
                continue
            sx = cr.uniform(1.1, 3.6)
            sy = cr.uniform(0.65, 2.0)
            sz = cr.uniform(1.1, 3.6)
            # Tümü modunda kuzey/güney uzak kutup kuşağında buzul kristalleri üret
            kutup_bolge = self.kutup_modu or (self.tumu_modu and self.biyom < 3.8 and abs(rz) > 310.0)
            stil = "buzul_kristal" if kutup_bolge else self.kaya_stil_ad
            renk = (0.78, 0.90, 0.98) if kutup_bolge else cr.choice((c1, c2))
            kaya_t.kaya(rx - x0, ry_zemin + sy * 0.22, rz - z0, sx, sy, sz, renk, cr, detay=1, stil=stil)
            eklendi = True
        if not eklendi:
            return None
        m = kaya_t.olustur()
        if m is None:
            return None
        ent = Entity(parent=self.kok, position=(x0, 0.0, z0), model=m, shader=_shader("kaya"))
        kutup_chunk = self.kutup_modu or (self.tumu_modu and self.biyom < 3.8 and abs(z0 + CHUNK_BOYUT * 0.5) > 310.0)
        self._kaya_isik_ver(ent, stil_kod=(4.0 if kutup_chunk else None))
        return ent

    def _chunk_akisi_guncelle(self, ox, oz, butce=2):
        """Oyuncu/kamera hareket ettikçe önündeki chunk'ları akıtır, uzakları bellekten siler."""
        if self.gaz or self.okyanus_modu:
            return
        pcx = int(math.floor(ox / CHUNK_BOYUT))
        pcz = int(math.floor(oz / CHUNK_BOYUT))

        # 1) Uzak arazi chunk'larını temizle (hafıza ve GPU yükünü sabit tut)
        sil_arazi = [k for k in self.arazi_chunklar if max(abs(k[0] - pcx), abs(k[1] - pcz)) > CHUNK_YARICAP + 1]
        for k in sil_arazi:
            item = self.arazi_chunklar.pop(k)
            if item["ent"]:
                destroy(item["ent"])

        # 2) Uzak kaya chunk'larını temizle (Distance Culling: yalnızca d <= 2 yakın halka)
        sil_kaya = [k for k in self.kaya_chunklar if max(abs(k[0] - pcx), abs(k[1] - pcz)) > 2]
        for k in sil_kaya:
            ent = self.kaya_chunklar.pop(k)
            if ent:
                destroy(ent)

        # 3) Eksik veya LOD seviyesi değişmiş chunk'ları yakından uzağa önceliklendirerek üret
        adaylar = []
        for dx in range(-CHUNK_YARICAP, CHUNK_YARICAP + 1):
            for dz in range(-CHUNK_YARICAP, CHUNK_YARICAP + 1):
                cx, cz = pcx + dx, pcz + dz
                hedef_lod = self._chunk_lod_hesapla(cx, cz, pcx, pcz)
                mevcut = self.arazi_chunklar.get((cx, cz))
                if mevcut is None or mevcut["lod"] != hedef_lod:
                    adaylar.append((dx * dx + dz * dz, cx, cz, hedef_lod))

        if adaylar:
            adaylar.sort(key=lambda t: t[0])
            yapilan = 0
            for _, cx, cz, hedef_lod in adaylar:
                if yapilan >= butce:
                    break
                eski = self.arazi_chunklar.get((cx, cz))
                yeni_ent = self._chunk_olustur(cx, cz, hedef_lod)
                if eski and eski["ent"]:
                    destroy(eski["ent"])
                self.arazi_chunklar[(cx, cz)] = {"ent": yeni_ent, "lod": hedef_lod}
                yapilan += 1

        # 4) Yakın halka (d <= 2) kaya chunk'larını da kademeli akıt
        kaya_yapilan = 0
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                if kaya_yapilan >= max(1, butce):
                    break
                key = (pcx + dx, pcz + dz)
                if key not in self.kaya_chunklar:
                    self.kaya_chunklar[key] = self._chunk_kayalari_olustur(key[0], key[1])
                    kaya_yapilan += 1

        self.son_chunk = (pcx, pcz)

    # Açıklama: Su yüzeyini oluşturur
    def _su_kur(self, z_min=-440.0, z_max=440.0):
        # Kamerayı takip eden sonsuz okyanus/su düzlemi (takip_xz ile dalga deseni sabit dünya uzayında!)
        yarim = 440.0
        su_m = Mesh(
            vertices=[Vec3(-yarim, SU_SEVIYE, -yarim), Vec3(-yarim, SU_SEVIYE, yarim),
                      Vec3(yarim, SU_SEVIYE, yarim), Vec3(yarim, SU_SEVIYE, -yarim)],
            triangles=[(0, 1, 2), (0, 2, 3)],
        )
        su = Entity(parent=self.kok, model=su_m, shader=_shader("su"), double_sided=True)
        su.setShaderInput("sun_dir", self.sun_dir)
        su.setShaderInput("sun_col", self.sun_col)
        su.setShaderInput("ufuk_col", self.ufuk)
        su.setShaderInput("fog_col", self.ufuk)
        su.setShaderInput("fog_near", float(self.fog_near))
        su.setShaderInput("fog_far", float(self.fog_far))
        su.setShaderInput("zaman", 0.0)
        su.setShaderInput("takip_xz", Vec2(0.0, 0.0))
        self.su_ent = su
        self.zamanli_shaderlar.append(su)
        self.parcalar.append(su)

    # ---------- Dünya: yüksek detaylı modern kıyı yerleşkesi ----------
    def _dunya_sehir_ve_deniz_kur(self):
        self._su_kur(-240.0, -14.0)

        yol_t = MeshToplayici()
        py = SEHIR_Y
        asfalt = (0.14, 0.15, 0.18)
        kaldirim = (0.60, 0.61, 0.64)
        serit = (0.88, 0.88, 0.84)
        park_cim = (0.18, 0.37, 0.16)
        iskele_ahsap = (0.48, 0.36, 0.24)

        # Ana şehir taban kaldırımı ve sahil bandı
        yol_t.kutu(0, py + 0.04, 6, 74, 0.16, 56, kaldirim)
        yol_t.kutu(0, py + 0.07, -21.5, 76, 0.22, 6.0, (0.66, 0.64, 0.60))

        # Denize uzanan modern sahil iskelesi (pier) + kazıklar
        yol_t.kutu(0, py + 0.08, -33.0, 8.0, 0.18, 19.0, iskele_ahsap)
        for pz in (-27.0, -33.0, -39.0):
            for px in (-3.6, 3.6):
                yol_t.kutu(px, py * 0.5 - 0.8, pz, 0.38, py + 2.2, 0.38, (0.30, 0.26, 0.22))

        # Doğu-Batı caddeler + şerit + yaya geçitleri
        for zc in (-14.0, 4.0, 22.0):
            yol_t.kutu(0, py + 0.13, zc, 74, 0.06, 5.6, asfalt)
            for xs in range(-32, 33, 6):
                yol_t.kutu(xs, py + 0.165, zc, 2.4, 0.02, 0.16, serit)
            for xc in (-24.0, 0.0, 24.0):
                for s_off in (-1.8, -0.9, 0.0, 0.9, 1.8):
                    yol_t.kutu(xc + s_off, py + 0.166, zc - 3.2, 0.42, 0.02, 1.3, serit)

        # Kuzey-Güney caddeler
        for xc in (-24.0, 0.0, 24.0):
            yol_t.kutu(xc, py + 0.13, 6.0, 5.6, 0.06, 54, asfalt)
            for zs in range(-18, 30, 6):
                yol_t.kutu(xc, py + 0.165, zs, 0.16, 0.02, 2.4, serit)

        # Merkezi peyzaj parkı + süs havuzu
        yol_t.kutu(0, py + 0.15, -5.0, 17.5, 0.10, 10.5, park_cim)
        yol_t.kutu(0, py + 0.21, -5.0, 5.4, 0.14, 5.4, (0.72, 0.73, 0.76))
        yol_t.kutu(0, py + 0.25, -5.0, 4.2, 0.10, 4.2, (0.14, 0.46, 0.64))

        yol_ent = Entity(parent=self.kok, model=yol_t.olustur(), shader=_shader("nesne"))
        self._ortak_isik_ver(yol_ent)
        self.parcalar.append(yol_ent)

        # Modern mimari binalar (podyum + ana gövde + geri çekilmeli teras katı + çatı güneş panelleri)
        bina_t = MeshToplayici()
        panel_t = MeshToplayici()
        palet_bina = [
            (0.78, 0.80, 0.83),
            (0.68, 0.72, 0.78),
            (0.82, 0.78, 0.73),
            (0.60, 0.66, 0.74),
            (0.74, 0.75, 0.78),
        ]
        # (bx, bz, bw, bd, bh, tip)
        binalar = [
            (-15.5, -5.0, 8.6, 8.2, 10.2, "teras"),
            (-31.0, -5.0, 8.4, 8.2, 11.4, "blok"),
            (15.5,  -5.0, 8.6, 8.2, 10.6, "teras"),
            (31.0,  -5.0, 8.4, 8.2, 12.0, "blok"),
            (-15.5, 13.0, 9.2, 9.4, 19.2, "kule"),
            (-31.0, 13.0, 8.6, 9.0, 15.6, "teras"),
            (15.5,  13.0, 9.2, 9.4, 21.0, "kule"),
            (31.0,  13.0, 8.6, 9.0, 16.4, "teras"),
            (-15.5, 30.0, 9.0, 8.6, 25.5, "kule"),
            (-31.0, 30.0, 8.4, 8.2, 19.5, "blok"),
            (15.5,  30.0, 9.0, 8.6, 28.0, "kule"),
            (31.0,  30.0, 8.4, 8.2, 21.5, "blok"),
        ]
        for idx, (bx, bz, bw, bd, bh, tip) in enumerate(binalar):
            renk = palet_bina[idx % len(palet_bina)]
            koyu = (renk[0] * 0.80, renk[1] * 0.80, renk[2] * 0.84)
            if tip == "kule":
                # Geniş podyum + ana gövde + üst teras çekmesi
                bina_t.kutu(bx, py + 1.8, bz, bw * 1.04, 3.6, bd * 1.04, koyu)
                bina_t.kutu(bx, py + 3.6 + (bh - 6.6) * 0.5, bz, bw * 0.90, bh - 6.6, bd * 0.90, renk)
                bina_t.kutu(bx, py + bh - 1.5, bz, bw * 0.64, 3.0, bd * 0.64, koyu)
            elif tip == "teras":
                bina_t.kutu(bx, py + bh * 0.34, bz, bw, bh * 0.68, bd, renk)
                bina_t.kutu(bx, py + bh * 0.84, bz + 0.6, bw * 0.74, bh * 0.32, bd * 0.72, koyu)
            else:
                bina_t.kutu(bx, py + bh * 0.5, bz, bw, bh, bd, renk)
                bina_t.kutu(bx, py + bh + 0.5, bz, bw * 0.52, 1.0, bd * 0.52, koyu)

            # Çatı güneş panelleri (mavi fotovoltaik diziler)
            for px_o in (-bw * 0.16, bw * 0.16):
                panel_t.kutu(bx + px_o, py + bh + 0.25, bz, bw * 0.24, 0.14, bd * 0.38, (0.10, 0.22, 0.44))
            self.engeller.append((bx - bw * 0.52, bx + bw * 0.52, bz - bd * 0.52, bz + bd * 0.52))

        bina_ent = Entity(parent=self.kok, model=bina_t.olustur(), shader=_shader("bina"))
        self._ortak_isik_ver(bina_ent)
        self.parcalar.append(bina_ent)

        # Sokak lambaları, sahil & iskele korkulukları, doğal ağaçlar, çatı güneş panelleri
        direk_r = (0.26, 0.28, 0.32)
        lamba_r = (0.99, 0.93, 0.76)  # FS_NESNE'de gece/gün batımında kendinden parlar
        for lx in (-32, -20, -10, 10, 20, 32):
            panel_t.kutu(lx, py + 2.2, -18.2, 0.15, 4.4, 0.15, direk_r)
            panel_t.kutu(lx, py + 4.45, -17.9, 0.55, 0.16, 0.65, lamba_r)
            panel_t.kutu(lx, py + 2.2, 8.0, 0.15, 4.4, 0.15, direk_r)
            panel_t.kutu(lx, py + 4.45, 8.3, 0.55, 0.16, 0.65, lamba_r)
        # Sahil ve iskele korkulukları
        for lx in range(-34, 35, 6):
            if abs(lx) > 4:
                panel_t.kutu(lx, py + 0.55, -24.3, 0.12, 1.1, 0.12, direk_r)
        panel_t.kutu(-19.5, py + 1.02, -24.3, 30.5, 0.08, 0.08, (0.48, 0.52, 0.56))
        panel_t.kutu(19.5, py + 1.02, -24.3, 30.5, 0.08, 0.08, (0.48, 0.52, 0.56))
        for lz in (-26.0, -32.0, -38.0, -42.0):
            for lx in (-3.85, 3.85):
                panel_t.kutu(lx, py + 0.58, lz, 0.12, 1.15, 0.12, direk_r)
        panel_t.kutu(-3.85, py + 1.05, -33.0, 0.08, 0.08, 19.0, (0.48, 0.52, 0.56))
        panel_t.kutu(3.85, py + 1.05, -33.0, 0.08, 0.08, 19.0, (0.48, 0.52, 0.56))

        agac_yerleri = [
            (-6.5, -8.2), (6.5, -8.2), (-6.5, -1.8), (6.5, -1.8),
            (-20.2, -10.8), (20.2, -10.8), (-20.2, 8.2), (20.2, 8.2),
            (-45.0, 10.0), (-50.0, 22.0), (46.0, 12.0), (50.0, 24.0),
            (-14.0, 46.0), (12.0, 48.0), (28.0, 45.0), (-28.0, 47.0),
        ]
        for ax, az in agac_yerleri:
            panel_t.cam_agaci(ax, self.yukseklik(ax, az), az, olcek=self.R.uniform(0.88, 1.15))

        detay_ent = Entity(parent=self.kok, model=panel_t.olustur(), shader=_shader("nesne"))
        self._ortak_isik_ver(detay_ent)
        self.parcalar.append(detay_ent)

    # ---------- Dünya: Dağlık Doğa & Yayla (şehir yok) ----------
    def _dunya_doga_kur(self):
        self._su_kur(-240.0, 240.0)  # vadilerdeki doğal göl seviyesi
        t = MeshToplayici()
        for _ in range(75):
            ax = self.R.uniform(-95, 95)
            az = self.R.uniform(-95, 95)
            if math.hypot(ax, az) < 8.0:
                continue
            ay = self.yukseklik(ax, az)
            if 0.6 < ay < 14.5:
                t.cam_agaci(ax, ay, az, olcek=self.R.uniform(0.85, 1.35))
        m = t.olustur()
        if m:
            e = Entity(parent=self.kok, model=m, shader=_shader("nesne"))
            self._ortak_isik_ver(e)
            self.parcalar.append(e)

    # Açıklama: Kayalara ışık bilgisini aktarır
    def _kaya_isik_ver(self, e, stil_kod=None):
        e.setShaderInput("sun_dir", self.sun_dir)
        e.setShaderInput("sun_col", self.sun_col)
        e.setShaderInput("amb_col", self.amb_col)
        e.setShaderInput("fog_col", self.ufuk)
        e.setShaderInput("ust_renk", self.ust_renk)
        e.setShaderInput("fog_near", float(self.fog_near))
        e.setShaderInput("fog_far", float(self.fog_far))
        e.setShaderInput("kaya_stil", float(self.kaya_stil_kod if stil_kod is None else stil_kod))

    # ---------- Kutup Buzulu (şehir yok, organik buzdağları ve kristal sırtlar) ----------
    def _kutup_buzullari_kur(self, sadece_kuzey=False):
        t = MeshToplayici()
        for _ in range(36 if sadece_kuzey else 48):
            bx = self.R.uniform(-190, 190)
            bz = self.R.uniform(125, 250) if sadece_kuzey else self.R.uniform(-160, 160)
            if not sadece_kuzey and math.hypot(bx, bz) < 14.0:
                continue
            by = self.yukseklik(bx, bz)
            rx = self.R.uniform(2.5, 7.5)
            ry = self.R.uniform(2.8, 9.5)
            rz = self.R.uniform(2.5, 7.5)
            renk = self.R.choice(((0.76, 0.89, 0.98), (0.64, 0.82, 0.95), (0.86, 0.94, 0.99)))
            t.kaya(bx, by + ry * 0.22, bz, rx, ry, rz, renk, self.R, stil="buzul_kristal")
        m = t.olustur()
        if m:
            e = Entity(parent=self.kok, model=m, shader=_shader("kaya"))
            self._kaya_isik_ver(e, stil_kod=4.0)
            self.parcalar.append(e)

    # ---------- Dünya Açık Okyanus: Deniz Araştırma Platformu ----------
    def _okyanus_platformu_kur(self):
        self._su_kur(-320.0, 320.0)
        self._ortak_platform_kur(deniz=True)

    # ---------- Gaz / Buz devleri: 3 katmanlı paralaks bulut denizi + şimşekler + uçan platform ----------
    def _gaz_platformu_kur(self):
        hiz_baz = max(0.6, min(3.0, self.v.get("ruzgar", 100) / 140.0))
        # 3 farklı yükseklikte paralaks bulut katmanı (derinlik + şimşekler)
        katmanlar = [
            (-52.0, 1.0,  0.75, 0.9),
            (-28.0, 0.72, 1.15, 0.55),
            (-14.0, 0.45, 1.55, 0.25),
        ]
        for y_k, alfa, h_carpan, simsek in katmanlar:
            bulut_m = Mesh(
                vertices=[Vec3(-420, y_k, -420), Vec3(-420, y_k, 420), Vec3(420, y_k, 420), Vec3(420, y_k, -420)],
                triangles=[(0, 1, 2), (0, 2, 3)],
            )
            deniz = Entity(parent=self.kok, model=bulut_m, shader=_shader("bulut_deniz"), double_sided=True)
            deniz.setShaderInput("col_a", self.col_a)
            deniz.setShaderInput("col_b", self.col_b)
            deniz.setShaderInput("col_c", self.col_c)
            deniz.setShaderInput("fog_col", self.ufuk)
            deniz.setShaderInput("fog_near", float(self.fog_near))
            deniz.setShaderInput("fog_far", float(self.fog_far))
            deniz.setShaderInput("zaman", 0.0)
            deniz.setShaderInput("takip_xz", Vec2(0.0, 0.0))
            deniz.setShaderInput("hiz", float(hiz_baz * h_carpan))
            deniz.setShaderInput("katman_a", float(alfa))
            deniz.setShaderInput("simsek_k", float(simsek))
            self.bulut_katmanlari.append(deniz)
            self.zamanli_shaderlar.append(deniz)
            self.parcalar.append(deniz)
        self._ortak_platform_kur(deniz=False)

    def _konsol_geometri_ekle(self, pt, kx, ky, kz):
        """Platform üzerine ışıklı Kontrol Konsolu ekler (E ile uçuş kontrolü)."""
        # Konsol kaidesi ve eğimli kontrol masası
        pt.kutu(kx, ky + 0.55, kz, 1.8, 1.1, 0.9, (0.20, 0.24, 0.30))
        pt.kutu(kx, ky + 1.20, kz, 1.9, 0.22, 1.0, (0.28, 0.34, 0.42))
        # Parlayan hologram ekran (FS_NESNE'de lamba/ekran parıltısı)
        pt.kutu(kx, ky + 1.65, kz + 0.15, 1.5, 0.65, 0.10, (0.98, 0.92, 0.72))
        # İki yan kontrol kolu
        pt.kutu(kx - 0.65, ky + 1.38, kz - 0.18, 0.12, 0.30, 0.12, (0.24, 0.76, 0.96))
        pt.kutu(kx + 0.65, ky + 1.38, kz - 0.18, 0.12, 0.30, 0.12, (0.96, 0.62, 0.22))

    def _ortak_platform_kur(self, deniz=False):
        """Gaz devleri ve Açık Okyanus için geniş uçabilen keşif platformu + Kontrol Konsolu."""
        y_taban = 2.0 if deniz else 0.0
        self.platform_kok = Entity(parent=self.kok, position=(0, y_taban, 0))
        self.parcalar.append(self.platform_kok)
        self.platform_yari = 11.2
        self.konsol_yerel = Vec3(0.0, 0.0, 4.5)

        pt = MeshToplayici()
        pt.kutu(0, -0.45, 0, 24.0, 0.9, 24.0, (0.22, 0.26, 0.32))
        pt.kutu(0, 0.04, 0, 21.5, 0.10, 21.5, (0.32, 0.36, 0.42))
        # Alt itici motor halkaları (4 köşe anti-yerçekimi motoru)
        for cx in (-9.5, 9.5):
            for cz in (-9.5, 9.5):
                pt.kutu(cx, -1.15, cz, 2.8, 0.9, 2.8, (0.18, 0.22, 0.28))
                pt.kutu(cx, -1.65, cz, 2.0, 0.20, 2.0, (0.98, 0.92, 0.76))
        # İniş pisti işareti
        pt.kutu(0, 0.10, -2.0, 8.0, 0.04, 0.45, (0.95, 0.72, 0.20))
        pt.kutu(0, 0.10, -2.0, 0.45, 0.04, 8.0, (0.95, 0.72, 0.20))
        # Çevre korkulukları ve köşe fenerleri
        for k in (-11.6, 11.6):
            pt.kutu(0, 0.95, k, 23.6, 0.12, 0.12, (0.65, 0.70, 0.76))
            pt.kutu(k, 0.95, 0, 0.12, 0.12, 23.6, (0.65, 0.70, 0.76))
            for s in range(-10, 11, 4):
                pt.kutu(s, 0.5, k, 0.14, 1.0, 0.14, (0.45, 0.48, 0.54))
                pt.kutu(k, 0.5, s, 0.14, 1.0, 0.14, (0.45, 0.48, 0.54))
        for cx in (-11.2, 11.2):
            for cz in (-11.2, 11.2):
                pt.kutu(cx, 1.7, cz, 0.32, 3.4, 0.32, (0.35, 0.38, 0.44))
                pt.kutu(cx, 3.5, cz, 0.55, 0.32, 0.55, (0.98, 0.92, 0.74))
        self._konsol_geometri_ekle(pt, 0.0, 0.08, 4.5)

        plat = Entity(parent=self.platform_kok, model=pt.olustur(), shader=_shader("nesne"))
        self._ortak_isik_ver(plat)
        self.parcalar.append(plat)

        for i in range(6):
            a = i * math.pi / 3.0 + 0.4
            rx, rz = math.cos(a) * 8.2, math.sin(a) * 8.2
            kt = MeshToplayici()
            kt.kaya(0, 0.42, 0, 0.48, 0.55, 0.48, (0.62, 0.88, 1.0), self.R, detay=0)
            ent = Entity(parent=self.platform_kok, model=kt.olustur(), position=(rx, 0.1, rz), shader=_shader("kaya"))
            self._kaya_isik_ver(ent)
            self.parcalar.append(ent)
            self.numuneler.append({"tur": "Buz" if not deniz else "Kaya", "pos": Vec3(rx, y_taban, rz),
                                   "yerel_platform": Vec3(rx, 0.1, rz), "parcalar": [ent], "toplanmis": False})

    def _kayalik_ucan_platform_kur(self):
        """Kayalık gezegenlerde başlangıç yanında duran, 4 iniş ayaklı Uçan Keşif Platformu."""
        px, pz = (0.0, -21.0) if self.sehir_var else (8.0, 2.0)
        if self.sehir_var:
            py = SEHIR_Y + 0.32
        else:
            kose_y = [self.yukseklik(px + dx, pz + dz) for dx in (-4.6, 0.0, 4.6) for dz in (-4.6, 0.0, 4.6)]
            py = max(kose_y) + 0.55
        self.platform_kok = Entity(parent=self.kok, position=(px, py, pz))
        self.parcalar.append(self.platform_kok)
        self.platform_yari = 4.6
        self.konsol_yerel = Vec3(0.0, 0.0, 2.2)

        pt = MeshToplayici()
        pt.kutu(0, -0.18, 0, 9.6, 0.42, 9.6, (0.22, 0.26, 0.34))
        pt.kutu(0, 0.06, 0, 8.6, 0.08, 8.6, (0.34, 0.38, 0.46))
        # 4 sağlam iniş ayağı (eğimli arazide havada/gömülü görünümü önler)
        for cx in (-4.2, 4.2):
            for cz in (-4.2, 4.2):
                pt.kutu(cx, -1.6, cz, 0.55, 2.8, 0.55, (0.20, 0.23, 0.28))
        # Ön/arka güvenlik şeridi
        pt.kutu(0, 0.09, -4.4, 5.2, 0.05, 0.6, (0.95, 0.72, 0.20))
        pt.kutu(0, 0.09, 4.4, 5.2, 0.05, 0.6, (0.95, 0.72, 0.20))
        # 4 köşe itici motoru ve parlayan fenerler
        for cx in (-4.4, 4.4):
            for cz in (-4.4, 4.4):
                pt.kutu(cx, -0.35, cz, 1.4, 0.55, 1.4, (0.16, 0.20, 0.26))
                pt.kutu(cx, 0.85, cz, 0.22, 1.6, 0.22, (0.36, 0.40, 0.48))
                pt.kutu(cx, 1.72, cz, 0.38, 0.24, 0.38, (0.98, 0.92, 0.74))
        self._konsol_geometri_ekle(pt, 0.0, 0.08, 2.2)

        plat = Entity(parent=self.platform_kok, model=pt.olustur(), shader=_shader("nesne"))
        self._ortak_isik_ver(plat)
        self.parcalar.append(plat)

    # ---------- Toplanabilir numuneler (kayalar artık chunk streaming ile sonsuz akıtılıyor) ----------
    def _cevre_ve_numuneler_kur(self):
        sicak = float(self.v.get("sicak", 15.0))
        for _ in range(16):
            for _d in range(25):
                rx, rz = self.R.uniform(-95, 95), self.R.uniform(-95, 95)
                if self.sehir_var and -42 < rx < 42 and -44 < rz < 38:
                    continue
                if self.dunya and not self.kutup_modu and self.yukseklik(rx, rz) < SU_SEVIYE + 0.4:
                    continue
                if math.hypot(rx, rz) < 12.0 or math.hypot(rx - 8.0, rz - 2.0) < 8.0:
                    continue
                break
            y = self.yukseklik(rx, rz)
            if self.biyom in (2.0, 5.0) or sicak > 120:
                tur = self.R.choice(("Kaya", "Lav"))
            elif self.biyom == 4.0 or self.kutup_modu or (sicak < -80 and self.ad != "Mars"):
                tur = self.R.choice(("Kaya", "Buz"))
            else:
                tur = "Kaya"

            nt = MeshToplayici()
            if tur == "Lav":
                nt.kaya(0, 0.35, 0, 0.78, 0.50, 0.74, (0.95, 0.34, 0.10), self.R, detay=1, stil="magma_bazalt")
                st_k = 5.0
            elif tur == "Buz":
                nt.kaya(0, 0.42, 0, 0.62, 0.72, 0.60, (0.68, 0.92, 1.0), self.R, detay=1, stil="buzul_kristal")
                st_k = 4.0
            else:
                nt.kaya(0, 0.36, 0, 0.76, 0.52, 0.72, (self.col_c.x, self.col_c.y, self.col_c.z), self.R, detay=1, stil=self.kaya_stil_ad)
                st_k = self.kaya_stil_kod
            ent = Entity(parent=self.kok, model=nt.olustur(), position=(rx, y, rz), shader=_shader("kaya"))
            self._kaya_isik_ver(ent, stil_kod=st_k)
            self.parcalar.append(ent)
            self.numuneler.append({"tur": tur, "pos": Vec3(rx, y, rz), "parcalar": [ent], "toplanmis": False})

    # ---------- hafif dinamik hava parçacıkları (kar / toz / fırtına) ----------
    def _hava_parcaciklari_kur(self):
        if self.ad == "Merkür" or (self.sehir_var and self.zaman_dilimi == "Gündüz"):
            return
        if self.kutup_modu:
            renk, sayi, hiz_v = Color(0.92, 0.96, 1.0, 0.72), 34, Vec3(1.2, -2.4, 0.8)
        elif self.ad == "Mars":
            renk, sayi, hiz_v = Color(0.84, 0.52, 0.34, 0.45), 28, Vec3(4.5, -0.3, 1.5)
        elif self.ad == "Venüs":
            renk, sayi, hiz_v = Color(0.95, 0.68, 0.30, 0.42), 28, Vec3(3.2, -0.4, 1.0)
        elif self.gaz:
            renk, sayi, hiz_v = Color(self.col_c.x, self.col_c.y, self.col_c.z, 0.45), 32, Vec3(9.0, 0.0, 1.5)
        else:
            return

        self.parcacik_hiz = hiz_v
        for _ in range(sayi):
            rel = Vec3(self.R.uniform(-16, 16), self.R.uniform(0.5, 11.0), self.R.uniform(-16, 16))
            e = Entity(parent=self.kok, model="quad", billboard=True, scale=self.R.uniform(0.08, 0.18),
                       color=renk, unlit=True, position=rel)
            self.parcaciklar.append((e, rel))
            self.parcalar.append(e)

    # ---------- Astrobiyoloji tabanlı 3B Biyosfer (Flora + Hareketli Yerel Canlılar) ----------
    def _biyosfer_ve_canlilar_kur(self, sadece_hava=False):
        """Gezegenin yerçekimi, ışık, su ve yaşam profiline göre 3B flora ve hareketli fauna kurar."""
        bio = self.bio
        flora_tip = bio.get("flora_tip", "yok")
        fauna_tip = bio.get("fauna_tip", "yok")
        cekimi = float(self.v.get("cekimi", 9.81))
        # Düşük yerçekiminde uzun/ince, yüksek yerçekiminde bodur/kalın morfoloji!
        boy_k = max(0.55, min(2.15, (9.81 / max(2.2, cekimi)) ** 0.55))
        en_k = max(0.65, min(1.85, (cekimi / 9.81) ** 0.35))

        # 1) Flora & Yapılar (tek birleştirilmiş GPU mesh = 1 draw call!)
        if not sadece_hava and flora_tip != "yok":
            ft = MeshToplayici()
            eklendi = False
            if flora_tip == "mikrop":
                # Stromatolit / mikrobiyal koloni kümeleri ve hidrotermal bacalar
                c_kol = (0.18, 0.62, 0.44) if self.biyom != 5.0 else (0.78, 0.44, 0.16)
                c_ust = (0.42, 0.88, 0.66) if self.biyom != 5.0 else (0.98, 0.88, 0.42)
                for _ in range(42):
                    fx, fz = self.R.uniform(-110, 110), self.R.uniform(-110, 110)
                    if math.hypot(fx, fz) < 10.0 or math.hypot(fx - 8.0, fz - 2.0) < 9.0:
                        continue
                    fy = self.yukseklik(fx, fz)
                    if self.ozel_su_var and fy < SU_SEVIYE - 0.3:
                        continue
                    r = self.R.uniform(0.7, 1.9)
                    h = self.R.uniform(0.5, 1.6)
                    ft.kutu(fx, fy + h * 0.4, fz, r * 1.4, h, r * 1.4, c_kol)
                    ft.kutu(fx, fy + h + 0.14, fz, r * 0.9, 0.28, r * 0.9, c_ust)
                    eklendi = True
            elif flora_tip in ("biyolumin", "uzayli_orman", "karasal_orman", "uygarlik"):
                biyo = (flora_tip in ("biyolumin", "uygarlik"))
                govde_r = (0.28, 0.20, 0.34) if biyo else ((0.30, 0.22, 0.14) if flora_tip == "karasal_orman" else (0.26, 0.28, 0.22))
                sapka_r1 = (0.24, 0.92, 0.88) if biyo else ((0.16, 0.44, 0.18) if flora_tip == "karasal_orman" else (0.58, 0.26, 0.62))
                sapka_r2 = (0.96, 0.90, 0.68) if biyo else ((0.24, 0.56, 0.22) if flora_tip == "karasal_orman" else (0.34, 0.72, 0.58))
                for _ in range(64):
                    fx, fz = self.R.uniform(-130, 130), self.R.uniform(-130, 130)
                    if math.hypot(fx, fz) < 12.0 or math.hypot(fx - 8.0, fz - 2.0) < 10.0:
                        continue
                    fy = self.yukseklik(fx, fz)
                    if self.ozel_su_var and fy < SU_SEVIYE + 0.35:
                        continue
                    s = self.R.uniform(0.85, 1.45)
                    h = 3.8 * s * boy_k
                    w = 0.48 * s * en_k
                    if flora_tip == "karasal_orman":
                        ft.cam_agaci(fx, fy, fz, olcek=s * boy_k * 0.85)
                    else:
                        # Yerçekimine uyarlı uzaylı mantar / kule-ağaç florası
                        ft.kutu(fx, fy + h * 0.5, fz, w, h, w, govde_r)
                        cw = 2.4 * s * en_k
                        ft.kutu(fx, fy + h + 0.45 * s, fz, cw, 0.9 * s, cw, sapka_r1)
                        ft.kutu(fx, fy + h + 1.05 * s, fz, cw * 0.65, 0.45 * s, cw * 0.65, sapka_r2)
                    eklendi = True

                # Zeki uygarlık adayı gezegende ışıklı kubbeli koloni kuleleri
                if flora_tip == "uygarlik":
                    for bx, bz in ((-24.0, 26.0), (-8.0, 34.0), (14.0, 32.0), (26.0, 20.0)):
                        by = self.yukseklik(bx, bz)
                        if self.ozel_su_var and by < SU_SEVIYE + 0.5:
                            continue
                        ft.kutu(bx, by + 3.0, bz, 6.4, 6.0, 6.4, (0.76, 0.82, 0.88))
                        ft.kutu(bx, by + 6.8, bz, 4.6, 1.8, 4.6, (0.34, 0.66, 0.86))
                        ft.kutu(bx, by + 8.1, bz, 1.8, 0.8, 1.8, (0.98, 0.92, 0.72))
                        self.engeller.append((bx - 3.4, bx + 3.4, bz - 3.4, bz + 3.4))
                        eklendi = True

            if eklendi:
                fm = ft.olustur()
                if fm is not None:
                    f_ent = Entity(parent=self.kok, model=fm, shader=_shader("nesne"))
                    self._ortak_isik_ver(f_ent)
                    self.parcalar.append(f_ent)

        # 2) Organik çok-eklemli 3B canlılar ve gerçek fizik motoru (CanliFizikSistemi)
        self.canli_sistemi = canli_motoru.CanliFizikSistemi(self)
        self.canli_sistemi.kur(sadece_hava=sadece_hava)
        self.canlilar = self.canli_sistemi.canlilar

    # ---------- her karede (sonsuz atmosfer takibi + LOD chunk akışı + Organik Canlı Fiziği) ----------
    def guncelle(self, dt=0.016, odak_yerel=None):
        t = time.time() % 5000.0
        for e in self.zamanli_shaderlar:
            if e and e.enabled:
                e.setShaderInput("zaman", t)
        for item in self.arazi_chunklar.values():
            ent = item["ent"]
            if ent and ent.enabled:
                ent.setShaderInput("zaman", t)

        if self.canli_sistemi is not None:
            self.canli_sistemi.guncelle(dt, t, odak_yerel)

        if odak_yerel is not None:
            ox, oy, oz = odak_yerel.x, odak_yerel.y, odak_yerel.z
            # 1) Sonsuz 360° atmosfer kubbesi: her karede oyuncuyu/kamerayı tam ortalar!
            if self.gok_kubbe is not None:
                self.gok_kubbe.position = Vec3(ox, oy, oz)
                self.gok_kubbe.setShaderInput("irtifa", max(0.0, float(oy)))
            if self.halka_ent is not None:
                self.halka_ent.position = Vec3(ox, oy + 55.0, oz + 95.0)

            # 2) Sonsuz okyanus ve gaz devi bulut denizi takibi (dünya uzayında kesintisiz doku)
            if self.su_ent is not None:
                self.su_ent.position = Vec3(ox, 0.0, oz)
                self.su_ent.setShaderInput("takip_xz", Vec2(float(ox), float(oz)))
            if self.bulut_katmanlari:
                tz = Vec2(float(ox), float(oz))
                for bd in self.bulut_katmanlari:
                    bd.position = Vec3(ox, 0.0, oz)
                    bd.setShaderInput("takip_xz", tz)

            # 3) Dinamik LOD Chunk Streaming (hareket ettikçe yeni parçalar akar, uzaklar silinir)
            if not self.gaz and not self.okyanus_modu:
                self._chunk_akisi_guncelle(ox, oz, butce=2)

            # 4) Hava parçacıkları
            if self.parcaciklar:
                hv = self.parcacik_hiz * dt
                for e, rel in self.parcaciklar:
                    rel.x = ((rel.x + hv.x + 16.0) % 32.0) - 16.0
                    rel.y = ((rel.y + hv.y) % 11.0) + 0.4
                    rel.z = ((rel.z + hv.z + 16.0) % 32.0) - 16.0
                    e.position = Vec3(ox + rel.x, oy + rel.y, oz + rel.z)

    # Açıklama: Yüzey nesnelerini siler
    def temizle(self):
        for item in self.arazi_chunklar.values():
            if item["ent"]:
                destroy(item["ent"])
        self.arazi_chunklar.clear()
        for ent in self.kaya_chunklar.values():
            if ent:
                destroy(ent)
        self.kaya_chunklar.clear()
        if self.canli_sistemi is not None:
            self.canli_sistemi.temizle()
            self.canli_sistemi = None
        for p in self.parcalar:
            if p:
                destroy(p)
        self.parcalar.clear()
        self.parcaciklar.clear()
        self.canlilar = []
        self.zamanli_shaderlar.clear()
        self.bulut_katmanlari.clear()
        self.gok_kubbe = None
        self.halka_ent = None
        self.su_ent = None
        self.numuneler.clear()
        self.engeller.clear()
