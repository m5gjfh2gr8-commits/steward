"""
Einkaufsliste

Absichtlich ganz schlicht: ein Artikel ist nur ein Text und ein Haken "gekauft"
Kein Modell, keine Kategorien, keine Mengenfelder - "2x Milch" schreibt man einfach so hin
"""

from app.datenbank import verbindung, zeilen_zu_dicts
from app.zeit import jetzt_text

# so lang darf ein Artikel höchstens sein
MAX_LAENGE = 120


def anlegen(artikel):
    """
    Eingabe: Text des Artikels
    Ausgabe: der neue Eintrag als Dict, None wenn der Text leer ist
    """
    text = artikel.strip()[:MAX_LAENGE]
    if text == "":
        return None

    verb = verbindung()
    zeiger = verb.execute(
        "INSERT INTO einkauf (artikel, gekauft, erstellt_am) VALUES (?, 0, ?)",
        (text, jetzt_text()),
    )
    neue_id = zeiger.lastrowid
    verb.commit()
    verb.close()
    return einzeln_holen(neue_id)


def einzeln_holen(eintrag_id):
    verb = verbindung()
    zeile = verb.execute("SELECT * FROM einkauf WHERE id = ?", (eintrag_id,)).fetchone()
    verb.close()
    if zeile is None:
        return None
    return dict(zeile)


def liste_holen():
    """Offene zuerst in der Reihenfolge, in der sie eingetragen wurden, gekaufte danach"""
    verb = verbindung()
    zeilen = verb.execute("SELECT * FROM einkauf ORDER BY gekauft ASC, id ASC").fetchall()
    verb.close()
    return zeilen_zu_dicts(zeilen)


def aendern(eintrag_id, artikel=None, gekauft=None):
    vorhanden = einzeln_holen(eintrag_id)
    if vorhanden is None:
        return None

    if artikel is None:
        artikel = vorhanden["artikel"]
    else:
        artikel = artikel.strip()[:MAX_LAENGE]
        if artikel == "":
            artikel = vorhanden["artikel"]

    if gekauft is None:
        gekauft = vorhanden["gekauft"]

    verb = verbindung()
    verb.execute("UPDATE einkauf SET artikel = ?, gekauft = ? WHERE id = ?",
                 (artikel, int(gekauft), eintrag_id))
    verb.commit()
    verb.close()
    return einzeln_holen(eintrag_id)


def umschalten(eintrag_id):
    """Gekauft <-> offen. Ausgabe: der geänderte Eintrag, None wenn es ihn nicht gibt"""
    vorhanden = einzeln_holen(eintrag_id)
    if vorhanden is None:
        return None
    return aendern(eintrag_id, gekauft=not bool(vorhanden["gekauft"]))


def loeschen(eintrag_id):
    verb = verbindung()
    zeiger = verb.execute("DELETE FROM einkauf WHERE id = ?", (eintrag_id,))
    geloescht = zeiger.rowcount
    verb.commit()
    verb.close()
    return geloescht > 0


def gekaufte_loeschen():
    """Räumt alles weg, was abgehakt ist. Ausgabe: wie viele Einträge gelöscht wurden"""
    verb = verbindung()
    zeiger = verb.execute("DELETE FROM einkauf WHERE gekauft = 1")
    geloescht = zeiger.rowcount
    verb.commit()
    verb.close()
    return geloescht
