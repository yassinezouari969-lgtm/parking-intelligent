"""Fonctionnalité 1 : détection de la voiture (YOLOv8 pré-entraîné COCO)."""
from ultralytics import YOLO

CLASSES_VEHICULES = {2, 7}  # 2 = car, 7 = truck (COCO)


class CarDetector:
    def __init__(self, model_path="yolov8n.pt", conf=0.5):
        self.model = YOLO(model_path)  # téléchargé automatiquement au 1er lancement
        self.conf = conf

    def detect(self, frame):
        """Retourne la liste des boîtes (x1, y1, x2, y2), la plus grande d'abord."""
        res = self.model(frame, conf=self.conf, verbose=False)[0]
        boxes = []
        for b in res.boxes:
            if int(b.cls[0]) in CLASSES_VEHICULES:
                x1, y1, x2, y2 = map(int, b.xyxy[0].tolist())
                boxes.append((x1, y1, x2, y2))
        boxes.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)
        return boxes
