"""
Weboberfläche für PC und iPhone-Safari

Sieht aus wie die geplante iPhone-App (iOS-Stil, hell/dunkel, Akzentfarbe) und lässt sich
am iPhone über "Teilen -> Zum Home-Bildschirm" wie eine App öffnen.
Gestaltung und Bildschirme liegen in app/web/, hier stehen nur die Adressen

Der API-Key wird einmal in ein Formular eingegeben und landet in einem HttpOnly-Cookie.
So steht er nicht in der Adresszeile und damit nicht in der Browser-Historie.
Formulare (abhaken, ausführen, ...) schicken nur POST - das Cookie ist SameSite=Lax,
fremde Seiten können solche Anfragen also nicht mit dem Cookie auslösen
"""

import hmac

from fastapi import APIRouter, Cookie, Form
from fastapi.responses import JSONResponse, RedirectResponse, Response

from app import VERSION, planer
from app.bots import verzeichnis
from app.config import EINSTELLUNGEN
from app.dienste import berichte as berichte_dienst
from app.dienste import einkauf, kosten, todos
from app.web import icons, seiten
from app.web.gestaltung import akzent_pruefen, seite

router = APIRouter(tags=["web"], include_in_schema=False)

COOKIE_NAME = "steward_key"
AKZENT_COOKIE = "steward_akzent"
EIN_JAHR = 60 * 60 * 24 * 365


def key_stimmt(key):
    if key is None:
        return False
    if EINSTELLUNGEN.api_key == "":
        return False
    return hmac.compare_digest(key, EINSTELLUNGEN.api_key)


def zur_anmeldung():
    return RedirectResponse("/anmelden", status_code=303)


def zurueck_zu(ziel):
    """Nach einem Formular immer per GET weiterleiten, damit "Neu laden" nichts doppelt abschickt"""
    return RedirectResponse(ziel, status_code=303)


# ---------------------------------------------------------------- Anmelden

@router.get("/anmelden")
def anmelden_formular(fehler: str = "", steward_akzent: str = Cookie(default=None)):
    # nur bekannte Fehlertexte anzeigen, nichts Beliebiges aus der Adresszeile
    if fehler != "":
        fehler = "Der Key passt nicht."
    return seite(seiten.anmelden(fehler), "Steward – Anmelden", steward_akzent)


@router.post("/anmelden")
def anmelden(key: str = Form(default="")):
    if not key_stimmt(key.strip()):
        return RedirectResponse("/anmelden?fehler=1", status_code=303)

    antwort = RedirectResponse("/", status_code=303)
    antwort.set_cookie(COOKIE_NAME, key.strip(), httponly=True, samesite="lax", max_age=EIN_JAHR)
    return antwort


@router.get("/abmelden")
def abmelden():
    antwort = zur_anmeldung()
    antwort.delete_cookie(COOKIE_NAME)
    return antwort


# ---------------------------------------------------------------- Module

