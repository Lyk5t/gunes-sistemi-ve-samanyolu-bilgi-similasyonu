"""Gezegen modülleri paketi.
Bu klasöre yeni bir .py dosyası ekleyip içine GEZEGEN sözlüğü yazarsanız
gezegen otomatik olarak simülasyona eklenir."""
# =============================================================================
# PROJE      : Samanyolu ve Güneş Sistemi 3B Bilgi Simülasyonu
# MODÜL      : gezegenler/__init__.py — Dinamik Gezegen Modülü Yükleyicisi
# GELİŞTİRİCİ: Hüseyin Solak (Proje Lideri)
# KATMAN     : Backend (Veri Keşif ve Yükleme Katmanı)
#
# NASIL ÇALIŞIR?:
#   - pkgutil.iter_modules ve importlib kullanarak bu klasördeki tüm gezegen
#     dosyalarını (merkur.py .. neptun.py) çalışma anında otomatik tarar.
#   - Her modüldeki GEZEGEN veri sözlüğünü okuyup Güneş'e olan uzaklığa (AU:
#     Astronomik Birim) göre küçükten büyüğe sıralayarak ana programa teslim eder.
# =============================================================================
import importlib
import pkgutil


# Açıklama: Gezegen dosyalarını bulup Güneş’e uzaklığa göre sıralar
def yukle():
    liste = []
    for m in pkgutil.iter_modules(__path__):
        modul = importlib.import_module(f"{__name__}.{m.name}")
        if hasattr(modul, "GEZEGEN"):
            liste.append(modul.GEZEGEN)
    return sorted(liste, key=lambda g: g["au"])
