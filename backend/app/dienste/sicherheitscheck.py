"""
Sicherheits-Check für den Systemcheck

Schaut nach Spuren, die auf einen Einbruch oder Missbrauch des Servers hindeuten:
- SSH: fehlgeschlagene Login-Versuche und erfolgreiche Logins, jeweils mit Herkunft
- sudo: falsch eingegebene Passwörter
- CPU: dauerhaft voll ausgelastet, wer frisst sie, Prozesse mit typischen Crypto-Miner-Namen
- Arbeitsspeicher fast voll
- offene Ports: wartet etwas auf Verbindungen von außen, das nicht auf der Liste steht
- Firewall (ufw) an, Benutzerkonten (zweiter root, unbekanntes Konto mit Login)
- offene Sicherheitsupdates, Neustart nach Updates nötig

Alles nur lesend und ohne root. Das Login-Protokoll steht im systemd-Journal - dafür ist
der Dienstbenutzer steward in der Gruppe systemd-journal (SupplementaryGroups in steward.service)
Kann ein Teil nicht geprüft werden (fehlende Rechte, kein Linux beim Entwickeln am PC),
landet er unter "nicht prüfbar" statt den ganzen Check abzubrechen

Die Auswerte-Funktionen bekommen fertigen Text und sind dadurch ohne Server testbar
"""

import ipaddress
import os
import re
import subprocess
import time
from datetime import datetime

from app.config import EINSTELLUNGEN
from app.zeit import zone

HOCH = "hoch"
MITTEL = "mittel"

# Zeitraum, über den Logins ausgewertet werden
LOGIN_STUNDEN = 24

# Netze, aus denen Logins normal sind: der Server selbst, das Heimnetz, Tailscale
VERTRAUTE_NETZE = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("10.0.0.0/8"),          # Heimnetz (Router vergibt 10.0.0.x)
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("fe80::/10"),           # IPv6 im lokalen Netz
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("100.64.0.0/10"),       # Tailscale
]

# Adressen, die nur im Tailnet erreichbar sind - dort darf alles lauschen (tailscale serve, ...)
TAILSCALE_NETZE = [
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("fd7a:115c:a1e0::/48"),
]

# Wörter in Prozessnamen, die fast immer ein Crypto-Miner sind
MINER_NAMEN = ["xmrig", "xmr-stak", "minerd", "cpuminer", "ethminer", "nbminer", "lolminer",
               "phoenixminer", "nanominer", "srbminer", "t-rex", "kdevtmpfsi", "kinsing",
               "cryptonight", "nicehash"]

# ab wie viel Prozent Auslastung im Schnitt der letzten 15 Minuten gemeldet wird
CPU_GRENZE = 90
RAM_GRENZE = 95

# wie lange die CPU-Momentaufnahme dauert
MESSDAUER_SEKUNDEN = 2

# Shells, mit denen man sich nicht anmelden kann
KEIN_LOGIN = ["nologin", "false", "sync", "halt", "shutdown"]


class Ergebnis:
    """
    Sammelt alles, was der Check gefunden hat
    probleme:   [{"stufe": HOCH/MITTEL, "titel": ..., "text": ...}]
    kennzahlen: {"CPU (15 min)": "4 %", ...}
    logins:     erfolgreiche Logins als fertige Textzeilen
    geprueft:   was ohne Befund geprüft wurde, als Textzeilen
    nicht_pruefbar: was nicht geprüft werden konnte, mit Grund
    """

    def __init__(self):
        self.probleme = []
        self.kennzahlen = {}
        self.logins = []
        self.geprueft = []
        self.nicht_pruefbar = []

    def problem(self, stufe, titel, text=""):
        self.probleme.append({"stufe": stufe, "titel": titel, "text": text})

    def anzahl(self, stufe):
        zaehler = 0
        for problem in self.probleme:
            if problem["stufe"] == stufe:
                zaehler = zaehler + 1
        return zaehler

    def sortierte_probleme(self):
        """Hohe zuerst, innerhalb einer Stufe in der Reihenfolge, in der sie gefunden wurden"""
        ergebnis = []
        for problem in self.probleme:
            if problem["stufe"] == HOCH:
                ergebnis.append(problem)
        for problem in self.probleme:
            if problem["stufe"] != HOCH:
                ergebnis.append(problem)
        return ergebnis


