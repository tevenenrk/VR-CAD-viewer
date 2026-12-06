// CAD VR Viewer — połączenie z agentem na PC (Voice Bridge: Gemini = mowa, Claude Code = mózg z wiedzą o projekcie).
// Na podstawie biblioteki klienta Voice Bridge (vb-client.js), dostosowane do viewera (moduł ES, adres mostka do wyboru).
// Komunikacja: HTTP + SSE (zdarzenia), token w nagłówku x-token. Parowanie 6-cyfrowym kodem z okna mostka.

export const AGENT = {
  KLUCZ_TOKENU: 'cad-vr-agent-token:',   // + adres mostka (localStorage)
  KLUCZ_CID: 'cad-vr-agent-cid',
  ZDJECIE_MAX_PX: 1568,                  // dłuższy bok zdjęcia dla agenta (więcej i tak nie analizuje)
  ZDJECIE_JAKOSC: 0.85,
  NAGRANIE_MIN_S: 0.4,                   // krótsze = przypadkowe kliknięcie
  NAGRANIE_OGON_MS: 250,                 // po puszczeniu przycisku nagrywamy jeszcze chwilę (ostatnie słowo)
  WAV_HZ: 16000,
  POLACZ_TIMEOUT_MS: 4000,
  ZDARZENIA: ['state', 'message', 'speak', 'status', 'busy', 'session', 'speaker', 'show', 'scene', 'claude'],
};

const bezUkosnika = (s) => String(s || '').trim().replace(/\/+$/, '');

export class KlientAgenta {
  // baza: '' = mostek pod tym samym adresem co viewer (viewer otwarty z https://IP-PC:8787/cad/), albo np. 'https://192.168.1.20:8787'
  constructor(baza = '') {
    this.baza = bezUkosnika(baza);
    this.cid = localStorage.getItem(AGENT.KLUCZ_CID) || 'cad-' + Math.random().toString(36).slice(2, 10);
    try { localStorage.setItem(AGENT.KLUCZ_CID, this.cid); } catch { /* prywatne okno */ }
    this.token = this._czytajToken();
    this.es = null;
  }
  get klucz() { return AGENT.KLUCZ_TOKENU + (this.baza || location.origin); }
  _czytajToken() { try { return localStorage.getItem(this.klucz) || ''; } catch { return ''; } }
  ustawToken(t) { this.token = t || ''; try { if (t) localStorage.setItem(this.klucz, t); else localStorage.removeItem(this.klucz); } catch { /* trudno */ } }
  url(sciezka) { return (this.baza || '') + sciezka; }
  absUrl(u) { return new URL(u, this.baza ? this.baza + '/' : location.origin).toString(); }

  async _fetch(sciezka, opcje = {}, timeout = 0) {
    const ctl = new AbortController();
    const t = timeout ? setTimeout(() => ctl.abort(), timeout) : null;
    try { return await fetch(this.url(sciezka), { ...opcje, signal: ctl.signal }); }
    finally { if (t) clearTimeout(t); }
  }

  // Czy pod tym adresem działa mostek? → 'ok' (token dobry) | 'token' (mostek jest, trzeba sparować) | 'brak'
  async sprawdz() {
    try {
      const r = await this._fetch('/api/state', { headers: { 'x-token': this.token } }, AGENT.POLACZ_TIMEOUT_MS);
      if (r.status === 401) return 'token';
      if (!r.ok) return 'brak';
      const j = await r.json().catch(() => null);
      return j && 'busy' in j ? 'ok' : 'brak';
    } catch { return 'brak'; }
  }

