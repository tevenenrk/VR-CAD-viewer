"""Szafa narzędziowa do montażu w goglach — generator plików STEP (CadQuery).

Uruchomienie (w folderze projektu, potrzebne: pip install cadquery):
    python biblioteka/generuj_szafe.py

Tworzy w folderze biblioteka/:
    *.glb  — DO GOGLI: wczytuje się w sekundę (siatki trójkątów z nazwami i kolorami; podpisy tablicy = jedna część)
    szafa_narzedziowa.step — do CAD (SolidWorks): bryły; w goglach wczytuje się długo (OpenCascade zwalnia przy setkach części)
    szafa_narzedziowa — całość: szafa, 4 tablice śrub, klucze, wkrętaki, szczypce
    szafa_korpus, sruby_DIN933, sruby_DIN912, sruby_DIN7984, sruby_DIN7991, narzedzia — części osobno (do „Otwórz: dodaj”)

Modele uproszczone (gwint = gładki walec o średnicy nominalnej), ale wymiary zgodne z normami DIN.
Układ: Y w górę (jak SolidWorks), szafa stoi na podłodze (Y = 0), przód = +Z. Jednostki: mm.
Każda część ma nazwę z opisem (np. „DIN 912 M8x40 — imbus 6”) — w goglach widać ją po wskazaniu.
Napisy składają się z liter wspólnych dla całego pliku (STEP powtarza tę samą bryłę) — plik zostaje mały.
"""
import math
import os
import sys

import cadquery as cq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from napisy import napis_litery, ascii_nazwa  # noqa: E402

# ---------------------------------------------------------------------------
# KONFIGURACJA
# ---------------------------------------------------------------------------
FOLDER = os.path.dirname(os.path.abspath(__file__))
STEP_ZESTAWY = False      # True = także osobne pliki STEP dla każdego zestawu (GLB zestawów powstają zawsze)
ROZMIARY = [3, 4, 5, 6, 8, 10, 12, 14]                 # gwint M
DLUGOSCI = [10, 20, 30, 40, 50, 60, 70, 80]            # długość L (mm)

# DIN 933: łeb sześciokątny — SW (klucz), k (wysokość łba). Wartości DIN (M10 = 17, M12 = 19, M14 = 22).
DIN933 = {3: (5.5, 2), 4: (7, 2.8), 5: (8, 3.5), 6: (10, 4), 8: (13, 5.3), 10: (17, 6.4), 12: (19, 7.5), 14: (22, 8.8)}
# DIN 912: łeb walcowy z gniazdem — dk, k, s (imbus), t (głębokość gniazda)
DIN912 = {3: (5.5, 3, 2.5, 1.3), 4: (7, 4, 3, 2), 5: (8.5, 5, 4, 2.5), 6: (10, 6, 5, 3), 8: (13, 8, 6, 4),
          10: (16, 10, 8, 5), 12: (18, 12, 10, 6), 14: (21, 14, 12, 7)}
# DIN 7984: łeb walcowy niski z gniazdem — dk, k, s, t
DIN7984 = {3: (5.5, 2, 2, 1.2), 4: (7, 2.8, 2.5, 1.7), 5: (8.5, 3.5, 3, 2.1), 6: (10, 4, 4, 2.4), 8: (13, 5, 5, 3),
           10: (16, 6, 7, 3.6), 12: (18, 7, 8, 4.2), 14: (21, 8, 10, 4.8)}
# DIN 7991: łeb stożkowy 90° z gniazdem — dk, s, t (długość L razem z łbem)
DIN7991 = {3: (6, 2, 1.1), 4: (8, 2.5, 1.5), 5: (10, 3, 1.9), 6: (12, 4, 2.2), 8: (16, 5, 3),
           10: (20, 6, 3.6), 12: (24, 8, 4.3), 14: (27, 10, 4.5)}
