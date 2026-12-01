"""Lekkie napisy jako bryły do STEP: litery z czcionki DejaVu Sans Bold zamienione na wielokąty
(krzywe → kilka odcinków), wyciągnięte na wysokość h. Płaskie ściany = mały plik i szybkie wczytywanie w goglach."""
import cadquery as cq
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen

# ---------------------------------------------------------------------------
# KONFIGURACJA
# ---------------------------------------------------------------------------
CZCIONKA = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ODCINKI_NA_KRZYWA = 1          # więcej = gładsze litery, ale większy plik i dłuższe wczytywanie w goglach
UPROSZCZENIE = 0.012           # usuń punkty obrysu odchylone mniej niż tyle × wysokość litery (mniej ścian = mniejszy plik)

_font = TTFont(CZCIONKA)
_glyphs = _font.getGlyphSet()
_cmap = _font.getBestCmap()
_upm = _font["head"].unitsPerEm
_cache = {}


class _PenWielokaty(BasePen):
    def __init__(self, glyphSet):
        super().__init__(glyphSet)
        self.kontury, self.akt = [], []

    def _moveTo(self, p):
        self.akt = [p]

    def _lineTo(self, p):
        self.akt.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.akt[-1]
        for i in range(1, ODCINKI_NA_KRZYWA + 1):
            t = i / ODCINKI_NA_KRZYWA
            x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
            y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
            self.akt.append((x, y))

    def _qCurveToOne(self, p1, p2):
        p0 = self.akt[-1]
        for i in range(1, ODCINKI_NA_KRZYWA + 1):
            t = i / ODCINKI_NA_KRZYWA
            self.akt.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0],
                             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]))

    def _closePath(self):
        if len(self.akt) > 2:
            if self.akt[0] == self.akt[-1]:
                self.akt.pop()
            self.kontury.append(self.akt)
        self.akt = []

    _endPath = _closePath


def _rdp(p, tol):
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    dl = (dx * dx + dy * dy) ** 0.5 or 1e-9
    odl = [abs(dy * (q[0] - a[0]) - dx * (q[1] - a[1])) / dl for q in p[1:-1]]
    i = max(range(len(odl)), key=odl.__getitem__)
    if odl[i] <= tol:
        return [a, b]
    return _rdp(p[:i + 2], tol)[:-1] + _rdp(p[i + 1:], tol)


def _uprosc(k, tol):
    """Douglas–Peucker dla zamkniętego obrysu: dzielimy w najdalszym od początku punkcie"""
    if len(k) < 5:
        return k
    j = max(range(len(k)), key=lambda i: (k[i][0] - k[0][0]) ** 2 + (k[i][1] - k[0][1]) ** 2)
    w = _rdp(k[:j + 1], tol)[:-1] + _rdp(k[j:] + [k[0]], tol)[:-1]
    return w if len(w) >= 3 else k


def _pole(k):
    return 0.5 * sum(k[i][0] * k[(i + 1) % len(k)][1] - k[(i + 1) % len(k)][0] * k[i][1] for i in range(len(k)))


def _w_srodku(p, k):
    x, y, c = p[0], p[1], False
    for i in range(len(k)):
        a, b = k[i], k[i - 1]
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


def _litera(ch):
    """kontury litery (jednostki czcionki): lista (obrys, [otwory]) + szerokość przesuwu"""
    if ch in _cache:
        return _cache[ch]
    nazwa = _cmap.get(ord(ch))
    if not nazwa:
        _cache[ch] = ([], _upm * 0.5)
        return _cache[ch]
    g = _glyphs[nazwa]
    pen = _PenWielokaty(_glyphs)
    g.draw(pen)
    kontury = [_uprosc([(round(x, 1), round(y, 1)) for x, y in k], UPROSZCZENIE * _upm) for k in pen.kontury]
    kontury = [k for k in kontury if abs(_pole(k)) > 1]
    # obrysy = kontury nie zawarte w innym; otwory przypisane do obrysu, który je zawiera
    obrysy = [k for k in kontury if not any(o is not k and _w_srodku(k[0], o) for o in kontury)]
    wynik = []
    for o in obrysy:
        otwory = [k for k in kontury if k is not o and k not in obrysy and _w_srodku(k[0], o)]
        wynik.append((o, otwory))
    _cache[ch] = (wynik, g.width)
    return _cache[ch]