def pruefen():
    """Führt alle Prüfungen aus. Ausgabe: ein Ergebnis"""
    ergebnis = Ergebnis()

    schritte = [
        ("Logins", logins_pruefen),
        ("CPU", cpu_pruefen),
        ("Arbeitsspeicher", speicher_pruefen),
        ("Offene Ports", ports_pruefen),
        ("Firewall", firewall_pruefen),
        ("Benutzerkonten", benutzer_pruefen),
        ("Updates", updates_pruefen),
    ]

    for name, schritt in schritte:
        try:
            schritt(ergebnis)
        except Exception as fehler:
            ergebnis.nicht_pruefbar.append(name + ": " + str(fehler)[:200])

    return ergebnis


def datei_lesen(pfad):
    datei = open(pfad, "r", encoding="utf-8", errors="replace")
    inhalt = datei.read()
    datei.close()
    return inhalt


# ================================================================ Logins

ERFOLG_MUSTER = re.compile(r"Accepted (\S+) for (\S+) from (\S+) port \d+")

# jede Zeile zählt als ein Versuch. "Failed ... for invalid user" fehlt absichtlich,
# weil zum selben Versuch immer auch eine "Invalid user"-Zeile kommt
FEHL_MUSTER = [
    (re.compile(r"Invalid user (\S*) from (\S+)"), "unbekannter Benutzer"),
    (re.compile(r"Failed \S+ for (?!invalid user )(\S+) from (\S+) port"), "falsches Passwort"),
    (re.compile(r"Connection closed by authenticating user (\S+) (\S+) port \d+ \[preauth\]"), "Schlüssel abgelehnt"),
    (re.compile(r"maximum authentication attempts exceeded for (?:invalid user )?(\S+) from (\S+) port"),
     "zu viele Versuche"),
]

SUDO_MUSTER = re.compile(r"pam_unix\(sudo:auth\): authentication failure;.*\buser=(\S+)")

ZEILEN_MUSTER = re.compile(r"^(\S+) \S+ (sshd|sshd-session|sudo)(?:\[\d+\])?: (.*)$")


def journal_lesen(stunden):
    """
    Ausgabe: die Journal-Zeilen von sshd und sudo der letzten Stunden
    Ohne Rechte gibt journalctl keinen Fehler zurück, sondern nur einen Hinweis und
    eine leere Liste - darum wird der Hinweis extra erkannt
    """
    befehl = ["journalctl", "--no-pager", "-o", "short-iso", "--since", "-" + str(stunden) + "h",
              "SYSLOG_IDENTIFIER=sshd", "SYSLOG_IDENTIFIER=sshd-session", "SYSLOG_IDENTIFIER=sudo"]
    umgebung = dict(os.environ)
    umgebung["LC_ALL"] = "C"

    try:
        lauf = subprocess.run(befehl, capture_output=True, text=True, timeout=30, env=umgebung)
    except FileNotFoundError:
        raise RuntimeError("journalctl gibt es hier nicht")

    if "not seeing messages" in lauf.stderr or "No journal files" in lauf.stderr:
        raise RuntimeError("kein Zugriff aufs Journal - steward braucht die Gruppe systemd-journal")
    if lauf.returncode != 0:
        raise RuntimeError("journalctl: " + lauf.stderr.strip()[:150])

    zeilen = []
    for zeile in lauf.stdout.splitlines():
        if zeile.startswith("--"):
            continue
        zeilen.append(zeile)
    return zeilen


