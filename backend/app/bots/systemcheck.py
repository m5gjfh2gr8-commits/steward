"""
Modul: Systemcheck

Das Überwachungs-Modul. Zwei Teile:
1. Steward selbst: welche Module seit zu langer Zeit nicht mehr durchgekommen sind oder
   wiederholt scheitern, Plattenplatz, Datenbankgröße, Token-Verbrauch
2. Sicherheit des Servers (app/dienste/sicherheitscheck.py): Logins, CPU, Arbeitsspeicher,
   offene Ports, Firewall, Benutzerkonten, Updates

Braucht kein Modell und kein Internet, kostet also nichts
"""

import os
import shutil

from app.bots.basis import Bericht, Modul
from app.config import EINSTELLUNGEN
from app.dienste import berichte as berichte_dienst
from app.dienste import kosten, sicherheitscheck
from app.zeit import stunden_seit

# ab wie vielen Stunden ohne erfolgreichen Lauf ein Modul als auffällig gilt
GRENZE_STUNDEN = 36


class SystemCheck(Modul):
    name = "systemcheck"
    anzeigename = "Systemcheck"
    beschreibung = "Überwacht die anderen Module, Plattenplatz, Token-Verbrauch und die Sicherheit des Servers"
    zeitplan = {"hour": "*", "minute": 5}
    symbol = "waveform.path.ecg"
    braucht_modell = False

    def lauf(self):
        auffaellige = module_pruefen(self.name)
        platz = platzangabe()
        db_groesse = datenbankgroesse_mb()
        verbrauch = kosten.verbrauch_heute()
        sicherheit = sicherheitscheck.pruefen()

        bericht = Bericht(titel="Systemcheck")

        # Reihenfolge = Reihenfolge der Kacheln in der App, je zwei nebeneinander
        bericht.kennzahl_dazu("Module mit Problem", len(auffaellige))
        bericht.kennzahl_dazu("Speicher frei", platz_text(platz))
        bericht.kennzahl_dazu("Prozessor-Last", sicherheit.kennzahlen.get("Prozessor-Last", "–"))
        bericht.kennzahl_dazu("Arbeitsspeicher", sicherheit.kennzahlen.get("Arbeitsspeicher", "–"))
        bericht.kennzahl_dazu("Anmeldungen 24 h", sicherheit.kennzahlen.get("Anmeldungen 24 h", "–"))
        bericht.kennzahl_dazu("Fehlversuche 24 h", sicherheit.kennzahlen.get("Fehlversuche 24 h", "–"))
        bericht.kennzahl_dazu("Steward-Daten", komma(db_groesse) + " MB")
        bericht.kennzahl_dazu("KI-Tokens heute", verbrauch["tokens_gesamt"])

        # Einträge: Wichtiges zuerst
        for problem in sicherheit.sortierte_probleme():
            bericht.eintrag_dazu(titel=problem["titel"], text=problem["text"])

        for meldung in auffaellige:
            bericht.eintrag_dazu(titel=meldung)

        platz_knapp = platz is not None and platz < 2
        if platz_knapp:
            bericht.eintrag_dazu(titel="Speicher fast voll", text=komma(platz) + " GB frei")

        if len(sicherheit.nicht_pruefbar) > 0:
            bericht.eintrag_dazu(titel="Nicht prüfbar", text="\n".join(sicherheit.nicht_pruefbar))

        if len(sicherheit.logins) > 0:
            bericht.eintrag_dazu(titel="Anmeldungen (24 h)", text="\n".join(sicherheit.logins[-10:]))

        titel_und_kurzfassung(bericht, sicherheit, auffaellige, platz_knapp)
        return bericht


def titel_und_kurzfassung(bericht, sicherheit, auffaellige, platz_knapp):
    """Die Kurzfassung steht in der Modul-Liste, darum kommt das Wichtigste nach vorne"""
    hohe = []
    for problem in sicherheit.sortierte_probleme():
        if problem["stufe"] == sicherheitscheck.HOCH:
            hohe.append(problem["titel"])

    if len(hohe) > 0:
        bericht.titel = "Sicherheitswarnung"
        text = "Sicherheitswarnung: " + hohe[0]
        if len(hohe) > 1:
            text = text + " (+" + str(len(hohe) - 1) + ")"
        bericht.kurzfassung = text
        return

    teile = []
    if len(auffaellige) > 0:
        teile.append(anzahl_text(len(auffaellige), "Modul mit Problem", "Module mit Problem"))
    for problem in sicherheit.sortierte_probleme():
        teile.append(problem["titel"])
    if platz_knapp:
        teile.append("Speicher fast voll")

    if len(teile) > 0:
        bericht.titel = "Bitte ansehen"
        bericht.kurzfassung = " · ".join(teile[:2])
        if len(teile) > 2:
            bericht.kurzfassung = bericht.kurzfassung + " (+" + str(len(teile) - 2) + ")"
        return

    bericht.titel = "Alles ruhig"
    if len(sicherheit.nicht_pruefbar) > 0:
        bericht.kurzfassung = "Sicherheit nur teilweise geprüft"
    else:
        bericht.kurzfassung = "Nichts Auffälliges"


def anzahl_text(anzahl, einzahl, mehrzahl):
    if anzahl == 1:
        return "1 " + einzahl
    return str(anzahl) + " " + mehrzahl


def module_pruefen(eigener_name):
    """Ausgabe: Liste mit Textzeilen zu Modulen, die auffallen"""
    auffaellige = []

    for zustand in berichte_dienst.zustand_aller_module():
        if zustand["name"] == eigener_name:
            continue

        if zustand["letzter_erfolg"] is None:
            auffaellige.append(zustand["anzeigename"] + ": noch nie gelaufen")
        else:
            stunden = stunden_seit(zustand["letzter_erfolg"])
            if stunden is not None and stunden > GRENZE_STUNDEN:
                auffaellige.append(zustand["anzeigename"] + ": letzter Erfolg vor " + str(int(stunden)) + " Stunden")

        # auch prüfen wenn es noch nie erfolgreich war - wiederholte Fehler sind das schärfere Signal
        if zustand["fehler_in_folge"] >= 3:
            auffaellige.append(zustand["anzeigename"] + ": " + str(zustand["fehler_in_folge"]) + " Fehler in Folge")

    return auffaellige


def platz_text(platz):
    if platz is None:
        return "–"
    return komma(platz) + " GB"


def komma(zahl):
    """3.0 -> 3,0 - Dezimalkomma wie überall sonst in der App"""
    return str(zahl).replace(".", ",")


def platzangabe():
    """Ausgabe: freier Plattenplatz in GB, gerundet, None wenn nicht ermittelbar"""
    try:
        ordner = os.path.dirname(os.path.abspath(EINSTELLUNGEN.db_pfad))
        if ordner == "":
            ordner = "."
        belegung = shutil.disk_usage(ordner)
    except OSError:
        return None

    return round(belegung.free / (1024 ** 3), 1)


def datenbankgroesse_mb():
    if not os.path.exists(EINSTELLUNGEN.db_pfad):
        return 0.0
    groesse = os.path.getsize(EINSTELLUNGEN.db_pfad)
    return round(groesse / (1024 ** 2), 2)
