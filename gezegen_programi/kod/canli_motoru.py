"""120 Türlük Modüler Organik 3B Canlı Morfolojisi ve Gerçek Fizik Motoru.

12 Temel Vücut Planı (Bauplan) x 10 Ekolojik Niş/DNA Modifikatörü = 120 Benzersiz 3B Tür:
  1. tetrapod   : 4 eklemli bacak (diyagonal trot/gallop) + boyun/kafa + kuyruk
  2. biped      : 2 güçlü koşucu arka bacak + raptor gövde + 2 ön pençe kol + denge kuyruğu
  3. hexapod    : 6 bacaklı (tripod yürüyüş) + segmentli toraks
  4. octopod    : 8 yayvan bacaklı alçak zırhlı yüksek-g uzmanı
  5. serpentine : Bacaksız 6 bağımsız eklemli halka -> gerçek sinüzoidal S-dalgası kıvrılması
  6. aeromanta  : 2 geniş kavisli çırpan kanat + 2 eklemli uzun kuyruk + aerodinamik yatış (bank)
  7. quadwing   : Ön ve arka ters fazda çırpan 4 bağımsız organik kanat
  8. aerostat   : Gaz keseli kaldırma kubbesi + altında salınan 5 eklemli dokunaç (tentakül)
  9. cephalopod : Dik organik manto-kafa + zeminde yaylanan 6 kıvrımlı dokunaç kol
  10. radial    : 5'li radyal simetrili merkezi kubbe + 5 eklemli yıldız kol
  11. aquatic   : Yüzgeçli balina/leviathan + dalgalanan kuyruk + yerçekimli sudan sıçrama (breach)
  12. sentient  : Gezegene uyarlı organik 2 kollu/2 bacaklı zeki yerli uygarlık NPC'si

Her türün DNA'sı (boyut, sırt: yelken/dikenli/kristal/plakalı/ışıklı/hörgüçlü,
baş: boynuz/çene/ibik/fener/siklop/çokgöz/gaga/anten/taç, kuyruk: uzun/kamçı/topuz/yelpaze/çatallı)
3B mesh üzerine gerçekten inşa edilir -> 120 türün tamamı görsel ve fiziksel olarak ayırt edilir.
"""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : canli_motoru.py — 120 Tür Prosedürel 3B Canlı Morfolojisi ve Fizik Motoru
# GELİŞTİRİCİ: Elif Özen (Yeni Gezegen Oluşturma & Biyosfer Simülasyonu Sorumlusu)
# KATMAN     : Frontend (3B Organik Mesh & GLSL Gölgelendirici) + Fizik Controller
#
# BU DOSYA NASIL ÇALIŞIR?:
#   1) Hiçbir harici 3B model (.obj/.gltf) veya yapay zekâ ağırlık dosyası indirmeden,
#      elipsoid, kapsül ve aerodinamik kanat kesitlerini matematiksel olarak birleştirip
#      12 farklı hayvan iskeletini ve DNA organlarını (boynuz, sırt yelkeni, fener,
#      kristal sırt, topuz kuyruk vb.) çalışma anında inşa eder.
#   2) FS_ORGANIK gölgelendiricisiyle canlı derisine prosedürel benek/pul dokusu,
#      Subsurface Scattering (deri altı ışık saçılımı) ve gece parlayan biyolüminesans verir.
#   3) Her karede gezegenin gerçek yerçekimi ivmesini (g), arazi eğimini (pitch/roll),
#      canlılar arası çarpışma önleme kuvvetini (Boids Separation) ve eklem yürüyüş/uçuş
#      fazlarını hesaplayarak robotik olmayan gerçekçi organik hareket üretir.
# =============================================================================
import math

from ursina import Entity, Mesh, Shader, Vec3, destroy
from ursina.color import Color


# -----------------------------------------------------------------------------
# [GELİŞTİRİCİ: Elif Özen | KATMAN: Frontend (GLSL Organik Deri Gölgelendiricisi)]
# KOD BLOĞU : VS_ORGANIK ve FS_ORGANIK
# NASIL ÇALIŞIR?:
#   - Canlıların plastik/robot gibi görünmesini önlemek için köşe rengi üzerine
#     2 ölçekli 2B Value Noise (vn2) deri deseni işler.
#   - Wrap Diffuse (yumuşak sarma ışık) ve SSS (Subsurface Scattering: ışığın ince
#     organik dokudan süzülmesi) denklemlerini uygular; biyolüminesans türlerde
#     gece katsayısına (gece_k) bağlı kendinden ışıma (emit) üretir.
# -----------------------------------------------------------------------------
VS_ORGANIK = """#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec3 lp;
out vec3 ln;
out vec3 vn;
out vec3 vv;
out vec4 vcol;
out float dist_v;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    lp = p3d_Vertex.xyz;
    ln = normalize(p3d_Normal);
    vn = normalize(mat3(p3d_ModelViewMatrix) * p3d_Normal);
    vv = (p3d_ModelViewMatrix * p3d_Vertex).xyz;
    vcol = p3d_Color;
    dist_v = length(vv);
}"""

FS_ORGANIK = """#version 140
uniform vec3 sun_dir;
uniform vec3 sun_col;
uniform vec3 amb_col;
uniform vec3 fog_col;
uniform float fog_near;
uniform float fog_far;
uniform float gece_k;
uniform mat4 p3d_ViewMatrix;
in vec3 lp;
in vec3 ln;
in vec3 vn;
in vec3 vv;
in vec4 vcol;
in float dist_v;
out vec4 fragColor;

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float vn2(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x),
               mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}
vec3 aces(vec3 x) {
    x *= 0.90;
    vec3 c = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
    return pow(c, vec3(1.0 / 2.2));
}
void main() {
    vec3 N = normalize(ln);
    vec3 L = normalize(sun_dir);
    vec3 Nv = normalize(vn);
    vec3 Vv = normalize(-vv);
    vec3 Lv = normalize(mat3(p3d_ViewMatrix) * L);

    float desen = vn2(lp.xz * 5.0 + lp.y * 4.2) * 0.62 + vn2(lp.xy * 12.0 + lp.z * 10.0) * 0.38;
    vec3 alb = vcol.rgb * (0.82 + 0.32 * desen);

    float biyo_m = step(0.94, vcol.r) * step(0.88, vcol.g) * step(vcol.b, 0.80);
    vec3 emit = alb * biyo_m * (0.65 + 1.20 * gece_k);

    float ndl_raw = dot(N, L);
    float wrap_diff = clamp((ndl_raw + 0.28) / 1.28, 0.0, 1.0);
    float sss = pow(clamp(dot(-Lv, Vv), 0.0, 1.0), 3.0) * 0.24 + clamp(-ndl_raw, 0.0, 1.0) * 0.10;
    float hemi = 0.5 + 0.5 * N.y;
    float fres = pow(1.0 - max(dot(Nv, Vv), 0.0), 3.4);
    float spec = pow(max(dot(Nv, normalize(Lv + Vv)), 0.0), 32.0);

    vec3 lit = alb * (amb_col * (0.58 + 0.42 * hemi) + sun_col * wrap_diff * 1.18)
             + alb * sun_col * sss * 0.50
             + (amb_col + sun_col * 0.30) * fres * 0.22
             + sun_col * spec * 0.14
             + emit;

    float fog = clamp((dist_v - fog_near) / max(fog_far - fog_near, 1.0), 0.0, 1.0);
    fog = fog * fog * (3.0 - 2.0 * fog);
    fragColor = vec4(mix(aces(lit), fog_col, fog), 1.0);
}"""

_ORG_SHADER = None


# Açıklama: Canlılarda kullanılan gölgelendiriciyi hazırlar
def _organik_shader():
    global _ORG_SHADER
    if _ORG_SHADER is None:
        _ORG_SHADER = Shader(language=Shader.GLSL, vertex=VS_ORGANIK, fragment=FS_ORGANIK)
    return _ORG_SHADER