def login_zeilen_auswerten(zeilen):
    """
    Eingabe: Journal-Zeilen im Format short-iso
    Ausgabe: {"erfolge": [...], "fehlversuche": [...], "sudo_fehler": [...]}
    """
    erfolge = []
    fehlversuche = []
    sudo_fehler = []

    for zeile in zeilen:
        treffer = ZEILEN_MUSTER.match(zeile)
        if treffer is None:
            continue

        zeit = treffer.group(1)
        programm = treffer.group(2)
        nachricht = treffer.group(3)

        if programm == "sudo":
            sudo_treffer = SUDO_MUSTER.search(nachricht)
            if sudo_treffer is not None:
                sudo_fehler.append({"zeit": zeit, "benutzer": sudo_treffer.group(1)})
            continue

        erfolg = ERFOLG_MUSTER.search(nachricht)
        if erfolg is not None:
            erfolge.append({"zeit": zeit, "methode": erfolg.group(1), "benutzer": erfolg.group(2),
                            "adresse": erfolg.group(3)})
            continue

        for muster, art in FEHL_MUSTER:
            fehl = muster.search(nachricht)
            if fehl is not None:
                benutzer = fehl.group(1)
                if benutzer == "":
                    benutzer = "(leer)"
                fehlversuche.append({"zeit": zeit, "benutzer": benutzer, "adresse": fehl.group(2), "art": art})
                break

    return {"erfolge": erfolge, "fehlversuche": fehlversuche, "sudo_fehler": sudo_fehler}


def ist_vertraut(adresse):
    """Kommt die Adresse aus dem Heimnetz, von Tailscale oder vom Server selbst?"""
    try:
        wert = ipaddress.ip_address(adresse)
    except ValueError:
        return False

    if wert.version == 6 and wert.ipv4_mapped is not None:
        wert = wert.ipv4_mapped

    for netz in VERTRAUTE_NETZE:
        if wert.version == netz.version and wert in netz:
            return True
    return False


def ist_tailscale(adresse):
    """Ist das eine Adresse im Tailnet (100.64.0.0/10 bzw. fd7a:115c:a1e0::/48)?"""
    try:
        wert = ipaddress.ip_address(adresse)
    except ValueError:
        return False

    for netz in TAILSCALE_NETZE:
        if wert.version == netz.version and wert in netz:
            return True
    return False