  async paruj(kod) {
    const r = await this._fetch('/api/pair', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ code: String(kod) }) }, AGENT.POLACZ_TIMEOUT_MS);
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
    this.ustawToken(j.token);
    return j.token;
  }

  async post(sciezka, body, surowe) {
    const headers = { 'x-token': this.token, 'content-type': surowe ? (surowe.type || 'application/octet-stream') : 'application/json' };
    const r = await this._fetch(sciezka, { method: 'POST', headers, body: surowe || JSON.stringify(body || {}) });
    if (!r.ok) {
      const j = await r.json().catch(() => ({}));
      throw Object.assign(new Error(j.error || `HTTP ${r.status}`), { status: r.status, data: j });
    }
    return r;
  }

  // Zdarzenia z mostka. on = { state, message, speak, … , open, error }. claim: 'auto' | 'force' (to urządzenie czyta odpowiedzi) | 'none'
  polacz(on, claim = 'auto') {
    this.rozlacz();
    const es = new EventSource(this.url(`/api/events?t=${encodeURIComponent(this.token)}&cid=${this.cid}&claim=${claim}`));
    for (const ev of AGENT.ZDARZENIA) es.addEventListener(ev, (e) => { try { on[ev] && on[ev](JSON.parse(e.data)); } catch (err) { console.error('[agent]', ev, err); } });
    es.onopen = () => on.open && on.open();
    es.onerror = () => on.error && on.error();
    this.es = es;
    return es;
  }
  rozlacz() { if (this.es) { this.es.close(); this.es = null; } }

  czytajTutaj(wl) { return this.post('/api/speaker', { cid: this.cid, on: !!wl }); }

  // Mowa (WAV) → Gemini → polecenie dla Claude'a z kontekstem: którą część wskazuje użytkownik (kontekst = { part, anchor:[x,y,z] }), zdjęcia (ids)
  async wyslijGlos(wav, kontekst = {}, zdjecia = []) {
    const q = new URLSearchParams({ xr: '1', app: 'cad', focus: 'cad' });
    if (kontekst.part) q.set('part', kontekst.part);
    if (kontekst.anchor) q.set('anchor', kontekst.anchor.map((v) => v.toFixed(5)).join(','));
    if (zdjecia.length) q.set('attach', zdjecia.join(','));
    return (await this.post('/api/voice?' + q, null, wav)).json();
  }
  async wyslijTekst(text, kontekst = {}, zdjecia = []) {
    return (await this.post('/api/prompt', { text, xr: true, app: 'cad', focus: 'cad', part: kontekst.part || null, anchor: kontekst.anchor || null, attachments: zdjecia })).json();
  }
  async dolaczZdjecie(blob) { return (await this.post('/api/attach', null, await zmniejszZdjecie(blob))).json(); }
  async zapiszZdjecieNaPC(blob) { return (await this.post('/api/photo/save', null, blob)).json(); }
  async zglosModel(dane) { return (await this.post('/api/scene/cad', dane)).json(); }
  async usunKomentarze(dane) { return (await this.post('/api/scene/remove', dane)).json(); }
  async stop() { return this.post('/api/stop', {}); }
  async tts(text) { return (await this.post('/api/tts', { text })).blob(); }
  async pobierz(u) {
    const r = await fetch(this.absUrl(u));
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.blob();
  }
}

// Zdjęcie dla agenta: dłuższy bok najwyżej ZDJECIE_MAX_PX, JPG
export async function zmniejszZdjecie(blob, maxBok = AGENT.ZDJECIE_MAX_PX) {
  const bmp = await createImageBitmap(blob);
  const s = Math.min(1, maxBok / Math.max(bmp.width, bmp.height));
  const c = document.createElement('canvas');
  c.width = Math.round(bmp.width * s);
  c.height = Math.round(bmp.height * s);
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height);
  if (bmp.close) bmp.close();
  return new Promise((ok) => c.toBlob(ok, 'image/jpeg', AGENT.ZDJECIE_JAKOSC));
}