# DIN 911: klucze imbusowe — s: (długie ramię, krótkie ramię)
DIN911 = {2: (50, 16), 2.5: (56, 18), 3: (63, 20), 4: (70, 25), 5: (80, 28), 6: (90, 32), 7: (95, 34),
          8: (100, 36), 10: (112, 40), 12: (125, 45)}
KLUCZE_PLASKIE = [5.5, 7, 8, 10, 13, 17, 19, 22]       # płasko-oczkowe (wszystkie SW z DIN 933)
WKRETAKI_PLASKIE = [(3, 80), (4, 100), (5.5, 125), (6.5, 150), (8, 175)]   # szerokość ostrza × długość trzonka
WKRETAKI_PH = [(0, 3, 60), (1, 4.5, 80), (2, 6, 100), (3, 8, 150)]          # PH, średnica trzonka, długość

# układ szafy (mm)
SZAFA = dict(szer=2400, wys=2000, glebokosc=320, grubosc=18, polka_y=150)
TABLICE = {  # lewy górny róg tablicy śrub
    "DIN933": (60, 1960), "DIN912": (1050, 1960), "DIN7984": (60, 1480), "DIN7991": (1050, 1480)}
KOL_X0, KOL_KROK, WIERSZ_KROK, WIERSZ_0 = 110, 102, 50, 84   # kolumny długości i wiersze rozmiarów w tablicy
TABLICA_SZER, TABLICA_WYS = 930, 460
NAPIS_MALY, NAPIS_SREDNI = 6, 9                         # wysokość liter (mm) — tylko dwie wielkości (każda to osobny komplet liter w pliku)
NAPIS_DUZY = NAPIS_SREDNI

# kolory (R, G, B 0–1)
K_SCIANA = (0.55, 0.62, 0.70)
K_TABLICA = (0.93, 0.93, 0.90)
K_NAPIS = (0.08, 0.08, 0.1)
K_OCYNK = (0.80, 0.82, 0.85)          # DIN 933 ocynkowane
K_CZERN = (0.16, 0.16, 0.18)          # 912 / 7984 / 7991 czernione (12.9)
K_STAL = (0.62, 0.64, 0.68)
K_CHROM = (0.78, 0.80, 0.84)
K_CZERWONY, K_NIEBIESKI, K_ZOLTY = (0.80, 0.12, 0.10), (0.12, 0.35, 0.80), (0.95, 0.75, 0.10)

# ---------------------------------------------------------------------------
cos30 = math.cos(math.pi / 6)
kol = lambda c: cq.Color(*c)  # noqa: E731
fmt = lambda v: (f"{v:g}").replace(".", ",")  # noqa: E731


# nazwy części bez polskich liter (każde złożenie i część przechodzi przez konstruktor)
_init_org = cq.Assembly.__init__


def _init_ascii(self, obj=None, loc=None, name=None, *a, **k):
    _init_org(self, obj, loc, ascii_nazwa(name) if name else None, *a, **k)


cq.Assembly.__init__ = _init_ascii
Zlozenie = cq.Assembly


def plaszczyzna(origin, xdir, normal):
    return cq.Workplane(cq.Plane(origin=origin, xDir=xdir, normal=normal))


def walec_x(r, x0, x1):
    return cq.Solid.makeCylinder(r, x1 - x0, cq.Vector(x0, 0, 0), cq.Vector(1, 0, 0))


# ---------------------------------------------------------------------------
# ŚRUBY: oś wzdłuż +X, łeb po lewej (x < 0), trzpień od x = 0 do x = L; zwraca (bryła, promień łba, długość łba)
# ---------------------------------------------------------------------------
def trzpien(d, L):
    return cq.Workplane("YZ").circle(d / 2).extrude(L).faces(">X").edges().chamfer(min(0.1 * d + 0.2, 1.2))


