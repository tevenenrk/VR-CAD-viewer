// Test matematyki manekina (bez przeglądarki): node test/manekin_test.mjs
import * as THREE from 'three';
import { Manekin, POZY_NOG, MANEKIN, DlonSledzona, STAWY_DLONI } from '../manekin.js';

let ok = 0, zle = 0;
const check = (nazwa, war, info = '') => { if (war) { ok++; console.log('  OK  ', nazwa); } else { zle++; console.log('  BŁĄD', nazwa, info); } };
const sw = (o) => o.getWorldPosition(new THREE.Vector3());
const r3 = (v) => v.toArray().map((x) => Math.round(x * 1000) / 1000);

const scena = new THREE.Group();
const m = new Manekin({ wzrost: 1.75 });
scena.add(m.root);
m.root.updateMatrixWorld(true);
const oko = sw(m.oko);
check('oczy stojąc ≈ 0,936 × wzrost', Math.abs(oko.y - 0.936 * 1.75) < 0.03, r3(oko));
check('oczy z przodu głowy (−Z)', oko.z < 0, r3(oko));
const kostkaP = sw(m.k.kostkaP);
check('stoi: kostka nad podłogą (0,039 × wzrost)', Math.abs(kostkaP.y - 0.039 * 1.75) < 0.01, r3(kostkaP));
check('prawa ręka po stronie +X', sw(m.k.nadgarstekP).x > 0.1 && sw(m.k.nadgarstekL).x < -0.1);

for (const nazwa of Object.keys(POZY_NOG)) {
  m.ustawNogi(nazwa);
  m.root.updateMatrixWorld(true);
  let blad = 0;
  for (const S of ['L', 'P']) blad = Math.max(blad, sw(m.k['kostka' + S]).distanceTo(m.cele['stopa' + S].p));
  const kolanoP = sw(m.k.kolanoP), biodroP = sw(m.k.biodroP);
  // kolano z przodu linii biodro–kostka (zgina się tylko do przodu)
  const k = sw(m.k.kostkaP), os = k.clone().sub(biodroP).normalize();
  const wys = kolanoP.clone().sub(biodroP); wys.addScaledVector(os, -wys.dot(os));
  check(`pozycja „${nazwa}”: stopy na miejscu (błąd ${(blad * 1000).toFixed(1)} mm), kolano do przodu`, blad < 0.012 && (wys.length() < 0.01 || wys.z < 0), `kolano ${r3(kolanoP)}`);
}
m.ustawNogi('stoi');

// ręka: cel osiągalny → nadgarstek w celu; łokieć w tył
const cel = new THREE.Vector3(0.25, 1.2, -0.35);
m.cele.rekaP = { p: cel.clone(), q: new THREE.Quaternion() };
m.rozwiaz(); m.root.updateMatrixWorld(true);
check('IK ręki: nadgarstek w celu', sw(m.k.nadgarstekP).distanceTo(cel) < 0.005, r3(sw(m.k.nadgarstekP)));
const bark = sw(m.k.barkP), lok = sw(m.k.lokiecP);
check('łokieć z tyłu / z boku, nie z przodu dłoni', lok.z > cel.z + 0.05, r3(lok));
check('długości członów zachowane', Math.abs(bark.distanceTo(lok) - 0.186 * 1.75) < 1e-3 && Math.abs(lok.distanceTo(sw(m.k.nadgarstekP)) - 0.146 * 1.75) < 1e-3);
// cel za daleko → ręka wyprostowana w jego stronę
m.cele.rekaP = { p: new THREE.Vector3(2, 1.4, -1), q: null };
m.rozwiaz(); m.root.updateMatrixWorld(true);
const dl = sw(m.k.barkP).distanceTo(sw(m.k.nadgarstekP));
check('cel poza zasięgiem: ręka prawie prosta', dl > 0.99 * (0.186 + 0.146) * 1.75, dl.toFixed(3));
m.ustawRece('gora'); m.root.updateMatrixWorld(true);
check('ręce do góry: dłonie nad głową', sw(m.k.nadgarstekL).y > sw(m.k.glowa).y && sw(m.k.nadgarstekP).y > sw(m.k.glowa).y);
m.ustawRece('przod'); m.root.updateMatrixWorld(true);
check('ręce przed sobą: dłonie z przodu', sw(m.k.nadgarstekP).z < -0.25);
m.ustawRece('luzno');

