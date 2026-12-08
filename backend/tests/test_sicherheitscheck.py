"""
Tests für den Sicherheits-Check

Die Auswertung bekommt Text wie am echten Server (Journal-Zeilen, /proc-Dateien, /etc/passwd),
dadurch laufen die Tests auch ohne Ubuntu-Server
"""

from app.dienste import sicherheitscheck as sc

JOURNAL = """\
2026-12-07T08:12:01+0000 pesenhofer-server sshd[2211]: Accepted publickey for lorenz from 100.101.20.5 port 51234 ssh2: ED25519 SHA256:abc
2026-12-07T09:00:00+0000 pesenhofer-server sshd[2300]: Invalid user admin from 10.0.0.23 port 40000
2026-12-07T09:00:01+0000 pesenhofer-server sshd[2300]: Failed password for invalid user admin from 10.0.0.23 port 40000 ssh2
2026-12-07T09:00:05+0000 pesenhofer-server sshd[2301]: Connection closed by authenticating user root 10.0.0.23 port 40002 [preauth]
2026-12-07T09:30:00+0000 pesenhofer-server sshd[2400]: Received disconnect from 10.0.0.23 port 40003:11: Bye Bye [preauth]
2026-12-07T10:00:00+0000 pesenhofer-server sudo[2500]: pam_unix(sudo:auth): authentication failure; logname=lorenz uid=1000 euid=0 tty=/dev/pts/0 ruser=lorenz rhost=  user=lorenz
2026-12-07T10:00:09+0000 pesenhofer-server sudo[2500]:   lorenz : TTY=pts/0 ; PWD=/home/lorenz ; USER=root ; COMMAND=/usr/bin/apt update
"""


# ---------------------------------------------------------------- Logins

def test_journal_wird_richtig_gezaehlt():
    ausgewertet = sc.login_zeilen_auswerten(JOURNAL.splitlines())

    assert len(ausgewertet["erfolge"]) == 1
    assert ausgewertet["erfolge"][0]["benutzer"] == "lorenz"
    assert ausgewertet["erfolge"][0]["adresse"] == "100.101.20.5"

    # "Invalid user" und "Failed ... invalid user" sind derselbe Versuch, zählt also einmal
    assert len(ausgewertet["fehlversuche"]) == 2
    assert ausgewertet["fehlversuche"][0]["benutzer"] == "admin"
    assert ausgewertet["fehlversuche"][1]["art"] == "Schlüssel abgelehnt"

    assert len(ausgewertet["sudo_fehler"]) == 1


def test_eigene_logins_sind_kein_problem():
    ergebnis = sc.Ergebnis()
    zeilen = [JOURNAL.splitlines()[0]]
    sc.logins_bewerten(ergebnis, sc.login_zeilen_auswerten(zeilen))

    assert ergebnis.probleme == []
    assert ergebnis.kennzahlen["Anmeldungen 24 h"] == "1"
    assert "Tailscale" in ergebnis.logins[0]
    assert "Keine fehlgeschlagenen Anmeldungen (24 h)" in ergebnis.geprueft


def test_fehlversuche_aus_dem_heimnetz_sind_mittel():
    ergebnis = sc.Ergebnis()
    sc.logins_bewerten(ergebnis, sc.login_zeilen_auswerten(JOURNAL.splitlines()))

    titel = []
    for problem in ergebnis.probleme:
        titel.append(problem["titel"])
        assert problem["stufe"] == sc.MITTEL

    assert "2 fehlgeschlagene Anmeldungen" in titel
    assert "1 falsche Admin-Passwörter" in titel
    assert ergebnis.kennzahlen["Fehlversuche 24 h"] == "3"


def test_login_von_aussen_ist_hoch():
    zeile = ("2026-12-07T03:00:00+0000 pesenhofer-server sshd[1]: Accepted publickey for lorenz "
             "from 203.0.113.9 port 4444 ssh2: ED25519 SHA256:x")
    ergebnis = sc.Ergebnis()
    sc.logins_bewerten(ergebnis, sc.login_zeilen_auswerten([zeile]))

    assert ergebnis.anzahl(sc.HOCH) == 1
    assert ergebnis.probleme[0]["titel"] == "Anmeldung von fremder Adresse"
    assert "203.0.113.9" in ergebnis.probleme[0]["text"]