def sruba(norma, d, L):
    if norma == "DIN933":
        sw, k = DIN933[d]
        leb = cq.Workplane("YZ").polygon(6, sw / cos30).extrude(-k)
        return leb.union(trzpien(d, L)).val(), sw / cos30 / 2, k
    if norma in ("DIN912", "DIN7984"):
        dk, k, s, t = (DIN912 if norma == "DIN912" else DIN7984)[d]
        leb = cq.Workplane("YZ").circle(dk / 2).extrude(-k).faces("<X").workplane().polygon(6, s / cos30).cutBlind(-t)
        return leb.union(trzpien(d, L)).val(), dk / 2, k
    dk, s, t = DIN7991[d]                                 # stożkowy: L razem z łbem
    kg = (dk - d) / 2
    stozek = cq.Workplane().add(cq.Solid.makeCone(dk / 2, d / 2, kg, cq.Vector(0, 0, 0), cq.Vector(1, 0, 0)))
    reszta = cq.Workplane("YZ").workplane(offset=kg).circle(d / 2).extrude(L - kg).faces(">X").edges().chamfer(min(0.1 * d + 0.2, 1.2))
    bryla = stozek.union(reszta).faces("<X").workplane().polygon(6, s / cos30).cutBlind(-t)
    return bryla.val(), dk / 2, 0


def klucz_do(norma, d):
    if norma == "DIN933":
        return f"klucz {fmt(DIN933[d][0])}", fmt(DIN933[d][0])
    s = {"DIN912": DIN912, "DIN7984": DIN7984, "DIN7991": DIN7991}[norma][d]
    s = s[2] if norma != "DIN7991" else s[1]
    return f"imbus {fmt(s)}", fmt(s)


TYTULY = {"DIN933": "DIN 933 ŁEB 6-KĄTNY · KLUCZ", "DIN912": "DIN 912 GNIAZDO 6-KĄTNE · IMBUS",
          "DIN7984": "DIN 7984 ŁEB NISKI · IMBUS", "DIN7991": "DIN 7991 ŁEB STOŻKOWY · IMBUS"}
OPISY = {"DIN933": "łeb sześciokątny", "DIN912": "łeb walcowy, gniazdo sześciokątne",
         "DIN7984": "łeb walcowy niski, gniazdo sześciokątne", "DIN7991": "łeb stożkowy, gniazdo sześciokątne"}


def tablica_srub(norma):
    x0, y0 = TABLICE[norma]
    a = Zlozenie(name=f"Śruby {norma[:3]} {norma[3:]} ({OPISY[norma]})")
    plyta = cq.Workplane().add(cq.Solid.makeBox(TABLICA_SZER, TABLICA_WYS, 2, cq.Vector(x0, y0 - TABLICA_WYS, 0)))
    a.add(plyta, name=f"Tablica {norma[:3]} {norma[3:]}", color=kol(K_TABLICA))
    z = 2                                                 # powierzchnia tablicy
    napis_litery(a, TYTULY[norma], NAPIS_DUZY, x0 + 15, y0 - 22, z, K_NAPIS, "Tytuł")
    napis_litery(a, "L =", NAPIS_SREDNI, x0 + 15, y0 - 52, z, K_NAPIS, "Długość")
    for j, L in enumerate(DLUGOSCI):
        napis_litery(a, str(L), NAPIS_SREDNI, x0 + KOL_X0 + j * KOL_KROK + 40, y0 - 52, z, K_NAPIS, f"Długość {L}", wysrodkuj=True)
    kolor = kol(K_OCYNK if norma == "DIN933" else K_CZERN)
    for i, d in enumerate(ROZMIARY):
        yo = y0 - WIERSZ_0 - i * WIERSZ_KROK              # oś śrub w tym wierszu
        opis_klucza, nr = klucz_do(norma, d)
        napis_litery(a, f"M{d}", NAPIS_SREDNI, x0 + 15, yo - 2, z, K_NAPIS, f"Rozmiar M{d}")
        napis_litery(a, opis_klucza, NAPIS_MALY, x0 + 15, yo - 14, z, K_NAPIS, f"Klucz M{d}")
        for j, L in enumerate(DLUGOSCI):
            bryla, r, k = sruba(norma, d, L)
            xc = x0 + KOL_X0 + j * KOL_KROK + k           # tu zaczyna się trzpień
            a.add(cq.Workplane().add(bryla), name=f"{norma[:3]} {norma[3:]} M{d}x{L} — {opis_klucza}",
                  loc=cq.Location((xc, yo, z + 14)), color=kolor)
            # pod śrubą: rozmiar klucza
            napis_litery(a, nr, NAPIS_MALY, xc + (L - k) / 2, yo - max(r, 7) - 10, z, K_NAPIS, f"Klucz {nr} pod M{d}x{L}", wysrodkuj=True)
    return a