// ograniczenie głowy: obrót o 170° → najwyżej 80°
m.cele.glowa = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), THREE.MathUtils.degToRad(170));
m.rozwiaz(); m.root.updateMatrixWorld(true);
const f = new THREE.Vector3(0, 0, -1).applyQuaternion(m.k.glowa.getWorldQuaternion(new THREE.Quaternion()));
const kat = THREE.MathUtils.radToDeg(Math.atan2(-f.x, -f.z));
check('głowa obraca się najwyżej ~80°', Math.abs(kat) <= MANEKIN.LIMIT_GLOWY_DEG.obrot + 1, kat.toFixed(1));
m.cele.glowa.identity(); m.rozwiaz();

// uchwyt: przeciągnięcie dłoni o 10 cm w górę
m.root.updateMatrixWorld(true);
const u = m.uchwytPrzy(m.pozycjaUchwytu('rekaL'), 0.05);
check('uchwyt dłoni znaleziony', u && u.id === 'rekaL', JSON.stringify(u));
const ch = m.chwyc('rekaL'), p0 = sw(m.k.nadgarstekL);
m.przeciagnij(ch, new THREE.Matrix4().makeTranslation(0, 0.1, 0)); m.root.updateMatrixWorld(true);
check('przeciągnięcie dłoni: nadgarstek +10 cm', Math.abs(sw(m.k.nadgarstekL).y - p0.y - 0.1) < 0.005, r3(sw(m.k.nadgarstekL)));
const chM = m.chwyc('miednica');
m.przeciagnij(chM, new THREE.Matrix4().makeTranslation(1, 0.3, 0)); m.root.updateMatrixWorld(true);
check('miednica przesuwa całego manekina', Math.abs(m.root.position.x - 1) < 1e-6 && Math.abs(m.root.position.y - 0.3) < 1e-6);

// stan → kopia
const k2 = m.kopia();
k2.root.updateMatrixWorld(true);
check('kopia ma tę samą pozę', sw(k2.k.nadgarstekL).distanceTo(sw(m.k.nadgarstekL)) < 1e-6);

// wcielenie: oko w miejscu gogli, ręka do kontrolera, kroki
const w = new Manekin({ wzrost: 1.75 });
scena.add(w.root); w.root.updateMatrixWorld(true);
w.zacznijWcielenie();
const qG = new THREE.Quaternion();
const reka = { p: new THREE.Vector3(0.25, 1.1, -0.4), q: new THREE.Quaternion() };
for (let i = 0; i < 30; i++) w.wcielenieKrok({ oko: { p: new THREE.Vector3(0, 1.64, -0.045), q: qG }, rece: { L: null, P: reka }, palce: { L: 0, P: 1 } }, 1 / 60);
w.root.updateMatrixWorld(true);
check('wcielenie: oko manekina w miejscu gogli', sw(w.oko).distanceTo(new THREE.Vector3(0, 1.64, -0.045)) < 0.04, r3(sw(w.oko)));
check('wcielenie: prawa dłoń w kontrolerze', sw(w.k.nadgarstekP).distanceTo(reka.p) < 0.01, r3(sw(w.k.nadgarstekP)));
check('wcielenie: głowa schowana', !w.glowaGrupa.visible);
// przejście 1 m do przodu: stopy muszą pójść za ciałem
for (let i = 0; i < 240; i++) {
  const z = -0.045 - Math.min(1, i / 120);
  w.wcielenieKrok({ oko: { p: new THREE.Vector3(0, 1.64, z), q: qG }, rece: { L: null, P: null } }, 1 / 60);
}
w.root.updateMatrixWorld(true);
const st = (sw(w.k.kostkaL).z + sw(w.k.kostkaP).z) / 2;
check('wcielenie: po przejściu 1 m stopy poszły za ciałem', Math.abs(st - (-1.0)) < 0.2, st.toFixed(3));
// przykuc: oko 0,7 m niżej → kolana zgięte, stopy na podłodze
for (let i = 0; i < 60; i++) w.wcielenieKrok({ oko: { p: new THREE.Vector3(0, 1.0, -1.045), q: qG }, rece: { L: null, P: null } }, 1 / 60);
w.root.updateMatrixWorld(true);
check('wcielenie: przysiad — stopy na podłodze, oko nisko', sw(w.k.kostkaL).y < 0.1 && Math.abs(sw(w.oko).y - 1.0) < 0.06, `${r3(sw(w.k.kostkaL))} oko ${r3(sw(w.oko))}`);
// ręka „zostaje”: po odłożeniu dłoni cel ręki nie zmienia się względem ciała
for (let i = 0; i < 10; i++) w.wcielenieKrok({ oko: { p: new THREE.Vector3(0, 1.0, -1.045), q: qG }, rece: { L: null, P: { p: new THREE.Vector3(0.3, 0.7, -1.3), q: new THREE.Quaternion() } } }, 1 / 60);
w.root.updateMatrixWorld(true);
const przed = w.root.worldToLocal(sw(w.k.nadgarstekP).clone ? w.k.nadgarstekP.getWorldPosition(new THREE.Vector3()) : null);
for (let i = 0; i < 20; i++) w.wcielenieKrok({ oko: { p: new THREE.Vector3(0, 1.0, -1.045), q: qG }, rece: { L: null, P: { zostaw: true } } }, 1 / 60);
w.root.updateMatrixWorld(true);
const po = w.root.worldToLocal(w.k.nadgarstekP.getWorldPosition(new THREE.Vector3()));
check('wcielenie: ręka „zostaje” w ostatniej pozycji względem ciała', po.distanceTo(przed) < 0.005, `${r3(przed)} → ${r3(po)}`);
const pk = w.punktyKolizji();
check('punkty kolizji od pasa w górę (ramiona, łokcie, przedramiona, tułów, głowa)', pk.length === 9 && pk.every((x) => x.r > 0.01 && x.p.y > 0.3), pk.map((x) => x.id).join(','));
w.zakonczWcielenie();
check('po wcieleniu głowa widoczna', w.glowaGrupa.visible);

