// ============================================================================
// MONTAŻ — konfigurator uproszczonych elementów standardowych i narzędzi (prawdziwe wymiary, mm)
// - śruby: DIN 933 (łeb sześciokątny), DIN 912 (łeb walcowy z gniazdem), DIN 7984 (łeb niski z gniazdem), DIN 7991 (łeb stożkowy),
//   M3–M14, długość 10–80 mm; gwint uproszczony do gładkiego walca o średnicy nominalnej,
// - narzędzia: klucze imbusowe DIN 911, klucze płasko-oczkowe, wkrętaki płaskie i krzyżowe PH, szczypce,
// - zbuduj(def) → { geo (jedna geometria, grupy = kolory), kolory, nazwa, opis }; geometria w milimetrach.
// Układ elementu: śruby i wkrętaki — oś w pionie (Y), łeb / rękojeść u góry, płaszczyzna pod łbem w y = 0;
// klucze płaskie i szczypce leżą w płaszczyźnie XY (grubość w Z).
// ============================================================================
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// ---------------------------------------------------------------------------
// KONFIGURACJA (wartości z tabel DIN)
// ---------------------------------------------------------------------------
export const MONTAZ = {
  ROZMIARY: [3, 4, 5, 6, 8, 10, 12, 14],
  DLUGOSCI: [10, 20, 30, 40, 50, 60, 70, 80],
  NORMY: {
    DIN933: { nazwa: 'DIN 933', opis: 'łeb sześciokątny', klucz: 'klucz' },
    DIN912: { nazwa: 'DIN 912', opis: 'łeb walcowy, gniazdo sześciokątne', klucz: 'imbus' },
    DIN7984: { nazwa: 'DIN 7984', opis: 'łeb walcowy niski, gniazdo sześciokątne', klucz: 'imbus' },
    DIN7991: { nazwa: 'DIN 7991', opis: 'łeb stożkowy, gniazdo sześciokątne', klucz: 'imbus' },
  },
  // DIN 933: SW (klucz), k (wysokość łba) — wartości DIN (M10 = 17, M12 = 19, M14 = 22)
  DIN933: { 3: [5.5, 2], 4: [7, 2.8], 5: [8, 3.5], 6: [10, 4], 8: [13, 5.3], 10: [17, 6.4], 12: [19, 7.5], 14: [22, 8.8] },
  // DIN 912 / DIN 7984: dk (średnica łba), k (wysokość łba), s (imbus), t (głębokość gniazda)
  DIN912: { 3: [5.5, 3, 2.5, 1.3], 4: [7, 4, 3, 2], 5: [8.5, 5, 4, 2.5], 6: [10, 6, 5, 3], 8: [13, 8, 6, 4], 10: [16, 10, 8, 5], 12: [18, 12, 10, 6], 14: [21, 14, 12, 7] },
  DIN7984: { 3: [5.5, 2, 2, 1.2], 4: [7, 2.8, 2.5, 1.7], 5: [8.5, 3.5, 3, 2.1], 6: [10, 4, 4, 2.4], 8: [13, 5, 5, 3], 10: [16, 6, 7, 3.6], 12: [18, 7, 8, 4.2], 14: [21, 8, 10, 4.8] },
  // DIN 7991: dk, s (imbus); długość L razem z łbem, łeb stożkowy 90°
  DIN7991: { 3: [6, 2], 4: [8, 2.5], 5: [10, 3], 6: [12, 4], 8: [16, 5], 10: [20, 6], 12: [24, 8], 14: [27, 10] },
  // DIN 911: klucze imbusowe — s: [długie ramię, krótkie ramię]
  DIN911: { 2: [50, 16], 2.5: [56, 18], 3: [63, 20], 4: [70, 25], 5: [80, 28], 6: [90, 32], 7: [95, 34], 8: [100, 36], 10: [112, 40], 12: [125, 45] },
  KLUCZE_PLASKIE: [5.5, 7, 8, 10, 13, 17, 19, 22],
  WKRETAKI: [ // [id, nazwa, rodzaj, rozmiar (szerokość ostrza albo PH), średnica trzonka, długość trzonka]
    ['p3', 'płaski 3 × 80', 'plaski', 3, 3, 80], ['p4', 'płaski 4 × 100', 'plaski', 4, 4, 100], ['p5.5', 'płaski 5,5 × 125', 'plaski', 5.5, 5, 125],
    ['p6.5', 'płaski 6,5 × 150', 'plaski', 6.5, 6, 150], ['p8', 'płaski 8 × 175', 'plaski', 8, 7, 175],
    ['ph0', 'krzyżowy PH0 × 60', 'ph', 0, 3, 60], ['ph1', 'krzyżowy PH1 × 80', 'ph', 1, 4.5, 80], ['ph2', 'krzyżowy PH2 × 100', 'ph', 2, 6, 100], ['ph3', 'krzyżowy PH3 × 150', 'ph', 3, 8, 150],
  ],
  SZCZYPCE: [ // [nazwa, kolor rękojeści, obrys głowy (szczęki w +Y, oś w 0,0), długość rękojeści]
    ['Kombinerki 180', 'czerwony', [[-11, 0], [-12, 20], [-9, 40], [-4, 48], [4, 48], [9, 40], [12, 20], [11, 0], [9, -14], [-9, -14]], 130],
    ['Szczypce półokrągłe 200', 'niebieski', [[-9, 0], [-8, 25], [-4, 60], [-1.5, 80], [1.5, 80], [4, 60], [8, 25], [9, 0], [8, -14], [-8, -14]], 120],
    ['Szczypce boczne 160', 'czerwony', [[-12, 0], [-12, 14], [0, 32], [12, 14], [12, 0], [9, -12], [-9, -12]], 128],
    ['Obcęgi 200', 'stal', [[-16, 0], [-20, 12], [-16, 26], [-6, 32], [6, 32], [16, 26], [20, 12], [16, 0], [8, -12], [-8, -12]], 168],
    ['Szczypce nastawne 250', 'niebieski', [[-12, 0], [-14, 20], [-6, 60], [8, 62], [14, 48], [10, 20], [12, 0], [8, -14], [-8, -14]], 186],
  ],
  KOLORY: { ocynk: '#cfd4db', czern: '#2b2b30', stal: '#9ea4ae', chrom: '#c9ced8', gniazdo: '#111114', czerwony: '#c8231c', niebieski: '#2160c8' },
  SEGMENTY: 32,                 // gładkość walców
};