# ---------------------------------------------------------------------------
# NARZĘDZIA
# ---------------------------------------------------------------------------
def klucz_imbusowy(s, dl, kr):
    """L z pręta sześciokątnego: długie ramię w dół (−Y), krótkie w prawo (+X); narożnik w (0, 0, 0)"""
    dlugie = plaszczyzna((0, s / 2, 0), (1, 0, 0), (0, -1, 0)).polygon(6, s / cos30).extrude(dl)
    krotkie = plaszczyzna((-s / 2, 0, 0), (0, 1, 0), (1, 0, 0)).polygon(6, s / cos30).extrude(kr)
    return dlugie.union(krotkie)


def klucz_plasko_oczkowy(sw):
    """oczko u góry (środek w 0, 0), rękojeść w dół, część płaska na dole; leży płasko (grubość w +Z)"""
    L = 9.5 * sw + 50
    g = 0.35 * sw + 2.5
    ro, rp = 0.85 * sw + 3, 1.05 * sw + 3
    oczko = cq.Workplane("XY").circle(ro).extrude(g).faces(">Z").workplane().polygon(6, sw / cos30).cutThruAll()
    raczka = cq.Workplane("XY").center(0, -L / 2).rect(0.55 * sw + 5, L - ro - rp).extrude(g)
    plaska = cq.Workplane("XY").center(0, -L).circle(rp).extrude(g)
    szczelina = (cq.Workplane("XY").center(0, -L).rect(sw, 3 * rp).extrude(g).translate((0, -1.5 * rp + 0.1 * sw, 0))
                 .rotate((0, -L, 0), (0, -L, 1), 15))
    return oczko.union(raczka).union(plaska.cut(szczelina)), L


def wkretak(rodzaj, rozmiar, d_trz, dl):
    """pionowo: rękojeść od y = 0 w górę, trzonek w dół, grot na dole; zwraca (rękojeść, metal)"""
    rh = max(12, 7 + d_trz * 1.3)
    hl = 80 + d_trz * 4
    rek = (cq.Workplane().add(cq.Solid.makeCylinder(rh, hl, cq.Vector(0, 0, 0), cq.Vector(0, 1, 0)))
           .faces(">Y").edges().fillet(rh * 0.45))
    kolnierz = cq.Solid.makeCylinder(rh * 0.7, 10, cq.Vector(0, -6, 0), cq.Vector(0, 1, 0))
    rek = rek.union(cq.Workplane().add(kolnierz))
    r = d_trz / 2
    if rodzaj == "plaski":
        w = rozmiar
        trz = cq.Solid.makeCylinder(r, dl - 10, cq.Vector(0, -6, 0), cq.Vector(0, -1, 0))
        grot = (plaszczyzna((0, -(dl - 4), 0), (1, 0, 0), (0, -1, 0)).rect(w, d_trz).workplane(offset=10).rect(w, max(0.5, 0.16 * w)).loft())
        metal = cq.Workplane().add(trz).union(grot)
    else:
        dg = 1.4 * d_trz
        trz = cq.Solid.makeCylinder(r, dl - dg, cq.Vector(0, -6, 0), cq.Vector(0, -1, 0))
        stozek = cq.Solid.makeCone(r, 0.25, dg, cq.Vector(0, -(dl - dg + 6), 0), cq.Vector(0, -1, 0))
        krzyz = (cq.Workplane().add(cq.Solid.makeBox(0.28 * d_trz, dg, 3 * d_trz, cq.Vector(-0.14 * d_trz, -(dl + 6), -1.5 * d_trz)))
                 .union(cq.Workplane().add(cq.Solid.makeBox(3 * d_trz, dg, 0.28 * d_trz, cq.Vector(-1.5 * d_trz, -(dl + 6), -0.14 * d_trz))))
                 .translate((0, 0.25 * dg, 0)))
        metal = cq.Workplane().add(trz).union(cq.Workplane().add(stozek).cut(krzyz))
    return rek, metal, hl, rh