def test_versuche_aus_dem_internet_sind_hoch():
    zeilen = []
    for nummer in range(4):
        zeilen.append("2026-12-07T03:00:0" + str(nummer) + "+0000 h sshd[1]: Invalid user test from 198.51.100.7 port 1")
    ergebnis = sc.Ergebnis()
    sc.logins_bewerten(ergebnis, sc.login_zeilen_auswerten(zeilen))

    assert ergebnis.probleme[0]["stufe"] == sc.HOCH
    assert "4 Anmeldeversuche aus dem Internet" == ergebnis.probleme[0]["titel"]
    assert "198.51.100.7: 4×" in ergebnis.probleme[0]["text"]


def test_neueres_openssh_heisst_sshd_session():
    zeile = "2026-12-07T03:00:00+0000 h sshd-session[7]: Invalid user x from 10.0.0.9 port 1"
    ausgewertet = sc.login_zeilen_auswerten([zeile])
    assert len(ausgewertet["fehlversuche"]) == 1


def test_vertraute_adressen():
    assert sc.ist_vertraut("10.0.0.14")
    assert sc.ist_vertraut("100.126.255.88")
    assert sc.ist_vertraut("fd7a:115c:a1e0::1")
    assert sc.ist_vertraut("::ffff:192.168.1.5")
    assert not sc.ist_vertraut("8.8.8.8")
    assert not sc.ist_vertraut("2001:db8::1")
    assert not sc.ist_vertraut("kein-ip")


def test_zeit_wird_lokal():
    # Server läuft auf UTC, angezeigt wird Wiener Zeit
    assert sc.zeit_lokal("2026-12-07T08:12:01+0000") == "07.12. 09:12"


# ---------------------------------------------------------------- CPU

def test_cpu_normal():
    ergebnis = sc.Ergebnis()
    sc.cpu_bewerten(ergebnis, 4, 2, [], [])

    assert ergebnis.probleme == []
    assert ergebnis.kennzahlen["Prozessor-Last"] == "4 %"


def test_cpu_dauerhaft_voll_nennt_die_verbraucher():
    ergebnis = sc.Ergebnis()
    top = [{"pid": 999, "name": "kworker", "prozent": 97, "benutzer": "www-data"}]
    sc.cpu_bewerten(ergebnis, 98, 99, top, [])

    assert ergebnis.probleme[0]["titel"] == "Prozessor dauerhaft ausgelastet"
    assert "kworker (PID 999, www-data): 97 %" in ergebnis.probleme[0]["text"]


def test_miner_wird_erkannt():
    assert sc.ist_miner("xmrig", "/tmp/.x/xmrig --donate-level 0") == "xmrig"
    assert sc.ist_miner("kdevtmpfsi", "") == "kdevtmpfsi"
    # nur der Programmname zählt, nicht die Argumente
    assert sc.ist_miner("grep", "grep xmrig /var/log/syslog") is None
    assert sc.ist_miner("python3", "/opt/steward/backend/.venv/bin/python3 -m uvicorn") is None


def test_miner_ist_hoch():
    ergebnis = sc.Ergebnis()
    verdaechtig = [{"pid": 4242, "name": "xmrig", "befehl": "/tmp/xmrig", "benutzer": "steward", "wort": "xmrig"}]
    sc.cpu_bewerten(ergebnis, 99, 99, [], verdaechtig)

    assert ergebnis.sortierte_probleme()[0]["titel"] == "Verdächtiges Programm: xmrig"
    assert ergebnis.anzahl(sc.HOCH) == 1


# ---------------------------------------------------------------- Arbeitsspeicher

def test_speicher():
    text = "MemTotal:        8000000 kB\nMemFree:          200000 kB\nMemAvailable:    2000000 kB\n"
    assert sc.speicher_auswerten(text) == 75


# ---------------------------------------------------------------- Ports

TCP = """\
  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode
   0: 00000000:0016 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 1 1
   1: 0100007F:1F40 00000000:0000 0A 00000000:00000000 00:00000000 00000000   999        0 2 1
   2: 3500007F:0035 00000000:0000 0A 00000000:00000000 00:00000000 00000000   101        0 3 1
   3: 58FF7E64:01BB 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 4 1
   4: 0E00000A:0016 1700000A:9C40 01 00000000:00000000 00:00000000 00000000     0        0 5 1
   5: 00000000:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000        0 6 1
"""


