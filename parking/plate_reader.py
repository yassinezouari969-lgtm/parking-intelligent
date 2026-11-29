"""Fonctionnalité 2 : localisation + lecture simple et fiable de la plaque tunisienne."""
import re
from collections import Counter
from dataclasses import dataclass

import cv2
import numpy as np

CHIFFRES = "0123456789"


@dataclass
class PlateResult:
    gauche: str
    droite: str
    box: tuple

    @property
    def text(self):
        return f"{self.gauche} تونس {self.droite}"


class PlateReader:
    def __init__(self):
        import easyocr
        from fast_plate_ocr import LicensePlateRecognizer
        from open_image_models import LicensePlateDetector

        self.reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        self.lecteur_plaque = LicensePlateRecognizer("cct-s-v1-global-model")
        self.detecteur = LicensePlateDetector(detection_model="yolo-v9-t-384-license-plate-end2end")

    def _localiser_modele(self, img):
        H, W = img.shape[:2]
        trouvees = self.detecteur.predict(img)
        if not trouvees:
            return None
        b = max(trouvees, key=lambda r: r.confidence).bounding_box
        x1, y1, x2, y2 = max(int(b.x1), 0), max(int(b.y1), 0), min(int(b.x2), W), min(int(b.y2), H)
        return (x1, y1, x2 - x1, y2 - y1) if x2 > x1 and y2 > y1 else None

    @staticmethod
    def _ameliorer(region_bgr, hauteur=140, marge=20):
        gris = cv2.cvtColor(region_bgr, cv2.COLOR_BGR2GRAY)
        if np.median(gris) < 127:
            gris = cv2.bitwise_not(gris)
        h = max(gris.shape[0], 1)
        facteur = min(max(float(hauteur) / h, 1.0), 6.0)
        g = cv2.resize(gris, None, fx=facteur, fy=facteur, interpolation=cv2.INTER_CUBIC)
        g = cv2.normalize(g, None, 0, 255, cv2.NORM_MINMAX)
        return cv2.copyMakeBorder(g, marge, marge, marge, marge, cv2.BORDER_REPLICATE)

    def _lire_chiffres(self, crop_bgr):
        if crop_bgr.size == 0:
            return ""
        img = self._ameliorer(crop_bgr)
        res = self.reader.recognize(img, allowlist=CHIFFRES, detail=1)
        return "".join(re.findall(r"\d", " ".join(r[1] for r in res)))

    def lire(self, voiture_img, offset=(0, 0)):
        H, W = voiture_img.shape[:2]
        loc = self._localiser_modele(voiture_img)
        if loc is None:
            return None

        x, y, w, h = loc
        plaque = voiture_img[y:y + h, x:x + w]
        votes = Counter()

        # 1. Lecture directe par le modèle spécialisé plaques
        res = self.lecteur_plaque.run(plaque)
        if res:
            obj = res[0] if isinstance(res, list) else res
            texte = obj.plate.replace("_", "")
            nums = re.findall(r"\d+", texte)
            if len(nums) >= 2 and 1 <= len(nums[0]) <= 3 and 1 <= len(nums[-1]) <= 4:
                votes[(nums[0], nums[-1])] += 2

        # 2. Lecture par découpe gauche / droite (en évitant le centre 'تونس' et les bords)
        m_y = int(0.14 * h)
        zone = plaque[m_y:max(m_y + 1, h - m_y), :]
        zw = zone.shape[1]
        for (g0, g1), (d0, d1) in (((0.04, 0.34), (0.60, 0.95)), ((0.05, 0.32), (0.62, 0.94))):
            g = self._lire_chiffres(zone[:, int(g0 * zw):int(g1 * zw)])
            d = self._lire_chiffres(zone[:, int(d0 * zw):int(d1 * zw)])
            if 1 <= len(g) <= 3 and 1 <= len(d) <= 4:
                votes[(g, d)] += 1

        if not votes:
            return None

        (gauche, droite), _ = votes.most_common(1)[0]
        ox, oy = offset
        return PlateResult(gauche, droite, (ox + x, oy + y, ox + x + w, oy + y + h))