def zeit_lokal(zeit_text):
    """2026-12-05T10:41:05+0000 wird zu 05.12. 11:41"""
    try:
        wert = datetime.strptime(zeit_text, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return zeit_text
    return wert.astimezone(zone()).strftime("%d.%m. %H:%M")


def herkunft(adresse):
    if ist_tailscale(adresse):
        return "Tailscale"
    if ist_vertraut(adresse):
        return "Heimnetz"
    return "Internet"


def logins_bewerten(ergebnis, ausgewertet):
    erfolge = ausgewertet["erfolge"]
    fehlversuche = ausgewertet["fehlversuche"]
    sudo_fehler = ausgewertet["sudo_fehler"]

    ergebnis.kennzahlen["Anmeldungen 24 h"] = str(len(erfolge))
    ergebnis.kennzahlen["Fehlversuche 24 h"] = str(len(fehlversuche) + len(sudo_fehler))

    # erfolgreiche Logins: von außen ist das der Ernstfall
    for erfolg in erfolge:
        # z.B. "07.12. 09:12 · lorenz · Tailscale (100.101.20.5)"
        zeile = (zeit_lokal(erfolg["zeit"]) + " · " + erfolg["benutzer"] + " · " + herkunft(erfolg["adresse"])
                 + " (" + erfolg["adresse"] + ")")
        ergebnis.logins.append(zeile)
        if not ist_vertraut(erfolg["adresse"]):
            ergebnis.problem(HOCH, "Anmeldung von fremder Adresse",
                             zeile + "\nNicht du? Server vom Netz nehmen.")

    # fehlgeschlagene Versuche, nach Herkunft getrennt
    von_aussen = []
    von_innen = []
    for versuch in fehlversuche:
        if ist_vertraut(versuch["adresse"]):
            von_innen.append(versuch)
        else:
            von_aussen.append(versuch)

    if len(von_aussen) > 0:
        ergebnis.problem(HOCH, str(len(von_aussen)) + " Anmeldeversuche aus dem Internet",
                         "SSH ist von außen erreichbar - Portweiterleitung im Router prüfen.\n"
                         + versuche_text(von_aussen))

    if len(von_innen) > 0:
        ergebnis.problem(MITTEL, str(len(von_innen)) + " fehlgeschlagene Anmeldungen",
                         versuche_text(von_innen))

    if len(sudo_fehler) > 0:
        benutzer = []
        for fehler in sudo_fehler:
            if fehler["benutzer"] not in benutzer:
                benutzer.append(fehler["benutzer"])
        ergebnis.problem(MITTEL, str(len(sudo_fehler)) + " falsche Admin-Passwörter",
                         ", ".join(benutzer) + " · zuletzt " + zeit_lokal(sudo_fehler[-1]["zeit"]))

    if len(fehlversuche) == 0 and len(sudo_fehler) == 0:
        ergebnis.geprueft.append("Keine fehlgeschlagenen Anmeldungen (24 h)")
    if len(erfolge) > 0 and ergebnis.anzahl(HOCH) == 0:
        ergebnis.geprueft.append("Alle Anmeldungen aus Heimnetz oder Tailscale")


def versuche_text(versuche):
    """Fasst Versuche pro Adresse zusammen: 10.0.0.23: 4× (root, admin)"""
    reihenfolge = []
    pro_adresse = {}
    for versuch in versuche:
        adresse = versuch["adresse"]
        if adresse not in pro_adresse:
            pro_adresse[adresse] = {"anzahl": 0, "benutzer": []}
            reihenfolge.append(adresse)
        pro_adresse[adresse]["anzahl"] = pro_adresse[adresse]["anzahl"] + 1
        if versuch["benutzer"] not in pro_adresse[adresse]["benutzer"]:
            pro_adresse[adresse]["benutzer"].append(versuch["benutzer"])

    zeilen = []
    for adresse in reihenfolge[:5]:
        eintrag = pro_adresse[adresse]
        zeilen.append(adresse + ": " + str(eintrag["anzahl"]) + "× (" + ", ".join(eintrag["benutzer"][:4]) + ")")
    if len(reihenfolge) > 5:
        zeilen.append("und " + str(len(reihenfolge) - 5) + " weitere Adressen")
    return "\n".join(zeilen)


def logins_pruefen(ergebnis):
    zeilen = journal_lesen(LOGIN_STUNDEN)
    logins_bewerten(ergebnis, login_zeilen_auswerten(zeilen))


# ================================================================ CPU

def cpu_gesamt_lesen():
    """Ausgabe: (alle Ticks, Leerlauf-Ticks) aus /proc/stat"""
    erste_zeile = datei_lesen("/proc/stat").splitlines()[0]
    werte = []
    for teil in erste_zeile.split()[1:9]:
        werte.append(int(teil))
    gesamt = 0
    for wert in werte:
        gesamt = gesamt + wert
    leerlauf = werte[3] + werte[4]
    return gesamt, leerlauf


def prozesse_lesen():
    """Ausgabe: {pid: {"name": ..., "ticks": ...}} für alle Prozesse, die man lesen kann"""
    prozesse = {}
    for eintrag in os.listdir("/proc"):
        if not eintrag.isdigit():
            continue
        try:
            inhalt = datei_lesen("/proc/" + eintrag + "/stat")
        except OSError:
            continue    # Prozess ist inzwischen weg
        # der Name steht in Klammern und darf selbst Leerzeichen enthalten
        anfang = inhalt.find("(")
        ende = inhalt.rfind(")")
        if anfang < 0 or ende < 0:
            continue
        name = inhalt[anfang + 1:ende]
        felder = inhalt[ende + 2:].split()
        # Feld 14 und 15 der stat-Datei (utime, stime) - nach dem Namen ab Feld 3 gezählt
        ticks = int(felder[11]) + int(felder[12])
        prozesse[int(eintrag)] = {"name": name, "ticks": ticks}
    return prozesse


def prozess_benutzer(pid):
    try:
        for zeile in datei_lesen("/proc/" + str(pid) + "/status").splitlines():
            if zeile.startswith("Uid:"):
                uid = int(zeile.split()[1])
                return benutzername(uid)
    except OSError:
        return "?"
    return "?"


def benutzername(uid):
    try:
        import pwd
        return pwd.getpwuid(uid).pw_name
    except (ImportError, KeyError):
        return str(uid)


def prozess_befehl(pid):
    try:
        roh = open("/proc/" + str(pid) + "/cmdline", "rb").read()
    except OSError:
        return ""
    return roh.replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()


def cpu_messen(sekunden):
    """
    Zwei Aufnahmen im Abstand von ein paar Sekunden
    Ausgabe: (Gesamtauslastung in %, Liste der Prozesse mit ihrem Anteil an der ganzen CPU in %)
    """
    gesamt_vorher, leerlauf_vorher = cpu_gesamt_lesen()
    prozesse_vorher = prozesse_lesen()
    time.sleep(sekunden)
    gesamt_nachher, leerlauf_nachher = cpu_gesamt_lesen()
    prozesse_nachher = prozesse_lesen()

    differenz = gesamt_nachher - gesamt_vorher
    if differenz <= 0:
        return 0, []

    auslastung = round(100 * (1 - (leerlauf_nachher - leerlauf_vorher) / differenz))

    liste = []
    for pid in prozesse_nachher:
        if pid not in prozesse_vorher:
            continue
        verbraucht = prozesse_nachher[pid]["ticks"] - prozesse_vorher[pid]["ticks"]
        if verbraucht <= 0:
            continue
        liste.append({"pid": pid, "name": prozesse_nachher[pid]["name"],
                      "prozent": round(100 * verbraucht / differenz)})

    # größte zuerst, ohne sorted(key=...) - einfaches Einsortieren
    sortiert = []
    for prozess in liste:
        stelle = 0
        while stelle < len(sortiert) and sortiert[stelle]["prozent"] >= prozess["prozent"]:
            stelle = stelle + 1
        sortiert.insert(stelle, prozess)

    return auslastung, sortiert


def programmname(befehl):
    """Nur das Programm selbst, ohne Pfad und ohne Argumente: /tmp/.x/xmrig --donate 0 -> xmrig"""
    teile = befehl.split(" ", 1)
    if len(teile) == 0 or teile[0] == "":
        return ""
    return os.path.basename(teile[0])


def ist_miner(name, befehl):
    """
    Schaut nur auf den Prozessnamen und das gestartete Programm, nicht auf die Argumente -
    sonst wäre schon ein "grep xmrig" verdächtig
    """
    text = (name + " " + programmname(befehl)).lower()
    for wort in MINER_NAMEN:
        if wort in text:
            return wort
    return None


def cpu_bewerten(ergebnis, last_15_prozent, auslastung_jetzt, top, verdaechtige):
    """
    last_15_prozent: Durchschnitt der letzten 15 Minuten in % aller Kerne
    top: Prozesse mit Anteil, größte zuerst
    verdaechtige: [{"pid", "name", "befehl", "benutzer", "wort"}]
    """
    ergebnis.kennzahlen["Prozessor-Last"] = str(last_15_prozent) + " %"

    for prozess in verdaechtige:
        ergebnis.problem(HOCH, "Verdächtiges Programm: " + prozess["name"],
                         "Typischer Miner-Name · PID " + str(prozess["pid"]) + " · " + prozess["benutzer"]
                         + "\n" + prozess["befehl"][:200])

    if last_15_prozent >= CPU_GRENZE:
        zeilen = ["15-Min-Schnitt " + str(last_15_prozent) + " %, jetzt " + str(auslastung_jetzt) + " %"]
        for prozess in top[:3]:
            zeilen.append(prozess["name"] + " (PID " + str(prozess["pid"]) + ", " + prozess.get("benutzer", "?")
                          + "): " + str(prozess["prozent"]) + " %")
        ergebnis.problem(MITTEL, "Prozessor dauerhaft ausgelastet", "\n".join(zeilen))
    else:
        ergebnis.geprueft.append("CPU normal ausgelastet (" + str(last_15_prozent) + " % im 15-Minuten-Schnitt)")

    if len(verdaechtige) == 0:
        ergebnis.geprueft.append("Kein Prozess mit Miner-Namen")


def cpu_pruefen(ergebnis):
    kerne = os.cpu_count()
    if kerne is None or kerne < 1:
        kerne = 1
    last_15_prozent = round(100 * os.getloadavg()[2] / kerne)

    auslastung, top = cpu_messen(MESSDAUER_SEKUNDEN)
    for prozess in top[:3]:
        prozess["benutzer"] = prozess_benutzer(prozess["pid"])

    verdaechtige = []
    for pid in prozesse_lesen():
        befehl = prozess_befehl(pid)
        name = ""
        try:
            name = datei_lesen("/proc/" + str(pid) + "/comm").strip()
        except OSError:
            continue
        wort = ist_miner(name, befehl)
        if wort is not None:
            verdaechtige.append({"pid": pid, "name": name, "befehl": befehl,
                                 "benutzer": prozess_benutzer(pid), "wort": wort})

    cpu_bewerten(ergebnis, last_15_prozent, auslastung, top, verdaechtige)


# ================================================================ Arbeitsspeicher

def speicher_auswerten(meminfo_text):
    """Ausgabe: belegter Arbeitsspeicher in % (verfügbar zählt als frei, Cache also nicht als belegt)"""
    werte = {}
    for zeile in meminfo_text.splitlines():
        teile = zeile.split()
        if len(teile) >= 2:
            werte[teile[0].rstrip(":")] = int(teile[1])
    gesamt = werte.get("MemTotal", 0)
    verfuegbar = werte.get("MemAvailable", 0)
    if gesamt == 0:
        return 0
    return round(100 * (gesamt - verfuegbar) / gesamt)


def speicher_pruefen(ergebnis):
    belegt = speicher_auswerten(datei_lesen("/proc/meminfo"))
    ergebnis.kennzahlen["Arbeitsspeicher"] = str(belegt) + " %"
    if belegt >= RAM_GRENZE:
        ergebnis.problem(MITTEL, "Arbeitsspeicher fast voll", str(belegt) + " % belegt")


# ================================================================ Offene Ports

def hex_zu_adresse(hex_text):
    """Adresse aus /proc/net/tcp(6): IPv4 als 8, IPv6 als 32 Hex-Zeichen, jeweils verdreht gespeichert"""
    if len(hex_text) == 8:
        return str(ipaddress.IPv4Address(bytes.fromhex(hex_text)[::-1]))

    roh = b""
    for stelle in range(0, 32, 8):
        roh = roh + bytes.fromhex(hex_text[stelle:stelle + 8])[::-1]
    adresse = ipaddress.IPv6Address(roh)
    if adresse.ipv4_mapped is not None:
        return str(adresse.ipv4_mapped)
    return str(adresse)


def lauschende_ports(tcp_text):
    """
    Eingabe: Inhalt von /proc/net/tcp oder tcp6
    Ausgabe: [(adresse, port)] aller Sockets im Zustand LISTEN (0A)
    """
    ergebnis = []
    for zeile in tcp_text.splitlines()[1:]:
        teile = zeile.split()
        if len(teile) < 4:
            continue
        if teile[3] != "0A":
            continue
        adresse_hex, port_hex = teile[1].split(":")
        ergebnis.append((hex_zu_adresse(adresse_hex), int(port_hex, 16)))
    return ergebnis


def ist_von_aussen_erreichbar(adresse):
    """Lauscht der Socket im Heimnetz? Server-intern (127.0.0.1) und Tailnet zählen nicht"""
    wert = ipaddress.ip_address(adresse)
    if wert.is_loopback:
        return False
    if ist_tailscale(adresse):
        return False
    return True


def ports_bewerten(ergebnis, lauschend, erlaubte):
    unerwartet = []
    for adresse, port in lauschend:
        if not ist_von_aussen_erreichbar(adresse):
            continue
        if str(port) in erlaubte:
            continue
        if port not in unerwartet:
            unerwartet.append(port)

    for port in unerwartet:
        ergebnis.problem(MITTEL, "Unbekannter offener Zugang (Port " + str(port) + ")",
                         "Prüfen: sudo ss -tlnp | grep :" + str(port))

    if len(unerwartet) == 0:
        ergebnis.geprueft.append("Nach außen nur erlaubte Ports offen (" + ", ".join(erlaubte) + ")")


def ports_pruefen(ergebnis):
    lauschend = []
    for pfad in ["/proc/net/tcp", "/proc/net/tcp6"]:
        if os.path.exists(pfad):
            lauschend.extend(lauschende_ports(datei_lesen(pfad)))
    ports_bewerten(ergebnis, lauschend, EINSTELLUNGEN.erlaubte_ports)


# ================================================================ Firewall

def firewall_pruefen(ergebnis):
    pfad = "/etc/ufw/ufw.conf"
    if not os.path.exists(pfad):
        raise RuntimeError("ufw ist nicht installiert")

    an = False
    for zeile in datei_lesen(pfad).splitlines():
        if zeile.strip().replace(" ", "").lower() == "enabled=yes":
            an = True

    if an:
        ergebnis.geprueft.append("Firewall (ufw) ist an")
    else:
        ergebnis.problem(HOCH, "Firewall ist aus", "sudo ufw enable")


# ================================================================ Benutzerkonten

def benutzer_bewerten(ergebnis, passwd_text, bekannte):
    zweite_roots = []
    unbekannte = []

    for zeile in passwd_text.splitlines():
        teile = zeile.split(":")
        if len(teile) < 7:
            continue
        name = teile[0]
        try:
            uid = int(teile[2])
        except ValueError:
            continue
        shell = teile[6].strip()

        if uid == 0 and name != "root":
            zweite_roots.append(name)
            continue

        if uid < 1000 or uid == 65534:
            continue    # Systemkonten (steward, tradingbot, ...) und nobody

        kann_login = True
        for wort in KEIN_LOGIN:
            if shell.endswith(wort):
                kann_login = False
        if kann_login and name not in bekannte:
            unbekannte.append(name)

    for name in zweite_roots:
        ergebnis.problem(HOCH, "Zweites Admin-Konto: " + name,
                         "Hat dieselben Rechte wie root.")
    for name in unbekannte:
        ergebnis.problem(HOCH, "Unbekanntes Benutzerkonto: " + name,
                         "Nicht in STEWARD_BEKANNTE_BENUTZER")

    if len(zweite_roots) == 0 and len(unbekannte) == 0:
        ergebnis.geprueft.append("Keine fremden Benutzerkonten")


def benutzer_pruefen(ergebnis):
    benutzer_bewerten(ergebnis, datei_lesen("/etc/passwd"), EINSTELLUNGEN.bekannte_benutzer)


# ================================================================ Updates

def updates_auswerten(text):
    """
    Eingabe: Inhalt von /var/lib/update-notifier/updates-available
    Ausgabe: (alle Updates, davon Sicherheitsupdates)
    """
    alle = 0
    sicherheit = 0

    treffer = re.search(r"(\d+) updates? can be applied immediately", text)
    if treffer is not None:
        alle = int(treffer.group(1))

    treffer = re.search(r"(\d+) of these updates (?:is a|are) (?:standard )?security updates?", text)
    if treffer is not None:
        sicherheit = int(treffer.group(1))

    return alle, sicherheit


def updates_pruefen(ergebnis):
    pfad = "/var/lib/update-notifier/updates-available"
    if os.path.exists(pfad):
        alle, sicherheit = updates_auswerten(datei_lesen(pfad))
        if sicherheit > 0:
            ergebnis.problem(MITTEL, str(sicherheit) + " Sicherheitsupdates offen",
                             "sudo apt update && sudo apt upgrade")
        else:
            ergebnis.geprueft.append("Keine offenen Sicherheitsupdates")

    if os.path.exists("/run/reboot-required") or os.path.exists("/var/run/reboot-required"):
        ergebnis.problem(MITTEL, "Neustart nötig", "sudo reboot")
