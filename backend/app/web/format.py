"""
Zeiten und Zahlen für die Weboberfläche

In der Datenbank steht alles als ISO-Text. Angezeigt wird es so, wie man es auf
einem iPhone erwartet: "Heute, 05:30", "Gestern", "Mo.", "30. Nov."
"""

from app.zeit import datum_aus_text, jetzt, zone

WOCHENTAGE = ["Mo.", "Di.", "Mi.", "Do.", "Fr.", "Sa.", "So."]
MONATE = ["Jän.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sep.", "Okt.", "Nov.", "Dez."]


def lokal(zeitpunkt_text):
    """Eingabe: ISO-Text. Ausgabe: datetime in unserer Zeitzone, None wenn nicht lesbar"""
    wert = datum_aus_text(zeitpunkt_text)
    if wert is None:
        return None
    return wert.astimezone(zone())


def tag_text(wert):
    """Ausgabe: "Heute", "Gestern", "Morgen", "Mo." (innerhalb einer Woche) oder "30. Nov." """
    heute = jetzt().date()
    abstand = (wert.date() - heute).days

    if abstand == 0:
        return "Heute"
    if abstand == -1:
        return "Gestern"
    if abstand == 1:
        return "Morgen"
    if -6 <= abstand <= 6:
        return WOCHENTAGE[wert.weekday()]

    text = str(wert.day) + ". " + MONATE[wert.month - 1]
    if wert.year != heute.year:
        text = text + " " + str(wert.year)
    return text


def uhrzeit(zeitpunkt_text):
    wert = lokal(zeitpunkt_text)
    if wert is None:
        return ""
    return wert.strftime("%H:%M")


def zeitpunkt_lang(zeitpunkt_text):
    """z.B. "Heute, 05:30" oder "Mo., 30. Nov., 08:20" - für Zustand und Berichtskopf"""
    wert = lokal(zeitpunkt_text)
    if wert is None:
        return "–"
    return tag_text(wert) + ", " + wert.strftime("%H:%M")


def zeitpunkt_kurz(zeitpunkt_text):
    """Für Listen rechts: heute nur die Uhrzeit, sonst nur der Tag"""
    wert = lokal(zeitpunkt_text)
    if wert is None:
        return ""
    if wert.date() == jetzt().date():
        return wert.strftime("%H:%M")
    return tag_text(wert)


def faelligkeit(text):
    """Todos: "2026-12-07" wird zu "Mo.", mit Uhrzeit zu "Mo., 15:00" """
    if text is None or text.strip() == "":
        return ""
    wert = lokal(text)
    if wert is None:
        return text
    if "T" in text:
        return tag_text(wert) + ", " + wert.strftime("%H:%M")
    return tag_text(wert)


def ist_ueberfaellig(text):
    if text is None or text.strip() == "":
        return False
    wert = lokal(text)
    if wert is None:
        return False
    if "T" in text:
        return wert < jetzt()
    return wert.date() < jetzt().date()


def zahl(wert):
    """12480 wird zu "12.480" """
    englisch = format(int(wert), ",")
    return englisch.replace(",", ".")
