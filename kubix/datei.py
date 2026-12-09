"""Eigene Aufgaben als Datei (``*.kubix.json``), z. B. erstellt mit dem Aufgaben-Builder in Koalino.

Eine Aufgabendatei beschreibt Welt, Startfeld, Ziel und Arbeitsblatt-Texte – ohne
Python-Code (außer der Musterlösung, die nur beim Testen ausgeführt wird)::

    {
      "format": "kubix-aufgabe", "version": 1,
      "titel": "Das Floß", "konzept": "Schleife mit Schieben",
      "text": "Auftrag in Markdown …",
      "loesung": "figur.gehe()\\n…",
      "tipps": ["…"], "verlangt": ["schleife"],
      "welt": {"breite": 8, "tiefe": 3, "max_hoehe": 6,
               "spalten": [[["gras"], ["gras"], ["gras"]], …]},   # spalten[x][y], unten = Boden
      "figur": {"x": 0, "y": 1, "richtung": "osten"},
      "ziele": [{"art": "steht_auf", "x": 6, "y": 1}]
    }

Ziel-Arten (alle müssen erfüllt sein, geprüft in der angegebenen Reihenfolge):

- ``steht_auf`` (x, y) – Kubi steht am Ende auf diesem Feld
- ``material`` (x, y, material) – der oberste Block dieses Feldes ist aus diesem Material
- ``bloecke`` (x, y, anzahl) – auf dem Feld liegen so viele Blöcke (ohne Boden)
- ``sagt`` (text) – das Letzte, was Kubi gesagt hat
- ``blickrichtung`` (richtung) – Kubi schaut am Ende in diese Richtung

Jedes Ziel darf eine eigene ``meldung`` haben, die statt des Standard-Hinweises erscheint.
"""
import json
import os
import re

from .fehler import KubixFehler
from .figur import RICHTUNGEN, Figur
from .render import MATERIALIEN
from .welt import Welt

FORMAT = "kubix-aufgabe"
VERSION = 1
ENDUNG = ".kubix.json"
ZIELARTEN = {
    "steht_auf": ("x", "y"),
    "material": ("x", "y", "material"),
    "bloecke": ("x", "y", "anzahl"),
    "sagt": ("text",),
    "blickrichtung": ("richtung",),
}
BAUSTEINE = ("schleife", "bedingung", "funktion")


def schluessel_aus(titel):
    """Dateitauglicher Kurzname aus dem Titel: „Über den Fluss“ → „ueber_den_fluss“."""
    t = (titel or "").lower()
    for alt, neu in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(alt, neu)
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40].strip("_")
    return t or "eigene_aufgabe"


# ---------------------------------------------------------------------------
# Prüfen der Datei

def _ganz(wert):
    return isinstance(wert, int) and not isinstance(wert, bool)


