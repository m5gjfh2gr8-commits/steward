"""
Die einzelnen Bildschirme der Weboberfläche

Jede Funktion bekommt fertige Daten und gibt den HTML-Inhalt der Seite zurück
(ohne Gerüst - das macht gestaltung.seite). Alles, was aus Datenbank oder Modulen
kommt, geht durch e(), damit nichts davon als HTML ausgeführt wird
"""

import html
from datetime import timedelta

from app.web import format as fmt
from app.web.gestaltung import AKZENTFARBEN
from app.web.symbole import modul_icon, svg
from app.zeit import jetzt

# Wie ein Modul-Zustand angezeigt wird: Text und Farbe
ZUSTAENDE = {
    "ok": {"text": "OK", "klasse": "gut"},
    "neu": {"text": "Noch nicht gelaufen", "klasse": "grau"},
    "wackelig": {"text": "Zuletzt fehlgeschlagen", "klasse": "mittelmaessig"},
    "kaputt": {"text": "Fehler", "klasse": "schlecht"},
}

# Rückmeldungen nach "Jetzt ausführen" - nur feste Texte, nichts aus der Adresszeile
LAUF_MELDUNGEN = {
    "ok": {"text": "Lauf fertig, neuer Bericht ist da.", "fehler": False},
    "fehler": {"text": "Lauf fehlgeschlagen - Grund steht unten bei „Zustand“.", "fehler": True},
    "beschaeftigt": {"text": "Das Modul läuft gerade schon.", "fehler": False},
}


def e(text):
    if text is None:
        return ""
    return html.escape(str(text))


def sicherer_link(link):
    """Nur echte Webadressen werden zu Links - nie javascript: oder Ähnliches"""
    if link is None:
        return ""
    sauber = str(link).strip()
    if sauber.startswith("https://") or sauber.startswith("http://"):
        return sauber
    return ""


def link_anzeige(link):
    """https://finance.yahoo.com/quote/ABC wird zu finance.yahoo.com"""
    ohne_schema = link.split("://", 1)[1]
    return ohne_schema.split("/", 1)[0]


def chevron():
    return '<span class="chev">' + svg("weiter", 14, 2.4) + "</span>"


def zurueck_knopf(ziel, beschriftung):
    return ('<a class="rund" href="' + e(ziel) + '" aria-label="' + e(beschriftung) + '">'
            + svg("zurueck", 20, 2.2) + "</a>")


def anzahl_text(anzahl, einzahl, mehrzahl):
    if anzahl == 1:
        return "1 " + einzahl
    return str(anzahl) + " " + mehrzahl


# ---------------------------------------------------------------- Anmelden

def anmelden(fehler):
    teile = ['<div class="mitte">']
    teile.append('<div class="app-icon">' + svg("fliege", 46, 1.7) + "</div>")
    teile.append('<h1 class="mittel" style="margin-top:24px">Steward</h1>')
    teile.append('<p class="kurz">Gib deinen Steward-Key ein.</p>')
    teile.append("</div>")

    if fehler != "":
        teile.append('<div class="hinweis fehler" role="alert">' + svg("warnung", 20) + e(fehler) + "</div>")

    teile.append('<form method="post" action="/anmelden" data-warten>')
    # verstecktes Benutzerfeld, damit der Passwort-Manager den Key speichern kann
    teile.append('<input class="verborgen" type="text" name="benutzer" value="steward" autocomplete="username" tabindex="-1" aria-hidden="true">')
    teile.append('<div class="gruppe" style="margin-top:32px"><label class="zeile"><span class="zeile-inhalt">')
    teile.append('<span class="beschriftung">Steward-Key</span>')
    teile.append('<input class="eingabe" type="password" name="key" placeholder="API-Key" '
                 'autocomplete="current-password" autofocus required>')
    teile.append("</span></label></div>")
    teile.append('<div class="unten"><button class="knopf" type="submit">Anmelden</button></div>')
    teile.append("</form>")
    teile.append('<p class="fuss">Derselbe Key wie in der Konfiguration am Server. Er wird in einem Cookie '
                 "auf diesem Gerät gespeichert, nicht in der Adresszeile.</p>")
    return "".join(teile)


# ---------------------------------------------------------------- Module

def hat_fehler(zustand):
    return zustand["zustand"] == "kaputt" or zustand["zustand"] == "wackelig"


