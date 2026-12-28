"""Ortak klasör yolları (hem normal çalıştırmada hem EXE sürümünde geçerli)."""
import os
import sys

KOK = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = os.path.join(KOK, "assets")   # resim ve sesler
DATA = os.path.join(KOK, "data")       # ayarlar ve kayıtlar
os.makedirs(DATA, exist_ok=True)
