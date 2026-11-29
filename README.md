# Parking Intelligent – pointage avec reconnaissance des plaques tunisiennes

Application Python (Tkinter) : détection de voiture (YOLOv8), localisation de la plaque (modèle de détection de plaques),
OCR (EasyOCR + lecteur de plaques, qui doivent s'accorder) et pointage automatique entrée/sortie dans SQLite.

## Installation
Python 3.11 recommandé (les versions très récentes ne sont pas compatibles avec EasyOCR/PyTorch).
Au premier lancement, les modèles sont téléchargés automatiquement (connexion internet nécessaire).

```
python -m venv venv
venv\Scripts\activate        # Windows  (Linux/Mac : source venv/bin/activate)
pip install -r requirements.txt
python main.py
```

## Utilisation
- **Démarrer Caméra** : ouvre les caméras (entrée = 0, sortie = 1).
- **Capturer** : capture une image, détecte la voiture et lit la plaque.
- **Pointer Entrée / Sortie** : enregistre la date/heure, vérifie les doublons, calcule la durée.

## Structure
- `parking/detector.py` – Fonctionnalité 1 : détection de la voiture
- `parking/plate_reader.py` – Fonctionnalité 2 : lecture de la plaque
- `parking/database.py` – Fonctionnalité 3 : pointage automatique (SQLite)
- `main.py` – interface graphique