// Tekst do czytania w kawałkach (pierwszy krótki = szybko słychać początek). Tak samo jak chunkText w mostku
// (lib/speakable.js) — mostek przygotowuje pierwsze kawałki z wyprzedzeniem.
const LIMITY_KAWALKOW = [110, 260, 500];
export function podzielNaFragmenty(text) {
  const zdania = String(text || '').replace(/\s+/g, ' ').trim().split(/(?<=[.!?…:;])\s+/).filter(Boolean);
  const out = [];
  let cur = '';
  for (let s of zdania) {
    if (!out.length && !cur && s.length > 140) {
      const i = s.lastIndexOf(', ', 120);
      if (i > 40) { out.push(s.slice(0, i + 1)); s = s.slice(i + 2); }
    }
    const limit = !out.length && cur.length < 50 ? 120 : LIMITY_KAWALKOW[Math.min(out.length, LIMITY_KAWALKOW.length - 1)];
    if (cur && (cur + ' ' + s).length > limit) { out.push(cur); cur = s; } else cur = cur ? cur + ' ' + s : s;
  }
  if (cur) out.push(cur);
  return out;
}

const CISZA = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';

// ---------- czytanie odpowiedzi na głos (TTS mostka = głos Gemini; bez mostka: głos przeglądarki) ----------
export class Czytnik {
  constructor(klient, { naZmiane = () => {}, naBlad = () => {} } = {}) {
    this.klient = klient;
    this.audio = new Audio();
    this.gen = 0;
    this.mowi = false;
    this.naZmiane = naZmiane;
    this.naBlad = naBlad;
  }
  odblokuj() {                      // wywołać przy kliknięciu (przeglądarka blokuje dźwięk bez gestu)
    if (this.odblokowany) return;
    this.odblokowany = true;
    this.audio.src = CISZA;
    this.audio.play().catch(() => {});
  }
  _ustaw(v) { if (this.mowi !== v) { this.mowi = v; this.naZmiane(v); } }
  stop() {
    this.gen++;
    this.audio.pause();
    if (this._koniec) { this._koniec(); this._koniec = null; }
    if (window.speechSynthesis) speechSynthesis.cancel();
    this._ustaw(false);
  }
  _graj(blob, gen) {
    return new Promise((ok) => {
      if (gen !== this.gen) return ok();
      const u = URL.createObjectURL(blob);
      const koniec = () => { URL.revokeObjectURL(u); this._koniec = null; ok(); };
      this._koniec = koniec;
      this.audio.onended = koniec; this.audio.onerror = koniec;
      this.audio.src = u;
      this.audio.play().catch(() => { this.naBlad('Przeglądarka zablokowała dźwięk — kliknij coś w panelu i spróbuj jeszcze raz'); koniec(); });
    });
  }
  async czytaj(text) {
    text = String(text || '').trim();
    if (!text) return;
    this.stop();
    const gen = this.gen;
    const kawalki = podzielNaFragmenty(text);
    this._ustaw(true);
    try {
      const czeka = [];
      const wez = (i) => { if (i < kawalki.length && !czeka[i]) { czeka[i] = this.klient.tts(kawalki[i]); czeka[i].catch(() => {}); } return czeka[i]; };
      wez(0); wez(1);
      for (let i = 0; i < kawalki.length; i++) {
        let blob;
        try { blob = await wez(i); } catch (e) { if (gen === this.gen) await this._przegladarka(kawalki.slice(i), gen); return; }
        if (gen !== this.gen) return;
        wez(i + 2);
        await this._graj(blob, gen);
        if (gen !== this.gen) return;
      }
    } finally { if (gen === this.gen) this._ustaw(false); }
  }
  _przegladarka(kawalki, gen) {
    if (!window.speechSynthesis) return Promise.resolve();
    const glos = speechSynthesis.getVoices().find((v) => /^pl/i.test(v.lang));
    return new Promise((ok) => {
      kawalki.forEach((c, i) => {
        const u = new SpeechSynthesisUtterance(c);
        u.lang = 'pl-PL'; if (glos) u.voice = glos;
        if (i === kawalki.length - 1) { u.onend = ok; u.onerror = ok; }
        if (gen === this.gen) speechSynthesis.speak(u);
      });
    });
  }
}

