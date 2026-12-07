"""
Seitengerüst und CSS der Weboberfläche

Gestaltung nach dem Design der iPhone-App (docs/APP-DESIGN-BRIEF.md):
- iOS-Stil: große Titel, gruppierte Listen, schwebende Tab-Leiste aus "Glas"
- hell und dunkel folgen der Einstellung am Gerät
- genau eine Akzentfarbe, in den Einstellungen wählbar (steht in einem Cookie)
- am iPhone als Symbol am Home-Bildschirm wie eine App (Manifest, Icon, Safe Areas)
"""

import html

from fastapi.responses import HTMLResponse

from app.web.symbole import svg

# Reihenfolge = Reihenfolge der Farbpunkte in den Einstellungen
AKZENTFARBEN = [
    {"name": "blau", "anzeige": "Blau", "punkt": "#007AFF"},
    {"name": "indigo", "anzeige": "Indigo", "punkt": "#5856D6"},
    {"name": "petrol", "anzeige": "Petrol", "punkt": "#1E9AAB"},
    {"name": "gruen", "anzeige": "Grün", "punkt": "#34C759"},
    {"name": "orange", "anzeige": "Orange", "punkt": "#FF9500"},
    {"name": "rot", "anzeige": "Rot", "punkt": "#FF3B30"},
    {"name": "rosa", "anzeige": "Rosa", "punkt": "#FF2D55"},
    {"name": "graphit", "anzeige": "Graphit", "punkt": "#8E8E93"},
]

STANDARD_AKZENT = "blau"

TABS = [
    {"name": "module", "anzeige": "Module", "ziel": "/", "icon": "raster"},
    {"name": "todos", "anzeige": "Todos", "ziel": "/todos", "icon": "liste"},
    {"name": "einkauf", "anzeige": "Einkauf", "ziel": "/einkauf", "icon": "korb"},
    {"name": "kosten", "anzeige": "Kosten", "ziel": "/verbrauch", "icon": "balken"},
    {"name": "einstellungen", "anzeige": "Einstellungen", "ziel": "/einstellungen", "icon": "zahnrad"},
]


def akzent_pruefen(wert):
    """Nur bekannte Farbnamen durchlassen, alles andere wird Blau"""
    for farbe in AKZENTFARBEN:
        if farbe["name"] == wert:
            return wert
    return STANDARD_AKZENT