# szczypce: obrys głowy (metal) i rękojeści (lewa; prawa = lustro), oś w (0, 0), szczęki w +Y
SZCZYPCE = [   # nazwa, podpis na tablicy, kolor rękojeści, obrys głowy, długość rękojeści
    ("Kombinerki 180", "KOMBINERKI", K_CZERWONY, [(-11, 0), (-12, 20), (-9, 40), (-4, 48), (4, 48), (9, 40), (12, 20), (11, 0), (9, -14), (-9, -14)], 130),
    ("Szczypce półokrągłe wydłużone 200", "PÓŁOKRĄGŁE", K_NIEBIESKI, [(-9, 0), (-8, 25), (-4, 60), (-1.5, 80), (1.5, 80), (4, 60), (8, 25), (9, 0), (8, -14), (-8, -14)], 120),
    ("Szczypce boczne (ucinaczki) 160", "BOCZNE", K_CZERWONY, [(-12, 0), (-12, 14), (0, 32), (12, 14), (12, 0), (9, -12), (-9, -12)], 128),
    ("Obcęgi do gwoździ 200", "OBCĘGI", None, [(-16, 0), (-20, 12), (-16, 26), (-6, 32), (6, 32), (16, 26), (20, 12), (16, 0), (8, -12), (-8, -12)], 168),
    ("Szczypce nastawne (żabka) 250", "NASTAWNE", K_NIEBIESKI, [(-12, 0), (-14, 20), (-6, 60), (8, 62), (14, 48), (10, 20), (12, 0), (8, -14), (-8, -14)], 186),
]


def szczypce(obrys, dl_rek):
    g = 11
    glowa = cq.Workplane("XY").polyline(obrys).close().extrude(g)
    lewa = [(-9, -10), (-2, -12), (-10, -dl_rek), (-27, -dl_rek + 4)]
    rek_l = cq.Workplane("XY").polyline(lewa).close().extrude(g)
    rek_p = cq.Workplane("XY").polyline([(-x, y) for x, y in lewa]).close().extrude(g)
    nit = cq.Workplane().add(cq.Solid.makeCylinder(5, g + 2, cq.Vector(0, 0, -1), cq.Vector(0, 0, 1)))
    return glowa, rek_l, rek_p, nit


