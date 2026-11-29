"""Application de pointage d'un parking intelligent avec reconnaissance des plaques tunisiennes.
Interface Tkinter conforme à la maquette du sujet."""
import tkinter as tk
from datetime import datetime
from tkinter import ttk

import cv2
from PIL import Image, ImageTk

from parking.database import ParkingDB, FMT
from parking.detector import CarDetector
from parking.plate_reader import PlateReader

BLEU, VERT, ROUGE = "#1d4ed8", "#16a34a", "#dc2626"
SIDEBAR, FOND = "#111827", "#eef2f7"
LARGEUR, HAUTEUR = 430, 270


def affichage(plaque):
    """Même texte, avec une marque invisible pour que « 211 تونس 1025 » s'affiche dans cet ordre."""
    return plaque.replace("تونس ", "تونس\u200e ")


COLONNES = (40, 100, 190, 100, 100, 100, 110, 80)


class ChampIndice(tk.Entry):
    """Champ de saisie avec texte indicatif gris à l'intérieur."""

    def __init__(self, parent, indice, largeur, rappel):
        super().__init__(parent, width=largeur, relief="solid", bd=1, fg="#94a3b8")
        self.indice, self.rappel, self.vide = indice, rappel, True
        self.insert(0, indice)
        self.bind("<FocusIn>", self._entree)
        self.bind("<FocusOut>", self._sortie)
        self.bind("<KeyRelease>", lambda e: self.rappel())

    def _entree(self, _):
        if self.vide:
            self.delete(0, "end")
            self.config(fg="black")
            self.vide = False

    def _sortie(self, _):
        if not self.get():
            self.vide = True
            self.config(fg="#94a3b8")
            self.insert(0, self.indice)

    def valeur(self):
        return "" if self.vide else self.get().strip()