CSS = """
:root{color-scheme:light dark;
--bg:#F2F2F7;--plain:#FFFFFF;--cell:#FFFFFF;--label:#000000;--label2:#6C6C70;--sep:#C6C6C8;
--fill:#E5E5EA;--track:#E5E5EA;--chev:#AEAEB2;--glass:rgba(255,255,255,0.78);--line:rgba(0,0,0,0.08);
--sel:rgba(0,0,0,0.07);--red:#D70015;--green:#1F7F38;--orange:#B35500;--bubble:#E9E9EB;
--skel:#E3E3E8;--shadow:0 6px 20px rgba(0,0,0,0.10)}
@media (prefers-color-scheme:dark){:root{
--bg:#000000;--plain:#000000;--cell:#1C1C1E;--label:#FFFFFF;--label2:#98989F;--sep:#38383A;
--fill:#2C2C2E;--track:#48484A;--chev:#636366;--glass:rgba(44,44,46,0.78);--line:rgba(255,255,255,0.10);
--sel:rgba(255,255,255,0.12);--red:#FF453A;--green:#30D158;--orange:#FF9F0A;--bubble:#262629;
--skel:#3A3A3C;--shadow:0 6px 20px rgba(0,0,0,0.55)}}
.akzent-blau{--accent:#006FE6;--afill:#006FE6}.akzent-indigo{--accent:#5856D6;--afill:#5856D6}
.akzent-petrol{--accent:#0E7C86;--afill:#0E7C86}.akzent-gruen{--accent:#1F7F38;--afill:#1F7F38}
.akzent-orange{--accent:#B35500;--afill:#B35500}.akzent-rot{--accent:#D70015;--afill:#D70015}
.akzent-rosa{--accent:#D30F45;--afill:#D30F45}.akzent-graphit{--accent:#3A3A3C;--afill:#3A3A3C}
@media (prefers-color-scheme:dark){
.akzent-blau{--accent:#0A84FF;--afill:#1F6FEB}.akzent-indigo{--accent:#7D7AFF;--afill:#5E5CE6}
.akzent-petrol{--accent:#40C8E0;--afill:#0E7C86}.akzent-gruen{--accent:#30D158;--afill:#1F7F38}
.akzent-orange{--accent:#FF9F0A;--afill:#B35500}.akzent-rot{--accent:#FF453A;--afill:#D70015}
.akzent-rosa{--accent:#FF375F;--afill:#D30F45}.akzent-graphit{--accent:#AEAEB2;--afill:#48484A}}

*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--label);
font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,"Helvetica Neue",sans-serif;
-webkit-font-smoothing:antialiased;-webkit-tap-highlight-color:transparent}
body.weiss{background:var(--plain)}
a{color:inherit;text-decoration:none}
button,input{font:inherit;color:inherit}
button{background:none;border:0;padding:0;margin:0;cursor:pointer}
.seite{max-width:640px;margin:0 auto;
padding:calc(env(safe-area-inset-top) + 8px) 16px calc(env(safe-area-inset-bottom) + 112px)}
.seite.ohne-tabs{padding-bottom:calc(env(safe-area-inset-bottom) + 32px)}

/* Kopf */
.leiste{height:44px;display:flex;align-items:center;justify-content:space-between;gap:8px}
.leiste .rechts{display:flex;gap:8px;margin-left:auto}
.rund,.kapsel{height:44px;border-radius:22px;background:var(--glass);
-webkit-backdrop-filter:blur(20px) saturate(180%);backdrop-filter:blur(20px) saturate(180%);
box-shadow:var(--shadow),inset 0 0 0 .5px var(--line);display:flex;align-items:center;justify-content:center;color:var(--label)}
.rund{width:44px}
.kapsel{padding:0 4px}
.kapsel>*{width:44px;height:44px;display:flex;align-items:center;justify-content:center}
.rund:active,.kapsel>*:active{opacity:.6}
h1.gross{font-size:34px;line-height:41px;font-weight:700;letter-spacing:.2px;margin:4px 0 0}
h1.mittel{font-size:28px;line-height:34px;font-weight:700;margin:2px 0 0}
.status{margin:2px 0 0;font-size:15px;line-height:20px;color:var(--label2)}
.vorspann{margin:8px 0 0;font-size:15px;line-height:20px;color:var(--label2)}
.kurz{margin:6px 0 0;font-size:17px;line-height:22px;color:var(--label2)}

/* Gruppierte Listen */
.gruppe{background:var(--cell);border-radius:24px;overflow:hidden;margin-top:16px}
.gruppe-titel{margin:26px 16px 8px;font-size:13px;line-height:18px;font-weight:400;color:var(--label2)}
.gruppe-titel+.gruppe{margin-top:0}
.fuss{margin:8px 16px 0;font-size:13px;line-height:18px;color:var(--label2)}
.fuss.fehler{color:var(--red)}
.zeile{display:flex;align-items:center;gap:12px;padding-left:16px;min-height:48px;position:relative}
a.zeile:active,button.zeile:active{background:var(--sel)}
@media (hover:hover){a.zeile:hover{background:var(--sel)}}
.zeile-inhalt{flex:1;min-width:0;align-self:stretch;display:flex;align-items:center;gap:10px;
padding:11px 16px 11px 0;border-bottom:.5px solid var(--sep)}
.zeile:last-child>.zeile-inhalt{border-bottom:0}
.texte{flex:1;min-width:0;display:flex;flex-direction:column}
.titel{font-size:17px;line-height:22px}
.titel.fett{font-weight:600}
.unter{font-size:15px;line-height:20px;color:var(--label2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.unter.mehrzeilig{white-space:pre-line;overflow:visible}
.wert{font-size:17px;color:var(--label2);text-align:right;font-variant-numeric:tabular-nums}
.zeit{align-self:flex-start;padding-top:2px;font-size:15px;color:var(--label2);white-space:nowrap}
.symbol{width:30px;height:30px;flex:none;display:flex;align-items:center;justify-content:center;color:var(--accent)}
.chev{flex:none;color:var(--chev);display:flex}
.badge{min-width:22px;height:22px;padding:0 7px;border-radius:11px;background:var(--afill);color:#fff;
font-size:14px;font-weight:600;display:flex;align-items:center;justify-content:center;flex:none}
.warn{color:var(--red);display:flex;flex:none}.warn.leicht{color:var(--orange)}
.punkt-spalte{width:12px;flex:none;display:flex;justify-content:center;margin-right:-4px}
.punkt{width:9px;height:9px;border-radius:5px;background:var(--accent)}
.lampe{display:inline-flex;align-items:center;gap:6px;font-weight:500}
.lampe::before{content:"";width:8px;height:8px;border-radius:4px;background:currentColor}
.gut{color:var(--green)}.schlecht{color:var(--red)}.mittelmaessig{color:var(--orange)}.grau{color:var(--label2)}
.link{display:inline-flex;align-items:center;gap:4px;margin-top:6px;font-size:13px;color:var(--accent)}

/* Kennzahlen */
.kacheln{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.kachel{background:var(--cell);border-radius:20px;padding:12px 16px;display:flex;flex-direction:column;gap:2px;min-width:0}
.kachel small{font-size:13px;line-height:18px;color:var(--label2)}
.kachel strong{font-size:24px;line-height:30px;font-weight:600;font-variant-numeric:tabular-nums;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.karte{background:var(--cell);border-radius:24px;padding:16px;margin-top:16px}
.riesig{margin:2px 0 0;font-size:40px;line-height:46px;font-weight:700;font-variant-numeric:tabular-nums}
.fortschritt{margin-top:12px;height:8px;border-radius:4px;background:var(--track);overflow:hidden}
.fortschritt>div{height:8px;border-radius:4px;background:var(--accent)}

/* Diagramm */
.diagramm{position:relative;height:150px;margin-top:14px}
.diagramm .linie{position:absolute;left:0;right:44px;border-top:1px dashed var(--sep)}
.diagramm .grund{position:absolute;left:0;right:0;bottom:0;border-top:1px solid var(--sep)}
.diagramm .marke{position:absolute;right:0;font-size:11px;line-height:14px;color:var(--label2);transform:translateY(50%)}
.diagramm .saeulen{position:absolute;left:0;right:52px;top:0;bottom:0;display:flex;align-items:flex-end;gap:5px}
.diagramm .saeule{flex:1;border-radius:4px 4px 0 0;background:var(--accent);min-height:0}
.achse{margin:6px 52px 0 0;display:flex;gap:5px;font-size:11px;line-height:14px;color:var(--label2)}
.achse span{flex:1;min-width:0;display:flex;justify-content:center;white-space:nowrap}

/* Leere Zustände, Hinweise */
.leer{padding:32px 24px;text-align:center;display:flex;flex-direction:column;align-items:center}
.leer .gross-icon{color:var(--label2)}
.leer strong{margin-top:12px;font-size:20px;line-height:25px;font-weight:600}
.leer p{margin:6px 0 0;font-size:15px;line-height:20px;color:var(--label2)}
.hinweis{margin-top:12px;padding:10px 14px;border-radius:16px;background:var(--cell);font-size:15px;line-height:20px;
display:flex;gap:10px;align-items:center}
.hinweis.fehler{color:var(--red)}

/* Knöpfe und Formulare */
.knopf{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;height:52px;border-radius:26px;
background:var(--afill);color:#fff;font-size:17px;font-weight:600}
.knopf.leicht{height:40px;width:auto;padding:0 18px;border-radius:20px;background:var(--sel);color:var(--accent);font-size:15px}
.knopf:active{opacity:.7}
.textlink{color:var(--accent);font-size:17px}
.zeile .eingabe{flex:1;min-width:0;border:0;outline:0;background:transparent;font-size:17px;padding:0}
.zeile .datum{align-self:flex-start;border:0;outline:0;background:transparent;padding:0;margin-top:2px;
min-height:20px;font-size:15px;color:var(--label2);max-width:160px}
.zeile .eingabe::placeholder{color:var(--label2)}
.beschriftung{width:110px;flex:none;font-size:17px}
form.leise{display:contents}
.warten{opacity:.5;pointer-events:none}

/* Todos */
.kreis{width:44px;height:44px;margin:0 -11px;flex:none;display:flex;align-items:center;justify-content:center;align-self:flex-start}
.kreis span{width:22px;height:22px;border-radius:11px;border:1.5px solid var(--label2);display:flex;align-items:center;justify-content:center}
.kreis.an span{border-color:var(--accent)}
.kreis.an span::after{content:"";width:14px;height:14px;border-radius:7px;background:var(--accent)}
.zeile.todo{align-items:flex-start}
.zeile.todo .texte .titel.erledigt{color:var(--label2)}
.unter.ueberfaellig{color:var(--red)}
.zeile.einkauf{align-items:center}
.zeile.einkauf .kreis{align-self:center}
.zeile.einkauf .titel.gekauft{color:var(--label2);text-decoration:line-through}
.klein-knopf{width:36px;height:36px;display:flex;align-items:center;justify-content:center;color:var(--label2);flex:none;margin:-6px 0}

/* Farbpunkte */
.punkte{display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap}
.farbpunkt{width:32px;height:32px;border-radius:16px;display:flex;align-items:center;justify-content:center;color:#fff}
.farbpunkt.gewaehlt{box-shadow:0 0 0 2px var(--cell),0 0 0 4px var(--ring)}

/* Tab-Leiste */
.tabs{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(env(safe-area-inset-bottom) + 12px);
width:min(calc(100% - 28px),480px);height:62px;padding:4px;border-radius:31px;display:flex;
background:var(--glass);-webkit-backdrop-filter:blur(24px) saturate(180%);backdrop-filter:blur(24px) saturate(180%);
box-shadow:var(--shadow),inset 0 0 0 .5px var(--line);z-index:10}
.tabs a{flex:1;border-radius:27px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;color:var(--label)}
.tabs a span{font-size:10px;line-height:12px;font-weight:500}
.tabs a.aktiv{background:var(--sel);color:var(--accent)}
.tabs a.aktiv span{font-weight:600}

/* Anmelden */
.mitte{display:flex;flex-direction:column;align-items:center;text-align:center;padding-top:64px}
.app-icon{width:80px;height:80px;border-radius:18px;background:var(--cell);box-shadow:var(--shadow),inset 0 0 0 .5px var(--line);
display:flex;align-items:center;justify-content:center;color:var(--accent)}
.unten{margin-top:24px}
.verborgen{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
"""

