// ============================================================================
// MANEKIN — postać człowieka z ruchomymi stawami (jak drewniany manekin plastyczny)
// - proporcje ciała liczone od wzrostu (centyle 5 / 50 / 95),
// - ustawianie: ciągniesz dłoń / stopę, a łokieć / kolano układają się same (kinematyka odwrotna, IK),
//   kolano i łokieć zginają się tylko w jedną stronę, głowa i tułów mają ograniczony zakres,
// - gotowe pozycje nóg (stoi, krok, siedzi, klęczy, przyklęk, kuca) i rąk (luźno, przed sobą, do góry),
// - wcielenie: głowa = gogle, ręce = kontrolery albo Twoje dłonie (śledzenie dłoni), nogi stawiają kroki same,
// - DlonSledzona: Twoja dłoń z kamer gogli narysowana jak dłoń manekina (kapsuły i przeguby).
// Układ manekina: Y w górę, przód = −Z (tak jak patrzy kamera), prawa ręka po stronie +X. Jednostki: metry.
// ============================================================================
import * as THREE from 'three';

// ---------------------------------------------------------------------------
// KONFIGURACJA
// ---------------------------------------------------------------------------
export const MANEKIN = {
  CENTYLE: { 5: 1.63, 50: 1.75, 95: 1.87 },  // wzrost (m) — mężczyźni, Europa, przybliżenie
  KOLOR: 0xd8b48a,                // „drewno”
  KOLOR_STAWOW: 0x8f6b48,
  KOLOR_NOSA: 0x6b4c32,
  KOLOR_UCHWYTU: 0x35c8ff,        // znacznik uchwytu pod kontrolerem
  KOLOR_TRZYMANY: 0xff8a1f,
  UCHWYT_R: 0.022,                // promień znacznika uchwytu (× wzrost)
  MIN_KAT_ZGIECIA_DEG: 28,        // łokieć / kolano nie zegnie się bardziej (kąt wewnętrzny)
  LIMIT_GLOWY_DEG: { obrot: 80, pochylenie: 60, przechyl: 35 },
  LIMIT_TULOWIA_DEG: 80,          // pochylenie tułowia od pionu
  LIMIT_NADGARSTKA_DEG: 100,
  LIMIT_KOSTKI_DEG: 170,          // stopa w klęku leży płasko za kolanem
  ZGIECIE_PALCOW_DEG: [62, 80, 58],   // pięść: zgięcie trzech członów palca
  // wcielenie
  KROK_PROG: 0.10,                // stopa przestawia się, gdy odjedzie dalej niż tyle (× wzrost) od miejsca pod biodrem
  KROK_KAT_DEG: 40,               // … albo gdy ciało obróci się o tyle
  KROK_CZAS_S: 0.28,
  KROK_WYSOKOSC: 0.035,           // uniesienie stopy w kroku (× wzrost)
  OBROT_CIALA_PROG_DEG: 35,       // ciało nadąża za głową, gdy obróci ją bardziej niż tyle
  OBROT_CIALA_TEMPO: 1.2,         // … i powoli dociąga resztę (1/s)
};

// Proporcje ciała jako ułamek wzrostu (Drillis i Contini, zaokrąglone)
const P = {
  miednicaY: 0.53, biodroX: 0.052, udo: 0.245, golen: 0.246, kostkaY: 0.039,
  stopaDl: 0.152, stopaPieta: 0.035, stopaSzer: 0.055,
  ledzwie: 0.07, klatka: 0.12, szyja: 0.098, glowa: 0.052, oczyY: 0.066, oczyZ: 0.045,
  barkX: 0.13, barkY: 0.08, ramie: 0.186, przedramie: 0.146,
  rUdo: 0.034, rGolen: 0.026, rRamie: 0.022, rPrzedramie: 0.018, rSzyja: 0.022,
};

// Pozycje nóg: miednica (x, y, z) i stopy [x, y, z, obrót stopy wokół X w stopniach] — wszystko × wzrost, w układzie manekina
export const POZY_NOG = {
  stoi:     { nazwa: 'Stoi',     miednica: [0, 0.525, 0],    L: [-0.06, 0.039, 0.005, 0],     P: [0.06, 0.039, 0.005, 0] },
  krok:     { nazwa: 'Krok',     miednica: [0, 0.512, 0],    L: [-0.06, 0.039, -0.15, 0],     P: [0.06, 0.055, 0.13, -22] },
  siedzi:   { nazwa: 'Siedzi',   miednica: [0, 0.30, 0.04],  L: [-0.075, 0.039, -0.235, 0],   P: [0.075, 0.039, -0.235, 0] },
  kleczy:   { nazwa: 'Klęczy',   miednica: [0, 0.29, 0],     L: [-0.065, 0.045, 0.235, -160], P: [0.065, 0.045, 0.235, -160] },
  przyklek: { nazwa: 'Przyklęk', miednica: [0, 0.30, 0.02],  L: [-0.065, 0.039, -0.21, 0],    P: [0.065, 0.045, 0.235, -160] },
  kuca:     { nazwa: 'Kuca',     miednica: [0, 0.21, 0.07],  L: [-0.085, 0.039, -0.03, 0],    P: [0.085, 0.039, -0.03, 0], tulow: -35 },
};
export const POZY_RAK = { luzno: 'Luźno', przod: 'Przed sobą', gora: 'Do góry' };
const NOGI_CHODZACE = new Set(['stoi', 'krok']);     // przy wcieleniu: stopy stawiają kroki same

const _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3(), _v3 = new THREE.Vector3(), _v4 = new THREE.Vector3();
const _q1 = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
const _m1 = new THREE.Matrix4(), _m2 = new THREE.Matrix4(), _s = new THREE.Vector3();
const OS_X = new THREE.Vector3(1, 0, 0), OS_Y = new THREE.Vector3(0, 1, 0), OS_Z = new THREE.Vector3(0, 0, 1);
const rad = THREE.MathUtils.degToRad;
const qX = (deg) => new THREE.Quaternion().setFromAxisAngle(OS_X, rad(deg));

