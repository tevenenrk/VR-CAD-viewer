# Agent na PC w goglach (CAD VR Viewer v0.6 + Voice Bridge)

Jak to działa:

```
 Gogle Quest (przeglądarka)                       Twój PC (ta sama sieć Wi-Fi)
 ┌──────────────────────────┐   https://IP-PC:8787   ┌──────────────────────────────────────────┐
 │ CAD VR Viewer  (/cad/)   │ ─────────────────────► │ Voice Bridge (mostek)                    │
 │ • lewa gałka = mówisz    │  głos, wskazana część, │ • Gemini: mowa → tekst, tekst → głos     │
 │ • prawa ręka = wskazujesz│  zrzuty ekranu         │ • Claude Code: zna pliki i kontekst      │
 │ • A = zrzut dla agenta   │ ◄───────────────────── │   projektu (baza wiedzy na PC)           │
 │                          │  odpowiedź (głos),     │ • serwuje viewer z Twojej kopii repo     │
 │                          │  komentarze, pliki 3D  │                                          │
 └──────────────────────────┘                        └──────────────────────────────────────────┘
```

Viewer otwierasz w goglach **z mostka**, a nie z GitHub Pages. Wtedy gogle łączą się tylko z Twoim PC,
a pliki klientów nie wychodzą z komputera (oprócz zapytań, które i tak wysyła Voice Bridge: Gemini i Claude).

---

## 1. Jednorazowo na PC

1. **Pobierz wersję v0.6 viewera** (w folderze repozytorium VR-CAD-viewer, w terminalu VS Code):
   ```
   git fetch origin claude/assembly-preview-cloud-storage-hp705m
   git checkout claude/assembly-preview-cloud-storage-hp705m
   ```
   Powrót do v0.5 w każdej chwili: `git checkout main`.

