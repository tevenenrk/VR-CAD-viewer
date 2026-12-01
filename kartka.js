// ============================================================================
// KARTKA — szkic 2D na płaszczyźnie w przestrzeni (jak rysik na tablecie)
// - kartka = prostokąt (A3 / A2 / A1) z tłem jak kalka, opcjonalna kratka,
// - warstwy (każda osobne płótno nad kartką): dodaj, wybierz, pokaż / ukryj,
// - rysiki: ołówek (półprzezroczysty, grubość i krycie od nacisku spustu), cienkopis (dokładny), marker, gumka,
// - kreski zapisane wektorowo w metrach kartki (u, v, nacisk) → cofanie, gumka, przyszły zapis do adnotacje.json.
// Układ kartki: środek w (0, 0, 0), u wzdłuż +X, v wzdłuż +Y, przód = +Z (strona rysowania). Jednostki: metry.
// ============================================================================
import * as THREE from 'three';

// ---------------------------------------------------------------------------
// KONFIGURACJA
// ---------------------------------------------------------------------------
export const KARTKA = {
  ROZMIARY: { A3: [0.42, 0.297], A2: [0.594, 0.42], A1: [0.841, 0.594] },   // szerokość × wysokość (m)
  PX_NA_M: 1700,                  // rozdzielczość płótna warstwy (piksele na metr kartki)
  MAX_PX: 1536,                   // większe płótno spowalnia gogle (każda kreska = wysłanie tekstury)
  TLO_KOLOR: '#f3efe2',           // kolor kartki (kalka)
  TLO_KRYCIE: 0.55,
  KRATKA_MM: 10, KRATKA_KOLOR: 'rgba(70, 120, 200, 0.22)', RAMKA_KOLOR: 'rgba(40, 60, 90, 0.6)',
  WARSTWA_ODSTEP_M: 0.0006,       // warstwy leżą tyle nad kartką (jedna nad drugą)
  KOLORY: ['#2b2b2b', '#1f5fbf', '#c62828', '#2e7d32', '#ef6c00', '#6a1b9a', '#ffffff'],
  RYSIKI: {
    olowek:    { nazwa: 'Ołówek',    szerMm: [0.5, 2.2], krycie: [0.10, 0.55] },   // [lekki nacisk, pełny nacisk]
    cienkopis: { nazwa: 'Cienkopis', szerMm: [0.35, 0.8], krycie: [0.9, 1.0] },
    marker:    { nazwa: 'Marker',    szerMm: [3, 7],      krycie: [0.28, 0.45] },
    gumka:     { nazwa: 'Gumka',     promienMm: 9 },
  },
  WARSTWY_NA_START: [{ nazwa: 'Szkic', rysik: 'olowek', kolor: '#2b2b2b' }, { nazwa: 'Dokładny', rysik: 'cienkopis', kolor: '#1f5fbf' }],
  MAX_WARSTW: 4,
  KROK_MM: 0.6,                   // nowy punkt kreski co najmniej tyle od poprzedniego
};

let licznik = 0;
const lerp = THREE.MathUtils.lerp;