// obrót ograniczony do kąta (stopnie)
function ogranicz(q, maxDeg) {
  const kat = 2 * Math.acos(Math.min(1, Math.abs(q.w)));
  const max = rad(maxDeg);
  if (kat > max) { const c = q.clone(); q.identity().slerp(c, max / kat); }
  return q;
}
// tylko obrót wokół pionu (zachowuje kierunek „przodu”)
function tylkoOdchylenie(q) {
  const f = new THREE.Vector3(0, 0, -1).applyQuaternion(q); f.y = 0;
  if (f.lengthSq() < 1e-8) return new THREE.Quaternion();
  return new THREE.Quaternion().setFromAxisAngle(OS_Y, Math.atan2(-f.x, -f.z));
}
const katOdchylenia = (q) => { const f = new THREE.Vector3(0, 0, -1).applyQuaternion(q); return Math.atan2(-f.x, -f.z); };
const zawin = (a) => Math.atan2(Math.sin(a), Math.cos(a));

let licznik = 0;

// ============================================================================
export class Manekin {
  constructor({ wzrost = MANEKIN.CENTYLE[50], nazwa } = {}) {
    this.H = wzrost;
    this.nazwa = nazwa || `Manekin ${++licznik}`;
    this.nogi = 'stoi';
    this.rece = 'luzno';
    this.palce = { L: 0.15, P: 0.15 };
    this.pozycje = [];                       // zapamiętane pozycje [{ nazwa, stan }]
    this.wcielony = false;
    this.root = new THREE.Group();
    this.root.name = this.nazwa;
    this.root.userData.manekin = this;
    this.mat = new THREE.MeshStandardMaterial({ color: MANEKIN.KOLOR, roughness: 0.62, metalness: 0.05 });
    this.matStaw = new THREE.MeshStandardMaterial({ color: MANEKIN.KOLOR_STAWOW, roughness: 0.5, metalness: 0.1 });
    this.zbuduj();
    this.cele = { miednica: { p: new THREE.Vector3(), q: new THREE.Quaternion() }, tulow: new THREE.Quaternion(), glowa: new THREE.Quaternion(),
                  rekaL: null, rekaP: null, stopaL: null, stopaP: null };
    this.ustawNogi('stoi');
  }

  // --------------------------------------------------------------------------
  // Budowa: kości (węzły) i bryłki
  // --------------------------------------------------------------------------
  zbuduj() {
    const H = this.H, k = {};
    const wezel = (nazwa, rodzic, x, y, z) => { const o = new THREE.Object3D(); o.name = nazwa; o.position.set(x * H, y * H, z * H); rodzic.add(o); k[nazwa] = o; return o; };
    const bryla = (geo, rodzic, x = 0, y = 0, z = 0, mat = this.mat) => { const m = new THREE.Mesh(geo, mat); m.position.set(x * H, y * H, z * H); m.castShadow = true; rodzic.add(m); return m; };
    const elipsoida = (rx, ry, rz, rodzic, x, y, z) => { const m = bryla(new THREE.SphereGeometry(1, 24, 16), rodzic, x, y, z); m.scale.set(rx * H, ry * H, rz * H); return m; };
    const kapsula = (r, dl, rodzic) => {                    // segment kończyny od węzła w dół (−Y)
      const m = bryla(new THREE.CapsuleGeometry(r * H, Math.max(0.001, (dl - 2.2 * r) * H), 6, 14), rodzic, 0, -dl / 2, 0);
      return m;
    };
    const staw = (r, rodzic) => bryla(new THREE.SphereGeometry(r * H, 16, 12), rodzic, 0, 0, 0, this.matStaw);

    const miednica = wezel('miednica', this.root, 0, P.miednicaY, 0);
    elipsoida(0.085, 0.05, 0.058, miednica, 0, 0.012, 0);
    const ledzwie = wezel('ledzwie', miednica, 0, P.ledzwie, 0);
    staw(0.035, ledzwie);
    elipsoida(0.068, 0.058, 0.047, ledzwie, 0, 0.05, 0);
    const klatka = wezel('klatka', ledzwie, 0, P.klatka, 0);
    elipsoida(0.1, 0.088, 0.062, klatka, 0, 0.045, 0);
    const szyja = wezel('szyja', klatka, 0, P.szyja, 0);
    this.szyjaMesh = bryla(new THREE.CapsuleGeometry(P.rSzyja * H, P.glowa * H, 6, 12), szyja, 0, P.glowa / 2, 0);
    const glowa = wezel('glowa', szyja, 0, P.glowa, 0);
    this.glowaGrupa = new THREE.Group(); glowa.add(this.glowaGrupa);
    elipsoida(0.055, 0.068, 0.062, this.glowaGrupa, 0, 0.06, -0.008);
    const nos = bryla(new THREE.ConeGeometry(0.012 * H, 0.03 * H, 10), this.glowaGrupa, 0, 0.058, -0.075, new THREE.MeshStandardMaterial({ color: MANEKIN.KOLOR_NOSA }));
    nos.rotation.x = -Math.PI / 2;                          // nos pokazuje, gdzie manekin patrzy
    this.oko = wezel('oko', glowa, 0, P.oczyY, -P.oczyZ);

    for (const [S, s] of [['L', -1], ['P', 1]]) {
      // ręka: bark → łokieć → nadgarstek → dłoń
      const bark = wezel('bark' + S, klatka, s * P.barkX, P.barkY, 0);
      staw(0.03, bark);
      kapsula(P.rRamie, P.ramie, bark);
      const lokiec = wezel('lokiec' + S, bark, 0, -P.ramie, 0);
      staw(0.021, lokiec);
      kapsula(P.rPrzedramie, P.przedramie, lokiec);
      const nadg = wezel('nadgarstek' + S, lokiec, 0, -P.przedramie, 0);
      staw(0.016, nadg);
      this.zbudujDlon(S, s, nadg);
      // noga: biodro → kolano → kostka → stopa
      const biodro = wezel('biodro' + S, miednica, s * P.biodroX, 0, 0);
      staw(0.04, biodro);
      kapsula(P.rUdo, P.udo, biodro);
      const kolano = wezel('kolano' + S, biodro, 0, -P.udo, 0);
      staw(0.03, kolano);
      kapsula(P.rGolen, P.golen, kolano);
      const kostka = wezel('kostka' + S, kolano, 0, -P.golen, 0);
      staw(0.022, kostka);
      bryla(new THREE.BoxGeometry(P.stopaSzer * H, P.kostkaY * H * 0.9, P.stopaDl * H), kostka, 0, -P.kostkaY * 0.5, P.stopaPieta - P.stopaDl / 2);
    }
    this.k = k;
    // uchwyty (do chwytania gripem) i ich znaczniki
    this.uchwytyDef = {
      rekaL: { kosc: 'nadgarstekL', off: [0, -0.04, 0] }, rekaP: { kosc: 'nadgarstekP', off: [0, -0.04, 0] },
      stopaL: { kosc: 'kostkaL', off: [0, -0.01, -0.04] }, stopaP: { kosc: 'kostkaP', off: [0, -0.01, -0.04] },
      miednica: { kosc: 'miednica', off: [0, 0.01, 0] }, tulow: { kosc: 'klatka', off: [0, 0.06, -0.03] }, glowa: { kosc: 'glowa', off: [0, 0.07, 0] },
    };
    this.znacznik = new THREE.Mesh(new THREE.SphereGeometry(MANEKIN.UCHWYT_R * H, 16, 12),
      new THREE.MeshBasicMaterial({ color: MANEKIN.KOLOR_UCHWYTU, transparent: true, opacity: 0.55, depthTest: false, toneMapped: false }));
    this.znacznik.renderOrder = 6;
    this.znacznik.visible = false;
    this.root.add(this.znacznik);
  }

