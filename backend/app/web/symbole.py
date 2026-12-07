"""
Icons für die Weboberfläche

Die echten SF Symbols darf man nur in Apple-Apps verwenden, darum hier einfache
Nachbauten als SVG mit Strichen in currentColor - sie nehmen also die Textfarbe an

Ein Modul nennt in "symbol" einen SF-Symbol-Namen (für die iPhone-App).
SYMBOL_ZU_ICON übersetzt diesen Namen in eines der Icons hier
"""

# Innenleben der SVGs (24x24), Linien werden in svg() gezeichnet
PFADE = {
    "raster": '<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/>'
              '<rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>',
    "liste": '<path d="M3.5 6.5l1.5 1.5 3-3M3.5 13.5l1.5 1.5 3-3M11.5 6.5h9M11.5 13.5h9M11.5 20h9M4 20h3"/>',
    "balken": '<rect x="3.5" y="12.5" width="4" height="8" rx="1.2"/><rect x="10" y="4" width="4" height="16.5" rx="1.2"/>'
              '<rect x="16.5" y="8.5" width="4" height="12" rx="1.2"/>',
    "zahnrad": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="6.6"/>'
               '<path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.8 1.8M16.7 16.7l1.8 1.8'
               'M5.5 18.5l1.8-1.8M16.7 7.3l1.8-1.8"/>',
    "zurueck": '<path d="M15 5l-7 7 7 7"/>',
    "weiter": '<path d="M9 5.5l6.5 6.5L9 18.5"/>',
    "lautsprecher": '<path d="M4 9.5h3.5L12 6v12l-4.5-3.5H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    "neu_laden": '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4h-4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "korb": '<path d="M3.5 9.5h17l-1.7 9.1a2 2 0 0 1-2 1.6H7.2a2 2 0 0 1-2-1.6z"/>'
            '<path d="M8.5 9.5L11 4M15.5 9.5L13 4M9.5 13.5v3M14.5 13.5v3"/>',
    "muell": '<path d="M4.5 6.5h15M9.5 6.5V4.5h5v2M6.5 6.5l1 13h9l1-13"/>',
    "extern": '<path d="M7 17L17 7M8.5 7H17v8.5"/>',
    "haken": '<path d="M5 12.5l4.5 4.5L19 7"/>',
    "kurve": '<path d="M3.5 17l5.5-5.5 4 4 7.5-8"/><path d="M15 7.5h5.5V13"/>',
    "puls": '<path d="M2.5 12h4l2.2-5.5 4.3 11 2.4-6 1.3.5h4.8"/>',
    "zeitung": '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M7.5 9h9M7.5 12.5h9M7.5 16h5.5"/>',
    "gluehbirne": '<path d="M9 18h6M10 21h4"/>'
                  '<path d="M12 3a6 6 0 0 0-3.6 10.8c.7.5 1.1 1.3 1.1 2.1V16h5v-.1c0-.8.4-1.6 1.1-2.1A6 6 0 0 0 12 3z"/>',
    "dokument": '<path d="M14 3.5H7a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8.5z"/><path d="M14 3.5v5h5M8.5 13h7M8.5 16.5h4.5"/>',
    "fliege": '<path d="M10.5 10.3L5 7.3c-.8-.4-1.5.1-1.5.9v7.6c0 .8.7 1.3 1.5.9l5.5-3"/>'
              '<path d="M13.5 10.3L19 7.3c.8-.4 1.5.1 1.5.9v7.6c0 .8-.7 1.3-1.5.9l-5.5-3"/>'
              '<rect x="10.5" y="9.5" width="3" height="5" rx="1.2"/>',
}

# gefüllte Icons, nicht als Linie
GEFUELLT = {
    "abspielen": '<path d="M7 4.5v15l12.5-7.5z"/>',
    "warnung": '<path d="M10.3 3.9L2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>'
               '<path d="M12 9v5" stroke="#fff" stroke-width="2" stroke-linecap="round"/>'
               '<circle cx="12" cy="17.3" r="1.1" fill="#fff"/>',
}

SYMBOL_ZU_ICON = {
    "waveform.path.ecg": "puls",
    "chart.line.uptrend.xyaxis": "kurve",
    "chart.xyaxis.line": "kurve",
    "newspaper": "zeitung",
    "lightbulb": "gluehbirne",
    "square.grid.2x2": "raster",
}


def svg(name, groesse=24, staerke=1.8, beschriftung=""):
    """
    Eingabe: Name aus PFADE oder GEFUELLT, Größe in Pixel
    beschriftung: leer = nur Deko (für Screenreader versteckt), sonst wird sie vorgelesen
    """
    if beschriftung == "":
        zugang = 'aria-hidden="true"'
    else:
        zugang = 'role="img" aria-label="' + beschriftung + '"'

    kopf = ('<svg width="' + str(groesse) + '" height="' + str(groesse) + '" viewBox="0 0 24 24" ' + zugang)

    if name in GEFUELLT:
        return kopf + ' fill="currentColor">' + GEFUELLT[name] + "</svg>"

    inneres = PFADE.get(name, PFADE["raster"])
    return (kopf + ' fill="none" stroke="currentColor" stroke-width="' + str(staerke)
            + '" stroke-linecap="round" stroke-linejoin="round">' + inneres + "</svg>")


def modul_icon(sf_symbol_name):
    return svg(SYMBOL_ZU_ICON.get(sf_symbol_name, "raster"))
