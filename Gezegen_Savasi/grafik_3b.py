"""Gezegen Savaşı 3B Grafik, GLSL Gölgelendirici, Gezegen/Atmosfer ve Uzay Gemisi Motoru.

Tüm modeller harici 3B dosya indirmeden GPU dostu prosedürel Mesh ve GLSL 1.40 shader'larıyla üretilir:
  - Kesintisiz Atmosfer <-> Derin Uzay 360° Gökyüzü Kubbesi (kalkış ve iniş geçişleri için)
  - Yüksek çözünürlüklü 3B gezegenler, Rayleigh atmosfer halesi ve gezegen gölgeli halkalar
  - Açılır-kapanır iniş takımlı, kargo modüllü, re-entry ısı kalkanlı Oyuncu Savaş Kruvazörü
  - 5 farklı 3B Düşman Sınıfı (Scout, Interceptor, Bomber, Shield Cruiser, Dreadnought Boss)
  - 3B Uzay Üssü (Fırlatma / İniş Pisti, Kuleler, Yaklaşma Işıkları), Bulut Katmanları ve Asteroitler
"""
# =============================================================================
# PROJE      : Samanyolu 3B — Gezegen Savaşı: Galaktik Kargo Seferi
# MODÜL      : grafik_3b.py — Prosedürel 3B Uzay Gemisi, Üs, Gezegen ve GLSL Motoru
# GELİŞTİRİCİ: Sıla Nur Çetinol (Gezegen Savaşı Modülü Sorumlusu)
# KATMAN     : Frontend (3B Prosedürel Geometri ve GPU GLSL 1.40 Gölgelendirme)
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) 6 Özel GLSL Gölgelendirici:
#      - FS_GEMI : Metalik zırh yansıması, kenar ışığı (rim light), hasar anında beyaz
#        parlama (hit_flash) ve alfa kanalı < 0.85 olan parçaları (kokpit, motor içi,
#        enerji hatları) kendinden ışımalı (emissive) çizen ACES ton eşlemeli shader.
#      - FS_GOK  : uzay_k (0.0 -> 1.0) parametresiyle gezegenin Rayleigh atmosferi ve
#        bulutlarından Samanyolu yıldız/bulutsu uzayına kesintisiz geçiş yapan kubbe.
#      - FS_KALKAN: Fresnel kenar yoğunlaşmasıyla enerji kalkanını ve atmosfere ateşli
#        girişteki (re-entry) plazma şok dalgasını (bow shock) çizer.
#   2) MeshYapici: İki çokgen kesit arasında zırh dilimi ören kesit_gecis() algoritmasıyla
#      dış 3B model dosyası kullanmadan tüm gemileri, kanatları ve uzay üssünü inşa eder.
# =============================================================================
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
from ursina import Entity, Mesh, Shader, Texture, Vec3
from ursina.color import Color

try:
    from panda3d.core import ColorBlendAttrib, CullFaceAttrib, SamplerState
except ImportError:
    ColorBlendAttrib = CullFaceAttrib = SamplerState = None


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hex_color(h, a=1.0, parlaklik=1.0):
    r, g, b = hex_rgb(h)
    return Color(min(1.0, r / 255.0 * parlaklik),
                 min(1.0, g / 255.0 * parlaklik),
                 min(1.0, b / 255.0 * parlaklik), a)


def hex_vec3(h, parlaklik=1.0):
    r, g, b = hex_rgb(h)
    return Vec3(min(1.5, r / 255.0 * parlaklik),
                min(1.5, g / 255.0 * parlaklik),
                min(1.5, b / 255.0 * parlaklik))


# =====================================================================
#  1) GLSL 1.40 GÖLGELENDİRİCİLER (SHADERS)
# =====================================================================

VS_GEMI = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 wn;
out vec3 vn;
out vec3 vv;
out vec4 vcol;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    wn = normalize(mat3(p3d_ModelMatrix) * p3d_Normal);
    vn = normalize(mat3(p3d_ModelViewMatrix) * p3d_Normal);
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    vcol = p3d_Color;
}"""

FS_GEMI = """#version 140
uniform mat4 p3d_ViewMatrix;
uniform vec3 sun_dir;
uniform float hit_flash;
in vec3 wn;
in vec3 vn;
in vec3 vv;
in vec4 vcol;
out vec4 fragColor;
vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}
void main() {
    vec3 N = normalize(wn);
    vec3 L = normalize(sun_dir);
    vec3 Nv = normalize(vn);
    vec3 Vv = normalize(-vv);
    vec3 Lv = normalize(mat3(p3d_ViewMatrix) * L);

    // vcol.a < 0.85 ise kendi kendine parlayan enerji/kokpit/reaktör kanalı olarak işle
    float emit_mask = 1.0 - step(0.85, vcol.a);
    vec3 base = pow(max(vcol.rgb, vec3(0.001)), vec3(2.0));

    float ndl = max(dot(N, L), 0.0);
    float back = max(dot(N, -L), 0.0) * 0.18;
    float hemi = 0.5 + 0.5 * N.y;
    vec3 H = normalize(Lv + Vv);
    float spec = pow(max(dot(Nv, H), 0.0), 46.0) * (1.0 - emit_mask * 0.5);
    float rim = pow(1.0 - max(dot(Nv, Vv), 0.0), 3.0);

    vec3 amb = mix(vec3(0.05, 0.07, 0.13), vec3(0.16, 0.22, 0.34), hemi);
    vec3 lit = base * (amb + vec3(1.45, 1.40, 1.32) * ndl + vec3(0.25, 0.38, 0.58) * back);
    lit += vec3(0.85, 0.93, 1.0) * spec * 0.52;
    lit += base * rim * 0.38 + vec3(0.12, 0.24, 0.42) * rim * 0.22;
    lit = mix(lit, vcol.rgb * 2.1, emit_mask);
    lit = mix(lit, vec3(1.8, 1.5, 1.4), clamp(hit_flash, 0.0, 1.0));

    vec3 out_c = pow(aces(lit), vec3(1.0 / 2.2));
    fragColor = vec4(out_c, 1.0);
}"""

VS_GEZEGEN = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
out vec3 wn;
out vec3 vn;
out vec3 vv;
void main() {
    vec3 n = normalize(p3d_Vertex.xyz);
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
    wn = normalize(mat3(p3d_ModelMatrix) * n);
    vn = normalize(mat3(p3d_ModelViewMatrix) * n);
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
}"""

FS_GEZEGEN = """#version 140
uniform sampler2D p3d_Texture0;
uniform vec3 sun_dir;
uniform vec3 atm_col;
uniform float atm_guc;
uniform float okyanus_spec;
uniform mat4 p3d_ViewMatrix;
in vec2 uv;
in vec3 wn;
in vec3 vn;
in vec3 vv;
out vec4 fragColor;
vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}
void main() {
    vec3 N = normalize(wn);
    vec3 L = normalize(sun_dir);
    float ndl = dot(N, L);
    float gun = smoothstep(-0.12, 0.28, ndl);
    float diff = max(ndl, 0.0) * gun;

    vec3 tex_c = texture(p3d_Texture0, uv).rgb;
    vec3 alb = pow(tex_c, vec3(2.2));

    vec3 Nv = normalize(vn);
    vec3 Vv = normalize(-vv);
    vec3 Lv = normalize(mat3(p3d_ViewMatrix) * L);
    float mavi_mask = clamp((tex_c.b - max(tex_c.r, tex_c.g) * 0.75) * 3.0, 0.0, 1.0) * okyanus_spec;
    float spec = pow(max(dot(Nv, normalize(Lv + Vv)), 0.0), 64.0) * mavi_mask * gun;

    vec3 lin = alb * (0.022 + 1.42 * diff) + vec3(1.0, 0.96, 0.88) * spec * 0.75;
    float rim = pow(1.0 - max(dot(Nv, Vv), 0.0), 3.0);
    lin += atm_col * rim * atm_guc * smoothstep(-0.28, 0.55, ndl) * 1.15;

    fragColor = vec4(pow(aces(lin), vec3(1.0 / 2.2)), 1.0);
}"""