  // Dłoń: śródręcze + 4 palce po 3 człony + kciuk. Prawa dłoń wnętrzem do −X, lewa do +X (ręce opuszczone, dłonie do ud)
  zbudujDlon(S, s, nadg) {
    const H = this.H;
    const g = new THREE.Group(); g.name = 'dlon' + S; nadg.add(g);
    const srodreczne = new THREE.Mesh(new THREE.BoxGeometry(0.022 * H, 0.056 * H, 0.05 * H), this.mat);
    srodreczne.position.set(0, -0.032 * H, 0); g.add(srodreczne);
    const palce = [];
    const zPalcow = [-0.018, -0.006, 0.006, 0.018], dlPalcow = [1, 1.08, 1.0, 0.8];
    zPalcow.forEach((z, i) => {
      let rodzic = g; const czlony = [];
      [0.026, 0.016, 0.013].forEach((dl, j) => {
        const o = new THREE.Object3D();
        o.position.set(0, j === 0 ? -0.06 * H : -[0.026, 0.016, 0.013][j - 1] * dlPalcow[i] * H, j === 0 ? z * H : 0);
        rodzic.add(o);
        const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.0055 * H, Math.max(0.001, (dl * dlPalcow[i] - 0.011) * H), 4, 8), this.mat);
        m.position.y = -dl * dlPalcow[i] * H / 2; o.add(m);
        czlony.push(o); rodzic = o;
      });
      palce.push(czlony);
    });
    // kciuk: od nasady śródręcza, w stronę przodu i wnętrza dłoni
    const kciuk = []; let rodzic = g;
    const baza = new THREE.Object3D(); baza.position.set(-s * 0.006 * H, -0.012 * H, -0.024 * H); g.add(baza);
    baza.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), new THREE.Vector3(-s * 0.45, -0.6, -0.65).normalize());
    rodzic = baza;
    [0.024, 0.02].forEach((dl, j) => {
      const o = new THREE.Object3D(); o.position.set(0, j === 0 ? 0 : -0.024 * H, 0); rodzic.add(o);
      const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.0065 * H, Math.max(0.001, (dl - 0.013) * H), 4, 8), this.mat);
      m.position.y = -dl * H / 2; o.add(m);
      kciuk.push(o); rodzic = o;
    });
    (this.dlonie ||= {})[S] = { grupa: g, palce, kciuk, strona: s };
  }

  // --------------------------------------------------------------------------
  // Pozycje gotowe
  // --------------------------------------------------------------------------
  ustawNogi(nazwa) {
    const p = POZY_NOG[nazwa] || POZY_NOG.stoi, H = this.H;
    this.nogi = POZY_NOG[nazwa] ? nazwa : 'stoi';
    this.cele.miednica.p.set(p.miednica[0] * H, p.miednica[1] * H, p.miednica[2] * H);
    this.cele.miednica.q.identity();
    for (const S of ['L', 'P']) {
      const f = p[S];
      this.cele['stopa' + S] = { p: new THREE.Vector3(f[0] * H, f[1] * H, f[2] * H), q: qX(f[3]) };
    }
    this.cele.tulow = qX(p.tulow || 0);
    this.cele.glowa.identity();
    this.rozwiaz();
    if (this.rece !== 'luzno') this.ustawRece(this.rece);
  }

  ustawRece(nazwa) {
    this.rece = POZY_RAK[nazwa] ? nazwa : 'luzno';
    if (this.rece === 'luzno') { this.cele.rekaL = this.cele.rekaP = null; this.rozwiaz(); return; }
    const H = this.H;
    this.rozwiaz();
    const kq = new THREE.Quaternion(); this.wUkladzie(this.k.klatka, _v1, kq);
    for (const [S, s] of [['L', -1], ['P', 1]]) {
      const bark = this.wUkladzie(this.k['bark' + S], new THREE.Vector3());
      const off = this.rece === 'przod' ? new THREE.Vector3(-s * 0.03 * H, -0.12 * H, -0.3 * H) : new THREE.Vector3(s * 0.04 * H, 0.31 * H, -0.03 * H);
      const q = kq.clone().multiply(this.rece === 'przod' ? qX(90) : qX(180));
      this.cele['reka' + S] = { p: bark.add(off.applyQuaternion(kq)), q };
    }
    this.rozwiaz();
  }

  // --------------------------------------------------------------------------
  // Układ manekina (root): położenie i obrót węzła względem root (bez skali świata)
  // --------------------------------------------------------------------------
  wUkladzie(obj, poz, kwat) {
    _m1.copy(this.root.matrixWorld).invert();
    _m2.multiplyMatrices(_m1, obj.matrixWorld);
    _m2.decompose(poz || _v4, kwat || _q2, _s);
    return poz;
  }

  // kość (−Y wzdłuż segmentu) w kierunku dir; ref wyznacza płaszczyznę zgięcia (Z kości), znak −1 = odwrotnie (kolano)
  ustawKierunek(kosc, dir, ref, znak) {
    const y = _v1.copy(dir).negate().normalize();
    const z = _v2.copy(ref).addScaledVector(y, -ref.dot(y));
    if (z.lengthSq() < 1e-10) z.copy(Math.abs(y.z) < 0.9 ? OS_Z : OS_X).addScaledVector(y, -(Math.abs(y.z) < 0.9 ? y.z : y.x));
    z.normalize().multiplyScalar(znak);
    const x = _v3.crossVectors(y, z);
    _m1.makeBasis(x, y, z);
    const qCel = new THREE.Quaternion().setFromRotationMatrix(_m1);
    const qRodzic = new THREE.Quaternion(); this.wUkladzie(kosc.parent, _v4, qRodzic);
    kosc.quaternion.copy(qRodzic.invert().multiply(qCel));
    kosc.updateMatrixWorld(true);
  }

  // IK dwóch członów (ramię + przedramię albo udo + goleń)
  dwaCzlony(gora, dol, koniec, cel, pol, znak) {
    const A = this.wUkladzie(gora, new THREE.Vector3());
    const a = dol.position.length(), b = koniec.position.length();
    const d = cel.clone().sub(A);
    const minK = rad(MANEKIN.MIN_KAT_ZGIECIA_DEG);
    const dMin = Math.sqrt(a * a + b * b - 2 * a * b * Math.cos(minK));
    const dist = THREE.MathUtils.clamp(d.length(), dMin, (a + b) * 0.9995);
    const t = d.lengthSq() > 1e-12 ? d.normalize() : new THREE.Vector3(0, -1, 0);
    const cosA = THREE.MathUtils.clamp((a * a + dist * dist - b * b) / (2 * a * dist), -1, 1), sinA = Math.sqrt(1 - cosA * cosA);
    const p = pol.clone().addScaledVector(t, -pol.dot(t));
    if (p.lengthSq() < 1e-10) p.copy(Math.abs(t.z) < 0.9 ? OS_Z : OS_X).addScaledVector(t, -(Math.abs(t.z) < 0.9 ? t.z : t.x));
    p.normalize();
    const kier = t.clone().multiplyScalar(cosA).addScaledVector(p, sinA);
    this.ustawKierunek(gora, kier, p, znak);
    const E = A.clone().addScaledVector(kier, a), T = A.clone().addScaledVector(t, dist);
    this.ustawKierunek(dol, T.sub(E), p, znak);
  }

  // obrót końcówki (dłoni / stopy) w układzie manekina, z ograniczeniem względem poprzedniego członu
  ustawObrot(kosc, q, limitDeg) {
    const qRodzic = new THREE.Quaternion(); this.wUkladzie(kosc.parent, _v4, qRodzic);
    kosc.quaternion.copy(ogranicz(qRodzic.invert().multiply(q), limitDeg));
    kosc.updateMatrixWorld(true);
  }

  // --------------------------------------------------------------------------
  // Rozwiązanie pozy: cele → obroty stawów
  // --------------------------------------------------------------------------
  rozwiaz() {
    const k = this.k, c = this.cele;
    k.miednica.position.copy(c.miednica.p);
    k.miednica.quaternion.copy(c.miednica.q);
    // tułów: połowa zgięcia w lędźwiach, połowa w klatce
    const tul = ogranicz(c.tulow.clone(), MANEKIN.LIMIT_TULOWIA_DEG);
    const wzgl = c.miednica.q.clone().invert().multiply(tul);
    k.ledzwie.quaternion.identity().slerp(wzgl, 0.5);
    k.klatka.quaternion.copy(k.ledzwie.quaternion);
    this.root.updateMatrixWorld(true);
    // głowa (cel w układzie manekina) z ograniczeniami; 30 % obrotu bierze szyja
    const qK = new THREE.Quaternion(); this.wUkladzie(k.klatka, _v4, qK);
    const rel = qK.invert().multiply(c.glowa);
    const e = new THREE.Euler().setFromQuaternion(rel, 'YXZ'), L = MANEKIN.LIMIT_GLOWY_DEG;
    e.y = THREE.MathUtils.clamp(e.y, -rad(L.obrot), rad(L.obrot));
    e.x = THREE.MathUtils.clamp(e.x, -rad(L.pochylenie), rad(L.pochylenie));
    e.z = THREE.MathUtils.clamp(e.z, -rad(L.przechyl), rad(L.przechyl));
    rel.setFromEuler(e);
    k.szyja.quaternion.identity().slerp(rel, 0.3);
    k.glowa.quaternion.copy(k.szyja.quaternion.clone().invert().multiply(rel));
    k.szyja.updateMatrixWorld(true);
    // ręce
    for (const [S, s] of [['L', -1], ['P', 1]]) {
      const cel = c['reka' + S];
      if (!cel) {
        k['bark' + S].quaternion.setFromAxisAngle(OS_Z, s * rad(6));
        k['lokiec' + S].quaternion.setFromAxisAngle(OS_X, rad(12));
        k['nadgarstek' + S].quaternion.identity();
        k['bark' + S].updateMatrixWorld(true);
        continue;
      }
      // łokieć: w tył i na zewnątrz; gdy dłoń nad barkiem — bardziej na zewnątrz i w dół
      const bark = this.wUkladzie(k['bark' + S], new THREE.Vector3());
      const qK2 = new THREE.Quaternion(); this.wUkladzie(k.klatka, _v4, qK2);
      const wys = THREE.MathUtils.clamp((cel.p.y - bark.y) / (0.25 * this.H) + 0.3, 0, 1);
      const pol = new THREE.Vector3(s * (0.45 + 0.8 * wys), -0.3 - 0.4 * wys, 1 - 0.7 * wys).applyQuaternion(qK2);
      this.dwaCzlony(k['bark' + S], k['lokiec' + S], k['nadgarstek' + S], cel.p, pol, 1);
      if (cel.q) this.ustawObrot(k['nadgarstek' + S], cel.q, MANEKIN.LIMIT_NADGARSTKA_DEG);
    }
    // nogi: kolano do przodu (przód miednicy) i lekko na zewnątrz
    for (const [S, s] of [['L', -1], ['P', 1]]) {
      const cel = c['stopa' + S];
      if (!cel) continue;
      const pol = new THREE.Vector3(s * 0.12, 0, -1).applyQuaternion(c.miednica.q);
      this.dwaCzlony(k['biodro' + S], k['kolano' + S], k['kostka' + S], cel.p, pol, -1);
      this.ustawObrot(k['kostka' + S], cel.q, MANEKIN.LIMIT_KOSTKI_DEG);
    }
    this.ustawPalce();
  }

  ustawPalce() {
    const Z = MANEKIN.ZGIECIE_PALCOW_DEG;
    for (const S of ['L', 'P']) {
      const d = this.dlonie[S], v = THREE.MathUtils.clamp(this.palce[S], 0, 1);
      d.palce.forEach((czlony) => czlony.forEach((o, j) => o.quaternion.setFromAxisAngle(OS_Z, -d.strona * rad(Z[j]) * v)));
      d.kciuk.forEach((o, j) => o.quaternion.setFromAxisAngle(OS_X, rad(j === 0 ? 25 : 35) * v));
    }
  }

  // --------------------------------------------------------------------------
  // Uchwyty (grip): dłonie, stopy, miednica (cały manekin), tułów, głowa
  // --------------------------------------------------------------------------
  pozycjaUchwytu(id, cel = new THREE.Vector3()) {
    const u = this.uchwytyDef[id];
    return this.k[u.kosc].localToWorld(cel.set(u.off[0] * this.H, u.off[1] * this.H, u.off[2] * this.H));
  }

  // najbliższy uchwyt w promieniu r (metry świata); null = żaden
  uchwytPrzy(pSwiat, r) {
    if (!this.root.visible || this.wcielony) return null;
    this.root.updateMatrixWorld(true);
    let best = null, bestD = r;
    for (const id of Object.keys(this.uchwytyDef)) {
      const d = this.pozycjaUchwytu(id, _v1).distanceTo(pSwiat);
      if (d < bestD) { bestD = d; best = id; }
    }
    return best ? { id: best, d: bestD } : null;
  }

  pokazUchwyt(id, trzymany) {
    if (!id) { this.znacznik.visible = false; return; }
    this.root.updateMatrixWorld(true);
    this.znacznik.position.copy(this.root.worldToLocal(this.pozycjaUchwytu(id, _v1)));
    this.znacznik.material.color.setHex(trzymany ? MANEKIN.KOLOR_TRZYMANY : MANEKIN.KOLOR_UCHWYTU);
    this.znacznik.visible = true;
  }

  // początek chwytu: macierz uchwytu w świecie (punkt odniesienia dla ruchu ręki)
  chwyc(id) {
    this.root.updateMatrixWorld(true);
    const u = this.uchwytyDef[id];
    if (id === 'rekaL' || id === 'rekaP') {           // dłoń bez celu → cel z obecnego ułożenia
      const S = id.slice(-1);
      if (!this.cele[id]) { const q = new THREE.Quaternion(); const p = this.wUkladzie(this.k['nadgarstek' + S], new THREE.Vector3(), q); this.cele[id] = { p, q }; }
      this.rece = 'wlasne';
    }
    const kosc = id === 'miednica' ? this.root : this.k[u.kosc];
    return { id, w0: kosc.matrixWorld.clone(), stan0: this.stan(), punkt0: this.pozycjaUchwytu(id, new THREE.Vector3()) };
  }

  // ruch uchwytu: D = przekształcenie w świecie od chwili chwycenia
  przeciagnij(ch, D) {
    const id = ch.id, nowy = new THREE.Matrix4().multiplyMatrices(D, ch.w0);
    if (id === 'miednica') {                          // cały manekin: przesunięcie + obrót tylko wokół pionu
      const rodzicInv = new THREE.Matrix4().copy(this.root.parent.matrixWorld).invert();
      const lok = rodzicInv.multiply(nowy), p = new THREE.Vector3(), q = new THREE.Quaternion();
      lok.decompose(p, q, _s);
      this.root.position.copy(p);
      this.root.quaternion.copy(tylkoOdchylenie(q));
      this.root.updateMatrixWorld(true);
      return;
    }
    const rootInv = new THREE.Matrix4().copy(this.root.matrixWorld).invert();
    const lok = rootInv.multiply(nowy), p = new THREE.Vector3(), q = new THREE.Quaternion();
    lok.decompose(p, q, _s);
    if (id.startsWith('reka') || id.startsWith('stopa')) this.cele[id] = { p, q };
    else if (id === 'tulow') {                        // kierunek tułowia: od lędźwi do przeciągniętego punktu
      const pk = ch.punkt0.clone().applyMatrix4(D);
      const l = this.wUkladzie(this.k.ledzwie, new THREE.Vector3());
      const dir = this.root.worldToLocal(pk).sub(l).normalize();
      this.cele.tulow = new THREE.Quaternion().setFromUnitVectors(OS_Y, dir);
    } else if (id === 'glowa') this.cele.glowa = q;
    this.rozwiaz();
  }

  // --------------------------------------------------------------------------
  // Stan (do cofania, zapamiętanych pozycji i przyszłego adnotacje.json)
  // --------------------------------------------------------------------------
  stan() {
    const cel = (c) => (c ? { p: c.p.toArray(), q: c.q ? c.q.toArray() : null } : null);
    return { nazwa: this.nazwa, wzrost: this.H, nogi: this.nogi, rece: this.rece, palce: { ...this.palce },
             poz: this.root.position.toArray(), obr: this.root.quaternion.toArray(), widoczny: this.root.visible,
             cele: { miednica: cel(this.cele.miednica), tulow: this.cele.tulow.toArray(), glowa: this.cele.glowa.toArray(),
                     rekaL: cel(this.cele.rekaL), rekaP: cel(this.cele.rekaP), stopaL: cel(this.cele.stopaL), stopaP: cel(this.cele.stopaP) } };
  }

  ustawStan(s, zPozycja = true) {
    const cel = (c) => (c ? { p: new THREE.Vector3().fromArray(c.p), q: c.q ? new THREE.Quaternion().fromArray(c.q) : new THREE.Quaternion() } : null);
    this.nogi = s.nogi; this.rece = s.rece; this.palce = { ...s.palce };
    if (zPozycja) { this.root.position.fromArray(s.poz); this.root.quaternion.fromArray(s.obr); }
    if (s.widoczny !== undefined) this.root.visible = s.widoczny;
    this.cele = { miednica: cel(s.cele.miednica), tulow: new THREE.Quaternion().fromArray(s.cele.tulow), glowa: new THREE.Quaternion().fromArray(s.cele.glowa),
                  rekaL: cel(s.cele.rekaL), rekaP: cel(s.cele.rekaP), stopaL: cel(s.cele.stopaL), stopaP: cel(s.cele.stopaP) };
    this.root.updateMatrixWorld(true);
    this.rozwiaz();
  }

  toJSON() { return this.stan(); }

  kopia(nazwa) {
    const m = new Manekin({ wzrost: this.H, nazwa });
    m.ustawStan(this.stan());
    m.nazwa = nazwa || this.nazwa + ' (kopia)'; m.root.name = m.nazwa;
    return m;
  }

  // oko w układzie rodzica manekina
  pozycjaOka(cel = new THREE.Vector3()) {
    this.root.updateMatrixWorld(true);
    const w = this.oko.getWorldPosition(cel);
    return this.root.parent ? this.root.parent.worldToLocal(w) : w;
  }
  wysokoscOczuStojac() { return (P.miednicaY + P.ledzwie + P.klatka + P.szyja + P.glowa + P.oczyY) * this.H; }

  // --------------------------------------------------------------------------
  // WCIELENIE: manekin porusza się za goglami i rękami
  // --------------------------------------------------------------------------
  zacznijWcielenie() {
    this.wcielony = true;
    this.znacznik.visible = false;
    this.glowaGrupa.visible = false; this.szyjaMesh.visible = false;   // własna głowa nie zasłania widoku
    this._yaw = katOdchylenia(this.root.quaternion);
    this._stopy = ['L', 'P'].map((S) => {
      const p = this.root.parent.worldToLocal(this.k['kostka' + S].getWorldPosition(new THREE.Vector3()));
      return { p, q: tylkoOdchylenie(this.root.quaternion), krok: null };
    });
  }

  zakonczWcielenie() {
    this.wcielony = false;
    this.glowaGrupa.visible = true; this.szyjaMesh.visible = true;
    this.pokazDlon('L', true); this.pokazDlon('P', true);
  }

  pokazDlon(S, wl) { this.dlonie[S].grupa.visible = wl; }

  // dane (układ rodzica manekina, metry): oko {p, q}, rece {L: {p, q} | {zostaw: true} | null, P}, palce {L, P}
  wcielenieKrok(dane, dt) {
    const H = this.H;
    const oko = dane.oko.p, qG = dane.oko.q;
    // obrót ciała: nadąża za głową
    const yawG = katOdchylenia(qG);
    let roz = zawin(yawG - this._yaw);
    const prog = rad(MANEKIN.OBROT_CIALA_PROG_DEG);
    if (Math.abs(roz) > prog) { this._yaw += Math.sign(roz) * (Math.abs(roz) - prog); roz = Math.sign(roz) * prog; }
    this._yaw += roz * Math.min(1, dt * MANEKIN.OBROT_CIALA_TEMPO);
    const qYaw = new THREE.Quaternion().setFromAxisAngle(OS_Y, this._yaw), qYawInv = qYaw.clone().invert();
    // staw głowy i podstawa szyi
    const glowaJ = oko.clone().sub(new THREE.Vector3(0, P.oczyY * H, -P.oczyZ * H).applyQuaternion(qG));
    const qPol = qYaw.clone().slerp(qG, 0.5);
    const szyjaB = glowaJ.clone().sub(new THREE.Vector3(0, P.glowa * H, 0).applyQuaternion(qPol));
    // miednica pod szyją; tułów pochyla się, gdy miednica nie może zejść niżej
    const tulowDl = (P.ledzwie + P.klatka + P.szyja) * H;
    const podloga = this.root.position.y;
    const chodzi = NOGI_CHODZACE.has(this.nogi);
    const poza = POZY_NOG[this.nogi] || POZY_NOG.stoi;
    const tyl = new THREE.Vector3(0, 0, 1).applyQuaternion(qYaw);
    let pel = szyjaB.clone().sub(new THREE.Vector3(0, tulowDl, 0)).addScaledVector(tyl, 0.01 * H);
    const minY = podloga + (chodzi ? 0.2 : poza.miednica[1]) * H, maxY = podloga + (chodzi ? 0.525 : poza.miednica[1]) * H;
    pel.y = THREE.MathUtils.clamp(pel.y, minY, maxY);
    // szyja niżej, niż sięga pionowy tułów → tułów pochyla się do przodu (miednica cofa się w poziomie)
    const dy = szyjaB.y - pel.y;
    if (dy < tulowDl) {
      const poziom = Math.sqrt(Math.max(0, tulowDl * tulowDl - Math.max(0, dy) * dy));
      pel.x = szyjaB.x + tyl.x * poziom; pel.z = szyjaB.z + tyl.z * poziom;
    }
    const t = szyjaB.clone().sub(pel).normalize();
    // root manekina: na podłodze, obrócony z ciałem
    const pelOff = chodzi ? new THREE.Vector3() : new THREE.Vector3(poza.miednica[0] * H, 0, poza.miednica[2] * H).applyQuaternion(qYaw);
    this.root.position.set(pel.x - pelOff.x, podloga, pel.z - pelOff.z);
    this.root.quaternion.copy(qYaw);
    this.root.updateMatrixWorld(true);
    const doRoot = (v) => v.clone().sub(this.root.position).applyQuaternion(qYawInv);
    if (chodzi) this.cele.miednica.p.copy(doRoot(pel));
    else this.cele.miednica.p.set(poza.miednica[0] * H, poza.miednica[1] * H, poza.miednica[2] * H);
    this.cele.miednica.q.identity();
    this.cele.tulow = new THREE.Quaternion().setFromUnitVectors(OS_Y, t.clone().applyQuaternion(qYawInv));
    this.cele.glowa = qYawInv.clone().multiply(qG);
    // stopy: stoją w miejscu, przestawiają się, gdy ciało odjedzie albo się obróci
    if (chodzi) {
      const prawo = new THREE.Vector3(1, 0, 0).applyQuaternion(qYaw);
      const idealne = [-1, 1].map((s) => new THREE.Vector3(pel.x, podloga + P.kostkaY * H, pel.z).addScaledVector(prawo, s * 0.06 * H));
      const ktos = this._stopy.some((f) => f.krok);
      let zaczeto = ktos;
      const kolejnosc = [0, 1].sort((a, b) => this._stopy[b].p.distanceTo(idealne[b]) - this._stopy[a].p.distanceTo(idealne[a]));
      for (const i of kolejnosc) {
        const f = this._stopy[i];
        if (f.krok) {
          f.krok.t += dt / MANEKIN.KROK_CZAS_S;
          const s = Math.min(1, f.krok.t);
          f.p.lerpVectors(f.krok.od, f.krok.do, s); f.p.y += Math.sin(Math.PI * s) * MANEKIN.KROK_WYSOKOSC * H;
          f.q.slerpQuaternions(f.krok.qOd, qYaw, s);
          if (s >= 1) f.krok = null;
        } else if (!zaczeto) {
          const daleko = Math.hypot(f.p.x - idealne[i].x, f.p.z - idealne[i].z) > MANEKIN.KROK_PROG * H;
          const obrot = Math.abs(zawin(katOdchylenia(f.q) - this._yaw)) > rad(MANEKIN.KROK_KAT_DEG);
          if (daleko || obrot) { f.krok = { od: f.p.clone(), do: idealne[i].clone(), qOd: f.q.clone(), t: 0 }; zaczeto = true; }
        }
      }
      ['L', 'P'].forEach((S, i) => { this.cele['stopa' + S] = { p: doRoot(this._stopy[i].p), q: qYawInv.clone().multiply(this._stopy[i].q) }; });
    } else {
      for (const S of ['L', 'P']) { const f = poza[S]; this.cele['stopa' + S] = { p: new THREE.Vector3(f[0] * H, f[1] * H, f[2] * H), q: qX(f[3]) }; }
      this._stopy.forEach((f, i) => { f.p.copy(this.root.localToWorld(this.cele['stopa' + ['L', 'P'][i]].p.clone())); if (this.root.parent) this.root.parent.worldToLocal(f.p); f.krok = null; });
    }
    // ręce
    for (const S of ['L', 'P']) {
      const r = dane.rece && dane.rece[S];
      if (r && r.zostaw) continue;                  // ręka zostaje w ostatniej pozycji (względem ciała), np. po odłożeniu dłoni
      this.cele['reka' + S] = r ? { p: doRoot(r.p), q: qYawInv.clone().multiply(r.q) } : null;
      if (dane.palce && dane.palce[S] !== undefined) this.palce[S] = dane.palce[S];
    }
    this.rece = 'wlasne';
    this.rozwiaz();
  }

  // punkty ciała od pasa w górę do sprawdzania kolizji (świat): { id, strona: 'L' | 'P' | null, p, r (m świata) }
  punktyKolizji() {
    this.root.updateMatrixWorld(true);
    const H = this.H, s = this.root.matrixWorld.getMaxScaleOnAxis(), w = (o) => o.getWorldPosition(new THREE.Vector3());
    const pts = [];
    for (const S of ['L', 'P']) {
      const bark = w(this.k['bark' + S]), lok = w(this.k['lokiec' + S]), nadg = w(this.k['nadgarstek' + S]);
      pts.push({ id: 'ramie' + S, strona: S, p: bark.clone().lerp(lok, 0.5), r: P.rRamie * H * s });
      pts.push({ id: 'lokiec' + S, strona: S, p: lok, r: P.rRamie * H * s });
      pts.push({ id: 'przedramie' + S, strona: S, p: lok.clone().lerp(nadg, 0.5), r: P.rPrzedramie * H * s });
    }
    pts.push({ id: 'tulow', strona: null, p: this.k.klatka.localToWorld(new THREE.Vector3(0, 0.045 * H, 0)), r: 0.07 * H * s });
    pts.push({ id: 'brzuch', strona: null, p: this.k.ledzwie.localToWorld(new THREE.Vector3(0, 0.05 * H, 0)), r: 0.05 * H * s });
    pts.push({ id: 'glowa', strona: null, p: this.k.glowa.localToWorld(new THREE.Vector3(0, 0.06 * H, -0.008 * H)), r: 0.058 * H * s });
    return pts;
  }

  dispose() {
    this.root.removeFromParent();
    this.root.traverse((o) => { if (o.geometry) o.geometry.dispose(); });
    this.mat.dispose(); this.matStaw.dispose(); this.znacznik.material.dispose();
  }
}