const cos30 = Math.cos(Math.PI / 6);
const fmt = (v) => String(v).replace('.', ',');
const V2 = THREE.Vector2;

// wspólna postać geometrii: bez indeksów i UV (do łączenia); płaskie ściany = normalne liczone na nowo
function przygotuj(g, plaskie = false) {
  let w = g.index ? g.toNonIndexed() : g;
  w.deleteAttribute('uv');
  if (plaskie || !w.attributes.normal) w.computeVertexNormals();
  return w;
}
function polacz(czesci) {                       // czesci: [[geometria, indeks koloru], ...] → jedna geometria z grupami
  const geo = mergeGeometries(czesci.map(([g]) => g), true);
  geo.groups.forEach((gr, i) => { gr.materialIndex = czesci[i][1]; });
  geo.computeBoundingBox(); geo.computeBoundingSphere();
  return geo;
}
const graniastoslup6 = (s, h) => przygotuj(new THREE.CylinderGeometry(s / 2 / cos30, s / 2 / cos30, h, 6), true);   // sześciokąt o rozmiarze „pod klucz” s
const walec = (r, h, seg = MONTAZ.SEGMENTY) => przygotuj(new THREE.CylinderGeometry(r, r, h, seg));
function szesciokat(s, cx = 0, cy = 0) {
  const R = s / 2 / cos30, p = new THREE.Path();
  for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; i ? p.lineTo(cx + R * Math.cos(a), cy + R * Math.sin(a)) : p.moveTo(cx + R * Math.cos(a), cy + R * Math.sin(a)); }
  p.closePath();
  return p;
}
// kształt 2D wyciągnięty w górę (+Y) od y0 na wysokość h
function wyciagnijWGore(ksztalt, y0, h) {
  const g = new THREE.ExtrudeGeometry(ksztalt, { depth: h, bevelEnabled: false, curveSegments: MONTAZ.SEGMENTY });
  g.rotateX(-Math.PI / 2); g.translate(0, y0, 0);
  return przygotuj(g);
}
// kształt 2D w płaszczyźnie XY wyciągnięty na grubość g (wyśrodkowany w Z)
function plyta(ksztalt, g) {
  const geo = new THREE.ExtrudeGeometry(ksztalt, { depth: g, bevelEnabled: false, curveSegments: MONTAZ.SEGMENTY });
  geo.translate(0, 0, -g / 2);
  return przygotuj(geo);
}

// ---------------------------------------------------------------------------
// ŚRUBY: płaszczyzna pod łbem w y = 0, trzpień w dół (−Y)
// ---------------------------------------------------------------------------
function trzpien(d, L, yGora = 0) {
  const r = d / 2, c = Math.min(0.1 * d + 0.2, 1.2);
  const g = new THREE.LatheGeometry([new V2(0, -L), new V2(r - c, -L), new V2(r, -L + c), new V2(r, yGora), new V2(0, yGora)], MONTAZ.SEGMENTY);
  return przygotuj(g);
}

export function kluczDoSruby(norma, d) {
  if (norma === 'DIN933') return { rodzaj: 'klucz', rozmiar: MONTAZ.DIN933[d][0] };
  const t = MONTAZ[norma][d];
  return { rodzaj: 'imbus', rozmiar: norma === 'DIN7991' ? t[1] : t[2] };
}