FS_ATM_HALE = """#version 140
uniform vec3 atm_col;
uniform float atm_guc;
uniform vec3 sun_dir;
in vec3 wn;
in vec3 vn;
in vec3 vv;
out vec4 fragColor;
void main() {
    float d = abs(dot(normalize(vn), normalize(-vv)));
    float g = pow(clamp(1.0 - d, 0.0, 1.0), 2.4);
    float isik = smoothstep(-0.35, 0.45, dot(normalize(wn), normalize(sun_dir)));
    fragColor = vec4(atm_col * g * atm_guc * (0.25 + 0.95 * isik) * 1.5, 1.0);
}"""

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
uniform float uzay_k;       // 0.0: Gezegen atmosferi | 1.0: Derin uzay
uniform float zaman;
in vec3 dir_v;
out vec4 fragColor;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float fbm(vec2 p) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) {
        s += a * vnoise(p);
        p = p * 2.04 + vec2(3.1, 7.4);
        a *= 0.5;
    }
    return s;
}
void main() {
    vec3 d = normalize(dir_v);
    float uk = clamp(uzay_k, 0.0, 1.0);

    // 1) Gezegen Atmosferi (Rayleigh gradyanı + atmosferik bulut tülü)
    float h = clamp(d.y, 0.0, 1.0);
    vec3 atm_c = mix(ufuk_col, zenit_col, pow(h, 0.52));
    if (d.y < 0.0) {
        atm_c = mix(ufuk_col, ufuk_col * 0.42, clamp(-d.y * 2.4, 0.0, 1.0));
    }
    float bant = exp(-abs(d.y) * 8.0);
    atm_c += ufuk_col * bant * 0.20;
    if (d.y > 0.04 && uk < 0.92) {
        vec2 buv = d.xz / (d.y + 0.22) * 1.4 + vec2(zaman * 0.015, 0.0);
        float bl = smoothstep(0.48, 0.84, fbm(buv));
        atm_c = mix(atm_c, mix(ufuk_col, vec3(0.96, 0.97, 1.0), 0.55), bl * 0.36 * (1.0 - uk) * smoothstep(0.04, 0.26, d.y));
    }

    // 2) Derin Uzay (Samanyolu kuşağı + renkli bulutsular + keskin yıldızlar)
    float gal_egri = d.y - 0.22 * sin(atan(d.z, d.x) * 1.0 + 0.7);
    float gal_bant = exp(-gal_egri * gal_egri * 14.0);
    vec2 guv = vec2(atan(d.z, d.x) * 2.2, d.y * 4.0);
    float toz = fbm(guv * 1.6);
    vec3 uzay_c = vec3(0.008, 0.012, 0.028);
    uzay_c += vec3(0.08, 0.11, 0.22) * gal_bant * (0.4 + 0.9 * toz);
    uzay_c += vec3(0.14, 0.05, 0.16) * smoothstep(0.45, 0.85, fbm(guv * 0.9 + 5.2)) * gal_bant * 0.65;
    uzay_c += vec3(0.03, 0.14, 0.18) * smoothstep(0.50, 0.88, fbm(guv * 1.1 + 11.7)) * 0.32;

    // Yıldız katmanı
    vec2 suv = vec2(atan(d.z, d.x), asin(clamp(d.y, -1.0, 1.0))) * 145.0;
    vec2 cell = floor(suv);
    vec2 f = fract(suv) - 0.5;
    float st = hash21(cell);
    float nokta = smoothstep(0.24, 0.02, length(f));
    float sp = smoothstep(0.983, 0.999, st) * nokta;
    vec3 yildiz_renk = mix(vec3(0.75, 0.86, 1.0), vec3(1.0, 0.90, 0.74), fract(st * 37.0));
    uzay_c += yildiz_renk * sp * (1.8 + 0.5 * sin(zaman * 2.5 + st * 90.0));

    // Atmosfer <-> Uzay pürüzsüz geçişi
    vec3 c = mix(atm_c, uzay_c, smoothstep(0.0, 1.0, uk));

    // Güneş / Yıldız diski ve parıltısı
    vec3 L = normalize(sun_dir);
    float sd = max(dot(d, L), 0.0);
    c += vec3(1.0, 0.92, 0.76) * pow(sd, 520.0) * 1.6;
    c += mix(ufuk_col, vec3(1.0, 0.82, 0.52), 0.65) * pow(sd, 16.0) * (0.35 - 0.18 * uk);

    fragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}"""

VS_EFEKT = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
out vec3 vn;
out vec3 vv;
out vec3 lp;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    vn = normalize(mat3(p3d_ModelViewMatrix) * p3d_Normal);
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    lp = p3d_Vertex.xyz;
}"""

FS_KALKAN = """#version 140
uniform vec3 kalkan_col;
uniform float yogunluk;
uniform float zaman;
in vec3 vn;
in vec3 vv;
in vec3 lp;
out vec4 fragColor;
void main() {
    float fres = pow(1.0 - abs(dot(normalize(vn), normalize(-vv))), 2.1);
    float dalga = 0.72 + 0.28 * sin(lp.z * 9.0 - zaman * 14.0 + lp.x * 5.0);
    float a = clamp((fres * 0.88 + 0.12) * dalga * yogunluk, 0.0, 0.92);
    fragColor = vec4(kalkan_col * (1.2 + fres), a);
}"""

