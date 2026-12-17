"""kubix ohne Fenster mit Beobachter (z. B. für die Darstellung im Browser)."""
import subprocess
import sys

import pytest

import kubix
from kubix import aufgaben as A


@pytest.fixture
def bilder():
    liste = []
    kubix.beobachte(lambda welt, bild: liste.append(bild))
    yield liste
    kubix.beobachte(None)


def test_erstes_bild_enthaelt_die_ganze_welt(bilder):
    figur = A.aufgabe(1)
    assert bilder, "Beim Aufbau der Aufgabe muss ein Bild gemeldet werden"
    welt = bilder[0]["welt"]
    assert (welt["breite"], welt["tiefe"]) == (8, 4)
    assert welt["spalten"][4][0] == ["gold"]
    assert bilder[-1]["figuren"] == [{"name": "Kubi", "x": 0.0, "y": 0.0, "z": 1.0, "richtung": 1, "sagt": None}]
    assert figur.welt._offen is False


def test_gehen_drehen_bauen_sagen(bilder):
    figur = A.aufgabe(4)
    n = len(bilder)
    figur.gehe(2)
    schritte = bilder[n:]
    assert [b["dauer"] for b in schritte] == [0.35, 0.35]
    assert [b["figuren"][0]["x"] for b in schritte] == [1.0, 2.0]
    assert all("welt" not in b and "spalten" not in b for b in schritte)

    figur.drehe_rechts()
    assert bilder[-1]["figuren"][0]["richtung"] == 2 and bilder[-1]["dauer"] == 0.25

    figur.drehe_links()
    figur.baue("holz")
    bau = [b for b in bilder if "spalten" in b]
    assert bau[-1]["spalten"] == {"3,2": ["wasser", "holz"]} and bau[-1]["dauer"] == 0

    figur.sage("Hallo", 1)
    assert [b["figuren"][0]["sagt"] for b in bilder[-3:]] == ["Hallo", "Hallo", None]
    assert [b["dauer"] for b in bilder[-3:]] == [0, 1, 0]


def test_neue_welt_wird_wieder_komplett_gemeldet(bilder):
    A.aufgabe(1)
    A.aufgabe(2)
    mit_welt = [b for b in bilder if "welt" in b]
    assert len(mit_welt) == 2 and mit_welt[1]["welt"]["tiefe"] == 6


def test_beobachter_kann_abbrechen():
    class Stopp(Exception):
        pass

    def zaehle(welt, bild, n=[0]):
        n[0] += 1
        if n[0] > 20:
            raise Stopp

    kubix.beobachte(zaehle)
    try:
        figur = A.aufgabe(1)
        with pytest.raises(Stopp):
            while True:
                figur.drehe_links()
    finally:
        kubix.beobachte(None)


def test_musterloesungen_mit_beobachter(bilder):
    for a in A.AUFGABEN:
        figur = A.aufgabe(a.nr)
        exec(a.loesung, {"figur": figur})
        assert A.bewerte(a, figur, a.loesung) is None, a.titel


def test_ohne_pygame_lauffaehig():
    """Mit Beobachter darf pygame nie geladen werden (im Browser gibt es kein pygame)."""
    code = (
        "import sys, kubix\n"
        "sys.modules['pygame'] = None\n"            # Import von pygame schlägt jetzt fehl
        "kubix.beobachte(lambda w, b: None)\n"
        "from kubix import aufgaben as A\n"
        "for a in A.AUFGABEN:\n"
        "    f = A.aufgabe(a.nr); exec(a.loesung, {'figur': f}); assert A.bewerte(a, f, a.loesung) is None\n"
        "print('ok')\n"
    )
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       env={"PATH": "", "KUBIX_FENSTER": "1"})
    assert r.stdout.strip().endswith("ok"), r.stdout + r.stderr
