'use strict';
// CAD VR Viewer w Voice Bridge (dodatek z repozytorium VR-CAD-viewer, folder most/).
// 1) Serwuje viewer pod adresem /cad/ (ten sam adres co mostek = bez problemów z certyfikatem i CORS na Queście).
// 2) Otwarty w viewerze model CAD jest obiektem sceny „cad”: agent zna nazwy części, wie, którą część wskazuje
//    użytkownik, i przypina komentarze w tym punkcie (quest_comment {object: "cad" albo nazwa części, text}).
const fs = require('fs');
const path = require('path');

// ---------- ustawienia ----------
const PREFIX = '/cad';                 // adres viewera: https://IP-PC:8787/cad/
const ZNACZNIK_VIEWERA = 'CAD VR Viewer';   // po tym napisie w index.html rozpoznajemy folder viewera
const MAX_CZESCI = 3000;               // tyle nazw części przyjmujemy od viewera
const MAX_CZESCI_W_OPISIE = 150;       // tyle nazw części dostaje agent w kontekście polecenia
// Pod /cad/ (bez tokenu, widać w całej sieci domowej) TYLKO pliki programu — nigdy pliki CAD klientów,
// nawet gdyby leżały w folderze viewera. Modele idą do gogli przez agenta (narzędzie show = adres /f/… z losowym id).
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.wasm': 'application/wasm',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.hdr': 'application/octet-stream', '.ico': 'image/x-icon',
};
const ZABRONIONE_FOLDERY = ['.git', '.claude', '.vscode', 'node_modules', 'projekt', 'projekty', 'test', 'docs'];

const APP_DIR = path.resolve(__dirname, '..');
let model = null;          // { name, parts: [{ name, path }], files: [], ts }
let wykryty = undefined;   // folder viewera znaleziony automatycznie (cache)

const jestWewnatrz = (p, dir) => { const r = path.relative(dir, p); return r === '' || (!r.startsWith('..') && !path.isAbsolute(r)); };

function czyViewer(dir) {
  try {
    const f = path.join(dir, 'index.html');
    if (!fs.statSync(f).isFile()) return false;
    const fd = fs.openSync(f, 'r'); const buf = Buffer.alloc(4096); fs.readSync(fd, buf, 0, 4096, 0); fs.closeSync(fd);
    return buf.toString('utf8').includes(ZNACZNIK_VIEWERA);
  } catch { return false; }
}

// Folder viewera: cadViewerDir z config.json, zmienna CAD_VIEWER_DIR, albo szukanie w folderach obok mostka
// (np. „laboratorium programów\vr 3D model visualisation” przy „laboratorium programów\agent voice interface\voice-bridge”).
function folderViewera(cfg) {
  const jawny = (cfg && cfg.cadViewerDir) || process.env.CAD_VIEWER_DIR || '';
  if (jawny) return czyViewer(jawny) ? path.resolve(jawny) : null;
  if (wykryty !== undefined) return wykryty;
  wykryty = null;
  for (const baza of [path.resolve(APP_DIR, '..'), path.resolve(APP_DIR, '..', '..')]) {
    let lista = [];
    try { lista = fs.readdirSync(baza, { withFileTypes: true }).filter((d) => d.isDirectory()); } catch { continue; }
    for (const d of lista) {
      const p = path.join(baza, d.name);
      if (p !== APP_DIR && czyViewer(p)) { wykryty = p; return p; }
    }
  }
  return null;
}