def narzedzia():
    a = Zlozenie(name="Narzędzia")
    z = 2
    # tablice pod narzędziami
    for nazwa, (x, y, w, h) in {"Tablica kluczy": (2030, 1440, 330, 520), "Tablica wkrętaków": (60, 240, 930, 740),
                                "Tablica szczypiec": (1050, 240, 1310, 740)}.items():
        a.add(cq.Workplane().add(cq.Solid.makeBox(w, h, 2, cq.Vector(x, y, 0))), name=nazwa, color=kol(K_TABLICA))
    # klucze imbusowe (DIN 911): wiszą długim ramieniem w dół
    ki = Zlozenie(name="Klucze imbusowe DIN 911")
    napis_litery(ki, "IMBUS DIN 911", NAPIS_SREDNI, 2045, 1938, z, K_NAPIS, "Tytuł")
    for i, (s, (dl, kr)) in enumerate(DIN911.items()):
        x = 2050 + i * 31
        ki.add(klucz_imbusowy(s, dl, kr), name=f"Klucz imbusowy {fmt(s)} (DIN 911)", loc=cq.Location((x, 1915, z + s / 2 + 2)), color=kol(K_CZERN))
        napis_litery(ki, fmt(s), NAPIS_MALY, x + 4, 1915 - dl - 12, z, K_NAPIS, f"Imbus {fmt(s)}", wysrodkuj=True)
    a.add(ki)
    # klucze płasko-oczkowe: oczko u góry
    kp = Zlozenie(name="Klucze płasko-oczkowe")
    napis_litery(kp, "KLUCZE PŁASKIE", NAPIS_SREDNI, 2045, 1760, z, K_NAPIS, "Tytuł")
    for i, sw in enumerate(KLUCZE_PLASKIE):
        x = 2060 + i * 40
        bryla, L = klucz_plasko_oczkowy(sw)
        kp.add(bryla, name=f"Klucz płasko-oczkowy {fmt(sw)}", loc=cq.Location((x, 1715, z)), color=kol(K_CHROM))
        napis_litery(kp, fmt(sw), NAPIS_MALY, x, 1715 - L - 1.05 * sw - 16, z, K_NAPIS, f"Klucz {fmt(sw)}", wysrodkuj=True)
    a.add(kp)
    # wkrętaki: rękojeść u góry, grot w dół
    wk = Zlozenie(name="Wkrętaki")
    napis_litery(wk, "WKRĘTAKI PŁASKIE I KRZYŻOWE PH", NAPIS_DUZY, 80, 950, z, K_NAPIS, "Tytuł")
    lista = [("plaski", w, max(3, 0.75 * w), dl, f"Wkrętak płaski {fmt(w)} x {dl}", fmt(w), K_CZERWONY) for w, dl in WKRETAKI_PLASKIE]
    lista += [("ph", ph, d, dl, f"Wkrętak krzyżowy PH{ph} x {dl}", f"PH{ph}", K_NIEBIESKI) for ph, d, dl in WKRETAKI_PH]
    for i, (rodz, roz, d, dl, nazwa, podpis, kolor) in enumerate(lista):
        x, y = 120 + i * 98, 640
        rek, metal, hl, rh = wkretak(rodz, roz, d, dl)
        s = Zlozenie(name=nazwa)
        s.add(rek, name=nazwa + " — rękojeść", color=kol(kolor))
        s.add(metal, name=nazwa + " — trzonek", color=kol(K_STAL))
        wk.add(s, loc=cq.Location((x, y, z + rh + 2)))
        napis_litery(wk, podpis, NAPIS_SREDNI, x, y - dl - 30, z, K_NAPIS, f"Podpis {podpis}", wysrodkuj=True)
    a.add(wk)
    # szczypce
    sz = Zlozenie(name="Szczypce")
    napis_litery(sz, "SZCZYPCE", NAPIS_DUZY, 1070, 950, z, K_NAPIS, "Tytuł")
    for i, (nazwa, podpis, kolor, obrys, dl_rek) in enumerate(SZCZYPCE):
        x, y = 1180 + i * 255, 720
        glowa, rl, rp, nit = szczypce(obrys, dl_rek)
        s = Zlozenie(name=nazwa)
        s.add(glowa, name=nazwa + " — szczęki", color=kol(K_STAL))
        s.add(rl, name=nazwa + " — rękojeść L", color=kol(kolor or K_STAL))
        s.add(rp, name=nazwa + " — rękojeść P", color=kol(kolor or K_STAL))
        s.add(nit, name=nazwa + " — nit", color=kol(K_CHROM))
        sz.add(s, loc=cq.Location((x, y, z)))
        napis_litery(sz, podpis, NAPIS_SREDNI, x, y - dl_rek - 26, z, K_NAPIS, f"Podpis {nazwa}", wysrodkuj=True)
    a.add(sz)
    return a


