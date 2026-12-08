"""Tests für die Weboberfläche (PC und iPhone-Safari)"""

import json

import pytest

from app.bots.basis import Bericht
from app.datenbank import verbindung
from app.dienste import berichte as berichte_dienst
from app.dienste import todos


@pytest.fixture
def angemeldet(klient):
    klient.post("/anmelden", data={"key": "test-key"})
    return klient


# ---------------------------------------------------------------- Anmelden

def test_ohne_cookie_leitet_zum_anmelden(klient):
    antwort = klient.get("/", follow_redirects=False)

    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/anmelden"


def test_anmeldeformular_kommt(klient):
    antwort = klient.get("/anmelden")
    assert antwort.status_code == 200
    assert "Steward-Key" in antwort.text


def test_falscher_key_fuehrt_zurueck_zum_formular(klient):
    antwort = klient.post("/anmelden", data={"key": "falsch"}, follow_redirects=False)

    assert antwort.status_code == 303
    assert "fehler" in antwort.headers["location"]
    assert "steward_key" not in antwort.cookies


def test_fehlertext_kommt_nicht_aus_der_adresszeile(klient):
    antwort = klient.get("/anmelden?fehler=<script>alert(1)</script>")
    assert "<script>alert(1)" not in antwort.text
    assert "Der Key passt nicht." in antwort.text


def test_richtiger_key_setzt_das_cookie(klient):
    antwort = klient.post("/anmelden", data={"key": "test-key"}, follow_redirects=False)

    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/"
    # HttpOnly, damit der Key nicht per JavaScript auslesbar ist
    assert "httponly" in antwort.headers["set-cookie"].lower()


def test_abmelden_loescht_das_cookie(angemeldet):
    antwort = angemeldet.get("/abmelden", follow_redirects=False)

    assert antwort.status_code == 303
    assert angemeldet.get("/", follow_redirects=False).status_code == 303


@pytest.mark.parametrize("adresse", ["/todos", "/einkauf", "/verbrauch", "/einstellungen", "/modul/testmodul", "/bericht/1"])
def test_alle_seiten_brauchen_anmeldung(klient, adresse):
    antwort = klient.get(adresse, follow_redirects=False)
    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/anmelden"


@pytest.mark.parametrize("adresse", ["/modul/testmodul/lauf", "/todos", "/todos/1/umschalten",
                                     "/todos/1/loeschen", "/einkauf", "/einkauf/1/umschalten",
                                     "/einkauf/1/loeschen", "/einkauf/gekaufte-loeschen",
                                     "/einstellungen/akzent"])
def test_formulare_brauchen_anmeldung(klient, adresse):
    antwort = klient.post(adresse, follow_redirects=False)
    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/anmelden"


# ---------------------------------------------------------------- Module

def test_uebersicht_zeigt_die_module(angemeldet, kopf):
    angemeldet.post("/module/testmodul/lauf", headers=kopf)

    antwort = angemeldet.get("/")

    assert antwort.status_code == 200
    assert "Testmodul" in antwort.text
    assert "alles gut" in antwort.text           # Kurzfassung des letzten Berichts
    assert 'class="tabs"' in antwort.text


def test_kaputtes_modul_steht_oben_mit_warnung(angemeldet):
    for durchgang in range(3):
        angemeldet.post("/modul/kaputt/lauf")

    antwort = angemeldet.get("/")

    assert antwort.text.index("Kaputtes Modul") < antwort.text.index("Testmodul")
    assert "Lauf fehlgeschlagen" in antwort.text
    assert "1 Fehler" in antwort.text


def test_modul_detail_und_jetzt_ausfuehren(angemeldet):
    antwort = angemeldet.post("/modul/testmodul/lauf", follow_redirects=False)
    assert antwort.status_code == 303
    assert antwort.headers["location"] == "/modul/testmodul?ergebnis=ok"

    seite = angemeldet.get("/modul/testmodul?ergebnis=ok")
    assert "Fertig" in seite.text
    assert "Testbericht" in seite.text


