"""Base SQLite : enregistrement des entrées / sorties des véhicules."""
import sqlite3
from datetime import datetime

FMT = "%Y-%m-%d %H:%M:%S"


def format_duree(delta):
    minutes = int(delta.total_seconds() // 60)
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}min" if h else f"{m} min"


class ParkingDB:
    def __init__(self, path="parking.db", capacite=30):
        self.capacite = capacite
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS pointages (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   plaque TEXT NOT NULL,
                   entree TEXT NOT NULL,
                   sortie TEXT,
                   duree TEXT)"""
        )
        self.conn.commit()

    def deja_present(self, plaque):
        r = self.conn.execute(
            "SELECT id FROM pointages WHERE plaque=? AND sortie IS NULL", (plaque,)
        ).fetchone()
        return r is not None

    def pointer_entree(self, plaque):
        """Retourne (ok, message)."""
        if self.deja_present(plaque):
            return False, f"{plaque} est déjà enregistré dans le parking."
        self.conn.execute(
            "INSERT INTO pointages (plaque, entree) VALUES (?, ?)",
            (plaque, datetime.now().strftime(FMT)),
        )
        self.conn.commit()
        return True, f"Entrée enregistrée : {plaque}"

    def pointer_sortie(self, plaque):
        """Retourne (ok, message)."""
        r = self.conn.execute(
            "SELECT id, entree FROM pointages WHERE plaque=? AND sortie IS NULL "
            "ORDER BY id DESC LIMIT 1",
            (plaque,),
        ).fetchone()
        if r is None:
            return False, f"Aucune entrée trouvée pour {plaque}."
        now = datetime.now()
        duree = format_duree(now - datetime.strptime(r["entree"], FMT))
        self.conn.execute(
            "UPDATE pointages SET sortie=?, duree=? WHERE id=?",
            (now.strftime(FMT), duree, r["id"]),
        )
        self.conn.commit()
        return True, f"Sortie enregistrée : {plaque} (durée {duree})"

    def historique(self, recherche="", jour=None):
        """jour : 'AAAA-MM-JJ' pour filtrer par date, sinon tout."""
        sql, params = "SELECT * FROM pointages WHERE plaque LIKE ?", [f"%{recherche}%"]
        if jour:
            sql += " AND substr(entree, 1, 10) = ?"
            params.append(jour)
        return self.conn.execute(sql + " ORDER BY id DESC", params).fetchall()

    def stats(self):
        today = datetime.now().strftime("%Y-%m-%d") + "%"
        entrees = self.conn.execute(
            "SELECT COUNT(*) FROM pointages WHERE entree LIKE ?", (today,)
        ).fetchone()[0]
        sorties = self.conn.execute(
            "SELECT COUNT(*) FROM pointages WHERE sortie LIKE ?", (today,)
        ).fetchone()[0]
        return entrees, sorties

    def places_disponibles(self):
        n = self.conn.execute(
            "SELECT COUNT(*) FROM pointages WHERE sortie IS NULL"
        ).fetchone()[0]
        return self.capacite - n
