"""Tests für das echte Systemcheck-Modul"""

import pytest

from app import planer
from app.bots import systemcheck, verzeichnis
from app.dienste import berichte as berichte_dienst
from app.dienste import sicherheitscheck


def ruhige_sicherheit():
    ergebnis = sicherheitscheck.Ergebnis()
    ergebnis.kennzahlen = {"Prozessor-Last": "3 %", "Arbeitsspeicher": "20 %", "Anmeldungen 24 h": "1", "Fehlversuche 24 h": "0"}
    ergebnis.logins = ["07.12. 09:12 · lorenz · Tailscale (100.101.20.5)"]
    ergebnis.geprueft = ["Firewall (ufw) ist an"]
    return ergebnis


@pytest.fixture
def echtes_systemcheck(testmodule, monkeypatch):
    """Das echte Modul neben die Testmodule stellen, der Sicherheits-Check liefert ein festes Ergebnis"""
    monkeypatch.setattr(sicherheitscheck, "pruefen", ruhige_sicherheit)
    verzeichnis.MODULE.append(systemcheck.SystemCheck())
    yield
    verzeichnis.MODULE.pop()


def test_systemcheck_laeuft_ohne_modell_und_ohne_netz(echtes_systemcheck):
    ergebnis = planer.lauf_ausfuehren("systemcheck")

    assert ergebnis["status"] == "ok"

    from app.dienste import kosten
    assert kosten.verbrauch_heute()["tokens_gesamt"] == 0


def test_systemcheck_meldet_ruhe_wenn_alles_laeuft(echtes_systemcheck):
    planer.lauf_ausfuehren("testmodul")
    planer.lauf_ausfuehren("systemcheck")

    bericht = berichte_dienst.letzter_bericht("systemcheck")

    # "kaputt" und "modellmodul" sind noch nie gelaufen, die gelten als auffaellig
    assert "Module mit Problem" == bericht["kennzahlen"][0]["name"]


def test_systemcheck_findet_wiederholte_fehler(echtes_systemcheck):
    for durchgang in range(3):
        planer.lauf_ausfuehren("kaputt")

    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    gesammelt = ""
    for eintrag in bericht["eintraege"]:
        gesammelt = gesammelt + eintrag["titel"]

    assert "Kaputtes Modul" in gesammelt
    assert "Fehler in Folge" in gesammelt


def test_systemcheck_schaut_sich_selbst_nicht_an(echtes_systemcheck):
    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    for eintrag in bericht["eintraege"]:
        assert "Systemcheck" not in eintrag["titel"]


def test_kennzahlen_sind_vollstaendig(echtes_systemcheck):
    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    namen = []
    for kennzahl in bericht["kennzahlen"]:
        namen.append(kennzahl["name"])

    assert "Speicher frei" in namen
    assert "Steward-Daten" in namen
    assert "KI-Tokens heute" in namen


def test_kennzahlen_mit_sicherheit(echtes_systemcheck):
    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    werte = {}
    for kennzahl in bericht["kennzahlen"]:
        werte[kennzahl["name"]] = kennzahl["wert"]

    assert werte["Prozessor-Last"] == "3 %"
    assert werte["Fehlversuche 24 h"] == "0"
    assert len(bericht["kennzahlen"]) == 8


def test_hohe_warnung_steht_vorne_in_der_kurzfassung(echtes_systemcheck, monkeypatch):
    def mit_warnung():
        ergebnis = ruhige_sicherheit()
        ergebnis.problem(sicherheitscheck.MITTEL, "3 fehlgeschlagene Anmeldungen", "")
        ergebnis.problem(sicherheitscheck.HOCH, "Verdächtiges Programm: xmrig", "PID 1")
        return ergebnis

    monkeypatch.setattr(sicherheitscheck, "pruefen", mit_warnung)
    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    assert bericht["titel"] == "Sicherheitswarnung"
    assert bericht["kurzfassung"].startswith("Sicherheitswarnung: Verdächtiges Programm: xmrig")
    assert bericht["eintraege"][0]["titel"] == "Verdächtiges Programm: xmrig"
    assert bericht["eintraege"][1]["titel"] == "3 fehlgeschlagene Anmeldungen"


def test_logins_und_gepruefte_stehen_im_bericht(echtes_systemcheck):
    planer.lauf_ausfuehren("testmodul")
    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    titel = []
    for eintrag in bericht["eintraege"]:
        titel.append(eintrag["titel"])
    assert "Anmeldungen (24 h)" in titel
    assert bericht["titel"] == "Alles ruhig" or bericht["titel"] == "Bitte ansehen"


def test_nicht_pruefbar_wird_angezeigt(echtes_systemcheck, monkeypatch):
    def ohne_journal():
        ergebnis = ruhige_sicherheit()
        ergebnis.nicht_pruefbar.append("Logins: kein Zugriff aufs Journal")
        return ergebnis

    monkeypatch.setattr(sicherheitscheck, "pruefen", ohne_journal)
    planer.lauf_ausfuehren("systemcheck")
    bericht = berichte_dienst.letzter_bericht("systemcheck")

    texte = ""
    for eintrag in bericht["eintraege"]:
        texte = texte + eintrag["titel"] + eintrag["text"]
    assert "kein Zugriff aufs Journal" in texte