function sruba(norma, d, L) {
  const kl = kluczDoSruby(norma, d);
  let czesci, leb;
  if (norma === 'DIN933') {
    const [sw, k] = MONTAZ.DIN933[d];
    const g = graniastoslup6(sw, k); g.translate(0, k / 2, 0);
    czesci = [[g, 0], [trzpien(d, L), 0]];
    leb = `łeb sześciokątny ${fmt(sw)} × ${fmt(k)} mm`;
  } else if (norma === 'DIN912' || norma === 'DIN7984') {
    const [dk, k, s, t] = MONTAZ[norma][d];
    const ks = new THREE.Shape(); ks.absarc(0, 0, dk / 2, 0, Math.PI * 2, false);
    ks.holes.push(szesciokat(s));
    const dol = walec(dk / 2, k - t); dol.translate(0, (k - t) / 2, 0);
    czesci = [[dol, 0], [wyciagnijWGore(ks, k - t, t), 0], [trzpien(d, L), 0]];
    leb = `łeb Ø${fmt(dk)} × ${fmt(k)} mm`;
  } else {                                      // DIN 7991: stożek 90°, L razem z łbem; gniazdo jako ciemny sześciokąt
    const [dk, s] = MONTAZ.DIN7991[d];
    const kg = (dk - d) / 2, r = d / 2, c = Math.min(0.1 * d + 0.2, 1.2);
    const g = new THREE.LatheGeometry([new V2(0, -(L - kg)), new V2(r - c, -(L - kg)), new V2(r, -(L - kg) + c), new V2(r, 0), new V2(dk / 2, kg), new V2(0, kg)], MONTAZ.SEGMENTY);
    const gn = new THREE.ShapeGeometry(new THREE.Shape(szesciokat(s).getPoints()));
    gn.rotateX(-Math.PI / 2); gn.translate(0, kg + 0.05, 0);
    czesci = [[przygotuj(g), 0], [przygotuj(gn), 1]];
    leb = `łeb stożkowy Ø${fmt(dk)} mm (L z łbem)`;
  }
  const N = MONTAZ.NORMY[norma];
  return { geo: polacz(czesci), kolory: [norma === 'DIN933' ? MONTAZ.KOLORY.ocynk : MONTAZ.KOLORY.czern, MONTAZ.KOLORY.gniazdo],
           nazwa: `${N.nazwa} M${d}x${L} - ${kl.rodzaj} ${fmt(kl.rozmiar)}`,
           opis: `${N.nazwa} M${d} × ${L} — ${N.opis}; ${kl.rodzaj} ${fmt(kl.rozmiar)} mm; ${leb}` };
}

// ---------------------------------------------------------------------------
// NARZĘDZIA
// ---------------------------------------------------------------------------
function imbus(s) {
  const [dl, kr] = MONTAZ.DIN911[s];
  const R = s / 2 / cos30;
  const a = graniastoslup6(s, dl); a.translate(0, -dl / 2 + R, 0);
  const b = graniastoslup6(s, kr); b.rotateZ(Math.PI / 2); b.translate(kr / 2 - R, 0, 0);
  return { geo: polacz([[a, 0], [b, 0]]), kolory: [MONTAZ.KOLORY.czern], nazwa: `Klucz imbusowy ${fmt(s)} (DIN 911)`,
           opis: `Klucz imbusowy ${fmt(s)} mm (DIN 911), ramiona ${dl} × ${kr} mm` };
}

function kluczPlaski(sw) {
  const L = 9.5 * sw + 50, g = 0.35 * sw + 2.5, ro = 0.85 * sw + 3, rp = 1.05 * sw + 3;
  const oczko = new THREE.Shape(); oczko.absarc(0, 0, ro, 0, Math.PI * 2, false); oczko.holes.push(szesciokat(sw));
  const raczka = new THREE.Shape(), w = 0.55 * sw + 5;
  raczka.moveTo(-w / 2, -ro * 0.7); raczka.lineTo(w / 2, -ro * 0.7); raczka.lineTo(w / 2, -L + rp * 0.7); raczka.lineTo(-w / 2, -L + rp * 0.7); raczka.closePath();
  // część płaska: koło z wycięciem (szczęki) pochylonym o 15° w dół
  const th = -Math.PI / 2 + THREE.MathUtils.degToRad(15), u = new V2(Math.cos(th), Math.sin(th)), v = new V2(-u.y, u.x);
  const h = Math.sqrt(rp * rp - (sw / 2) ** 2), b = Math.atan2(sw / 2, h);
  const cy = -L, P = (s, t) => new V2(u.x * s + v.x * t, cy + u.y * s + v.y * t);
  const pl = new THREE.Shape();
  const e1 = P(h, sw / 2);
  pl.moveTo(e1.x, e1.y);
  pl.absarc(0, cy, rp, th + b, th - b + Math.PI * 2, false);
  const i2 = P(-0.2 * sw, -sw / 2), i1 = P(-0.2 * sw, sw / 2);
  pl.lineTo(i2.x, i2.y); pl.lineTo(i1.x, i1.y); pl.closePath();
  return { geo: polacz([[plyta(oczko, g), 0], [plyta(raczka, g), 0], [plyta(pl, g), 0]]), kolory: [MONTAZ.KOLORY.chrom],
           nazwa: `Klucz plasko-oczkowy ${fmt(sw)}`, opis: `Klucz płasko-oczkowy ${fmt(sw)} mm, długość ok. ${Math.round(L + ro + rp)} mm` };
}