// ============================================================================
// DŁOŃ ŚLEDZONA: Twoja dłoń (śledzenie dłoni w goglach) narysowana jak dłoń manekina
// hand = obiekt three.js z renderer.xr.getHand(i) (stawy w joints[nazwa])
// ============================================================================
const PALCE = ['thumb', 'index-finger', 'middle-finger', 'ring-finger', 'pinky-finger'];
const CZLONY = { thumb: ['metacarpal', 'phalanx-proximal', 'phalanx-distal', 'tip'],
                 other: ['metacarpal', 'phalanx-proximal', 'phalanx-intermediate', 'phalanx-distal', 'tip'] };
export const STAWY_DLONI = ['wrist', ...PALCE.flatMap((f) => (f === 'thumb' ? CZLONY.thumb : CZLONY.other).map((c) => `${f}-${c}`))];

export class DlonSledzona {
  constructor() {
    this.root = new THREE.Group();
    this.root.name = 'Dłoń śledzona';
    this.root.visible = false;
    this.mat = new THREE.MeshStandardMaterial({ color: MANEKIN.KOLOR, roughness: 0.62, metalness: 0.05 });
    this.matStaw = new THREE.MeshStandardMaterial({ color: MANEKIN.KOLOR_STAWOW, roughness: 0.5, metalness: 0.1 });
    this.kosci = [];
    const cyl = new THREE.CylinderGeometry(1, 1, 1, 10, 1, false);
    const kula = new THREE.SphereGeometry(1, 12, 8);
    for (const f of PALCE) {
      const cz = (f === 'thumb' ? CZLONY.thumb : CZLONY.other).map((c) => `${f}-${c}`);
      const lan = f === 'thumb' ? ['wrist', ...cz] : ['wrist', ...cz.slice(1)];   // palce: od nadgarstka do nasady (śródręcze) i dalej
      for (let i = 0; i < lan.length - 1; i++) {
        const m = new THREE.Mesh(cyl, this.mat); this.root.add(m);
        this.kosci.push({ a: lan[i], b: lan[i + 1], m, dlon: i === 0 && f !== 'thumb' });
      }
    }
    this.stawy = STAWY_DLONI.map((n) => { const m = new THREE.Mesh(kula, this.matStaw); this.root.add(m); return { n, m }; });
  }