@router.get("/")
def uebersicht(steward_key: str = Cookie(default=None), steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    zustaende = berichte_dienst.zustand_aller_module()
    return seite(seiten.module(zustaende), "Steward", steward_akzent, tab="module")


@router.get("/modul/{name}")
def modul_detail(name: str, ergebnis: str = "",
                 steward_key: str = Cookie(default=None), steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    modul = verzeichnis.nach_name(name)
    if modul is None:
        return zurueck_zu("/")

    zustand = berichte_dienst.zustand_von_modul(modul)
    berichte = berichte_dienst.berichte_von_modul(name, seiten.FRUEHERE_BERICHTE + 1)
    gelesen_bis = berichte_dienst.gelesen_holen(name)

    # Die Seite zeigt den neuesten Bericht ganz - damit ist er gelesen.
    # Die Marke wird erst nach dem Bauen gesetzt, damit ältere ungelesene noch ihren Punkt zeigen
    inhalt = seiten.modul_detail(zustand, berichte, gelesen_bis, ergebnis)
    if len(berichte) > 0:
        neuester = berichte[0]["zeitpunkt"]
        if gelesen_bis is None or neuester > gelesen_bis:
            berichte_dienst.gelesen_setzen(name, neuester)

    return seite(inhalt, modul.anzeigename + " – Steward", steward_akzent, tab="module",
                 skript=seiten.VORLESEN_SKRIPT)


@router.post("/modul/{name}/lauf")
def modul_ausfuehren(name: str, steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    if verzeichnis.nach_name(name) is None:
        return zurueck_zu("/")

    ergebnis = planer.lauf_ausfuehren(name, von_hand=True)
    return zurueck_zu("/modul/" + name + "?ergebnis=" + ergebnis["status"])


@router.get("/bericht/{bericht_id}")
def bericht_detail(bericht_id: int, steward_key: str = Cookie(default=None),
                   steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    bericht = berichte_dienst.bericht_holen(bericht_id)
    if bericht is None:
        return zurueck_zu("/")

    modul = verzeichnis.nach_name(bericht["modul"])
    if modul is None:
        anzeigename = bericht["modul"]
    else:
        anzeigename = modul.anzeigename

    # Öffnen = gelesen. Die Marke wandert nur nach vorne, ein alter Bericht
    # macht neuere also nicht versehentlich "gelesen"
    gelesen_bis = berichte_dienst.gelesen_holen(bericht["modul"])
    if gelesen_bis is None or bericht["zeitpunkt"] > gelesen_bis:
        berichte_dienst.gelesen_setzen(bericht["modul"], bericht["zeitpunkt"])

    return seite(seiten.bericht_detail(bericht, anzeigename), bericht["titel"] + " – Steward",
                 steward_akzent, tab="module", skript=seiten.VORLESEN_SKRIPT)


# ---------------------------------------------------------------- Todos

def todos_ziel(erledigte):
    if erledigte == "1":
        return "/todos?erledigte=1"
    return "/todos"


@router.get("/todos")
def todos_liste(erledigte: str = "", steward_key: str = Cookie(default=None),
                steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    alle = todos.liste_holen(nur_offen=False)
    offene = []
    fertige = []
    for todo in alle:
        if todo["erledigt"]:
            fertige.append(todo)
        else:
            offene.append(todo)

    inhalt = seiten.todos(offene, fertige, erledigte == "1")
    return seite(inhalt, "Todos – Steward", steward_akzent, tab="todos", weiss=True)


@router.post("/todos")
def todo_anlegen(inhalt: str = Form(default=""), faellig_am: str = Form(default=""),
                 erledigte: str = Form(default="0"), steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    text = inhalt.strip()[:300]
    if text != "":
        faellig = faellig_am.strip()
        if faellig == "":
            faellig = None
        todos.anlegen(text, faellig, quelle="web")

    return zurueck_zu(todos_ziel(erledigte))


@router.post("/todos/{todo_id}/umschalten")
def todo_umschalten(todo_id: int, erledigte: str = Form(default="0"), steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    vorhanden = todos.einzeln_holen(todo_id)
    if vorhanden is not None:
        todos.aendern(todo_id, erledigt=not bool(vorhanden["erledigt"]))

    return zurueck_zu(todos_ziel(erledigte))


@router.post("/todos/{todo_id}/loeschen")
def todo_loeschen(todo_id: int, erledigte: str = Form(default="0"), steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    todos.loeschen(todo_id)
    return zurueck_zu(todos_ziel(erledigte))


# ---------------------------------------------------------------- Einkauf

@router.get("/einkauf")
def einkauf_liste(steward_key: str = Cookie(default=None), steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    inhalt = seiten.einkauf(einkauf.liste_holen())
    return seite(inhalt, "Einkauf – Steward", steward_akzent, tab="einkauf", weiss=True)


@router.post("/einkauf")
def einkauf_anlegen(artikel: str = Form(default=""), steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    einkauf.anlegen(artikel)
    return zurueck_zu("/einkauf")


@router.post("/einkauf/{eintrag_id}/umschalten")
def einkauf_umschalten(eintrag_id: int, steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    einkauf.umschalten(eintrag_id)
    return zurueck_zu("/einkauf")


@router.post("/einkauf/{eintrag_id}/loeschen")
def einkauf_loeschen(eintrag_id: int, steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    einkauf.loeschen(eintrag_id)
    return zurueck_zu("/einkauf")


@router.post("/einkauf/gekaufte-loeschen")
def einkauf_gekaufte_loeschen(steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    einkauf.gekaufte_loeschen()
    return zurueck_zu("/einkauf")


# ---------------------------------------------------------------- Kosten

# nicht /kosten - das ist schon die JSON-Adresse für die App (router/system.py)
@router.get("/verbrauch")
def kosten_seite(steward_key: str = Cookie(default=None), steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    namen = {}
    for modul in verzeichnis.alle():
        namen[modul.name] = modul.anzeigename

    inhalt = seiten.kosten(kosten.verbrauch_heute(), kosten.verlauf(14), namen)
    return seite(inhalt, "Kosten – Steward", steward_akzent, tab="kosten")


# ---------------------------------------------------------------- Einstellungen

@router.get("/einstellungen")
def einstellungen_seite(steward_key: str = Cookie(default=None), steward_akzent: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    akzent = akzent_pruefen(steward_akzent)
    inhalt = seiten.einstellungen(akzent, VERSION, planer.laeuft())
    return seite(inhalt, "Einstellungen – Steward", akzent, tab="einstellungen")


@router.post("/einstellungen/akzent")
def akzent_setzen(akzent: str = Form(default=""), steward_key: str = Cookie(default=None)):
    if not key_stimmt(steward_key):
        return zur_anmeldung()

    antwort = zurueck_zu("/einstellungen")
    antwort.set_cookie(AKZENT_COOKIE, akzent_pruefen(akzent), samesite="lax", max_age=EIN_JAHR)
    return antwort


# ---------------------------------------------------------------- Home-Bildschirm

@router.get("/manifest.webmanifest")
def manifest():
    inhalt = {
        "name": "Steward",
        "short_name": "Steward",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#F2F2F7",
        "theme_color": "#F2F2F7",
        "icons": [
            {"src": "/icon-180.png", "sizes": "180x180", "type": "image/png"},
        ],
    }
    return JSONResponse(inhalt, media_type="application/manifest+json")


@router.get("/icon-180.png")
def icon_klein():
    return Response(icons.ICON_180, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