// ---------- nagrywanie mikrofonu do WAV 16 kHz ----------
export class Nagrywarka {
  constructor({ naPoziom = () => {} } = {}) { this.naPoziom = naPoziom; this.nagrywa = false; this.bufory = []; }
  get otwarta() { return !!this.strumien; }
  async otworz() {                  // pierwszy raz przy kliknięciu (pytanie o zgodę na mikrofon)
    if (this.strumien) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error(window.isSecureContext ? 'brak dostępu do mikrofonu' : 'mikrofon działa tylko przez https://');
    }
    this.strumien = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.zrodlo = this.ctx.createMediaStreamSource(this.strumien);
    this.wezel = this.ctx.createScriptProcessor(4096, 1, 1);
    this.wezel.onaudioprocess = (e) => {
      if (!this.nagrywa) return;
      const d = e.inputBuffer.getChannelData(0);
      this.bufory.push(new Float32Array(d));
      let s = 0;
      for (let i = 0; i < d.length; i += 16) s += d[i] * d[i];
      this.naPoziom(Math.min(1, Math.sqrt(s / (d.length / 16)) * 6));
    };
    this.zrodlo.connect(this.wezel);
    this.wezel.connect(this.ctx.destination);
  }
  async start() {
    await this.otworz();
    if (this.ctx.state === 'suspended') await this.ctx.resume();
    this.bufory = [];
    this.nagrywa = true;
  }
  async stop(ogonMs = AGENT.NAGRANIE_OGON_MS) {
    if (!this.nagrywa) return null;
    await new Promise((r) => setTimeout(r, ogonMs));
    this.nagrywa = false;
    this.naPoziom(0);
    const wav = kodujWav(this.bufory, this.ctx.sampleRate);
    this.bufory = [];
    return wav;
  }
  anuluj() { this.nagrywa = false; this.bufory = []; this.naPoziom(0); }
  zamknij() {
    this.nagrywa = false;
    if (!this.strumien) return;
    try { this.zrodlo.disconnect(); this.wezel.disconnect(); } catch { /* już odłączone */ }
    this.strumien.getTracks().forEach((t) => t.stop());
    this.ctx.close();
    this.strumien = null;
  }
}

export function kodujWav(bufory, hz, cel = AGENT.WAV_HZ) {
  const dl = bufory.reduce((a, b) => a + b.length, 0);
  if (dl < hz * AGENT.NAGRANIE_MIN_S) return null;
  const wszystko = new Float32Array(dl);
  let o = 0;
  for (const b of bufory) { wszystko.set(b, o); o += b.length; }
  const k = hz / cel, n = Math.floor(dl / k);
  const pcm = new Int16Array(n);
  for (let i = 0; i < n; i++) {
    const a = Math.floor(i * k), b = Math.min(dl, Math.floor((i + 1) * k));
    let s = 0;
    for (let j = a; j < b; j++) s += wszystko[j];
    const v = Math.max(-1, Math.min(1, s / Math.max(1, b - a)));
    pcm[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
  }
  const buf = new ArrayBuffer(44 + pcm.byteLength);
  const dv = new DataView(buf);
  const w = (off, t) => { for (let i = 0; i < t.length; i++) dv.setUint8(off + i, t.charCodeAt(i)); };
  w(0, 'RIFF'); dv.setUint32(4, 36 + pcm.byteLength, true); w(8, 'WAVE'); w(12, 'fmt ');
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true); dv.setUint32(24, cel, true);
  dv.setUint32(28, cel * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); w(36, 'data');
  dv.setUint32(40, pcm.byteLength, true);
  new Int16Array(buf, 44).set(pcm);
  return new Blob([buf], { type: 'audio/wav' });
}