def korpus():
    s = SZAFA
    a = Zlozenie(name="Szafa")
    g, W, H, D = s["grubosc"], s["szer"], s["wys"], s["glebokosc"]
    a.add(cq.Workplane().add(cq.Solid.makeBox(W, H, g, cq.Vector(0, 0, -g))), name="Ściana tylna", color=kol(K_SCIANA))
    a.add(cq.Workplane().add(cq.Solid.makeBox(g, H, D, cq.Vector(-g, 0, -g))), name="Bok lewy", color=kol(K_SCIANA))
    a.add(cq.Workplane().add(cq.Solid.makeBox(g, H, D, cq.Vector(W, 0, -g))), name="Bok prawy", color=kol(K_SCIANA))
    a.add(cq.Workplane().add(cq.Solid.makeBox(W + 2 * g, g, D, cq.Vector(-g, H, -g))), name="Góra", color=kol(K_SCIANA))
    a.add(cq.Workplane().add(cq.Solid.makeBox(W, g, D, cq.Vector(0, s["polka_y"], -g))), name="Półka", color=kol(K_SCIANA))
    return a


def do_glb(assy):
    """kopia złożenia do GLB: wszystkie podpisy jednej tablicy łączone w jedną część (mniej obiektów do rysowania w goglach)"""
    nowe = cq.Assembly(name=assy.name, loc=assy.loc)
    if assy.obj is not None:
        nowe.obj, nowe.color = assy.obj, assy.color
    podpisy = []
    for ch in assy.children:
        if ch.name.startswith("Podpis") and not ch.children:
            podpisy.append(ch.obj.val().moved(ch.loc))
        elif ch.children:
            nowe.add(do_glb(ch))
        else:
            nowe.add(ch.obj, name=ch.name, loc=ch.loc, color=ch.color)
    if podpisy:
        nowe.add(cq.Workplane().add(cq.Compound.makeCompound(podpisy)), name=f"Podpisy ({assy.name})", color=kol(K_NAPIS))
    return nowe


def eksport_glb(assy, sciezka, tolerancja=0.05, kat=0.25):
    """GLB przez OpenCascade: ściany części złączone w jedną siatkę, milimetry → metry, bez obracania osi (model jest Y w górę)"""
    from cadquery.occ_impl.assembly import toCAF
    from OCP.Message import Message_ProgressRange
    from OCP.RWGltf import RWGltf_CafWriter
    from OCP.TCollection import TCollection_AsciiString
    from OCP.TColStd import TColStd_IndexedDataMapOfStringString
    _, doc = toCAF(assy, True, True, tolerancja, kat)
    w = RWGltf_CafWriter(TCollection_AsciiString(sciezka), True)
    w.SetMergeFaces(True)
    w.ChangeCoordinateSystemConverter().SetInputLengthUnit(0.001)
    w.ChangeCoordinateSystemConverter().SetOutputLengthUnit(1.0)
    w.Perform(doc, TColStd_IndexedDataMapOfStringString(), Message_ProgressRange())


def zapisz(assy, plik, step=True):
    glb = os.path.join(FOLDER, plik + ".glb")
    eksport_glb(do_glb(assy), glb)
    opis = f"GLB {os.path.getsize(glb) / 1e6:.1f} MB"
    if step:
        sciezka = os.path.join(FOLDER, plik + ".step")
        assy.save(sciezka, "STEP", write_pcurves=False)   # bez krzywych pomocniczych: plik ok. 2× mniejszy
        opis += f", STEP {os.path.getsize(sciezka) / 1e6:.1f} MB"
    print(f"zapisano {plik}: {opis}")


if __name__ == "__main__":
    tablice = {n: tablica_srub(n) for n in TABLICE}
    narz = narzedzia()
    zapisz(korpus(), "szafa_korpus", STEP_ZESTAWY)
    for n, t in tablice.items():
        zapisz(t, f"sruby_{n}", STEP_ZESTAWY)
    zapisz(narz, "narzedzia", STEP_ZESTAWY)
    cala = Zlozenie(name="Szafa narzędziowa")
    cala.add(korpus())
    for t in tablice.values():
        cala.add(t)
    cala.add(narz)
    zapisz(cala, "szafa_narzedziowa")