def module(zustaende):
    # Module mit Fehler zuerst, sonst Reihenfolge wie im Verzeichnis
    sortiert = []
    for zustand in zustaende:
        if hat_fehler(zustand):
            sortiert.append(zustand)
    for zustand in zustaende:
        if not hat_fehler(zustand):
            sortiert.append(zustand)

    fehler = 0
    neue = 0
    for zustand in zustaende:
        if hat_fehler(zustand):
            fehler = fehler + 1
        neue = neue + zustand["ungelesen"]

    status = []
    if fehler > 0:
        status.append(str(fehler) + " Fehler")
    if neue > 0:
        status.append(anzahl_text(neue, "neuer Bericht", "neue Berichte"))
    if len(status) == 0:
        status.append("Alles ruhig")

    teile = ['<div class="leiste"><div class="rechts">']
    teile.append('<button class="rund" type="button" onclick="location.reload()" aria-label="Neu laden">'
                 + svg("neu_laden", 20, 2) + "</button>")
    teile.append("</div></div>")
    teile.append('<h1 class="gross">Steward</h1>')
    teile.append('<p class="status">' + e(" · ".join(status)) + "</p>")

    teile.append('<div class="gruppe">')
    for zustand in sortiert:
        teile.append(modul_zeile(zustand))
    if len(sortiert) == 0:
        teile.append('<div class="leer"><strong>Keine Module</strong></div>')
    teile.append("</div>")

    teile.append('<p class="fuss">Aktualisiert um ' + jetzt().strftime("%H:%M") + "</p>")
    return "".join(teile)


def modul_zeile(zustand):
    lauf = zustand["letzter_lauf"]
    bericht = zustand["letzter_bericht"]

    if hat_fehler(zustand) and lauf is not None and lauf["status"] == "fehler":
        unterzeile = "Lauf fehlgeschlagen · " + fmt.zeitpunkt_kurz(lauf["start"])
    elif bericht is not None:
        unterzeile = bericht["kurzfassung"]
        if unterzeile == "":
            unterzeile = bericht["titel"]
    else:
        unterzeile = "Noch kein Bericht"

    if zustand["zustand"] == "kaputt":
        rechts = '<span class="warn">' + svg("warnung", 22, beschriftung="Fehler") + "</span>"
    elif zustand["zustand"] == "wackelig":
        rechts = '<span class="warn leicht">' + svg("warnung", 22, beschriftung="Zuletzt fehlgeschlagen") + "</span>"
    elif zustand["ungelesen"] > 0:
        rechts = ('<span class="badge" aria-label="' + str(zustand["ungelesen"]) + ' neu">'
                  + str(zustand["ungelesen"]) + "</span>")
    else:
        rechts = ""

    return ('<a class="zeile" href="/modul/' + e(zustand["name"]) + '">'
            + '<span class="symbol">' + modul_icon(zustand["symbol"]) + "</span>"
            + '<span class="zeile-inhalt" style="min-height:64px"><span class="texte">'
            + '<span class="titel">' + e(zustand["anzeigename"]) + "</span>"
            + '<span class="unter">' + e(unterzeile) + "</span></span>"
            + rechts + chevron() + "</span></a>")


# ---------------------------------------------------------------- Modul-Detail

def ist_ungelesen(bericht, gelesen_bis):
    if gelesen_bis is None:
        return True
    return bericht["zeitpunkt"] > gelesen_bis


