"""Tests voor de herkenning van vlakken en gaten (alleen numpy nodig, geen FreeCAD).

Uitvoeren:  python3 tests/test_herkenning.py   of   pytest tests
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import convert as h  # noqa: E402


def plaat(N=32, r=5.0, half=20.0, dikte=10.0, blind_diepte=None, cx=3.0, cy=-2.0):
    """Gesloten mesh van een vierkante plaat met een rond gat (doorlopend of blind)."""
    ang = np.arange(N) * 2 * np.pi / N
    ci = np.stack([cx + r * np.cos(ang), cy + r * np.sin(ang)], 1)
    s = half / np.maximum(np.abs(np.cos(ang)), np.abs(np.sin(ang)))
    sq = np.stack([s * np.cos(ang), s * np.sin(ang)], 1)
    P, T = [], []

    def add(xy, z):
        i = len(P)
        P.extend([[x, y, z] for x, y in xy])
        return i

    zt, zb = dikte, 0.0
    zbot = zb if blind_diepte is None else zt - blind_diepte
    ct, st = add(ci, zt), add(sq, zt)
    cb2, sb = add(ci, zbot), add(sq, zb)
    for k in range(N):
        j = (k + 1) % N
        T += [[ct + k, st + k, st + j], [ct + k, st + j, ct + j]]        # bovenkant
        T += [[sb + k, sb + j, st + j], [sb + k, st + j, st + k]]        # buitenwand
        T += [[ct + k, ct + j, cb2 + j], [ct + k, cb2 + j, cb2 + k]]     # gatwand
    if blind_diepte is None:
        for k in range(N):
            j = (k + 1) % N
            T += [[cb2 + k, sb + j, sb + k], [cb2 + k, cb2 + j, sb + j]]  # onderkant
    else:
        m = len(P)
        P.append([cx, cy, zbot])
        T += [[m, cb2 + k, cb2 + (k + 1) % N] for k in range(N)]          # bodem van het gat
        m2 = len(P)
        P.append([0, 0, zb])
        T += [[m2, sb + (k + 1) % N, sb + k] for k in range(N)]           # onderkant
    return np.array(P, float), np.array(T)


def controleer_gat(g, d, diepte, blind):
    assert abs(2 * g["r"] - d) < 1e-6
    assert abs((g["z1"] - g["z0"]) - diepte) < 1e-6
    assert (g["dicht0"] or g["dicht1"]) == blind
    assert np.allclose(g["centrum"][:2], [3.0, -2.0]) and np.allclose(np.abs(g["as_"]), [0, 0, 1])


def test_doorlopend_gat():
    gaten, _, overgeslagen, vlakken = h.herken(*plaat())
    assert vlakken == 6 and not overgeslagen and len(gaten) == 1
    controleer_gat(gaten[0], 10.0, 10.0, blind=False)


def test_blind_gat():
    gaten, _,  overgeslagen, vlakken = h.herken(*plaat(blind_diepte=6.0))
    assert vlakken == 7 and not overgeslagen and len(gaten) == 1
    controleer_gat(gaten[0], 10.0, 6.0, blind=True)


def test_fijne_mesh():
    gaten, _, _, vlakken = h.herken(*plaat(N=200))
    assert vlakken == 6 and len(gaten) == 1
    controleer_gat(gaten[0], 10.0, 10.0, blind=False)


def test_omgekeerde_normalen():
    P, T = plaat()
    gaten, _, _, _ = h.herken(P, T[:, ::-1])
    assert len(gaten) == 1
    controleer_gat(gaten[0], 10.0, 10.0, blind=False)


def plaat_afronding(N=32, r=5.0, f=1.5, k=4, half=20.0, dikte=10.0, cx=3.0, cy=-2.0):
    """Plaat met een doorlopend gat waarvan de bovenrand is afgerond (straal f, k facetten)."""
    ang = np.arange(N) * 2 * np.pi / N
    s = half / np.maximum(np.abs(np.cos(ang)), np.abs(np.sin(ang)))
    sq = np.stack([s * np.cos(ang), s * np.sin(ang)], 1)
    P, T = [], []

    def ring(rad, z):
        i = len(P)
        P.extend([[cx + rad * np.cos(a), cy + rad * np.sin(a), z] for a in ang])
        return i

    def vierkant(z):
        i = len(P)
        P.extend([[x, y, z] for x, y in sq])
        return i

    st, sb = vierkant(dikte), vierkant(0.0)
    ringen = [ring(r + f, dikte)]                       # begin van de afronding, op de bovenkant
    for j in range(1, k + 1):                           # de afronding, in k stapjes naar beneden
        t = np.radians(90 * j / k)
        ringen.append(ring(r + f - f * np.sin(t), dikte - f + f * np.cos(t)))
    rb = ring(r, 0.0)                                   # onderkant van de gatwand
    ringen.append(rb)
    for q in range(N):
        w = (q + 1) % N
        T += [[ringen[0] + q, st + q, st + w], [ringen[0] + q, st + w, ringen[0] + w]]  # bovenkant
        T += [[sb + q, sb + w, st + w], [sb + q, st + w, st + q]]                      # buitenwand
        T += [[rb + q, sb + w, sb + q], [rb + q, rb + w, sb + w]]                      # onderkant
        for a, b in zip(ringen[:-1], ringen[1:]):                                      # afronding + gatwand
            T += [[a + q, a + w, b + w], [a + q, b + w, b + q]]
    return np.array(P, float), np.array(T)


def test_gat_met_afronding():
    gaten, _, _, _ = h.herken(*plaat_afronding())
    assert len(gaten) == 1
    controleer_gat(gaten[0], 10.0, 10.0, blind=False)
    assert abs(gaten[0]["torus1"]["f"] - 1.5 ) < 1e-6


def doos_afronding(L=40.0, B=20.0, H=10.0, f=2.0, k=6):
    """Doos L x B x H; rand boven-voor (y=0, z=H) afgerond met straal f in k facetten."""
    prof = [(0.0, 0.0), (B, 0.0), (B, H)]
    for j in range(k + 1):
        t = np.radians(90 * j / k)
        prof.append((f - f * np.sin(t), H - f + f * np.cos(t)))
    m = len(prof)
    P = [[0.0, y, z] for y, z in prof] + [[L, y, z] for y, z in prof]
    T = []
    for i in range(m):
        j = (i + 1) % m
        T += [[i, j, m + j], [i, m + j, m + i]]
    for i in range(1, m - 1):
        T += [[0, i + 1, i], [m, m + i, m + i + 1]]
    return np.array(P, float), np.array(T)


def test_rechte_afronding():
    gaten, afrondingen, overgeslagen, _ = h.herken(*doos_afronding())
    assert len(gaten) == 0
    assert len(afrondingen) == 1
    a = afrondingen[0]
    assert abs(a["r"] -2 ) < 1e-6
    assert np.allclose(a["hoekpunt"], [0,0, 10])


def test_afronding_afgeronde_stl():
    P, T = doos_afronding()
    gaten, afrondingen, overgeslagen, _ = h.herken(np.round(P, 6), T)
    assert len(gaten) == 0
    assert len(afrondingen) == 1
    a = afrondingen[0]
    assert np.allclose(a["hoekpunt"], [0,0, 10])


if __name__ == "__main__":
    for naam, f in list(globals().items()):
        if naam.startswith("test_"):
            f()
            print("ok ", naam)