VS_ARAZI = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
uniform mat4 p3d_ModelViewMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 wn;
out vec3 wp;
out float dist_v;
out vec4 vcol;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    wn = normalize(mat3(p3d_ModelMatrix) * p3d_Normal);
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    dist_v = length((p3d_ModelViewMatrix * p3d_Vertex).xyz);
    vcol = p3d_Color;
}"""

FS_ARAZI = """#version 140
uniform vec3 sun_dir;
uniform vec3 fog_col;
uniform float gorunurluk;
in vec3 wn;
in vec3 wp;
in float dist_v;
in vec4 vcol;
out vec4 fragColor;
float h21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}
float vn2(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x),
               mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y);
}
void main() {
    vec3 N = normalize(wn);
    if (N.y < 0.0) N = -N;
    vec3 L = normalize(sun_dir);
    float ndl = max(dot(N, L), 0.0);
    float n1 = vn2(wp.xz * 0.045) * 0.6 + vn2(wp.xz * 0.18) * 0.4;
    vec3 c = vcol.rgb * (0.76 + 0.44 * n1) * (0.38 + 0.92 * ndl);
    float fog = clamp((dist_v - 110.0) / 460.0, 0.0, 1.0);
    c = mix(c, fog_col, fog * fog);
    fragColor = vec4(c, clamp(gorunurluk, 0.0, 1.0));
}"""

_SHADER_CACHE = {}


def shader_al(ad):
    if ad not in _SHADER_CACHE:
        if ad == "gemi":
            _SHADER_CACHE[ad] = Shader(language=Shader.GLSL, vertex=VS_GEMI, fragment=FS_GEMI)
        elif ad == "gezegen":
            _SHADER_CACHE[ad] = Shader(language=Shader.GLSL, vertex=VS_GEZEGEN, fragment=FS_GEZEGEN)
        elif ad == "atm_hale":
            _SHADER_CACHE[ad] = Shader(language=Shader.GLSL, vertex=VS_GEZEGEN, fragment=FS_ATM_HALE)
        elif ad == "gok":
            _SHADER_CACHE[ad] = Shader(language=Shader.GLSL, vertex=VS_GOK, fragment=FS_GOK)
        elif ad == "kalkan":
            _SHADER_CACHE[ad] = Shader(language=Shader.GLSL, vertex=VS_EFEKT, fragment=FS_KALKAN)
        elif ad == "arazi":
            _SHADER_CACHE[ad] = Shader(language=Shader.GLSL, vertex=VS_ARAZI, fragment=FS_ARAZI)
    return _SHADER_CACHE[ad]


# =====================================================================
#  2) PROSEDÜREL GEZEGEN VE HALKA DOKULARI (MIPMAP & ANISOTROPIC)
# =====================================================================
_DOKU_CACHE = {}


def _gurultu_img(R, W, H, oktav=6, kalicilik=0.58, boy_k=1.0):
    toplam = Image.new("L", (W, H), 0)
    genlik = 1.0
    payda = 0.0
    katlar = []
    for k in range(oktav):
        gw = max(4, int((2 ** (k + 2)) * (W / max(H, 1))))
        gh = max(3, int((2 ** (k + 2)) / boy_k))
        kat = Image.new("L", (gw, gh))
        kat.putdata([R.randrange(256) for _ in range(gw * gh)])
        kat = kat.resize((W, H), Image.Resampling.BICUBIC)
        katlar.append((kat, genlik))
        payda += genlik
        genlik *= kalicilik
    for kat, g in katlar:
        oran = g / payda
        toplam = ImageChops.add(toplam, kat.point(lambda p, o=oran: int(p * o)))
    return ImageOps.autocontrast(toplam, cutoff=1)


def gezegen_dokusu_uret(g_veri, cozunurluk=512):
    anahtar = (g_veri["ad"], g_veri["tip"], g_veri["renk"], cozunurluk)
    if anahtar in _DOKU_CACHE:
        return _DOKU_CACHE[anahtar]

    W, H = cozunurluk, cozunurluk // 2
    R = random.Random(sum((i + 1) * ord(c) for i, c in enumerate(g_veri["ad"])) + 91)
    koyu, orta, acik = [hex_rgb(c) for c in g_veri["palet"]]
    tip = g_veri["tip"]

    if tip == "gaz":
        bant_g = _gurultu_img(R, W, H, 5, 0.55, boy_k=3.2)
        satirlar = Image.new("L", (1, H))
        ph = R.random() * 6.0
        satirlar.putdata([
            int(128 + 70 * math.sin(y / H * 18.0 + ph) + 38 * math.sin(y / H * 41.0 + ph * 2.0))
            for y in range(H)
        ])
        karisim = Image.blend(bant_g, satirlar.resize((W, H), Image.Resampling.BILINEAR), 0.58)
        img = ImageOps.colorize(karisim, koyu, acik, mid=orta)
        d = ImageDraw.Draw(img, "RGBA")
        for _ in range(14):
            cx, cy = R.randrange(W), int(H * R.uniform(0.2, 0.8))
            rx, ry = R.randint(10, 34), R.randint(4, 11)
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(*acik, 64))
    elif tip in ("dunya", "ekzo"):
        yuk = _gurultu_img(R, W, H, 6, 0.60)
        deniz_k = (10, 34, 92) if tip == "dunya" else tuple(max(0, int(c * 0.55)) for c in koyu)
        deniz_a = (38, 118, 196) if tip == "dunya" else orta
        deniz = ImageOps.colorize(_gurultu_img(R, W, H, 4, 0.5), deniz_k, deniz_a)
        kara = ImageOps.colorize(_gurultu_img(R, W, H, 5, 0.6), koyu, acik, mid=orta)
        esik = 132 if tip == "dunya" else 118
        maske = yuk.point(lambda p: 255 if p > esik else 0).filter(ImageFilter.GaussianBlur(1.4))
        img = Image.composite(kara, deniz, maske)
        # Bulut örtüsü ve kutup buzları
        bulut = _gurultu_img(R, W, H, 6, 0.58, boy_k=1.5).point(lambda p: max(0, min(210, (p - 148) * 3)))
        img = Image.composite(Image.new("RGB", (W, H), (245, 250, 255)), img, bulut)
    elif tip == "lav":
        baz = _gurultu_img(R, W, H, 6, 0.62)
        img = ImageOps.colorize(baz, (22, 10, 8), (110, 48, 28), mid=(58, 24, 16))
        catlak = _gurultu_img(R, W, H, 5, 0.65).point(lambda p: 255 if 122 <= p <= 134 else (140 if 118 <= p <= 138 else 0))
        catlak = catlak.filter(ImageFilter.GaussianBlur(0.8))
        img = Image.composite(Image.new("RGB", (W, H), (255, 145, 35)), img, catlak)
    else:
        # Kaya veya Buz: yüksek detaylı kraterler + kanyon damarları
        baz = _gurultu_img(R, W, H, 6, 0.60)
        img = ImageOps.colorize(baz, koyu, acik, mid=orta)
        d = ImageDraw.Draw(img, "RGBA")
        krater_n = 35 if tip == "buz" else 75
        for _ in range(krater_n):
            cx, cy = R.randrange(W), R.randrange(H)
            rr = R.randint(4, 24)
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(*acik, 90), fill=(*koyu, 58), width=2)
        if tip == "buz":
            for _ in range(18):
                x0, y0 = R.randrange(W), R.randrange(H)
                x1, y1 = x0 + R.randint(-90, 90), y0 + R.randint(-45, 45)
                d.line((x0, y0, x1, y1), fill=(*koyu, 95), width=2)

    tex = Texture(img.filter(ImageFilter.GaussianBlur(0.4)))
    try:
        pt = tex._texture
        pt.setup2dTexture(pt.getXSize(), pt.getYSize(), pt.getComponentType(), pt.getFormat())
        tex.apply()
        if SamplerState is not None:
            pt.setMinfilter(SamplerState.FT_linear_mipmap_linear)
            pt.setMagfilter(SamplerState.FT_linear)
            pt.setAnisotropicDegree(4)
    except Exception:
        pass
    _DOKU_CACHE[anahtar] = tex
    return tex


def halka_dokusu_uret(hex_renk):
    anahtar = ("halka", hex_renk)
    if anahtar in _DOKU_CACHE:
        return _DOKU_CACHE[anahtar]
    rgb = hex_rgb(hex_renk)
    N = 512
    R = random.Random(17)
    img = Image.new("RGBA", (N, 4))
    d = ImageDraw.Draw(img)
    for x in range(N):
        u = x / (N - 1)
        if u < 0.14 or u > 0.95 or (0.57 < u < 0.63):
            a = 0.0
        else:
            a = 0.68 + 0.22 * math.sin(u * 110.0)
        ton = 0.80 + 0.25 * math.sin(u * 65.0) + 0.08 * R.random()
        c = tuple(max(0, min(255, int(v * ton))) for v in rgb)
        d.line((x, 0, x, 3), fill=(*c, int(max(0.0, min(1.0, a)) * 220)))
    tex = Texture(img)
    _DOKU_CACHE[anahtar] = tex
    return tex


def halka_mesh(ic_r, dis_r, seg=96):
    v, t, uv = [], [], []
    for i in range(seg):
        a = 2.0 * math.pi * i / seg
        ca, sa = math.cos(a), math.sin(a)
        v.extend([Vec3(ca * ic_r, 0, sa * ic_r), Vec3(ca * dis_r, 0, sa * dis_r)])
        uv.extend([(0.0, 0.5), (1.0, 0.5)])
    for i in range(seg):
        a, b = i * 2, ((i + 1) % seg) * 2
        t.extend([(a, a + 1, b + 1), (a, b + 1, b)])
    return Mesh(vertices=v, triangles=t, uvs=uv)


def gezegen_3b_kur(ebeveyn, g_veri, yaricap, konum, sun_dir):
    """Yüksek çözünürlüklü 3B gezegen küresi + Rayleigh atmosfer halesi + isteğe bağlı halka kurar."""
    kok = Entity(parent=ebeveyn, position=konum)
    govde = Entity(
        parent=kok,
        model="sphere",
        scale=yaricap * 2.0,
        texture=gezegen_dokusu_uret(g_veri, 512),
        shader=shader_al("gezegen"),
    )
    atm_v = hex_vec3(g_veri["atm_renk"])
    ok_spec = 1.0 if g_veri["tip"] in ("dunya", "ekzo") else 0.15
    govde.setShaderInput("sun_dir", sun_dir)
    govde.setShaderInput("atm_col", atm_v)
    govde.setShaderInput("atm_guc", 0.72)
    govde.setShaderInput("okyanus_spec", ok_spec)

    # Dış atmosfer halesi (additive arka yüz)
    hale = Entity(parent=kok, model="sphere", scale=yaricap * 2.22, shader=shader_al("atm_hale"))
    hale.setShaderInput("atm_col", atm_v)
    hale.setShaderInput("atm_guc", 0.72)
    hale.setShaderInput("sun_dir", sun_dir)
    if ColorBlendAttrib is not None and CullFaceAttrib is not None:
        try:
            hale.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
            hale.setAttrib(CullFaceAttrib.make(CullFaceAttrib.MCullCounterClockwise))
            hale.setDepthWrite(False)
        except Exception:
            pass

    if g_veri.get("halka"):
        hlk = Entity(
            parent=kok,
            model=halka_mesh(yaricap * 1.38, yaricap * 2.45),
            texture=halka_dokusu_uret(g_veri["halka"]),
            rotation=(16, 0, 12),
            double_sided=True,
            unlit=True,
        )
        kok.halka = hlk
    kok.govde = govde
    kok.yaricap = yaricap
    return kok


# =====================================================================
#  3) PROSEDÜREL YÜKSEK DETAYLI 3B GEMİ AĞ YAPICISI (MESH BUILDER)
# =====================================================================
class MeshYapici:
    """Düzgün yüzey normalli, keskin ve organik uzay gemisi parçaları birleştiricisi."""

    def __init__(self):
        self.v = []
        self.n = []
        self.c = []
        self.t = []

    def ucgensel_yuz(self, p0, p1, p2, renk):
        fn = (p1 - p0).cross(p2 - p0)
        if fn.length() < 1e-8:
            return
        nv = fn.normalized()
        idx = len(self.v)
        self.v.extend([p0, p1, p2])
        self.n.extend([nv, nv, nv])
        self.c.extend([renk, renk, renk])
        self.t.append((idx, idx + 1, idx + 2))

    def dortgen(self, p0, p1, p2, p3, renk):
        self.ucgensel_yuz(p0, p1, p2, renk)
        self.ucgensel_yuz(p0, p2, p3, renk)

    def kesit_gecis(self, halka1, halka2, renk, kapak_bas=False, kapak_son=False):
        """İki kapalı çokgen kesit arasında pürüzsüz zırhlı gövde dilimi örer."""
        m = len(halka1)
        for i in range(m):
            j = (i + 1) % m
            self.dortgen(halka1[i], halka1[j], halka2[j], halka2[i], renk)
        if kapak_bas and m >= 3:
            mer = sum(halka1, Vec3(0, 0, 0)) * (1.0 / m)
            for i in range(m):
                self.ucgensel_yuz(mer, halka1[(i + 1) % m], halka1[i], renk)
        if kapak_son and m >= 3:
            mer = sum(halka2, Vec3(0, 0, 0)) * (1.0 / m)
            for i in range(m):
                self.ucgensel_yuz(mer, halka2[i], halka2[(i + 1) % m], renk)

    @staticmethod
    def sekizgen(cx, cy, cz, rx, ry):
        k = 0.72
        return [
            Vec3(cx,          cy + ry,      cz),
            Vec3(cx + rx * k, cy + ry * k,  cz),
            Vec3(cx + rx,     cy,           cz),
            Vec3(cx + rx * k, cy - ry * k,  cz),
            Vec3(cx,          cy - ry,      cz),
            Vec3(cx - rx * k, cy - ry * k,  cz),
            Vec3(cx - rx,     cy,           cz),
            Vec3(cx - rx * k, cy + ry * k,  cz),
        ]

    def kutu(self, cx, cy, cz, wx, wy, wz, renk):
        hx, hy, hz = wx * 0.5, wy * 0.5, wz * 0.5
        h1 = [Vec3(cx - hx, cy + hy, cz - hz), Vec3(cx + hx, cy + hy, cz - hz),
              Vec3(cx + hx, cy - hy, cz - hz), Vec3(cx - hx, cy - hy, cz - hz)]
        h2 = [Vec3(cx - hx, cy + hy, cz + hz), Vec3(cx + hx, cy + hy, cz + hz),
              Vec3(cx + hx, cy - hy, cz + hz), Vec3(cx - hx, cy - hy, cz + hz)]
        self.kesit_gecis(h1, h2, renk, True, True)

    def kanat(self, kok_x, kok_y, kok_z, kok_boy, kok_kalin, uc_x, uc_y, uc_z, uc_boy, uc_kalin, renk):
        """Aerodinamik hücum/firar kenarlı gerçek 3B uzay gemisi kanadı."""
        def profil(x, y, z, boy, kal):
            return [
                Vec3(x, y,             z + boy * 0.52),   # keskin hücum kenarı
                Vec3(x, y + kal * 0.5, z + boy * 0.08),   # üst sırt
                Vec3(x, y,             z - boy * 0.48),   # keskin firar kenarı
                Vec3(x, y - kal * 0.5, z + boy * 0.08),   # alt sırt
            ]
        p_kok = profil(kok_x, kok_y, kok_z, kok_boy, kok_kalin)
        p_uc = profil(uc_x, uc_y, uc_z, uc_boy, uc_kalin)
        if uc_x >= kok_x:
            self.kesit_gecis(p_kok, p_uc, renk, kapak_bas=False, kapak_son=True)
        else:
            self.kesit_gecis(p_uc, p_kok, renk, kapak_bas=True, kapak_son=False)

    def silindir_z(self, cx, cy, z0, z1, r0, r1, renk, seg=10, kapak0=True, kapak1=True):
        h0, h1 = [], []
        for i in range(seg):
            a = 2.0 * math.pi * i / seg
            ca, sa = math.cos(a), math.sin(a)
            h0.append(Vec3(cx + ca * r0, cy + sa * r0, z0))
            h1.append(Vec3(cx + ca * r1, cy + sa * r1, z1))
        self.kesit_gecis(h0, h1, renk, kapak0, kapak1)

    def veri_al(self):
        return (list(self.v), list(self.n), list(self.c), list(self.t))

    def mesh_olustur(self):
        return Mesh(vertices=list(self.v), normals=list(self.n), colors=list(self.c), triangles=list(self.t))


def _veri_mesh(veri):
    v, n, c, t = veri
    return Mesh(vertices=list(v), normals=list(n), colors=list(c), triangles=list(t))


# =====================================================================
#  4) OYUNCU SAVAŞ & KARGO KRUVAZÖRÜ — GELİŞTİRİCİ: SILA NUR ÇETİNOL
#  NASIL ÇALIŞIR?:
#    - Çok kademeli sekizgen kesitlerden ana zırhlı gövdeyi, kanat uçlarındaki çift
#      plazma lazer toplarını, kanat altı güdümlü füze podlarını ve 3'lü iyon motorunu kurar.
#    - Gövde altına altın zırhlı Galaktik Kargo Konteynerini (kargo_ent), kalkıştan sonra
#      katlanıp inişte açılan 3'lü iniş takımını (inis_kok), enerji kalkanı kubbesini ve
#      atmosfere girişte parlayan parabolik Re-entry Plazma Şok Kalkanını (reentry_ent) bağlar.
# =====================================================================
def oyuncu_gemisi_kur(ebeveyn, sun_dir):
    """Oyuncunun 30 bölüm boyunca kargoyu taşıyıp koruduğu ağır silahlı 3B eskort kruvazörü."""
    kok = Entity(parent=ebeveyn)
    m = MeshYapici()

    c_govde = Color(0.76, 0.82, 0.90, 1.0)      # metalik titanyum beyaz-gri
    c_koyu = Color(0.18, 0.23, 0.32, 1.0)       # koyu zırh şasi
    c_mavi = Color(0.14, 0.54, 0.92, 1.0)       # filo mavi şeridi
    c_kokpit = Color(0.22, 0.90, 1.00, 0.65)    # emissive turkuaz kanopi (a < 0.85 -> parlak)
    c_enerji = Color(0.15, 0.95, 0.92, 0.60)    # emissive enerji hattı

    # Çok kademeli sekizgen ana gövde (z = -2.4 arka motorlardan z = +3.3 sivri buruna)
    k0 = m.sekizgen(0, 0.02, -2.35, 0.78, 0.42)
    k1 = m.sekizgen(0, 0.04, -1.10, 0.95, 0.52)
    k2 = m.sekizgen(0, 0.04,  0.65, 0.76, 0.44)
    k3 = m.sekizgen(0, -0.02, 2.15, 0.40, 0.24)
    k4 = m.sekizgen(0, -0.06, 3.25, 0.06, 0.05)
    m.kesit_gecis(k0, k1, c_koyu, kapak_bas=True)
    m.kesit_gecis(k1, k2, c_govde)
    m.kesit_gecis(k2, k3, c_govde)
    m.kesit_gecis(k3, k4, c_mavi, kapak_son=True)

    # Kokpit kanopisi (üst parlayan kubbe)
    c0 = m.sekizgen(0, 0.32, -0.15, 0.32, 0.16)
    c1 = m.sekizgen(0, 0.38,  0.65, 0.36, 0.24)
    c2 = m.sekizgen(0, 0.20,  1.65, 0.16, 0.10)
    m.kesit_gecis(c0, c1, c_kokpit, kapak_bas=True)
    m.kesit_gecis(c1, c2, c_kokpit, kapak_son=True)

    # Üst sırt omurgası ve enerji şeritleri
    m.kutu(0, 0.48, -1.35, 0.24, 0.22, 1.50, c_mavi)
    m.kutu(0, 0.60, -1.40, 0.08, 0.05, 1.35, c_enerji)

    # Çift süpürme açılı ana kanat + dikey wingletler + çift plazma topu + füze podları
    for s in (-1.0, 1.0):
        m.kanat(s * 0.72, 0.0, -0.45, 2.25, 0.20,
                s * 3.15, -0.12, -1.15, 0.95, 0.08, c_govde)
        m.kanat(s * 0.85, 0.06, -0.30, 1.45, 0.23,
                s * 2.20, -0.04, -0.85, 0.75, 0.11, c_mavi)
        # Dikey winglet (kanat ucu dengeleyici)
        m.kanat(s * 3.05, -0.10, -1.15, 0.92, 0.08,
                s * 3.28,  0.58, -1.48, 0.48, 0.05, c_mavi)
        # Ağır plazma lazer topu namlusu
        m.silindir_z(s * 2.55, -0.16, -0.75, 1.55, 0.11, 0.07, c_koyu, seg=8)
        m.silindir_z(s * 2.55, -0.16,  1.55, 1.82, 0.065, 0.05, c_enerji, seg=8)
        # Kanat altı güdümlü füze podu
        m.silindir_z(s * 1.65, -0.24, -0.85, 0.55, 0.16, 0.14, c_koyu, seg=8)

    # 3'lü Arka İyon Motor Nozülleri
    for mx, my, mr in ((0.0, 0.06, 0.30), (-0.54, 0.0, 0.22), (0.54, 0.0, 0.22)):
        m.silindir_z(mx, my, -2.72, -2.30, mr * 1.12, mr * 0.92, c_koyu, seg=10)
        m.silindir_z(mx, my, -2.74, -2.68, mr * 0.85, mr * 0.85, c_enerji, seg=10)

    govde_ent = Entity(parent=kok, model=m.mesh_olustur(), shader=shader_al("gemi"), double_sided=True)
    govde_ent.setShaderInput("sun_dir", sun_dir)
    govde_ent.setShaderInput("hit_flash", 0.0)

    # ---- GÖVDE ALTI ZIRHLI GALAKTİK KARGO KONTEYNERİ ----
    mk = MeshYapici()
    c_altin = Color(0.96, 0.74, 0.22, 1.0)
    c_kargo_enerji = Color(0.25, 0.98, 0.82, 0.55)
    kh0 = mk.sekizgen(0, 0, -1.15, 0.50, 0.32)
    kh1 = mk.sekizgen(0, 0,  0.95, 0.50, 0.32)
    mk.kesit_gecis(kh0, kh1, c_altin, True, True)
    for kz in (-0.65, 0.0, 0.65):
        mk.kutu(0, 0, kz, 1.06, 0.68, 0.14, c_koyu)
        mk.kutu(0, -0.34, kz, 0.62, 0.06, 0.10, c_kargo_enerji)
    kargo_ent = Entity(parent=kok, model=mk.mesh_olustur(), position=(0, -0.52, -0.10), shader=shader_al("gemi"), double_sided=True)
    kargo_ent.setShaderInput("sun_dir", sun_dir)
    kargo_ent.setShaderInput("hit_flash", 0.0)

    # ---- AÇILIR-KAPANIR 3'LÜ İNİŞ TAKIMI (Kalkışta katlanır, inişte açılır!) ----
    inis_kok = Entity(parent=kok)
    mt = MeshYapici()
    for lx, lz in ((0.0, 1.45), (-1.15, -0.85), (1.15, -0.85)):
        mt.kutu(lx, -0.62, lz, 0.10, 0.68, 0.12, c_koyu)
        mt.kutu(lx, -0.96, lz + 0.05, 0.32, 0.08, 0.48, c_govde)
    inis_ent = Entity(parent=inis_kok, model=mt.mesh_olustur(), shader=shader_al("gemi"), double_sided=True)
    inis_ent.setShaderInput("sun_dir", sun_dir)
    inis_ent.setShaderInput("hit_flash", 0.0)

    # ---- 3'LÜ CANLI PLAZMA MOTOR ALEVi ----
    alevler = []
    for mx, my, mr in ((0.0, 0.06, 0.27), (-0.54, 0.0, 0.19), (0.54, 0.0, 0.19)):
        am = MeshYapici()
        am.silindir_z(0, 0, -1.8, 0.0, 0.01, mr, Color(0.25, 0.85, 1.0, 0.85), seg=8, kapak0=False, kapak1=False)
        ae = Entity(parent=kok, model=am.mesh_olustur(), position=(mx, my, -2.72),
                    color=Color(0.32, 0.88, 1.0, 0.85), unlit=True)
        alevler.append(ae)

    # ---- ENERJİ KALKANI KUBBESİ ----
    kalkan_ent = Entity(parent=kok, model="sphere", scale=(7.2, 2.8, 7.0),
                        shader=shader_al("kalkan"), double_sided=True, enabled=False)
    kalkan_ent.setShaderInput("kalkan_col", Vec3(0.18, 0.78, 1.0))
    kalkan_ent.setShaderInput("yogunluk", 0.0)
    kalkan_ent.setShaderInput("zaman", 0.0)

    # ---- ATMOSFERE ATEŞLİ GİRİŞ (RE-ENTRY PLASMA BOW SHOCK) ŞOK KALKANI ----
    rm = MeshYapici()
    rh_uc = rm.sekizgen(0, -0.05, 3.65, 0.25, 0.18)
    rh0 = rm.sekizgen(0, -0.05, 3.10, 1.35, 0.85)
    rh1 = rm.sekizgen(0, -0.05, 1.25, 2.85, 1.45)
    rh2 = rm.sekizgen(0, -0.05, -2.20, 3.85, 1.95)
    rm.kesit_gecis(rh_uc, rh0, Color(1.0, 0.96, 0.82, 0.95), kapak_bas=True)
    rm.kesit_gecis(rh0, rh1, Color(1.0, 0.58, 0.16, 0.75))
    rm.kesit_gecis(rh1, rh2, Color(1.0, 0.24, 0.04, 0.35), kapak_son=False)
    reentry_ent = Entity(parent=kok, model=rm.mesh_olustur(), shader=shader_al("kalkan"),
                         double_sided=True, enabled=False)
    reentry_ent.setShaderInput("kalkan_col", Vec3(1.0, 0.52, 0.12))
    reentry_ent.setShaderInput("yogunluk", 0.0)
    reentry_ent.setShaderInput("zaman", 0.0)
    if ColorBlendAttrib is not None:
        try:
            reentry_ent.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OSrcAlpha, ColorBlendAttrib.OOne))
            reentry_ent.setDepthWrite(False)
        except Exception:
            pass

    kok.govde_ent = govde_ent
    kok.kargo_ent = kargo_ent
    kok.inis_kok = inis_kok
    kok.alevler = alevler
    kok.kalkan_ent = kalkan_ent
    kok.reentry_ent = reentry_ent
    return kok


# =====================================================================
#  5) 5 FARKLI 3B DÜŞMAN SAVAŞ GEMİSİ SINIFI — GELİŞTİRİCİ: SILA NUR ÇETİNOL
#  NASIL ÇALIŞIR?:
#    - Performans için her düşman sınıfının (scout, interceptor, bomber, cruiser, boss)
#      köşe/normal/renk verisini bir kez hesaplayıp _DUSMAN_VERI_CACHE sözlüğünde önbelleğe
#      alır; sahnede yeni düşman doğarken her Entity'ye ayrı Mesh örneği bağlar.
# =====================================================================
_DUSMAN_VERI_CACHE = {}


def _dusman_mesh_verisi(tip):
    if tip in _DUSMAN_VERI_CACHE:
        return _DUSMAN_VERI_CACHE[tip]

    m = MeshYapici()
    c_antrasit = Color(0.16, 0.17, 0.22, 1.0)
    c_zirh = Color(0.32, 0.34, 0.40, 1.0)
    c_kizil = Color(0.84, 0.16, 0.20, 1.0)
    c_turuncu = Color(0.92, 0.42, 0.12, 1.0)
    c_mor = Color(0.48, 0.20, 0.78, 1.0)
    c_cekirdek = Color(1.0, 0.22, 0.18, 0.55)   # emissive kızıl
    c_mor_isik = Color(0.75, 0.32, 1.0, 0.55)   # emissive plazma

    if tip == "scout":
        # Hızlı Çift Bıçak-Kanatlı İzci Avcı
        m.silindir_z(0, 0, -1.2, 1.4, 0.45, 0.12, c_antrasit, seg=8)
        m.silindir_z(0, 0.12, 0.1, 0.85, 0.24, 0.10, c_cekirdek, seg=8)
        for s in (-1.0, 1.0):
            m.kanat(s * 0.38, 0, -0.1, 1.2, 0.12, s * 1.85, 0, 0.35, 0.8, 0.06, c_kizil)
            m.kutu(s * 1.88, 0, 0.25, 0.10, 1.65, 1.85, c_antrasit)
            m.kutu(s * 1.92, 0, 0.25, 0.04, 1.35, 0.18, c_cekirdek)

    elif tip == "interceptor":
        # İleri Ok-Kanatlı (Forward-Swept) Yüksek Hızlı Önleyici
        k0 = m.sekizgen(0, 0, -1.8, 0.46, 0.30)
        k1 = m.sekizgen(0, 0,  0.4, 0.52, 0.34)
        k2 = m.sekizgen(0, 0,  2.5, 0.06, 0.05)
        m.kesit_gecis(k0, k1, c_antrasit, kapak_bas=True)
        m.kesit_gecis(k1, k2, c_kizil, kapak_son=True)
        m.kutu(0, 0.24, 0.45, 0.26, 0.16, 0.95, c_cekirdek)
        for s in (-1.0, 1.0):
            # İleri doğru uzanan bıçak kanatlar
            m.kanat(s * 0.45, 0, -0.75, 1.45, 0.14, s * 2.45, -0.08, 1.35, 0.55, 0.06, c_zirh)
            m.silindir_z(s * 2.40, -0.08, 0.65, 2.20, 0.08, 0.05, c_cekirdek, seg=6)

    elif tip == "bomber":
        # Çift Gövdeli Ağır Torpido / Füze Bombardıman Gemisi
        for s in (-0.85, 0.85):
            m.silindir_z(s, 0, -2.0, 1.8, 0.48, 0.28, c_zirh, seg=8)
            m.silindir_z(s, 0,  1.8, 2.3, 0.28, 0.14, c_turuncu, seg=8)
            m.silindir_z(s, 0, -2.25, -1.95, 0.36, 0.36, c_cekirdek, seg=8)
        m.kutu(0, 0.12, -0.1, 1.75, 0.44, 1.85, c_antrasit)
        m.kutu(0, -0.28, 0.2, 0.85, 0.38, 1.65, c_turuncu)
        m.silindir_z(0, -0.32, 1.0, 1.95, 0.20, 0.16, c_cekirdek, seg=8)
        for s in (-1.0, 1.0):
            m.kanat(s * 1.25, 0.05, -0.3, 1.6, 0.18, s * 2.85, -0.20, -0.9, 0.85, 0.08, c_antrasit)

    elif tip == "cruiser":
        # Kama Formlu Kalkanlı Ağır Kruvazör
        h0 = m.sekizgen(0, 0, -3.4, 1.55, 0.72)
        h1 = m.sekizgen(0, 0,  0.2, 1.25, 0.58)
        h2 = m.sekizgen(0, 0,  3.8, 0.18, 0.12)
        m.kesit_gecis(h0, h1, c_antrasit, kapak_bas=True)
        m.kesit_gecis(h1, h2, c_zirh, kapak_son=True)
        # Komuta köprüsü ve enerji reaktörü
        m.kutu(0, 0.75, -1.4, 0.95, 0.55, 1.55, c_mor)
        m.kutu(0, 1.08, -1.4, 1.45, 0.24, 0.65, c_zirh)
        m.kutu(0, 1.10, -1.05, 0.95, 0.12, 0.12, c_mor_isik)
        for s in (-1.0, 1.0):
            m.kanat(s * 1.25, 0, -1.2, 3.2, 0.26, s * 2.95, -0.15, -2.4, 1.4, 0.10, c_mor)
            m.kutu(s * 0.75, 0.52, 0.6, 0.34, 0.24, 0.75, c_mor_isik)
            m.silindir_z(s * 0.85, 0, -3.75, -3.35, 0.38, 0.34, c_mor_isik, seg=8)

    else:
        # "boss": Devasa Amiral Dreadnought Savaş Gemisi
        h0 = m.sekizgen(0, 0, -6.5, 3.2, 1.45)
        h1 = m.sekizgen(0, 0, -1.0, 2.8, 1.25)
        h2 = m.sekizgen(0, 0,  4.5, 1.2, 0.62)
        h3 = m.sekizgen(0, 0,  7.6, 0.22, 0.14)
        m.kesit_gecis(h0, h1, c_antrasit, kapak_bas=True)
        m.kesit_gecis(h1, h2, c_zirh)
        m.kesit_gecis(h2, h3, c_kizil, kapak_son=True)
        # Komuta kalesi + merkez plazma çekirdeği
        m.kutu(0, 1.55, -2.4, 1.9, 1.1, 2.8, c_antrasit)
        m.kutu(0, 2.25, -2.4, 2.9, 0.48, 1.1, c_kizil)
        m.kutu(0, 2.28, -1.82, 2.1, 0.22, 0.15, c_cekirdek)
        m.silindir_z(0, -0.35, -0.5, 2.8, 0.72, 0.55, c_cekirdek, seg=10)
        for s in (-1.0, 1.0):
            m.kanat(s * 2.4, 0.1, -1.8, 5.8, 0.48, s * 6.4, -0.3, -4.2, 2.4, 0.18, c_kizil)
            m.kanat(s * 2.1, 0.3,  1.6, 3.4, 0.32, s * 4.5,  0.2,  0.2, 1.5, 0.12, c_zirh)
            for tz in (-2.8, 0.2, 2.8):
                m.kutu(s * 1.45, 0.95, tz, 0.62, 0.45, 0.95, c_antrasit)
                m.silindir_z(s * 1.45, 1.05, tz + 0.3, tz + 1.4, 0.14, 0.10, c_cekirdek, seg=6)
            for my_o in (-0.4, 0.4):
                m.silindir_z(s * 1.5, my_o, -7.1, -6.4, 0.55, 0.48, c_cekirdek, seg=10)

    veri = m.veri_al()
    _DUSMAN_VERI_CACHE[tip] = veri
    return veri


def dusman_gemisi_kur(ebeveyn, tip, sun_dir):
    kok = Entity(parent=ebeveyn)
    govde = Entity(parent=kok, model=_veri_mesh(_dusman_mesh_verisi(tip)), shader=shader_al("gemi"), double_sided=True)
    govde.setShaderInput("sun_dir", sun_dir)
    govde.setShaderInput("hit_flash", 0.0)
    kok.govde_ent = govde

    kok.kalkan_ent = None
    if tip in ("cruiser", "boss"):
        sc = (14.5, 6.2, 16.5) if tip == "boss" else (6.6, 3.0, 8.2)
        ke = Entity(parent=kok, model="sphere", scale=sc, shader=shader_al("kalkan"), double_sided=True)
        ke.setShaderInput("kalkan_col", Vec3(0.75, 0.28, 1.0) if tip == "cruiser" else Vec3(1.0, 0.25, 0.32))
        ke.setShaderInput("yogunluk", 0.55)
        ke.setShaderInput("zaman", 0.0)
        kok.kalkan_ent = ke
    return kok


# =====================================================================
#  6) 3B ASTEROİT VE GEZEGEN YÜZEYİ FIRLATMA / İNİŞ ÜSSÜ (SPACEPORT)
# =====================================================================
_ASTEROIT_VARYANTLAR = []


def asteroit_kur(ebeveyn, olcek, sun_dir, varyant=0):
    if not _ASTEROIT_VARYANTLAR:
        for s_i in range(4):
            R = random.Random(301 + s_i * 47)
            m = MeshYapici()
            en, boy = 9, 12
            pts = []
            f1, f2, f3 = R.uniform(0, 6), R.uniform(0, 6), R.uniform(0, 6)
            for i in range(en + 1):
                th = math.pi * i / en
                st, ct = math.sin(th), math.cos(th)
                halka = []
                for j in range(boy):
                    ph = 2.0 * math.pi * j / boy
                    nx, ny, nz = st * math.cos(ph), ct, st * math.sin(ph)
                    r = 1.0 + 0.24 * math.sin(nx * 2.8 + f1) * math.cos(nz * 2.6 + f2) + 0.14 * math.sin(ny * 3.4 + f3)
                    halka.append(Vec3(nx * r, ny * r * 0.82, nz * r))
                pts.append(halka)
            c_kaya = Color(0.38, 0.35, 0.32, 1.0)
            for i in range(en):
                m.kesit_gecis(pts[i], pts[i + 1], c_kaya)
            _ASTEROIT_VARYANTLAR.append(m.veri_al())

    veri = _ASTEROIT_VARYANTLAR[varyant % len(_ASTEROIT_VARYANTLAR)]
    e = Entity(parent=ebeveyn, model=_veri_mesh(veri), scale=olcek, shader=shader_al("gemi"))
    e.setShaderInput("sun_dir", sun_dir)
    e.setShaderInput("hit_flash", 0.0)
    return e


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Sıla Nur Çetinol | KATMAN: Frontend (3B Uzay Limanı ve Gezegen Yüzeyi)]
# KOD BLOĞU : uzay_ussu_ve_yuzey_kur(ebeveyn, g_veri, sun_dir)
# NASIL ÇALIŞIR?:
#   - Merkezde 65m yarıçaplı düz uzay limanı ovası, çevresinde ise gezegenin kendi zemin
#     renginde yükselen sıradağlar içeren 1100x1100m 3B arazi ağı oluşturur.
#   - Merkezine ışıklı sekizgen fırlatma/iniş pistini, yaklaşma kılavuz lambalarını,
#     4 köşe kargo vinç kulesini, komuta hangarı binasını ve geminin içinden geçeceği
#     18 adet yüksek irtifa 3B bulut katmanını yerleştirir.
# -----------------------------------------------------------------------------
def uzay_ussu_ve_yuzey_kur(ebeveyn, g_veri, sun_dir):
    """Kalkış ve iniş sekansları için 3B gezegen yüzeyi, ufuk sıradağları, fırlatma/iniş pisti ve bulut katmanı."""
    kok = Entity(parent=ebeveyn)
    zr, zg, zb = g_veri["zemin"]
    c_ova = Color(zr, zg, zb, 1.0)
    c_dag = Color(min(1.0, zr * 1.25 + 0.06), min(1.0, zg * 1.22 + 0.06), min(1.0, zb * 1.20 + 0.06), 1.0)

    # 1) Geniş 3B Gezegen Yüzeyi (Merkez üs düzlüğü + uzakta yükselen sıradağlar)
    ma = MeshYapici()
    izgara = 28
    boyut = 1100.0
    adim = boyut / izgara
    bas = -boyut * 0.5
    R = random.Random(sum(map(ord, g_veri["ad"])) + 55)
    faz1, faz2 = R.uniform(0, 6.28), R.uniform(0, 6.28)

    def yuk_fn(x, z):
        d = math.hypot(x, z)
        # Merkez 65m tamamen düz uzay limanı ovası; uzakta gerçekçi sıradağlar
        maske = max(0.0, min(1.0, (d - 65.0) / 115.0))
        maske = maske * maske * (3.0 - 2.0 * maske)
        sirt = abs(math.sin(x * 0.011 + faz1) * math.cos(z * 0.010 + faz2))
        sirt2 = math.sin(x * 0.026 + z * 0.021 + faz2) * 0.5 + 0.5
        return maske * (sirt * sirt * 58.0 + sirt2 * 12.0 - 4.0)

    grid = []
    for iz in range(izgara + 1):
        satir = []
        z = bas + iz * adim
        for ix in range(izgara + 1):
            x = bas + ix * adim
            satir.append(Vec3(x, yuk_fn(x, z), z))
        grid.append(satir)

    for iz in range(izgara):
        for ix in range(izgara):
            p00, p10 = grid[iz][ix], grid[iz][ix + 1]
            p01, p11 = grid[iz + 1][ix], grid[iz + 1][ix + 1]
            ort_y = (p00.y + p10.y + p01.y + p11.y) * 0.25
            renk = c_dag if ort_y > 16.0 else c_ova
            ma.dortgen(p00, p10, p11, p01, renk)

    arazi = Entity(parent=kok, model=ma.mesh_olustur(), shader=shader_al("arazi"), double_sided=True)
    arazi.setShaderInput("sun_dir", sun_dir)
    arazi.setShaderInput("fog_col", Vec3(*g_veri["ufuk"]))
    arazi.setShaderInput("gorunurluk", 1.0)

    # 2) 3B Fırlatma & İniş Üssü (Sekizgen Platform, Kuleler, Pist Işıkları, Komuta Kubbesi)
    mu = MeshYapici()
    c_beton = Color(0.24, 0.27, 0.33, 1.0)
    c_celik = Color(0.46, 0.50, 0.58, 1.0)
    c_sari = Color(0.95, 0.72, 0.18, 1.0)
    c_pist_isik = Color(0.18, 0.98, 0.78, 0.55)  # emissive pist kılavuz ışığı
    c_kule_isik = Color(1.0, 0.32, 0.20, 0.55)   # emissive kule ikaz lambası

    # Ana sekizgen iniş pisti
    p_alt = mu.sekizgen(0, 0, 0, 22.0, 22.0)
    p_ust = mu.sekizgen(0, 0, 0, 19.5, 19.5)
    # Sekizgeni yatay düzleme (XZ) çevir
    p_alt_xz = [Vec3(p.x, -0.5, p.y) for p in p_alt]
    p_ust_xz = [Vec3(p.x,  1.2, p.y) for p in p_ust]
    mu.kesit_gecis(p_alt_xz, p_ust_xz, c_beton, kapak_bas=False, kapak_son=True)

    # Pist H-halkası ve yaklaşma ışıkları
    for a_i in range(12):
        ang = 2.0 * math.pi * a_i / 12.0
        lx, lz = math.cos(ang) * 14.5, math.sin(ang) * 14.5
        mu.kutu(lx, 1.32, lz, 1.2, 0.22, 1.2, c_pist_isik)
    for k_i in range(6):
        mu.kutu(-6.0, 1.28, -28.0 - k_i * 7.5, 0.9, 0.35, 1.6, c_pist_isik)
        mu.kutu( 6.0, 1.28, -28.0 - k_i * 7.5, 0.9, 0.35, 1.6, c_pist_isik)
        if k_i < 5:
            mu.kutu(0.0, 0.4, -22.0 - k_i * 8.0, 13.5, 0.8, 7.5, c_beton)

    # 4 Köşe Fırlatma / Kargo Vinç Kulesi
    for kx, kz in ((-16.0, -14.0), (16.0, -14.0), (-16.0, 14.0), (16.0, 14.0)):
        mu.kutu(kx, 9.5, kz, 2.2, 17.0, 2.2, c_celik)
        mu.kutu(kx * 0.82, 15.5, kz, 4.8, 1.1, 1.4, c_sari)
        mu.kutu(kx, 18.4, kz, 0.9, 0.9, 0.9, c_kule_isik)

    # Yan Komuta Tesisi ve Kargo Hangarı
    mu.kutu(34.0, 5.5, 8.0, 16.0, 11.0, 22.0, c_beton)
    mu.kutu(34.0, 12.5, 8.0, 9.0, 4.5, 9.0, c_celik)
    mu.kutu(25.8, 7.0, 8.0, 0.4, 2.6, 14.0, c_pist_isik)

    us_ent = Entity(parent=kok, model=mu.mesh_olustur(), shader=shader_al("gemi"), double_sided=True)
    us_ent.setShaderInput("sun_dir", sun_dir)
    us_ent.setShaderInput("hit_flash", 0.0)

    # 3) Atmosferik 3B Bulut Tabakaları (kalkışta ve inişte içinden geçilir!)
    bulutlar = []
    uf_r, uf_g, uf_b = g_veri["ufuk"]
    bulut_renk = Color(min(1.0, uf_r * 0.5 + 0.5), min(1.0, uf_g * 0.5 + 0.5), min(1.0, uf_b * 0.5 + 0.5), 0.24)
    for b_i in range(18):
        ang = b_i * 0.9 + R.uniform(-0.3, 0.3)
        rad = R.uniform(18.0, 190.0)
        by = R.uniform(95.0, 235.0)
        bx = math.cos(ang) * rad
        bz = math.sin(ang) * rad + 45.0
        be = Entity(
            parent=kok, model="sphere",
            position=(bx, by, bz),
            scale=(R.uniform(42, 95), R.uniform(8, 16), R.uniform(42, 95)),
            color=bulut_renk,
            unlit=True,
        )
        bulutlar.append(be)

    kok.arazi = arazi
    kok.us_ent = us_ent
    kok.bulutlar = bulutlar
    return kok