def modul_detail(zustand, naechster_lauf, berichte, gelesen_bis, ergebnis):
    name = zustand["name"]

    teile = ['<div class="leiste">' + zurueck_knopf("/", "Zurück zu Module") + '<div class="rechts">']
    teile.append('<form method="post" action="/modul/' + e(name) + '/lauf" data-warten>')
    teile.append('<button class="rund" type="submit" aria-label="Jetzt ausführen" title="Jetzt ausführen">'
                 + svg("abspielen", 18) + "</button></form>")
    teile.append("</div></div>")
    teile.append('<h1 class="gross">' + e(zustand["anzeigename"]) + "</h1>")
    if zustand["beschreibung"] != "":
        teile.append('<p class="status">' + e(zustand["beschreibung"]) + "</p>")

    if ergebnis in LAUF_MELDUNGEN:
        meldung = LAUF_MELDUNGEN[ergebnis]
        if meldung["fehler"]:
            teile.append('<div class="hinweis fehler" role="status">' + svg("warnung", 20) + e(meldung["text"]) + "</div>")
        else:
            teile.append('<div class="hinweis" role="status"><span class="gut">' + svg("haken", 20, 2.6)
                         + "</span>" + e(meldung["text"]) + "</div>")

    # Zustand
    anzeige = ZUSTAENDE.get(zustand["zustand"], ZUSTAENDE["neu"])
    lauf = zustand["letzter_lauf"]

    if lauf is None:
        letzter = "–"
    else:
        letzter = fmt.zeitpunkt_lang(lauf["start"])

    if naechster_lauf is not None:
        naechster = fmt.zeitpunkt_lang(naechster_lauf)
    elif zustand["zeitplan"] is None:
        naechster = "nur von Hand"
    else:
        naechster = "–"

    teile.append('<div class="gruppe">')
    teile.append(werte_zeile("Zustand", '<span class="lampe ' + anzeige["klasse"] + '">' + e(anzeige["text"]) + "</span>"))
    teile.append(werte_zeile("Letzter Lauf", e(letzter)))
    teile.append(werte_zeile("Nächster Lauf", e(naechster)))
    teile.append("</div>")

    if lauf is not None and lauf["status"] == "fehler" and lauf["meldung"] != "":
        teile.append('<p class="fuss fehler">' + e(lauf["meldung"]) + "</p>")

    # Berichte
    teile.append('<h2 class="gruppe-titel">Berichte</h2>')
    teile.append('<div class="gruppe">')
    if len(berichte) == 0:
        teile.append('<div class="leer"><span class="gross-icon">' + svg("dokument", 44, 1.5) + "</span>")
        teile.append("<strong>Noch keine Berichte</strong>")
        teile.append("<p>Sobald " + e(zustand["anzeigename"]) + " erfolgreich läuft, erscheinen die Berichte hier.</p></div>")
    for bericht in berichte:
        teile.append(bericht_zeile(bericht, ist_ungelesen(bericht, gelesen_bis)))
    teile.append("</div>")

    return "".join(teile)


def werte_zeile(beschriftung, wert_html):
    return ('<div class="zeile"><span class="zeile-inhalt"><span class="titel" style="flex:1">'
            + e(beschriftung) + '</span><span class="wert">' + wert_html + "</span></span></div>")


def bericht_zeile(bericht, ungelesen):
    if ungelesen:
        punkt = '<span class="punkt" aria-label="ungelesen"></span>'
        titel_klasse = "titel fett"
    else:
        punkt = ""
        titel_klasse = "titel"

    return ('<a class="zeile" style="padding-left:6px" href="/bericht/' + str(int(bericht["id"])) + '">'
            + '<span class="punkt-spalte">' + punkt + "</span>"
            + '<span class="zeile-inhalt"><span class="texte">'
            + '<span class="' + titel_klasse + '">' + e(bericht["titel"]) + "</span>"
            + '<span class="unter">' + e(bericht["kurzfassung"]) + "</span></span>"
            + '<span class="zeit">' + e(fmt.zeitpunkt_kurz(bericht["zeitpunkt"])) + "</span>"
            + chevron() + "</span></a>")


# ---------------------------------------------------------------- Bericht-Detail

VORLESEN_SKRIPT = """
(function(){var k=document.getElementById('vorlesen');if(!k)return;
if(!('speechSynthesis' in window)){k.hidden=true;return;}
k.addEventListener('click',function(){
  if(speechSynthesis.speaking){speechSynthesis.cancel();return;}
  var t=document.getElementById('vorlesetext').textContent;
  var u=new SpeechSynthesisUtterance(t);u.lang='de-AT';u.rate=1.0;speechSynthesis.speak(u);});})();
"""


def bericht_detail(bericht, modul_anzeigename):
    modul = bericht["modul"]

    teile = ['<div class="leiste">' + zurueck_knopf("/modul/" + modul, "Zurück zu " + modul_anzeigename)]
    teile.append('<div class="rechts"><button class="rund" id="vorlesen" type="button" aria-label="Vorlesen" title="Vorlesen">'
                 + svg("lautsprecher", 22) + "</button></div></div>")
    teile.append('<p class="vorspann">' + e(modul_anzeigename) + " · " + e(fmt.zeitpunkt_lang(bericht["zeitpunkt"])) + "</p>")
    teile.append('<h1 class="mittel">' + e(bericht["titel"]) + "</h1>")
    if bericht["kurzfassung"] != "":
        teile.append('<p class="kurz">' + e(bericht["kurzfassung"]) + "</p>")

    vorlesen = [bericht["titel"] + ".", bericht["kurzfassung"] + "."]

    if len(bericht["kennzahlen"]) > 0:
        teile.append('<h2 class="gruppe-titel">Kennzahlen</h2><div class="kacheln">')
        for kennzahl in bericht["kennzahlen"]:
            teile.append('<div class="kachel"><small>' + e(kennzahl.get("name", "")) + "</small><strong>"
                         + e(kennzahl.get("wert", "")) + "</strong></div>")
            vorlesen.append(str(kennzahl.get("name", "")) + ": " + str(kennzahl.get("wert", "")) + ".")
        teile.append("</div>")

    if len(bericht["eintraege"]) > 0:
        teile.append('<h2 class="gruppe-titel">Einträge</h2><div class="gruppe">')
        for eintrag in bericht["eintraege"]:
            teile.append(eintrag_zeile(eintrag))
            vorlesen.append(str(eintrag.get("titel", "")) + ". " + str(eintrag.get("text", "")))
        teile.append("</div>")

    teile.append('<div id="vorlesetext" hidden>' + e(" ".join(vorlesen)) + "</div>")
    return "".join(teile)