/** GET /cad/... — pliki viewera. Zwraca true, gdy obsłużone. */
function serve(req, res, url, cfg) {
  if (url.pathname !== PREFIX && !url.pathname.startsWith(PREFIX + '/')) return false;
  if (url.pathname === PREFIX) { res.writeHead(302, { location: PREFIX + '/' + url.search }); res.end(); return true; }
  const dir = folderViewera(cfg);
  if (!dir) {
    res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' });
    res.end('Nie znaleziono folderu CAD VR Viewera. Wpisz w config.json mostka: "cadViewerDir": "C:\\\\ścieżka\\\\do\\\\VR-CAD-viewer" i uruchom mostek ponownie.');
    return true;
  }
  let rel;
  try { rel = decodeURIComponent(url.pathname.slice(PREFIX.length)); } catch { rel = '/'; }
  if (rel === '/' || rel === '') rel = '/index.html';
  let plik = path.normalize(path.join(dir, rel));
  try { if (fs.statSync(plik).isDirectory()) plik = path.join(plik, 'index.html'); } catch { /* sprawdzone niżej */ }
  const czlony = path.relative(dir, plik).split(/[\\/]/);
  if (!jestWewnatrz(plik, dir) || !MIME[path.extname(plik).toLowerCase()] || czlony.some((c) => c.startsWith('.') || ZABRONIONE_FOLDERY.includes(c.toLowerCase()))) {
    res.writeHead(403, { 'content-type': 'text/plain; charset=utf-8' }); res.end('Tego pliku viewer nie udostępnia'); return true;
  }
  if (!fs.existsSync(plik) || !fs.statSync(plik).isFile()) { res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' }); res.end('Nie ma takiego pliku'); return true; }
  if (!jestWewnatrz(fs.realpathSync(plik), fs.realpathSync(dir))) { res.writeHead(403); res.end(); return true; }   // skrót do pliku spoza folderu
  res.writeHead(200, {
    'content-type': MIME[path.extname(plik).toLowerCase()],
    'content-length': fs.statSync(plik).size,
    'cache-control': 'no-cache',                       // po „git pull” gogle od razu dostają nową wersję
  });
  fs.createReadStream(plik).pipe(res);
  return true;
}

/** POST /api/scene/cad — viewer zgłasza otwarty model i listę części. */
function ustaw(body) {
  const b = body || {};
  if (b.wyczysc || !Array.isArray(b.parts)) { model = null; return null; }
  model = {
    name: String(b.name || 'model').slice(0, 120),
    parts: b.parts.slice(0, MAX_CZESCI).map((p) => ({
      name: String((p && p.name) || p || '').slice(0, 80),
      path: p && Array.isArray(p.path) ? p.path.slice(0, 8).map((x) => String(x).slice(0, 60)) : undefined,
    })).filter((p) => p.name),
    files: Array.isArray(b.files) ? b.files.slice(0, 20).map((f) => String(f).slice(0, 120)) : [],
    ts: Date.now(),
  };
  return model;
}

const stan = () => (model ? { name: model.name, parts: model.parts.length, files: model.files, ts: model.ts } : null);

/** Obiekt sceny dla lib/scene.js (komentarze, rozpoznawanie nazw). */
function obiekt() {
  if (!model) return null;
  const slowa = new Set(['model', 'cad', 'złożenie', 'zlozenie', 'złożeniu']);
  for (const p of model.parts) { const n = p.name.toLowerCase(); if (n.length > 2) slowa.add(n); }
  return { id: 'cad', name: model.name, kind: 'cad', aliases: [...slowa] };
}

function czescPoNazwie(ref) {
  if (!model) return null;
  const r = String(ref || '').trim().toLowerCase();
  if (!r || r === 'cad' || r === 'model') return null;
  return model.parts.find((p) => p.name.toLowerCase() === r)
    || model.parts.find((p) => p.name.length > 2 && r.includes(p.name.toLowerCase()))
    || model.parts.find((p) => r.length > 2 && p.name.toLowerCase().includes(r)) || null;
}

/** Komentarz na „cad”: gdy agent nazwał inną część niż wskazana — przypnij do nazwanej (viewer da go na jej środek). */
// Komentarz pamięta nazwę modelu — po otwarciu innego modelu viewer nie pokaże go w złym miejscu.
function popraw(o, ref, c) {
  if (!o || o.id !== 'cad') return;
  if (model) c.model = model.name;
  const p = czescPoNazwie(ref);
  if (p && c.part !== p.name) { c.part = p.name; delete c.anchor; }
}

/** Kontekst doklejany do polecenia z viewera (zamiast opisu sceny testowej). */
function opis(czesc, komentarze, modele) {
  const kom = (komentarze || []).filter((c) => c.objectId === 'cad' && (!c.model || !model || c.model === model.name)).map((c) => `„${c.text}”${c.part ? ` [${c.part}]` : ''}`);
  const czesci = model ? model.parts.map((p) => p.name) : [];
  const unikalne = [...new Set(czesci)];
  const lista = unikalne.slice(0, MAX_CZESCI_W_OPISIE).join(', ') + (unikalne.length > MAX_CZESCI_W_OPISIE ? `, … (razem ${unikalne.length})` : '');
  const pliki = model && model.files.length ? ` Pliki modelu: ${model.files.join(', ')}.` : '';
  const inne = (modele || []).length ? ` Inne modele pokazane wcześniej: ${modele.map((m) => `${m.id} „${m.name}”`).join(', ')}.` : '';
  const wskaz = czesc ? `wskazywał część „${czesc}” (obiekt cad)` : (model ? 'nie wskazywał żadnej części' : 'nie wskazywał nic');
  return `[Kontekst z gogli Quest, CAD VR Viewer. ` +
    (model ? `Otwarty model CAD „${model.name}” = obiekt cad, ${czesci.length} części: ${lista}.${pliki}` : 'W viewerze nie ma otwartego modelu.') +
    ` Użytkownik w chwili mówienia ${wskaz}.${inne}` +
    (kom.length ? ` Twoje komentarze na modelu: ${kom.join(', ')}.` : '') +
    ` Polecenia: komentarz / notatka / „zaznacz, że…” → quest_comment {object: "cad" albo nazwa części, text} (bez nazwy = w punkcie, który wskazywał); ` +
    `usuwanie → quest_remove_comments {object: "cad"} albo {all: true}; „pokaż / wczytaj plik” (STEP, STL, GLB, OBJ, obraz) → show {path} — model trafi do viewera; ` +
    `prosty model 3D na prośbę: zapisz plik STEP albo STL w folderze projektu (np. cad\\) i pokaż go narzędziem show.]`;
}

module.exports = { serve, ustaw, stan, obiekt, czescPoNazwie, popraw, opis, folderViewera, PREFIX };