# Açıklama: İki rengi belirli oranda karıştırır
def _karistir(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return Color(c1[0] + (c2[0] - c1[0]) * t, c1[1] + (c2[1] - c1[1]) * t, c1[2] + (c2[2] - c1[2]) * t, 1.0)


# Açıklama: Modele elipsoit (gövde/baş) parçası ekler
def _elipsoid_ekle(verts, norms, cols, tris, cx, cy, cz, rx, ry, rz, c_alt, c_ust=None, u_seg=11, v_seg=7, kambur=0.0):
    c_ust = c_ust or c_alt
    bas = len(verts)
    for iv in range(v_seg + 1):
        phi = -math.pi * 0.5 + math.pi * (iv / v_seg)
        cp, sp = math.cos(phi), math.sin(phi)
        renk = _karistir(c_alt, c_ust, 0.5 + 0.5 * sp)
        for iu in range(u_seg + 1):
            th = 2.0 * math.pi * (iu / u_seg)
            ct, st = math.cos(th), math.sin(th)
            nx, ny, nz = cp * ct, sp, cp * st
            y_ek = kambur * (1.0 - nz * nz) * max(0.0, ny)
            verts.append(Vec3(cx + nx * rx, cy + ny * ry + y_ek, cz + nz * rz))
            norms.append(Vec3(nx / max(rx, 0.01), ny / max(ry, 0.01), nz / max(rz, 0.01)).normalized())
            cols.append(renk)
    stride = u_seg + 1
    for iv in range(v_seg):
        for iu in range(u_seg):
            a = bas + iv * stride + iu
            b = a + stride
            tris.append((a, b, a + 1))
            tris.append((a + 1, b, b + 1))


# Açıklama: Modele kapsül (bacak/boyun) parçası ekler
def _kapsul_ekle(verts, norms, cols, tris, x0, y0, z0, x1, y1, z1, r0, r1, c0, c1=None, seg=8, halka=4):
    c1 = c1 or c0
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    boy = math.sqrt(dx * dx + dy * dy + dz * dz)
    if boy < 1e-4:
        return
    eksen = Vec3(dx / boy, dy / boy, dz / boy)
    yard = Vec3(0, 1, 0) if abs(eksen.y) < 0.9 else Vec3(1, 0, 0)
    t1 = eksen.cross(yard).normalized()
    t2 = eksen.cross(t1).normalized()

    bas = len(verts)
    for ih in range(halka + 1):
        u = ih / halka
        cap_k = math.sin(u * math.pi) ** 0.25 if (ih == 0 or ih == halka) else 1.0
        r = (r0 + (r1 - r0) * u) * max(0.26, cap_k)
        px, py, pz = x0 + dx * u, y0 + dy * u, z0 + dz * u
        renk = _karistir(c0, c1, u)
        for iseg in range(seg + 1):
            a = 2.0 * math.pi * (iseg / seg)
            nv = (t1 * math.cos(a) + t2 * math.sin(a)).normalized()
            verts.append(Vec3(px + nv.x * r, py + nv.y * r, pz + nv.z * r))
            norms.append(nv)
            cols.append(renk)
    stride = seg + 1
    for ih in range(halka):
        for iseg in range(seg):
            a = bas + ih * stride + iseg
            b = a + stride
            tris.append((a, a + 1, b))
            tris.append((a + 1, b + 1, b))


# Açıklama: Kanat ağını üretir
def _organik_kanat_mesh(uzunluk, genislik, kalinlik, c_ic, c_uc, yon=1):
    verts, norms, cols, tris = [], [], [], []
    nx, nz = 7, 5
    for taraf in (1.0, -1.0):
        bas = len(verts)
        for ix in range(nx + 1):
            u = ix / nx
            x = yon * u * uzunluk
            g = genislik * (1.0 - 0.72 * (u ** 1.45))
            geri = -0.35 * uzunluk * (u ** 1.3)
            kemer_y = 0.14 * uzunluk * math.sin(u * math.pi)
            renk = _karistir(c_ic, c_uc, u)
            for iz in range(nz + 1):
                v = iz / nz
                z = geri + (0.45 - v) * g
                y = kemer_y + taraf * kalinlik * math.sin(v * math.pi) * (1.0 - 0.65 * u)
                verts.append(Vec3(x, y, z))
                norms.append(Vec3(0.0, taraf, 0.12 * (0.5 - v)).normalized())
                cols.append(renk)
        stride = nz + 1
        for ix in range(nx):
            for iz in range(nz):
                a = bas + ix * stride + iz
                b = a + stride
                if (taraf > 0) ^ (yon < 0):
                    tris.append((a, b, a + 1))
                    tris.append((a + 1, b, b + 1))
                else:
                    tris.append((a, a + 1, b))
                    tris.append((a + 1, b + 1, b))
    return Mesh(vertices=verts, normals=norms, colors=cols, triangles=tris)


# Açıklama: Toplanan köşelerden 3B model oluşturur
def _mesh_yap(verts, norms, cols, tris):
    return Mesh(vertices=verts, normals=norms, colors=cols, triangles=tris)


# =====================================================================
#  DNA MODÜLER ORGAN EKLEYİCİLERİ (Sırt, Baş/Duyu ve Kuyruk Varyasyonları)
# =====================================================================
def _dna_sirt_ekle(v, n, c, t, sirt_tip, cy_ust, boy_z, c_sirt, c_karin, c_parlak):
    """Türün DNA sırt özelliğini (yelken, dikenli, kristal, plakalı, ışıklı, hörgüçlü, zarlı) gövdeye işler."""
    if sirt_tip == "yelken":
        _elipsoid_ekle(v, n, c, t, 0, cy_ust + 0.36, 0.0, 0.055, 0.44, boy_z * 0.72, c_sirt, c_parlak, 10, 6)
    elif sirt_tip == "dikenli":
        for i in range(5):
            zf = -boy_z * 0.65 + i * (boy_z * 0.32)
            _kapsul_ekle(v, n, c, t, 0, cy_ust - 0.04, zf, 0, cy_ust + 0.42, zf - 0.14, 0.07, 0.012, c_sirt, c_parlak, 6, 3)
    elif sirt_tip == "kristal":
        c_kr = (0.45, 0.85, 0.96)
        for zf, xf, eg in ((-0.35, -0.14, -0.18), (0.0, 0.0, 0.0), (0.35, 0.14, 0.18)):
            _kapsul_ekle(v, n, c, t, xf, cy_ust - 0.05, zf * boy_z, xf + eg, cy_ust + 0.50, zf * boy_z, 0.11, 0.02, c_sirt, c_kr, 5, 3)
    elif sirt_tip == "plakali":
        for zf in (-0.45, 0.0, 0.45):
            _elipsoid_ekle(v, n, c, t, 0, cy_ust + 0.08, zf * boy_z, 0.48, 0.12, 0.32, c_karin, c_sirt, 9, 5)
    elif sirt_tip == "isikli":
        for i in range(4):
            zf = -boy_z * 0.55 + i * (boy_z * 0.36)
            _elipsoid_ekle(v, n, c, t, 0, cy_ust + 0.05, zf, 0.13, 0.08, 0.14, c_parlak, c_parlak, 7, 5)
    elif sirt_tip == "horguclu":
        _elipsoid_ekle(v, n, c, t, 0, cy_ust + 0.18, 0.05, 0.34, 0.28, 0.42, c_karin, c_sirt, 9, 6)
    elif sirt_tip == "zarli":
        for taraf in (-1, 1):
            _kapsul_ekle(v, n, c, t, taraf * 0.22, cy_ust, 0.2, taraf * 0.72, cy_ust + 0.22, -0.25, 0.06, 0.02, c_sirt, c_parlak, 6, 3)


def _dna_bas_ekle(v, n, c, t, bas_tip, ky, kz, c_sirt, c_karin, c_goz):
    """Türün DNA kafa/duyu organlarını (boynuz, çene, ibik, fener, siklop, çokgöz, gaga, anten, taç, kalkan) işler."""
    if bas_tip == "siklop":
        _elipsoid_ekle(v, n, c, t, 0.0, ky + 0.05, kz + 0.22, 0.09, 0.09, 0.08, c_goz, c_goz, 8, 6)
    elif bas_tip == "cokgoz":
        for gx, gy in ((-0.14, 0.03), (0.14, 0.03), (-0.09, 0.11), (0.09, 0.11)):
            _elipsoid_ekle(v, n, c, t, gx, ky + gy, kz + 0.16, 0.042, 0.042, 0.042, c_goz, c_goz, 6, 4)
    else:
        _elipsoid_ekle(v, n, c, t, -0.14, ky + 0.05, kz + 0.14, 0.052, 0.052, 0.052, c_goz, c_goz, 7, 5)
        _elipsoid_ekle(v, n, c, t, 0.14, ky + 0.05, kz + 0.14, 0.052, 0.052, 0.052, c_goz, c_goz, 7, 5)

    if bas_tip == "boynuz":
        for s in (-1, 1):
            _kapsul_ekle(v, n, c, t, s * 0.10, ky + 0.12, kz - 0.02, s * 0.30, ky + 0.46, kz + 0.14, 0.055, 0.015, c_sirt, c_goz, 6, 3)
    elif bas_tip == "cene":
        for s in (-1, 1):
            _kapsul_ekle(v, n, c, t, s * 0.12, ky - 0.05, kz + 0.18, s * 0.22, ky - 0.08, kz + 0.52, 0.05, 0.015, c_sirt, c_goz, 6, 3)
    elif bas_tip == "ibik":
        _elipsoid_ekle(v, n, c, t, 0, ky + 0.22, kz - 0.06, 0.045, 0.20, 0.30, c_sirt, c_goz, 8, 5)
    elif bas_tip == "fener":
        _kapsul_ekle(v, n, c, t, 0, ky + 0.14, kz + 0.05, 0, ky + 0.42, kz + 0.36, 0.035, 0.02, c_sirt, c_goz, 6, 3)
        _elipsoid_ekle(v, n, c, t, 0, ky + 0.40, kz + 0.40, 0.085, 0.085, 0.085, c_goz, c_goz, 7, 5)
    elif bas_tip == "gaga":
        _kapsul_ekle(v, n, c, t, 0, ky - 0.02, kz + 0.18, 0, ky - 0.06, kz + 0.62, 0.09, 0.015, c_karin, c_sirt, 7, 3)
    elif bas_tip == "anten":
        for s in (-1, 1):
            _kapsul_ekle(v, n, c, t, s * 0.08, ky + 0.12, kz + 0.10, s * 0.28, ky + 0.38, kz + 0.42, 0.028, 0.012, c_sirt, c_goz, 5, 3)
    elif bas_tip == "tac":
        for s in (-0.18, 0.0, 0.18):
            _kapsul_ekle(v, n, c, t, s, ky + 0.12, kz - 0.04, s * 1.6, ky + 0.40, kz - 0.18, 0.045, 0.014, c_sirt, c_goz, 5, 3)
    elif bas_tip == "kalkan":
        _elipsoid_ekle(v, n, c, t, 0, ky + 0.16, kz - 0.12, 0.34, 0.26, 0.10, c_karin, c_sirt, 9, 6)


def _dna_kuyruk_ekle(v, n, c, t, kuyruk_tip, c_sirt, c_karin, c_parlak):
    """Türün DNA kuyruk tipini (uzun, kamçı, topuz, yelpaze, çatallı, kısa) oluşturur."""
    boy = -0.45 if kuyruk_tip == "kisa" else (-1.15 if kuyruk_tip == "kamci" else -0.88)
    uc_r = 0.015 if kuyruk_tip == "kamci" else 0.035
    _kapsul_ekle(v, n, c, t, 0, 0, 0, 0, -0.22, boy, 0.11, uc_r, c_sirt, c_karin, 7, 4)
    if kuyruk_tip == "topuz":
        _elipsoid_ekle(v, n, c, t, 0, -0.22, boy - 0.08, 0.18, 0.14, 0.20, c_sirt, c_parlak, 8, 6)
    elif kuyruk_tip == "yelpaze":
        _elipsoid_ekle(v, n, c, t, 0, -0.22, boy - 0.12, 0.34, 0.04, 0.26, c_sirt, c_parlak, 8, 5)
    elif kuyruk_tip == "catalli":
        for s in (-1, 1):
            _kapsul_ekle(v, n, c, t, 0, -0.22, boy, s * 0.24, -0.24, boy - 0.38, 0.04, 0.012, c_sirt, c_parlak, 5, 3)


# =====================================================================
#  12 VÜCUT PLANLI CANLI VE FİZİK SİSTEMİ — GELİŞTİRİCİ: ELİF ÖZEN
#  NASIL ÇALIŞIR?:
#    - uret_tur(): Astrobiyoloji motorundan gelen DNA sözlüğüne göre 12 farklı
#      vücut planından birini seçer; yerçekimine göre boy/en oranını ölçekler
#      (düşük yerçekiminde uzun ve zarif, yüksek yerçekiminde basık ve kalın bacaklı)
#      ve hareketli eklem düğümlerini (boyun, kanatlar, bacaklar, segmentler) kurar.
#    - guncelle(): Her karede (dt) sürü içi itme kuvveti, bina/kaya engelinden kaçınma,
#      astronot yaklaşınca ürkek türlerin zıplayarak kaçması, zeki yerli NPC türlerin
#      astronota dönüp el sallayarak selam vermesi, arazinin gerçek eğimine göre
#      gövde yatışı (_arazi_egimi) ve ters fazlı eklem yürüyüş/kanat çırpma fiziğini işletir.
# =====================================================================
class CanliFizikSistemi:
    """12 Bauplan ve 120 DNA türünü 3B yüzeyde gerçek fizik motoruyla yönetir."""

    # Açıklama: Canlı sistemini başlatır
    def __init__(self, motor):
        self.motor = motor
        self.kok = motor.kok
        self.R = motor.R
        self.bio = motor.bio
        self.canlilar = []
        self.parcalar = []
        self.g = max(1.4, min(28.0, float(motor.v.get("cekimi", 9.81))))

    # Açıklama: Parçaya güneş ve ortam ışığı bilgisini aktarır
    def _isik_ver(self, ent):
        ent.setShaderInput("sun_dir", self.motor.sun_dir)
        ent.setShaderInput("sun_col", self.motor.sun_col)
        ent.setShaderInput("amb_col", self.motor.amb_col)
        ent.setShaderInput("fog_col", self.motor.ufuk)
        ent.setShaderInput("fog_near", float(self.motor.fog_near))
        ent.setShaderInput("fog_far", float(self.motor.fog_far))
        ent.setShaderInput("gece_k", float(self.motor.gece_k))

    # Açıklama: Canlıya gölgelendirilmiş bir gövde parçası ekler
    def _parca(self, parent, mesh, pos=(0, 0, 0), rot=(0, 0, 0)):
        e = Entity(parent=parent, model=mesh, shader=_organik_shader(), position=pos, rotation=rot, double_sided=True)
        self._isik_ver(e)
        return e

    def _tur_renkleri(self, dna):
        """Gezegen ortamı + türün kendi nişine göre ayırt edici organik renk üçlüsü (sırt, karın, vurgu/göz)."""
        v = self.motor.v
        kimya = v.get("kimya", "Silikat-Kaya")
        isik = float(v.get("isik", 1.0))
        nis = dna.get("nis", "otcul")
        tid = int(dna.get("id", 1))
        kayma = ((tid * 37) % 10) * 0.018 - 0.08

        if nis == "biyolumin" or isik <= 0.55:
            taban = (0.16 + max(0, kayma), 0.24, 0.40)
            karin = (0.30, 0.72, 0.80)
            goz = (0.98, 0.94, 0.72)
        elif nis == "yirtici":
            taban = (0.44, 0.18, 0.16)
            karin = (0.72, 0.44, 0.34)
            goz = (0.98, 0.90, 0.62)
        elif nis == "kristal":
            taban = (0.26, 0.34, 0.44)
            karin = (0.58, 0.76, 0.86)
            goz = (0.96, 0.94, 0.78)
        elif kimya == "Demir Oksit":
            taban = (0.48 + kayma, 0.28, 0.18)
            karin = (0.76, 0.56, 0.38)
            goz = (0.96, 0.90, 0.66)
        elif kimya == "Karbon / Organik":
            taban = (0.14, 0.36 + kayma, 0.28)
            karin = (0.40, 0.68, 0.54)
            goz = (0.96, 0.94, 0.74)
        else:
            taban = (0.26 + kayma, 0.40, 0.30 - kayma * 0.5)
            karin = (0.64, 0.72, 0.58)
            goz = (0.96, 0.92, 0.72)
        return taban, karin, goz

    # Açıklama: Canlının konum, hız ve tür bilgilerini tutan kaydı oluşturur
    def _temel_durum(self, kok, govde, dna, tip, x, y, z, hiz_baz, irtifa=0.0, **ek):
        d = {
            "ent": kok, "govde": govde, "dna": dna, "tur_id": dna.get("id", 1), "tur_ad": dna.get("ad", "Canlı"),
            "bauplan": dna.get("bauplan", "tetrapod"), "tip": tip, "alt_tip": dna.get("bauplan", "tetrapod"),
            "boyun": None, "kuyruk": None, "kuyruk2": None, "bacaklar": [], "segmentler": [], "dokunaclar": [],
            "sol_kanat": None, "sag_kanat": None, "arka_sol_kanat": None, "arka_sag_kanat": None,
            "sol_kol": None, "sag_kol": None,
            "x": x, "y": y, "z": z, "vx": 0.0, "vy": 0.0, "vz": 0.0, "yerde": (tip in ("kara", "npc")),
            "hx": x + self.R.uniform(-28, 28), "hz": z + self.R.uniform(-28, 28),
            "hiz_baz": hiz_baz, "durum": "dolasma", "bekle_t": 0.0,
            "yaw": self.R.uniform(0, 360), "pitch": 0.0, "roll": 0.0,
            "adim_faz": self.R.uniform(0, 6.28), "faz": self.R.uniform(0, 6.28), "irtifa": irtifa,
        }
        d.update(ek)
        return d

    def uret_tur(self, dna, x, z, boy_k=1.0, en_k=1.0, idx=0):
        """120 türden herhangi birinin DNA sözlüğünü alıp gerçek 3B eklemli modelini üretir."""
        b = dna.get("bauplan", "tetrapod")
        olcek = float(dna.get("boyut", 1.0))
        c_sirt, c_karin, c_goz = self._tur_renkleri(dna)
        sirt_tip = dna.get("sirt", "duz")
        bas_tip = dna.get("bas", "boynuz")
        kuyruk_tip = dna.get("kuyruk", "uzun")
        zy = 0.0 if (self.motor.gaz or self.motor.okyanus_modu) else self.motor.yukseklik(x, z)

        # ---- 1) TETRAPOD (4 Ayaklı) ----
        if b == "tetrapod":
            bh = 1.08 * max(0.75, min(1.5, boy_k))
            kok = Entity(parent=self.kok, position=(x, zy, z), scale=olcek)
            v, n, c, t = [], [], [], []
            _elipsoid_ekle(v, n, c, t, 0, bh + 0.42, 0, 0.50 * en_k, 0.42, 1.05, c_karin, c_sirt, kambur=0.07)
            _dna_sirt_ekle(v, n, c, t, sirt_tip, bh + 0.80, 1.0, c_sirt, c_karin, c_goz)
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            boyun_p = Entity(parent=kok, position=(0, bh + 0.56, 0.82))
            bv, bn, bc, bt = [], [], [], []
            _kapsul_ekle(bv, bn, bc, bt, 0, 0, 0, 0, 0.62 * boy_k, 0.40, 0.21, 0.14, c_sirt, c_karin)
            ky, kz = 0.66 * boy_k, 0.48
            _elipsoid_ekle(bv, bn, bc, bt, 0, ky, kz, 0.21, 0.19, 0.32, c_karin, c_sirt)
            _dna_bas_ekle(bv, bn, bc, bt, bas_tip, ky, kz, c_sirt, c_karin, c_goz)
            self._parca(boyun_p, _mesh_yap(bv, bn, bc, bt))

            kuy_p = Entity(parent=kok, position=(0, bh + 0.42, -1.0))
            kv, kn, kc, kt = [], [], [], []
            _dna_kuyruk_ekle(kv, kn, kc, kt, kuyruk_tip, c_sirt, c_karin, c_goz)
            self._parca(kuy_p, _mesh_yap(kv, kn, kc, kt))

            bacaklar = []
            for bx, bz, f_off in ((-0.35 * en_k, 0.62, 0.0), (0.35 * en_k, 0.62, math.pi),
                                  (-0.37 * en_k, -0.62, math.pi), (0.37 * en_k, -0.62, 0.0)):
                bmv, bmn, bmc, bmt = [], [], [], []
                _kapsul_ekle(bmv, bmn, bmc, bmt, 0, 0, 0, 0, -bh * 0.55, 0.06, 0.13 * en_k, 0.085 * en_k, c_sirt, c_karin)
                _kapsul_ekle(bmv, bmn, bmc, bmt, 0, -bh * 0.53, 0.06, 0, -bh - 0.26, -0.02, 0.085 * en_k, 0.06 * en_k, c_karin, c_sirt)
                _elipsoid_ekle(bmv, bmn, bmc, bmt, 0, -bh - 0.25, 0.02, 0.085 * en_k, 0.055, 0.11, c_sirt, c_sirt, 7, 5)
                bp = Entity(parent=kok, position=(bx, bh + 0.26, bz))
                self._parca(bp, _mesh_yap(bmv, bmn, bmc, bmt))
                bacaklar.append((bp, f_off))
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "kara", x, zy, z, self.R.uniform(2.8, 4.4),
                                     boyun=boyun_p, kuyruk=kuy_p, bacaklar=bacaklar)

        # ---- 2) BIPED (2 Ayaklı Raptor / Koşucu) ----
        if b == "biped":
            bh = 1.25 * max(0.8, min(1.55, boy_k))
            kok = Entity(parent=self.kok, position=(x, zy, z), scale=olcek)
            v, n, c, t = [], [], [], []
            _elipsoid_ekle(v, n, c, t, 0, bh + 0.35, 0.08, 0.42 * en_k, 0.40, 0.82, c_karin, c_sirt, kambur=0.06)
            _dna_sirt_ekle(v, n, c, t, sirt_tip, bh + 0.72, 0.78, c_sirt, c_karin, c_goz)
            # 2 küçük ön pençe kol
            for s in (-1, 1):
                _kapsul_ekle(v, n, c, t, s * 0.34, bh + 0.32, 0.45, s * 0.38, bh - 0.02, 0.72, 0.075, 0.04, c_sirt, c_karin, 6, 3)
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            boyun_p = Entity(parent=kok, position=(0, bh + 0.52, 0.65))
            bv, bn, bc, bt = [], [], [], []
            _kapsul_ekle(bv, bn, bc, bt, 0, 0, 0, 0, 0.66 * boy_k, 0.32, 0.17, 0.12, c_sirt, c_karin)
            ky, kz = 0.70 * boy_k, 0.38
            _elipsoid_ekle(bv, bn, bc, bt, 0, ky, kz, 0.20, 0.18, 0.34, c_karin, c_sirt)
            _dna_bas_ekle(bv, bn, bc, bt, bas_tip, ky, kz, c_sirt, c_karin, c_goz)
            self._parca(boyun_p, _mesh_yap(bv, bn, bc, bt))

            kuy_p = Entity(parent=kok, position=(0, bh + 0.36, -0.72))
            kv, kn, kc, kt = [], [], [], []
            _dna_kuyruk_ekle(kv, kn, kc, kt, kuyruk_tip, c_sirt, c_karin, c_goz)
            self._parca(kuy_p, _mesh_yap(kv, kn, kc, kt))

            bacaklar = []
            for s, f_off in ((-1, 0.0), (1, math.pi)):
                bmv, bmn, bmc, bmt = [], [], [], []
                _kapsul_ekle(bmv, bmn, bmc, bmt, 0, 0, 0, 0, -bh * 0.52, -0.14, 0.17 * en_k, 0.10 * en_k, c_sirt, c_karin)
                _kapsul_ekle(bmv, bmn, bmc, bmt, 0, -bh * 0.50, -0.14, 0, -bh - 0.24, 0.08, 0.10 * en_k, 0.065 * en_k, c_karin, c_sirt)
                _elipsoid_ekle(bmv, bmn, bmc, bmt, 0, -bh - 0.23, 0.14, 0.11 * en_k, 0.055, 0.18, c_sirt, c_sirt, 7, 5)
                bp = Entity(parent=kok, position=(s * 0.32 * en_k, bh + 0.24, -0.05))
                self._parca(bp, _mesh_yap(bmv, bmn, bmc, bmt))
                bacaklar.append((bp, f_off))
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "kara", x, zy, z, self.R.uniform(3.6, 5.6),
                                     boyun=boyun_p, kuyruk=kuy_p, bacaklar=bacaklar)

        # ---- 3 & 4) HEXAPOD (6 Bacaklı) & OCTOPOD (8 Bacaklı) ----
        if b in ("hexapod", "octopod"):
            cift_say = 3 if b == "hexapod" else 4
            kok = Entity(parent=self.kok, position=(x, zy, z), scale=olcek)
            v, n, c, t = [], [], [], []
            uz_z = 1.25 if b == "hexapod" else 1.05
            gen_x = (0.85 if b == "hexapod" else 1.08) * en_k
            _elipsoid_ekle(v, n, c, t, 0, 0.68, 0, gen_x, 0.48, uz_z, c_karin, c_sirt, 12, 8, kambur=0.10)
            _dna_sirt_ekle(v, n, c, t, sirt_tip, 1.12, uz_z * 0.85, c_sirt, c_karin, c_goz)
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            kafa_p = Entity(parent=kok, position=(0, 0.56, uz_z * 0.92))
            kv, kn, kc, kt = [], [], [], []
            _elipsoid_ekle(kv, kn, kc, kt, 0, 0, 0.18, 0.38, 0.28, 0.38, c_karin, c_sirt)
            _dna_bas_ekle(kv, kn, kc, kt, bas_tip, 0.04, 0.22, c_sirt, c_karin, c_goz)
            self._parca(kafa_p, _mesh_yap(kv, kn, kc, kt))

            bacaklar = []
            z_adimlar = [0.68 - i * (1.36 / max(1, cift_say - 1)) for i in range(cift_say)]
            for idx_s, bz in enumerate(z_adimlar):
                for taraf in (-1, 1):
                    bv, bn, bc, bt = [], [], [], []
                    _kapsul_ekle(bv, bn, bc, bt, 0, 0, 0, taraf * 0.52, 0.10, 0, 0.12, 0.09, c_sirt, c_karin, 7, 3)
                    _kapsul_ekle(bv, bn, bc, bt, taraf * 0.52, 0.10, 0, taraf * 0.64, -0.56, 0, 0.09, 0.055, c_karin, c_sirt, 7, 4)
                    bp = Entity(parent=kok, position=(taraf * gen_x * 0.80, 0.54, bz))
                    self._parca(bp, _mesh_yap(bv, bn, bc, bt))
                    f_off = 0.0 if ((idx_s + (0 if taraf < 0 else 1)) % 2 == 0) else math.pi
                    bacaklar.append((bp, f_off))
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "kara", x, zy, z, self.R.uniform(1.8, 3.0),
                                     boyun=kafa_p, bacaklar=bacaklar)

        # ---- 5) SERPENTINE (6 Eklemli S-Dalgası Kıvrılan Solucan / Yılan) ----
        if b == "serpentine":
            kok = Entity(parent=self.kok, position=(x, zy, z), scale=olcek)
            kv, kn, kc, kt = [], [], [], []
            _elipsoid_ekle(kv, kn, kc, kt, 0, 0.34, 0.25, 0.36, 0.28, 0.52, c_karin, c_sirt)
            _dna_bas_ekle(kv, kn, kc, kt, bas_tip, 0.38, 0.42, c_sirt, c_karin, c_goz)
            govde = self._parca(kok, _mesh_yap(kv, kn, kc, kt))

            segmentler = []
            for s_i in range(6):
                oran = 1.0 - s_i * 0.13
                sv, sn, sc, st = [], [], [], []
                _elipsoid_ekle(sv, sn, sc, st, 0, 0.30 * oran, 0, 0.33 * oran, 0.26 * oran, 0.46, c_karin, c_sirt, 9, 6)
                if s_i in (1, 3):
                    _dna_sirt_ekle(sv, sn, sc, st, sirt_tip, 0.54 * oran, 0.35, c_sirt, c_karin, c_goz)
                sp = Entity(parent=kok, position=(0, 0, -0.52 * (s_i + 1)))
                self._parca(sp, _mesh_yap(sv, sn, sc, st))
                segmentler.append(sp)
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "kara", x, zy, z, self.R.uniform(2.5, 4.0),
                                     segmentler=segmentler)

        # ---- 6 & 7) AEROMANTA (2 Kanat) & QUADWING (4 Kanatlı Uçucu) ----
        if b in ("aeromanta", "quadwing"):
            irt = self.R.uniform(8.5, 22.0)
            y0 = zy + irt
            kok = Entity(parent=self.kok, position=(x, y0, z), scale=olcek)
            v, n, c, t = [], [], [], []
            _elipsoid_ekle(v, n, c, t, 0, 0, 0, 0.58 if b == "aeromanta" else 0.36, 0.26, 1.45, c_karin, c_sirt, 12, 8)
            _dna_sirt_ekle(v, n, c, t, sirt_tip, 0.24, 1.1, c_sirt, c_karin, c_goz)
            _dna_bas_ekle(v, n, c, t, bas_tip, 0.04, 1.18, c_sirt, c_karin, c_goz)
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            sol_k = Entity(parent=kok, position=(-0.38, 0.04, 0.25))
            sag_k = Entity(parent=kok, position=(0.38, 0.04, 0.25))
            k_uz = 2.6 if b == "aeromanta" else 2.15
            k_gn = 1.75 if b == "aeromanta" else 0.95
            self._parca(sol_k, _organik_kanat_mesh(k_uz, k_gn, 0.12, c_sirt, c_goz, yon=-1))
            self._parca(sag_k, _organik_kanat_mesh(k_uz, k_gn, 0.12, c_sirt, c_goz, yon=1))

            asol_k = asag_k = None
            if b == "quadwing":
                asol_k = Entity(parent=kok, position=(-0.34, 0.02, -0.45))
                asag_k = Entity(parent=kok, position=(0.34, 0.02, -0.45))
                self._parca(asol_k, _organik_kanat_mesh(1.75, 0.80, 0.10, c_karin, c_goz, yon=-1))
                self._parca(asag_k, _organik_kanat_mesh(1.75, 0.80, 0.10, c_karin, c_goz, yon=1))

            kuy1 = Entity(parent=kok, position=(0, -0.02, -1.32))
            kv1, kn1, kc1, kt1 = [], [], [], []
            _kapsul_ekle(kv1, kn1, kc1, kt1, 0, 0, 0, 0, -0.05, -1.05, 0.13, 0.06, c_sirt, c_goz, 7, 4)
            self._parca(kuy1, _mesh_yap(kv1, kn1, kc1, kt1))
            kuy2 = Entity(parent=kuy1, position=(0, -0.05, -1.0))
            kv2, kn2, kc2, kt2 = [], [], [], []
            _dna_kuyruk_ekle(kv2, kn2, kc2, kt2, kuyruk_tip, c_sirt, c_karin, c_goz)
            self._parca(kuy2, _mesh_yap(kv2, kn2, kc2, kt2))

            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "suzulen", x, y0, z, self.R.uniform(6.2, 9.8), irtifa=irt,
                                     sol_kanat=sol_k, sag_kanat=sag_k, arka_sol_kanat=asol_k, arka_sag_kanat=asag_k,
                                     kuyruk=kuy1, kuyruk2=kuy2, vx=self.R.uniform(-3, 3), vz=self.R.uniform(-3, 3))

        # ---- 8) AEROSTAT (Gaz Keseli Balon-Medüz + 5 Salınan Dokunaç) ----
        if b == "aerostat":
            irt = self.R.uniform(9.5, 24.0)
            y0 = zy + irt
            kok = Entity(parent=self.kok, position=(x, y0, z), scale=olcek)
            v, n, c, t = [], [], [], []
            _elipsoid_ekle(v, n, c, t, 0, 0.45, 0, 1.15, 0.85, 1.15, c_karin, c_sirt, 14, 9, kambur=0.18)
            _elipsoid_ekle(v, n, c, t, 0, 0.05, 0, 0.75, 0.25, 0.75, c_goz, c_karin, 10, 6)
            _dna_sirt_ekle(v, n, c, t, sirt_tip, 1.25, 0.8, c_sirt, c_karin, c_goz)
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            dokunaclar = []
            for d_i in range(5):
                a_d = d_i * (2.0 * math.pi / 5.0)
                dx0, dz0 = math.cos(a_d) * 0.52, math.sin(a_d) * 0.52
                dp = Entity(parent=kok, position=(dx0, 0.0, dz0))
                dv, dn, dc, dt_ = [], [], [], []
                _kapsul_ekle(dv, dn, dc, dt_, 0, 0, 0, dx0 * 0.3, -1.65, dz0 * 0.3, 0.085, 0.02, c_sirt, c_goz, 6, 5)
                self._parca(dp, _mesh_yap(dv, dn, dc, dt_))
                dokunaclar.append((dp, d_i * 1.25))
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "suzulen", x, y0, z, self.R.uniform(2.8, 4.8), irtifa=irt,
                                     dokunaclar=dokunaclar, vx=self.R.uniform(-2, 2), vz=self.R.uniform(-2, 2))

        # ---- 9 & 10) CEPHALOPOD (Dokunaçlı Gezgin) & RADIAL (5 Kollu Yıldız) ----
        if b in ("cephalopod", "radial"):
            kok = Entity(parent=self.kok, position=(x, zy, z), scale=olcek)
            v, n, c, t = [], [], [], []
            if b == "cephalopod":
                _elipsoid_ekle(v, n, c, t, 0, 1.15, -0.08, 0.55, 0.72, 0.58, c_karin, c_sirt, 12, 8)
                _dna_bas_ekle(v, n, c, t, bas_tip, 0.85, 0.36, c_sirt, c_karin, c_goz)
                kol_say, y_piv = 6, 0.62
            else:
                _elipsoid_ekle(v, n, c, t, 0, 0.52, 0, 0.78, 0.42, 0.78, c_karin, c_sirt, 12, 8, kambur=0.10)
                _dna_sirt_ekle(v, n, c, t, sirt_tip, 0.92, 0.6, c_sirt, c_karin, c_goz)
                _elipsoid_ekle(v, n, c, t, 0, 0.88, 0, 0.16, 0.14, 0.16, c_goz, c_goz, 8, 6)
                kol_say, y_piv = 5, 0.44
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            bacaklar = []
            for k_i in range(kol_say):
                ak = k_i * (2.0 * math.pi / kol_say)
                kx, kz = math.cos(ak), math.sin(ak)
                bv, bn, bc, bt = [], [], [], []
                _kapsul_ekle(bv, bn, bc, bt, 0, 0, 0, kx * 0.62, -0.18, kz * 0.62, 0.13, 0.08, c_sirt, c_karin, 7, 3)
                _kapsul_ekle(bv, bn, bc, bt, kx * 0.62, -0.18, kz * 0.62, kx * 0.98, -y_piv, kz * 0.98, 0.08, 0.03, c_karin, c_goz, 7, 4)
                bp = Entity(parent=kok, position=(kx * 0.38, y_piv, kz * 0.38))
                self._parca(bp, _mesh_yap(bv, bn, bc, bt))
                bacaklar.append((bp, k_i * (2.0 * math.pi / kol_say)))
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "kara", x, zy, z, self.R.uniform(1.8, 3.2), bacaklar=bacaklar)

        # ---- 11) AQUATIC (Yüzgeçli Deniz Leviathanı) ----
        if b == "aquatic":
            kok = Entity(parent=self.kok, position=(x, 0.1, z), scale=olcek)
            v, n, c, t = [], [], [], []
            _elipsoid_ekle(v, n, c, t, 0, 0, 0, 0.70, 0.50, 2.0, c_karin, c_sirt, 14, 9)
            _dna_sirt_ekle(v, n, c, t, sirt_tip if sirt_tip != "duz" else "yelken", 0.45, 1.2, c_sirt, c_karin, c_goz)
            _dna_bas_ekle(v, n, c, t, bas_tip, 0.08, 1.65, c_sirt, c_karin, c_goz)
            govde = self._parca(kok, _mesh_yap(v, n, c, t))

            sol_y = Entity(parent=kok, position=(-0.58, -0.08, 0.35))
            sag_y = Entity(parent=kok, position=(0.58, -0.08, 0.35))
            self._parca(sol_y, _organik_kanat_mesh(1.35, 0.75, 0.09, c_sirt, c_karin, yon=-1))
            self._parca(sag_y, _organik_kanat_mesh(1.35, 0.75, 0.09, c_sirt, c_karin, yon=1))

            kuy = Entity(parent=kok, position=(0, 0, -1.82))
            kv, kn, kc, kt = [], [], [], []
            _dna_kuyruk_ekle(kv, kn, kc, kt, "yelpaze", c_sirt, c_karin, c_goz)
            self._parca(kuy, _mesh_yap(kv, kn, kc, kt))
            self.parcalar.append(kok)
            return self._temel_durum(kok, govde, dna, "deniz", x, 0.1, z, self.R.uniform(4.2, 7.0),
                                     sol_kanat=sol_y, sag_kanat=sag_y, kuyruk=kuy, bekle_t=self.R.uniform(3.0, 10.0))

        # ---- 12) SENTIENT (Zeki Uygarlık Yerli NPC'si — DNA Uyarlı!) ----
        nh = max(0.82, min(1.48, boy_k))
        nw = max(0.80, min(1.28, en_k))
        c_tunik = (0.18, 0.46, 0.58) if idx % 2 == 0 else (0.30, 0.42, 0.56)
        c_deri = (0.74, 0.82, 0.86) if idx % 2 == 0 else (0.78, 0.76, 0.70)
        c_alt = (0.16, 0.22, 0.30)
        kok = Entity(parent=self.kok, position=(x, zy, z))

        v, n, c, t = [], [], [], []
        _elipsoid_ekle(v, n, c, t, 0, 1.24 * nh, 0, 0.34 * nw, 0.48 * nh, 0.23 * nw, c_alt, c_tunik, 12, 8)
        _elipsoid_ekle(v, n, c, t, 0, 1.56 * nh, 0, 0.40 * nw, 0.16 * nh, 0.22 * nw, c_tunik, c_goz, 10, 6)
        govde = self._parca(kok, _mesh_yap(v, n, c, t))

        kafa_p = Entity(parent=kok, position=(0, 1.68 * nh, 0))
        kv, kn, kc, kt = [], [], [], []
        _kapsul_ekle(kv, kn, kc, kt, 0, 0, 0, 0, 0.18 * nh, 0, 0.10 * nw, 0.09 * nw, c_tunik, c_deri, 8, 3)
        _elipsoid_ekle(kv, kn, kc, kt, 0, 0.36 * nh, 0.02, 0.21 * nw, 0.25 * nh, 0.23 * nw, c_deri, c_deri, 12, 8)
        _dna_bas_ekle(kv, kn, kc, kt, bas_tip if bas_tip in ("anten", "tac", "ibik", "siklop") else "anten",
                      0.34 * nh, 0.05 * nw, c_tunik, c_deri, c_goz)
        self._parca(kafa_p, _mesh_yap(kv, kn, kc, kt))

        sol_kol = Entity(parent=kok, position=(-0.40 * nw, 1.54 * nh, 0))
        sag_kol = Entity(parent=kok, position=(0.40 * nw, 1.54 * nh, 0))
        for k_ent in (sol_kol, sag_kol):
            kv_, kn_, kc_, kt_ = [], [], [], []
            _kapsul_ekle(kv_, kn_, kc_, kt_, 0, 0, 0, 0, -0.68 * nh, 0.02, 0.095 * nw, 0.068 * nw, c_tunik, c_deri, 8, 4)
            _elipsoid_ekle(kv_, kn_, kc_, kt_, 0, -0.71 * nh, 0.03, 0.07 * nw, 0.08 * nh, 0.07 * nw, c_deri, c_deri, 7, 5)
            self._parca(k_ent, _mesh_yap(kv_, kn_, kc_, kt_))

        sol_b = Entity(parent=kok, position=(-0.16 * nw, 0.86 * nh, 0))
        sag_b = Entity(parent=kok, position=(0.16 * nw, 0.86 * nh, 0))
        for b_ent in (sol_b, sag_b):
            bv_, bn_, bc_, bt_ = [], [], [], []
            _kapsul_ekle(bv_, bn_, bc_, bt_, 0, 0, 0, 0, -0.84 * nh, 0, 0.125 * nw, 0.085 * nw, c_alt, c_tunik, 8, 5)
            _elipsoid_ekle(bv_, bn_, bc_, bt_, 0, -0.84 * nh, 0.05, 0.09 * nw, 0.06, 0.14, c_alt, c_alt, 7, 5)
            self._parca(b_ent, _mesh_yap(bv_, bn_, bc_, bt_))

        self.parcalar.append(kok)
        return self._temel_durum(kok, govde, dna, "npc", x, zy, z, self.R.uniform(1.8, 2.6),
                                 boyun=kafa_p, sol_kol=sol_kol, sag_kol=sag_kol,
                                 bacaklar=[(sol_b, 0.0), (sag_b, math.pi)])

    def kur(self, sadece_hava=False):
        """Gezegen ekosistemindeki 2-4 farklı türü aynı yüzeyde bir arada oluşturur."""
        turler = list(self.bio.get("turler") or [])
        if not turler:
            return
        cekimi = float(self.motor.v.get("cekimi", 9.81))
        boy_k = max(0.65, min(1.75, (9.81 / max(2.2, cekimi)) ** 0.45))
        en_k = max(0.72, min(1.55, (cekimi / 9.81) ** 0.30))

        vahsi_turler = [t for t in turler if t["bauplan"] != "sentient"]
        npc_turler = [t for t in turler if t["bauplan"] == "sentient"]

        if sadece_hava:
            vahsi_turler = [t for t in vahsi_turler if t["bauplan"] in ("aeromanta", "quadwing", "aerostat", "aquatic")]

        if vahsi_turler:
            toplam = 12
            for i in range(toplam):
                dna = vahsi_turler[i % len(vahsi_turler)]
                aci = i * (2.0 * math.pi / toplam) + self.R.uniform(-0.22, 0.22)
                mes = self.R.uniform(18.0, 72.0)
                mx, mz = math.cos(aci) * mes, math.sin(aci) * mes
                self.canlilar.append(self.uret_tur(dna, mx, mz, boy_k, en_k, i))

        if not sadece_hava and npc_turler:
            npc_dna = npc_turler[0]
            for i in range(6):
                nx = self.R.uniform(-22.0, 22.0)
                nz = self.R.uniform(14.0, 38.0)
                self.canlilar.append(self.uret_tur(npc_dna, nx, nz, boy_k, en_k, i))

    # Açıklama: Zeminin eğimini hesaplar
    def _arazi_egimi(self, x, z, yaw_rad):
        fx, fz = math.sin(yaw_rad), math.cos(yaw_rad)
        rx, rz = math.cos(yaw_rad), -math.sin(yaw_rad)
        d = 0.85
        h_on = self.motor.yukseklik(x + fx * d, z + fz * d)
        h_ar = self.motor.yukseklik(x - fx * d, z - fz * d)
        h_sg = self.motor.yukseklik(x + rx * d, z + rz * d)
        h_sl = self.motor.yukseklik(x - rx * d, z - rz * d)
        pitch = -math.degrees(math.atan2(h_on - h_ar, 2.0 * d))
        roll = math.degrees(math.atan2(h_sg - h_sl, 2.0 * d))
        return max(-32.0, min(32.0, pitch)), max(-26.0, min(26.0, roll))

    # Açıklama: Canlıların hareketini her karede günceller
    def guncelle(self, dt, t, odak_yerel=None):
        if not self.canlilar:
            return
        sdt = min(dt, 0.05)
        ox_p = odak_yerel.x if odak_yerel is not None else 9999.0
        oz_p = odak_yerel.z if odak_yerel is not None else 9999.0

        for idx, c in enumerate(self.canlilar):
            tip = c["tip"]
            b = c["bauplan"]
            dx_o, dz_o = c["x"] - ox_p, c["z"] - oz_p
            dist_o = math.hypot(dx_o, dz_o)

            sep_x = sep_z = 0.0
            for j, d in enumerate(self.canlilar):
                if j == idx or d["tip"] != tip:
                    continue
                sx, sz = c["x"] - d["x"], c["z"] - d["z"]
                ds = math.hypot(sx, sz)
                if 0.01 < ds < 4.4:
                    kuv = (4.4 - ds) / 4.4 * 4.6
                    sep_x += (sx / ds) * kuv
                    sep_z += (sz / ds) * kuv

            for x0, x1, z0, z1 in self.motor.engeller:
                cx_e, cz_e = (x0 + x1) * 0.5, (z0 + z1) * 0.5
                rx_e = (x1 - x0) * 0.5 + 2.4
                ex, ez = c["x"] - cx_e, c["z"] - cz_e
                de = math.hypot(ex, ez)
                if 0.01 < de < rx_e:
                    sep_x += (ex / de) * 7.2
                    sep_z += (ez / de) * 7.2

            ist_vx = ist_vz = 0.0
            selam_mod = False

            if tip == "npc" and dist_o < 9.5:
                selam_mod = True
                hedef_yaw = math.degrees(math.atan2(-dx_o, -dz_o))
                fark = ((hedef_yaw - c["yaw"] + 180.0) % 360.0) - 180.0
                c["yaw"] += fark * min(1.0, sdt * 4.2)
            else:
                dav = c["dna"].get("davranis", "otcul")
                if tip == "kara" and 0.01 < dist_o < 12.0 and dav != "sakin":
                    c["durum"] = "kac"
                    c["hx"] = c["x"] + (dx_o / dist_o) * 28.0
                    c["hz"] = c["z"] + (dz_o / dist_o) * 28.0
                    c["bekle_t"] = 0.0
                    if c["yerde"] and dist_o < 7.5 and b in ("tetrapod", "biped"):
                        c["vy"] = min(5.5, math.sqrt(self.g * 1.1))
                        c["yerde"] = False

                if c["durum"] == "bekle":
                    c["bekle_t"] -= sdt
                    if c["bekle_t"] <= 0.0:
                        c["durum"] = "dolasma"
                        lim = 16.0 if tip == "npc" else 42.0
                        c["hx"] = c["x"] + self.R.uniform(-lim, lim)
                        c["hz"] = c["z"] + self.R.uniform(-lim, lim)
                        if tip == "npc":
                            c["hx"] = max(-32.0, min(32.0, c["hx"]))
                            c["hz"] = max(10.0, min(42.0, c["hz"]))
                else:
                    tx, tz = c["hx"] - c["x"], c["hz"] - c["z"]
                    d_hed = math.hypot(tx, tz)
                    if d_hed < 2.6:
                        if tip in ("suzulen", "deniz"):
                            c["hx"] = c["x"] + self.R.uniform(-48.0, 48.0)
                            c["hz"] = c["z"] + self.R.uniform(-48.0, 48.0)
                        else:
                            c["durum"] = "bekle"
                            c["bekle_t"] = self.R.uniform(1.8, 4.6)
                    else:
                        hiz = c["hiz_baz"] * (1.95 if c["durum"] == "kac" else 1.0)
                        ist_vx = (tx / d_hed) * hiz + sep_x
                        ist_vz = (tz / d_hed) * hiz + sep_z
                        if c["durum"] == "kac" and dist_o > 22.0:
                            c["durum"] = "dolasma"

            ivme_k = 2.6 if tip == "suzulen" else 4.8
            c["vx"] += (ist_vx - c["vx"]) * min(1.0, sdt * ivme_k)
            c["vz"] += (ist_vz - c["vz"]) * min(1.0, sdt * ivme_k)
            nx = c["x"] + c["vx"] * sdt
            nz = c["z"] + c["vz"] * sdt

            if tip in ("kara", "npc") and self.motor.ozel_su_var and self.motor.yukseklik(nx, nz) < 0.35:
                c["vx"] *= -0.5
                c["vz"] *= -0.5
                c["hx"] = c["x"] - c["vx"] * 6.0
                c["hz"] = c["z"] - c["vz"] * 6.0
                nx, nz = c["x"], c["z"]

            c["x"], c["z"] = nx, nz
            yatay_hiz = math.hypot(c["vx"], c["vz"])

            if yatay_hiz > 0.22 and not selam_mod:
                hedef_yaw = math.degrees(math.atan2(c["vx"], c["vz"]))
                fark = ((hedef_yaw - c["yaw"] + 180.0) % 360.0) - 180.0
                c["yaw"] += fark * min(1.0, sdt * (3.2 if tip == "suzulen" else 5.5))
            else:
                fark = 0.0

            # ---- TİPE ÖZEL FİZİK VE EKLEM ANİMASYONU ----
            if tip == "suzulen":
                taban_y = 0.0 if (self.motor.gaz or self.motor.okyanus_modu) else self.motor.yukseklik(nx, nz)
                hedef_y = taban_y + c["irtifa"] + math.sin(t * 1.4 + c["faz"]) * 2.2
                c["vy"] += ((hedef_y - c["y"]) * 1.4 - c["vy"] * 1.8) * sdt
                c["y"] += c["vy"] * sdt

                if b == "aerostat":
                    c["pitch"] = math.sin(t * 1.3 + c["faz"]) * 5.0
                    c["roll"] = math.cos(t * 1.1 + c["faz"]) * 5.0
                    for dp, d_faz in c["dokunaclar"]:
                        dp.rotation_x = math.sin(t * 2.2 + d_faz) * 16.0
                        dp.rotation_z = math.cos(t * 1.9 + d_faz) * 14.0
                else:
                    c["pitch"] += (max(-22.0, min(22.0, -c["vy"] * 4.2)) - c["pitch"]) * min(1.0, sdt * 4.0)
                    c["roll"] += (max(-32.0, min(32.0, -fark * 0.48)) - c["roll"]) * min(1.0, sdt * 3.5)
                    kanat_hiz = (8.5 if b == "quadwing" else 4.6) + yatay_hiz * 0.35
                    c["adim_faz"] += sdt * kanat_hiz
                    k_aci = math.sin(c["adim_faz"]) * (24.0 if b == "quadwing" else 28.0)
                    if c["sol_kanat"]:
                        c["sol_kanat"].rotation_z = -k_aci
                        c["sag_kanat"].rotation_z = k_aci
                    if c["arka_sol_kanat"]:
                        k_arka = math.sin(c["adim_faz"] + math.pi * 0.85) * 22.0
                        c["arka_sol_kanat"].rotation_z = -k_arka
                        c["arka_sag_kanat"].rotation_z = k_arka
                    if c["kuyruk"]:
                        c["kuyruk"].rotation_x = math.sin(c["adim_faz"] - 0.8) * 14.0
                    if c["kuyruk2"]:
                        c["kuyruk2"].rotation_x = math.sin(c["adim_faz"] - 1.6) * 20.0

            elif tip == "deniz":
                c["bekle_t"] -= sdt
                if c["y"] <= 0.15 and c["bekle_t"] <= 0.0:
                    c["vy"] = math.sqrt(self.g * 2.4)
                    c["bekle_t"] = self.R.uniform(7.0, 16.0)
                if c["y"] > 0.12 or c["vy"] > 0.0:
                    c["vy"] -= self.g * 0.75 * sdt
                    c["y"] += c["vy"] * sdt
                    if c["y"] <= 0.10:
                        c["y"] = 0.10
                        c["vy"] = 0.0
                c["pitch"] += (max(-35.0, min(35.0, -c["vy"] * 5.0)) - c["pitch"]) * min(1.0, sdt * 5.0)
                c["roll"] += (max(-20.0, min(20.0, -fark * 0.3)) - c["roll"]) * min(1.0, sdt * 3.0)
                c["adim_faz"] += sdt * (3.5 + yatay_hiz * 0.5)
                if c["kuyruk"]:
                    c["kuyruk"].rotation_x = math.sin(c["adim_faz"]) * 22.0
                if c["sol_kanat"]:
                    c["sol_kanat"].rotation_z = math.sin(c["adim_faz"] * 0.7) * 12.0
                    c["sag_kanat"].rotation_z = -math.sin(c["adim_faz"] * 0.7) * 12.0

            else:
                zemin_y = self.motor.yukseklik(nx, nz)
                if not c["yerde"] or c["y"] > zemin_y + 0.08:
                    c["vy"] -= self.g * 1.15 * sdt
                    c["y"] += c["vy"] * sdt
                    if c["y"] <= zemin_y:
                        c["y"] = zemin_y
                        c["vy"] = 0.0
                        c["yerde"] = True
                else:
                    c["y"] = zemin_y

                hp, hr = self._arazi_egimi(nx, nz, math.radians(c["yaw"])) if tip == "kara" else (0.0, 0.0)
                c["pitch"] += (hp - c["pitch"]) * min(1.0, sdt * 6.0)
                c["roll"] += (hr - c["roll"]) * min(1.0, sdt * 6.0)

                if b == "serpentine":
                    # S-dalgası kıvrılarak ilerleyen yılan/solucan fiziği
                    c["adim_faz"] += sdt * (3.0 + yatay_hiz * 2.2)
                    gen_s = 0.32 if yatay_hiz > 0.15 else 0.08
                    for s_i, sp in enumerate(c["segmentler"]):
                        dalga = math.sin(c["adim_faz"] - (s_i + 1) * 0.85)
                        sp.x = dalga * gen_s * (0.6 + s_i * 0.12)
                        sp.rotation_y = dalga * 18.0
                elif b == "radial":
                    # 5 kollu yıldız simetrili dönüş + dalgalanan kollar
                    c["adim_faz"] += sdt * (2.5 + yatay_hiz * 1.8)
                    if yatay_hiz > 0.15:
                        c["yaw"] = (c["yaw"] + sdt * 38.0) % 360.0
                    for bp, f_off in c["bacaklar"]:
                        bp.rotation_x = math.sin(c["adim_faz"] + f_off) * 16.0
                elif yatay_hiz > 0.20:
                    c["adim_faz"] += sdt * (2.8 + yatay_hiz * 1.85)
                    gen = min(38.0, 12.0 + yatay_hiz * 6.5) if b not in ("hexapod", "octopod", "cephalopod") else min(24.0, 8.0 + yatay_hiz * 4.5)
                    for bp, f_off in c["bacaklar"]:
                        if b in ("hexapod", "octopod"):
                            bp.rotation_y = math.sin(c["adim_faz"] + f_off) * gen
                            bp.rotation_z = max(0.0, math.cos(c["adim_faz"] + f_off)) * 12.0
                        elif b == "cephalopod":
                            bp.rotation_x = math.sin(c["adim_faz"] + f_off) * gen * 0.75
                            bp.rotation_z = math.cos(c["adim_faz"] + f_off) * gen * 0.75
                        else:
                            bp.rotation_x = math.sin(c["adim_faz"] + f_off) * gen
                    if tip == "npc":
                        c["sol_kol"].rotation_x = -math.sin(c["adim_faz"]) * gen * 0.8
                        c["sag_kol"].rotation_x = math.sin(c["adim_faz"]) * gen * 0.8
                        c["sag_kol"].rotation_z = 0.0
                        c["boyun"].rotation_y = 0.0
                    elif c["boyun"] is not None:
                        c["boyun"].rotation_x = math.sin(c["adim_faz"] * 2.0) * 5.0
                        c["boyun"].rotation_y = 0.0
                    if c["kuyruk"] is not None:
                        c["kuyruk"].rotation_y = math.sin(c["adim_faz"]) * 18.0
                else:
                    for bp, _ in c["bacaklar"]:
                        bp.rotation_x *= max(0.0, 1.0 - sdt * 8.0)
                        bp.rotation_y *= max(0.0, 1.0 - sdt * 8.0)
                        bp.rotation_z *= max(0.0, 1.0 - sdt * 8.0)
                    if tip == "npc":
                        c["sol_kol"].rotation_x *= max(0.0, 1.0 - sdt * 6.0)
                        if selam_mod:
                            c["sag_kol"].rotation_x = -25.0
                            c["sag_kol"].rotation_z = -125.0 + math.sin(t * 7.5 + c["faz"]) * 16.0
                            c["boyun"].rotation_y = math.sin(t * 1.5 + c["faz"]) * 8.0
                        else:
                            c["sag_kol"].rotation_x *= max(0.0, 1.0 - sdt * 6.0)
                            c["sag_kol"].rotation_z *= max(0.0, 1.0 - sdt * 6.0)
                            c["boyun"].rotation_y = math.sin(t * 1.1 + c["faz"]) * 24.0
                    elif c["boyun"] is not None:
                        c["boyun"].rotation_y = math.sin(t * 0.9 + c["faz"]) * 26.0
                        c["boyun"].rotation_x = math.sin(t * 1.8 + c["faz"]) * 6.0
                    if c["kuyruk"] is not None:
                        c["kuyruk"].rotation_y = math.sin(t * 2.2 + c["faz"]) * 10.0

                c["govde"].scale_y = 1.0 + math.sin(t * 2.6 + c["faz"]) * 0.025

            c["ent"].position = Vec3(c["x"], c["y"], c["z"])
            c["ent"].rotation = Vec3(c["pitch"], c["yaw"], c["roll"])

    # Açıklama: Tüm canlı nesnelerini siler
    def temizle(self):
        for p in self.parcalar:
            if p:
                destroy(p)
        self.parcalar.clear()
        self.canlilar.clear()
