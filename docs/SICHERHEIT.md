# Steward absichern — Prüfliste

Der Server ist nur über Tailscale erreichbar, damit fällt die Hälfte der üblichen
Sorgen weg. Was bleibt, steht hier. Punkt für Punkt abhaken, jede Zeile ist eine
eigene Sache.

## 1. Nicht ins Internet hängen

- [ ] **Keine** Portweiterleitung im Router, **kein** DynDNS
- [ ] Firewall: nur das Tailscale-Netz darf rein

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow in on tailscale0
sudo ufw enable
sudo ufw status verbose
```

- [ ] uvicorn nur an `127.0.0.1` binden, nie an `0.0.0.0` (steht so in `steward.service`).
      Nach außen nur über `tailscale serve` — das ist nur im eigenen Tailnet erreichbar,
      **nicht** `tailscale funnel` verwenden (das wäre öffentlich im Internet)

## 2. Tailscale

- [ ] Im Admin-Panel für den Server **„Disable key expiry"** setzen. Sonst läuft der
      Schlüssel nach einigen Monaten ab, Steward ist plötzlich weg, und du suchst
      den Fehler im Code
- [ ] iPhone und PC im selben Tailnet
- [ ] Maschinenname ohne persönliche Daten (landet mit dem HTTPS-Zertifikat in
      öffentlichen Zertifikats-Logs)

## 3. Schlüssel

- [ ] `STEWARD_API_KEY` erzeugen mit `openssl rand -hex 32`
- [ ] Eigener Anthropic-Key **nur für Steward** (einzeln widerrufbar)
- [ ] Spending-Limit in der Anthropic Console gesetzt
- [ ] Beide Keys stehen in `/etc/steward/steward.env`, nicht im Projektordner

```bash
sudo chown root:steward /etc/steward/steward.env
sudo chmod 640 /etc/steward/steward.env
```

- [ ] Vor jedem Push prüfen: `git status --short` zeigt **keine** `.env`

Der Anthropic-Key verlässt den Server nie. Die App kennt nur den Steward-Key.
Wenn das iPhone verloren geht, ist das Anthropic-Konto nicht betroffen.

## 4. Benutzer und Dienst

- [ ] Eigener Benutzer ohne Shell: `sudo useradd --system --no-create-home --shell /usr/sbin/nologin steward`
- [ ] Der Dienst läuft **nicht** als root (`User=steward` in der Unit)
- [ ] Härtungszeilen in `steward.service` sind drin (NoNewPrivileges, ProtectSystem, …)
- [ ] `STEWARD_SWAGGER_AN=false` im Betrieb — `/docs` zeigt sonst ohne Key das ganze
      API-Schema

## 5. Betriebssystem

- [ ] SSH nur mit Schlüssel: in `/etc/ssh/sshd_config`
      `PasswordAuthentication no` und `PermitRootLogin no`
- [ ] Automatische Sicherheitsupdates: `sudo apt install unattended-upgrades`
- [ ] Kein Auto-Login in eine Desktop-Sitzung

## 6. Wenig Rechte für Steward selbst

- [ ] Wenn später wieder Zugänge dazukommen: immer app-spezifische Passwörter,
      niemals das Hauptpasswort eines Kontos
- [ ] Zugänge nur lesend einrichten, wo das möglich ist

## 7. Die Grenze, die nicht verschoben wird

Das Modell liest fremde Texte — Webseiten, Foren. Die können absichtlich so
geschrieben sein, dass sie das Modell manipulieren. Solange die Modellantwort nur
geparstes JSON ist, das der Code prüft und in einen Bericht schreibt, ist das
Schlimmste ein blöder Bericht.

- [ ] **Keine** Werkzeug-Schnittstelle fürs Modell: keine Shell-Befehle, keine
      Dateizugriffe, kein Mailversand, nichts was nach außen wirkt
- [ ] Modellantworten immer gegen eine erwartete Struktur prüfen, nie direkt
      weiterverwenden

## 8. Backup

- [ ] Nächtliches Backup eingerichtet: [server/backup/LIESMICH.md](../server/backup/LIESMICH.md)
- [ ] Ab und zu eine Kopie auf den PC holen (nicht in OneDrive/iCloud — enthält Keys)
- [ ] BIOS: nach Stromausfall automatisch einschalten

Ein alter PC stirbt irgendwann. Ohne Kopie woanders sind Berichte, Todos und der
Verlauf der Testphase des Tradingbots dann weg.

## 9. iOS und HTTPS

iOS blockiert einfaches `http://` standardmäßig (App Transport Security). Gelöst mit
`tailscale serve` (siehe SETUP.md Abschnitt 5): Tailscale holt das Zertifikat selbst
und erneuert es, die App ruft `https://heimserver.tailXXXX.ts.net` auf. Keine
ATS-Ausnahme nötig.

Verschlüsselt ist der Verkehr übrigens sowieso — Tailscale ist WireGuard. HTTPS
brauchst du nicht für die Sicherheit, sondern weil iOS darauf besteht.

## 10. Am iPhone

- [ ] Der Steward-Key gehört in die **Keychain**, nicht in `UserDefaults`
      (umgesetzt in `Dienste/Schluesselbund.swift`)

## 11. Laufende Kontrolle: Systemcheck

Der Systemcheck läuft jede Stunde (Minute 5) und schaut neben den Modulen auch auf
den Server selbst (`backend/app/dienste/sicherheitscheck.py`). Alles nur lesend,
ohne root:

| Prüfung | Meldet |
|---|---|
| SSH-Logins (24 h) | **hoch:** Login oder Versuche von einer Adresse außerhalb von Heimnetz/Tailscale · **mittel:** fehlgeschlagene Versuche aus dem Heimnetz |
| sudo | **mittel:** falsche Passwörter |
| CPU | **hoch:** Prozess mit typischem Miner-Namen (xmrig, kinsing, …) · **mittel:** 15-Minuten-Schnitt ≥ 90 %, mit den größten Verbrauchern |
| Arbeitsspeicher | **mittel:** ≥ 95 % belegt |
| Offene Ports | **mittel:** TCP-Port aus dem Heimnetz erreichbar, der nicht in `STEWARD_ERLAUBTE_PORTS` steht (Standard `22`; 127.0.0.1 und Tailnet zählen nicht) |
| Firewall | **hoch:** ufw ist aus |
| Benutzerkonten | **hoch:** zweites Konto mit UID 0 oder ein Konto mit Login, das nicht in `STEWARD_BEKANNTE_BENUTZER` steht (Standard `lorenz`) |
| Updates | **mittel:** offene Sicherheitsupdates, Neustart nötig |

Bei einer hohen Meldung heißt der Bericht „Sicherheitswarnung" und die Meldung steht
in der Modul-Übersicht ganz vorne. Logins werden über 24 Stunden ausgewertet, eine
Meldung bleibt also bis zu einen Tag sichtbar.

Damit Steward die Logins lesen darf, ist der Dienst in der Gruppe `systemd-journal`
(`SupplementaryGroups` in `steward.service`). Fehlt das, steht im Bericht
„Nicht prüfbar: Logins".

- [ ] Kurzfassung des Systemchecks ab und zu anschauen
- [ ] Neuen Benutzer mit Login angelegt? → in `STEWARD_BEKANNTE_BENUTZER` eintragen