def eintrag_zeile(eintrag):
    link = sicherer_link(eintrag.get("link", ""))
    text = str(eintrag.get("text", ""))

    inneres = ('<span class="zeile-inhalt"><span class="texte">'
               + '<span class="titel fett">' + e(eintrag.get("titel", "")) + "</span>")
    if text != "":
        inneres = inneres + '<span class="unter mehrzeilig">' + e(text) + "</span>"
    if link != "":
        inneres = inneres + '<span class="link">' + e(link_anzeige(link)) + svg("extern", 12, 2.4) + "</span>"
    inneres = inneres + "</span></span>"

    if link != "":
        return ('<a class="zeile" href="' + e(link) + '" target="_blank" rel="noopener noreferrer">' + inneres + "</a>")
    return '<div class="zeile">' + inneres + "</div>"


# ---------------------------------------------------------------- Todos

def todos(offene, erledigte, zeige_erledigte):
    if zeige_erledigte:
        merker = "1"
    else:
        merker = "0"

    teile = ['<div class="leiste"></div><h1 class="gross">Todos</h1>']
    teile.append('<div class="gruppe" style="border-radius:0;margin-top:12px">')

    for todo in offene:
        teile.append(todo_zeile(todo, merker))

    # neue Aufgabe direkt in der Liste eintippen
    teile.append('<form class="zeile todo" method="post" action="/todos" data-warten>')
    teile.append('<input type="hidden" name="erledigte" value="' + merker + '">')
    teile.append('<span class="kreis" aria-hidden="true"><span></span></span>')
    teile.append('<span class="zeile-inhalt" style="align-items:center"><span class="texte">')
    teile.append('<input class="eingabe" type="text" name="inhalt" placeholder="Neue Aufgabe" aria-label="Neue Aufgabe" '
                 'maxlength="300" required autocomplete="off">')
    teile.append('<input class="datum" type="date" name="faellig_am" aria-label="Fällig am (optional)" title="Fällig am (optional)">')
    teile.append("</span>")
    teile.append('<button class="klein-knopf" type="submit" aria-label="Hinzufügen" style="color:var(--accent)">'
                 + svg("plus", 20, 2.2) + "</button>")
    teile.append("</span></form>")

    if zeige_erledigte:
        for todo in erledigte:
            teile.append(todo_zeile(todo, merker))
    teile.append("</div>")

    if len(offene) == 0:
        teile.append('<div class="leer"><span class="gross-icon">' + svg("liste", 48, 1.4) + "</span>")
        teile.append("<strong>Keine offenen Aufgaben</strong><p>Neue Aufgabe oben eintippen.</p></div>")

    if zeige_erledigte:
        teile.append('<p class="fuss" style="margin-top:12px"><a class="textlink" href="/todos">Erledigte ausblenden</a></p>')
    elif len(erledigte) > 0:
        teile.append('<p class="fuss" style="margin-top:12px"><a class="textlink" href="/todos?erledigte=1">Erledigte anzeigen ('
                     + str(len(erledigte)) + ")</a></p>")

    return "".join(teile)