def pruefe_daten(d):
    """Wirft KubixFehler mit verständlicher Meldung, wenn die Daten nicht stimmen."""
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        raise KubixFehler("Das ist keine kubix-Aufgabendatei.")
    if d.get("version") != VERSION:
        raise KubixFehler(f"Diese Aufgabendatei hat Version {d.get('version')!r}; "
                          f"dieses kubix kennt Version {VERSION}. Bitte kubix aktualisieren.")
    if not isinstance(d.get("titel"), str) or not d["titel"].strip():
        raise KubixFehler("Die Aufgabe braucht einen Titel.")
    for feld in ("konzept", "text", "loesung", "schluessel"):
        if feld in d and not isinstance(d[feld], str):
            raise KubixFehler(f"„{feld}“ muss ein Text sein.")
    if "schluessel" in d and not re.fullmatch(r"[a-z0-9_]+", d["schluessel"]):
        raise KubixFehler("„schluessel“ darf nur Kleinbuchstaben, Ziffern und _ enthalten.")
    if not all(isinstance(t, str) for t in d.get("tipps", [])):
        raise KubixFehler("Die Tipps müssen Texte sein.")
    for b in d.get("verlangt", []):
        if b not in BAUSTEINE:
            raise KubixFehler(f"„{b}“ kann nicht verlangt werden. Möglich: {', '.join(BAUSTEINE)}.")

    w = d.get("welt")
    if not isinstance(w, dict):
        raise KubixFehler("Die Welt fehlt.")
    breite, tiefe, max_hoehe = w.get("breite"), w.get("tiefe"), w.get("max_hoehe", 6)
    for name, wert in (("breite", breite), ("tiefe", tiefe), ("max_hoehe", max_hoehe)):
        if not _ganz(wert) or not 1 <= wert <= 40:
            raise KubixFehler(f"Welt: „{name}“ muss eine ganze Zahl zwischen 1 und 40 sein.")
    spalten = w.get("spalten")
    if (not isinstance(spalten, list) or len(spalten) != breite
            or not all(isinstance(s, list) and len(s) == tiefe for s in spalten)):
        raise KubixFehler(f"Welt: „spalten“ muss {breite} × {tiefe} Felder haben.")
    for x in range(breite):
        for y in range(tiefe):
            stapel = spalten[x][y]
            if not isinstance(stapel, list) or not stapel:
                raise KubixFehler(f"Feld ({x}|{y}) hat keinen Boden.")
            if len(stapel) > max_hoehe:
                raise KubixFehler(f"Feld ({x}|{y}) ist höher als max_hoehe ({max_hoehe}).")
            for m in stapel:
                if m not in MATERIALIEN:
                    raise KubixFehler(f"Feld ({x}|{y}): Das Material „{m}“ gibt es nicht.")

    f = d.get("figur")
    if not isinstance(f, dict):
        raise KubixFehler("Kubis Startfeld fehlt.")
    if not (_ganz(f.get("x")) and _ganz(f.get("y")) and 0 <= f["x"] < breite and 0 <= f["y"] < tiefe):
        raise KubixFehler("Kubis Startfeld liegt nicht in der Welt.")
    if f.get("richtung", "osten") not in RICHTUNGEN:
        raise KubixFehler(f"Kubis Blickrichtung muss eine von {', '.join(RICHTUNGEN)} sein.")

    ziele = d.get("ziele")
    if not isinstance(ziele, list) or not ziele:
        raise KubixFehler("Die Aufgabe braucht mindestens ein Ziel.")
    for i, z in enumerate(ziele, 1):
        art = z.get("art") if isinstance(z, dict) else None
        if art not in ZIELARTEN:
            raise KubixFehler(f"Ziel {i}: Die Art „{art}“ gibt es nicht. "
                              f"Möglich: {', '.join(ZIELARTEN)}.")
        for feld in ZIELARTEN[art]:
            if feld not in z:
                raise KubixFehler(f"Ziel {i} ({art}): „{feld}“ fehlt.")
        if "x" in ZIELARTEN[art]:
            if not (_ganz(z["x"]) and _ganz(z["y"]) and 0 <= z["x"] < breite and 0 <= z["y"] < tiefe):
                raise KubixFehler(f"Ziel {i} ({art}): Das Feld liegt nicht in der Welt.")
        if art == "material" and z["material"] not in MATERIALIEN:
            raise KubixFehler(f"Ziel {i}: Das Material „{z['material']}“ gibt es nicht.")
        if art == "bloecke" and not (_ganz(z["anzahl"]) and 0 <= z["anzahl"] < max_hoehe):
            raise KubixFehler(f"Ziel {i}: Die Anzahl der Blöcke muss zwischen 0 und {max_hoehe - 1} liegen.")
        if art == "sagt" and not isinstance(z["text"], str):
            raise KubixFehler(f"Ziel {i}: Der Text muss ein Text sein.")
        if art == "blickrichtung" and z["richtung"] not in RICHTUNGEN:
            raise KubixFehler(f"Ziel {i}: Die Richtung „{z['richtung']}“ gibt es nicht.")
        if "meldung" in z and not isinstance(z["meldung"], str):
            raise KubixFehler(f"Ziel {i}: Die Meldung muss ein Text sein.")