function wkretak(id) {
  const [, nazwa, rodzaj, rozmiar, dt, dl] = MONTAZ.WKRETAKI.find((w) => w[0] === id) || MONTAZ.WKRETAKI[2];
  const rh = Math.max(12, 7 + dt * 1.3), hl = 80 + dt * 4, r = dt / 2;
  const rek = przygotuj(new THREE.LatheGeometry([new V2(0, -6), new V2(rh * 0.7, -6), new V2(rh * 0.7, 0), new V2(rh, 5), new V2(rh, hl - rh * 0.55),
                                                 new V2(rh * 0.82, hl - rh * 0.15), new V2(rh * 0.45, hl), new V2(0, hl)], MONTAZ.SEGMENTY));
  const czesci = [[rek, 0]];
  if (rodzaj === 'plaski') {
    const t = walec(r, dl - 16); t.translate(0, -6 - (dl - 16) / 2, 0);
    const k = new THREE.BoxGeometry(rozmiar, 10, dt, 1, 1, 1);
    const pos = k.attributes.position, tb = Math.max(0.5, 0.16 * rozmiar);
    for (let i = 0; i < pos.count; i++) if (pos.getY(i) < 0) pos.setZ(i, pos.getZ(i) * tb / dt);
    k.translate(0, -(dl - 5), 0);
    czesci.push([t, 1], [przygotuj(k, true), 1]);
  } else {
    const dg = 1.4 * dt;
    const t = walec(r, dl - dg - 6); t.translate(0, -6 - (dl - dg - 6) / 2, 0);
    const st = przygotuj(new THREE.CylinderGeometry(r, 0.25, dg, 8), true); st.translate(0, -(dl - dg / 2), 0);
    czesci.push([t, 1], [st, 1]);
  }
  return { geo: polacz(czesci), kolory: [rodzaj === 'plaski' ? MONTAZ.KOLORY.czerwony : MONTAZ.KOLORY.niebieski, MONTAZ.KOLORY.stal],
           nazwa: `Wkretak ${nazwa.replace('ł', 'l').replace('ż', 'z')}`, opis: `Wkrętak ${nazwa} mm (rękojeść Ø${Math.round(2 * rh)} × ${Math.round(hl)} mm)` };
}

function szczypce(i) {
  const [nazwa, kolor, obrys, dlRek] = MONTAZ.SZCZYPCE[i] || MONTAZ.SZCZYPCE[0];
  const g = 11;
  const ks = (pkt) => { const s = new THREE.Shape(); pkt.forEach(([x, y], k) => (k ? s.lineTo(x, y) : s.moveTo(x, y))); s.closePath(); return s; };
  const lewa = [[-9, -10], [-2, -12], [-10, -dlRek], [-27, -dlRek + 4]];
  const nit = walec(5, g + 2, 20); nit.rotateX(Math.PI / 2);
  const czesci = [[plyta(ks(obrys), g), 0], [plyta(ks(lewa), g), 1], [plyta(ks(lewa.map(([x, y]) => [-x, y])), g), 1], [nit, 2]];
  return { geo: polacz(czesci), kolory: [MONTAZ.KOLORY.stal, MONTAZ.KOLORY[kolor] || MONTAZ.KOLORY.stal, MONTAZ.KOLORY.chrom],
           nazwa: nazwa.replace('ę', 'e').replace('ó', 'o').replace('ł', 'l'), opis: `${nazwa} mm` };
}

// def: { typ: 'sruba', norma, d, L } | { typ: 'imbus', s } | { typ: 'klucz', sw } | { typ: 'wkretak', id } | { typ: 'szczypce', i }
export function zbuduj(def) {
  if (def.typ === 'sruba') return sruba(def.norma, def.d, def.L);
  if (def.typ === 'imbus') return imbus(def.s);
  if (def.typ === 'klucz') return kluczPlaski(def.sw);
  if (def.typ === 'wkretak') return wkretak(def.id);
  return szczypce(def.i);
}