def _wire(pkt, s, dx, dy):
    v = [cq.Vector(dx + x * s, dy + y * s, 0) for x, y in pkt]
    return cq.Wire.makePolygon(v, close=True)


def napis(tekst, wysokosc_mm, grubosc_mm=0.8, wysrodkuj=False):
    """bryła napisu w płaszczyźnie XY (litery stoją w +Y, wyciągnięte w +Z); zwraca (cq.Compound, szerokość_mm)"""
    s = wysokosc_mm / (_upm * 0.73)            # wysokość wielkiej litery ≈ 0,73 em
    x, bryly = 0.0, []
    for ch in tekst:
        kontury, przesuw = _litera(ch)
        for obrys, otwory in kontury:
            f = cq.Face.makeFromWires(_wire(obrys, s, x, 0), [_wire(o, s, x, 0) for o in otwory])
            bryly.append(cq.Solid.extrudeLinear(f, cq.Vector(0, 0, grubosc_mm)))
        x += przesuw * s
    szer = x
    if wysrodkuj:
        bryly = [b.translate(cq.Vector(-szer / 2, 0, 0)) for b in bryly]
    return cq.Compound.makeCompound(bryly), szer


# ---------------------------------------------------------------------------
# Podpis = JEDNA bryła: litery połączone cienkim podkreśleniem (wczytywanie STEP zwalnia z kwadratem liczby części,
# więc każdy podpis musi być jedną częścią). Ten sam tekst w tej samej wielkości = ta sama bryła użyta wiele razy.
# ---------------------------------------------------------------------------
GRUBOSC_LITER_MM = 0.8
PODKRESLENIE = (-0.16, 0.06)    # pasek pod literami: od / do (× wysokość litery względem linii pisma)
_podpisy_wp = {}
_szer = {}
_licznik = [0]


def szerokosc_napisu(tekst, wysokosc_mm):
    s = wysokosc_mm / (_upm * 0.73)
    return sum(_litera(ch)[1] for ch in tekst) * s


def _podpis_wp(tekst, wysokosc_mm):
    klucz = (tekst, wysokosc_mm)
    if klucz in _podpisy_wp:
        return _podpisy_wp[klucz]
    s = wysokosc_mm / (_upm * 0.73)
    x, bryla = 0.0, None
    for ch in tekst:
        kontury, przesuw = _litera(ch)
        for obrys, otwory in kontury:
            f = cq.Face.makeFromWires(_wire(obrys, s, x, 0), [_wire(o, s, x, 0) for o in otwory])
            b = cq.Solid.extrudeLinear(f, cq.Vector(0, 0, GRUBOSC_LITER_MM))
            bryla = b if bryla is None else bryla.fuse(b)
        x += przesuw * s
    pasek = cq.Solid.makeBox(x, (PODKRESLENIE[1] - PODKRESLENIE[0]) * wysokosc_mm, GRUBOSC_LITER_MM,
                             cq.Vector(0, PODKRESLENIE[0] * wysokosc_mm, 0))
    bryla = pasek if bryla is None else bryla.fuse(pasek)
    bryla = bryla.clean()
    if len(bryla.Solids()) > 1:                      # coś się nie połączyło (np. kropka nad literą) — zostaje złożona bryła
        bryla = cq.Compound.makeCompound(bryla.Solids())
    _podpisy_wp[klucz] = cq.Workplane().add(bryla)
    _szer[klucz] = x
    return _podpisy_wp[klucz]


def napis_litery(assy, tekst, wysokosc_mm, x, y, z, kolor, nazwa, wysrodkuj=False):
    """dodaje podpis (jedna część) do złożenia; (x, y) = lewy koniec linii pisma (albo środek, gdy wysrodkuj)"""
    _licznik[0] += 1
    wp = _podpis_wp(tekst, wysokosc_mm)
    if wysrodkuj:
        x -= _szer[(tekst, wysokosc_mm)] / 2
    assy.add(wp, name=ascii_nazwa(f"Podpis {nazwa}: {tekst} #{_licznik[0]}"), loc=cq.Location((x, y, z)), color=cq.Color(*kolor))


# nazwy części w STEP bez polskich liter (czytniki STEP różnie odczytują znaki spoza ASCII)
_PL = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ—·×", "acelnoszzACELNOSZZ-.x")


def ascii_nazwa(t):
    return t.translate(_PL).encode("ascii", "replace").decode("ascii")
