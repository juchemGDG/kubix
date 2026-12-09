"""Eigene Aufgaben als Datei (*.kubix.json)."""
import copy
import json
import subprocess
import sys

import pytest

from kubix import aufgaben as A
from kubix import datei as D
from kubix.fehler import KubixFehler


def _floss():
    """Fluss bei x=4, Holzblock auf (2|1), goldenes Zielfeld (6|1)."""
    spalten = [[["gras"] for _ in range(3)] for _ in range(8)]
    for y in range(3):
        spalten[4][y] = ["wasser"]
    spalten[2][1] = ["gras", "holz"]
    spalten[6][1] = ["gold"]
    return {
        "format": "kubix-aufgabe", "version": 1,
        "titel": "Über den Fluss", "konzept": "Schieben",
        "text": "Schiebe das Holz ins Wasser.",
        "loesung": "figur.gehe()\nfor i in range(2):\n    figur.schiebe()\n    figur.gehe()\nfigur.gehe(3)\n",
        "tipps": ["Holz schwimmt."], "verlangt": ["schleife"],
        "welt": {"breite": 8, "tiefe": 3, "max_hoehe": 6, "spalten": spalten},
        "figur": {"x": 0, "y": 1, "richtung": "osten"},
        "ziele": [{"art": "steht_auf", "x": 6, "y": 1}],
    }


def _schreibe(tmp_path, daten, name="floss.kubix.json"):
    p = tmp_path / name
    p.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return p


def test_schluessel_aus_titel():
    assert D.schluessel_aus("Über den Fluß!") == "ueber_den_fluss"
    assert D.schluessel_aus("   ") == "eigene_aufgabe"


def test_laden_und_loesen(tmp_path):
    a = D.lade(str(_schreibe(tmp_path, _floss())))
    assert a.datei == "floss.kubix.json" and a.dateiname == "Aufgabe_ueber_den_fluss"
    assert 'aufgabe("floss.kubix.json")' in a.vorlage()
    figur = a.aufbau()
    assert figur.welt.material(4, 0) == "wasser" and figur.welt.hoehe(2, 1) == 2
    assert A.bewerte(a, figur, a.vorlage()) is not None
    exec(a.loesung, {"figur": figur})
    assert A.bewerte(a, figur, a.loesung) is None


def test_aufbau_ist_jedes_mal_frisch(tmp_path):
    a = D.lade(str(_schreibe(tmp_path, _floss())))
    f1 = a.aufbau()
    f1.welt._spalten[0][0].append("stein")
    assert a.aufbau().welt.hoehe(0, 0) == 1


@pytest.mark.parametrize("ziel, gut, schlecht", [
    ({"art": "material", "x": 1, "y": 1, "material": "ziegel"},
     "figur.baue('ziegel')", "figur.baue('stein')"),
    ({"art": "bloecke", "x": 1, "y": 1, "anzahl": 2},
     "figur.baue()\nfigur.baue()", "figur.baue()"),
    ({"art": "sagt", "text": "7"}, "figur.sage(7, 0)", "figur.sage(8, 0)"),
    ({"art": "blickrichtung", "richtung": "sueden"}, "figur.drehe_rechts()", "figur.drehe_links()"),
])
def test_ziel_arten(tmp_path, ziel, gut, schlecht):
    d = _floss()
    d["ziele"] = [ziel]
    a = D.lade(str(_schreibe(tmp_path, d)))
    for code, erwartet in ((gut, None), (schlecht, str)):
        figur = a.aufbau()
        exec(code, {"figur": figur})
        h = a.ziel(figur)
        assert (h is None) if erwartet is None else isinstance(h, str), (code, h)


def test_eigene_meldung_und_reihenfolge(tmp_path):
    d = _floss()
    d["ziele"] = [{"art": "sagt", "text": "fertig", "meldung": "Sag Bescheid!"},
                  {"art": "steht_auf", "x": 6, "y": 1}]
    a = D.lade(str(_schreibe(tmp_path, d)))
    assert a.ziel(a.aufbau()) == "Sag Bescheid!"


def test_goldenes_feld_im_hinweis(tmp_path):
    a = D.lade(str(_schreibe(tmp_path, _floss())))
    assert "goldene Feld (6|1)" in a.ziel(a.aufbau())


