"""Sahne katmanı: gezegenlerin 3B nesnelerini kurar ve hareket ettirir.
Yüzey haritaları dokular.py içinde üretilir."""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : sahne.py — 3B Uzay Sahnesi ve GLSL 1.40 Gölgelendirici Motoru
# GELİŞTİRİCİ: Hüseyin Solak (Proje Lideri)
# KATMAN     : Frontend (3B Görsel Sunum ve GPU Gölgelendirme Katmanı)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) Güneş, 8 ana gezegen, 29 doğal uydu, gezegen halkaları, bulut katmanları
#      ve Samanyolu uzay arka planını 3B küresel geometriler olarak sahneye kurar.
#   2) Işıklandırma yükünü işlemciden (CPU) alıp ekran kartına (GPU) aktarmak için
#      özel yazılmış 6 farklı GLSL 1.40 Vertex/Fragment Shader (gölgelendirici) çalıştırır.
#   3) Eksen eğikliği ve kendi etrafında dönüşte "Gimbal Lock" (eksen kilitlenmesi)
#      yaşanmaması için Panda3D Quat (Kuaterniyon: 4 bileşenli 3B dönüş matematiği) kullanır.
#   4) Eliptik yörünge hareketini dışmerkezlik (eksantriklik) ve odak kaymasıyla hesaplar.
# =============================================================================
import math
import random
import time

from PIL import Image
from ursina import Entity, Mesh, Shader, Sky, Texture, Vec3, destroy
from ursina.color import Color

import dokular
from dokular import hex_rgb
import uydular

try:   # eksen eğikliği için (panda3d, ursina ile birlikte gelir)
    from panda3d.core import Quat
    from panda3d.core import Vec3 as PVec3
except ImportError:
    Quat = None

# ---- grafik ayarları: bir şey bozuk görünürse ilgili ayarı False yapın ----
GOLGELEME = True         # Güneş ışığı (gündüz/gece). False: düz renkli gezegenler
GELISMIS = True          # kabartma, okyanus parlaması, şehir ışıkları, bulut katmanı, halka gölgesi
ATMOSFER_PARLAMA = True  # gezegen kenarında dışa taşan atmosfer ışıması
UZAY_ARKAPLANI = True    # Samanyolu arka planı
GUNES_GOLGELENDIRICI = True  # Güneş: hareketli yüzey, lekeler, kenar kararması (GPU)

# Canlı veri satırları: (başlık, sözlük anahtarı, birim, en küçük sapma, grafik rengi)
CANLI = [
    ("Sıcaklık", "sicak", "°C", 0.8, "#ff9a4d"),
    ("Basınç", "basinc", "bar", 0.0, "#4de1d2"),
    ("Rüzgâr hızı", "ruzgar", "m/s", 0.5, "#b79bff"),
]

# Gerçek gökbilim verileri (gezegen modüllerinde yoksa buradan okunur).
#   egim: dönme ekseni eğikliği (derece), donme: kendi etrafında dönme süresi (saat)
#   aylar: (ad, yarıçap km, uzaklık [gezegen yarıçapı], periyot gün, renk)
EK = {
    "Merkür": dict(egim=0.03, donme=1407.6),
    "Venüs": dict(egim=177.4, donme=5832.5),
    "Dünya": dict(egim=23.4, donme=23.9, aylar=[("Ay", 1737, 4.0, 27.3, "#b8b5ae")]),
    "Mars": dict(egim=25.2, donme=24.6),
    "Jüpiter": dict(egim=3.1, donme=9.9, aylar=[
        ("Io", 1822, 2.6, 1.77, "#e8d27a"), ("Europa", 1561, 3.2, 3.55, "#d8cfc0"),
        ("Ganymede", 2634, 4.0, 7.15, "#9b8f80"), ("Callisto", 2410, 4.9, 16.7, "#6e6459")]),
    "Satürn": dict(egim=26.7, donme=10.7, aylar=[("Titan", 2575, 4.2, 15.9, "#d9a64f")]),
    "Uranüs": dict(egim=97.8, donme=17.2),
    "Neptün": dict(egim=28.3, donme=16.1),
}


# Açıklama: Gezegen özelliğini okur, yoksa varsayılanı verir
def ozellik(v, anahtar, varsayilan):
    if anahtar in v:
        return v[anahtar]
    return EK.get(v["ad"], {}).get(anahtar, varsayilan)