# Kleines Skript für alle Seiten:
# - Formulare mit data-warten werden beim Absenden ausgegraut (Doppelklick-Schutz)
# - kommt die Seite nach mehr als einer Minute wieder in den Vordergrund, wird sie neu geladen
#   (als Home-Bildschirm-App gibt es am iPhone kein Ziehen-zum-Aktualisieren)
SKRIPT = """
document.querySelectorAll('form[data-warten]').forEach(function(f){
  f.addEventListener('submit',function(){f.classList.add('warten');});});
(function(){var weg=0;document.addEventListener('visibilitychange',function(){
  if(document.hidden){weg=Date.now();}else if(weg&&Date.now()-weg>60000){location.reload();}});})();
"""


def tab_leiste(aktiv):
    teile = ['<nav class="tabs" aria-label="Bereiche">']
    for tab in TABS:
        if tab["name"] == aktiv:
            klasse = ' class="aktiv" aria-current="page"'
        else:
            klasse = ""
        teile.append('<a href="' + tab["ziel"] + '"' + klasse + ">" + svg(tab["icon"])
                     + "<span>" + tab["anzeige"] + "</span></a>")
    teile.append("</nav>")
    return "".join(teile)


def seite(inhalt, titel="Steward", akzent=STANDARD_AKZENT, tab=None, weiss=False, skript=""):
    """
    Baut die ganze HTML-Seite
    tab: welcher Tab unten markiert ist, None = keine Tab-Leiste (z.B. beim Anmelden)
    weiss: weißer statt grauer Hintergrund (Listen ohne Gruppen, wie bei Erinnerungen)
    """
    akzent = akzent_pruefen(akzent)

    if tab is None:
        seiten_klasse = "seite ohne-tabs"
    else:
        seiten_klasse = "seite"

    if weiss:
        body_klasse = ' class="weiss"'
    else:
        body_klasse = ""

    kopf = ('<!DOCTYPE html><html lang="de" class="akzent-' + akzent + '"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            '<meta name="apple-mobile-web-app-capable" content="yes">'
            '<meta name="mobile-web-app-capable" content="yes">'
            '<meta name="apple-mobile-web-app-title" content="Steward">'
            '<meta name="apple-mobile-web-app-status-bar-style" content="default">'
            '<meta name="theme-color" content="#F2F2F7" media="(prefers-color-scheme: light)">'
            '<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">'
            '<meta name="referrer" content="no-referrer">'
            '<link rel="manifest" href="/manifest.webmanifest">'
            '<link rel="apple-touch-icon" href="/icon-180.png">'
            '<link rel="icon" type="image/png" href="/icon-180.png">'
            "<title>" + html.escape(titel) + "</title><style>" + CSS + "</style></head>")

    teile = [kopf, "<body" + body_klasse + '><main class="' + seiten_klasse + '">', inhalt, "</main>"]
    if tab is not None:
        teile.append(tab_leiste(tab))
    teile.append("<script>" + SKRIPT + skript + "</script></body></html>")

    return HTMLResponse("".join(teile))
