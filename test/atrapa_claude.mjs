// Atrapa Claude Code dla testu agenta (część 13 w run_headless.py). Mostek Voice Bridge uruchamia ją zamiast „claude -p”.
// Czyta polecenie ze stdin (tekst albo stream-json ze zdjęciami), zapisuje je do pliku ATRAPA_LOG,
// wykonuje proste polecenia przez API mostka (komentarz, usunięcie komentarzy, pokazanie pliku) i odpowiada jak Claude (stream-json).
import fs from 'node:fs';
import crypto from 'node:crypto';

const { ATRAPA_PORT, ATRAPA_TOKEN, ATRAPA_LOG, ATRAPA_STL, ATRAPA_JPG } = process.env;

let wejscie = '';
for await (const k of process.stdin) wejscie += k;
let tekst = wejscie, zdjec = 0;
try {                                            // ze zdjęciami mostek wysyła wiadomość jako JSON
  const j = JSON.parse(wejscie);
  const tresc = j.message.content;
  zdjec = tresc.filter((b) => b.type === 'image').length;
  tekst = tresc.filter((b) => b.type === 'text').map((b) => b.text).join('\n');
} catch { /* zwykły tekst */ }
if (ATRAPA_LOG) fs.appendFileSync(ATRAPA_LOG, JSON.stringify({ tekst, zdjec, args: process.argv.slice(2) }) + '\n');

const api = async (sciezka, body) => (await fetch(`http://127.0.0.1:${ATRAPA_PORT}${sciezka}`, {
  method: 'POST', headers: { 'content-type': 'application/json', 'x-token': ATRAPA_TOKEN }, body: JSON.stringify(body),
})).json();

const sesja = crypto.randomUUID();
const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');
out({ type: 'system', subtype: 'init', session_id: sesja, model: 'atrapa' });

const pytanie = tekst.split('\n\n').pop().toLowerCase();
let odp;
if (pytanie.includes('usuń komentarze')) {
  await api('/api/scene/remove', { object: 'cad' });
  odp = 'Usunąłem komentarze.';
} else if (pytanie.includes('komentarz')) {
  const wspornik = pytanie.includes('wspornik');
  const r = await api('/api/scene/comment', { object: wspornik ? 'Wspornik_L' : 'cad', text: wspornik ? 'Wspornik: sprawdzić spoinę' : 'Sprawdzić luz' });
  odp = `Dodałem komentarz na ${r.object}.`;
} else if (pytanie.includes('pokaż model')) {
  await api('/api/show', { path: ATRAPA_STL });
  odp = 'Pokazuję model.';
} else if (pytanie.includes('pokaż zdjęcie')) {
  await api('/api/show', { path: ATRAPA_JPG });
  odp = 'Pokazuję zdjęcie.';
} else odp = zdjec ? `Widzę ${zdjec} zdjęcie z gogli.` : 'Odpowiedź testowa agenta.';

const pelna = `${odp}\n<voice>${odp}</voice>`;
out({ type: 'assistant', session_id: sesja, message: { role: 'assistant', content: [{ type: 'text', text: pelna }] } });
out({ type: 'result', subtype: 'success', session_id: sesja, is_error: false, result: pelna });