# =====================================================================
#  GÖLGELENDİRİCİLER (GLSL 1.40) — GELİŞTİRİCİ: HÜSEYİN SOLAK (Frontend / GPU)
#  ÇALIŞMA MANTIĞI:
#    - VS_GEZEGEN (Köşe Gölgelendiricisi): Küre üzerindeki her nokta için Dünya
#      koordinatını (wp) ve kabartma haritası için TBN (Teğet-İkiteğet-Normal)
#      vektör çerçevesini (wt, wb, wn) ekran kartında hesaplar.
#    - FS_GEZEGEN (Piksel Gölgelendiricisi): Normal haritasıyla dağ/krater gölgesi
#      verir, Blinn-Phong denklemiyle okyanuslarda Güneş parlaması üretir, gece
#      yarımküresinde (ndl0 < 0) şehir ışıklarını yakar, kenarlarda Fresnel atmosfer
#      halesi oluşturur ve üstel HDR ton eşleme + 2.2 gama düzeltmesi uygular.
# =====================================================================
GIRIS = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
out vec3 wn;
out vec3 wp;
out vec3 vn;
out vec3 vv;
out vec3 op;
"""
# Küre için ortak köşe gölgelendirici (atmosfer, bulut, Güneş)
VS_KURE = GIRIS + """
void main() {
    vec3 n = normalize(p3d_Vertex.xyz);
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    wn = mat3(p3d_ModelMatrix) * n;
    vn = mat3(p3d_ModelViewMatrix) * n;
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    op = n;
}"""

# Gelişmiş gezegen: kabartma için teğet çerçevesi de üretir
VS_GEZEGEN = GIRIS + """
out vec3 wt;
out vec3 wb;
void main() {
    vec3 n = normalize(p3d_Vertex.xyz);
    vec3 t = cross(vec3(0.0, 0.0, 1.0), n);
    if (length(t) < 0.0001) t = vec3(1.0, 0.0, 0.0);
    t = normalize(t);
    vec3 b = cross(n, t);
    mat3 m = mat3(p3d_ModelMatrix);
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    wn = m * n;
    wt = m * t;
    wb = m * b;
    vn = mat3(p3d_ModelViewMatrix) * n;
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    op = n;
}"""

GURULTU_3D = """
float hsh3(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.71, 0.113, 0.419));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float vnoise3(vec3 x) {
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    float a = mix(mix(hsh3(i), hsh3(i + vec3(1.0, 0.0, 0.0)), f.x),
                  mix(hsh3(i + vec3(0.0, 1.0, 0.0)), hsh3(i + vec3(1.0, 1.0, 0.0)), f.x), f.y);
    float b = mix(mix(hsh3(i + vec3(0.0, 0.0, 1.0)), hsh3(i + vec3(1.0, 0.0, 1.0)), f.x),
                  mix(hsh3(i + vec3(0.0, 1.0, 1.0)), hsh3(i + vec3(1.0, 1.0, 1.0)), f.x), f.y);
    return mix(a, b, f.z);
}
float fbm3(vec3 p) {
    float a = 0.5;
    float s = 0.0;
    for (int i = 0; i < 4; i++) {
        s += a * vnoise3(p);
        p = p * 2.03 + vec3(1.7, 9.2, 3.1);
        a *= 0.5;
    }
    return s;
}
"""

FS_GEZEGEN = """#version 140
uniform sampler2D p3d_Texture0;
uniform sampler2D normal_map;
uniform sampler2D ozel_map;
uniform mat4 p3d_ViewMatrix;
uniform vec3 atm_renk;
uniform float atm_k;
uniform float bump;
in vec2 uv;
in vec3 wn;
in vec3 wp;
in vec3 vn;
in vec3 vv;
in vec3 wt;
in vec3 wb;
out vec4 fragColor;
void main() {
    vec3 N0 = normalize(wn);
    vec3 nm = texture(normal_map, uv).xyz * 2.0 - 1.0;
    vec3 N = normalize(N0 + bump * (normalize(wt) * nm.x + normalize(wb) * nm.y));
    vec3 L = normalize(-wp);                                   // Güneş (merkez) yönü
    float ndl0 = dot(N0, L);
    float gun = smoothstep(-0.08, 0.30, ndl0);                 // yumuşak gündüz/gece geçişi
    float diff = max(dot(N, L), 0.0) * gun;
    vec3 alb = pow(texture(p3d_Texture0, uv).rgb, vec3(2.2));
    vec4 oz = texture(ozel_map, uv);                           // r: okyanus parlaması, g: şehir ışıkları
    vec3 Nv = normalize(mat3(p3d_ViewMatrix) * N);
    vec3 Lv = normalize(mat3(p3d_ViewMatrix) * L);
    vec3 Vv = normalize(-vv);
    float spec = pow(max(dot(Nv, normalize(Lv + Vv)), 0.0), 80.0) * oz.r * gun;
    vec3 lin = alb * (0.010 + 1.35 * diff);
    lin += vec3(1.0, 0.95, 0.85) * spec * 0.9;
    float gece = 1.0 - smoothstep(-0.14, 0.10, ndl0);
    lin += vec3(1.0, 0.72, 0.38) * oz.g * gece * 1.1;          // gece tarafındaki şehir ışıkları
    float kenar = pow(1.0 - max(dot(normalize(vn), normalize(-vv)), 0.0), 3.0);
    lin += atm_renk * kenar * atm_k * smoothstep(-0.25, 0.55, ndl0) * 0.8;
    vec3 c = vec3(1.0) - exp(-lin * 1.35);                     // ton eşleme
    fragColor = vec4(pow(c, vec3(1.0 / 2.2)), 1.0);
}"""

# Basit gezegen (GELISMIS = False)
FS_BASIT = """#version 140
uniform sampler2D p3d_Texture0;
uniform vec3 atm_renk;
uniform float atm_k;
in vec2 uv;
in vec3 wn;
in vec3 wp;
in vec3 vn;
in vec3 vv;
out vec4 fragColor;
void main() {
    float ndl = dot(normalize(wn), normalize(-wp));
    float gun = smoothstep(-0.10, 0.40, ndl);
    vec3 c = texture(p3d_Texture0, uv).rgb;
    vec3 renk = c * (0.03 + 1.08 * gun);
    float kenar = pow(1.0 - max(dot(normalize(vn), normalize(-vv)), 0.0), 3.0);
    renk += atm_renk * kenar * atm_k * smoothstep(-0.30, 0.50, ndl) * 1.5;
    fragColor = vec4(renk, 1.0);
}"""

# Atmosfer ışıması: gezegenden biraz büyük kürenin ARKA yüzleri, toplamalı karışımla çizilir
FS_ATM = """#version 140
uniform vec3 atm_renk;
uniform float atm_k;
uniform float atm_s;
in vec3 wn;
in vec3 wp;
in vec3 vn;
in vec3 vv;
out vec4 fragColor;
void main() {
    float d = abs(dot(normalize(vn), normalize(-vv)));
    float dl = sqrt(max(0.0001, 1.0 - 1.0 / (atm_s * atm_s)));
    float g = pow(clamp(d / dl, 0.0, 1.0), 2.2);
    float isik = smoothstep(-0.35, 0.45, dot(normalize(wn), normalize(-wp)));
    fragColor = vec4(atm_renk * g * atm_k * isik * 1.7, 1.0);
}"""

# Bulut katmanı: dokunun alfa kanalı, Güneş'e göre aydınlanma
FS_BULUT = """#version 140
uniform sampler2D p3d_Texture0;
in vec2 uv;
in vec3 wn;
in vec3 wp;
out vec4 fragColor;
void main() {
    vec4 t = texture(p3d_Texture0, uv);
    float gun = smoothstep(-0.08, 0.35, dot(normalize(wn), normalize(-wp)));
    vec3 lin = vec3(1.0) * (0.012 + 1.35 * gun);
    fragColor = vec4(pow(vec3(1.0) - exp(-lin * 1.35), vec3(1.0 / 2.2)), t.a);
}"""

# Halka: gezegenin gölgesi halkanın üzerine düşer
VS_HALKA = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
out vec3 wp;
out vec3 pc;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    pc = p3d_ModelMatrix[3].xyz;
}"""
FS_HALKA = """#version 140
uniform sampler2D p3d_Texture0;
uniform float pr;
in vec2 uv;
in vec3 wp;
in vec3 pc;
out vec4 fragColor;
void main() {
    vec4 t = texture(p3d_Texture0, uv);
    vec3 L = normalize(-pc);
    vec3 r = wp - pc;
    float along = dot(r, L);
    float golge = 0.0;
    if (along < 0.0) golge = 1.0 - smoothstep(pr * 0.94, pr * 1.04, length(r - L * along));
    vec3 lin = pow(t.rgb, vec3(2.2)) * (0.06 + 1.35 * (1.0 - 0.92 * golge));
    fragColor = vec4(pow(vec3(1.0) - exp(-lin * 1.35), vec3(1.0 / 2.2)), t.a);
}"""

