"""
Die einzelnen Bildschirme der Weboberfläche

Jede Funktion bekommt fertige Daten und gibt den HTML-Inhalt der Seite zurück
(ohne Gerüst - das macht gestaltung.seite). Alles, was aus Datenbank oder Modulen
kommt, geht durch e(), damit nichts davon als HTML ausgeführt wird
"""

import html
import re
from datetime import timedelta

from app.web import format as fmt
from app.web.gestaltung import AKZENTFARBEN
from app.web.symbole import modul_icon, svg
from app.zeit import jetzt

# Rückmeldungen nach "Jetzt ausführen" - nur feste Texte, nichts aus der Adresszeile
LAUF_MELDUNGEN = {
    "ok": {"text": "Fertig", "fehler": False},
    "fehler": {"text": "Fehlgeschlagen", "fehler": True},
    "beschaeftigt": {"text": "Läuft gerade schon", "fehler": False},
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


# Zahl mit Vorzeichen am Ende eines Titels, z.B. "ASTS +6,1 %"
WERT_AM_ENDE = re.compile(r"^(.*?)([+-]\d[\d.,]*\s?(?:%|\$)?)$")

# Wörter in einem Berichtstitel, bei denen die Statuszeile rot bzw. orange wird
TITEL_ROT = ["warnung", "pausiert", "fehler"]
TITEL_ORANGE = ["bitte ansehen"]


def vorzeichen_klasse(wert):
    """+1,8 % -> grün, -2,3 % -> rot, alles andere (0, –, Text) bleibt neutral"""
    text = str(wert).strip()
    if len(text) < 2 or not text[1].isdigit():
        return ""
    ohne_null = text[1:].replace("0", "").replace(",", "").replace(".", "").replace("%", "").replace("$", "").strip()
    if ohne_null == "":
        return ""    # +0,0 % ist weder gut noch schlecht
    if text[0] == "+":
        return "gut"
    if text[0] == "-":
        return "schlecht"
    return ""


def titel_mit_farbe(titel):
    """Färbt nur die Zahl am Ende: "ASTS +6,1 %" -> ASTS in normal, +6,1 % in grün"""
    treffer = WERT_AM_ENDE.match(str(titel))
    if treffer is None:
        return e(titel)
    klasse = vorzeichen_klasse(treffer.group(2))
    if klasse == "":
        return e(titel)
    return e(treffer.group(1)) + '<span class="' + klasse + '">' + e(treffer.group(2)) + "</span>"


def titel_klasse(titel):
    klein = str(titel).lower()
    for wort in TITEL_ROT:
        if wort in klein:
            return "schlecht"
    for wort in TITEL_ORANGE:
        if wort in klein:
            return "mittelmaessig"
    return ""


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
    teile.append("</div>")

    if fehler != "":
        teile.append('<div class="hinweis fehler" role="alert">' + svg("warnung", 20) + e(fehler) + "</div>")

    teile.append('<form method="post" action="/anmelden" data-warten>')
    # verstecktes Benutzerfeld, damit der Passwort-Manager den Key speichern kann
    teile.append('<input class="verborgen" type="text" name="benutzer" value="steward" autocomplete="username" tabindex="-1" aria-hidden="true">')
    teile.append('<div class="gruppe" style="margin-top:32px"><label class="zeile"><span class="zeile-inhalt">')
    teile.append('<span class="beschriftung">Steward-Key</span>')
    teile.append('<input class="eingabe" type="password" name="key" placeholder="Key" '
                 'autocomplete="current-password" autofocus required>')
    teile.append("</span></label></div>")
    teile.append('<div class="unten"><button class="knopf" type="submit">Anmelden</button></div>')
    teile.append("</form>")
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

    teile = ['<div class="leiste"><div class="rechts">']
    teile.append('<button class="rund" type="button" onclick="location.reload()" aria-label="Neu laden">'
                 + svg("neu_laden", 20, 2) + "</button>")
    teile.append("</div></div>")
    teile.append('<h1 class="gross">Steward</h1>')
    if len(status) > 0:
        teile.append('<p class="status">' + e(" · ".join(status)) + "</p>")

    teile.append('<div class="gruppe">')
    for zustand in sortiert:
        teile.append(modul_zeile(zustand))
    if len(sortiert) == 0:
        teile.append('<div class="leer"><strong>Keine Module</strong></div>')
    teile.append("</div>")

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


# wie viele frühere Berichte unter dem aktuellen stehen
FRUEHERE_BERICHTE = 10


def modul_detail(zustand, berichte, gelesen_bis, ergebnis):
    """
    Zeigt gleich den neuesten Bericht (Kacheln + Einträge), darunter kompakt die früheren.
    So sieht man beim Öffnen sofort, was los ist, ohne noch einmal tippen zu müssen
    """
    name = zustand["name"]

    teile = ['<div class="leiste">' + zurueck_knopf("/", "Zurück zu Module") + '<div class="rechts">']
    if len(berichte) > 0:
        teile.append('<button class="rund" id="vorlesen" type="button" aria-label="Vorlesen" title="Vorlesen">'
                     + svg("lautsprecher", 22) + "</button>")
    teile.append('<form method="post" action="/modul/' + e(name) + '/lauf" data-warten>')
    teile.append('<button class="rund" type="submit" aria-label="Jetzt ausführen" title="Jetzt ausführen">'
                 + svg("abspielen", 18) + "</button></form>")
    teile.append("</div></div>")
    teile.append('<h1 class="gross">' + e(zustand["anzeigename"]) + "</h1>")

    if len(berichte) > 0:
        neuester = berichte[0]
        klasse = titel_klasse(neuester["titel"])
        if klasse == "":
            titel_html = e(neuester["titel"])
        else:
            titel_html = '<span class="lampe ' + klasse + '">' + e(neuester["titel"]) + "</span>"
        teile.append('<p class="status">' + titel_html + " · "
                     + e(fmt.zeitpunkt_lang(neuester["zeitpunkt"])) + "</p>")

    if ergebnis in LAUF_MELDUNGEN:
        meldung = LAUF_MELDUNGEN[ergebnis]
        if meldung["fehler"]:
            teile.append('<div class="hinweis fehler" role="status">' + svg("warnung", 20) + e(meldung["text"]) + "</div>")
        else:
            teile.append('<div class="hinweis" role="status"><span class="gut">' + svg("haken", 20, 2.6)
                         + "</span>" + e(meldung["text"]) + "</div>")

    # nur wenn der letzte Lauf schiefging: der Grund
    lauf = zustand["letzter_lauf"]
    if lauf is not None and lauf["status"] == "fehler" and lauf["meldung"] != "":
        teile.append('<div class="hinweis fehler">' + svg("warnung", 20) + e(lauf["meldung"]) + "</div>")

    if len(berichte) == 0:
        teile.append('<p class="fuss" style="margin-top:16px">Noch keine Berichte</p>')
        return "".join(teile)

    inhalt, vorlesen = bericht_inhalt(berichte[0])
    teile.append(inhalt)
    teile.append('<div id="vorlesetext" hidden>' + e(" ".join(vorlesen)) + "</div>")

    fruehere = berichte[1:FRUEHERE_BERICHTE + 1]
    if len(fruehere) > 0:
        teile.append('<h2 class="gruppe-titel">Früher</h2><div class="gruppe">')
        for bericht in fruehere:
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

    inhalt, vorlesen = bericht_inhalt(bericht)
    teile.append(inhalt)
    teile.append('<div id="vorlesetext" hidden>' + e(" ".join(vorlesen)) + "</div>")
    return "".join(teile)


def bericht_inhalt(bericht):
    """
    Kacheln und Einträge eines Berichts - steht auf der Modul-Seite und im Bericht-Detail
    Ausgabe: (HTML, Liste der Sätze zum Vorlesen)
    """
    teile = []
    vorlesen = [bericht["titel"] + ".", bericht["kurzfassung"] + "."]

    if len(bericht["kennzahlen"]) > 0:
        teile.append('<div class="kacheln" style="margin-top:16px">')
        for kennzahl in bericht["kennzahlen"]:
            klasse = vorzeichen_klasse(kennzahl.get("wert", ""))
            if klasse == "":
                strong = "<strong>"
            else:
                strong = '<strong class="' + klasse + '">'
            teile.append('<div class="kachel"><small>' + e(kennzahl.get("name", "")) + "</small>" + strong
                         + e(kennzahl.get("wert", "")) + "</strong></div>")
            vorlesen.append(str(kennzahl.get("name", "")) + ": " + str(kennzahl.get("wert", "")) + ".")
        teile.append("</div>")

    if len(bericht["eintraege"]) > 0:
        teile.append('<div class="gruppe">')
        for eintrag in bericht["eintraege"]:
            teile.append(eintrag_zeile(eintrag))
            vorlesen.append(str(eintrag.get("titel", "")) + ". " + str(eintrag.get("text", "")))
        teile.append("</div>")

    return "".join(teile), vorlesen


def eintrag_zeile(eintrag):
    link = sicherer_link(eintrag.get("link", ""))
    text = str(eintrag.get("text", ""))

    inneres = ('<span class="zeile-inhalt"><span class="texte">'
               + '<span class="titel fett">' + titel_mit_farbe(eintrag.get("titel", "")) + "</span>")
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
    teile.append('<input class="eingabe" type="text" name="inhalt" placeholder="Neu" aria-label="Neue Aufgabe" '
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

    if zeige_erledigte:
        teile.append('<p class="fuss" style="margin-top:12px"><a class="textlink" href="/todos">Ausblenden</a></p>')
    elif len(erledigte) > 0:
        teile.append('<p class="fuss" style="margin-top:12px"><a class="textlink" href="/todos?erledigte=1">Erledigte ('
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


# ---------------------------------------------------------------- Einkauf

def einkauf(eintraege):
    """
    Eine einzige Liste wie in Erinnerungen: offene oben, darunter das Eingabefeld,
    gekaufte ausgegraut ganz unten. Antippen des Kreises hakt ab bzw. holt zurück
    """
    offene = []
    gekaufte = []
    for eintrag in eintraege:
        if eintrag["gekauft"]:
            gekaufte.append(eintrag)
        else:
            offene.append(eintrag)

    teile = ['<div class="leiste"></div><h1 class="gross">Einkauf</h1>']

    teile.append('<div class="gruppe" style="border-radius:0;margin-top:12px">')
    for eintrag in offene:
        teile.append(einkauf_zeile(eintrag))

    # neuer Artikel direkt in der Liste
    teile.append('<form class="zeile einkauf" method="post" action="/einkauf" data-warten>')
    teile.append('<span class="kreis" aria-hidden="true"><span></span></span>')
    teile.append('<span class="zeile-inhalt"><span class="texte">')
    teile.append('<input class="eingabe" type="text" name="artikel" placeholder="Neu" '
                 'aria-label="Artikel hinzufügen" maxlength="120" required autocomplete="off" enterkeyhint="done">')
    teile.append("</span>")
    teile.append('<button class="klein-knopf" type="submit" aria-label="Hinzufügen" style="color:var(--accent)">'
                 + svg("plus", 20, 2.2) + "</button>")
    teile.append("</span></form>")

    for eintrag in gekaufte:
        teile.append(einkauf_zeile(eintrag))
    teile.append("</div>")

    if len(gekaufte) > 0:
        teile.append('<form method="post" action="/einkauf/gekaufte-loeschen" data-warten>')
        teile.append('<p class="fuss" style="margin-top:12px"><button class="textlink" type="submit">Gekaufte entfernen</button></p></form>')

    return "".join(teile)


def einkauf_zeile(eintrag):
    nummer = str(int(eintrag["id"]))
    gekauft = bool(eintrag["gekauft"])

    if gekauft:
        kreis_klasse = "kreis an"
        beschriftung = eintrag["artikel"] + " – zurück auf die Liste"
        titel_klasse = "titel gekauft"
    else:
        kreis_klasse = "kreis"
        beschriftung = eintrag["artikel"] + " – gekauft"
        titel_klasse = "titel"

    teile = ['<div class="zeile einkauf">']
    teile.append('<form class="leise" method="post" action="/einkauf/' + nummer + '/umschalten">')
    teile.append('<button class="' + kreis_klasse + '" type="submit" aria-label="' + e(beschriftung) + '"><span></span></button></form>')
    teile.append('<span class="zeile-inhalt"><span class="texte">')
    teile.append('<span class="' + titel_klasse + '">' + e(eintrag["artikel"]) + "</span></span>")
    # löschen nur bei gekauften, wie bei den Todos - offene Zeilen bleiben ganz ruhig
    if gekauft:
        teile.append('<form class="leise" method="post" action="/einkauf/' + nummer + '/loeschen">')
        teile.append('<button class="klein-knopf" type="submit" aria-label="' + e(eintrag["artikel"]) + ' löschen">'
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
    teile.append('<p class="fuss" style="margin:8px 0 0">' + str(int(round(prozent))) + " % vom Tageslimit</p></section>")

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

    teile = ['<section class="karte"><p class="fuss" style="margin:0">Ø pro Tag</p>']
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
    for zeile in pro_modul:
        menge = int(zeile["tokens_ein"] or 0) + int(zeile["tokens_aus"] or 0)
        if menge > 0:
            mit_verbrauch.append({"name": namen.get(zeile["modul"], zeile["modul"]), "menge": menge})
    mit_verbrauch.sort(key=lambda eintrag: eintrag["menge"], reverse=True)

    if len(mit_verbrauch) == 0:
        return ""

    teile = ['<h2 class="gruppe-titel">Heute nach Modul</h2><div class="gruppe">']
    for eintrag in mit_verbrauch:
        teile.append(werte_zeile(eintrag["name"], fmt.zahl(eintrag["menge"])))
    teile.append("</div>")
    return "".join(teile)


# ---------------------------------------------------------------- Einstellungen

def einstellungen(akzent, version, planer_laeuft):
    teile = ['<div class="leiste"></div><h1 class="gross">Einstellungen</h1>']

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

    if planer_laeuft:
        planer_text = '<span class="lampe gut">läuft</span>'
    else:
        planer_text = '<span class="lampe schlecht">aus</span>'

    teile.append('<div class="gruppe" style="margin-top:24px">')
    teile.append(werte_zeile("Planer", planer_text))
    teile.append(werte_zeile("Version", e(version)))
    teile.append("</div>")

    teile.append('<div class="gruppe" style="margin-top:32px"><a class="zeile" href="/abmelden">'
                 '<span class="zeile-inhalt"><span class="titel" style="color:var(--red)">Abmelden</span></span></a></div>')
    return "".join(teile)