def test_fehlgeschlagener_lauf_zeigt_den_grund(angemeldet):
    angemeldet.post("/modul/kaputt/lauf")
    seite = angemeldet.get("/modul/kaputt?ergebnis=fehler")

    assert "geht schief" in seite.text
    assert "Noch keine Berichte" in seite.text


def test_unbekanntes_modul_fuehrt_zur_uebersicht(angemeldet):
    antwort = angemeldet.get("/modul/gibtsnicht", follow_redirects=False)
    assert antwort.headers["location"] == "/"


# ---------------------------------------------------------------- Bericht

def test_bericht_oeffnen_markiert_als_gelesen(angemeldet):
    angemeldet.post("/modul/testmodul/lauf", follow_redirects=False)
    bericht = berichte_dienst.letzter_bericht("testmodul")
    assert berichte_dienst.anzahl_ungelesen("testmodul") == 1

    seite = angemeldet.get("/bericht/" + str(bericht["id"]))

    assert seite.status_code == 200
    assert "Testbericht" in seite.text
    assert "Zahl" in seite.text                  # Kennzahl
    assert "example.at" in seite.text            # Link wird mit Adresse angezeigt
    assert berichte_dienst.anzahl_ungelesen("testmodul") == 0


def test_alter_bericht_macht_neuere_nicht_gelesen(angemeldet):
    angemeldet.post("/modul/testmodul/lauf")
    alt = berichte_dienst.letzter_bericht("testmodul")
    # neuerer Bericht mit späterem Zeitpunkt
    neu = berichte_dienst.bericht_speichern("testmodul", Bericht(titel="Neuer"))
    verb = verbindung()
    verb.execute("UPDATE berichte SET zeitpunkt = ? WHERE id = ?", ("2999-01-01T00:00:00+01:00", neu["id"]))
    verb.commit()
    verb.close()

    angemeldet.get("/bericht/" + str(alt["id"]))

    assert berichte_dienst.anzahl_ungelesen("testmodul") == 1


def test_gefaehrliche_links_werden_nicht_verlinkt(angemeldet):
    bericht = Bericht(titel="Böse")
    bericht.eintrag_dazu(titel="Klick mich", text="<b>fett?</b>", link="javascript:alert(1)")
    gespeichert = berichte_dienst.bericht_speichern("testmodul", bericht)

    seite = angemeldet.get("/bericht/" + str(gespeichert["id"]))

    assert "javascript:" not in seite.text
    assert "<b>fett?</b>" not in seite.text
    assert "&lt;b&gt;fett?&lt;/b&gt;" in seite.text


def test_unbekannter_bericht_fuehrt_zur_uebersicht(angemeldet):
    antwort = angemeldet.get("/bericht/99999", follow_redirects=False)
    assert antwort.headers["location"] == "/"


# ---------------------------------------------------------------- Todos

def test_todo_anlegen_abhaken_loeschen(angemeldet):
    antwort = angemeldet.post("/todos", data={"inhalt": "Bewerbung abschicken", "faellig_am": "2026-12-07"},
                              follow_redirects=False)
    assert antwort.headers["location"] == "/todos"

    seite = angemeldet.get("/todos")
    assert "Bewerbung abschicken" in seite.text

    todo = todos.liste_holen()[0]
    assert todo["faellig_am"] == "2026-12-07"

    angemeldet.post("/todos/" + str(todo["id"]) + "/umschalten", data={"erledigte": "0"})
    assert todos.einzeln_holen(todo["id"])["erledigt"] == 1

    seite = angemeldet.get("/todos")
    assert "Erledigte (1)" in seite.text

    seite = angemeldet.get("/todos?erledigte=1")
    assert "Bewerbung abschicken" in seite.text

    antwort = angemeldet.post("/todos/" + str(todo["id"]) + "/loeschen", data={"erledigte": "1"},
                              follow_redirects=False)
    assert antwort.headers["location"] == "/todos?erledigte=1"
    assert todos.einzeln_holen(todo["id"]) is None