FS_GUNES = """#version 140
uniform sampler2D p3d_Texture0;
uniform float zaman;
in vec2 uv;
in vec3 vn;
in vec3 vv;
in vec3 op;
out vec4 fragColor;
""" + GURULTU_3D + """
void main() {
    vec3 p = op * 6.0;
    float g1 = fbm3(p * 2.0 + vec3(0.0, 0.0, zaman * 0.06));
    float g2 = fbm3(p * 5.0 - vec3(zaman * 0.08, 0.0, 0.0));
    float gran = g1 * 0.65 + g2 * 0.35;
    vec3 doku = texture(p3d_Texture0, uv).rgb;
    float mu = max(dot(normalize(vn), normalize(-vv)), 0.0);
    float kenar = 0.32 + 0.68 * pow(mu, 0.55);
    vec3 soguk = vec3(0.85, 0.22, 0.02);
    vec3 sicak = vec3(1.0, 0.94, 0.64);
    vec3 c = mix(soguk, sicak, smoothstep(0.30, 0.75, gran));
    c = mix(c, doku, 0.30);
    float leke = smoothstep(0.64, 0.72, fbm3(op * 2.5 + vec3(3.7)));
    c *= 1.0 - 0.55 * leke;
    fragColor = vec4(c * kenar * 1.42, 1.0);
}"""

