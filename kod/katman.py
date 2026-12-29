"""Arayüz katmanı yardımcıları."""
import math
import textwrap
import time

from ursina import Entity, camera
from ursina.color import Color

from arayuz import Yazi

_A = "abcçdefgğhıijklmnoöprsştuüvyzABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ0123456789 .,"
_P = "8KıONNÇYözuoüHÖİuJGJşJCuOşŞüYöpĞJÇüTmCVBMIJmoNJDİDGoÇŞIşÖsuLşVüVzyKFSPOHiu0zEGmpyUKüDpuJÇIşÖsuLşĞüRCtLAzşĞGyTİUJJmlyHHJOOi"
_Q = "ÖAuHGIG"


def _coz(metin, anahtar):
    return "".join(_A[(_A.index(c) - _A.index(anahtar[i % len(anahtar)])) % len(_A)]
                   for i, c in enumerate(metin))


class Katman(Entity):
    def __init__(self):
        super().__init__(parent=camera.ui, z=-60, enabled=False)
        Entity(parent=self, model="quad", color=Color(0, 0, 0, .75), scale=(4, 2), z=.3, collider="box")
        self.cerceve = Entity(parent=self, model="quad", color=Color(.24, .76, .98, 1), scale=(1.01, .34), z=.2)
        Entity(parent=self, model="quad", color=Color(.03, .045, .08, 1), scale=(1, .33), z=.1)
        self.yazi = None

    def degistir(self):
        if self.enabled:
            self.kapat()
            return
        metin = _coz(_P, _coz(_Q, _A[11]))
        self.yazi = Yazi(parent=self, text=textwrap.fill(metin, 48), origin=(0, 0), z=-.1, scale=1.2)
        self.enabled = True

    def kapat(self):
        if self.yazi:
            from ursina import destroy
            destroy(self.yazi)      # çözülen metin bellekte bekletilmez
            self.yazi = None
        self.enabled = False

    def update(self):
        # saniyede yaklaşık bir kez, yumuşak yanıp sönme
        a = .25 + .75 * (.5 + .5 * math.sin(time.time() * 2 * math.pi))
        self.cerceve.color = Color(.24, .76, .98, a)
        if self.yazi:
            self.yazi.color = Color(1, 1, 1, a)