def todo_zeile(todo, merker):
    nummer = str(int(todo["id"]))
    erledigt = bool(todo["erledigt"])

    if erledigt:
        kreis_klasse = "kreis an"
        beschriftung = todo["inhalt"] + " – als offen markieren"
        titel_klasse = "titel erledigt"
    else:
        kreis_klasse = "kreis"
        beschriftung = todo["inhalt"] + " – abhaken"
        titel_klasse = "titel"

    teile = ['<div class="zeile todo">']
    teile.append('<form class="leise" method="post" action="/todos/' + nummer + '/umschalten">')
    teile.append('<input type="hidden" name="erledigte" value="' + merker + '">')
    teile.append('<button class="' + kreis_klasse + '" type="submit" aria-label="' + e(beschriftung) + '"><span></span></button></form>')
    teile.append('<span class="zeile-inhalt"><span class="texte">')
    teile.append('<span class="' + titel_klasse + '">' + e(todo["inhalt"]) + "</span>")

    faellig = fmt.faelligkeit(todo["faellig_am"])
    if faellig != "":
        if fmt.ist_ueberfaellig(todo["faellig_am"]) and not erledigt:
            teile.append('<span class="unter ueberfaellig">' + e(faellig) + "</span>")
        else:
            teile.append('<span class="unter">' + e(faellig) + "</span>")
    teile.append("</span>")

    if erledigt:
        teile.append('<form class="leise" method="post" action="/todos/' + nummer + '/loeschen">')
        teile.append('<input type="hidden" name="erledigte" value="' + merker + '">')
        teile.append('<button class="klein-knopf" type="submit" aria-label="' + e(todo["inhalt"]) + ' löschen">'
                     + svg("muell", 20) + "</button></form>")
    teile.append("</span></div>")
    return "".join(teile)


# ---------------------------------------------------------------- Kosten

def runde_obergrenze(wert):
    """Schöne Skala fürs Diagramm: 13.580 wird zu 20.000, 3.100 zu 5.000"""
    if wert <= 0:
        return 1000
    stufe = 1
    while stufe * 10 <= wert:
        stufe = stufe * 10
    for faktor in [1, 2, 5, 10]:
        if stufe * faktor >= wert:
            return stufe * faktor
    return stufe * 10


def kosten(verbrauch, verlauf, namen):
    """
    verbrauch: kosten.verbrauch_heute(), verlauf: kosten.verlauf(14)
    namen: {modulname: anzeigename} aller Module
    """
    gesamt = verbrauch["tokens_gesamt"]
    budget = verbrauch["budget_pro_tag"]

    if budget > 0:
        prozent = gesamt * 100.0 / budget
    else:
        prozent = 0.0
    breite = min(max(prozent, 0.0), 100.0)

    teile = ['<div class="leiste"></div><h1 class="gross">Kosten</h1>']
    teile.append('<section class="karte"><p class="status" style="margin:0">Tokens heute</p>')
    teile.append('<p class="riesig">' + fmt.zahl(gesamt) + "</p>")
    teile.append('<div class="fortschritt" role="img" aria-label="' + str(int(round(prozent)))
                 + ' Prozent vom Tageslimit"><div style="width:' + str(round(breite, 1)) + '%"></div></div>')
    teile.append('<p class="fuss" style="margin:8px 0 0">' + str(int(round(prozent))) + " % vom Tageslimit ("
                 + fmt.zahl(budget) + ")</p></section>")

    teile.append(kosten_diagramm(verlauf))
    teile.append(kosten_pro_modul(verbrauch["pro_modul"], namen))
    return "".join(teile)


def kosten_diagramm(verlauf):
    pro_tag = {}
    for zeile in verlauf:
        pro_tag[zeile["datum"]] = int(zeile["tokens_ein"] or 0) + int(zeile["tokens_aus"] or 0)

    heute = jetzt().date()
    tage = []
    for abstand in range(13, -1, -1):
        tag = heute - timedelta(days=abstand)
        tage.append({"tag": tag, "wert": pro_tag.get(tag.isoformat(), 0)})

    summe = 0
    groesster = 0
    for eintrag in tage:
        summe = summe + eintrag["wert"]
        groesster = max(groesster, eintrag["wert"])
    schnitt = summe // len(tage)

    oben = runde_obergrenze(groesster)
    hoehe_px = 135

    teile = ['<section class="karte"><p class="fuss" style="margin:0">Ø pro Tag, letzte 14 Tage</p>']
    teile.append('<p style="margin:0;font-size:22px;line-height:28px;font-weight:600">' + fmt.zahl(schnitt) + "</p>")
    teile.append('<figure class="diagramm" role="img" aria-label="Tokens pro Tag der letzten 14 Tage, höchster Wert '
                 + fmt.zahl(groesster) + '" style="margin-left:0;margin-right:0">')
    teile.append('<div class="grund"></div>')
    for anteil in [0.5, 1.0]:
        unten = int(hoehe_px * anteil)
        teile.append('<div class="linie" style="bottom:' + str(unten) + 'px"></div>')
        teile.append('<span class="marke" style="bottom:' + str(unten) + 'px">' + fmt.zahl(oben * anteil) + "</span>")
    teile.append('<div class="saeulen">')
    for eintrag in tage:
        hoehe = int(round(eintrag["wert"] * hoehe_px / oben))
        teile.append('<div class="saeule" style="height:' + str(hoehe) + 'px" title="'
                     + eintrag["tag"].strftime("%d.%m.") + ": " + fmt.zahl(eintrag["wert"]) + '"></div>')
    teile.append("</div></figure>")

    teile.append('<div class="achse" aria-hidden="true">')
    for nummer in range(len(tage)):
        if nummer == 0 or nummer == 6 or nummer == len(tage) - 1:
            teile.append("<span>" + tage[nummer]["tag"].strftime("%d.%m.").lstrip("0") + "</span>")
        else:
            teile.append("<span></span>")
    teile.append("</div></section>")
    return "".join(teile)