def test_proc_net_tcp_lesen():
    lauschend = sc.lauschende_ports(TCP)

    assert ("0.0.0.0", 22) in lauschend
    assert ("127.0.0.1", 8000) in lauschend
    assert ("100.126.255.88", 443) in lauschend
    # Zeile 4 ist eine bestehende Verbindung, kein Lauschen
    assert len(lauschend) == 5


def test_ipv6_adresse_lesen():
    assert sc.hex_zu_adresse("00000000000000000000000001000000") == "::1"
    assert sc.hex_zu_adresse("0000000000000000FFFF00000E00000A") == "10.0.0.14"


def test_nur_unerwartete_ports_werden_gemeldet():
    ergebnis = sc.Ergebnis()
    sc.ports_bewerten(ergebnis, sc.lauschende_ports(TCP), ["22"])

    # 22 erlaubt, 8000 nur am Server selbst, 443 nur im Tailnet - bleibt 8080
    assert len(ergebnis.probleme) == 1
    assert ergebnis.probleme[0]["titel"] == "Unbekannter offener Zugang (Port 8080)"


# ---------------------------------------------------------------- Benutzer, Updates

PASSWD = """\
root:x:0:0:root:/root:/bin/bash
daemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin
lorenz:x:1000:1000:Lorenz:/home/lorenz:/bin/bash
steward:x:998:998::/home/steward:/usr/sbin/nologin
tradingbot:x:997:997::/home/tradingbot:/usr/sbin/nologin
nobody:x:65534:65534:nobody:/nonexistent:/usr/sbin/nologin
"""


def test_normale_benutzer_sind_kein_problem():
    ergebnis = sc.Ergebnis()
    sc.benutzer_bewerten(ergebnis, PASSWD, ["lorenz"])
    assert ergebnis.probleme == []


def test_fremdes_konto_und_zweiter_root():
    text = PASSWD + "backup2:x:0:0::/root:/bin/bash\nhans:x:1001:1001::/home/hans:/bin/bash\n"
    ergebnis = sc.Ergebnis()
    sc.benutzer_bewerten(ergebnis, text, ["lorenz"])

    titel = []
    for problem in ergebnis.probleme:
        titel.append(problem["titel"])
        assert problem["stufe"] == sc.HOCH
    assert "Zweites Admin-Konto: backup2" in titel
    assert "Unbekanntes Benutzerkonto: hans" in titel


def test_updates_auswerten():
    text = ("\n12 updates can be applied immediately.\n3 of these updates are standard security updates.\n"
            "To see these additional updates run: apt list --upgradable\n\n"
            "5 additional security updates can be applied with ESM Apps.\n")
    assert sc.updates_auswerten(text) == (12, 3)
    assert sc.updates_auswerten("0 updates can be applied immediately.\n") == (0, 0)


# ---------------------------------------------------------------- Gesamt

def test_ein_kaputter_teil_bricht_nicht_alles_ab(monkeypatch):
    def kaputt(ergebnis):
        raise RuntimeError("geht nicht")

    monkeypatch.setattr(sc, "logins_pruefen", kaputt)
    monkeypatch.setattr(sc, "cpu_pruefen", kaputt)
    monkeypatch.setattr(sc, "ports_pruefen", kaputt)

    ergebnis = sc.pruefen()

    assert "Logins: geht nicht" in ergebnis.nicht_pruefbar
    assert len(ergebnis.nicht_pruefbar) >= 3


def test_link_local_mit_netzwerkkarte_ist_heimnetz():
    # so steht ein Login über IPv6 im lokalen Netz im Journal
    zeile = ("2026-12-07T13:04:43+0000 h sshd[1]: Accepted publickey for lorenz from "
             "fe80::c195:5de:a436:4b4e%enp0s31f6 port 50000 ssh2: ED25519 SHA256:x")
    ergebnis = sc.Ergebnis()
    sc.logins_bewerten(ergebnis, sc.login_zeilen_auswerten([zeile]))

    assert ergebnis.probleme == []
    assert "Heimnetz" in ergebnis.logins[0]