class Source:
    """Caméra ou image importée."""

    def __init__(self):
        self.cap, self.static = None, None

    def demarrer(self, index):
        self.arreter()
        self.cap = cv2.VideoCapture(index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        if not self.cap.isOpened():
            self.cap = None
        return self.cap is not None

    def figer(self, frame):
        """Capturer : garde l'image capturée."""
        self.arreter()
        self.static = frame.copy()

    def arreter(self):
        if self.cap:
            self.cap.release()
        self.cap, self.static = None, None

    def actif(self):
        return self.cap is not None or self.static is not None

    def lire(self):
        if self.cap:
            ok, f = self.cap.read()
            return f if ok else None
        return None if self.static is None else self.static.copy()


class CameraPanel(tk.Frame):
    def __init__(self, parent, titre, app, index):
        super().__init__(parent, bg="white", highlightbackground="#cbd5e1", highlightthickness=1)
        self.app, self.index, self.source = app, index, Source()
        self.frame, self.boxes, self.plaque, self.n = None, [], None, 0
        entete = tk.Frame(self, bg=BLEU)
        entete.pack(fill="x")
        tk.Label(entete, text="📹 " + titre, bg=BLEU, fg="white", font=("Segoe UI", 10, "bold")).pack(side="left", padx=6, pady=3)
        self.live = tk.Label(entete, text="● Hors ligne", bg=BLEU, fg="#cbd5e1", font=("Segoe UI", 8))
        self.live.pack(side="right", padx=6)
        self.video = tk.Label(self, bg="#0f172a", fg="white", text="Pas de signal")
        self.video.pack()
        self.video.config(width=LARGEUR // 7, height=HAUTEUR // 15)
        self.badge = tk.Label(self, bg="#16a34a", fg="white", font=("Segoe UI", 10, "bold"), padx=8)
        self.boutons = tk.Frame(self, bg="white")
        self.boutons.pack(fill="x", pady=5)

    def bouton(self, texte, cmd, couleur="#e2e8f0", fg="black"):
        tk.Button(self.boutons, text=texte, command=cmd, bg=couleur, fg=fg, relief="flat",
                  padx=8, pady=4, cursor="hand2").pack(side="left", padx=3)

    def demarrer(self):
        ok = self.source.demarrer(self.index)
        self.plaque, self.boxes = None, []
        self.badge.place_forget()
        return ok

    def analyser(self):
        """Fonctionnalités 1 et 2 : détecter la voiture, localiser/améliorer/lire la plaque."""
        if self.frame is None:
            return None
        self.boxes = self.app.detector.detect(self.frame)
        self.plaque = None
        self.badge.place_forget()
        H, W = self.frame.shape[:2]
        if self.boxes:  # marge élargie en bas pour ne jamais couper la plaque
            x1, y1, x2, y2 = self.boxes[0]
            mx, my = int(0.10 * (x2 - x1)), int(0.15 * (y2 - y1))
            ox, oy, fx, fy = max(x1 - mx, 0), max(y1 - my, 0), min(x2 + mx, W), min(y2 + my, H)
            self.plaque = self.app.reader.lire(self.frame[oy:fy, ox:fx], offset=(ox, oy))
        if self.plaque is None:  # secours : recherche sur toute l'image
            self.plaque = self.app.reader.lire(self.frame, offset=(0, 0))

        if self.plaque is None:
            return None
        self.badge.config(text=f"✔ Plaque détectée : {affichage(self.plaque.text)}")
        self.badge.place(in_=self.video, relx=0.5, rely=0.96, anchor="s")
        return self.plaque

    def rafraichir(self):
        self.live.config(text="● En direct" if self.source.actif() else "● Hors ligne",
                         fg="#4ade80" if self.source.actif() else "#cbd5e1")
        f = self.source.lire()
        if f is None:
            return
        self.frame = f
        self.n += 1
        if self.n % 15 == 0:  # rectangle autour de la voiture, en continu
            self.boxes = self.app.detector.detect(f)
        img = f.copy()
        for (x1, y1, x2, y2) in self.boxes:
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 200, 0), 3)
        if self.plaque:
            a, b, c, d = self.plaque.box
            cv2.rectangle(img, (a, b), (c, d), (0, 0, 255), 2)
        img = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (LARGEUR, HAUTEUR))
        photo = ImageTk.PhotoImage(Image.fromarray(img))
        self.video.config(image=photo, text="", width=LARGEUR, height=HAUTEUR)
        self.video.image = photo


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Parking Intelligent – Monitoring / Gestion du Parking")
        self.geometry("1320x780")
        self.configure(bg=FOND)
        self.db = ParkingDB()
        self.detector = CarDetector()
        self.reader = PlateReader()
        self._sidebar()
        self._contenu()
        self.maj_tableau()
        self._boucle()

    # ---------- barre latérale ----------
    def _sidebar(self):
        sb = tk.Frame(self, bg=SIDEBAR, width=190)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)
        tk.Label(sb, text="🚗 Parking Intelligent\n    Smart Parking", bg=SIDEBAR, fg="white",
                 font=("Segoe UI", 10, "bold"), justify="left").pack(anchor="w", padx=10, pady=15)
        menu = ["🏠  Tableau de bord", "📹  Caméras", "🕘  Historique", "📊  Pointages",
                "📋  Rapports", "⚙  Paramètres", "ℹ  À propos"]
        for t in menu:
            actif = t.endswith("Pointages")
            tk.Button(sb, text=t, anchor="w", relief="flat", padx=12, pady=6,
                      bg=BLEU if actif else SIDEBAR, fg="white", activebackground=BLEU,
                      activeforeground="white", cursor="hand2").pack(fill="x", padx=8, pady=1)
        bas = tk.Frame(sb, bg=SIDEBAR)
        bas.pack(side="bottom", fill="x", padx=8, pady=10)
        tk.Button(bas, text="⏻  Se déconnecter", bg="#1f2937", fg="#f87171",
                  relief="flat", pady=6, cursor="hand2").pack(fill="x", pady=(8, 0))
        self.en_ligne = tk.Label(bas, bg="#1f2937", fg="white", font=("Segoe UI", 8), justify="left", anchor="w")
        self.en_ligne.pack(fill="x")

    # ---------- contenu ----------
    def _contenu(self):
        droite = tk.Frame(self, bg=FOND)
        droite.pack(side="left", fill="both", expand=True)
        haut = tk.Frame(droite, bg="white")
        haut.pack(fill="x")
        tk.Label(haut, text=" P ", bg=BLEU, fg="white", font=("Segoe UI", 13, "bold")).pack(side="left", padx=10, pady=6)
        tk.Label(haut, text="Monitoring / Gestion du Parking", bg="white", font=("Segoe UI", 14, "bold")).pack(side="left")
        tk.Label(haut, text="👤 Admin ▾", bg="white").pack(side="right", padx=12)
        tk.Label(haut, text="🔔", bg="white").pack(side="right")
        tk.Label(haut, text="Genio  |", bg="white", fg=BLEU, font=("Segoe UI", 11, "bold")).pack(side="right", padx=10)

        zone = tk.Frame(droite, bg=FOND, padx=10, pady=8)
        zone.pack(fill="both", expand=True)
        cams = tk.Frame(zone, bg=FOND)
        cams.pack(fill="x")
        self.entree = CameraPanel(cams, "Caméra Entrée", self, 0)
        self.entree.pack(side="left", padx=4)
        self.sortie = CameraPanel(cams, "Caméra Sortie", self, 1)
        self.sortie.pack(side="left", padx=4)
        self.entree.bouton("▶ Démarrer Caméra", self.demarrer_cameras, BLEU, "white")
        self.entree.bouton("📷 Capturer", self.capturer)
        self.entree.bouton("➜ Pointer Entrée", self.pointer_entree, VERT, "white")
        self.sortie.bouton("⇦ Pointer Sortie", self.pointer_sortie, ROUGE, "white")

        res = tk.Frame(cams, bg="white", highlightbackground="#cbd5e1", highlightthickness=1, padx=12, pady=8)
        res.pack(side="left", padx=4, fill="y")
        tk.Label(res, text="📶 Résumé du Parking", bg="white", fg=BLEU, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.delta_in = self.delta_out = 0
        self.lbl_in, self.lbl_out, self.lbl_places = (tk.Label(res, bg="white", font=("Segoe UI", 18, "bold")) for _ in range(3))
        self.fl_in, self.fl_out = (tk.Label(res, bg="white", fg=VERT, font=("Segoe UI", 9, "bold")) for _ in range(2))
        for t, l, fl in (("🚗 Véhicules en Entrée", self.lbl_in, self.fl_in), ("🚙 Véhicules en Sortie", self.lbl_out, self.fl_out),
                         ("🅿 Places Disponibles", self.lbl_places, None)):
            tk.Label(res, text=t, bg="white", fg="#475569").pack(anchor="w", pady=(10, 0))
            ligne = tk.Frame(res, bg="white")
            ligne.pack(fill="x")
            l.pack(in_=ligne, side="left")
            l.lift()
            if fl:
                fl.pack(in_=ligne, side="right", padx=(12, 0))
                fl.lift()
        self.barre = ttk.Progressbar(res, length=150, maximum=100)
        self.barre.pack(anchor="w", pady=4)

        histo = tk.Frame(zone, bg="white", highlightbackground="#cbd5e1", highlightthickness=1, padx=8, pady=6)
        histo.pack(fill="both", expand=True, pady=8)
        tk.Label(histo, text="☰ Historique des Pointages", bg="white", fg=BLEU, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        barre = tk.Frame(histo, bg="white")
        barre.pack(fill="x", pady=4)
        self.recherche = ChampIndice(barre, "🔍  Rechercher une plaque...", 32, self.maj_tableau)
        self.recherche.pack(side="left", ipady=3)
        self.date_filtre = ChampIndice(barre, "📅  Filtrer par date  ▾", 22, self.maj_tableau)
        self.date_filtre.pack(side="right", ipady=3)

        corps = tk.Frame(histo, bg="white")
        corps.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(corps, bg="white", highlightthickness=0, height=170)
        asc = ttk.Scrollbar(corps, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=asc.set)
        asc.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.lignes = tk.Frame(self.canvas, bg="white")
        fenetre = self.canvas.create_window((0, 0), window=self.lignes, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(fenetre, width=e.width))
        self.lignes.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        for i, w in enumerate(COLONNES):
            self.lignes.grid_columnconfigure(i, minsize=w, weight=1)

    # ---------- actions ----------
    def demarrer_cameras(self):
        self.entree.demarrer()
        self.sortie.demarrer()

    def capturer(self):
        """Fonctionnalité 1 : capturer une image, détecter la voiture, afficher le rectangle."""
        if self.entree.frame is not None:
            self.entree.source.figer(self.entree.frame)
        self.entree.analyser()

    def pointer_entree(self):
        p = self.entree.analyser()
        if p:
            if self.db.pointer_entree(p.text)[0]:
                self.delta_in += 1
            self.maj_tableau()

    def pointer_sortie(self):
        cam = self.sortie if self.sortie.source.actif() else self.entree
        p = cam.analyser()
        if p:
            if self.db.pointer_sortie(p.text)[0]:
                self.delta_out += 1
            self.maj_tableau()

    def maj_tableau(self):
        for w in self.lignes.winfo_children():
            w.destroy()
        for i, t in enumerate(("#", "Date", "Immatriculations", "Entrée", "Sortie", "Durée", "Statut", "Actions")):
            tk.Label(self.lignes, text=t, bg="white", fg="#334155", font=("Segoe UI", 9, "bold")).grid(row=0, column=i, pady=4)
        try:
            jour = datetime.strptime(self.date_filtre.valeur(), "%d/%m/%Y").strftime("%Y-%m-%d")
        except ValueError:
            jour = None
        for n, r in enumerate(self.db.historique(self.recherche.valeur(), jour), start=1):
            e = datetime.strptime(r["entree"], FMT)
            s = datetime.strptime(r["sortie"], FMT) if r["sortie"] else None
            valeurs = (r["id"], e.strftime("%d/%m/%Y"), affichage(r["plaque"]), e.strftime("%H:%M:%S"),
                       s.strftime("%H:%M:%S") if s else "—", r["duree"] or "")
            for i, v in enumerate(valeurs):
                tk.Label(self.lignes, text=str(v), bg="white").grid(row=n, column=i, pady=5)
            pastille = ("Terminé", "#bbf7d0", "#15803d") if s else ("En cours", "#fde68a", "#b45309")
            tk.Label(self.lignes, text=pastille[0], bg=pastille[1], fg=pastille[2], padx=10,
                     font=("Segoe UI", 9, "bold")).grid(row=n, column=6)
            tk.Button(self.lignes, text="👁", bg=BLEU, fg="white", relief="flat", width=3).grid(row=n, column=7)
        ent, sor = self.db.stats()
        libres = self.db.places_disponibles()
        self.lbl_in.config(text=str(ent), fg="black")
        self.lbl_out.config(text=str(sor), fg="black")
        self.fl_in.config(text=f"↑ +{self.delta_in}")
        self.fl_out.config(text=f"↑ +{self.delta_out}")
        self.lbl_places.config(text=f"{libres} / {self.db.capacite}")
        self.barre["value"] = (self.db.capacite - libres) / self.db.capacite * 100

    def _boucle(self):
        self.entree.rafraichir()
        self.sortie.rafraichir()
        self.en_ligne.config(text="● En ligne\n" + datetime.now().strftime("%d/%m/%Y  %H:%M:%S"), fg="#4ade80")
        self.after(40, self._boucle)


if __name__ == "__main__":
    App().mainloop()
