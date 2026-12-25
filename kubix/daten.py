"""Gemeinsame Daten ohne pygame: Materialien und Maße der Darstellung.

Liegt getrennt von ``render.py``, damit Welt, Figur und Aufgaben auch dort laufen,
wo es kein pygame gibt (z. B. im Browser mit Pyodide).
"""

TW, TH, BH, PX = 64, 32, 32, 4   # Kachelbreite/-höhe, Blockhöhe, „Pixel“-Größe der Textur
RAND = 10                         # Dicke des Grasrands an den Seiten
RAND_ABSTAND = 40                 # Außenrand des Fensters

# Material: (Oberseite, Seite, Rand oben an der Seite oder None)
MATERIALIEN = {
    "gras":   ((106, 176, 76), (139, 99, 66), (106, 176, 76)),
    "erde":   ((139, 99, 66), (139, 99, 66), None),
    "stein":  ((128, 132, 140), (128, 132, 140), None),
    "sand":   ((224, 208, 152), (224, 208, 152), None),
    "holz":   ((176, 132, 78), (160, 118, 68), None),
    "ziegel": ((184, 86, 68), (184, 86, 68), None),
    "schnee": ((242, 246, 252), (230, 236, 246), None),
    "gold":   ((244, 204, 64), (244, 204, 64), None),
    "wasser": ((74, 134, 214), (74, 134, 214), None),
}


def fenstergroesse(breite, tiefe, max_hoehe):
    """(Breite, Höhe, Ursprung-x, Ursprung-y) des Zeichenbereichs."""
    ox = RAND_ABSTAND + tiefe * TW // 2
    oy = RAND_ABSTAND + max_hoehe * BH + 40
    w = (breite + tiefe) * TW // 2 + 2 * RAND_ABSTAND
    h = oy + (breite + tiefe) * TH // 2 + RAND_ABSTAND
    return w, h, ox, oy