# ---------------------------------------------------------------------------
# Welt und Ziel aus den Daten

def baue(d):
    """Baut Welt und Figur aus den (geprüften) Daten."""
    w = d["welt"]
    welt = Welt(w["breite"], w["tiefe"], w.get("max_hoehe", 6), titel=f"kubix – {d['titel']}")
    welt._spalten = [[list(stapel) for stapel in spalte] for spalte in w["spalten"]]
    welt._frame()
    f = d["figur"]
    return Figur(welt, f["x"], f["y"], f.get("richtung", "osten"))


def _hinweis(z, figur):
    """None, wenn das Ziel erfüllt ist, sonst der Standard-Hinweis."""
    w, art = figur.welt, z["art"]
    if art == "steht_auf":
        x, y = z["x"], z["y"]
        if (figur.x, figur.y) == (x, y):
            return None
        feld = "das goldene Feld" if w.material(x, y) == "gold" else "das Feld"
        return f"Kubi steht auf Feld ({figur.x}|{figur.y}). Das Ziel ist {feld} ({x}|{y})."
    if art == "material":
        x, y, m = z["x"], z["y"], z["material"]
        ist = w.material(x, y)
        if ist == m:
            return None
        return f"Auf Feld ({x}|{y}) soll oben ein Block aus „{m}“ liegen – dort ist „{ist}“."
    if art == "bloecke":
        x, y, n = z["x"], z["y"], z["anzahl"]
        ist = w.hoehe(x, y) - 1
        if ist == n:
            return None
        if n == 0:
            return f"Auf Feld ({x}|{y}) soll nichts stehen – dort sind {ist} Blöcke."
        return f"Auf Feld ({x}|{y}) sollen {n} Blöcke stehen – dort sind {ist}."
    if art == "sagt":
        if figur._gesagt and figur._gesagt[-1].strip() == z["text"].strip():
            return None
        if not figur._gesagt:
            return "Kubi soll am Ende etwas sagen (mit sage)."
        return f"Kubi hat zuletzt „{figur._gesagt[-1]}“ gesagt. Das stimmt noch nicht."
    if art == "blickrichtung":
        if figur.blickrichtung == z["richtung"]:
            return None
        return f"Kubi soll am Ende nach {z['richtung']} schauen, schaut aber nach {figur.blickrichtung}."
    raise KubixFehler(f"Unbekannte Ziel-Art „{art}“.")


def ziel_aus(ziele):
    def ziel(figur):
        for z in ziele:
            h = _hinweis(z, figur)
            if h is not None:
                return z.get("meldung") or h
        return None
    return ziel


# ---------------------------------------------------------------------------
# Laden

def lies(pfad):
    name = os.path.basename(pfad)
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise KubixFehler(f"Die Aufgabendatei „{name}“ gibt es nicht. "
                          "Sie muss im selben Ordner liegen wie dein Programm.") from None
    except (ValueError, UnicodeDecodeError) as e:
        raise KubixFehler(f"Die Aufgabendatei „{name}“ ist beschädigt ({e}).") from None


def aus_daten(d, dateiname):
    """Aufgabe aus geprüften Daten; ``dateiname`` steht später in der Vorlage."""
    from .aufgaben import Aufgabe
    try:
        pruefe_daten(d)
    except KubixFehler as e:
        raise KubixFehler(f"Die Aufgabendatei „{dateiname}“ ist fehlerhaft: {e}") from None
    return Aufgabe(
        0, d.get("schluessel") or schluessel_aus(d["titel"]), d["titel"].strip(),
        d.get("konzept", ""), d.get("text", ""), d.get("loesung", ""),
        lambda: baue(d), ziel_aus(d["ziele"]),
        verlangt=tuple(d.get("verlangt", ())), tipps=tuple(d.get("tipps", ())),
        datei=dateiname,
    )


def lade(pfad):
    return aus_daten(lies(pfad), os.path.basename(pfad))