def kosten_pro_modul(pro_modul, namen):
    mit_verbrauch = []
    verbraucht_namen = []
    for zeile in pro_modul:
        menge = int(zeile["tokens_ein"] or 0) + int(zeile["tokens_aus"] or 0)
        if menge > 0:
            mit_verbrauch.append({"name": namen.get(zeile["modul"], zeile["modul"]), "menge": menge})
            verbraucht_namen.append(zeile["modul"])
    mit_verbrauch.sort(key=lambda eintrag: eintrag["menge"], reverse=True)

    uebrige = 0
    for name in namen:
        if name not in verbraucht_namen:
            uebrige = uebrige + 1

    teile = ['<h2 class="gruppe-titel">Heute nach Modul</h2><div class="gruppe">']
    for eintrag in mit_verbrauch:
        teile.append(werte_zeile(eintrag["name"], fmt.zahl(eintrag["menge"])))
    if uebrige > 0:
        if len(mit_verbrauch) == 0:
            teile.append(werte_zeile("Alle Module (" + str(uebrige) + ")", "0"))
        else:
            teile.append(werte_zeile("Übrige Module (" + str(uebrige) + ")", "0"))
    teile.append("</div>")
    return "".join(teile)


# ---------------------------------------------------------------- Einstellungen

def einstellungen(akzent, version, planer_laeuft, anzahl_module):
    teile = ['<div class="leiste"></div><h1 class="gross">Einstellungen</h1>']

    teile.append('<h2 class="gruppe-titel">Darstellung</h2>')
    teile.append('<div class="gruppe" style="padding:14px 16px 16px"><p class="titel" style="margin:0 0 12px">Akzentfarbe</p>')
    teile.append('<form method="post" action="/einstellungen/akzent" class="punkte" role="radiogroup" aria-label="Akzentfarbe">')
    for farbe in AKZENTFARBEN:
        if farbe["name"] == akzent:
            klasse = "farbpunkt gewaehlt"
            haken = svg("haken", 16, 3.2)
            gewaehlt = "true"
        else:
            klasse = "farbpunkt"
            haken = ""
            gewaehlt = "false"
        teile.append('<button class="' + klasse + '" type="submit" name="akzent" value="' + farbe["name"]
                     + '" role="radio" aria-checked="' + gewaehlt + '" aria-label="' + farbe["anzeige"]
                     + '" style="background:' + farbe["punkt"] + ";--ring:" + farbe["punkt"] + '">' + haken + "</button>")
    teile.append("</form></div>")
    teile.append('<p class="fuss">Gilt für diesen Browser bzw. dieses Home-Bildschirm-Symbol.</p>')

    if planer_laeuft:
        planer_text = '<span class="lampe gut">läuft</span>'
    else:
        planer_text = '<span class="lampe schlecht">aus</span>'

    teile.append('<h2 class="gruppe-titel">Server</h2><div class="gruppe">')
    teile.append(werte_zeile("Planer", planer_text))
    teile.append(werte_zeile("Module", str(anzahl_module)))
    teile.append(werte_zeile("Server-Version", e(version)))
    teile.append("</div>")

    teile.append('<div class="gruppe" style="margin-top:32px"><a class="zeile" href="/abmelden">'
                 '<span class="zeile-inhalt"><span class="titel" style="color:var(--red)">Abmelden</span></span></a></div>')
    return "".join(teile)
