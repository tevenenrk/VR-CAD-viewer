// Test geometrii elementów Montażu (bez przeglądarki): node test/montaz_test.mjs
import * as THREE from 'three';
import { zbuduj, MONTAZ, kluczDoSruby } from '../montaz.js';

let ok = 0, zle = 0;
const check = (nazwa, war, info = '') => { if (war) { ok++; console.log('  OK  ', nazwa); } else { zle++; console.log('  BŁĄD', nazwa, info); } };
const ramka = (g) => { g.computeBoundingBox(); const b = g.boundingBox, s = b.getSize(new THREE.Vector3()); return { min: b.min, max: b.max, s }; };
const blisko = (a, b, tol = 0.15) => Math.abs(a - b) <= tol;

// wszystkie kombinacje śrub budują się, wymiary zgodne z tabelami
let ile = 0, bledy = [];
for (const norma of Object.keys(MONTAZ.NORMY)) for (const d of MONTAZ.ROZMIARY) for (const L of MONTAZ.DLUGOSCI) {
  const e = zbuduj({ typ: 'sruba', norma, d, L });
  const r = ramka(e.geo);
  ile++;
  if (!(e.geo.attributes.position.count > 30 && e.geo.groups.length >= 1)) bledy.push(`${norma} M${d}x${L} pusta`);
  if (norma === 'DIN7991') { if (!blisko(r.s.y, L)) bledy.push(`${norma} M${d}x${L}: długość ${r.s.y}`); }
  else {
    const k = norma === 'DIN933' ? MONTAZ.DIN933[d][1] : MONTAZ[norma][d][1];
    if (!blisko(r.min.y, -L) || !blisko(r.max.y, k)) bledy.push(`${norma} M${d}x${L}: y ${r.min.y}..${r.max.y}`);
  }
}
check(`śruby: ${ile} kombinacji (4 normy × M3–M14 × 10–80) — wymiary zgodne`, ile === 256 && !bledy.length, bledy.slice(0, 5).join('; '));
const s912 = zbuduj({ typ: 'sruba', norma: 'DIN912', d: 8, L: 40 }), r912 = ramka(s912.geo);
check('DIN 912 M8x40: łeb Ø13, trzpień 40, nazwa z imbusem 6', blisko(r912.s.x, 13, 0.1) && blisko(r912.s.y, 48) && s912.nazwa === 'DIN 912 M8x40 - imbus 6', `${r912.s.toArray()} ${s912.nazwa}`);
const s933 = ramka(zbuduj({ typ: 'sruba', norma: 'DIN933', d: 10, L: 50 }).geo);
check('DIN 933 M10: łeb na klucz 17 (szerokość między ścianami 17)', blisko(Math.min(s933.s.x, s933.s.z), 17, 0.05), s933.s.toArray());
check('klucze do śrub: DIN 933 M14 = 22, DIN 7984 M10 = imbus 7, DIN 7991 M14 = imbus 10',
      kluczDoSruby('DIN933', 14).rozmiar === 22 && kluczDoSruby('DIN7984', 10).rozmiar === 7 && kluczDoSruby('DIN7991', 14).rozmiar === 10);
const im = ramka(zbuduj({ typ: 'imbus', s: 6 }).geo);
check('klucz imbusowy 6: ramiona 90 × 32 mm', blisko(im.s.y, 90, 0.5) && blisko(im.s.x, 32, 0.5), im.s.toArray());
const kp = zbuduj({ typ: 'klucz', sw: 13 }), rkp = ramka(kp.geo);
check('klucz płasko-oczkowy 13: długość ok. 200 mm, grubość 7 mm', rkp.s.y > 180 && rkp.s.y < 230 && blisko(rkp.s.z, 0.35 * 13 + 2.5, 0.01), rkp.s.toArray());
const w = zbuduj({ typ: 'wkretak', id: 'ph2' }), rw = ramka(w.geo);
check('wkrętak PH2 × 100: dwa kolory (rękojeść, trzonek), grot 100 mm pod rękojeścią', w.kolory.length === 2 && blisko(rw.min.y, -100, 0.3) && w.geo.groups.some((g) => g.materialIndex === 1), rw.min.y);
for (let i = 0; i < MONTAZ.SZCZYPCE.length; i++) {
  const e = zbuduj({ typ: 'szczypce', i }), r = ramka(e.geo);
  check(`szczypce „${MONTAZ.SZCZYPCE[i][0]}”: długość ${Math.round(r.s.y)} mm`, r.s.y > 150 && r.s.y < 270 && e.kolory.length === 3, r.s.toArray());
}
console.log(`\nWYNIK: ${ok}/${ok + zle} OK`);
process.exit(zle ? 1 : 0);
