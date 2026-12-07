"""Tests für die Einkaufsliste: Dienst, JSON-Adressen und Seite"""

import pytest

from app.dienste import einkauf


@pytest.fixture
def angemeldet(klient):
    klient.post("/anmelden", data={"key": "test-key"})
    return klient


# ---------------------------------------------------------------- Dienst

def test_anlegen_und_liste():
    einkauf.anlegen("Milch")
    einkauf.anlegen("  2x Brot  ")

    liste = einkauf.liste_holen()
    assert len(liste) == 2
    assert liste[0]["artikel"] == "Milch"
    assert liste[1]["artikel"] == "2x Brot"
    assert liste[0]["gekauft"] == 0


def test_leerer_artikel_wird_nicht_angelegt():
    assert einkauf.anlegen("   ") is None
    assert einkauf.liste_holen() == []


def test_zu_langer_artikel_wird_gekuerzt():
    eintrag = einkauf.anlegen("x" * 500)
    assert len(eintrag["artikel"]) == einkauf.MAX_LAENGE


def test_gekaufte_rutschen_nach_unten():
    milch = einkauf.anlegen("Milch")
    einkauf.anlegen("Brot")

    einkauf.umschalten(milch["id"])

    liste = einkauf.liste_holen()
    assert liste[0]["artikel"] == "Brot"
    assert liste[1]["artikel"] == "Milch"
    assert liste[1]["gekauft"] == 1


def test_umschalten_hin_und_zurueck():
    eintrag = einkauf.anlegen("Eier")

    assert einkauf.umschalten(eintrag["id"])["gekauft"] == 1
    assert einkauf.umschalten(eintrag["id"])["gekauft"] == 0
    assert einkauf.umschalten(99999) is None


def test_gekaufte_loeschen_laesst_offene_stehen():
    milch = einkauf.anlegen("Milch")
    brot = einkauf.anlegen("Brot")
    einkauf.anlegen("Käse")
    einkauf.umschalten(milch["id"])
    einkauf.umschalten(brot["id"])

    assert einkauf.gekaufte_loeschen() == 2

    liste = einkauf.liste_holen()
    assert len(liste) == 1
    assert liste[0]["artikel"] == "Käse"


# ---------------------------------------------------------------- JSON für die App

def test_json_adressen(klient, kopf):
    antwort = klient.post("/einkaufsliste", json={"artikel": "Butter"}, headers=kopf)
    assert antwort.status_code == 200
    nummer = antwort.json()["id"]

    antwort = klient.patch("/einkaufsliste/" + str(nummer), json={"gekauft": True}, headers=kopf)
    assert antwort.json()["gekauft"] == 1

    assert klient.get("/einkaufsliste", headers=kopf).json()[0]["artikel"] == "Butter"

    antwort = klient.delete("/einkaufsliste/gekaufte", headers=kopf)
    assert antwort.json()["gelöscht"] == 1
    assert klient.get("/einkaufsliste", headers=kopf).json() == []


def test_json_braucht_key(klient):
    assert klient.get("/einkaufsliste").status_code == 401


def test_json_leerer_artikel(klient, kopf):
    antwort = klient.post("/einkaufsliste", json={"artikel": " "}, headers=kopf)
    assert antwort.status_code == 422


# ---------------------------------------------------------------- Seite

def test_seite_braucht_anmeldung(klient):
    antwort = klient.get("/einkauf", follow_redirects=False)
    assert antwort.headers["location"] == "/anmelden"

    antwort = klient.post("/einkauf", data={"artikel": "Milch"}, follow_redirects=False)
    assert antwort.headers["location"] == "/anmelden"
    assert einkauf.liste_holen() == []


def test_seite_leer(angemeldet):
    seite = angemeldet.get("/einkauf")
    assert seite.status_code == 200
    assert 'name="artikel"' in seite.text
    assert 'aria-current="page"' in seite.text


def test_seite_anlegen_abhaken_entfernen(angemeldet):
    antwort = angemeldet.post("/einkauf", data={"artikel": "Milch"}, follow_redirects=False)
    assert antwort.headers["location"] == "/einkauf"

    seite = angemeldet.get("/einkauf")
    assert "Milch" in seite.text

    eintrag = einkauf.liste_holen()[0]
    angemeldet.post("/einkauf/" + str(eintrag["id"]) + "/umschalten")
    assert einkauf.einzeln_holen(eintrag["id"])["gekauft"] == 1

    seite = angemeldet.get("/einkauf")
    assert "Gekaufte entfernen" in seite.text

    angemeldet.post("/einkauf/gekaufte-loeschen")
    assert einkauf.liste_holen() == []


def test_seite_einzeln_loeschen(angemeldet):
    eintrag = einkauf.anlegen("Zahnpasta")
    angemeldet.post("/einkauf/" + str(eintrag["id"]) + "/loeschen")
    assert einkauf.einzeln_holen(eintrag["id"]) is None


def test_artikel_wird_nicht_als_html_ausgefuehrt(angemeldet):
    einkauf.anlegen("<script>alert(1)</script>")
    seite = angemeldet.get("/einkauf")
    assert "<script>alert(1)" not in seite.text


def test_tab_einkauf_ist_ueberall_da(angemeldet):
    seite = angemeldet.get("/todos")
    assert 'href="/einkauf"' in seite.text