export class Kartka {
  constructor({ rozmiar = 'A2', nazwa } = {}) {
    const [w, h] = KARTKA.ROZMIARY[rozmiar] || KARTKA.ROZMIARY.A2;
    this.szer = w; this.wys = h; this.rozmiar = rozmiar;
    this.nazwa = nazwa || `Szkic 2D ${++licznik}`;
    this.pxNaM = Math.min(KARTKA.PX_NA_M, KARTKA.MAX_PX / Math.max(w, h));
    this.W = Math.round(w * this.pxNaM); this.H = Math.round(h * this.pxNaM);
    this.root = new THREE.Group();
    this.root.name = this.nazwa;
    this.root.userData.kartka = this;
    this.tloWidoczne = true; this.kratka = true;
    this.grupa = null;
    // tło (kalka + kratka)
    this.tloCanvas = document.createElement('canvas');
    this.tloCanvas.width = Math.min(1024, this.W); this.tloCanvas.height = Math.round(this.tloCanvas.width * h / w);
    this.tloTex = new THREE.CanvasTexture(this.tloCanvas); this.tloTex.colorSpace = THREE.SRGBColorSpace;
    this.tlo = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ map: this.tloTex, transparent: true, opacity: KARTKA.TLO_KRYCIE, side: THREE.DoubleSide, depthWrite: false, toneMapped: false }));
    this.tlo.renderOrder = 4;
    this.tlo.userData.kartka = this;
    this.root.add(this.tlo);
    this.rysujTlo();
    // kursor rysika (kółko na kartce)
    this.kursor = new THREE.Mesh(new THREE.RingGeometry(0.7, 1, 24),
      new THREE.MeshBasicMaterial({ color: 0x2fd0ff, transparent: true, opacity: 0.9, side: THREE.DoubleSide, depthTest: false, toneMapped: false }));
    this.kursor.renderOrder = 20; this.kursor.visible = false;
    this.root.add(this.kursor);
    this.warstwy = [];
    this.aktywna = 0;
    for (const w0 of KARTKA.WARSTWY_NA_START) this.dodajWarstwe(w0);
    this.aktywna = 0;
    this.kreska = null;
  }

  rysujTlo() {
    const c = this.tloCanvas, x = c.getContext('2d');
    x.clearRect(0, 0, c.width, c.height);
    if (!this.tloWidoczne) { this.tloTex.needsUpdate = true; this.tlo.material.opacity = 1; return; }
    this.tlo.material.opacity = KARTKA.TLO_KRYCIE;
    x.fillStyle = KARTKA.TLO_KOLOR; x.fillRect(0, 0, c.width, c.height);
    if (this.kratka) {
      const krok = KARTKA.KRATKA_MM / 1000 * c.width / this.szer;
      x.strokeStyle = KARTKA.KRATKA_KOLOR; x.lineWidth = 1;
      x.beginPath();
      for (let px = krok; px < c.width; px += krok) { x.moveTo(px, 0); x.lineTo(px, c.height); }
      for (let py = krok; py < c.height; py += krok) { x.moveTo(0, py); x.lineTo(c.width, py); }
      x.stroke();
    }
    x.strokeStyle = KARTKA.RAMKA_KOLOR; x.lineWidth = 4; x.strokeRect(2, 2, c.width - 4, c.height - 4);
    this.tloTex.needsUpdate = true;
  }

  ustawTlo(wl) { this.tloWidoczne = wl; this.rysujTlo(); }
  podswietl(hex) { this.tlo.material.color.setHex(hex != null ? hex : 0xffffff); this.tlo.material.opacity = hex != null ? Math.max(0.7, KARTKA.TLO_KRYCIE) : (this.tloWidoczne ? KARTKA.TLO_KRYCIE : 1); }
  ustawKratke(wl) { this.kratka = wl; this.rysujTlo(); }

  dodajWarstwe({ nazwa, rysik = 'cienkopis', kolor = KARTKA.KOLORY[0] } = {}) {
    if (this.warstwy.length >= KARTKA.MAX_WARSTW) return null;
    const canvas = document.createElement('canvas');
    canvas.width = this.W; canvas.height = this.H;
    const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(this.szer, this.wys),
      new THREE.MeshBasicMaterial({ map: tex, transparent: true, side: THREE.DoubleSide, depthWrite: false, toneMapped: false }));
    const i = this.warstwy.length;
    mesh.position.z = KARTKA.WARSTWA_ODSTEP_M * (i + 1);
    mesh.renderOrder = 5 + i;
    mesh.userData.kartka = this;
    this.root.add(mesh);
    const w = { nazwa: nazwa || `Warstwa ${i + 1}`, rysik, kolor, widoczna: true, kreski: [], canvas, ctx: canvas.getContext('2d'), tex, mesh };
    this.warstwy.push(w);
    this.aktywna = i;
    return w;
  }

  ustawWidocznosc(i, wl) { const w = this.warstwy[i]; if (!w) return; w.widoczna = wl; w.mesh.visible = wl; }

  // punkt w świecie → współrzędne kartki: u, v (m od lewego dolnego rogu), odl = odległość od płaszczyzny w świecie
  punktNaKartce(pSwiat) {
    this.root.updateMatrixWorld(true);
    const l = this.root.worldToLocal(pSwiat.clone());
    const s = this.root.matrixWorld.getMaxScaleOnAxis();
    const u = l.x + this.szer / 2, v = l.y + this.wys / 2;
    return { u, v, odl: Math.abs(l.z) * s, strona: Math.sign(l.z), wSrodku: u >= 0 && u <= this.szer && v >= 0 && v <= this.wys };
  }

  pokazKursor(u, v, promienM) {
    if (u === null) { this.kursor.visible = false; return; }
    this.kursor.position.set(u - this.szer / 2, v - this.wys / 2, KARTKA.WARSTWA_ODSTEP_M * (this.warstwy.length + 2));
    this.kursor.scale.setScalar(Math.max(0.002, promienM));
    this.kursor.visible = true;
  }

  // --------------------------------------------------------------------------
  // Rysowanie: kreska = { rysik, kolor, pkt: [[u, v, nacisk], ...] }
  // --------------------------------------------------------------------------
  zacznijKreske(u, v, nacisk, rysik, kolor) {
    const w = this.warstwy[this.aktywna];
    if (!w || !w.widoczna) return null;
    this.kreska = { w: this.aktywna, k: { rysik, kolor, pkt: [[u, v, nacisk]] } };
    this.rysujOdcinek(w, this.kreska.k, 0);
    w.tex.needsUpdate = true;
    return this.kreska;
  }

  dodajPunkt(u, v, nacisk) {
    if (!this.kreska) return;
    const k = this.kreska.k, ost = k.pkt[k.pkt.length - 1];
    if (Math.hypot(u - ost[0], v - ost[1]) * 1000 < KARTKA.KROK_MM) return;
    k.pkt.push([u, v, nacisk]);
    const w = this.warstwy[this.kreska.w];
    this.rysujOdcinek(w, k, k.pkt.length - 1);
    w.tex.needsUpdate = true;
  }

  // zwraca akcję do cofnięcia albo null
  zakonczKreske() {
    if (!this.kreska) return null;
    const { w, k } = this.kreska;
    this.kreska = null;
    this.warstwy[w].kreski.push(k);
    return { typ: 'kreska', w, k };
  }

  // gumka: usuwa całe kreski aktywnej warstwy dotknięte w promieniu (m); zwraca akcję do cofnięcia albo null
  gumka(u, v, promien) {
    const w = this.warstwy[this.aktywna];
    if (!w || !w.widoczna) return null;
    const usuniete = [];
    w.kreski = w.kreski.filter((k, i) => {
      const traf = k.pkt.some((p) => Math.hypot(p[0] - u, p[1] - v) < promien + this.szerKreski(k, p[2]) / 2);
      if (traf) usuniete.push({ i, k });
      return !traf;
    });
    if (!usuniete.length) return null;
    this.przerysuj(w);
    return { typ: 'gumka', w: this.aktywna, usuniete };
  }

  cofnij(a) {
    const w = this.warstwy[a.w];
    if (!w) return;
    if (a.typ === 'kreska') w.kreski = w.kreski.filter((k) => k !== a.k);
    else if (a.typ === 'gumka') a.usuniete.forEach(({ i, k }) => w.kreski.splice(Math.min(i, w.kreski.length), 0, k));
    this.przerysuj(w);
  }

  szerKreski(k, nacisk) {
    const r = KARTKA.RYSIKI[k.rysik] || KARTKA.RYSIKI.cienkopis;
    return lerp(r.szerMm[0], r.szerMm[1], THREE.MathUtils.clamp(nacisk, 0, 1)) / 1000;
  }

  rysujOdcinek(w, k, i) {
    const x = w.ctx, r = KARTKA.RYSIKI[k.rysik] || KARTKA.RYSIKI.cienkopis;
    const p1 = k.pkt[i], p0 = k.pkt[Math.max(0, i - 1)];
    const n = THREE.MathUtils.clamp(p1[2], 0, 1);
    x.save();
    x.globalAlpha = lerp(r.krycie[0], r.krycie[1], n);
    x.strokeStyle = k.kolor; x.fillStyle = k.kolor;
    x.lineCap = 'round'; x.lineJoin = 'round';
    x.lineWidth = Math.max(1, this.szerKreski(k, n) * this.pxNaM);
    const px = (p) => [p[0] * this.pxNaM, this.H - p[1] * this.pxNaM];
    const [ax, ay] = px(p0), [bx, by] = px(p1);
    x.beginPath();
    if (i === 0) { x.arc(bx, by, x.lineWidth / 2, 0, Math.PI * 2); x.fill(); }
    else { x.moveTo(ax, ay); x.lineTo(bx, by); x.stroke(); }
    x.restore();
  }

  przerysuj(w) {
    w.ctx.clearRect(0, 0, this.W, this.H);
    for (const k of w.kreski) for (let i = 0; i < k.pkt.length; i++) this.rysujOdcinek(w, k, i);
    w.tex.needsUpdate = true;
  }

  ileKresek() { return this.warstwy.reduce((s, w) => s + w.kreski.length, 0); }

  toJSON() {
    return { nazwa: this.nazwa, rozmiar: this.rozmiar, szer: this.szer, wys: this.wys, tlo: this.tloWidoczne, kratka: this.kratka,
             poz: this.root.position.toArray(), obr: this.root.quaternion.toArray(), skala: this.root.scale.x,
             warstwy: this.warstwy.map((w) => ({ nazwa: w.nazwa, widoczna: w.widoczna, kreski: w.kreski })) };
  }

  distanceTo() { return Infinity; }                // gumka 3D viewera nie usuwa kartek

  dispose() {
    this.root.removeFromParent();
    for (const w of this.warstwy) { w.tex.dispose(); w.mesh.geometry.dispose(); w.mesh.material.dispose(); }
    this.tloTex.dispose(); this.tlo.geometry.dispose(); this.tlo.material.dispose();
    this.kursor.geometry.dispose(); this.kursor.material.dispose();
  }
}