// dłoń śledzona: sztuczne stawy (dłoń otwarta / szczypanie / pięść)
const zrobDlon = (fn) => {
  const joints = {};
  for (const n of STAWY_DLONI) { const o = new THREE.Object3D(); o.visible = true; o.jointRadius = 0.008; o.position.copy(fn(n)); o.updateMatrixWorld(true); joints[n] = o; }
  return { joints };
};
const PALCE_X = { thumb: -0.075, 'index-finger': -0.02, 'middle-finger': 0, 'ring-finger': 0.02, 'pinky-finger': 0.04 };
const otwarta = (n) => {
  if (n === 'wrist') return new THREE.Vector3(0, 1, 0);
  const f = Object.keys(PALCE_X).find((k) => n.startsWith(k)), i = ['metacarpal', 'phalanx-proximal', 'phalanx-intermediate', 'phalanx-distal', 'tip'].findIndex((c) => n.endsWith(c));
  return new THREE.Vector3(PALCE_X[f], 1, -0.03 - 0.025 * i);
};
const dO = zrobDlon(otwarta);
const gO = DlonSledzona.gest(dO);
check('dłoń otwarta: brak szczypania i pięści', gO.szczypanie > 0.04 && gO.piesc > 0.075, JSON.stringify({ s: gO.szczypanie, p: gO.piesc }));
const dS = zrobDlon((n) => (n === 'thumb-tip' ? otwarta('index-finger-tip').add(new THREE.Vector3(0.005, 0, 0)) : otwarta(n)));
check('szczypanie wykryte', DlonSledzona.gest(dS).szczypanie < 0.025);
const dP = zrobDlon((n) => (n.endsWith('tip') && !n.startsWith('thumb') ? new THREE.Vector3(PALCE_X[Object.keys(PALCE_X).find((k) => n.startsWith(k))], 0.99, -0.04) : otwarta(n)));
check('pięść wykryta', DlonSledzona.gest(dP).piesc < 0.06, DlonSledzona.gest(dP).piesc.toFixed(3));
const ds = new DlonSledzona();
check('dłoń śledzona rysuje się ze stawów', ds.aktualizuj(dO) && ds.root.visible && ds.kosci.length >= 20);
check('brak dłoni → schowana', !ds.aktualizuj(null) && !ds.root.visible);

console.log(`\nWYNIK: ${ok}/${ok + zle} OK`);
process.exit(zle ? 1 : 0);