2. **Dołóż dodatek do Voice Bridge.** W terminalu przejdź do folderu mostka
   (`…\laboratorium programów\agent voice interface\voice-bridge\` — tam, gdzie jest `server.js`), potem:
   ```
   git apply --check "ŚCIEŻKA-DO-VR-CAD-viewer\most\voice-bridge-cad.patch"
   git apply "ŚCIEŻKA-DO-VR-CAD-viewer\most\voice-bridge-cad.patch"
   copy "ŚCIEŻKA-DO-VR-CAD-viewer\most\voice-bridge\lib\cad.js" lib\
   ```
   - Pierwsza linia tylko sprawdza, czy łatka pasuje (nic nie zmienia). Jeśli zgłosi błąd — nie rób dalej, napisz do Claude'a.
   - `git apply` działa też w folderze, który nie jest repozytorium git.
   - Najprościej: poproś Claude Code w VS Code w folderze mostka: „zastosuj łatkę z VR-CAD-viewer/most”.

3. **Folder viewera.** Mostek sam szuka viewera w folderach obok siebie (np. `laboratorium programów\…`).
   Jeśli nie znajdzie, wpisz w `config.json` mostka:
   ```json
   "cadViewerDir": "C:\\ścieżka\\do\\VR-CAD-viewer"
   ```
   (podwójne `\\` są potrzebne w pliku JSON).

4. **Uruchom mostek z opcją gogli:** `VOICE_BRIDGE_QUEST.bat`.
   W oknie mostka szukaj linijek:
   ```
   KOD PAROWANIA:  123456
   [CAD VR Viewer] w goglach: https://192.168.x.x:8787/cad/
   ```
   Jeśli zamiast drugiej linijki jest „nie znaleziono folderu viewera” — wróć do punktu 3.

## 2. W goglach

1. W przeglądarce Questa otwórz adres z okna mostka: **`https://IP-PC:8787/cad/`**.
   Ostrzeżenie o certyfikacie: „Zaawansowane” → „Przejdź do strony” (certyfikat robi sam mostek).
2. Pierwszy raz: okienko **Agent** pyta o kod — wpisz 6 cyfr z okna mostka → „Sparuj”.
   Gogle zapamiętują parowanie (następnym razem łączą się same).
3. Otwórz model (plik z dysku gogli albo „Ostatnie”), wejdź w VR.
   Przeglądarka zapyta o mikrofon — zezwól.
4. **Rozmowa:**
   - **Lewa gałka wciśnięta i trzymana** = mówisz. Puszczasz = pytanie idzie do agenta.
     Przed oczami widzisz „Słucham…” i pasek głośności, potem odpowiedź. Odpowiedź jest też czytana na głos.
   - **Prawa ręka wskazuje część** w chwili, gdy zaczynasz mówić. Agent wie, którą część i który punkt wskazujesz.
     Przykład: „dodaj tu komentarz, że trzeba sprawdzić luz” → niebieski komentarz w tym punkcie.
   - Agent może sam nazwać część: „zaznacz na wsporniku, że…” → komentarz na wsporniku.
   - **A = zrzut ekranu**: idzie też do agenta i czeka na następne pytanie („co tu jest źle?”).
     W panelu Agent jest też „Wyślij zdjęcia bez pytania”.
   - Gdy trzymasz elementy gripem, gałka dalej działa jak dawniej (grupa / rozgrupuj).
5. **Komentarze agenta są niebieskie** (Twoje — żółte). Zapisują się w projekcie `.cadvr`.
   „Usuń komentarze agenta” (panel Agent) usuwa je w viewerze i u agenta.
6. **Pliki od agenta:** gdy agent coś „pokaże” (np. „pokaż mi wspornik w STL”, „zrób prosty model podstawy i pokaż”),
   model STEP / STL / GLB / OBJ dokłada się do złożenia, a obraz (JPG / PNG) pojawia się jako zdjęcie w przestrzeni.

## 3. Ograniczenia (stan na teraz)

- **Google Drive pod adresem mostka nie zaloguje się** — Google wpuszcza tylko adresy wpisane w Google Cloud
  (masz tam `https://tevenenrk.github.io`), a adresu IP nie da się tam wpisać. Pliki otwierasz z dysku gogli / „Ostatnie”,
  a projekt zapisujesz przyciskiem „Pobierz”. Na PC zadziała `http://localhost:8786/cad/`, jeśli dopiszesz ten adres
  w Google Cloud (Dane logowania → Twój Client ID → Autoryzowane źródła JavaScript).
- **Osobna pamięć przeglądarki**: viewer z mostka i viewer z GitHub Pages to dla przeglądarki dwie różne strony
  (osobne „Ostatnie”, ustawienia, autozapis).
- **Viewer z GitHub Pages nie połączy się z agentem** (przeglądarka blokuje połączenie ze strony internetowej do komputera w domu).
- **Nic z tego nie było sprawdzone na prawdziwych goglach.** Sprawdzone automatycznie: prawdziwy mostek
  z atrapą Claude'a i Gemini, emulator Questa (głos z lewej gałki, wskazywanie, zrzut, komentarze, pliki).
  Do sprawdzenia u Ciebie: mikrofon w goglach, głośność i opóźnienie odpowiedzi, czy lewa gałka jest wygodna.

## 4. Dla Claude Code (co zmienia dodatek)

- `lib/cad.js` (nowy plik): serwuje viewer pod `/cad/` — tylko pliki programu (biała lista rozszerzeń:
  html, js, mjs, css, wasm, obrazy, hdr). Zablokowane: foldery `.git`, `.claude`, `.vscode`, `node_modules`, `projekt`, `projekty`,
  `test`, `docs`, każdy człon ścieżki zaczynający się od kropki, skróty prowadzące poza folder (realpath).
  Pliki CAD nigdy nie idą przez `/cad/` (pod tym adresem nie ma tokenu); modele idą przez `show` (`/f/<losowe 128 bitów>/…`).
  Obiekt sceny `cad` (otwarty model, nazwy części), kontekst polecenia z viewera (`opis`), poprawka części w komentarzu (`popraw`).
- `voice-bridge-cad.patch`:
  - `server.js`: `POST /api/scene/cad` (viewer zgłasza model), `app` w `/api/voice` i `/api/prompt`, `cadViewer.serve` w obsłudze adresów, linijka z adresem viewera w oknie mostka.
  - `lib/scene.js`: obiekt `cad` w scenie, komentarze `cad` zapamiętywane, `describe(…, ctx)` → opis CAD dla `app=cad`.
  - `lib/files.js`: nagłówek CORS dla plików `/f/…` (adres losowy, i tak niedostępny bez linku).
- Test: `VOICE_BRIDGE_DIR=ścieżka\voice-bridge python test/run_headless.py` (część 13 — kopia mostka z łatką w folderze tymczasowym, oryginał nietknięty).