@pytest.mark.parametrize("aendern, text", [
    (lambda d: d.update(format="x"), "keine kubix-Aufgabendatei"),
    (lambda d: d.update(version=99), "Version"),
    (lambda d: d.update(titel=""), "Titel"),
    (lambda d: d.update(ziele=[]), "mindestens ein Ziel"),
    (lambda d: d["welt"]["spalten"].pop(), "8 × 3"),
    (lambda d: d["welt"]["spalten"][0].__setitem__(0, []), "keinen Boden"),
    (lambda d: d["welt"]["spalten"][0].__setitem__(0, ["lava"]), "lava"),
    (lambda d: d["welt"]["spalten"][0].__setitem__(0, ["gras"] * 7), "max_hoehe"),
    (lambda d: d["figur"].update(x=8), "Startfeld"),
    (lambda d: d["figur"].update(richtung="oben"), "Blickrichtung"),
    (lambda d: d["ziele"].append({"art": "fliegt"}), "fliegt"),
    (lambda d: d["ziele"].append({"art": "material", "x": 1, "y": 1}), "material"),
    (lambda d: d["ziele"].append({"art": "steht_auf", "x": 9, "y": 1}), "nicht in der Welt"),
    (lambda d: d.update(verlangt=["rekursion"]), "rekursion"),
])
def test_fehlerhafte_dateien(tmp_path, aendern, text):
    d = copy.deepcopy(_floss())
    aendern(d)
    with pytest.raises(KubixFehler, match=text):
        D.lade(str(_schreibe(tmp_path, d)))


def test_fehlende_und_kaputte_datei(tmp_path):
    with pytest.raises(KubixFehler, match="gibt es nicht"):
        D.lade(str(tmp_path / "weg.kubix.json"))
    (tmp_path / "kaputt.kubix.json").write_text("{nein")
    with pytest.raises(KubixFehler, match="beschädigt"):
        D.lade(str(tmp_path / "kaputt.kubix.json"))


def test_teste_datei(tmp_path):
    assert A.teste_datei(str(_schreibe(tmp_path, _floss()))) == []
    d = _floss()
    d["loesung"] = "figur.gehe(5)\n"
    probleme = A.teste_datei(str(_schreibe(tmp_path, d)))
    assert len(probleme) == 1 and "bricht ab" in probleme[0] and "Wasser" in probleme[0]
    d["loesung"] = ""
    d["ziele"] = [{"art": "steht_auf", "x": 0, "y": 1}]
    probleme = A.teste_datei(str(_schreibe(tmp_path, d)))
    assert any("schon zu Beginn" in p for p in probleme) and any("keine Musterlösung" in p for p in probleme)
    d = _floss()
    d["loesung"] = "figur.gehe(\n"
    assert "Zeile" in A.teste_datei(str(_schreibe(tmp_path, d)))[0]
    d["loesung"] = "figur.gehe()\nfigur.schiebe()\nfigur.gehe()\nfigur.schiebe()\nfigur.gehe(4)\n"
    assert "Schleife" in A.teste_datei(str(_schreibe(tmp_path, d)))[0]


def test_export_kopiert_datei_und_schont_schuelerarbeit(tmp_path):
    quelle = _schreibe(tmp_path, _floss())
    ordner = tmp_path / "klasse"
    py, md, js = A.exportiere_datei(str(quelle), str(ordner), mit_loesung=True)
    assert js == str(ordner / "floss.kubix.json") and (ordner / "floss.kubix.json").exists()
    assert py.endswith("Aufgabe_ueber_den_fluss.py")
    text = open(md, encoding="utf-8").read()
    assert text.startswith("# Über den Fluss") and "floss.kubix.json" in text and "[!loesung]" in text
    open(py, "w").write("# meine Arbeit\n")
    A.exportiere_datei(js, str(ordner))           # Datei liegt schon dort: kein Kopierfehler
    assert open(py).read() == "# meine Arbeit\n"


def test_schuelerprogramm_findet_datei_neben_sich(tmp_path):
    ordner = tmp_path / "klasse"
    py, _, _ = A.exportiere_datei(str(_schreibe(tmp_path, _floss())), str(ordner))
    loesung = _floss()["loesung"]
    vorlage = open(py, encoding="utf-8").read()
    open(py, "w", encoding="utf-8").write(vorlage.replace("# Dein Programm:\n", loesung))
    r = subprocess.run([sys.executable, py], capture_output=True, text=True, cwd=str(tmp_path))
    assert "✓ „Über den Fluss“ geschafft" in r.stdout, r.stdout + r.stderr


def test_cli_mit_datei(tmp_path):
    p = str(_schreibe(tmp_path, _floss()))
    r = subprocess.run([sys.executable, "-m", "kubix", "teste", p], capture_output=True, text=True)
    assert json.loads(r.stdout) == {"ok": True, "probleme": []}
    png = str(tmp_path / "welt.png")
    r = subprocess.run([sys.executable, "-m", "kubix", "bild", p, png], capture_output=True, text=True)
    assert json.loads(r.stdout)["png"] == png and (tmp_path / "welt.png").stat().st_size > 1000
    r = subprocess.run([sys.executable, "-m", "kubix", "export", p, str(tmp_path / "out")],
                       capture_output=True, text=True)
    assert json.loads(r.stdout)["json"].endswith("floss.kubix.json")
    r = subprocess.run([sys.executable, "-m", "kubix", "teste", str(tmp_path / "weg.kubix.json")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "gibt es nicht" in json.loads(r.stdout)["fehler"]