KAYNAK = {
    "gezegen": (VS_GEZEGEN, FS_GEZEGEN), "basit": (VS_KURE, FS_BASIT), "atm": (VS_KURE, FS_ATM),
    "bulut": (VS_KURE, FS_BULUT), "halka": (VS_HALKA, FS_HALKA), "gunes": (VS_KURE, FS_GUNES),
}
_golgeler = {}


# Açıklama: GLSL gölgelendiriciyi bir kez oluşturup saklar
def golge(ad):
    if ad not in _golgeler:
        vs, fs = KAYNAK[ad]
        _golgeler[ad] = Shader(language=Shader.GLSL, vertex=vs, fragment=fs)
    return _golgeler[ad]


# =====================================================================
#  YARDIMCILAR
# =====================================================================
def hx(h, a=1.0, k=1.0):
    r, g, b = hex_rgb(h)
    return Color(min(1, r / 255 * k), min(1, g / 255 * k), min(1, b / 255 * k), a)


# Açıklama: Hex rengi doğrusal ışık değerine çevirir
def dogrusal(h):
    r, g, b = hex_rgb(h)
    return Vec3((r / 255) ** 2.2, (g / 255) ** 2.2, (b / 255) ** 2.2)


# ---------------------------------------------------------------------
# [GELİŞTİRİCİ: Hüseyin Solak | KATMAN: Frontend (GPU Doku Yönetimi)]
# KOD BLOĞU : tex(img) ve kure(...)
# NASIL ÇALIŞIR?:
#   - PIL ile üretilen görüntüleri RGBA formatına çevirip ekran kartı dokusu yapar.
#   - Mipmap (uzaklığa göre kademeli alt çözünürlük) ve 8x Anisotropic Filtering
#     (eğik bakış açılarında bulanıklığı önleyen süzme) açarak doku titremesini önler.
#   - kure() fonksiyonu ise gezegen/uydu küresine renk, normal_map (kabartma) ve
#     ozel_map (R: okyanus yansıması, G: gece şehir ışığı) kanallarını bağlar.
# ---------------------------------------------------------------------
def tex(img):
    """Mipmap + anizotropik süzme: uzaktan titreme olmaz, eğik bakışta keskin kalır."""
    # Ursina RGB PIL görüntülerini RGBA dokuya aktarırken alpha=0 bırakabildiği için RGBA'ya çevrilir.
    if hasattr(img, "mode") and img.mode != "RGBA":
        img = img.convert("RGBA")
    t = Texture(img)
    try:
        t.filtering = "mipmap"
        t._texture.setAnisotropicDegree(8)
    except Exception:
        pass
    return t


_ortak = {}


# Açıklama: Ortak düz (boş) dokuları hazırlar
def duz_dokular():
    if not _ortak:
        _ortak["normal"] = Texture(Image.new("RGB", (4, 4), (128, 128, 255)))
        _ortak["siyah"] = Texture(Image.new("RGB", (4, 4), (0, 0, 0)))
    return _ortak["normal"], _ortak["siyah"]


# Açıklama: Gölgelendiriciye değer gönderir
def girdi(e, ad, deger):
    if hasattr(deger, "_texture"):
        deger = deger._texture
    e.setShaderInput(ad, deger)