  // zwraca true, gdy dłoń jest śledzona (i rysowana)
  aktualizuj(hand) {
    const j = hand && hand.joints;
    const w = j && j.wrist;
    if (!w || !w.visible || !j['index-finger-tip'] || !j['index-finger-tip'].visible) { this.root.visible = false; return false; }
    this.root.visible = true;
    const pos = (n) => j[n].getWorldPosition(new THREE.Vector3());
    for (const k of this.kosci) {
      if (!j[k.a] || !j[k.b]) { k.m.visible = false; continue; }
      const a = pos(k.a), b = pos(k.b), d = b.clone().sub(a), dl = d.length();
      const r = k.dlon ? 0.011 : Math.max(0.0055, (j[k.b].jointRadius || 0.008) * 0.95);
      k.m.visible = dl > 1e-4;
      k.m.position.copy(a).addScaledVector(d, 0.5);
      k.m.quaternion.setFromUnitVectors(OS_Y, d.normalize());
      k.m.scale.set(r, dl, r);
    }
    for (const s of this.stawy) {
      if (!j[s.n]) { s.m.visible = false; continue; }
      s.m.visible = true;
      s.m.position.copy(pos(s.n));
      s.m.scale.setScalar(Math.max(0.006, (j[s.n].jointRadius || 0.008) * 1.05));
    }
    return true;
  }

  // gesty: szczypanie (kciuk–wskazujący) i pięść (czubki palców przy środku dłoni)
  static gest(hand) {
    const j = hand && hand.joints;
    if (!j || !j.wrist || !j.wrist.visible || !j['thumb-tip'] || !j['index-finger-tip']) return null;
    const p = (n) => j[n].getWorldPosition(new THREE.Vector3());
    const kciuk = p('thumb-tip'), wsk = p('index-finger-tip');
    const srodek = p('wrist').lerp(p('middle-finger-phalanx-proximal'), 0.6);
    const piesc = ['index-finger-tip', 'middle-finger-tip', 'ring-finger-tip'].reduce((s, n) => s + p(n).distanceTo(srodek), 0) / 3;
    return { szczypanie: kciuk.distanceTo(wsk), piesc, punktSzczypania: kciuk.clone().lerp(wsk, 0.5), srodekDloni: srodek };
  }
}