def test_leeres_todo_wird_nicht_angelegt(angemeldet):
    angemeldet.post("/todos", data={"inhalt": "   "})
    assert todos.liste_holen() == []


# ---------------------------------------------------------------- Kosten, Einstellungen

def test_kosten_seite(angemeldet, fake_modell):
    angemeldet.post("/modul/modellmodul/lauf")

    seite = angemeldet.get("/verbrauch")

    assert seite.status_code == 200
    assert "Tokens heute" in seite.text
    assert "Modellmodul" in seite.text
    assert "150" in seite.text                    # 100 ein + 50 aus vom Fake-Modell
    assert "Testmodul" not in seite.text          # Module ohne Verbrauch stehen nicht da


def test_akzentfarbe_waehlen(angemeldet):
    antwort = angemeldet.post("/einstellungen/akzent", data={"akzent": "petrol"}, follow_redirects=False)
    assert antwort.headers["location"] == "/einstellungen"

    seite = angemeldet.get("/einstellungen")
    assert 'class="akzent-petrol"' in seite.text


def test_unbekannte_akzentfarbe_wird_blau(angemeldet):
    angemeldet.post("/einstellungen/akzent", data={"akzent": '"><script>'})
    seite = angemeldet.get("/")
    assert 'class="akzent-blau"' in seite.text


# ---------------------------------------------------------------- Home-Bildschirm

def test_manifest_und_icons_ohne_anmeldung(klient):
    manifest = klient.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert json.loads(manifest.text)["display"] == "standalone"

    for adresse in ["/icon-180.png"]:
        bild = klient.get(adresse)
        assert bild.status_code == 200
        assert bild.headers["content-type"] == "image/png"
        assert bild.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_modul_seite_zeigt_neuesten_bericht_direkt(angemeldet):
    angemeldet.post("/modul/testmodul/lauf", follow_redirects=False)
    angemeldet.post("/modul/testmodul/lauf", follow_redirects=False)
    assert berichte_dienst.anzahl_ungelesen("testmodul") == 2

    seite = angemeldet.get("/modul/testmodul")

    # Kachel und Eintrag des neuesten Berichts stehen gleich auf der Seite
    assert "Zahl" in seite.text
    assert "Ein Eintrag" in seite.text
    assert "Früher" in seite.text
    assert 'id="vorlesen"' in seite.text
    # beide sind gleich alt (selbe Sekunde) - wichtig ist nur: nach dem Öffnen nichts mehr offen vom neuesten
    assert berichte_dienst.anzahl_ungelesen("testmodul") == 0


def test_vorzeichen_werden_eingefaerbt():
    from app.web import seiten

    assert seiten.vorzeichen_klasse("+1,8 %") == "gut"
    assert seiten.vorzeichen_klasse("-2,3 %") == "schlecht"
    assert seiten.vorzeichen_klasse("+0,0 %") == ""
    assert seiten.vorzeichen_klasse("–") == ""
    assert seiten.vorzeichen_klasse("10.184 $") == ""

    assert seiten.titel_mit_farbe("ASTS +6,1 %") == 'ASTS <span class="gut">+6,1 %</span>'
    assert seiten.titel_mit_farbe("RNDR -2,3 %") == 'RNDR <span class="schlecht">-2,3 %</span>'
    assert seiten.titel_mit_farbe("Kauf ASTS") == "Kauf ASTS"

    assert seiten.titel_klasse("Sicherheitswarnung") == "schlecht"
    assert seiten.titel_klasse("Handel pausiert") == "schlecht"
    assert seiten.titel_klasse("Bitte ansehen") == "mittelmaessig"
    assert seiten.titel_klasse("Alles ruhig") == ""