def kure(v, yaricap, atm_renk="#000000", atm_k=0.0, dok=None):
    """Gölgelendirilmiş küre (gezegen veya uydu)."""
    dok = dok or dokular.doku_uret(v, ayri_bulut=bool(GOLGELEME and GELISMIS))
    kw = {}
    if GOLGELEME:
        kw["shader"] = golge("gezegen" if GELISMIS else "basit")
    e = Entity(model="sphere", texture=tex(dok.renk), scale=yaricap * 2, **kw)
    if GOLGELEME:
        girdi(e, "atm_renk", dogrusal(atm_renk) if GELISMIS else Vec3(*[c / 255 for c in hex_rgb(atm_renk)]))
        girdi(e, "atm_k", float(atm_k))
        if GELISMIS:
            duz_n, siyah = duz_dokular()
            girdi(e, "normal_map", tex(dok.normal) if dok.normal is not None else duz_n)
            girdi(e, "ozel_map", tex(dok.ozel) if dok.ozel is not None else siyah)
            girdi(e, "bump", float(dok.bump))
    e.dok = dok
    return e


# Açıklama: Gezegen halkasının modelini üretir
def halka_mesh(ic, dis, n=120):
    v, t, uv = [], [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        v += [Vec3(math.cos(a) * ic, 0, math.sin(a) * ic), Vec3(math.cos(a) * dis, 0, math.sin(a) * dis)]
        uv += [(0, .5), (1, .5)]
    for i in range(n):
        a, b = i * 2, (i * 2 + 2) % (2 * n)
        t += [(a, a + 1, b + 1), (a, b + 1, b)]
    return Mesh(vertices=v, triangles=t, uvs=uv)


# =====================================================================
#  SAHNE: Güneş ve Samanyolu arka planı — GELİŞTİRİCİ: HÜSEYİN SOLAK
#  ÇALIŞMA MANTIĞI:
#    - Gunes sınıfı: Her karede (update) ekran kartındaki FS_GUNES gölgelendiricisine
#      geçen zamanı gönderir; 4 oktavlı 3B FBM gürültüsüyle kaynayan plazma
#      granülasyonunu, Güneş lekelerini ve kenar kararmasını (limb darkening) çizer.
#    - sahne_kur(): Merkezde Güneş'i, kameraya dönük (billboard) korona parıltı
#      halkalarını ve 1500 birim ölçekli Samanyolu gökyüzü küresini başlatır.
# =====================================================================
class Gunes(Entity):
    """Güneş küresi: GPU'da hareketli granülasyon, lekeler ve kenar kararması."""

    # Açıklama: 3B gök cismini ve parçalarını kurar
    def __init__(self, doku):
        kw = {"shader": golge("gunes")} if GUNES_GOLGELENDIRICI else {}
        super().__init__(model="sphere", texture=doku, scale=7, **kw)
        self.sh = bool(kw)
        if self.sh:
            girdi(self, "zaman", 0.0)

    # Açıklama: Her karede hareket ve animasyonu günceller
    def update(self):
        if self.sh:
            girdi(self, "zaman", time.time() % 5000.0)


UZAY_SKY = None


# Açıklama: Güneş, yıldızlı gökyüzü ve sahneyi oluşturur
def sahne_kur():
    global UZAY_SKY
    R = random.Random(11)
    Gunes(tex(dokular.gunes(R)))
    for olcek, a in ((16, .85), (34, .32)):
        Entity(model="quad", texture=Texture(dokular.parilti((255, 190, 90))), scale=olcek,
               billboard=True, color=Color(1, 1, 1, a))
    if UZAY_ARKAPLANI:
        UZAY_SKY = Sky(texture=tex(dokular.uzay(R)), scale=1500)


# =====================================================================
#  TEK GEZEGEN SINIFI (Gezegen3B) — GELİŞTİRİCİ: HÜSEYİN SOLAK
#  KATMAN: Frontend (3B Sahne Nesnesi) + Yörünge Fiziği Güncelleyicisi
#  NASIL ÇALIŞIR?:
#    1) Gerçek gezegen yarıçapını (km) ve Güneş uzaklığını (AU) karekök ölçeklemeyle
#       aynı ekranda hem iç hem dış gezegenlerin seçilebileceği orana dönüştürür.
#    2) Eksen eğikliği (egim_q kuaterniyonu), dönüş yönü (Venüs/Uranüs ters dönüşü
#       veya Gelgit Kilidi) ve eliptik yörünge basıklığını (d_kisa, d_odak) kurar.
#    3) atmosfer_kur(): Ön yüzleri kırpılmış (CullCounterClockwise) ve toplamalı
#       karışımlı (Additive Blending) dış küreyle gerçekçi atmosfer ışıması çizer.
#    4) guncelle(T, dt): Geçen simülasyon gününe (T) göre gezegeni eliptik yörüngedeki
#       konumuna taşır, kuaterniyon çarpımıyla (q * egim_q) eğik eksende döndürür
#       ve kendisine bağlı tüm Uydu3B nesnelerini günceller.
# =====================================================================
class Gezegen3B:
    # Açıklama: 3B gök cismini ve parçalarını kurar
    def __init__(self, v, ozel=False, sira=0):
        self.v, self.ozel = v, ozel
        self.r = 0.5 * math.sqrt(v["yaricap_km"] / 6371)   # ekrana sığması için ölçekli
        self.d = 10 + math.sqrt(v["au"]) * 9                # yörünge yarıçapı (ölçekli)
        self.faz = sira * 1.15 + random.random()
        k = v["atm_k"]
        self.govde = kure(v, self.r, v["atm_renk"], k)
        self.govde.collider = "sphere"
        self.parcalar = [self.govde]

        # eksen eğikliği, dönüş yönü/kilidi ve yörünge dışmerkezliği (eksantriklik)
        self.egim = float(ozellik(v, "egim", 0.0))
        self.donus_tip = v.get("donus_tip", "Düz")
        don_yon = -1.0 if self.donus_tip == "Ters" else 1.0
        self.donme_hizi = don_yon * (25 * 24 / max(1.0, float(ozellik(v, "donme", 24.0))))
        self.eksantriklik = min(0.65, max(0.0, float(v.get("eksantriklik", 0.0))))
        self.d_kisa = self.d * math.sqrt(max(0.25, 1.0 - self.eksantriklik * self.eksantriklik))
        self.d_odak = self.d * self.eksantriklik
        self.aci = 0.0
        self.q_ok = Quat is not None
        if self.q_ok:
            self.egim_q = Quat()
            self.egim_q.setFromAxisAngle(self.egim, PVec3(0, 1, 0))

        # atmosfer ışıması
        self.atm = None
        if k > 0.02:
            self.atm = self.atmosfer_kur(k, v["atm_renk"])
            self.parcalar.append(self.atm)

        # bulut katmanı (Dünya)
        self.bulut = None
        dok = self.govde.dok
        if GOLGELEME and GELISMIS and dok.bulut is not None:
            self.bulut = Entity(model="sphere", texture=tex(dok.bulut), scale=self.r * 2.014,
                                shader=golge("bulut"), color=Color(1, 1, 1, .999))
            self.parcalar.append(self.bulut)

        # halka (dokulu, boşluklu, gezegenin gölgesi düşer)
        self.halka = None
        if v.get("halka"):
            kw = {"shader": golge("halka")} if (GOLGELEME and GELISMIS) else {}
            htip = v.get("halka_tip", "")
            ic_k, dis_k = (1.32, 1.88) if htip == "İnce Kaya" else ((1.42, 2.18) if htip == "Koyu Karbon" else (1.38, 2.55))
            self.halka = Entity(model=halka_mesh(self.r * ic_k, self.r * dis_k),
                                texture=tex(dokular.halka_seridi(v["halka"])),
                                color=Color(1, 1, 1, .999), double_sided=True, **kw)
            if kw:
                girdi(self.halka, "pr", float(self.r))
            if self.q_ok:
                self.halka.setQuat(self.egim_q)
            else:
                self.halka.rotation_x = self.egim
            self.parcalar.append(self.halka)

        # 29 büyük ve adlandırılmış etkileşimli uydu + özel gezegen uyduları (Uydu3B)
        self.uydular = []
        self.aylar = []
        for idx, uv in enumerate(uydular.gezegen_uydulari(v["ad"], v)):
            u = Uydu3B(self, uv, idx)
            self.uydular.append(u)

        pts = [Vec3(math.cos(i / 128 * 6.2832) * self.d - self.d_odak, 0,
                    math.sin(i / 128 * 6.2832) * self.d_kisa)
               for i in range(129)]
        self.yorunge = Entity(model=Mesh(vertices=pts, mode="line", thickness=1.5),
                              color=hx(v["renk"], .35))
        self.canli = [{"v": v[k_], "h": [v[k_]] * 40} for _, k_, _, _, _ in CANLI]

    def atmosfer_kur(self, k, renk):
        """Gezegen kenarından dışa taşan ışıma; olmazsa ince saydam kabuğa döner."""
        if GOLGELEME and GELISMIS and ATMOSFER_PARLAMA:
            try:
                from panda3d.core import ColorBlendAttrib, CullFaceAttrib
                s = 1.06 + k * 0.10
                e = Entity(model="sphere", scale=self.r * 2 * s, shader=golge("atm"))
                girdi(e, "atm_renk", dogrusal(renk))
                girdi(e, "atm_k", float(k))
                girdi(e, "atm_s", float(s))
                e.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne,
                                                  ColorBlendAttrib.OOne))
                e.setAttrib(CullFaceAttrib.make(CullFaceAttrib.MCullCounterClockwise))
                e.setDepthWrite(False)
                e.setBin("fixed", 10)
                return e
            except Exception as hata:
                print("Atmosfer ışıması kurulamadı, basit kabuk kullanılıyor:", hata)
        return Entity(model="sphere", scale=self.r * 2 * (1.04 + k * 0.07),
                      color=hx(renk, 0.03 + k * 0.09))

    def guncelle(self, T, dt, donsun=True):
        """T: geçen gün. Gezegeni yörüngesindeki yerine koyar."""
        a = T / self.v["periyot"] * 2 * math.pi + self.faz
        p = Vec3(math.cos(a) * self.d - self.d_odak, 0, math.sin(a) * self.d_kisa)
        for o in self.parcalar:
            o.position = p
        for u in self.uydular:
            u.guncelle(T, dt, donsun, p)
        if donsun:
            if self.donus_tip == "Gelgit Kilitli":
                self.aci = (-math.degrees(a)) % 360
            else:
                self.aci = (self.aci + dt * self.donme_hizi) % 360
        if self.q_ok:
            try:
                q = Quat()
                q.setFromAxisAngle(self.aci, PVec3(0, 0, 1))
                self.govde.setQuat(q * self.egim_q)
                if self.bulut is not None:
                    q2 = Quat()
                    q2.setFromAxisAngle(self.aci * 0.94 + 20, PVec3(0, 0, 1))
                    self.bulut.setQuat(q2 * self.egim_q)
                return
            except Exception:
                self.q_ok = False
        self.govde.rotation_y = self.aci

    def canli_guncelle(self):
        """Simüle canlı veri: gezegenin ortalama değeri etrafında dalgalanır."""
        for L, (_, k, _, mn, _) in zip(self.canli, CANLI):
            taban = self.v[k]
            sapma = max(abs(taban) * 0.04, mn)
            L["v"] += (taban + random.uniform(-1, 1) * sapma - L["v"]) * 0.4
            L["h"].append(L["v"])
            L["h"].pop(0)

    # Açıklama: Gök cisminin tüm nesnelerini siler
    def sil(self):
        for u in self.uydular:
            u.sil()
        self.uydular.clear()
        for o in self.parcalar + [self.yorunge] + [e for e, *_ in self.aylar]:
            destroy(o)


# =====================================================================
#  ETKİLEŞİMLİ 3B DOĞAL UYDU SINIFI (Uydu3B) — GELİŞTİRİCİ: HÜSEYİN SOLAK
#  NASIL ÇALIŞIR?:
#    - uydular.py kataloğundan gelen 29 doğal uyduyu (ve özel gezegen uydularını)
#      ana gezegenin etrafında 3B eğik düzlemde (egim_rad ve dugum_faz rotasyonuyla)
#      döndürür; Phoebe ve Triton gibi ters (retrograd) yörüngeleri destekler.
#    - Küre çarpıştırıcısı (collider="sphere") sayesinde doğrudan tıklanabilir,
#      odaklanabilir ve sağ tıklanarak yüzeyine inilebilir.
# =====================================================================
class Uydu3B:
    """Etkileşimli 3B uydu: tıklanabilir, odaklanabilir, yörüngeli ve yüzeyi gezilebilir."""

    # Açıklama: 3B gök cismini ve parçalarını kurar
    def __init__(self, ana, v, sira=0):
        self.ana_gezegen = ana
        self.v = v
        self.ozel = False
        self.uydu_mu = True
        self.d = ana.d
        # Küçük uydular tıklanabilir kalsın, büyük uydular orantılı ve etkileyici görünsün
        km = float(v["yaricap_km"])
        self.r = max(0.058, min(ana.r * 0.34, 0.052 + 0.175 * math.sqrt(km / 2634.0)))
        self.mesafe = float(v["uzaklik_r"]) * ana.r + (ana.r * 0.65 if ana.halka else 0.0)
        self.periyot = max(0.15, float(v["periyot"]))
        self.yon = -1.0 if v.get("ters") else 1.0
        eg_raw = float(v.get("egim", 0.0))
        eg_eff = eg_raw if eg_raw <= 90.0 else (180.0 - eg_raw)
        self.egim_rad = math.radians(min(30.0, max(0.0, eg_eff)))
        self.faz = sira * 1.47 + (sum(map(ord, v["ad"])) % 17) * 0.37
        self.dugum_faz = (sum(map(ord, v["ad"])) % 13) * 0.48

        uv_ = dict(v)
        uv_["boyut"] = 384   # 29 uydu toplam ~1.5 sn'de yüksek kaliteli mipmap+normal ile üretilir
        k = float(v.get("atm_k", 0.0))
        self.govde = kure(uv_, self.r, v.get("atm_renk", v["renk"]), k, dok=dokular.doku_uret(uv_, ayri_bulut=False))
        self.govde.collider = "sphere"
        self.parcalar = [self.govde]
        self.bulut = None
        self.halka = None

        self.atm = None
        if k > 0.05:
            self.atm = self._atmosfer_kur(k, v.get("atm_renk", v["renk"]))
            self.parcalar.append(self.atm)

        self.aci = 0.0
        self.donme_hizi = 22.0 / max(0.4, min(30.0, self.periyot))
        self.q_ok = Quat is not None
        if self.q_ok:
            self.egim_q = Quat()
            self.egim_q.setFromAxisAngle(min(22.0, eg_eff), PVec3(0, 1, 0))

        # Ana gezegen merkezli 3B eğik uydu yörüngesi (varsayılan gizli; ana gezegen/uydu seçilince görünür)
        pts = []
        cd, sd = math.cos(self.dugum_faz), math.sin(self.dugum_faz)
        ce, se = math.cos(self.egim_rad), math.sin(self.egim_rad)
        for i in range(73):
            a = i / 72 * 2.0 * math.pi
            x0, z0 = math.cos(a) * self.mesafe, math.sin(a) * self.mesafe
            y1 = z0 * se
            z1 = z0 * ce
            pts.append(Vec3(x0 * cd - z1 * sd, y1, x0 * sd + z1 * cd))
        self.yorunge = Entity(model=Mesh(vertices=pts, mode="line", thickness=1.0),
                              color=hx(v["renk"], 0.30), enabled=False)
        self.canli = [{"v": v[k_], "h": [v[k_]] * 40} for _, k_, _, _, _ in CANLI]

    # Açıklama: Atmosfer parlaması katmanını ekler
    def _atmosfer_kur(self, k, renk):
        if GOLGELEME and GELISMIS and ATMOSFER_PARLAMA:
            try:
                from panda3d.core import ColorBlendAttrib, CullFaceAttrib
                s = 1.08 + k * 0.12
                e = Entity(model="sphere", scale=self.r * 2 * s, shader=golge("atm"))
                girdi(e, "atm_renk", dogrusal(renk))
                girdi(e, "atm_k", float(k))
                girdi(e, "atm_s", float(s))
                e.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne,
                                                  ColorBlendAttrib.OOne))
                e.setAttrib(CullFaceAttrib.make(CullFaceAttrib.MCullCounterClockwise))
                e.setDepthWrite(False)
                e.setBin("fixed", 10)
                return e
            except Exception:
                pass
        return Entity(model="sphere", scale=self.r * 2 * (1.05 + k * 0.08), color=hx(renk, 0.04 + k * 0.10))

    # Açıklama: Yörünge konumunu ve dönüşü günceller
    def guncelle(self, T, dt, donsun, ana_pos):
        b = self.yon * (T / self.periyot) * 2.0 * math.pi + self.faz
        x0, z0 = math.cos(b) * self.mesafe, math.sin(b) * self.mesafe
        ce, se = math.cos(self.egim_rad), math.sin(self.egim_rad)
        cd, sd = math.cos(self.dugum_faz), math.sin(self.dugum_faz)
        y1 = z0 * se
        z1 = z0 * ce
        ofset = Vec3(x0 * cd - z1 * sd, y1, x0 * sd + z1 * cd)
        p = ana_pos + ofset
        for o in self.parcalar:
            o.position = p
        self.yorunge.position = ana_pos
        if donsun:
            self.aci = (self.aci + dt * self.donme_hizi) % 360
        if self.q_ok:
            try:
                q = Quat()
                q.setFromAxisAngle(self.aci, PVec3(0, 0, 1))
                self.govde.setQuat(q * self.egim_q)
                return
            except Exception:
                self.q_ok = False
        self.govde.rotation_y = self.aci

    # Açıklama: Sıcaklık, basınç, rüzgâr gibi anlık değerleri dalgalandırır
    def canli_guncelle(self):
        for L, (_, k, _, mn, _) in zip(self.canli, CANLI):
            taban = self.v[k]
            sapma = max(abs(taban) * 0.04, mn)
            L["v"] += (taban + random.uniform(-1, 1) * sapma - L["v"]) * 0.4
            L["h"].append(L["v"])
            L["h"].pop(0)

    # Açıklama: Gök cisminin tüm nesnelerini siler
    def sil(self):
        for o in self.parcalar + [self.yorunge]:
            destroy(o)
