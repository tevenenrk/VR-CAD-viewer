"""Automatyczny test viewera w Chrome bez okna (Playwright).

Część 1 (PC): wczytanie testowego STEP, drzewo części, klik w część, zmiana koloru + Ctrl+Z, zrzut ekranu.
Część 2 (gogle): emulator Meta Quest 3 (IWER) — wejście w VR, panel narzędzi klikany promieniem,
rysowanie, cofanie (B), zrzut (A), panel (X), chwytanie części, dwie ręce = skala, chwyt modelu,
miarka, malowanie części, gumka, chwyt grupy w sferze.

Uruchom z folderu projektu:  python test/run_headless.py
Wymaga: pip install playwright   oraz
        npm install --no-save three@0.187.0 occt-import-js@0.0.23 three-mesh-bvh@0.9.16 iwer@2.6.0
"""
import base64, json, os, pathlib, re, struct, subprocess, sys, time, urllib.parse
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")   # polskie znaki w konsoli Windows

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8765
STEP = ROOT / "test" / "test_zlozenie.step"

def zapisz_stl_szescian(path, a=50.0, off=(500.0, 0.0, 0.0)):
    """Mały STL (sześcian a mm przesunięty o off) — tworzony przy teście, nie trzymany w repozytorium."""
    v = [(x, y, z) for x in (0, a) for y in (0, a) for z in (0, a)]
    sciany = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    tr = [t for q in sciany for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
    with open(path, "wb") as fh:
        fh.write(b"szescian testowy".ljust(80, b" ")); fh.write(struct.pack("<I", len(tr)))
        for t in tr:
            fh.write(struct.pack("<3f", 0, 0, 0))
            for i in t: fh.write(struct.pack("<3f", *(v[i][k] + off[k] for k in range(3))))
            fh.write(b"\0\0")

def czytaj_step(path):
    """Części zapisanego STEP (nazwa, ścieżka, ramka mm) — tym samym czytnikiem co viewer."""
    return json.loads(subprocess.check_output(["node", str(ROOT / "test" / "czytaj_step.mjs"), str(path)], cwd=ROOT))
OUT = ROOT / "test"

# Chrome zainstalowany w systemie (pierwsza istniejąca ścieżka). Brak = Chromium z Playwrighta.
CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
]
CHROME = next((c for c in CHROME_PATHS if pathlib.Path(c).exists()), None)
CHROME_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
               "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]   # sztuczny mikrofon do testu dyktowania

# Kopia viewera z bibliotekami z node_modules zamiast z internetu
src = (ROOT / "index.html").read_text(encoding="utf-8")
src = src.replace("https://cdn.jsdelivr.net/npm/three@0.187.0/", f"http://localhost:{PORT}/node_modules/three/")
src = re.sub(r"https://cdn\.jsdelivr\.net/npm/occt-import-js@[\d.]+/", f"http://localhost:{PORT}/node_modules/occt-import-js/", src)
src = re.sub(r"https://cdn\.jsdelivr\.net/npm/three-mesh-bvh@[\d.]+/", f"http://localhost:{PORT}/node_modules/three-mesh-bvh/", src)
src = src.replace("import('./szkicownik/", "import('../szkicownik/")   # kopia strony leży w test/
src = src.replace("from './ikony.js'", "from '../ikony.js'").replace("from './tla.js'", "from '../tla.js'").replace("from './panele3d.js'", "from '../panele3d.js'").replace("from './manekin.js'", "from '../manekin.js'").replace("from './kartka.js'", "from '../kartka.js'").replace("from './montaz.js'", "from '../montaz.js'").replace("from './agent.js'", "from '../agent.js'")
(OUT / "index_local.html").write_text(src, encoding="utf-8")

IWER_JS = (ROOT / "node_modules" / "iwer" / "build" / "iwer.min.js").read_text(encoding="utf-8")
IWER_INIT = IWER_JS + """
window.__xrDevice = new IWER.XRDevice(IWER.metaQuest3);
window.__xrDevice.installRuntime({ forceInstall: true });
window.__xrDevice.stereoEnabled = false;
"""

checks = []
def check(name, ok, detail=""):
    checks.append((name, bool(ok), detail))
    print(("  OK   " if ok else "  BŁĄD ") + name + (f"  [{detail}]" if detail else ""))

# ---------------------------------------------------------------------------
# Atrapy usług Google (test nie loguje się do prawdziwego konta):
#  - logowanie Google (GIS) od razu zwraca token,
#  - Google Drive: mały „dysk” w pamięci: Mój dysk / Projekt_A / cad / test_zlozenie.step + Rama.SLDASM,
#  - Gemini: zwraca stały tekst „dyktowania”.
FAKE_GIS = """window.google = { accounts: { oauth2: {
  initTokenClient: (cfg) => ({ requestAccessToken: () => setTimeout(() => cfg.callback({ access_token: 'tok-test', expires_in: 3599 }), 20) }),
  revoke: (t, cb) => cb && cb() } } };"""
GEMINI_TEXT = "sprawdzić luz na prowadnicy"
FOLDER = "application/vnd.google-apps.folder"
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "GET,POST,PUT,PATCH,OPTIONS",
        "Access-Control-Expose-Headers": "Location"}

class GoogleMock:
    def __init__(self):
        self.files = {
            "fA": {"id": "fA", "name": "Projekt_A", "mimeType": FOLDER, "parents": ["root"]},
            "fC": {"id": "fC", "name": "cad", "mimeType": FOLDER, "parents": ["fA"]},
            "s1": {"id": "s1", "name": "test_zlozenie.step", "mimeType": "application/octet-stream", "parents": ["fC"], "size": str(STEP.stat().st_size)},
            "s2": {"id": "s2", "name": "Rama.SLDASM", "mimeType": "application/octet-stream", "parents": ["fC"], "size": "123456"},
            "x1": {"id": "x1", "name": "notatki.txt", "mimeType": "text/plain", "parents": ["fC"], "size": "10"},
            "p1": {"id": "p1", "name": "panorama.jpg", "mimeType": "image/jpeg", "parents": ["fC"], "size": "137316"},
        }
        self.uploads, self.gemini, self.n, self.wznawialne = [], [], 0, {}

    def path_of(self, fid):
        names = []
        while fid in self.files:
            names.insert(0, self.files[fid]["name"]); fid = self.files[fid]["parents"][0]
        return "/".join(names)

    def install(self, target):
        target.route("https://accounts.google.com/gsi/client", lambda r: r.fulfill(body=FAKE_GIS, content_type="text/javascript"))
        target.route("https://www.googleapis.com/**", self.drive)
        target.route("https://generativelanguage.googleapis.com/**", self.gem)

    def ok(self, route, data, ctype="application/json"):
        body = data if isinstance(data, (bytes, str)) else json.dumps(data)
        route.fulfill(status=200, body=body, content_type=ctype, headers=CORS)

    def drive(self, route):
        req = route.request
        if req.method == "OPTIONS": return route.fulfill(status=204, headers=CORS)
        u = urllib.parse.urlparse(req.url); qs = urllib.parse.parse_qs(u.query)
        if "upload_id" in qs and req.method == "PUT":       # wysyłka wznawialna: druga część (sam plik, bez logowania)
            meta = self.wznawialne.pop(qs["upload_id"][0])
            raw = req.post_data_buffer
            if "aktualizuj" in meta:                     # nowa treść istniejącego pliku (ten sam id)
                fid = meta["aktualizuj"]; self.files[fid]["dane"] = raw
                self.uploads.append({"name": self.files[fid]["name"], "path": self.path_of(fid), "jpeg": False, "dane": raw, "wznawialna": True, "aktualizacja": True})
                return self.ok(route, {"id": fid, "name": self.files[fid]["name"]})
            self.n += 1; fid = f"u{self.n}"
            self.files[fid] = {"id": fid, "name": meta["name"], "mimeType": meta.get("mimeType", ""), "parents": meta["parents"], "dane": raw, "size": str(len(raw))}
            self.uploads.append({"name": meta["name"], "path": self.path_of(fid), "jpeg": raw[:2] == b"\xff\xd8", "dane": raw, "wznawialna": True})
            return self.ok(route, {"id": fid, "name": meta["name"]})
        if req.headers.get("authorization") != "Bearer tok-test": return route.fulfill(status=401, body="{}", headers=CORS)
        mu = re.match(r"/upload/drive/v3/files/([^/]+)$", u.path)
        if mu and req.method == "PATCH" and qs.get("uploadType") == ["resumable"]:
            self.n += 1; uid = f"r{self.n}"
            self.wznawialne[uid] = {"aktualizuj": mu.group(1)}
            return route.fulfill(status=200, body="", headers={**CORS, "Location": f"https://www.googleapis.com/upload/drive/v3/files?upload_id={uid}"})
        if "/upload/drive/v3/files" in u.path and qs.get("uploadType") == ["resumable"]:
            self.n += 1; uid = f"r{self.n}"
            self.wznawialne[uid] = json.loads(req.post_data)
            return route.fulfill(status=200, body="", headers={**CORS, "Location": f"https://www.googleapis.com/upload/drive/v3/files?upload_id={uid}"})
        if "/upload/drive/v3/files" in u.path:
            raw = req.post_data_buffer
            meta = json.loads(re.search(rb"\r\n\r\n(\{.*?\})\r\n--", raw, re.S).group(1))
            dane = re.search(rb"\}\r\n--[^\r]+\r\nContent-Type: [^\r]+\r\n\r\n(.*)\r\n--[^\r]+--$", raw, re.S)
            self.n += 1; fid = f"u{self.n}"
            self.files[fid] = {"id": fid, "name": meta["name"], "mimeType": meta.get("mimeType", ""), "parents": meta["parents"], "dane": dane.group(1) if dane else b""}
            self.files[fid]["size"] = str(len(self.files[fid]["dane"]))
            self.uploads.append({"name": meta["name"], "path": self.path_of(fid), "jpeg": b"\xff\xd8" in raw, "dane": dane.group(1) if dane else b""})
            return self.ok(route, {"id": fid, "name": meta["name"]})
        m = re.match(r"/drive/v3/files/([^/]+)$", u.path)
        if m and qs.get("alt") == ["media"]:
            if m.group(1) == "p1":           # zdjęcie 360° na tło
                return self.ok(route, (ROOT / "tla" / "kosmos_planeta.jpg").read_bytes(), "image/jpeg")
            if "dane" in self.files.get(m.group(1), {}):   # plik wcześniej wysłany przez program (np. projekt .cadvr)
                return self.ok(route, self.files[m.group(1)]["dane"], "application/octet-stream")
            return self.ok(route, STEP.read_bytes(), "application/octet-stream")
        if u.path == "/drive/v3/files" and req.method == "POST":
            meta = json.loads(req.post_data)
            self.n += 1; fid = f"d{self.n}"
            self.files[fid] = {"id": fid, "name": meta["name"], "mimeType": meta["mimeType"], "parents": meta["parents"]}
            return self.ok(route, {"id": fid})
        if u.path == "/drive/v3/files":
            q = qs.get("q", [""])[0]
            parent = re.search(r"'([^']+)' in parents", q).group(1)
            name = re.search(r"name='((?:[^'\\]|\\.)*)'", q)
            res = [f for f in self.files.values() if f["parents"][0] == parent
                   and (not name or f["name"] == name.group(1)) and ("mimeType=" not in q or f["mimeType"] == FOLDER)
                   and ("mimeType!=" not in q or f["mimeType"] != FOLDER)]
            res = [{k: v for k, v in f.items() if k != "dane"} for f in res]
            res.sort(key=lambda f: (f["mimeType"] != FOLDER, f["name"]))
            return self.ok(route, {"files": res})
        route.fulfill(status=404, body="{}", headers=CORS)

    def gem(self, route):
        req = route.request
        if req.method == "OPTIONS": return route.fulfill(status=204, headers=CORS)
        body = json.loads(req.post_data)
        part = body["contents"][0]["parts"][1]["inline_data"]
        self.gemini.append({"key": req.headers.get("x-goog-api-key"), "mime": part["mime_type"], "len": len(part["data"]), "url": req.url})
        self.ok(route, {"candidates": [{"content": {"parts": [{"text": GEMINI_TEXT}]}}]})

# Ostrzeżenia znane i nieszkodliwe: odczyt pikseli przy zrzucie (Chrome bez GPU) oraz brak animacji
# przycisku menu w modelu kontrolera z emulatora.
# Atrapa panoramy z Poly Haven: najmniejszy poprawny plik Radiance HDR (4 × 2 piksele, bez kompresji)
HDR_TEST = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 4\n" + bytes([128, 160, 200, 129] * 8)

HARMLESS = [r"GPU stall due to ReadPixels", r"Could not find \w+ in the model"]
# Środowisko w chmurze bez dostępu do CDN modeli kontrolerów (na PC Roberta nie dotyczy)
if os.environ.get("HTTPS_PROXY"):
    HARMLESS += [r"ERR_TUNNEL_CONNECTION_FAILED", r"fetchProfile"]

def watch(page, errors):
    def on_console(m):
        if m.type in ("error", "warning") and not any(re.search(h, m.text) for h in HARMLESS):
            errors.append(f"{m.type}: {m.text}")
            if m.type == "error": print(f"  [konsola] {m.text[:400]}", flush=True)
    page.on("console", on_console)
    page.on("pageerror", lambda e: (errors.append(f"pageerror: {e}"), print(f"  [pageerror] {e}", flush=True)))

def wait_loaded(page):
    page.wait_for_function("['Wczytano','Błąd','Nie udało'].some(s => document.getElementById('status').textContent.startsWith(s))", timeout=90000)

def save_last_shot(page, path):
    """Zapisuje ostatni zrzut z pamięci przeglądarki do pliku; zwraca (szer, wys, kolor piksela w rogu)."""
    info = page.evaluate("""async () => {
        const list = await window.__viewer.shotStore.list();
        const r = list[list.length - 1];
        const bmp = await createImageBitmap(r.blob);
        const cv = document.createElement('canvas'); cv.width = bmp.width; cv.height = bmp.height;
        const ctx = cv.getContext('2d'); ctx.drawImage(bmp, 0, 0);
        const px = Array.from(ctx.getImageData(8, 8, 1, 1).data.slice(0, 3));
        const b64 = await new Promise(res => { const fr = new FileReader(); fr.onload = () => res(fr.result.split(',')[1]); fr.readAsDataURL(r.blob); });
        return { w: bmp.width, h: bmp.height, px, b64, name: r.name };
    }""")
    path.write_bytes(base64.b64decode(info["b64"]))
    return info

# ---------------------------------------------------------------------------
def test_pc(browser):
    print("\n=== CZĘŚĆ 1: PC ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.grant_permissions(["microphone"], origin=f"http://localhost:{PORT}")
    page = ctx.new_page()
    gm = GoogleMock(); gm.install(page)
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html")
    page.select_option("#upAxis", "Z")
    page.set_input_files("#fileInput", str(STEP))
    wait_loaded(page)
    status = page.inner_text("#status")
    print("STATUS:", status.replace("\n", " | "))
    info = page.evaluate("({n: window.__viewer.parts.length, names: window.__viewer.parts.map(p => p.path.join(' > ')), size: window.__viewer.modelSize.toArray()})")
    check("wczytano 4 części", info["n"] == 4, ", ".join(info["names"]))
    check("wymiary 400 × 265 × 300 mm", [round(v * 1000) for v in info["size"]] == [400, 265, 300], str([round(v * 1000) for v in info["size"]]))
    bvh = page.evaluate("window.__viewer.parts.every(p => !!p.mesh.geometry.boundsTree)")
    check("drzewo BVH zbudowane dla wszystkich części", bvh)

    page.mouse.click(820, 660)
    time.sleep(0.4)
    picked = page.inner_text("#pickedText") if page.is_visible("#picked") else ""
    check("klik myszą wskazuje część", "Plyta_bazowa" in picked, picked.replace("\n", " | "))

    page.evaluate("(() => { const i = document.getElementById('partColor'); i.value = '#ff0000'; i.dispatchEvent(new Event('change')); })()")
    col = page.evaluate("window.__viewer.parts.find(p => p.name === 'Plyta_bazowa').mesh.material.color.getHexString()")
    check("zmiana koloru części z panelu", col == "ff0000", col)
    page.keyboard.press("Control+z")
    col2 = page.evaluate("window.__viewer.parts.find(p => p.name === 'Plyta_bazowa').mesh.material.color.getHexString()")
    check("Ctrl+Z przywraca kolor", col2 != "ff0000", col2)

    page.evaluate("document.querySelector('#treeBox').open = true")
    page.click("#tree .node:nth-child(2) .ghost")
    op1 = page.evaluate("window.__viewer.parts.find(p => p.name === 'Plyta_bazowa').mesh.material.opacity")
    page.click("#partGhost")
    op2 = page.evaluate("window.__viewer.parts.find(p => p.name === 'Plyta_bazowa').mesh.material.opacity")
    check("PC: przycisk ◐ w drzewie i „Półprzezroczysta” w panelu części", abs(op1 - 0.3) < 1e-6 and op2 == 1, f"{op1} → {op2}")
    page.click("#partHide")
    hid = page.evaluate("!window.__viewer.parts.find(p => p.name === 'Plyta_bazowa').mesh.visible")
    page.keyboard.press("Control+z")
    back = page.evaluate("window.__viewer.parts.find(p => p.name === 'Plyta_bazowa').mesh.visible")
    check("PC: „Ukryj” w panelu części + Ctrl+Z", hid and back)
    page.evaluate("document.querySelector('#treeBox').open = false")

    page.click("#btnShot")
    page.wait_for_function("document.getElementById('shotCount').textContent === '1'", timeout=20000)
    shot = save_last_shot(page, OUT / "zrzut_pc.jpg")
    check("zrzut ekranu PC 1920×1080", shot["w"] == 1920 and shot["h"] == 1080, f"{shot['w']}×{shot['h']} {shot['name']}")
    # tło #1d2026 = (29, 32, 38); JPG może przesunąć o kilka jednostek
    check("kolory zrzutu jak na ekranie (tło)", all(abs(a - b) <= 6 for a, b in zip(shot["px"], (29, 32, 38))), str(shot["px"]))

    # --- drzewo złożenia ---
    r = page.evaluate("""(() => { const V = window.__viewer;
        const rows = V.treeRows.map(r => r.name);
        document.querySelector('#tree .node:nth-child(3) span').click();     // wybór w drzewie
        const sel = V.selectedObj && V.selectedObj.name;
        document.getElementById('treeOnly').click();
        const vis = V.parts.filter(p => { for (let o = p.mesh; o; o = o.parent) if (!o.visible) return false; return true; }).map(p => p.name);
        document.getElementById('treeAll').click();
        const all = V.parts.every(p => p.mesh.visible);
        return { rows, sel, vis, all }; })()""")
    check("drzewo złożenia: grupy i części", len(r["rows"]) >= 5 and "Modul_chwytaka" in r["rows"], ", ".join(r["rows"]))
    check("drzewo: „Tylko wybrana” zostawia jedną część", len(r["vis"]) == 1 and r["vis"][0] == r["sel"], f"{r['sel']} → {r['vis']}")
    check("drzewo: „Pokaż wszystko”", r["all"])

    # --- przekrój: płaszczyzna X przez środek; promień w odciętą połowę płyty nie trafia ---
    r = page.evaluate("""(() => { const V = window.__viewer, T3 = V.THREE;
        V.cadRoot.updateMatrixWorld(true);
        const p = V.cadRoot.localToWorld(new T3.Vector3(-0.15, -0.10, 0.0075));
        const o = p.clone().add(new T3.Vector3(0, 0.5, 0)), d = new T3.Vector3(0, -1, 0);
        const before = V.pick(o, d);
        document.getElementById('sectionBox').open = true;
        document.getElementById('secX').click();
        const after = V.pick(o, d);
        const p2 = V.cadRoot.localToWorld(new T3.Vector3(0.15, -0.10, 0.0075));
        const keep = V.pick(p2.clone().add(new T3.Vector3(0, 0.5, 0)), d);
        return { before: before && before.object.name, after: after && after.object.name, keep: keep && keep.object.name, on: V.section.on, axis: V.section.axis }; })()""")
    check("przekrój X włączony z panelu", r["on"] and r["axis"] == "X", str(r))
    check("przekrój: odcięta połowa nie da się wskazać, druga tak",
          r["before"] == "Plyta_bazowa" and r["after"] is None and r["keep"] == "Plyta_bazowa", str(r))
    page.evaluate("(() => { const s = document.getElementById('secPos'); s.value = '40'; s.dispatchEvent(new Event('input')); })()")
    off = page.evaluate("window.__viewer.sectionOffset()")
    check("suwak przesuwa przekrój (+40% połowy szerokości 400 mm z zapasem 2%)", abs(off - 0.0816) < 0.001, f"{off * 1000:.1f} mm")
    time.sleep(0.3)
    page.screenshot(path=str(OUT / "screenshot_przekroj.png"))
    page.evaluate("document.getElementById('secOn').click(); document.getElementById('sectionBox').open = false")

    # --- komentarz na PC: przycisk, klik w model, tekst, zapis ---
    page.click("#btnNote")
    page.mouse.click(820, 660)
    time.sleep(0.2)
    box = page.is_visible("#noteBox")
    page.fill("#noteText", "Tu dodać czujnik indukcyjny")
    page.click("#noteSave")
    r = page.evaluate("(() => { const n = window.__viewer.notes; return { n: n.length, text: n[0] && n[0].text, part: n[0] && n[0].part && n[0].part.name }; })()")
    check("PC: komentarz przyczepiony do części", box and r["n"] == 1 and r["text"] == "Tu dodać czujnik indukcyjny" and r["part"] == "Plyta_bazowa", str(r))
    page.keyboard.press("Control+z")
    check("Ctrl+Z cofa komentarz", page.evaluate("window.__viewer.notes.length") == 0)

    # --- Google Drive (atrapa): połączenie, przeglądanie, otwarcie STEP, zrzut wysłany do <projekt>/vr/screeny ---
    page.evaluate("document.getElementById('settingsBox').open = true; document.getElementById('cloudBox').open = true")
    page.fill("#setClientId", "test-client.apps.googleusercontent.com")
    page.fill("#setGeminiKey", "AIza-test")
    page.click("#setSave")
    page.click("#cloudConnect")
    page.wait_for_function("window.__viewer.drive.connected && window.__viewer.browser.items.length > 0", timeout=10000)
    check("Google Drive: połączenie i lista folderów", page.inner_text("#cloudFiles").startswith("📁 Projekt_A"), page.inner_text("#cloudFiles"))
    page.click("#cloudFiles .f >> text=Projekt_A")
    page.wait_for_function("document.getElementById('cloudFiles').textContent.includes('cad')")
    page.click("#cloudFiles .f >> text=cad")
    page.wait_for_function("document.getElementById('cloudFiles').textContent.includes('test_zlozenie')")
    listing = page.inner_text("#cloudFiles")
    check("lista pokazuje STEP i SolidWorks, ukrywa inne pliki",
          "test_zlozenie.step" in listing and "SolidWorks" in listing and "notatki" not in listing, listing.replace("\n", " | "))
    page.click("#cloudFiles .f >> text=test_zlozenie.step")
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Wczytano')", timeout=60000)
    proj = page.evaluate("window.__viewer.settings.project")
    check("plik z <projekt>/cad → folder projektu = Projekt_A", proj and proj["path"] == "Mój dysk/Projekt_A", str(proj))
    page.click("#btnShot")
    page.wait_for_function("document.getElementById('shotCount').textContent === '2'", timeout=20000)
    for _ in range(100):
        if len(gm.uploads) >= 2: break
        page.wait_for_timeout(100)
    paths = [x["path"] for x in gm.uploads]
    check("po połączeniu starszy zrzut dosłany sam (folder domyślny)", len(paths) >= 1 and paths[0].startswith("CAD VR Viewer/vr/screeny/zrzut_"), str(paths))
    check("nowy zrzut od razu w Projekt_A/vr/screeny", len(paths) == 2 and paths[1].startswith("Projekt_A/vr/screeny/zrzut_") and gm.uploads[1]["jpeg"], str(paths))
    page.wait_for_function("document.getElementById('cloudPending').textContent.includes('(0)')", timeout=10000)
    check("brak zaległych zrzutów", True)
    check("ostatnio otwierane: zapamiętany plik", page.evaluate("window.__viewer.recentList.map(r => r.name)") == ["test_zlozenie.step"])

    # --- dyktowanie (sztuczny mikrofon + atrapa Gemini) ---
    page.mouse.click(820, 660)
    page.click("#btnNote"); page.mouse.click(820, 660)
    page.click("#noteVoice"); time.sleep(1.2); page.click("#noteVoice")
    page.wait_for_function(f"document.getElementById('noteText').value.includes('{GEMINI_TEXT}')", timeout=10000)
    check("dyktowanie głosem przez Gemini", gm.gemini and gm.gemini[0]["key"] == "AIza-test" and gm.gemini[0]["mime"].startswith("audio/"),
          str(gm.gemini[:1]))
    page.click("#noteSave")
    check("komentarz z dyktowania zapisany", page.evaluate("window.__viewer.notes.length && window.__viewer.notes[0].text") == GEMINI_TEXT)

    # --- zdjęcie z dysku jako płytka w przestrzeni (PC) ---
    page.set_input_files("#zdjFile", str(ROOT / "tla" / "kosmos_planeta.jpg"))
    page.wait_for_function("window.__viewer.zdjecia.length === 1", timeout=10000)
    page.click("#zdjTlo"); page.click("#zdjPrzezr")
    r = page.evaluate("""(() => { const V = window.__viewer, z = V.zdjecia[0];
        return { box: getComputedStyle(document.getElementById('zdjBox')).display, bez: z.u.bezTla.value, op: z.mat.opacity }; })()""")
    check("PC: „Wstaw zdjęcie” — płytka w scenie, usuń białe tło, przezroczystość", r["box"] == "block" and r["bez"] and abs(r["op"] - 0.7) < 1e-6, str(r))
    page.evaluate("window.__viewer.pokazZdjeciePC(null)")
    vw = page.evaluate("[window.innerWidth, window.innerHeight]")
    page.mouse.click(vw[0] / 2, vw[1] / 2)
    r = page.evaluate("getComputedStyle(document.getElementById('zdjBox')).display")
    page.click("#zdjUsun")
    r2 = page.evaluate("window.__viewer.zdjecia.length")
    page.keyboard.press("Control+z")
    r3 = page.evaluate("window.__viewer.zdjecia.length")
    page.evaluate("(() => { const V = window.__viewer; V.akcjaZdjecia(V.zdjecia[0], 'usun'); V.undoStack.pop(); })()")
    check("PC: klik w zdjęcie pokazuje jego opcje; Usuń + Ctrl+Z", r == "block" and r2 == 0 and r3 == 1, f"{r} {r2} {r3}")

    # --- kilka plików w jednym złożeniu (drugi STEP + STL), zmiany, zapis jako STEP ---
    stl = OUT / "test_szescian.stl"
    zapisz_stl_szescian(stl)
    page.set_input_files("#fileAdd", [str(STEP), str(stl)])
    page.wait_for_function("window.__viewer.parts.length === 9", timeout=60000)
    r = page.evaluate("""(() => { const V = window.__viewer, s = V.parts.find(p => p.name === 'test_szescian');
        const bb = s.mesh.geometry.boundingBox;
        return { pliki: V.pliki.map(f => f.format), min: bb.min.toArray().map(v => Math.round(v * 1000)), max: bb.max.toArray().map(v => Math.round(v * 1000)),
                 status: document.getElementById('status').textContent }; })()""")
    check("„Dodaj plik”: drugi STEP i STL w jednym złożeniu (9 części)", r["pliki"] == ["step", "step", "stl"], r["status"].replace("\n", " | "))
    check("STL wczytany w mm (sześcian 50 mm w X = 500)", r["min"] == [500, 0, 0] and r["max"] == [550, 50, 50], f"{r['min']} – {r['max']}")
    page.evaluate("""(() => { const V = window.__viewer;
        const slup = V.parts.find(p => p.name === 'Slup'); slup.mesh.position.x += 0.1; slup.mesh.updateMatrix();
        const drugie = V.parts.filter(p => p.zr.plik === V.pliki[1].id);
        V.hideObjects([drugie.find(p => p.name === 'Silownik_DSNU').mesh]);
        const [k] = V.copyParts([drugie.find(p => p.name === 'Wspornik_L').mesh]); k.position.x += 0.2; k.updateMatrix(); })()""")
    with page.expect_download(timeout=120000) as d:
        page.click("#btnSaveStep")
    zapis = OUT / "zapis_pc.step"
    d.value.save_as(str(zapis))
    cz = czytaj_step(zapis)
    nazwy = sorted(c["nazwa"] for c in cz)
    slupy = sorted(round(c["min"][0]) for c in cz if c["nazwa"] == "Slup")
    wsp = sorted(round(c["min"][0]) for c in cz if c["nazwa"].startswith("Wspornik_L"))
    szes = [c for c in cz if c["nazwa"] == "test_szescian"]
    check("„Zapisz STEP”: całe złożenie (2 pliki + STL), bez ukrytej części, z kopią", len(cz) == 9 and nazwy.count("Silownik_DSNU") == 1 and "Wspornik_L (kopia)" in nazwy,
          ", ".join(nazwy))
    check("zapis STEP: przesunięta część i kopia w nowym położeniu", slupy == [-175, -75] and wsp == [50, 50, 250], f"słupy X {slupy}, wsporniki X {wsp}")
    check("zapis STEP: STL jako bryła w swoim miejscu", len(szes) == 1 and [round(v) for v in szes[0]["min"]] == [500, 0, 0], str(szes[:1]))

    # PC: „Bez przekroju”, tło z listy, suwak rozstrzelenia, błysk przy zrzucie
    page.evaluate("window.__viewer.selectObject(window.__viewer.parts.find(p => p.name === 'Slup').mesh)")
    page.click("#partNoSection")
    r1 = page.evaluate("({ bez: window.__viewer.parts.find(p => p.name === 'Slup').bezPrzekroju, btn: document.getElementById('secAll').disabled })")
    page.keyboard.press("Control+z")
    r2 = page.evaluate("window.__viewer.parts.find(p => p.name === 'Slup').bezPrzekroju")
    check("PC: „Bez przekroju” dla wybranej części, Ctrl+Z cofa", r1["bez"] and not r1["btn"] and not r2, f"{r1} → {r2}")
    page.evaluate("document.querySelector('#viewBox').open = true")
    page.select_option("#bgSelect", "gory")
    page.wait_for_function("window.__viewer.tlo.id === 'gory' && !window.__viewer.tlo.laduje", timeout=20000)
    page.evaluate("const e = document.getElementById('explode'); e.value = '50'; e.dispatchEvent(new Event('input'))")
    r = page.evaluate("({ f: window.__viewer.rozstrzel.f, bg: !!window.__viewer.scene.background.isTexture })")
    page.click("#btnShot")
    page.wait_for_function("window.__viewer.blysk", timeout=20000)
    page.screenshot(path=str(OUT / "screenshot_tlo.png"))
    check("PC: tło „Szczyt góry” z listy, suwak rozstrzelenia, błysk przy zrzucie", r["bg"] and abs(r["f"] - 0.5) < 1e-9, str(r))
    page.evaluate("const e = document.getElementById('explode'); e.value = '0'; e.dispatchEvent(new Event('input'))")
    page.evaluate("document.querySelector('#treeBox').open = true; document.querySelector('#shotsBox').open = true")
    page.screenshot(path=str(OUT / "screenshot.png"))
    page.close()
    ctx.close()
    check("PC: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
HELPERS = """
window.T = (() => {
  const V = window.__viewer, THREE = V.THREE, dev = window.__xrDevice;
  const frame = () => V.renderer.info.render.frame;
  const T = {
    async frames(n = 3) {                            // render stoi (wyjątek w pętli) → błąd zamiast zawieszenia testu
      const f0 = frame(), t0 = Date.now();
      while (frame() < f0 + n) { if (Date.now() - t0 > 15000) throw new Error('render stoi (brak klatek 15 s)'); await new Promise(r => setTimeout(r, 10)); }
    },
    ctrl(hand) { return V.controllers.find(c => c.userData.handed === hand); },
    // ustaw kontroler w punkcie eye (świat three.js) i skieruj promień na target
    pose(hand, eye, target) {
      const e = new THREE.Vector3(...eye), t = new THREE.Vector3(...(target || [eye[0], eye[1], eye[2] - 1]));
      const dir = t.clone().sub(e).normalize();
      const up = Math.abs(dir.y) > 0.95 ? new THREE.Vector3(0, 0, -1) : new THREE.Vector3(0, 1, 0);
      const q = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(e, t, up));
      const c = dev.controllers[hand];
      c.position.set(e.x - T.off.x, e.y - T.off.y, e.z - T.off.z);
      c.quaternion.set(q.x, q.y, q.z, q.w);
    },
    // końcówka narzędzia (3 cm przed kontrolerem) w punkcie p, promień w dół / do przodu
    tipAt(hand, p, dir = [0, 0, -1]) {               // odległość końcówki od kontrolera zależy od narzędzia
      const d = new THREE.Vector3(...dir).normalize();
      const off = -T.ctrl(hand).userData.tip.position.z;
      const eye = new THREE.Vector3(...p).addScaledVector(d, -off);
      T.pose(hand, eye.toArray(), eye.clone().add(d).toArray());
    },
    btn(hand, id, v) { dev.controllers[hand].updateButtonValue(id, v); },
    async click(hand, id) { T.btn(hand, id, 1); await T.frames(4); T.btn(hand, id, 0); await T.frames(4); },
    off: new THREE.Vector3(),
    // środek przycisku panelu w świecie
    palPoint(id) {
      const b = V.pal.buttons.find(b => b.id === id);
      const W = V.PAL.W, H = V.PAL.H;
      const g = V.pal.mesh.geometry.parameters;
      const lx = ((b.x + b.w / 2) / W - 0.5) * g.width, ly = (0.5 - (b.y + b.h / 2) / H) * g.height;
      V.pal.mesh.updateMatrixWorld(true);
      return V.pal.mesh.localToWorld(new THREE.Vector3(lx, ly, 0));
    },
    async palClick(id) {
      const p = T.palPoint(id);
      const n = new THREE.Vector3(0, 0, 1).transformDirection(V.pal.mesh.matrixWorld);
      T.pose('right', p.clone().addScaledVector(n, 0.25).toArray(), p.toArray());
      await T.frames(4);
      const hover = T.ctrl('right').userData.uiHover;
      await T.click('right', 'trigger');
      return hover;
    },
    // okienko przy części: promień na przycisk i spust
    async oknoClick(id) {
      await T.frames(2);
      const b = V.okno.buttons.find(b => b.id === id);
      if (!b) return 'brak:' + id;
      const g = V.okno.mesh.geometry.parameters;
      V.okno.mesh.updateMatrixWorld(true);
      const p = V.okno.mesh.localToWorld(new THREE.Vector3(((b.x + b.w / 2) / V.OKNO.W - 0.5) * g.width, (0.5 - (b.y + b.h / 2) / V.OKNO.H) * g.height, 0));
      const n = new THREE.Vector3(0, 0, 1).transformDirection(V.okno.mesh.matrixWorld);
      T.pose('right', p.clone().addScaledVector(n, 0.25).toArray(), p.toArray());
      await T.frames(4);
      const hover = T.ctrl('right').userData.uiHover;
      await T.click('right', 'trigger');
      return hover;
    },
    // promień z kierunku, z którego część widać jako pierwszą, i spust (narzędzie Wskaż)
    async wskaz(n) {
      const p = T.centerOf(n);
      for (const k of [[0, 0.3, 0.05], [0.05, 0.05, 0.3], [0.3, 0.05, 0.05], [-0.3, 0.05, 0.05], [0.05, 0.05, -0.3], [0.05, -0.3, 0.05]]) {
        const e = new THREE.Vector3(p.x + k[0], p.y + k[1], p.z + k[2]);
        const hit = V.pick(e, p.clone().sub(e));
        if (hit && hit.object.name === n) { T.pose('right', e.toArray(), p.toArray()); await T.frames(4); await T.click('right', 'trigger'); await T.frames(2); return true; }
      }
      return 'nie widać: ' + n;
    },
    // punkt modelu (współrzędne CAD w metrach) → świat
    cad(x, y, z) { V.cadRoot.updateMatrixWorld(true); return V.cadRoot.localToWorld(new THREE.Vector3(x, y, z)); },
    part(name) { return V.parts.find(p => p.name === name).mesh; },
    centerOf(name) { const b = new THREE.Box3().setFromObject(T.part(name)); return b.getCenter(new THREE.Vector3()); },
  };
  return T;
})();
"""

def test_xr(browser):
    print("\n=== CZĘŚĆ 2: GOGLE (emulator Meta Quest 3) ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.add_init_script(script=IWER_INIT)
    ctx.grant_permissions(["microphone"], origin=f"http://localhost:{PORT}")
    GoogleMock().install(ctx)
    ctx.route("https://dl.polyhaven.org/**", lambda r: r.fulfill(status=200, body=HDR_TEST, headers=CORS)
              if r.request.url.endswith("/2k/venice_sunset_2k.hdr") else r.fulfill(status=404, body="", headers=CORS))
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    check("wejście w tryb VR", True)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T; {js} }})()")

    # kalibracja: układ emulatora ↔ świat three.js
    off = E("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
               const p = T.ctrl('right').getWorldPosition(new V.THREE.Vector3());
               T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3); return T.off.toArray();""")
    print("  przesunięcie emulator→świat:", [round(v, 3) for v in off])
    E("T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);")

    check("panel narzędzi widoczny na lewym kontrolerze", E("return V.pal.mesh.visible && V.pal.mesh.parent === T.ctrl('left');"))
    hover = E("return await T.palClick('tool:rysuj');")
    check("klik promieniem w panel: Rysuj", E("return V.S.tool;") == "rysuj", f"hover={hover}")

    # rysowanie: łuk nad modelem
    n = E("""const c = T.cad(0, -0.1, 0.05);
             T.tipAt('right', c.toArray()); await T.frames(3);
             T.btn('right', 'trigger', 1); await T.frames(3);
             for (let i = 1; i <= 15; i++) { T.tipAt('right', [c.x + i * 0.008, c.y + Math.sin(i / 3) * 0.02, c.z]); await T.frames(2); }
             T.btn('right', 'trigger', 0); await T.frames(4);
             return V.strokes.length ? V.strokes[0].points.length : 0;""")
    check("rysowanie w powietrzu (1 linia)", E("return V.strokes.length;") == 1 and n >= 5, f"{n} punktów")
    r = E("const u = T.ctrl('right').userData; return [u.tip.position.z, u.ray.scale.z, u.cursor.visible];")
    check("Rysuj: kulka 8 cm przed kontrolerem, krótka linia do niej", abs(r[0] + 0.08) < 1e-9 and abs(r[1] - 0.08) < 1e-9 and r[2], str(r))

    E("await T.click('right', 'b-button');")
    check("przycisk B cofa rysunek", E("return V.strokes.length;") == 0)

    E("await T.click('right', 'a-button');")
    page.wait_for_function("document.getElementById('shotCount').textContent === '1'", timeout=20000)
    shot = save_last_shot(page, OUT / "zrzut_vr.jpg")
    check("przycisk A robi zrzut 1920×1080", shot["w"] == 1920 and shot["h"] == 1080, shot["name"])
    r = E("const jest = !!V.blysk; for (let k = 0; k < 40 && V.blysk && V.blysk.mesh.visible; k++) await T.frames(2); return { jest, zgasl: !!V.blysk && !V.blysk.mesh.visible };")
    check("zrzut: błysk po zrobieniu zdjęcia (gaśnie sam, nie ma go na zdjęciu)", r["jest"] and r["zgasl"], str(r))

    E("await T.click('left', 'x-button');")
    v1 = E("return V.pal.mesh.visible;")
    E("await T.click('left', 'x-button');")
    v2 = E("return V.pal.mesh.visible;")
    check("przycisk X chowa i pokazuje panel", (not v1) and v2)

    # chwytanie pojedynczej części (tryb Część): słup
    E("V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(2);")
    r = E("""const p0 = T.centerOf('Slup');
             T.tipAt('right', p0.toArray()); await T.frames(4);
             const hov = T.ctrl('right').userData.grabHover.map(m => m.name);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const held = T.ctrl('right').userData.held;
             T.tipAt('right', [p0.x + 0.1, p0.y, p0.z]); await T.frames(4);
             const p1 = T.centerOf('Slup');
             T.btn('right', 'squeeze', 0); await T.frames(4);
             return { hov, kind: held && held.kind, names: held && held.meshes ? held.meshes.map(m => m.name) : [],
                      dx: p1.x - p0.x, plate: T.centerOf('Plyta_bazowa').x, undo: V.undoStack.length };""")
    check("sfera przy słupie podświetla słup", r["hov"] == ["Slup"], str(r["hov"]))
    check("grip chwyta tylko słup", r["kind"] == "parts" and r["names"] == ["Slup"], str(r["names"]))
    check("słup przesunięty o 10 cm, płyta bez zmian", abs(r["dx"] - 0.1) < 0.005, f"dx={r['dx']:.4f}")

    # dwie ręce: powiększenie trzymanej części
    r = E("""const p0 = T.centerOf('Slup');
             const s0 = T.part('Slup').getWorldScale(new V.THREE.Vector3()).x;
             T.tipAt('right', p0.toArray()); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             T.pose('left', [p0.x - 0.15, p0.y, p0.z + 0.05]); await T.frames(3);
             T.btn('left', 'squeeze', 1); await T.frames(4);
             const two = !!V.twoHand;
             const rp = T.ctrl('right').getWorldPosition(new V.THREE.Vector3());
             const lp = T.ctrl('left').getWorldPosition(new V.THREE.Vector3());
             const away = lp.clone().sub(rp);                 // rozsuń ręce 2×
             T.pose('left', rp.clone().addScaledVector(away, 2).toArray()); await T.frames(5);
             const s1 = T.part('Slup').getWorldScale(new V.THREE.Vector3()).x;
             T.btn('left', 'squeeze', 0); T.btn('right', 'squeeze', 0); await T.frames(4);
             return { two, ratio: s1 / s0 };""")
    check("dwa gripy = tryb dwóch rąk", r["two"])
    check("rozsunięcie rąk 2× powiększa część 2×", abs(r["ratio"] - 2) < 0.1, f"×{r['ratio']:.2f}")
    E("V.paletteAction('reset:parts'); await T.frames(2);")

    # chwyt w pustym miejscu = cały model
    r = E("""const p0 = V.pivot.position.clone();
             T.pose('right', [0.6, 1.5, 0.2]); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const kind = T.ctrl('right').userData.held && T.ctrl('right').userData.held.kind;
             T.pose('right', [0.6, 1.7, 0.2]); await T.frames(4);
             const dy = V.pivot.position.y - p0.y;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             return { kind, dy };""")
    check("grip w pustym miejscu chwyta cały model", r["kind"] == "model" and abs(r["dy"] - 0.2) < 0.005, f"{r['kind']} dy={r['dy']:.3f}")
    E("await T.click('left', 'y-button');")
    check("przycisk Y resetuje pozycję modelu", E("return Math.abs(V.pivot.position.y - 1.1) < 1e-6;"))

    # miarka: dwa punkty na górnej powierzchni płyty, 100 mm od siebie (w układzie CAD)
    r = E("""V.paletteAction('tool:miarka'); await T.frames(2);
             const a = T.cad(-0.10, -0.10, 0.0075), b = T.cad(0.0, -0.10, 0.0075);
             T.pose('right', [a.x, a.y + 0.3, a.z], a.toArray()); await T.frames(4);
             T.btn('right', 'trigger', 1); await T.frames(4);
             T.pose('right', [b.x, b.y + 0.3, b.z], b.toArray()); await T.frames(5);
             T.btn('right', 'trigger', 0); await T.frames(4);
             return { n: V.measures.length, mm: V.measures.length ? V.measures[0].length() * 1000 : 0 };""")
    check("miarka mierzy 100 mm na płycie", r["n"] == 1 and abs(r["mm"] - 100) < 0.5, f"{r['mm']:.2f} mm")

    # malowanie części
    r = E("""V.paletteAction('tool:kolor'); V.paletteAction('color:3'); await T.frames(2);
             const a = T.cad(0.15, 0.10, 0.0075);
             T.pose('right', [a.x, a.y + 0.3, a.z], a.toArray()); await T.frames(4);
             await T.click('right', 'trigger');
             return T.part('Plyta_bazowa').material.color.getHexString();""")
    check("narzędzie Kolor maluje płytę na zielono", r == "34c759", r)

    # gumka: narysuj linię i zmaż ją
    r = E("""V.paletteAction('tool:rysuj'); await T.frames(2);
             const c = T.cad(0.1, 0.1, 0.06);
             T.tipAt('right', c.toArray()); await T.frames(3); T.btn('right', 'trigger', 1); await T.frames(3);
             for (let i = 1; i <= 8; i++) { T.tipAt('right', [c.x + i * 0.01, c.y, c.z]); await T.frames(2); }
             T.btn('right', 'trigger', 0); await T.frames(3);
             const before = V.strokes.length;
             V.paletteAction('tool:gumka'); await T.frames(2);
             T.tipAt('right', [c.x + 0.04, c.y, c.z]); await T.frames(3);
             T.btn('right', 'trigger', 1); await T.frames(4); T.btn('right', 'trigger', 0); await T.frames(3);
             return { before, after: V.strokes.length };""")
    check("gumka usuwa linię", r["before"] == 1 and r["after"] == 0, str(r))

    # grupa w sferze: duża sfera na module chwytaka łapie wspornik i siłownik
    r = E("""V.paletteAction('tool:wskaz'); V.paletteAction('grab:grupa'); V.S.sphere = 0.06; await T.frames(2);
             const c = T.centerOf('Silownik_DSNU').add(T.centerOf('Wspornik_L')).multiplyScalar(0.5);
             T.tipAt('right', c.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const held = T.ctrl('right').userData.held;
             const names = held && held.meshes ? held.meshes.map(m => m.name).sort() : [held && held.kind];
             T.btn('right', 'squeeze', 0); await T.frames(3);
             return names;""")
    check("tryb Grupa chwyta części w sferze", "Silownik_DSNU" in r and "Wspornik_L" in r and "Plyta_bazowa" not in r, str(r))

    # Wskaż + spust na części → okienko przy części: półprzezroczysta, bez przekroju, ukryj; B cofa
    r = E("""V.paletteAction('page:narzedzia'); V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(2);
             const w = await T.wskaz('Slup');
             const okno = V.okno.mesh.visible, page = V.pal.page, sel = V.selectedObj && V.selectedObj.name;
             const oko = V.renderer.xr.getCamera().getWorldPosition(new V.THREE.Vector3());
             const dOko = V.okno.mesh.position.distanceTo(oko), dCz = T.centerOf('Slup').distanceTo(oko);
             const h1 = await T.oknoClick('okno:ghost');
             const op = T.part('Slup').material.opacity;
             const h2 = await T.oknoClick('okno:przekroj');
             const bez = !!T.part('Slup').userData.part.bezPrzekroju && T.part('Slup').material.clippingPlanes === null;
             const przedHide = { vis: V.okno.mesh.visible, sel: V.selectedObj && V.selectedObj.name, msg: V.pal.msg };
             const h3 = await T.oknoClick('okno:hide');
             const hid = !T.part('Slup').visible, zamk = !V.okno.mesh.visible;
             await T.click('right', 'b-button');
             const back = T.part('Slup').visible;
             await T.click('right', 'b-button');
             const bez2 = !!T.part('Slup').userData.part.bezPrzekroju;
             await T.click('right', 'b-button');
             const op2 = T.part('Slup').material.opacity;
             await T.wskaz('Slup');
             const otw = V.okno.mesh.visible;
             T.pose('right', [0.6, 1.6, 0.3], [1.5, 2.5, 0.5]); await T.frames(3); await T.click('right', 'trigger');
             return { w, okno, page, sel, dOko, dCz, h1, h2, h3, przedHide, op, bez, hid, zamk, back, bez2, op2, otw, zamk2: !V.okno.mesh.visible };""")
    check("Wskaż + spust na części: okienko przy części (przed częścią, panel bez zmian)",
          r["okno"] and r["page"] == "narzedzia" and r["sel"] == "Slup" and r["dOko"] < r["dCz"], str(r))
    check("okienko: półprzezroczysta, bez przekroju, ukryj (zamyka okienko)",
          r["h1"] == "okno:ghost" and abs(r["op"] - 0.3) < 1e-6 and r["h2"] == "okno:przekroj" and r["bez"] and r["hid"] and r["zamk"], str(r))
    check("B ×3 cofa: ukrycie, bez przekroju, półprzezroczystość; spust obok zamyka okienko",
          r["back"] and not r["bez2"] and r["op2"] == 1 and r["otw"] and r["zamk2"], str(r))

    # przekrój, który nie tnie wybranej części (promień trafia ją po odciętej stronie)
    r = E("""V.setSectionAxis('X', 0); await T.frames(2);
             const c = T.centerOf('Slup');
             if (V.section.world.distanceToPoint(c) > 0) { V.paletteAction('sec:flip'); await T.frames(2); }
             const odcieta = V.section.world.distanceToPoint(c) < 0;
             const e = new V.THREE.Vector3(c.x, c.y + 0.4, c.z), d = new V.THREE.Vector3(0, -1, 0);
             const h0 = V.pick(e, d);
             V.ustawBezPrzekroju([T.part('Slup')], true); await T.frames(2);
             const h1 = V.pick(e, d);
             V.paletteAction('tool:przekroj'); await T.frames(3);
             const btn = V.pal.buttons.find(b => b.id === 'sec:wszystkie');
             const hv = await T.palClick('sec:wszystkie');
             const po = !!T.part('Slup').userData.part.bezPrzekroju;
             V.setSectionOn(false); V.paletteAction('tool:wskaz'); await T.frames(2);
             return { odcieta, h0: h0 && h0.object.name, h1: h1 && h1.object.name, btn: btn && btn.text, hv, po };""")
    check("przekrój: część „bez przekroju” jest cała i da się ją wskazać, „Tnij wszystko” przywraca",
          r["odcieta"] and r["h0"] != "Slup" and r["h1"] == "Slup" and r["hv"] == "sec:wszystkie" and not r["po"], str(r))

    r = E("""await T.palClick('page:drzewo');
             const i = V.treeRows.findIndex(x => x.name === 'Wspornik_L');
             const h = await T.palClick('tghost:' + i);
             const op = T.part('Wspornik_L').material.opacity;
             await T.palClick('tghost:' + i);
             const op2 = T.part('Wspornik_L').material.opacity;
             await T.palClick('page:narzedzia');
             return { h, op, op2 };""")
    check("drzewo w goglach: przycisk ◐ = półprzezroczysta", abs(r["op"] - 0.3) < 1e-6 and r["op2"] == 1, str(r))

    # grupowanie części w podglądzie: Wskaż + spust na części, „Zaznaczaj wiele”, druga część z drzewa, „Grupuj”;
    # grip na jednej przesuwa całą grupę; B cofa przesunięcie; „Rozgrupuj” rozbija grupę
    r = E("""V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(2);
             const wskaz = T.wskaz;
             await wskaz('Slup');
             const h = await T.oknoClick('okno:wiele');
             const w2 = await wskaz('Wspornik_L');
             const zazn = V.selectedMeshes.map(m => m.name).sort();
             const strona = V.okno.mesh.visible ? 'okno' : V.pal.page;
             await T.oknoClick('okno:grupuj');
             const g = V.grupyCzesci.length, wiele = V.S.wiele, wDrzewie = V.treeRows.some(x => x.name === 'Wspornik_L' && x.isPart);
             await T.oknoClick('okno:zamknij');
             const a0 = T.centerOf('Slup'), b0 = T.centerOf('Wspornik_L'), c0 = T.centerOf('Plyta_bazowa');
             T.tipAt('right', a0.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const held = T.ctrl('right').userData.held;
             const trzyma = held && held.meshes ? held.meshes.map(m => m.name).sort() : [];
             T.tipAt('right', [a0.x + 0.1, a0.y, a0.z]); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const da = T.centerOf('Slup').x - a0.x, db = T.centerOf('Wspornik_L').x - b0.x, dc = T.centerOf('Plyta_bazowa').x - c0.x;
             await T.click('right', 'b-button');
             const cofX = T.centerOf('Slup').x - a0.x;
             await wskaz('Slup');
             const zaznGr = V.selectedMeshes.length;
             await T.oknoClick('okno:rozgrupuj');
             const g2 = V.grupyCzesci.length;
             await T.oknoClick('okno:zamknij');
             return { h, w2, zazn, strona, g, wiele, trzyma, da, db, dc, cofX, zaznGr, g2 };""")
    check("podgląd: okienko — „Zaznaczaj wiele”, druga część spustem, „Grupuj”", r["h"] == "okno:wiele" and r["zazn"] == ["Slup", "Wspornik_L"] and r["g"] == 1 and not r["wiele"], str(r))
    check("podgląd: grip na części z grupy przesuwa całą grupę (reszta stoi)", r["trzyma"] == ["Slup", "Wspornik_L"] and abs(r["da"] - r["db"]) < 1e-6 and r["da"] > 0.01 and abs(r["dc"]) < 1e-9, str(r))
    check("podgląd: B cofa przesunięcie grupy, klik w część zaznacza całą grupę, „Rozgrupuj” ją rozbija",
          abs(r["cofX"]) < 1e-6 and r["zaznGr"] == 2 and r["g2"] == 0, str(r))

    # sfera łapie kilka części → zostają zaznaczone → „Grupuj zaznaczone” w panelu
    r = E("""V.paletteAction('page:narzedzia'); V.paletteAction('tool:wskaz'); V.paletteAction('grab:grupa'); V.S.sphere = 0.06; await T.frames(2);
             const c = T.centerOf('Silownik_DSNU').add(T.centerOf('Wspornik_L')).multiplyScalar(0.5);
             T.tipAt('right', c.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4); T.btn('right', 'squeeze', 0); await T.frames(3);
             const zazn = V.selectedMeshes.map(m => m.name).sort();
             const hv = await T.palClick('grp:grupuj');
             const g = V.grupyCzesci.length, cz = V.parts.filter(p => p.grupa).map(p => p.name).sort();
             await T.palClick('grp:rozgrupuj');
             const g2 = V.grupyCzesci.length;
             await T.palClick('grp:odznacz');
             V.paletteAction('grab:czesc');
             return { zazn, hv, g, cz, g2, sel: V.selectedMeshes.length };""")
    check("sfera: złapane części zostają zaznaczone, „Grupuj zaznaczone” robi z nich grupę",
          r["zazn"] == ["Silownik_DSNU", "Wspornik_L"] and r["hv"] == "grp:grupuj" and r["g"] == 1 and r["cz"] == r["zazn"] and r["g2"] == 0 and r["sel"] == 0, str(r))

    # rysunek (Rysuj) chwytany gripem jak część; gumka działa po przesunięciu; B cofa
    r = E("""V.paletteAction('tool:rysuj'); await T.frames(2);
             const c = T.centerOf('Plyta_bazowa').add(new V.THREE.Vector3(0, 0.15, 0.1));
             T.tipAt('right', c.toArray()); await T.frames(3);
             T.btn('right', 'trigger', 1); await T.frames(3);
             for (let i = 1; i <= 10; i++) { T.tipAt('right', [c.x + i * 0.008, c.y, c.z]); await T.frames(2); }
             T.btn('right', 'trigger', 0); await T.frames(3);
             const s = V.strokes[V.strokes.length - 1];
             const mid = s.root.localToWorld(s.points[Math.floor(s.points.length / 2)].clone());
             V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(2);
             T.tipAt('right', mid.toArray()); await T.frames(4);
             const pod = T.ctrl('right').userData.grabHover.includes(s.root);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const held = T.ctrl('right').userData.held;
             const trzyma = !!(held && held.meshes && held.meshes.includes(s.root));
             T.tipAt('right', [mid.x, mid.y + 0.1, mid.z]); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const nowy = s.root.localToWorld(s.points[Math.floor(s.points.length / 2)].clone());
             const dy = nowy.y - mid.y;
             await T.click('right', 'b-button');
             const cof = s.root.localToWorld(s.points[Math.floor(s.points.length / 2)].clone()).y - mid.y;
             await T.click('right', 'b-button');
             return { pod, trzyma, dy, cof, n: V.strokes.length };""")
    check("rysunek chwytany gripem i przesuwany (B cofa przesunięcie)", r["pod"] and r["trzyma"] and abs(r["dy"] - 0.1) < 0.005 and abs(r["cof"]) < 1e-6, str(r))

    # rysunki jak elementy: sfera łapie słup i dwa rysunki, wciśnięcie gałki = grupa; chwyt jednego = cała grupa;
    # spust = kopia całej grupy (jedno B cofa), gałka drugi raz = rozgrupuj
    r = E("""V.paletteAction('page:narzedzia'); V.paletteAction('tool:rysuj'); await T.frames(2);
             const c = T.centerOf('Slup');
             const rysuj = async (dy) => {
               T.tipAt('right', [c.x - 0.03, c.y + dy, c.z + 0.025]); await T.frames(3); T.btn('right', 'trigger', 1); await T.frames(3);
               for (let i = 1; i <= 6; i++) { T.tipAt('right', [c.x - 0.03 + i * 0.01, c.y + dy, c.z + 0.025]); await T.frames(2); }
               T.btn('right', 'trigger', 0); await T.frames(3);
             };
             const n0 = V.strokes.length;
             await rysuj(0.02); await rysuj(-0.02);
             const s1 = V.strokes[n0], s2 = V.strokes[n0 + 1], slup = T.part('Slup').userData.part;
             V.paletteAction('tool:wskaz'); V.paletteAction('grab:grupa'); V.S.sphere = 0.06; await T.frames(2);
             T.tipAt('right', c.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const held = T.ctrl('right').userData.held;
             const trzyma = held && held.meshes ? held.meshes.filter(m => m === s1.root || m === s2.root || m.name === 'Slup').length : 0;
             await T.click('right', 'thumbstick');
             const g = s1.grupa, wGrupie = !!g && s2.grupa === g && slup.grupa === g;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             // chwyt samego rysunku (tryb Część) → jedzie cała grupa
             V.paletteAction('grab:czesc'); await T.frames(2);
             const pkt = (s) => s.root.localToWorld(s.points[Math.floor(s.points.length / 2)].clone());
             const m1 = pkt(s1), a2 = pkt(s2), aS = T.centerOf('Slup');
             T.tipAt('right', m1.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const ile = T.ctrl('right').userData.held ? T.ctrl('right').userData.held.meshes.length : 0;
             T.tipAt('right', [m1.x + 0.05, m1.y, m1.z]); await T.frames(4);
             const d2 = pkt(s2).x - a2.x, dS = T.centerOf('Slup').x - aS.x;
             // spust = kopia całej grupy w miejscu
             const ns = V.strokes.length, np = V.parts.length;
             await T.click('right', 'trigger');
             const kopie = { rys: V.strokes.length - ns, cz: V.parts.length - np };
             const gk = V.strokes[V.strokes.length - 1].grupa, nowaGrupa = !!gk && gk !== g;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             await T.click('right', 'b-button');     // cofa przesunięcie
             await T.click('right', 'b-button');     // cofa kopię (części i rysunki naraz)
             const poB = { rys: V.strokes.length - ns, cz: V.parts.length - np };
             // gałka przy trzymaniu grupy = rozgrupuj
             T.tipAt('right', pkt(s1).toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             await T.click('right', 'thumbstick');
             const rozgr = !s1.grupa && !s2.grupa && !slup.grupa;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             V.paletteAction('clear:strokes'); await T.frames(2);
             return { trzyma, wGrupie, ile, d2, dS, kopie, nowaGrupa, poB, rozgr };""")
    check("rysunki jak elementy: sfera + wciśnięcie gałki = grupa (słup + 2 rysunki)", r["trzyma"] == 3 and r["wGrupie"], str(r))
    check("chwyt jednego rysunku przesuwa całą grupę (rysunki i część)", r["ile"] >= 3 and abs(r["d2"] - 0.05) < 0.003 and abs(r["dS"] - 0.05) < 0.003, str(r))
    check("spust przy trzymanej grupie = kopia całej grupy (nowa grupa), jedno B cofa całą kopię",
          r["kopie"] == {"rys": 2, "cz": 1} and r["nowaGrupa"] and r["poB"] == {"rys": 0, "cz": 0}, str(r))
    check("gałka przy trzymanej grupie = rozgrupuj", r["rozgr"], str(r))

    # rozstrzelenie modelu (zakładka Widok) i złożenie z powrotem
    r = E("""const h = await T.palClick('page:widok');
             const c0 = Object.fromEntries(V.parts.map(p => [p.name, T.centerOf(p.name)]));
             for (let k = 0; k < 3; k++) await T.palClick('roz:+');
             const f = V.rozstrzel.f;
             const sr = V.parts.reduce((s, p) => s.add(c0[p.name]), new V.THREE.Vector3()).divideScalar(V.parts.length);
             const dalej = V.parts.every(p => T.centerOf(p.name).distanceTo(sr) >= c0[p.name].distanceTo(sr) - 1e-6);
             const ruch = Math.max(...V.parts.map(p => T.centerOf(p.name).distanceTo(c0[p.name])));
             await T.palClick('roz:0');
             const wrocily = Math.max(...V.parts.map(p => T.centerOf(p.name).distanceTo(c0[p.name])));
             return { h, f, dalej, ruch, wrocily };""")
    check("rozstrzelenie: części odsuwają się od środka, „Złóż” wraca na miejsce",
          r["h"] == "page:widok" and abs(r["f"] - 0.3) < 1e-9 and r["dalej"] and r["ruch"] > 0.01 and r["wrocily"] < 1e-6, str(r))

    # Belka: spust w A, przeciągnij do B, puść → bryła o przekroju a × b (gałki zmieniają wymiary), okrąg; zapis STEP; B cofa
    r = E("""V.paletteAction('page:narzedzia'); await T.frames(3); const h = await T.palClick('tool:belka'); await T.frames(2);
             const n0 = V.parts.length, s0 = V.pivot.scale.x;
             const A = T.centerOf('Plyta_bazowa').add(new V.THREE.Vector3(0, 0.12, 0.12));
             T.tipAt('right', A.toArray()); await T.frames(3);
             const kursor = T.ctrl('right').userData.cursor.visible;
             // prawa gałka w górę = większy bok a
             window.__xrDevice.controllers.right.updateAxes('thumbstick', 0, -1); await T.frames(12);
             window.__xrDevice.controllers.right.updateAxes('thumbstick', 0, 0); await T.frames(2);
             const a = V.S.belka.a;
             V.S.belka.a = 30; V.S.belka.b = 10;
             T.btn('right', 'trigger', 1); await T.frames(3);
             for (let i = 1; i <= 10; i++) { T.tipAt('right', [A.x + i * 0.02, A.y + i * 0.0004, A.z]); await T.frames(2); }
             const podglad = !!(V.belkaPodglad && V.belkaPodglad.visible);
             T.btn('right', 'trigger', 0); await T.frames(3);
             const p = V.parts[V.parts.length - 1];
             const os = new V.THREE.Vector3(0, 1, 0).applyQuaternion(p.mesh.quaternion);
             return { h, kursor, a, podglad, n: V.parts.length - n0, nazwa: p.name, def: p.zr.def, os: os.toArray().map(v => Math.round(v * 1e6) / 1e6),
                      oczekL: Math.round(0.2 / s0 * 1000), galaz: p.path[0] };""")
    d = r["def"]
    check("Belka: kursor na czubku, prawa gałka zmienia bok a", r["h"] == "tool:belka" and r["kursor"] and r["a"] > 20, str(r))
    check("Belka: A → B tworzy bryłę 30 × 10 mm na długości ruchu, kierunek przyciągnięty do osi X",
          r["podglad"] and r["n"] == 1 and r["nazwa"].startswith("Belka") and r["galaz"] == "Belki" and d["typ"] == "prostopadloscian"
          and d["dx"] == 30 and d["dz"] == 10 and abs(d["dy"] - r["oczekL"]) <= 2 and abs(abs(r["os"][0]) - 1) < 1e-6, str(r))
    with page.expect_download(timeout=180000) as dl:
        E("await V.zapiszStep(false);")
    zapis = OUT / "zapis_belka.step"
    dl.value.save_as(str(zapis))
    cz = [c for c in czytaj_step(zapis) if c["nazwa"].startswith("Belka")]
    dlug = [round(c["max"][0] - c["min"][0]) for c in cz]
    check("Belka w zapisanym STEP (prawdziwa bryła, długość jak w goglach)", len(cz) == 1 and abs(dlug[0] - d["dy"]) <= 1, f"{[c['nazwa'] for c in cz]} {dlug}")
    r = E("""const n0 = V.parts.length;
             const h = await T.palClick('belka:okrag');
             const A = T.centerOf('Plyta_bazowa').add(new V.THREE.Vector3(0.05, 0.05, 0.12));
             T.tipAt('right', A.toArray()); await T.frames(3);
             T.btn('right', 'trigger', 1); await T.frames(3);
             for (let i = 1; i <= 8; i++) { T.tipAt('right', [A.x, A.y + i * 0.015, A.z]); await T.frames(2); }
             T.btn('right', 'trigger', 0); await T.frames(3);
             const p = V.parts[V.parts.length - 1];
             const def = p.zr.def;
             await T.click('right', 'b-button'); await T.click('right', 'b-button');
             await T.palClick('belka:prostokat'); V.paletteAction('tool:wskaz'); V.paletteAction('page:widok'); await T.frames(3);
             return { h, def, n: V.parts.length - n0 };""")
    check("Belka okrągła (Ø 20 mm, pionowo); B dwa razy usuwa obie belki", r["h"] == "belka:okrag" and r["def"]["typ"] == "walec" and r["def"]["r"] == 10 and r["n"] == -1, str(r))

    # tła: generowane (kosmos), zdjęcie z repozytorium (planeta), z internetu (atrapa Poly Haven)
    r = E("""const w = async (warunek) => { for (let k = 0; k < 200 && !warunek(); k++) await new Promise(r => setTimeout(r, 50)); await T.frames(2); };
             const h1 = await T.palClick('tlo:kosmos'); await w(() => !V.tlo.laduje);
             const kosmos = V.tlo.id === 'kosmos' && V.scene.background && V.scene.background.isTexture && V.scene.background.image.width === 4096;
             await T.palClick('tlo:planeta'); await w(() => !V.tlo.laduje);
             const planeta = V.tlo.id === 'planeta' && V.scene.background.image.width === 2048;
             const mini = V.pal.buttons.filter(b => b.kind === 'thumb' && b.img).length;
             await T.palClick('widok:net'); await T.frames(2);
             const h3 = await T.palClick('tlonet:venice_sunset'); await w(() => !V.tlo.laduje);
             const net = V.tlo.id === 'net:venice_sunset' && V.scene.background.isDataTexture;
             await T.palClick('widok:glowne');
             await T.palClick('tloobrot');
             const obrot = Math.round(V.scene.backgroundRotation.y * 180 / Math.PI);
             const pamiec = JSON.parse(localStorage.getItem('cad-vr-viewer-ustawienia')).tlo;
             await T.palClick('tlo:szary'); await w(() => !V.tlo.laduje);
             const szary = !V.scene.background.isTexture;
             await T.palClick('page:narzedzia');
             return { h1, kosmos, planeta, mini, h3, net, obrot, pamiec, szary };""")
    check("tło: Kosmos (rysowane), Planeta (zdjęcie), miniatury w panelu", r["h1"] == "tlo:kosmos" and r["kosmos"] and r["planeta"] and r["mini"] >= 7, str(r))
    check("tło z internetu (Poly Haven, HDR) + obrót tła, wybór zapamiętany", r["net"] and r["obrot"] == 45 and r["pamiec"] == "net:venice_sunset" and r["szary"], str(r))


    # kropka celowania na panelu, tło warsztat, tryb hologramu (projektor), Szkicownik w panelu narzędzi
    r = E("""await T.palClick('page:widok'); await T.frames(2);
             const w = async (warunek) => { for (let k = 0; k < 200 && !warunek(); k++) await new Promise(r => setTimeout(r, 50)); await T.frames(2); };
             const p = T.palPoint('tlo:warsztat');
             T.pose('right', p.clone().add(new V.THREE.Vector3(0, 0.1, 0.25)).toArray(), p.toArray()); await T.frames(4);
             const u = T.ctrl('right').userData;
             const kropka = u.kropka.visible && u.kropka.position.distanceTo(p) < 0.03, promien = u.ray.material.color.getHex() !== 0xffffff;
             await T.click('right', 'trigger'); await w(() => !V.tlo.laduje);
             const warsztat = V.tlo.id === 'warsztat' && V.scene.background.isTexture;
             await T.palClick('holo'); await T.frames(12);
             const m = T.part('Slup').material;
             const holoWl = V.holo.wl && m.transparent && m.blending === V.THREE.AdditiveBlending && V.holo.projektor && V.holo.projektor.visible;
             const pod = V.holo.projektor.position.y < T.centerOf('Plyta_bazowa').y;
             await T.palClick('holo'); await T.frames(3);
             const wyl = !V.holo.wl && !T.part('Slup').material.transparent && !V.holo.projektor.visible;
             await T.palClick('tlo:szary'); await w(() => !V.tlo.laduje);
             await T.palClick('page:narzedzia'); await T.frames(3);
             const szk = !!V.pal.buttons.find(b => b.id === 'tryb:szkicownik' && b.y < 500);
             return { kropka, promien, warsztat, holoWl, pod, wyl, szk };""")
    check("panel: kropka celowania w miejscu trafienia, promień zmienia kolor nad panelem", r["kropka"] and r["promien"], str(r))
    check("tło „Warsztat hi‑tech”; tryb hologramu: części świecą, projektor pod modelem, wyłączenie przywraca", r["warsztat"] and r["holoWl"] and r["pod"] and r["wyl"], str(r))
    check("Szkicownik jako przycisk w karcie narzędzi", r["szk"], str(r))
    # trzymasz część: prawy spust = kopia w tym miejscu (dalej trzymasz oryginał), A = ukryj; B cofa
    shots0 = page.inner_text("#shotCount")
    r = E("""const p0 = T.centerOf('Slup'), n0 = V.parts.length;
             T.tipAt('right', p0.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             T.tipAt('right', [p0.x + 0.1, p0.y, p0.z]); await T.frames(4);
             await T.click('right', 'trigger');
             T.tipAt('right', [p0.x + 0.2, p0.y, p0.z]); await T.frames(4);
             const kop = V.parts.find(p => p.name === 'Slup (kopia)');
             const ck = kop ? new V.THREE.Box3().setFromObject(kop.mesh).getCenter(new V.THREE.Vector3()) : null;
             const cs = T.centerOf('Slup');
             const wDrzewie = V.treeRows.findIndex(x => x.name === 'Slup (kopia)') === V.treeRows.findIndex(x => x.name === 'Slup') + 1;
             await T.click('right', 'a-button');
             const hidden = !T.part('Slup').visible, held = !!T.ctrl('right').userData.held;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const n1 = V.parts.length - n0;
             for (let k = 0; k < 3; k++) await T.click('right', 'b-button');
             return { n1, dxKop: ck ? ck.x - p0.x : null, dxSlup: cs.x - p0.x, wDrzewie, hidden, held,
                      n2: V.parts.length - n0, vis: T.part('Slup').visible, dxPo: T.centerOf('Slup').x - p0.x };""")
    check("trzymana część + prawy spust = kopia w miejscu, oryginał dalej w ręce",
          r["n1"] == 1 and r["dxKop"] is not None and abs(r["dxKop"] - 0.1) < 0.005 and abs(r["dxSlup"] - 0.2) < 0.005 and r["wDrzewie"], str(r))
    check("trzymana część + A = ukryta (bez zrzutu ekranu)", r["hidden"] and not r["held"] and page.inner_text("#shotCount") == shots0, str(r))
    check("B ×3 cofa: ukrycie, przesunięcie, kopię", r["n2"] == 0 and r["vis"] and abs(r["dxPo"]) < 0.005, str(r))

    # --- zakładka Drzewo: pokaż/ukryj i wybór części promieniem ---
    r = E("""V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(2);
             const h1 = await T.palClick('page:drzewo');
             const i = V.treeRows.findIndex(r => r.name === 'Slup');
             const h2 = await T.palClick('tvis:' + i);
             const hidden = !T.part('Slup').visible;
             await T.palClick('tvis:' + i);
             await T.palClick('tsel:' + V.treeRows.findIndex(r => r.name === 'Wspornik_L'));
             return { h1, h2, page: V.pal.page, hidden, shown: T.part('Slup').visible, sel: V.selectedObj && V.selectedObj.name };""")
    check("zakładka Drzewo w goglach", r["page"] == "drzewo" and r["h1"] == "page:drzewo", str(r))
    check("drzewo w goglach: ukryj / pokaż część", r["hidden"] and r["shown"], str(r))
    check("drzewo w goglach: wybór części", r["sel"] == "Wspornik_L", str(r))

    # --- Menu → Ostatnie pliki → otwarcie modelu w goglach ---
    r = E("""await T.palClick('page:menu');
             const h = await T.palClick('menu:recent');
             const old = V.cadRoot;
             const n = V.recentList.length;
             await T.palClick('rec:0');
             for (let k = 0; k < 400 && V.cadRoot === old; k++) await new Promise(r => setTimeout(r, 50));
             await T.frames(3);
             return { h, n, reloaded: V.cadRoot !== old, parts: V.parts.length, page: V.pal.page };""")
    check("menu w goglach: ostatnie pliki → wczytanie modelu", r["reloaded"] and r["parts"] == 4 and r["page"] == "narzedzia", str(r))

    # --- Komentarz w goglach: spust na płycie, przeciągnięcie, klawiatura w panelu ---
    r = E("""await T.palClick('tool:komentarz');
             const a = T.cad(0.15, 0.10, 0.0075);
             T.pose('right', [a.x, a.y + 0.3, a.z], a.toArray()); await T.frames(4);
             T.btn('right', 'trigger', 1); await T.frames(4);
             T.pose('right', [a.x, a.y + 0.3, a.z], [a.x + 0.12, a.y + 0.15, a.z]); await T.frames(5);
             T.btn('right', 'trigger', 0); await T.frames(4);
             const page = V.pal.page, n = V.notes.length;
             const nt = V.notes[0];
             const drag = nt ? nt.pos.distanceTo(nt.anchor) : 0;
             for (const k of ['t', 'e', 's', 't', 'space', 'shift', 'ą']) await T.palClick('kb:' + k);
             const typed = V.edit && V.edit.text;
             await T.palClick('kb:done');
             return { page, n, drag, typed, text: nt && nt.text, part: nt && nt.part && nt.part.name, page2: V.pal.page, undo: V.undoStack.length };""")
    check("komentarz: spust na części otwiera klawiaturę", r["page"] == "klawiatura" and r["n"] == 1, str(r))
    check("komentarz: płytka przeciągnięta od punktu (strzałka)", r["drag"] > 0.05, f"{r['drag']:.3f} m (CAD)")
    check("klawiatura w goglach: „test Ą”", r["text"] == "test Ą" and r["part"] == "Plyta_bazowa" and r["page2"] == "narzedzia", str(r))

    # klik w płytkę = edycja, „Mów” (sztuczny mikrofon + atrapa Gemini)
    r = E("""V.settings.geminiKey = 'AIza-test';
             const nt = V.notes[0];
             const p = nt.plate.getWorldPosition(new V.THREE.Vector3());
             T.pose('right', [p.x + 0.05, p.y + 0.02, p.z + 0.3], p.toArray()); await T.frames(4);
             const hit = T.ctrl('right').userData.noteHit && T.ctrl('right').userData.noteHit.note.num;
             await T.click('right', 'trigger');
             const editing = V.edit && !V.edit.isNew && V.edit.note === nt;
             for (let k = 0; k < 60 && !V.voice.active; k++) await new Promise(r => setTimeout(r, 50));
             const sam = V.voice.active;                       // w goglach słucha od razu (CONFIG.DYKTUJ_OD_RAZU_GOGLE)
             await new Promise(r => setTimeout(r, 1200));
             await T.palClick('kb:voice');
             for (let k = 0; k < 200 && !(V.edit && V.edit.text.includes('luz')); k++) await new Promise(r => setTimeout(r, 50));
             await T.palClick('kb:done');
             return { hit, editing, sam, text: nt.text };""")
    check("klik promieniem w płytkę = edycja komentarza", r["hit"] == 1 and r["editing"], str(r))
    check("w goglach edytor słucha od razu, „Stop” dopisuje podyktowany tekst", r["sam"] and r["text"] == "test Ą " + GEMINI_TEXT, str(r))

    # --- Przekrój: „nóż” w ręce (przyciąga do osi X), przyciski osi ---
    r = E("""await T.palClick('tool:przekroj');
             const c = T.centerOf('Plyta_bazowa');
             const tip = [c.x + 0.05, c.y + 0.1, c.z];
             T.tipAt('right', tip, [0, 0, -1]); await T.frames(3);
             T.btn('right', 'trigger', 1); await T.frames(4); T.btn('right', 'trigger', 0); await T.frames(3);
             V.cadRoot.updateMatrixWorld(true);
             const exp = V.cadRoot.worldToLocal(new V.THREE.Vector3(...tip)).x - V.cadBox.getCenter(new V.THREE.Vector3()).x;
             const res = { on: V.section.on, axis: V.section.axis, off: V.sectionOffset(), exp, vis: V.section.vis.visible };
             await T.palClick('sec:Z');
             res.axis2 = V.section.axis;
             return res;""")
    check("narzędzie Przekrój: płaszczyzna z kontrolera, przyciągnięta do osi X",
          r["on"] and r["axis"] == "X" and abs(r["off"] - r["exp"]) < 0.002 and r["vis"], str(r))
    check("przycisk osi Z w panelu", r["axis2"] == "Z", str(r))
    E("V.paletteAction('sec:X'); V.paletteAction('tool:wskaz'); await T.frames(2);")

    # widok z „gogli”: panel narzędzi i model
    E("""V.paletteAction('grab:czesc'); V.paletteAction('tool:rysuj');
         T.pose('left', [-0.12, 1.32, -0.35], [-0.12, 1.25, -0.9]); T.pose('right', [0.15, 1.3, -0.4], [-0.1, 1.35, -0.4]);
         await T.frames(8);""")
    page.screenshot(path=str(OUT / "screenshot_vr.png"))
    page.close()
    ctx.close()
    check("VR: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
def test_xr_menu(browser):
    print("\n=== CZĘŚĆ 3: GOGLE BEZ MODELU — menu, plik z Google Drive, zrzut do chmury ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.add_init_script(script=IWER_INIT + """
      localStorage.setItem('cad-vr-viewer-token', JSON.stringify({ token: 'tok-test', expires: Date.now() + 3600e3 }));
      localStorage.setItem('cad-vr-viewer-ustawienia', JSON.stringify({ clientId: 'test-client', autoUpload: true }));""")
    gm = GoogleMock(); gm.install(ctx)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html")
    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T; {js} }})()")
    E("T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);")
    check("VR bez modelu: panel otwiera się na Menu", E("return V.pal.page === 'menu' && V.pal.mesh.visible;"))

    wait_items = "for (let k = 0; k < 200 && (V.browser.loading || !V.browser.items.length); k++) await new Promise(r => setTimeout(r, 50)); await T.frames(3);"
    r = E(f"""const h = await T.palClick('menu:drive'); {wait_items}
              const top = V.browser.items.map(i => i.name);
              await T.palClick('drvi:0'); {wait_items}
              await T.palClick('drvi:0'); {wait_items}
              const names = V.browser.items.map(i => i.name);
              const sw = names.indexOf('Rama.SLDASM');
              const swHover = await T.palClick('drvi:' + sw);
              return {{ h, top, names, swHover, path: V.browser.stack.map(s => s.name).join('/') }};""")
    check("menu → Google Drive: lista folderów w goglach", r["top"] == ["Projekt_A"] and r["path"] == "Mój dysk/Projekt_A/cad", str(r))
    check("plik SolidWorks wyszarzony (nie da się kliknąć)", r["swHover"] is None and "Rama.SLDASM" in r["names"], str(r))
    r = E("""const i = V.browser.items.findIndex(x => x.name === 'test_zlozenie.step');
             await T.palClick('drvi:' + i);
             for (let k = 0; k < 600 && !V.cadRoot; k++) await new Promise(r => setTimeout(r, 50));
             await T.frames(3);
             return { parts: V.parts.length, page: V.pal.page, proj: V.settings.project && V.settings.project.path };""")
    check("otwarcie STEP z Google Drive w goglach", r["parts"] == 4 and r["page"] == "narzedzia" and r["proj"] == "Mój dysk/Projekt_A", str(r))
    E("await T.click('right', 'a-button');")
    for _ in range(150):                 # page.wait_for_timeout: w tym czasie działają atrapy Google
        if gm.uploads: break
        page.wait_for_timeout(100)
    check("zrzut z gogli (A) od razu w Projekt_A/vr/screeny", len(gm.uploads) == 1 and gm.uploads[0]["path"].startswith("Projekt_A/vr/screeny/"), str(gm.uploads))
    r = E(f"""await T.palClick('page:widok');
              const h = await T.palClick('tlodrive'); {wait_items}
              const names = V.browser.items.map(i => i.name), tryb = V.browser.tryb;
              await T.palClick('drvi:' + names.indexOf('panorama.jpg'));
              for (let k = 0; k < 200 && V.tlo.id !== 'wlasne'; k++) await new Promise(r => setTimeout(r, 50));
              await T.frames(3);
              return {{ h, names, tryb, id: V.tlo.id, page: V.pal.page, bg: !!(V.scene.background && V.scene.background.isTexture) }};""")
    check("tło: własne zdjęcie 360° z Google Drive (lista pokazuje zdjęcia)",
          r["h"] == "tlodrive" and r["tryb"] == "obraz" and "panorama.jpg" in r["names"] and "test_zlozenie.step" not in r["names"]
          and r["id"] == "wlasne" and r["bg"] and r["page"] == "widok", str(r))
    # zdjęcie / szkic z Google Drive w przestrzeni: Menu → Zdjęcie → lista → płytka przed oczami
    r = E(f"""V.paletteAction('page:menu'); await T.frames(3);
              const h = await T.palClick('menu:zdjecie'); {wait_items}
              const names = V.browser.items.map(i => i.name), tryb = V.browser.tryb, cel = V.browser.cel;
              await T.palClick('drvi:' + names.indexOf('panorama.jpg'));
              for (let k = 0; k < 200 && !V.zdjecia.length; k++) await new Promise(r => setTimeout(r, 50));
              await T.frames(3);
              const z = V.zdjecia[0];
              const oko = V.renderer.xr.getCamera().getWorldPosition(new V.THREE.Vector3());
              return {{ h, names, tryb, cel, ile: V.zdjecia.length, odl: z ? z.root.position.distanceTo(oko) : -1,
                       szer: z ? z.root.scale.x : 0, prop: z ? z.root.scale.x / z.root.scale.y : 0, tlo: V.tlo.id, view: V.pal.menuView, tryb2: V.browser.tryb }};""")
    check("zdjęcie z Google Drive: Menu → Zdjęcie → płytka przed oczami",
          r["h"] == "menu:zdjecie" and r["tryb"] == "obraz" and r["cel"] == "zdjecie" and "panorama.jpg" in r["names"]
          and r["ile"] == 1 and 0.5 < r["odl"] < 0.9 and abs(r["szer"] - 0.4) < 1e-6 and abs(r["prop"] - 2) < 0.05
          and r["tlo"] == "wlasne" and r["view"] == "glowne" and r["tryb2"] == "cad", str(r))
    r = E("""V.paletteAction('page:narzedzia'); V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); S0 = null; await T.frames(2);
             const z = V.zdjecia[0], c = z.root.position.clone();
             const n = new V.THREE.Vector3(0, 0, 1).applyQuaternion(z.root.quaternion);
             const celuj = async () => { T.pose('right', c.clone().addScaledVector(n, 0.3).add(new V.THREE.Vector3(0.05, 0.03, 0)).toArray(), c.clone().add(new V.THREE.Vector3(0.05, 0.03, 0)).toArray()); await T.frames(4); };
             await celuj();
             const trafia = !!T.ctrl('right').userData.zdjHit;
             await T.click('right', 'trigger'); await T.frames(3);
             const okno = V.okno.mesh.visible && V.okno.obj === z.root;
             const h1 = await T.oknoClick('okno:zd:tlo');
             const bezTla = z.u.bezTla.value;
             const h2 = await T.oknoClick('okno:zd:przezr');
             const op = z.mat.opacity;
             const h3 = await T.oknoClick('okno:zd:pin');
             const pin = z.przypiete;
             await T.oknoClick('okno:zamknij');
             // przypięte: grip na zdjęciu go nie rusza
             const p0 = z.root.position.clone();
             T.tipAt('right', p0.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const heldPin = T.ctrl('right').userData.held;
             const k = T.ctrl('right'), e = k.position.clone();
             T.tipAt('right', p0.clone().add(new V.THREE.Vector3(0.1, 0, 0)).toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const ruszonePin = z.root.position.distanceTo(p0);
             // odepnij i przenieś
             V.akcjaZdjecia(z, 'pin');
             T.tipAt('right', p0.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const held = T.ctrl('right').userData.held;
             const heldZd = !!(held && held.meshes && held.meshes.length === 1 && held.meshes[0] === z.root);
             T.tipAt('right', p0.clone().add(new V.THREE.Vector3(0.1, 0, 0)).toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const ruszone = z.root.position.distanceTo(p0);
             await T.click('right', 'b-button');
             const cofPrzes = z.root.position.distanceTo(p0);
             // usuń i cofnij
             V.akcjaZdjecia(z, 'usun'); await T.frames(2);
             const usun = !V.zdjecia.length && !z.root.parent;
             await T.click('right', 'b-button');
             const wrocilo = V.zdjecia.length === 1 && z.root.parent === V.scene;
             return { trafia, okno, h1, bezTla, h2, op, h3, pin, heldPin: heldPin && heldPin.kind, ruszonePin, heldZd, ruszone, cofPrzes, usun, wrocilo };""".replace("S0 = null; ", ""))
    check("Wskaż + spust na zdjęciu: okienko (usuń białe tło, przezroczystość, przypnij)",
          r["trafia"] and r["okno"] and r["h1"] == "okno:zd:tlo" and r["bezTla"] and r["h2"] == "okno:zd:przezr"
          and abs(r["op"] - 0.7) < 1e-6 and r["h3"] == "okno:zd:pin" and r["pin"], str(r))
    check("zdjęcie: przypięte nie rusza się, odpięte chwyta grip (B cofa), usuń + B przywraca",
          r["ruszonePin"] < 1e-6 and r["heldZd"] and abs(r["ruszone"] - 0.1) < 0.01 and r["cofPrzes"] < 1e-6 and r["usun"] and r["wrocilo"], str(r))
    E("V.paletteAction('page:menu'); await T.frames(3);")
    page.screenshot(path=str(OUT / "screenshot_vr_menu.png"))
    page.close()
    ctx.close()
    check("VR menu: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
def test_manekin(browser):
    print("\n=== CZĘŚĆ 7: MANEKIN I WCIELENIE (emulator: kontrolery i śledzenie dłoni) ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.add_init_script(script=IWER_INIT)
    GoogleMock().install(ctx)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    # PC: dodaj manekina, pozycja nóg z listy
    page.evaluate("document.getElementById('mkBox').open = true")
    page.select_option("#mkCentyl", "95")
    page.click("#mkDodaj")
    page.select_option("#mkNogi", "siedzi")
    r = page.evaluate("""(() => { const V = window.__viewer, m = V.manekiny[0];
        return { n: V.manekiny.length, H: m.H, nogi: m.nogi, opcje: document.getElementById('mkLista').options.length, y: m.cele.miednica.p.y / m.H }; })()""")
    check("PC: dodaj manekina (95 centyl) i pozycja „Siedzi” z listy", r["n"] == 1 and abs(r["H"] - 1.87) < 1e-6 and r["nogi"] == "siedzi" and abs(r["y"] - 0.30) < 1e-6, str(r))
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    check("PC: Ctrl+Z cofa pozycję i dodanie manekina", page.evaluate("window.__viewer.manekiny.length") == 0)
    page.select_option("#mkCentyl", "50")

    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T, THREE = V.THREE, dev = window.__xrDevice; {js} }})()")
    E("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
         const p = T.ctrl('right').getWorldPosition(new THREE.Vector3()); T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3);
         T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);
         // uchwyt kontrolera (grip) w punkcie p świata
         T.gripAt = async (hand, p) => {
           T.pose(hand, p, [p[0], p[1], p[2] - 1]); await T.frames(3);
           const g = V.grips[V.controllers.indexOf(T.ctrl(hand))].getWorldPosition(new THREE.Vector3());
           const q = [2 * p[0] - g.x, 2 * p[1] - g.y, 2 * p[2] - g.z];
           T.pose(hand, q, [q[0], q[1], q[2] - 1]); await T.frames(3);
         };
         T.gogle = async (p) => { dev.position.set(p[0] - T.off.x, p[1] - T.off.y, p[2] - T.off.z); await T.frames(4); };""")

    r = E("""await T.palClick('page:manekin'); const h = await T.palClick('mk:dodaj'); await T.frames(3);
             const m = V.manekiny[0];
             const box = new THREE.Box3(); V.parts.forEach(p => box.expandByObject(p.mesh));
             const stopy = Math.min(m.k.kostkaL.getWorldPosition(new THREE.Vector3()).y, m.k.kostkaP.getWorldPosition(new THREE.Vector3()).y);
             return { h, n: V.manekiny.length, strona: V.pal.page, dno: box.min.y, stopy, s: V.pivot.scale.x, H: m.H };""")
    import base64
    png = E("await T.frames(3); return V.pal.canvas.toDataURL('image/png');")
    (OUT / "panel_manekin.png").write_bytes(base64.b64decode(png.split(",")[1]))
    check("gogle: zakładka Manekin → Dodaj manekina (stoi obok modelu, na jego podłodze)",
          r["h"] == "mk:dodaj" and r["n"] == 1 and r["strona"] == "manekin" and 0 < r["stopy"] - r["dno"] < 0.06 * r["s"] * 1.75 + 0.01, str(r))
    r = E("""const m = V.manekiny[0];
             await T.palClick('mk:nogi:kleczy'); const kl = m.cele.miednica.p.y / m.H;
             await T.palClick('mk:rece:gora'); await T.frames(2);
             const gora = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()).y > m.k.glowa.getWorldPosition(new THREE.Vector3()).y;
             await T.click('right', 'b-button'); await T.click('right', 'b-button');
             return { kl, gora, nogi: m.nogi, rece: m.rece };""")
    check("pozycje z panelu: klęczy, ręce do góry; B ×2 cofa", abs(r["kl"] - 0.29) < 1e-6 and r["gora"] and r["nogi"] == "stoi" and r["rece"] == "luzno", str(r))

    # grip na dłoni manekina: IK — dłoń idzie za ręką, łokieć się zgina
    r = E("""const m = V.manekiny[0];
             const p = m.pozycjaUchwytu('rekaP'), w0 = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3());
             T.tipAt('right', p.toArray()); await T.frames(3);
             const hover = T.ctrl('right').userData.mkHover && T.ctrl('right').userData.mkHover.id, znacznik = m.znacznik.visible;
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const held = T.ctrl('right').userData.held && T.ctrl('right').userData.held.kind;
             const d = 0.04;
             T.tipAt('right', [p.x, p.y + d, p.z - d]); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const w1 = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3());
             const ruch = w1.clone().sub(w0);
             const lok = m.k.lokiecP.quaternion.angleTo(new THREE.Quaternion());
             await T.click('right', 'b-button');
             const cof = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()).distanceTo(w0);
             // miednica: przesuwa całego manekina
             const pm = m.pozycjaUchwytu('miednica'), r0 = m.root.position.clone();
             T.tipAt('right', pm.toArray()); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             T.tipAt('right', [pm.x + 0.05, pm.y, pm.z]); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const przes = m.root.position.distanceTo(r0);
             await T.click('right', 'b-button');
             return { hover, znacznik, held, ruch: ruch.toArray(), lok, cof, przes, cofM: m.root.position.distanceTo(r0) };""")
    check("grip na dłoni manekina: znacznik, dłoń idzie za kontrolerem (IK), łokieć zgięty",
          r["hover"] == "rekaP" and r["znacznik"] and r["held"] == "manekin" and abs(r["ruch"][1] - 0.04) < 0.01 and abs(r["ruch"][2] + 0.04) < 0.01 and r["lok"] > 0.1, str(r))
    check("B cofa ruch dłoni; grip na miednicy przesuwa całego manekina (B cofa)", r["cof"] < 1e-4 and r["przes"] > 0.01 and r["cofM"] < 1e-6, str(r))

    # część „do manipulacji” w okienku części
    r = E("""V.paletteAction('page:narzedzia'); V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(2);
             await T.wskaz('Wspornik_L');
             const h = await T.oknoClick('okno:manip');
             const man = !!T.part('Wspornik_L').userData.part.manipulacja;
             await T.oknoClick('okno:zamknij');
             return { h, man, inne: !!T.part('Plyta_bazowa').userData.part.manipulacja };""")
    check("okienko części: „Do manipulacji”", r["h"] == "okno:manip" and r["man"] and not r["inne"], str(r))

    # wcielenie
    r = E("""V.paletteAction('page:manekin'); await T.frames(2);
             await T.gogle([0, 1.6, 0]);
             window.__skala0 = V.pivot.scale.x;
             V.manekiny[0].root.position.y -= 0.9 / V.pivot.scale.x;   // model jak na stole: manekin stoi 90 cm niżej (części w zasięgu rąk)
             V.manekiny[0].root.updateMatrixWorld(true);
             const h = await T.palClick('mk:wciel'); await T.frames(4);
             const m = V.manekiny[0], cam = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             return { h, wciel: !!V.wciel, s: V.pivot.scale.x, oko: m.oko.getWorldPosition(new THREE.Vector3()).distanceTo(cam), glowa: m.glowaGrupa.visible, panel: V.pal.mesh.visible };""")
    check("Wciel się: skala 1:1, oczy manekina w miejscu gogli, głowa schowana, panel schowany",
          r["h"] == "mk:wciel" and r["wciel"] and abs(r["s"] - 1) < 1e-9 and r["oko"] < 0.05 and not r["glowa"] and not r["panel"], str(r))
    r = E("""const m = V.manekiny[0];
             const c0 = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             for (let k = 1; k <= 20; k++) await T.gogle([c0.x, c0.y, c0.z - 0.03 * k]);
             await T.frames(30);
             const cam = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             const oko = m.oko.getWorldPosition(new THREE.Vector3()).distanceTo(cam);
             const st = (m.k.kostkaL.getWorldPosition(new THREE.Vector3()).z + m.k.kostkaP.getWorldPosition(new THREE.Vector3()).z) / 2;
             // lewa gałka do przodu: świat jedzie do tyłu
             const p0 = V.pivot.position.clone();
             dev.controllers.left.updateAxes('thumbstick', 0, -1); await T.frames(20); dev.controllers.left.updateAxes('thumbstick', 0, 0); await T.frames(2);
             const jazda = V.pivot.position.clone().sub(p0);
             // prawa gałka w prawo: obrót skokowy 30°
             const q0 = V.pivot.quaternion.clone();
             dev.controllers.right.updateAxes('thumbstick', 1, 0); await T.frames(4); dev.controllers.right.updateAxes('thumbstick', 0, 0); await T.frames(3);
             const obrot = THREE.MathUtils.radToDeg(V.pivot.quaternion.angleTo(q0));
             return { oko, st, kam: cam.z, jazda: jazda.toArray(), obrot };""")
    check("wcielenie: idziesz 60 cm — manekin idzie za Tobą (oczy przy goglach, stopy przestawione)",
          r["oko"] < 0.06 and abs(r["st"] - r["kam"]) < 0.2, str(r))
    check("wcielenie: lewa gałka = chodzenie, prawa = obrót skokowy 30°", r["jazda"][2] > 0.05 and abs(r["obrot"] - 30) < 0.5, str(r))

    # chwyt kontrolerem: tylko część do manipulacji
    r = E("""const m = V.manekiny[0];
             let cel = T.centerOf('Wspornik_L');
             const oczy = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             await T.gogle([cel.x - 0.1, cel.y + 0.6, cel.z + 0.35]); await T.frames(40);   // podejdź do części i lekko kucnij
             cel = T.centerOf('Wspornik_L');
             const inna = T.centerOf('Plyta_bazowa');
             await T.gripAt('right', inna.toArray());
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const inn = !!T.ctrl('right').userData.wcHeld;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             await T.gripAt('right', cel.toArray());
             const dl = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()).distanceTo(V.grips[V.controllers.indexOf(T.ctrl('right'))].localToWorld(new THREE.Vector3(...V.CONFIG.KONTROLER_NA_DLON_POZ)));
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const held = T.ctrl('right').userData.wcHeld, nazwy = held ? held.meshes.map(x => x.name) : [];
             const p0 = T.part('Wspornik_L').getWorldPosition(new THREE.Vector3());
             await T.gripAt('right', [cel.x + 0.1, cel.y, cel.z]);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const ruch = T.part('Wspornik_L').getWorldPosition(new THREE.Vector3()).sub(p0).length();
             const palce = m.palce.P;
             await T.click('right', 'b-button');
             const cof = T.part('Wspornik_L').getWorldPosition(new THREE.Vector3()).sub(p0).length();
             const r3 = (v) => v.toArray().map(x => +x.toFixed(3));
             return { inn, nazwy, ruch, dl, cof, palce, dbg: { bark: r3(m.k.barkP.getWorldPosition(new THREE.Vector3())), oko: r3(m.oko.getWorldPosition(new THREE.Vector3())),
                      kam: r3(V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3())), cel: r3(cel), miednica: r3(m.k.miednica.getWorldPosition(new THREE.Vector3())), nogi: m.nogi } };""")
    check("wcielenie + kontroler: dłoń manekina przy kontrolerze; grip chwyta TYLKO część do manipulacji",
          r["dl"] < 0.06 and not r["inn"] and r["nazwy"] == ["Wspornik_L"] and abs(r["ruch"] - 0.1) < 0.01 and r["cof"] < 1e-6, str(r))

    # kolizja z częścią, której nie wolno ruszać: opór dłoni, czerwony znacznik i podświetlenie, wibracja, dźwięk
    r = E("""const m = V.manekiny[0], st0 = { ...V.kolizjeStat };
             const plyta = T.part('Plyta_bazowa'), box = new THREE.Box3().setFromObject(plyta), cel = T.centerOf('Wspornik_L');
             const p = [cel.x + 0.06, box.max.y - 0.004, cel.z];
             await T.gripAt('right', p); await T.frames(6);
             const g = V.grips[V.controllers.indexOf(T.ctrl('right'))];
             const kontroler = g.localToWorld(new THREE.Vector3(...V.CONFIG.KONTROLER_NA_DLON_POZ));
             const nadg = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3());
             const dlon = g.getWorldPosition(new THREE.Vector3()).add(nadg.clone().sub(kontroler));   // środek dłoni manekina
             const wnetrze = V.najglebszaKolizja(dlon, V.CONFIG.KOLIZJA_DLON_R * 0.8);
             const em = [].concat(plyta.material)[0].emissive.getHex();
             const st1 = { ...V.kolizjeStat };
             await T.gripAt('right', [p[0], box.max.y + 0.25, p[2]]); await T.frames(4);
             return { podniesiona: nadg.y - kontroler.y, wnetrze: wnetrze ? wnetrze.glebokosc : 0, em, czerwony: V.CONFIG.KOLIZJA_KOLOR,
                      kontakty: st1.kontakty - st0.kontakty, wibracje: st1.wibracje - st0.wibracje, dzwieki: st1.dzwieki - st0.dzwieki,
                      emPo: [].concat(plyta.material)[0].emissive.getHex() };""")
    check("kolizja: dłoń manekina zatrzymuje się na części nie do ruszania (opór)", r["podniesiona"] > 0.02 and r["wnetrze"] < 0.004, str(r))
    check("kolizja: część świeci na czerwono, kontroler wibruje, dźwięk; po odsunięciu znika",
          r["em"] == r["czerwony"] and r["kontakty"] > 0 and r["wibracje"] > 0 and r["dzwieki"] > 0 and r["emPo"] != r["czerwony"], str(r))

    # śledzenie dłoni: odkładasz kontrolery
    r = E("""dev.primaryInputMode = 'hand';
             for (let k = 0; k < 100 && !V.controllers.every(c => c.userData.inputSource && c.userData.inputSource.hand); k++) await T.frames(2);
             const R = dev.hands.right, L = dev.hands.left, o = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             R.position.set(o.x + 0.2 - T.off.x, o.y - 0.4 - T.off.y, o.z - 0.35 - T.off.z); L.position.set(o.x - 0.2 - T.off.x, o.y - 0.4 - T.off.y, o.z - 0.35 - T.off.z);
             await T.frames(6);
             const m = V.manekiny[0], u = T.ctrl('right').userData;
             const wrist = u.dlon.joints.wrist.getWorldPosition(new THREE.Vector3());
             return { dlonie: V.controllers.map(c => !!(c.userData.inputSource && c.userData.inputSource.hand)), widac: u.dlonMesh.root.visible,
                      manekinDlon: m.dlonie.P.grupa.visible, nadg: m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()).distanceTo(wrist) };""")
    check("śledzenie dłoni: Twoja dłoń jak dłoń manekina, nadgarstek manekina w Twoim nadgarstku",
          r["dlonie"] == [True, True] and r["widac"] and not r["manekinDlon"] and r["nadg"] < 0.01, str(r))
    r = E("""const R = dev.hands.right, u = T.ctrl('right').userData;
             const cel = T.centerOf('Wspornik_L');
             // szczypanie w punkcie części: przesuń dłoń tak, żeby punkt szczypania był w środku części
             R.updatePinchValue(1); await T.frames(4);
             for (let k = 0; k < 3; k++) {
               const g = V.Manekin && window.__viewer && null;
               const j = u.dlon.joints, pk = j['thumb-tip'].getWorldPosition(new THREE.Vector3()).lerp(j['index-finger-tip'].getWorldPosition(new THREE.Vector3()), 0.5);
               const d = cel.clone().sub(pk);
               R.position.set(R.position.x + d.x, R.position.y + d.y, R.position.z + d.z); await T.frames(3);
             }
             R.updatePinchValue(0); await T.frames(4);
             const otw = u.dlonChwyt;
             R.updatePinchValue(1); await T.frames(4);
             const tryb = u.dlonChwyt, held = u.wcHeld ? u.wcHeld.meshes.map(x => x.name) : [];
             const p0 = T.part('Wspornik_L').getWorldPosition(new THREE.Vector3());
             R.position.set(R.position.x, R.position.y + 0.08, R.position.z); await T.frames(4);
             R.updatePinchValue(0); await T.frames(4);
             const ruch = T.part('Wspornik_L').getWorldPosition(new THREE.Vector3()).sub(p0).toArray();
             return { otw, tryb, held, ruch, puszczone: !u.wcHeld };""")
    check("dłoń: szczypanie chwyta część do manipulacji, ruch dłoni ją przesuwa, otwarcie puszcza",
          r["otw"] is None and r["tryb"] == "szczypanie" and r["held"] == ["Wspornik_L"] and abs(r["ruch"][1] - 0.08) < 0.01 and r["puszczone"], str(r))
    # panel nad lewą dłonią, gdy jej wnętrze patrzy na Ciebie
    r = E("""const L = dev.hands.left, u = T.ctrl('left').userData;
             const kat = [];
             let widac = false, rodzic = false;
             for (const ex of [0, 90, 180, 270]) for (const ez of [0, 90, 180, 270]) {
               const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(THREE.MathUtils.degToRad(ex), 0, THREE.MathUtils.degToRad(ez)));
               L.quaternion.set(q.x, q.y, q.z, q.w); await T.frames(3);
               if (V.pal.mesh.visible) { widac = true; rodzic = V.pal.mesh.parent === u.dlon.joints.wrist; kat.push([ex, ez]); }
             }
             return { widac, rodzic, ile: kat.length };""")
    check("śledzenie dłoni: panel pojawia się nad lewą dłonią zwróconą do oczu (i tylko wtedy)", r["widac"] and r["rodzic"] and 0 < r["ile"] < 16, str(r))
    page.screenshot(path=str(OUT / "screenshot_manekin.png"))

    # powrót do kontrolerów i wyjście (Y)
    r = E("""const m = V.manekiny[0];
             m.root.updateMatrixWorld(true);
             const przed = m.root.worldToLocal(m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()));
             dev.primaryInputMode = 'controller';
             for (let k = 0; k < 100 && !V.controllers.every(c => c.userData.inputSource && !c.userData.inputSource.hand); k++) await T.frames(2);
             const o = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             T.pose('left', [o.x - 0.25, o.y - 0.5, o.z - 0.25]); T.pose('right', [o.x + 0.3, o.y - 0.5, o.z - 0.3]); await T.frames(8);
             m.root.updateMatrixWorld(true);
             const po = m.root.worldToLocal(m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()));
             window.__zamr = { zostala: po.distanceTo(przed), zamroz: V.wciel.zamroz.P, dlonWidac: m.dlonie.P.grupa.visible };
             // spust (poza panelem) = prawa ręka wraca do kontrolera; lewa zostaje
             await T.click('right', 'trigger'); await T.frames(6);
             const g = V.grips[V.controllers.indexOf(T.ctrl('right'))];
             window.__zamr.wrocila = m.k.nadgarstekP.getWorldPosition(new THREE.Vector3()).distanceTo(g.localToWorld(new THREE.Vector3(...V.CONFIG.KONTROLER_NA_DLON_POZ)));
             window.__zamr.lewaZamr = V.wciel.zamroz.L;
             m.root.updateMatrixWorld(true);
             const lewaPrzed = m.root.worldToLocal(m.k.nadgarstekL.getWorldPosition(new THREE.Vector3()));
             const r0 = m.root.position.clone();
             await T.click('left', 'y-button'); await T.frames(3);
             m.root.updateMatrixWorld(true);
             const lewaPo = m.root.worldToLocal(m.k.nadgarstekL.getWorldPosition(new THREE.Vector3()));
             return { ...window.__zamr, lewaZostala: lewaPo.distanceTo(lewaPrzed),
                      wciel: !!V.wciel, s: V.pivot.scale.x, s0: window.__skala0, glowa: m.glowaGrupa.visible, zostal: m.root.position.distanceTo(r0) < 1e-6, ile: V.manekiny.length, strona: V.pal.page };""")
    check("odkładasz dłonie i bierzesz kontrolery: ręce manekina zostają w ostatniej pozycji; spust = ręka wraca do kontrolera",
          r["zostala"] < 0.01 and r["zamroz"] and r["dlonWidac"] and r["wrocila"] < 0.06 and r["lewaZamr"], str(r))
    check("Y wychodzi z manekina, a zamrożona lewa ręka zostaje tam, gdzie była", r["lewaZostala"] < 0.01, str(r))
    check("Y = wyjście z manekina: model wraca do poprzedniej skali, manekin zostaje w ostatniej pozycji",
          not r["wciel"] and abs(r["s"] - r["s0"]) < 1e-9 and r["glowa"] and r["zostal"] and r["ile"] == 1 and r["strona"] == "manekin", str(r))
    r = E("""V.paletteAction('mk:po:nowy'); V.paletteAction('mk:wciel'); await T.frames(4);
             await T.gogle([0.3, 1.5, -0.2]); await T.frames(10);
             V.paletteAction('mk:wyjdz'); await T.frames(3);
             const a = V.manekiny[0], b = V.manekiny[1];
             const ile = V.manekiny.length;
             await T.click('right', 'b-button');
             return { ile, rozne: !!b && a.root.position.distanceTo(b.root.position) > 0.05, poCof: V.manekiny.length };""")
    check("„Po wyjściu: Nowy manekin” zostawia kopię w ostatniej pozycji (B cofa)", r["ile"] == 2 and r["rozne"] and r["poCof"] == 1, str(r))
    page.close()
    ctx.close()
    check("manekin: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
def test_szkic2d(browser):
    print("\n=== CZĘŚĆ 8: SZKIC 2D NA KARTCE (warstwy, rysiki, nacisk spustu) ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.add_init_script(script=IWER_INIT)
    GoogleMock().install(ctx)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T, THREE = V.THREE, dev = window.__xrDevice; {js} }})()")
    E("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
         const p = T.ctrl('right').getWorldPosition(new THREE.Vector3()); T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3);
         T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);
         // rysik w punkcie (u, v) kartki, d = odległość od kartki (m)
         T.naKartce = (k, u, v, d = 0.005) => {
           const pl = new THREE.Vector3(u - k.szer / 2, v - k.wys / 2, 0);
           k.root.updateMatrixWorld(true);
           const pw = k.root.localToWorld(pl), n = new THREE.Vector3(0, 0, 1).transformDirection(k.root.matrixWorld);
           T.tipAt('right', pw.clone().addScaledVector(n, d).toArray(), n.clone().negate().toArray());
         };""")
    r = E("""const h = await T.palClick('tool:szkic2d');
             const strona = V.pal.page;
             await T.palClick('k2:orient:doMnie'); await T.palClick('k2:rozmiar:A3');
             T.pose('right', [0.1, 1.3, -0.4], [0.1, 3.0, -0.4]); await T.frames(4);   // promień w górę (w nic) — kartka przy rysiku
             await T.click('right', 'trigger'); await T.frames(3);
             const k = V.edycjaKartki, oko = V.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
             const n = k ? new THREE.Vector3(0, 0, 1).transformDirection(k.root.matrixWorld) : null;
             const doOka = k ? oko.clone().sub(k.root.getWorldPosition(new THREE.Vector3())).setY(0).normalize() : null;
             return { h, strona, jest: !!k, ile: V.kartki.length, rozm: k && k.rozmiar, warstwy: k && k.warstwy.length, przodem: n ? n.dot(doOka) : 0, pion: n ? Math.abs(n.y) : 1 };""")
    check("Szkic 2D: postaw kartkę (A3, pionowo, przodem do Ciebie)", r["h"] == "tool:szkic2d" and r["strona"] == "szkic2d" and r["jest"] and r["ile"] == 1
          and r["rozm"] == "A3" and r["warstwy"] == 2 and r["przodem"] > 0.95 and r["pion"] < 0.05, str(r))
    r = E("""const k = V.edycjaKartki, w0 = k.warstwy[0];
             const kreska = async (u0, u1, v, nacisk) => {
               T.naKartce(k, u0, v); await T.frames(2);
               T.btn('right', 'trigger', nacisk); await T.frames(2);
               for (let i = 1; i <= 8; i++) { T.naKartce(k, u0 + (u1 - u0) * i / 8, v); await T.frames(1); }
               T.btn('right', 'trigger', 0); await T.frames(3);
             };
             await kreska(0.05, 0.20, 0.15, 0.25);       // lekko — ołówek, warstwa 1
             await kreska(0.05, 0.20, 0.10, 1.0);        // mocno
             const k1 = w0.kreski[0], k2 = w0.kreski[1];
             const img = w0.ctx.getImageData(0, 0, k.W, k.H).data;
             const px = (u, v) => img[(Math.round(k.H - v * k.pxNaM) * k.W + Math.round(u * k.pxNaM)) * 4 + 3];
             const lekko = px(0.12, 0.15), mocno = px(0.12, 0.10), pusto = px(0.3, 0.25);
             // daleko od kartki nie rysuje
             T.naKartce(k, 0.1, 0.2, 0.15); await T.frames(2); T.btn('right', 'trigger', 0.8); await T.frames(4); T.btn('right', 'trigger', 0); await T.frames(2);
             return { n: w0.kreski.length, pkt: k1 && k1.pkt.length, rysik: k1 && k1.rysik, n1: k1 && k1.pkt[2][2], n2: k2 && k2.pkt[2][2], lekko, mocno, pusto };""")
    check("rysik: kreski na warstwie „Szkic” ołówkiem; mocniejszy nacisk = ciemniejsza kreska; daleko od kartki nie rysuje",
          r["n"] == 2 and r["pkt"] >= 5 and r["rysik"] == "olowek" and r["n2"] > r["n1"] and r["mocno"] > r["lekko"] > 0 and r["pusto"] == 0, str(r))
    r = E("""const k = V.edycjaKartki;
             await T.palClick('k2:warstwa:1');
             const rysik = V.kartkaStan.rysik;
             T.naKartce(k, 0.1, 0.05); await T.frames(2); T.btn('right', 'trigger', 0.6); await T.frames(2);
             for (let i = 1; i <= 6; i++) { T.naKartce(k, 0.1 + 0.02 * i, 0.05); await T.frames(1); }
             T.btn('right', 'trigger', 0); await T.frames(3);
             const n1 = k.warstwy[1].kreski.length;
             await T.palClick('k2:wid:0');
             const ukryta = !k.warstwy[0].mesh.visible;
             await T.click('right', 'b-button');            // cofa ukrycie warstwy
             const widac = k.warstwy[0].mesh.visible;
             await T.click('right', 'b-button');            // cofa kreskę na warstwie 2
             const n1b = k.warstwy[1].kreski.length;
             await T.palClick('k2:warstwa:0'); await T.palClick('k2:rysik:gumka');
             T.naKartce(k, 0.12, 0.15); await T.frames(2); T.btn('right', 'trigger', 0.7); await T.frames(4); T.btn('right', 'trigger', 0); await T.frames(2);
             const poGumce = k.warstwy[0].kreski.length;
             await T.click('right', 'b-button');
             const poCof = k.warstwy[0].kreski.length;
             await T.palClick('k2:nowaWarstwa');
             return { rysik, n1, ukryta, widac, n1b, poGumce, poCof, warstwy: k.warstwy.length, aktywna: k.aktywna };""")
    check("warstwy: druga warstwa = cienkopis; ukryj / pokaż warstwę; B cofa kreskę i ukrycie",
          r["rysik"] == "cienkopis" and r["n1"] == 1 and r["ukryta"] and r["widac"] and r["n1b"] == 0, str(r))
    check("gumka usuwa kreskę z aktywnej warstwy (B przywraca); + Warstwa", r["poGumce"] == 1 and r["poCof"] == 2 and r["warstwy"] == 3 and r["aktywna"] == 2, str(r))
    r = E("""const k = V.edycjaKartki;
             await T.palClick('k2:gotowe');
             const po = { edycja: !!V.edycjaKartki, tool: V.S ? V.S.tool : null, strona: V.pal.page };
             // jeden element: grip na kartce przenosi całość
             const c = k.root.getWorldPosition(new THREE.Vector3());
             T.tipAt('right', c.toArray()); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const held = T.ctrl('right').userData.held, trzyma = !!(held && held.meshes && held.meshes[0] === k.root);
             T.tipAt('right', [c.x, c.y + 0.1, c.z]); await T.frames(4);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             const ruch = k.root.getWorldPosition(new THREE.Vector3()).sub(c).y;
             // Wskaż na kartce = okienko → Rysuj dalej
             V.paletteAction('tool:wskaz'); await T.frames(2);
             const c2 = k.root.getWorldPosition(new THREE.Vector3()), n = new THREE.Vector3(0, 0, 1).transformDirection(k.root.matrixWorld);
             T.pose('right', c2.clone().addScaledVector(n, 0.3).add(new THREE.Vector3(0.05, 0.05, 0)).toArray(), c2.clone().add(new THREE.Vector3(0.05, 0.05, 0)).toArray()); await T.frames(4);
             await T.click('right', 'trigger'); await T.frames(3);
             const okno = V.okno.mesh.visible && V.okno.obj === k.root;
             const h = await T.oknoClick('okno:k2:edytuj');
             return { ...po, trzyma, ruch, okno, h, edycja2: V.edycjaKartki === k, strona2: V.pal.page };""")
    check("„Gotowe”: szkic jest jednym elementem — grip przenosi całą kartkę", not r["edycja"] and r["strona"] == "narzedzia" and r["trzyma"] and abs(r["ruch"] - 0.1) < 0.01, str(r))
    check("Wskaż na kartce: okienko → „Rysuj dalej” wraca do edycji", r["okno"] and r["h"] == "okno:k2:edytuj" and r["edycja2"] and r["strona2"] == "szkic2d", str(r))
    r = E("""await T.palClick('k2:nowa');
             const p = T.centerOf('Plyta_bazowa'), box = new THREE.Box3().setFromObject(T.part('Plyta_bazowa'));
             const cel = new THREE.Vector3(p.x + 0.08, box.max.y, p.z + 0.06);
             T.pose('right', [cel.x, cel.y + 0.3, cel.z + 0.05], cel.toArray()); await T.frames(4);
             await T.click('right', 'trigger'); await T.frames(3);
             const k = V.edycjaKartki, n = new THREE.Vector3(0, 0, 1).transformDirection(k.root.matrixWorld);
             const pk = k.root.getWorldPosition(new THREE.Vector3());
             return { ile: V.kartki.length, nY: n.y, wys: pk.y - box.max.y };""")
    check("kartka na ścianie części (celujesz w część i spust)", r["ile"] == 2 and r["nY"] > 0.95 and 0 < r["wys"] < 0.01, str(r))
    page.screenshot(path=str(OUT / "screenshot_szkic2d.png"))
    page.close()
    ctx.close()
    check("szkic 2D: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
def test_montaz(browser):
    print("\n=== CZĘŚĆ 9: MONTAŻ (śruby DIN i narzędzia w prawdziwym rozmiarze) + PODŁOGA ZŁOŻENIA z klejeniem, SKOK, SFERA gałką ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.add_init_script(script=IWER_INIT)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    # PC: konfigurator
    page.evaluate("document.getElementById('mtBox').open = true")
    page.select_option("#mtNorma", "DIN933"); page.select_option("#mtD", "10"); page.select_option("#mtL", "50")
    opis = page.text_content("#mtOpis")
    page.click("#mtWstaw")
    r = page.evaluate("""(() => { const V = window.__viewer, p = V.parts[V.parts.length - 1], T = V.THREE;
        V.cadRoot.updateMatrixWorld(true);
        const b = new T.Box3().setFromObject(p.mesh), s = V.cadRoot.matrixWorld.getMaxScaleOnAxis();
        return { ile: V.parts.length, nazwa: p.name, sciezka: p.path, typ: p.zr && p.zr.typ, wys: Math.round(b.getSize(new T.Vector3()).y / s * 1000 * 10) / 10 }; })()""")
    check("PC: Montaż → DIN 933 M10 × 50 (klucz 17) wstawiona w gałęzi „Montaż”, prawdziwy rozmiar (50 + łeb 6,4 mm)",
          "klucz 17" in opis and r["ile"] == 5 and r["nazwa"] == "DIN 933 M10x50 - klucz 17" and r["sciezka"][0] == "Montaż" and r["typ"] == "montaz"
          and abs(r["wys"] - 56.4) < 0.3, f"{opis} | {r}")
    page.select_option("#mtRodzaj", "wkretak")
    page.select_option("#mtRozmiar", "wk:ph2")
    page.click("#mtWstaw")
    r = page.evaluate("""(() => { const V = window.__viewer, p = V.parts[V.parts.length - 1]; return { nazwa: p.name, mat: [].concat(p.mesh.material).length }; })()""")
    check("PC: wkrętak PH2 × 100 — dwa kolory (rękojeść i trzonek)", r["nazwa"].startswith("Wkretak krzy") and "PH2" in r["nazwa"] and r["mat"] == 2, str(r))
    # GLB (siatki z nazwami) nadal się wczytuje: eksport sceny do GLB i dołożenie
    r = page.evaluate("""(async () => { const V = window.__viewer, T = V.THREE;
        const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
        const g = new T.Group(); const m = new T.Mesh(new T.BoxGeometry(0.1, 0.2, 0.3), new T.MeshStandardMaterial({ color: 0xff0000 })); m.name = 'Pudelko testowe'; g.add(m);
        const ab = await new GLTFExporter().parseAsync(g, { binary: true });
        const ile = V.parts.length;
        await V.loadBuffer(new Uint8Array(ab), 'test.glb', false, { dodaj: true });
        const p = V.parts[V.parts.length - 1];
        return { przybylo: V.parts.length - ile, nazwa: p.name, format: V.pliki[V.pliki.length - 1].format }; })()""")
    check("plik GLB (siatki z nazwami) dokłada się do modelu", r["przybylo"] == 1 and r["nazwa"] == "Pudelko testowe" and r["format"] == "glb", str(r))
    page.evaluate("window.__viewer.clearModel ? 0 : 0")
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    # gogle
    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js_: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T, THREE = V.THREE; {js_} }})()")
    E("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
         const p = T.ctrl('right').getWorldPosition(new THREE.Vector3()); T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3);
         T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);""")
    r = E("""await T.palClick('page:montaz');
             for (const id of ['mt:kat:sruby', 'mt:norma:DIN912', 'mt:d:8', 'mt:L:40']) await T.palClick(id);
             const ile = V.parts.length;
             await T.palClick('mt:wstaw'); await T.frames(3);
             const p = V.parts[V.parts.length - 1];
             const tip = T.ctrl('right').userData.tip.getWorldPosition(new THREE.Vector3());
             const c = new THREE.Box3().setFromObject(p.mesh).getCenter(new THREE.Vector3());
             const sw = V.cadRoot.matrixWorld.getMaxScaleOnAxis(), sz = new THREE.Box3().setFromObject(p.mesh).getSize(new THREE.Vector3()).toArray().map(v => Math.round(v / sw * 1000));
             return { przybylo: V.parts.length - ile, nazwa: p.name, odl: c.distanceTo(tip), sz };""")
    check("gogle: zakładka Montaż → DIN 912 M8 × 40 wstawiona przy prawej ręce, w skali modelu",
          r["przybylo"] == 1 and r["nazwa"] == "DIN 912 M8x40 - imbus 6" and r["odl"] < 0.2 and sorted(r["sz"]) == [13, 13, 48], str(r))
    r = E("""V.paletteAction('page:narzedzia'); V.paletteAction('grab:czesc'); await T.frames(2);
             const p = V.parts[V.parts.length - 1], m = p.mesh;
             const c = new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3());
             const s0 = m.getWorldScale(new THREE.Vector3()).x;
             T.tipAt('right', c.toArray()); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const held = T.ctrl('right').userData.held, trzyma = !!(held && held.meshes && held.meshes.includes(m));
             T.tipAt('left', [c.x - 0.05, c.y, c.z]); await T.frames(3);
             T.btn('left', 'squeeze', 1); await T.frames(3);
             const dwie = !!V.twoHand;
             T.tipAt('right', [c.x + 0.25, c.y + 0.05, c.z]); T.tipAt('left', [c.x - 0.25, c.y, c.z]); await T.frames(5);
             const s1 = m.getWorldScale(new THREE.Vector3()).x;
             T.btn('left', 'squeeze', 0); T.btn('right', 'squeeze', 0); await T.frames(3);
             await T.click('right', 'b-button');   // cofa przesunięcie
             const ile = V.parts.length;
             await T.click('right', 'b-button');   // cofa wstawienie
             return { trzyma, dwie, s0, s1, usunieta: V.parts.length === ile - 1 && !V.parts.includes(p) };""")
    check("element Montażu: grip chwyta, dwie ręce NIE zmieniają rozmiaru; B cofa wstawienie", r["trzyma"] and r["dwie"] and abs(r["s1"] - r["s0"]) < 1e-9 and r["usunieta"], str(r))
    r = E("""await T.palClick('page:montaz');
             const nazwy = [];
             for (const [kat, wyb] of [['imbus', 'mt:s:6'], ['klucz', 'mt:sw:13'], ['wkretak', 'mt:wk:p5.5'], ['szczypce', 'mt:sz:0']]) {
               await T.palClick('mt:kat:' + kat); await T.palClick(wyb); await T.palClick('mt:wstaw'); await T.frames(2);
               nazwy.push(V.parts[V.parts.length - 1].name);
             }
             const h = await T.palClick('mt:ukryj');
             const ukryte = V.parts.filter(p => p.zr && p.zr.typ === 'montaz').every(p => !V.isVisibleDeep(p.mesh));
             await T.click('right', 'b-button');
             return { nazwy, h, ukryte, wrocily: V.parts.filter(p => p.zr && p.zr.typ === 'montaz').every(p => V.isVisibleDeep(p.mesh)) };""")
    check("narzędzia: imbus 6, klucz 13, wkrętak 5,5, kombinerki; „Ukryj wstawione” (B przywraca)",
          r["nazwy"] == ["Klucz imbusowy 6 (DIN 911)", "Klucz plasko-oczkowy 13", "Wkretak plaski 5,5 × 125", "Kombinerki 180"] and r["h"] == "mt:ukryj" and r["ukryte"] and r["wrocily"], str(r))
    png = E("await T.palClick('page:montaz'); await T.palClick('mt:kat:sruby'); await T.frames(3); return V.pal.canvas.toDataURL('image/png');")
    (OUT / "panel_montaz.png").write_bytes(base64.b64decode(png.split(",")[1]))
    # podłoga ZŁOŻENIA (w układzie modelu) i klejenie trzymanych części
    r = E("""await T.palClick('page:widok');
             const P = V.podlogaStan, box = V.ramkaModeluCad();
             const widac0 = !!(P.mesh && P.mesh.visible), wModelu = !!P.mesh && P.mesh.parent === V.cadRoot;
             const hDol = P.h, minZ = box.min.z;
             await T.palClick('podloga:widok'); const widac1 = !!(P.mesh && P.mesh.visible);
             await T.palClick('podloga:widok');
             const klej0 = V.settings.przyklejZl;
             await T.palClick('podloga:przyklej'); const klej1 = V.settings.przyklejZl;
             await T.palClick('podloga:przyklej');
             await T.palClick('podloga:zero'); const hZero = P.h;
             await T.palClick('podloga:dol'); const hDol2 = P.h;
             // obrót całego modelu: normalna podłogi (w świecie) = oś Z modelu (plik Z-up)
             const q0 = V.pivot.quaternion.clone();
             V.pivot.quaternion.setFromEuler(new THREE.Euler(0.4, 0.7, 0)); V.pivot.updateMatrixWorld(true);
             const nP = new THREE.Vector3(0, 1, 0).transformDirection(P.mesh.matrixWorld), nM = new THREE.Vector3(0, 0, 1).transformDirection(V.cadRoot.matrixWorld);
             const zgodna = nP.dot(nM);
             V.pivot.quaternion.copy(q0); V.pivot.updateMatrixWorld(true);
             return { widac0, wModelu, hDol, minZ, widac1, widac2: P.mesh.visible, klej0, klej1, klej2: V.settings.przyklejZl, hZero, hDol2, zgodna,
                      siatka: P.siatka, rozmiar: P.rozmiar };""")
    check("podłoga złożenia: w układzie modelu, pod najniższym punktem; widać / ukryta; „Zero CAD” / „Pod model”; obraca się z modelem",
          r["widac0"] and r["wModelu"] and abs(r["hDol"] - r["minZ"]) < 1e-9 and not r["widac1"] and r["widac2"] and r["klej0"] and not r["klej1"] and r["klej2"]
          and r["hZero"] == 0 and abs(r["hDol2"] - r["minZ"]) < 1e-9 and r["zgodna"] > 0.9999, str(r))
    png = E("await T.palClick('page:widok'); await T.frames(3); return V.pal.canvas.toDataURL('image/png');")
    (OUT / "panel_podloga.png").write_bytes(base64.b64decode(png.split(",")[1]))
    page.screenshot(path=str(OUT / "screenshot_podloga.png"))
    r = E("""V.paletteAction('grab:czesc'); V.paletteAction('tool:wskaz'); await T.frames(2);
             const s = V.cadRoot.matrixWorld.getMaxScaleOnAxis();
             const b0 = new THREE.Box3().setFromObject(T.part('Slup'));
             T.tipAt('right', [(b0.min.x + b0.max.x) / 2, b0.max.y, (b0.min.z + b0.max.z) / 2], [0, -1, 0]); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const t = T.ctrl('right').userData.held;
             const m = t && t.meshes[0];
             const dno = () => { V.cadRoot.updateMatrixWorld(true); const ci = V.cadRoot.matrixWorld.clone().invert();
                                 return new THREE.Box3().setFromObject(m).applyMatrix4(ci).min.z - V.podlogaStan.h; };
             const d0 = dno() * s, styk0 = V.podlogaStan.styk, tip0 = T.ctrl('right').userData.tip.getWorldPosition(new THREE.Vector3());
             const naDol = async (dy) => { T.tipAt('right', [tip0.x, tip0.y + dy, tip0.z], [0, -1, 0]); await T.frames(3); };
             await naDol(0.1);                            // najpierw w górę (z płyty), potem w dół do podłogi
             await naDol(-d0 + 0.012);                    // 1,2 cm nad podłogą (przed oczami) → przykleja się
             const nad = dno() * s, styk = V.podlogaStan.styk - styk0;
             await naDol(-d0 - 0.01);                     // 1 cm pod → też na podłodze
             const pod = dno() * s;
             await naDol(-d0 + 0.12);                     // podniesiona → odkleja się
             const wyzej = dno() * s;
             await naDol(-d0 - 0.2);                      // głęboko pod podłogą → przechodzi (np. pod spód złożenia)
             const gleboko = dno() * s;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             await T.click('right', 'b-button');
             return { nazwa: m && m.name, d0, nad, styk, pod, wyzej, gleboko, wrocila: Math.abs(dno() * s - d0) < 1e-6 };""")
    check("klejenie: trzymana część blisko podłogi złożenia (nad / pod) staje na niej + wibracja; dalej — swobodnie; B cofa",
          r["nazwa"] == "Slup" and r["d0"] > 0 and abs(r["nad"]) < 1e-6 and r["styk"] == 1 and abs(r["pod"]) < 1e-6 and abs(r["wyzej"] - 0.12) < 0.002
          and r["gleboko"] < -0.15 and r["wrocila"], str(r))
    # sfera: prawa gałka w trybie Sfera zmienia promień (nie skalę modelu); skok: obrót co Kąt, przesuw środka co Siatka (osie modelu)
    r = E("""await T.palClick('page:narzedzia'); await T.palClick('grab:grupa'); await T.palClick('tool:wskaz');
             const r0 = V.S.sphere, s0 = V.pivot.scale.x, dev = window.__xrDevice;
             V.settings.przyklejZl = false;
             dev.controllers.right.updateAxes('thumbstick', 0, -1); await T.frames(12); dev.controllers.right.updateAxes('thumbstick', 0, 0); await T.frames(2);
             const r1 = V.S.sphere, s1 = V.pivot.scale.x;
             await T.palClick('grab:czesc');
             dev.controllers.right.updateAxes('thumbstick', 0, -1); await T.frames(6); dev.controllers.right.updateAxes('thumbstick', 0, 0); await T.frames(2);
             const s2 = V.pivot.scale.x;
             V.pivot.scale.setScalar(s0); V.pivot.updateMatrixWorld(true); await T.frames(2);
             const hs = await T.palClick('skok:wl'); await T.palClick('skok:kat'); await T.palClick('skok:siatka');
             const sk = { ...V.settings.skok };
             const png = (await T.frames(2), V.pal.canvas.toDataURL('image/png'));
             const m = T.part('Slup');
             const b0 = new THREE.Box3().setFromObject(m);
             const ci = () => { V.cadRoot.updateMatrixWorld(true); return V.cadRoot.matrixWorld.clone().invert(); };
             const srodek = () => { m.geometry.computeBoundingBox(); return m.geometry.boundingBox.getCenter(new THREE.Vector3()).applyMatrix4(m.matrixWorld).applyMatrix4(ci()); };
             const qCad = () => { const q = new THREE.Quaternion(); new THREE.Matrix4().multiplyMatrices(ci(), m.matrixWorld).decompose(new THREE.Vector3(), q, new THREE.Vector3()); return q; };
             const c0 = srodek();
             const tip = [(b0.min.x + b0.max.x) / 2, b0.max.y, (b0.min.z + b0.max.z) / 2];
             T.tipAt('right', tip, [0, -1, 0]); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             const held = (T.ctrl('right').userData.held || {}).meshes;
             // mały ruch (1 cm, obrót 10°) → bez zmiany
             const ustaw = async (dx, deg) => {
               const c = T.ctrl('right'), q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), deg * Math.PI / 180);
               const kier = new THREE.Vector3(0, -1, 0).applyQuaternion(q), gora = new THREE.Vector3(0, 0, -1).applyQuaternion(q);
               const off = -c.userData.tip.position.z, e = new THREE.Vector3(tip[0] + dx, tip[1], tip[2]).addScaledVector(kier, -off);
               const qq = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(e, e.clone().add(kier), gora));
               dev.controllers.right.position.set(e.x - T.off.x, e.y - T.off.y, e.z - T.off.z); dev.controllers.right.quaternion.set(qq.x, qq.y, qq.z, qq.w);
               await T.frames(3);
             };
             await ustaw(0.004, 10);
             const maly = { kat: qCad().angleTo(new THREE.Quaternion()) * 180 / Math.PI, ruch: srodek().distanceTo(c0) };
             await ustaw(0.05, 33);
             const q = qCad(), kat = q.angleTo(new THREE.Quaternion()) * 180 / Math.PI;
             const os = new THREE.Vector3(q.x, q.y, q.z).normalize();
             const d = srodek().sub(c0).multiplyScalar(1000);
             const ile = V.controllers.find((c) => c.userData.handed === 'right').userData.held.skok.ile;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             await T.click('right', 'b-button');
             await T.palClick('skok:wl'); V.settings.przyklejZl = true;
             return { r0, r1, s0, s1, s2, hs, sk, maly, kat, os: os.toArray(), d: d.toArray(), held: held && held.map((x) => x.name), ile, png,
                      wrocila: srodek().distanceTo(c0) < 1e-9, wyl: V.settings.skok.wl };""")
    (OUT / "panel_skok.png").write_bytes(base64.b64decode(r.pop("png").split(",")[1]))
    check("tryb Sfera: prawa gałka powiększa sferę (model się nie skaluje); w trybie Część — skala modelu jak dawniej",
          r["r1"] > r["r0"] * 1.3 and abs(r["s1"] - r["s0"]) < 1e-9 and r["s2"] > r["s0"] * 1.05, str({k: r[k] for k in ("r0", "r1", "s0", "s1", "s2")}))
    reszta = [abs(v / 50 - round(v / 50)) * 50 for v in r["d"]]
    check("skok: Kąt 15° → 45°, Siatka 10 → 50 mm; mały ruch nic nie zmienia; obrót 33° wokół pionu → 45° wokół osi Z modelu, środek co 50 mm",
          r["hs"] == "skok:wl" and r["sk"] == {"wl": True, "kat": 45, "siatka": 50} and r["held"] == ["Slup"] and r["maly"]["kat"] < 1e-6 and r["maly"]["ruch"] < 1e-9
          and abs(r["kat"] - 45) < 1e-4 and abs(abs(r["os"][2]) - 1) < 1e-6 and max(reszta) < 1e-3 and max(abs(v) for v in r["d"]) >= 49.9 and r["ile"] >= 1
          and r["wrocila"] and not r["wyl"], str({k: r[k] for k in r if k != "sk"}))
    page.close()
    ctx.close()
    check("montaż i podłoga: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
def test_pakiet(browser):
    print("\n=== CZĘŚĆ 10: PAKIET DLA AI (zdjęcia z kamerą, rzuty, opis → Google Drive / ZIP) ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    ctx.add_init_script(script=IWER_INIT + """
      localStorage.setItem('cad-vr-viewer-token', JSON.stringify({ token: 'tok-test', expires: Date.now() + 3600e3 }));
      localStorage.setItem('cad-vr-viewer-ustawienia', JSON.stringify({ clientId: 'test-client', autoUpload: true }));""")
    gm = GoogleMock(); gm.install(ctx)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    # PC: pakiet → ZIP (bez internetu)
    page.evaluate("document.getElementById('pkBox').open = true")
    page.click("#pkStart")
    badge = page.evaluate("getComputedStyle(document.getElementById('pkBadge')).display")
    page.click("#btnShot")
    page.wait_for_function("window.__viewer.pakiet.aktywny && window.__viewer.pakiet.aktywny.zdjecia.length === 1", timeout=20000)
    page.click("#pkWidoki")
    page.wait_for_function("window.__viewer.pakiet.aktywny.widoki.length === 7", timeout=60000)
    page.fill("#pkOpis", "Siłownik ma wysunąć wspornik o 50 mm.")
    # nazwy i opisy grup / części (PC: przyciski w panelu części, pole tekstowe edytora)
    E0 = lambda js_: page.evaluate(f"(async () => {{ const V = window.__viewer; {js_} }})()")
    E0("V.grupujElementy([V.parts[0].mesh, V.parts[1].mesh]); V.selectObject(V.parts[0].mesh, true); V.showPicked(V.parts[0].mesh);")
    domyslna = E0("return V.grupaCzesci(V.parts[0]).nazwa;")
    page.click("#grNazwa")
    tytul = page.evaluate("document.getElementById('noteTitle').textContent")
    page.fill("#noteText", "Chwytak lewy"); page.click("#noteSave")
    page.click("#grOpis"); page.fill("#noteText", "Szczęki chwytaka, zamykane siłownikiem."); page.click("#noteSave")
    E0("V.selectObject(V.parts[2].mesh, true); V.showPicked(V.parts[2].mesh);")
    page.click("#partOpis"); page.fill("#noteText", "Płyta bazowa, stal S235."); page.click("#noteSave")
    r = E0("""const g = V.grupaCzesci(V.parts[0]);
             return { nazwa: g.nazwa, opis: g.opis, wlasna: V.maWlasnaNazwe(g), opisCz: V.parts[2].opis, edit: !!V.edit,
                      drzewo: V.treeRows.filter((x) => x.el && x.el.textContent.includes('⟨Chwytak lewy⟩')).length,
                      btn: document.getElementById('grNazwa').disabled };""")
    check("PC: „Nazwij grupę” / „Opisz grupę” / „Opisz część” — edytor, nazwa w drzewie",
          domyslna == "Grupa 1" and tytul.startswith("Nazwa grupy") and r["nazwa"] == "Chwytak lewy" and r["wlasna"] and r["opis"].startswith("Szczęki")
          and r["opisCz"] == "Płyta bazowa, stal S235." and not r["edit"] and r["drzewo"] == 2, f"{domyslna} | {tytul} | {r}")
    r = E0("""V.undo(); const a = V.parts[2].opis; V.undo(); const b = V.grupaCzesci(V.parts[0]).opis;
             V.opiszGrupe(V.grupaCzesci(V.parts[0])); V.editSetText(b || 'Szczęki chwytaka, zamykane siłownikiem.'); V.closeNoteEditor(true);
             V.opiszCzesc(V.parts[2]); V.editSetText('Płyta bazowa, stal S235.'); V.closeNoteEditor(true);
             V.copyParts([V.parts[0].mesh, V.parts[1].mesh]);
             const k = V.parts[V.parts.length - 1], gk = V.grupaCzesci(k);
             const nk = gk && gk.nazwa; V.undo();
             return { a, b, nk, n: V.parts.length };""")
    check("B cofa opis; kopia grupy dostaje nazwę „… (kopia)”",
          r["a"] == "" and r["b"] == "" and r["nk"] == "Chwytak lewy (kopia)" and r["n"] == 4, str(r))
    zwykle = page.evaluate("window.__viewer.shotCount !== undefined ? window.__viewer.shotCount : document.getElementById('shotCount').textContent")
    with page.expect_download(timeout=60000) as d:
        page.click("#pkZip")
    zp = OUT / "pakiet_test.zip"
    d.value.save_as(str(zp))
    import zipfile
    z = zipfile.ZipFile(zp)
    nazwy = z.namelist()
    js = json.loads(z.read([n for n in nazwy if n.endswith("pakiet.json")][0]))
    md = z.read([n for n in nazwy if n.endswith("CZYTAJ_MNIE_AI.md")][0]).decode("utf-8")
    zdj = js["zdjecia_uzytkownika"][0]
    check("PC: tryb pakietu — plakietka, „Zrzut ekranu” idzie TYLKO do pakietu (zwykłe zrzuty bez zmian)",
          badge == "block" and str(zwykle) in ("0", "") and len(js["zdjecia_uzytkownika"]) == 1, f"{badge} {zwykle}")
    check("ZIP: zdjęcie + 7 rzutów + pakiet.json + CZYTAJ_MNIE_AI.md + plik modelu",
          z.testzip() is None and sum(n.endswith(".jpg") for n in nazwy) == 8 and any(n.endswith("rzuty/przod.jpg") for n in nazwy)
          and any(n.endswith("model/test_zlozenie.step") for n in nazwy), str(nazwy))
    check("pakiet.json: kamera zdjęcia (mm, kierunek), części z ramkami, opis, rzuty z mm/piksel",
          zdj["kamera"] and len(zdj["kamera"]["pozycja_mm"]) == 3 and abs(sum(v * v for v in zdj["kamera"]["kierunek_patrzenia"]) - 1) < 1e-3
          and len(js["czesci"]) == 4 and all(len(c["ramka_mm"]["min"]) == 3 for c in js["czesci"]) and js["opis_od_uzytkownika"].startswith("Siłownik")
          and all(w["mm_na_piksel"] > 0 for w in js["rzuty_standardowe"]) and "Scenariusz ruchu" in md and "Siłownik" in md,
          json.dumps({k: js[k] for k in ("opis_od_uzytkownika",)}, ensure_ascii=False) + str(zdj.get("kamera")))
    gr = js["grupy"][0] if js["grupy"] else {}
    czo = [c for c in js["czesci"] if c.get("opis")]
    check("pakiet: nazwa i opis grupy, opis części (pakiet.json + CZYTAJ_MNIE_AI.md)",
          gr.get("nazwa") == "Chwytak lewy" and gr.get("nazwa_od_uzytkownika") and gr.get("opis", "").startswith("Szczęki") and len(gr.get("czesci", [])) == 2
          and len(czo) == 1 and czo[0]["opis"] == "Płyta bazowa, stal S235." and "## Grupy i opisy elementów" in md and "**Chwytak lewy** — Szczęki" in md
          and "Płyta bazowa, stal S235." in md, json.dumps(gr, ensure_ascii=False) + " | " + md[md.find("## Grupy"):][:300])
    # rzut z przodu: model w kadrze (białe tło, ale nie sam biały obraz)
    import io
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(z.read([n for n in nazwy if n.endswith("rzuty/przod.jpg")][0]))).convert("L")
        ciemne = sum(im.histogram()[:200]) / (im.width * im.height)
        rog = im.getpixel((5, 5))
        check("rzut z przodu: białe tło, model w kadrze", rog > 240 and 0.01 < ciemne < 0.9, f"róg {rog}, ciemne {ciemne:.3f}")
    except ImportError:
        pass
    page.click("#pkAnuluj") if False else page.evaluate("window.__viewer.pakiet.aktywny = null")

    # gogle: zakładka Pakiet AI, A = zdjęcie do pakietu, rzuty, opis, zapis na Drive
    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js_: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T, THREE = V.THREE; {js_} }})()")
    E("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
         const p = T.ctrl('right').getWorldPosition(new THREE.Vector3()); T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3);
         T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);""")
    r = E("""await T.palClick('page:pakiet'); const h = await T.palClick('pk:start'); await T.frames(3);
             const hud = V.renderer.xr.isPresenting && !!V.pakiet.aktywny;
             await T.click('right', 'a-button');
             for (let k = 0; k < 100 && V.pakiet.aktywny.zdjecia.length < 1; k++) await T.frames(2);
             await T.palClick('pk:widoki');
             for (let k = 0; k < 300 && V.pakiet.aktywny.widoki.length < 7; k++) await T.frames(2);
             await T.palClick('pk:opis'); await T.frames(2);
             const strona = V.pal.page;
             V.editSetText('Pokaż ruch siłownika.'); V.closeNoteEditor(true); await T.frames(2);
             return { h, hud, zdj: V.pakiet.aktywny.zdjecia.length, rzuty: V.pakiet.aktywny.widoki.length, strona, opis: V.pakiet.aktywny.komentarz,
                      nazwa: V.pakiet.aktywny.nazwa, kam: V.pakiet.aktywny.zdjecia[0].kamera };""")
    png = E("await T.frames(3); return V.pal.canvas.toDataURL('image/png');")
    (OUT / "panel_pakiet.png").write_bytes(base64.b64decode(png.split(",")[1]))
    # gogle: strona części → „Opisz grupę”: dyktowanie startuje samo, „Gotowe” w trakcie nagrania = zatrzymaj, rozpoznaj, zapisz
    r2 = E("""V.settings.geminiKey = 'AIza-test';
              V.selectObject(V.parts[1].mesh, true); V.pal.page = 'czesc'; await T.frames(3);
              const btn = V.layoutPalette().find((b) => b.id === 'grp:nazwa');
              const png = (await T.frames(2), V.pal.canvas.toDataURL('image/png'));
              await T.palClick('grp:opis'); await T.frames(2);
              const strona = V.pal.page, tytul = V.edit && V.edit.note.tytul;
              for (let k = 0; k < 60 && !V.voice.active; k++) await new Promise((r) => setTimeout(r, 50));
              const sluchal = V.voice.active;
              await new Promise((r) => setTimeout(r, 1200));
              await T.palClick('kb:done');
              const czeka = !!V.edit;
              for (let k = 0; k < 200 && V.edit; k++) await new Promise((r) => setTimeout(r, 50));
              const g = V.grupaCzesci(V.parts[1]);
              V.oknoAction('zamknij'); V.selectObject(V.parts[0].mesh, true); V.otworzOkno(V.parts[0].mesh, V.parts[0].mesh.getWorldPosition(new THREE.Vector3()));
              const ok = V.layoutOkno().filter((b) => ['okno:opisCz', 'okno:grNazwa', 'okno:grOpis'].includes(b.id)).map((b) => b.text + (b.disabled ? '-' : '+'));
              V.okno.sig = ''; V.odswiezOkno(); const pngOkno = V.okno.canvas.toDataURL('image/png');
              V.oknoAction('opisCz'); const t2 = V.edit && V.edit.note.tytul;
              V.closeNoteEditor(false); V.voice.cancel(); V.pal.page = 'pakiet'; await T.frames(2);
              return { btn: btn && btn.text, strona, tytul, sluchal, czeka, opis: g.opis, edit: !!V.edit, ok, t2, png, pngOkno, strona2: V.pal.page };""")
    (OUT / "panel_opisy.png").write_bytes(base64.b64decode(r2.pop("png").split(",")[1]))
    (OUT / "okno_opisy.png").write_bytes(base64.b64decode(r2.pop("pngOkno").split(",")[1]))
    check("gogle: strona części → „Opisz grupę”: słucha od razu, „Gotowe” kończy nagranie i zapisuje podyktowany opis",
          r2["btn"] == "Nazwa: Chwytak lewy" and r2["strona"] == "klawiatura" and r2["tytul"].startswith("Opis grupy „Chwytak lewy”") and r2["sluchal"]
          and r2["opis"].endswith(GEMINI_TEXT) and not r2["edit"], str(r2))
    check("gogle: okienko przy części — przyciski Opisz część / Nazwa grupy / Opisz grupę",
          r2["ok"] == ["Opisz część+", "Nazwa: Chwytak lewy+", "Opis grupy ✓+"] and (r2["t2"] or "").startswith("Opis części"), str(r2["ok"]) + " " + str(r2["t2"]))
    check("gogle: zakładka Pakiet AI → Zacznij; A = zdjęcie do pakietu (z kamerą); rzuty (7); opis klawiaturą / głosem",
          r["h"] == "pk:start" and r["hud"] and r["zdj"] == 1 and r["rzuty"] == 7 and r["strona"] == "klawiatura" and r["opis"] == "Pokaż ruch siłownika."
          and r["kam"] and r["kam"]["rzut"] == "perspektywiczny", str({k: r[k] for k in r if k != "kam"}))
    przed = len(gm.uploads)
    E("V.CONFIG.DRIVE_PROSTY_MAX_B = 2000;")           # plik modelu pójdzie wysyłką wznawialną
    E("await T.palClick('pk:zapisz');")
    for _ in range(300):
        if page.evaluate("!window.__viewer.pakiet.zapis && !window.__viewer.pakiet.aktywny"): break
        page.wait_for_timeout(100)
    up = gm.uploads[przed:]
    sciezki = [u["path"] for u in up]
    pj = next((u for u in up if u["name"] == "pakiet.json"), None)
    js = json.loads(pj["dane"].decode("utf-8")) if pj else {}
    model = next((u for u in up if u["name"] == "test_zlozenie.step"), None)
    pref = f"CAD VR Viewer/vr/pakiety_ai/{r['nazwa']}/"       # model nie z folderu projektu → Mój dysk/CAD VR Viewer
    check("zapis na Google Drive: folder vr/pakiety_ai/<pakiet>/ z podfolderami zdjecia/ i rzuty/",
          len(up) == 11 and all(p.startswith(pref) for p in sciezki) and pref + "zdjecia/zdjecie_01.jpg" in sciezki and pref + "rzuty/izometria_2.jpg" in sciezki
          and pref + "CZYTAJ_MNIE_AI.md" in sciezki, str(sciezki[:4]) + f" … ({len(up)})")
    check("duży plik modelu wysłany „w kawałkach” (wznawialnie), pakiet.json z opisem; pakiet zamknięty, ostatni zapamiętany",
          model and model.get("wznawialna") and model["dane"][:3] == b"ISO" and js.get("opis_od_uzytkownika") == "Pokaż ruch siłownika."
          and page.evaluate("window.__viewer.pakiet.ostatni").endswith(r["nazwa"]), str(model and {k: model[k] for k in ("name", "path")}))
    page.close()
    ctx.close()
    check("pakiet: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
def test_szkicownik_browser(browser):
    print("\n=== CZĘŚĆ 4: SZKICOWNIK — wątek geometrii w przeglądarce (OpenCascade WASM z repozytorium) ===")
    errors = []
    page = browser.new_page(viewport={"width": 800, "height": 600})
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html")
    r = page.evaluate("""async () => {
        const { SilnikGeometrii, BladGeometrii } = await import('/szkicownik/klient.js');
        const { Projekt } = await import('/szkicownik/projekt.js');
        const s = new SilnikGeometrii({ limity: { BOOLEAN_TIMEOUT_MS: 800 } });
        const p = new Projekt(s);
        let t0 = performance.now(); await s.start(); const startMs = performance.now() - t0;
        const b = await p.dodaj({ typ: 'prostopadloscian', dx: 100, dy: 50, dz: 20 });
        const c = await p.dodaj({ typ: 'walec', r: 10, h: 40 }, { poz: [20, 0, 0], obr: [90, 0, 0] });
        const d = await p.boolean(b.id, c.id, 'roznica');
        const step = await p.eksportSTEP({});
        const N = 600, pkt = [];
        for (let i = 0; i < N; i++) { const a = 2 * Math.PI * i / N, r = i % 2 ? 90 : 100; pkt.push([r * Math.cos(a), r * Math.sin(a)]); }
        const g = { typ: 'wyciagniecie', plaszczyzna: 'XY', obrys: pkt.map((q, i) => ({ typ: 'linia', a: q, b: pkt[(i + 1) % N] })), h: 50 };
        const g1 = await p.dodaj(g), g2 = await p.dodaj(g, { obr: [0, 0, 0.21], poz: [0, 0, 10] });
        let kod = null; t0 = performance.now();
        try { await p.boolean(g1.id, g2.id, 'suma'); } catch (e) { kod = e.kod; }
        const timeoutMs = performance.now() - t0;
        const stan = await s.wykonaj('stan');
        s.zakoncz();
        return { startMs, vol: d.objetosc, tris: d.def ? 1 : 0, stepLen: step.length, stepHead: new TextDecoder().decode(step.slice(0, 12)),
                 kod, timeoutMs, restarty: s.restarty, odtworzone: p.bryly.every((x) => stan.ids.includes(x.id)), n: p.bryly.length };
    }""")
    print(f"  start OpenCascade w przeglądarce: {r['startMs']:.0f} ms")
    check("szkicownik: geometria działa w wątku przeglądarki (różnica)", abs(r["vol"] - (100000 - 3.14159265 * 100 * 20)) < 0.1, f"{r['vol']:.2f} mm³")
    check("szkicownik: eksport STEP w przeglądarce", r["stepHead"] == "ISO-10303-21" and r["stepLen"] > 5000, f"{r['stepLen']} B")
    check("szkicownik: ciężki boolean przerwany w przeglądarce, stan odtworzony",
          r["kod"] == "TIMEOUT" and r["restarty"] == 1 and r["odtworzone"] and r["n"] == 3, f"{r['kod']} po {r['timeoutMs'] / 1000:.1f} s, brył {r['n']}")
    page.close()
    check("szkicownik: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
# Szkicownik: pomocnicze funkcje w przeglądarce (PC i gogle)
SZ_HELPERS = """
window.SZ = (() => {
  const V = window.__viewer, THREE = V.THREE;
  const S = () => V.szkicownik;
  const frame = () => V.renderer.info.render.frame;
  const Z = {
    async frames(n = 3) {                            // render stoi (wyjątek w pętli) → błąd zamiast zawieszenia testu
      const f0 = frame(), t0 = Date.now();
      while (frame() < f0 + n) { if (Date.now() - t0 > 15000) throw new Error('render stoi (brak klatek 15 s)'); await new Promise(r => setTimeout(r, 10)); }
    },
    async czekaj() { await Z.frames(2); while (S().zajety) await new Promise(r => setTimeout(r, 30)); await Z.frames(3); },
    ekran(p) {                                   // punkt świata → piksele okna (PC)
      const v = p.clone().project(S().api.camera);
      return [(v.x + 1) / 2 * innerWidth, (1 - v.y) / 2 * innerHeight];
    },
    przycisk(id) { const p = S().panel.punktPrzycisku(id, THREE); return p ? Z.ekran(p) : null; },
    srodekBryly(id) {
      const w = S().wezly.get(id); const b = new THREE.Box3().setFromObject(w.holder);
      return b.getCenter(new THREE.Vector3());
    },
    ekranBryly(id) { return Z.ekran(Z.srodekBryly(id)); },
    bryla(nazwa) { return S().projekt.bryly.find(b => b.nazwa === nazwa); },
    // gogle: promień prawego kontrolera na przycisk panelu szkicownika i spust
    async klik(id) {
      const T = window.T;
      await Z.frames(2);
      const p = S().panel.punktPrzycisku(id, THREE);
      if (!p) return 'brak:' + id;
      const n = new THREE.Vector3(0, 0, 1).transformDirection(S().panel.mesh.matrixWorld);
      T.pose('right', p.clone().addScaledVector(n, 0.25).toArray(), p.toArray());
      await Z.frames(4);
      const hover = T.ctrl('right').userData.szk.hover;
      await T.click('right', 'trigger');
      return hover;
    },
  };
  return Z;
})();
"""

def test_szkicownik_pc(browser):
    print("\n=== CZĘŚĆ 5: SZKICOWNIK NA PC (mysz = promień, klawiatura) ===")
    errors = []
    page = browser.new_page(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    page.click("#btnSzk")
    page.wait_for_function("window.__viewer.szkicownik && window.__viewer.szkicownik.stanSilnika === 'gotowy'", timeout=90000)
    page.evaluate(SZ_HELPERS)
    E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, S = V.szkicownik, SZ = window.SZ; {js} }})()")
    def klik(id):
        E("await SZ.frames(3);")
        xy = E(f"return SZ.przycisk('{id}');")
        page.mouse.click(xy[0], xy[1])
        E("await SZ.czekaj();")
    check("szkicownik: tryb włączony, panel na ekranie, model jako tło",
          E("return S.aktywny && S.panel.mesh.visible && V.parts[0].mesh.material.opacity < 0.5 && document.getElementById('btnSzk').textContent.includes('Wróć');"))

    # nowa bryła: narzędzie Prostopadłościan, przeciągnięcie myszą po płaszczyźnie (bez wpisywania wymiarów)
    def przeciagnij(dx, dy):
        st = E("await SZ.frames(2); return SZ.ekran(S.api.controls.target.clone());")
        page.mouse.move(st[0], st[1]); page.mouse.down()
        page.mouse.move(st[0] + dx, st[1] + dy, steps=10)
        E("await SZ.frames(3);")
        podglad = E("return { opis: S.tworzenie && S.tworzenie.ksztalt && S.tworzenie.ksztalt.opis, widac: !!(S.podglad && S.podglad.grupa.visible), et: S.etykieta.sprite.visible };")
        page.mouse.up()
        E("await SZ.czekaj();")
        return podglad
    klik("narz:prostopadloscian")
    pg = przeciagnij(-220, 90)
    E("while (!S.projekt || S.projekt.bryly.length < 1 || S.zajety) await new Promise(r => setTimeout(r, 30)); await SZ.frames(3);")
    r = E("const b = S.projekt.bryly[0]; return { def: b.def, vol: b.objetosc, poz: b.poz, np: !!S.numpad };")
    d = r["def"]
    check("szkicownik PC: rozciągnięcie myszą pokazuje podgląd z wymiarami", pg["widac"] and pg["opis"] and pg["et"], str(pg))
    check("szkicownik PC: prostopadłościan z przeciągnięcia (wymiary na siatce 10 mm, wysokość = krótszy bok)",
          all(d[k] >= 10 and abs(d[k] / 10 - round(d[k] / 10)) < 1e-9 for k in ("dx", "dy", "dz")) and d["dz"] == min(d["dx"], d["dy"])
          and abs(r["vol"] - d["dx"] * d["dy"] * d["dz"]) < 1e-3 and not r["np"], f"{d['dx']}×{d['dy']}×{d['dz']} mm")
    klik("narz:wybierz")

    # wybór kliknięciem w bryłę, przesuw strzałką, obrót klawiszem Q
    page.keyboard.press("Escape")
    E("await SZ.frames(3);")
    xy = E("return SZ.ekranBryly(S.projekt.bryly[0].id);")
    page.mouse.click(xy[0], xy[1])
    E("await SZ.frames(3);")
    sel = E("return S.zazn.join() === S.projekt.bryly[0].id && !!S.pc.tc.object;")
    p0 = E("return S.projekt.bryly[0].poz;")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("q")
    r = E("const b = S.projekt.bryly[0]; return { poz: b.poz, obr: b.obr };")
    check("szkicownik PC: klik w bryłę = wybór (uchwyty przypięte)", sel)
    check("szkicownik PC: strzałka = +10 mm, Q = obrót 15° wokół osi góry (Z)", abs(r["poz"][0] - p0[0] - 10) < 1e-9 and abs(r["obr"][2] - 15) < 1e-6, f"{r}")

    # pole położenia w zakładce Edycja
    klik("tab:edycja")
    klik("poz:0")
    for k in ["1", "2", "3", "Enter"]:
        page.keyboard.press(k)
    E("await SZ.frames(3);")
    check("szkicownik PC: położenie X wpisane liczbą = 123 mm", E("return S.projekt.bryly[0].poz[0];") == 123)

    # kopia (Ctrl+D), walec, różnica przez wskazanie bryły B na liście
    page.keyboard.press("Control+d")
    E("await SZ.czekaj();")
    r = E("return { n: S.projekt.bryly.length, x: S.projekt.bryly[1].poz[0], nazwa: S.projekt.bryly[1].nazwa };")
    check("szkicownik PC: Ctrl+D kopiuje bryłę obok (+50 mm)", r["n"] == 2 and r["x"] == 173 and "kopia" in r["nazwa"], str(r))
    klik("tab:bryly")
    klik("narz:walec")
    przeciagnij(70, 0)
    klik("narz:wybierz")
    E("while (S.projekt.bryly.length < 3 || S.zajety) await new Promise(r => setTimeout(r, 30)); await SZ.frames(3);")
    w = E("const b = S.projekt.bryly[2]; return { obr: b.obr, id: b.id };")
    check("szkicownik PC: walec stoi pionowo w pliku z osią Z w górę", w["obr"] == [90, 0, 0], str(w["obr"]))
    E("S.projekt.ustawTransformacje(S.projekt.bryly[2].id, { poz: [...S.projekt.bryly[0].poz] }); await SZ.frames(2);")
    a_id = E("return S.projekt.bryly[0].id;")
    vA = E("return S.projekt.bryly[0].objetosc;")
    klik(f"sel:{a_id}")
    klik("tab:edycja")
    klik("op:roznica")
    czeka = E("return !!S.oczekujeB;")
    klik("tab:bryly")
    klik(f"sel:{w['id']}")
    E("await SZ.czekaj();")
    r = E("return { n: S.projekt.bryly.length, typ: S.projekt.bryly[0].def.typ, vol: S.projekt.bryly[0].objetosc, wyn: S.zazn.join() === S.projekt.bryly[0].id };")
    check("szkicownik PC: różnica (A z listy, „Różnica”, B z listy)", czeka and r["n"] == 2 and r["typ"] == "boolean" and 0 < r["vol"] < vA - 1000 and r["wyn"],
          f"{r['vol']:.0f} < {vA:.0f} mm³")

    # przejęcie oryginału, grupa, przesuw grupy
    klik("oryginal")
    r = E("return { n: S.projekt.bryly.length, ukryte: V.parts.filter(p => !p.mesh.visible).length, nazwy: S.projekt.bryly.filter(b => b.zrodlo === 'oryginal').map(b => b.nazwa).join(',') };")
    check("szkicownik PC: „Przejmij oryginał” — 4 części z nazwami, tło ukryte", r["n"] == 6 and r["ukryte"] == 4, f"{r['nazwy']}")
    page.keyboard.press("Escape")             # nic nie zaznaczone przed zaznaczaniem wielu
    klik("wiele")
    ids = E("return ['Slup', 'Wspornik_L'].map(n => SZ.bryla(n).id);")
    for i in ids:
        klik(f"sel:{i}")
    klik("grupuj")
    klik("wiele")
    page.keyboard.press("Escape")
    klik(f"sel:{ids[0]}")
    px = E("return [SZ.bryla('Slup').poz[0], SZ.bryla('Wspornik_L').poz[0]];")
    page.keyboard.press("Shift+ArrowRight")
    r = E("return { g: S.projekt.grupy.length, zazn: S.zazn.length, x: [SZ.bryla('Slup').poz[0], SZ.bryla('Wspornik_L').poz[0]] };")
    check("szkicownik PC: grupa z dwóch części, klik zaznacza całą grupę", r["g"] == 1 and r["zazn"] == 2, str(r))
    check("szkicownik PC: Shift+strzałka przesuwa grupę o 100 mm", abs(r["x"][0] - px[0] - 100) < 1e-6 and abs(r["x"][1] - px[1] - 100) < 1e-6, f"{px} → {r['x']}")

    # szkic 2D na PC: prostokąt kliknięciami, wyciągnięcie myszą, cofanie (Ctrl+Z); obrót wokół krawędzi; kolizja odcinków
    n_przed = E("return S.projekt.bryly.length;")
    klik("tab:szkic")
    r = E("return { n: S.narzedzie, pl: S.plaszczyznaSzkicu(), szk: !!S.szkic };")
    check("szkicownik PC: zakładka Szkic włącza szkic na płaszczyźnie poziomej (XY przy osi Z)", r["n"] == "szkic" and r["pl"] == "XY" and r["szk"], str(r))
    def szkic_klik(du, dv):
        xy = E(f"""const s = S.szkic.s; return SZ.ekran(S.cadDoSwiata(S.zPlaszczyzny([s.start[0] + ({du}), s.start[1] + ({dv})], s.odsuniecie)));""")
        page.mouse.click(xy[0], xy[1])
        E("await SZ.frames(2);")
    def prostokat(bledny=False):
        st = E("await SZ.frames(2); return SZ.ekran(S.api.controls.target.clone());")
        page.mouse.click(st[0] - 260, st[1] + 120)
        E("await SZ.frames(2);")
        szkic_klik(60, 0); szkic_klik(60, 40)
        info = None
        if bledny:
            szkic_klik(30, -20)
            info = E("return { seg: S.szkic.s.segmenty.length, blad: S.szkic.blad && S.szkic.blad.idx, msg: S.msg };")
            page.keyboard.press("Backspace")
            E("await SZ.frames(2);")
            info["poCofnieciu"] = E("return S.szkic.s.segmenty.length;")
            szkic_klik(60, 40)
        szkic_klik(0, 40); szkic_klik(0, 0)
        return info
    prostokat()
    r = E("return { z: S.szkic.s.zamkniety, n: S.szkic.s.segmenty.length, o: S.szkic.s.odsuniecie, widac: S.szkicWidok.grupa.visible };")
    check("szkicownik PC: prostokąt 4 kliknięciami, klik w pierwszy punkt zamyka obrys", r["z"] and r["n"] == 4 and r["widac"], str(r))
    klik("sz:wyciagnij")
    xy = E("""const s = S.szkic.s, c = [s.start[0] + 30, s.start[1] + 20];
              const p = S.zPlaszczyzny(c, s.odsuniecie); p[2] += 50; return SZ.ekran(S.cadDoSwiata(p));""")
    page.mouse.move(xy[0], xy[1], steps=4)
    E("await SZ.frames(3);")
    pod = E("return { h: S.szkic.h, bryla: S.szkicWidok.bryla.visible };")
    page.mouse.click(xy[0], xy[1])
    E("await SZ.czekaj();")
    r = E("""const b = S.projekt.bryly[S.projekt.bryly.length - 1];
             return { n: S.projekt.bryly.length, typ: b.def.typ, h: b.def.h, vol: b.objetosc, zmin: b.poz[2] + b.ramka.min[2], o: b.def.odsuniecie, zazn: S.zazn.join() === b.id };""")
    check("szkicownik PC: wyciągnięcie myszą — podgląd bryły, wysokość z ruchu (50 mm)", pod["bryla"] and pod["h"] == 50, str(pod))
    check("szkicownik PC: bryła z wyciągnięcia 60×40×50 stoi na płaszczyźnie szkicu",
          r["n"] == n_przed + 1 and r["typ"] == "wyciagniecie" and r["h"] == 50 and abs(r["vol"] - 120000) < 0.01 and abs(r["zmin"] - r["o"]) < 1e-6 and r["zazn"], str(r))
    page.keyboard.press("Control+z")
    E("await SZ.czekaj();")
    check("szkicownik PC: Ctrl+Z cofa wyciągnięcie", E("return S.projekt.bryly.length;") == n_przed and "Cofnięto" in E("return S.msg;"), E("return S.msg;"))
    info = prostokat(bledny=True)
    check("szkicownik PC: odcinek przecinający obrys odrzucony (czerwony), Backspace usuwa ostatni",
          info["seg"] == 2 and info["blad"] == 0 and "przecina" in info["msg"] and info["poCofnieciu"] == 1, str(info))
    klik("sz:obrot")
    xy = E("const s = S.szkic.s; return SZ.ekran(S.cadDoSwiata(S.zPlaszczyzny([s.start[0] + 30, s.start[1] + 2], s.odsuniecie)));")
    page.mouse.move(xy[0], xy[1], steps=4)
    E("await SZ.frames(3);")
    os_idx = E("return S.szkic.osIdx;")
    page.mouse.click(xy[0], xy[1])
    E("await SZ.czekaj();")
    r = E("const b = S.projekt.bryly[S.projekt.bryly.length - 1]; return { n: S.projekt.bryly.length, typ: b.def.typ, vol: b.objetosc };")
    check("szkicownik PC: obrót 360° wokół wskazanej krawędzi (walec Ø80 × 60)", os_idx == 0 and r["n"] == n_przed + 1 and r["typ"] == "obrot"
          and abs(r["vol"] - 3.14159265358979 * 1600 * 60) < 0.5, f"oś {os_idx}, {r}")
    page.keyboard.press("Control+z")
    E("await SZ.czekaj();")
    page.keyboard.press("Escape")
    E("await SZ.frames(2);")
    r = E("return { n: S.projekt.bryly.length, narz: S.narzedzie, str: S.strona, widac: S.szkicWidok.grupa.visible };")
    check("szkicownik PC: cofnięty obrót, Esc kończy szkic (szkic schowany)", r["n"] == n_przed and r["narz"] == "wybierz" and r["str"] == "bryly" and not r["widac"], str(r))
    # cofanie przesunięcia grupy, potem znów przesunięcie (dalsze testy go oczekują)
    page.keyboard.press("Control+z")
    E("await SZ.czekaj();")
    r = E("return [SZ.bryla('Slup').poz[0], SZ.bryla('Wspornik_L').poz[0]];")
    check("szkicownik PC: Ctrl+Z cofa przesunięcie grupy", abs(r[0] - px[0]) < 1e-6 and abs(r[1] - px[1]) < 1e-6, f"{r} (przed: {px})")
    klik(f"sel:{ids[0]}")
    page.keyboard.press("Shift+ArrowRight")
    E("await SZ.frames(2);")

    # szkic: łuk styczny + zaokrąglenie narożnika, wyciągnięcie wpisaną wysokością
    h0 = E("return S.historia.length;")
    n0 = E("return S.projekt.bryly.length;")
    n_start = n0
    klik("narz:belka")
    klik("bk:okrag")
    pg = przeciagnij(160, 0)
    E("await SZ.czekaj();")
    r = E("const b = S.projekt.bryly[S.projekt.bryly.length - 1]; return { n: S.projekt.bryly.length, nazwa: b.nazwa, def: b.def };")
    check("szkicownik PC: Belka okrągła przeciągnięciem myszą (Ø 20, długość na siatce)",
          r["n"] == n0 + 1 and r["nazwa"].startswith("Belka") and r["def"]["typ"] == "walec" and r["def"]["r"] == 10 and r["def"]["h"] % 10 == 0, f"{pg} {r}")
    klik("bk:prostokat")
    klik("narz:wybierz")
    n0 = E("return S.projekt.bryly.length;")
    # szkic na ścianie bryły: „Postaw płaszczyznę” + klik w górną ścianę → płaszczyzna na niej, prostokąt, wyciągnięcie stoi na ścianie
    klik("tab:szkic")
    klik("pl:wlasna")
    r0 = E("""const u = S.osGoryIndeks(), c = S.naSiatke(S.swiatDoCad(S.api.controls.target)); c[u] += 200;
              const b = await S.projekt.dodaj({ typ: 'prostopadloscian', dx: 80, dy: 80, dz: 20 }, { nazwa: 'Podstawka', poz: c }); await SZ.frames(3);
              const min = b.poz.map((v, i) => v + b.ramka.min[i]), max = b.poz.map((v, i) => v + b.ramka.max[i]);
              const p = min.map((v, i) => (v + max[i]) / 2); p[u] = max[u];
              return { top: max[u], u, xy: SZ.ekran(S.cadDoSwiata(p)), staw: S.stawianiePl };""")
    page.mouse.click(r0["xy"][0], r0["xy"][1])
    E("await SZ.frames(2);")
    r1 = E("const pl = S.szkic.s.plaszczyzna; return { wl: typeof pl === 'object', n: pl.n, o: pl.o, ods: S.szkic.s.odsuniecie, staw: S.stawianiePl };")
    st = E("await SZ.frames(2); const s = S.szkic.s, pl = s.plaszczyzna; return SZ.ekran(S.cadDoSwiata(S.zPlaszczyzny([0, 0], 0)));")
    page.mouse.click(st[0], st[1])
    E("await SZ.frames(2);")
    szkic_klik(30, 0); szkic_klik(30, 30); szkic_klik(0, 30); szkic_klik(0, 0)
    klik("sz:wysokosc")
    for k in ["1", "0", "Enter"]:
        page.keyboard.press(k)
    E("await SZ.czekaj();")
    r2 = E("""const b = S.projekt.bryly[S.projekt.bryly.length - 1], u = S.osGoryIndeks();
              return { typ: b.def.typ, wl: typeof b.def.plaszczyzna === 'object', vol: b.objetosc, dol: b.poz[u] + b.ramka.min[u] };""")
    check("szkic na ścianie bryły: płaszczyzna postawiona kliknięciem w górną ścianę (normalna = oś góry)",
          r0["staw"] and r1["wl"] and r1["n"][r0["u"]] == 1 and abs(r1["o"][r0["u"]] - r0["top"]) < 1e-3 and r1["ods"] == 0 and not r1["staw"], f"{r0} {r1}")
    check("szkic na ścianie bryły: wyciągnięcie 30 × 30 × 10 stoi na tej ścianie", r2["typ"] == "wyciagniecie" and r2["wl"] and abs(r2["vol"] - 9000) < 0.1 and abs(r2["dol"] - r0["top"]) < 1e-3, str(r2))
    klik("pl:XY")
    page.keyboard.press("Escape")
    E("await S.projekt.usun([S.projekt.bryly.find(x => x.nazwa === 'Podstawka').id]); await SZ.frames(2);")
    klik("tab:bryly")
    n0 = E("return S.projekt.bryly.length;")
    klik("tab:szkic")
    klik("sz:linia")
    st = E("await SZ.frames(2); return SZ.ekran(S.api.controls.target.clone());")
    page.mouse.click(st[0] - 260, st[1] + 120)
    E("await SZ.frames(2);")
    szkic_klik(60, 0)
    klik("sz:lukStyczny")
    szkic_klik(60, 40)
    klik("sz:linia")
    szkic_klik(0, 40); szkic_klik(0, 0)
    klik("sz:zaokraglij")
    szkic_klik(0, 40)
    r = E("""const s = S.szkic.s; const L = s.segmenty.find(x => x.typ === 'luk');
             return { z: s.zamkniety, n: s.segmenty.length, luki: s.segmenty.filter(x => x.typ === 'luk').length, m: L && L.m.map((v, i) => v - s.punkty[0][i]) };""")
    check("szkic PC: łuk styczny (półokrąg dalej od linii) i zaokrąglenie narożnika R10", r["z"] and r["n"] == 5 and r["luki"] == 2, str(r))
    klik("sz:wysokosc")
    for k in ["2", "0", "Enter"]:
        page.keyboard.press(k)
    E("await SZ.czekaj();")
    r = E("const b = S.projekt.bryly[S.projekt.bryly.length - 1]; return { n: S.projekt.bryly.length, typ: b.def.typ, vol: b.objetosc, id: b.id };")
    oczek = (2400 + 3.14159265358979 * 400 / 2 - (100 - 3.14159265358979 * 25)) * 20
    check("szkic PC: wyciągnięcie obrysu z łukiem stycznym i zaokrągleniem", r["n"] == n0 + 1 and r["typ"] == "wyciagniecie" and abs(r["vol"] - oczek) < 1, f"{r['vol']:.1f} / {oczek:.1f}")
    bryla_id = r["id"]
    # powierzchnia między dwiema krzywymi (PC: punkty na płaszczyźnie przez środek bryły), cięcie bryły, pogrubienie
    page.keyboard.press("Escape")
    klik("tab:pow")
    klik("narz:krzywe")
    E(f"window.__widok = [S.api.controls.target.clone(), S.api.camera.position.clone()]; const c = SZ.srodekBryly('{bryla_id}'); S.api.controls.target.copy(c); S.api.controls.update(); await SZ.frames(2);")
    r0 = E(f"""const b = S.bryla('{bryla_id}'), u = S.osGoryIndeks();
               const min = b.poz.map((v, i) => v + b.ramka.min[i]), max = b.poz.map((v, i) => v + b.ramka.max[i]);
               const h = S.naSiatke(S.swiatDoCad(S.api.controls.target))[u];
               return {{ min, max, h, u }};""")
    def krzywa(y):
        for x in (r0["min"][0] - 20, (r0["min"][0] + r0["max"][0]) / 2, r0["max"][0] + 20):
            p3 = [x, y, r0["h"]] if r0["u"] == 2 else [x, r0["h"], y]
            xy = E(f"return SZ.ekran(S.cadDoSwiata({p3}));")
            page.mouse.click(xy[0], xy[1])
            E("await SZ.frames(2);")
        page.keyboard.press("Enter")
        E("await SZ.czekaj();")
    krzywa(r0["min"][1] - 20)
    stan1 = E("return { a: !!(S.krzywe && S.krzywe.a), n: S.projekt.bryly.length };")
    krzywa(r0["max"][1] + 20)
    r = E("const p = S.projekt.bryly[S.projekt.bryly.length - 1]; return { typ: p.def.typ, rodzaj: p.def.rodzaj, pole: p.pole, id: p.id, zazn: S.zazn.join() === p.id };")
    check("powierzchnia PC: dwie krzywe (klik + Enter) → powierzchnia między nimi", stan1["a"] and r["typ"] == "powierzchnia" and r["rodzaj"] == "krzywe" and r["pole"] > 100 and r["zazn"], f"{stan1} {r}")
    pow_id = r["id"]
    klik("narz:wybierz")
    klik("pw:tnij")
    czeka = E("return S.oczekujeB && S.oczekujeB.op;")
    klik("tab:bryly")
    E(f"S.przewin = S.projekt.bryly.findIndex(b => b.id === '{bryla_id}');")
    klik(f"sel:{bryla_id}")
    E("await SZ.czekaj();")
    r = E(f"""const cz = S.projekt.bryly.filter(b => b.def.typ === 'podzial');
              return {{ cz: cz.length, suma: cz.reduce((s, b) => s + b.objetosc, 0), stara: !!S.bryla('{bryla_id}'), powUkryta: !S.bryla('{pow_id}').widoczna }};""")
    check("cięcie PC: „Tnij bryłę” + wskazanie bryły → dwie części o łącznej objętości bryły", czeka == "tnij" and r["cz"] == 2 and abs(r["suma"] - oczek) < 5 and not r["stara"] and r["powUkryta"], str(r))
    E(f"S.przewin = S.projekt.bryly.findIndex(b => b.id === '{pow_id}');")
    klik(f"sel:{pow_id}")
    klik("tab:pow")
    klik("pw:pogrub")
    E("await SZ.czekaj();")
    r = E(f"const b = S.projekt.bryly.find(x => x.def.typ === 'pogrubienie'); return {{ jest: !!b, vol: b && b.objetosc, znikla: !S.bryla('{pow_id}') }};")
    pole_pow = E(f"return {r0['max'][0] - r0['min'][0] + 40} * {r0['max'][1] - r0['min'][1] + 40};")
    check("pogrubienie PC: powierzchnia → bryła o grubości 5 mm", r["jest"] and r["znikla"] and abs(r["vol"] - pole_pow * 5) / (pole_pow * 5) < 0.05, f"{r} ≈ {pole_pow * 5:.0f}")
    page.screenshot(path=str(OUT / "screenshot_szk_pow.png"))
    # cofnij wszystko z tego fragmentu (Ctrl+Z), żeby dalsze sprawdzenia widziały te same bryły co wcześniej
    for _ in range(12):
        if E(f"return S.historia.length;") <= h0: break
        page.keyboard.press("Control+z")
        E("await SZ.czekaj();")
    E("S.api.controls.target.copy(window.__widok[0]); S.api.camera.position.copy(window.__widok[1]); S.api.controls.update(); await SZ.frames(2);")
    check("cofanie (Ctrl+Z) zdejmuje pogrubienie, cięcie, powierzchnię, wyciągnięcie i belkę", E("return S.projekt.bryly.length;") == n_start, f"{E('return S.projekt.bryly.map(b => b.nazwa);')}")
    klik("tab:bryly")

    # eksport STEP: prawdziwe pobranie pliku
    klik("tab:plik")
    pobrane = {}
    for zakres in ["oryginal", "wszystko"]:
        with page.expect_download(timeout=30000) as d:
            klik(f"eksport:{zakres}")
        path = OUT / f"szkicownik_pc_{zakres}.step"
        d.value.save_as(str(path))
        pobrane[zakres] = path.read_bytes()
    t_or, t_all = pobrane["oryginal"].decode("latin-1"), pobrane["wszystko"].decode("latin-1")
    check("szkicownik PC: eksport „Oryginał” pobrany (STEP, części + grupa)", t_or.startswith("ISO-10303-21") and "'Slup'" in t_or and "'Grupa 1'" in t_or and "kopia" not in t_or,
          f"{len(pobrane['oryginal'])} B")
    check("szkicownik PC: eksport „Wszystko” zawiera nowe bryły", "kopia" in t_all and "'Plyta_bazowa'" in t_all and "'Szkicownik'" in t_all, f"{len(pobrane['wszystko'])} B")

    page.screenshot(path=str(OUT / "screenshot_szk_pc.png"))
    klik("wroc")
    r = E("""await SZ.frames(3);
             const szk = V.parts.filter(p => p.zr && p.zr.typ === 'szkic');
             return { akt: S.aktywny, op: V.parts.every(p => p.mesh.material.opacity === 1), vis: V.parts.every(p => p.mesh.visible),
                      nowe: szk.length, holdery: [...S.wezly.values()].filter(w => w.holder.visible).length, panel: !!S.panel.mesh.parent,
                      drzewo: V.treeRows.some(x => x.name === 'Szkicownik'), slupX: V.parts.find(p => p.name === 'Slup').mesh.position.x };""")
    check("szkicownik PC: „Wróć do podglądu” — bryły stają się częściami podglądu (gałąź „Szkicownik”)",
          not r["akt"] and r["op"] and r["vis"] and r["nowe"] == 2 and r["holdery"] == 0 and r["drzewo"] and not r["panel"], str(r))
    check("szkicownik PC: przesunięcie części oryginału w Szkicowniku widać w podglądzie", abs(r["slupX"] - 0.1) < 1e-6, f"Slup x = {r['slupX']} m")
    with page.expect_download(timeout=120000) as d:
        page.click("#btnSaveStep")
    zapis = OUT / "zapis_szkic.step"
    d.value.save_as(str(zapis))
    cz = czytaj_step(zapis)
    nazwy = [c["nazwa"] for c in cz]
    slup = [c for c in cz if c["nazwa"] == "Slup"]
    # wynik różnicy może mieć kilka brył (walec przeciął prostopadłościan) — wtedy jedna część z kilkoma bryłami
    check("podgląd → „Zapisz STEP”: oryginał + bryły ze Szkicownika",
          all(n in nazwy for n in ["Plyta_bazowa", "Slup", "Wspornik_L", "Silownik_DSNU", "Prostopadłościan 1 (kopia)"]) and len(cz) >= 6
          and all("Szkicownik" in c["sciezka"] or c["nazwa"] == "Szkicownik" for c in cz if c["nazwa"].startswith("Prostopad") or c["nazwa"] == "Szkicownik")
          and slup and round(slup[0]["min"][0]) == -75, ", ".join(nazwy))
    r = E("""const p = V.parts.find(x => x.zr && x.zr.typ === 'szkic'), id = p.zr.id;
             const b0 = [...S.bryla(id).poz];
             p.mesh.position.x += 0.05; p.mesh.updateMatrix();
             await V.przelaczSzkicownik(true); await SZ.frames(3);
             const b1 = [...S.bryla(id).poz];
             await V.przelaczSzkicownik(false); await SZ.frames(3);
             return { dx: b1[0] - b0[0], x: p.mesh.position.x, czesci: V.parts.filter(x => x.zr && x.zr.typ === 'szkic').length };""")
    check("część ze Szkicownika przesunięta w podglądzie → to samo położenie po wejściu do Szkicownika", abs(r["dx"] - 50) < 1e-6 and r["czesci"] == 2, str(r))
    page.mouse.click(820, 660)
    check("po powrocie: klik w model znów wybiera część (viewer działa)", page.is_visible("#picked"))
    page.close()
    check("szkicownik PC: brak błędów w konsoli", not errors, "; ".join(errors[:5]))


def test_szkicownik_vr(browser):
    print("\n=== CZĘŚĆ 6: SZKICOWNIK W GOGLACH (emulator Meta Quest 3) ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    ctx.add_init_script(script=IWER_INIT)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.evaluate(SZ_HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T, SZ = window.SZ; const S = V.szkicownik; {js} }})()")
    E("T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);")
    E("await T.palClick('page:menu'); await T.frames(3);")
    h = E("return await T.palClick('tryb:szkicownik');")
    page.wait_for_function("window.__viewer.szkicownik && window.__viewer.szkicownik.stanSilnika === 'gotowy'", timeout=90000)
    E("await SZ.frames(5);")
    check("szkicownik VR: wejście z Menu, panel szkicownika na lewym kontrolerze",
          E("return S.aktywny && S.panel.mesh.visible && S.panel.mesh.parent === T.ctrl('left') && !V.pal.mesh.visible;"), f"hover={h}")

    # nowa bryła rozciąganiem: spust w punkcie A, przeciągnięcie czubkiem kontrolera do B, puszczenie
    r = E("""const h = await SZ.klik('narz:prostopadloscian');
             const A = [0.05, 1.35, -0.6];
             T.tipAt('right', A); await T.frames(4);
             const czubek = S.znaczniki.some(z => z.visible && z.userData.kolor.getHex() === 0x00c7be);
             T.btn('right', 'trigger', 1); await T.frames(3);
             T.tipAt('right', [A[0] + 0.15, A[1] + 0.10, A[2] - 0.06]); await T.frames(5);
             const opis = S.tworzenie && S.tworzenie.ksztalt && S.tworzenie.ksztalt.opis;
             T.btn('right', 'trigger', 0); await T.frames(3);
             while (S.projekt.bryly.length < 1 || S.zajety) await new Promise(r => setTimeout(r, 30));
             await SZ.klik('narz:wybierz');
             const b = S.projekt.bryly[0];
             return { h, czubek, opis, def: b.def, skala: V.pivot.scale.x };""")
    d = r["def"]
    oczek = [150 / r["skala"], 60 / r["skala"], 100 / r["skala"]]
    check("szkicownik VR: punkt na czubku kontrolera przy narzędziu bryły", r["czubek"] and r["h"] == "narz:prostopadloscian", str(r["h"]))
    check("szkicownik VR: prostopadłościan rozciągnięty ręką (wymiary z ruchu, na siatce)",
          r["opis"] and all(abs(d[k] / 10 - round(d[k] / 10)) < 1e-9 for k in ("dx", "dy", "dz"))
          and all(abs(d[k] - o) <= 10.001 for k, o in zip(("dx", "dy", "dz"), oczek)), f"{d['dx']}×{d['dy']}×{d['dz']} mm (ruch ≈ {[round(v) for v in oczek]}), podgląd: {r['opis']}")

    # grip na bryle: przesuw ręką o 10 cm, snap 10 mm
    r = E("""const id = S.projekt.bryly[0].id;
             const c = SZ.srodekBryly(id), p0 = [...S.projekt.bryly[0].poz];
             T.pose('right', [c.x + 0.05, c.y + 0.25, c.z + 0.25], c.toArray()); await T.frames(4);
             const traf = T.ctrl('right').userData.szk.traf && T.ctrl('right').userData.szk.traf.id;
             const zolty = S.znaczniki.some(z => z.visible && z.userData.kolor.getHex() === 0xffd60a);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const zielony = S.znaczniki.some(z => z.visible && z.userData.kolor.getHex() === 0x34c759);
             T.pose('right', [c.x + 0.15, c.y + 0.25, c.z + 0.25], [c.x + 0.1, c.y, c.z]); await T.frames(5);
             const pd = S.projekt.bryly[0].poz.map((v, i) => v - p0[i]);
             T.btn('right', 'squeeze', 0); await T.frames(3);
             return { traf: traf === id, pd, skala: V.pivot.scale.x, zolty, zielony };""")
    oczek = 100 / r["skala"]
    check("szkicownik VR: grip chwyta bryłę pod promieniem", r["traf"])
    check("szkicownik VR: wyraźny punkt na bryle (żółty pod promieniem, zielony w chwycie)", r["zolty"] and r["zielony"], str(r))
    check("szkicownik VR: przesuw ręką 10 cm → bryła na siatce 10 mm", all(abs(v / 10 - round(v / 10)) < 1e-6 for v in r["pd"]) and abs(r["pd"][0] - oczek) <= 5.001,
          f"Δ {[round(v, 2) for v in r['pd']]} mm (bez snapu {oczek:.1f})")

    # dwie ręce: skala 2×
    r = E("""const id = S.projekt.bryly[0].id;
             const c = SZ.srodekBryly(id);
             T.pose('right', [c.x + 0.05, c.y + 0.25, c.z + 0.25], c.toArray()); await T.frames(3);
             T.btn('right', 'squeeze', 1); await T.frames(3);
             T.pose('left', [c.x - 0.15, c.y + 0.25, c.z + 0.25]); await T.frames(3);
             T.btn('left', 'squeeze', 1); await T.frames(4);
             const two = !!S.dwieRece;
             const rp = T.ctrl('right').getWorldPosition(new V.THREE.Vector3()), lp = T.ctrl('left').getWorldPosition(new V.THREE.Vector3());
             T.pose('left', rp.clone().addScaledVector(lp.clone().sub(rp), 2).toArray()); await T.frames(5);
             const s = S.projekt.bryly[0].skala;
             T.btn('left', 'squeeze', 0); T.btn('right', 'squeeze', 0); await T.frames(4);
             T.pose('left', [-0.25, 1.1, -0.25]); await T.frames(3);
             return { two, s };""")
    check("szkicownik VR: dwa gripy = skala bryły 2× (snap 0,05)", r["two"] and abs(r["s"] - 2) < 1e-9, f"×{r['s']}")

    # kula + różnica (A i B z listy), kopia
    E("""await SZ.klik('narz:kula');
         T.tipAt('right', [0.3, 1.4, -0.5]); await T.frames(3); T.btn('right', 'trigger', 1); await T.frames(3);
         T.tipAt('right', [0.36, 1.4, -0.5]); await T.frames(4); T.btn('right', 'trigger', 0); await T.frames(3);
         while (S.projekt.bryly.length < 2 || S.zajety) await new Promise(r => setTimeout(r, 30));
         await SZ.klik('narz:wybierz');""")
    ids = E("return S.projekt.bryly.map(b => b.id);")
    vA = E("return S.projekt.bryly[0].objetosc * S.projekt.bryly[0].skala ** 3;")
    E("S.projekt.ustawTransformacje(S.projekt.bryly[1].id, { poz: [...S.projekt.bryly[0].poz] }); await SZ.frames(2);")
    for k in [f"sel:{ids[0]}", "tab:edycja", "op:roznica", "tab:bryly", f"sel:{ids[1]}"]:
        E(f"await SZ.klik('{k}');")
    E("await SZ.czekaj();")
    r = E("return { n: S.projekt.bryly.length, typ: S.projekt.bryly[0].def.typ, vol: S.projekt.bryly[0].objetosc };")
    check("szkicownik VR: różnica prostopadłościan − kula", r["n"] == 1 and r["typ"] == "boolean" and 0 < r["vol"] < vA - 1000, f"{r['vol']:.0f} < {vA:.0f} mm³")
    E("await SZ.klik('kopiuj'); await SZ.czekaj();")
    check("szkicownik VR: kopia z panelu", E("return S.projekt.bryly.length;") == 2)

    # trzymasz bryłę: prawy spust = kopia zostaje w miejscu, A = usuwa trzymaną
    r = E("""const b = S.projekt.bryly[0], id = b.id, n0 = S.projekt.bryly.length;
             const c = SZ.srodekBryly(id);
             T.pose('right', [c.x + 0.05, c.y + 0.25, c.z + 0.25], c.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             T.pose('right', [c.x + 0.10, c.y + 0.25, c.z + 0.25], [c.x + 0.05, c.y, c.z]); await T.frames(4);
             const pozKopii = [...b.poz];
             await T.click('right', 'trigger'); await SZ.czekaj();
             T.pose('right', [c.x + 0.20, c.y + 0.25, c.z + 0.25], [c.x + 0.15, c.y, c.z]); await T.frames(4);
             const kop = S.projekt.bryly.find(x => x.nazwa === b.nazwa + ' (kopia)' && x.id !== id && Math.abs(x.poz[0] - pozKopii[0]) < 1e-6);
             const n1 = S.projekt.bryly.length;
             const dalej = S.projekt.bryla(id).poz[0] - pozKopii[0];
             const shots0 = document.getElementById('shotCount').textContent;
             await T.click('right', 'a-button'); await SZ.czekaj();
             T.btn('right', 'squeeze', 0); await T.frames(3);
             return { n0, n1, kop: !!kop, dalej, usunieta: !S.projekt.bryla(id), n2: S.projekt.bryly.length,
                      bezZrzutu: document.getElementById('shotCount').textContent === shots0 };""")
    check("szkicownik VR: trzymana bryła + prawy spust = kopia zostaje w miejscu", r["n1"] == r["n0"] + 1 and r["kop"] and r["dalej"] > 1, str(r))
    check("szkicownik VR: trzymana bryła + A = usunięta (bez zrzutu)", r["usunieta"] and r["n2"] == r["n0"] and r["bezZrzutu"], str(r))

    # B = cofnij: usunięta bryła wraca; potem usuwamy ją znowu panelem
    r = E("""const ids0 = S.projekt.bryly.map(b => b.id);
             T.pose('right', [0.6, 1.6, 0.3], [1.5, 2.5, 0.5]); await T.frames(3);
             await T.click('right', 'b-button'); await SZ.czekaj();
             const wrocila = S.projekt.bryly.find(b => !ids0.includes(b.id));
             const msg = S.msg;
             if (wrocila) { S.wybierz(wrocila.id); await SZ.klik('usun'); await SZ.czekaj(); }
             return { wrocila: !!wrocila, msg, n: S.projekt.bryly.length, n0: ids0.length };""")
    check("szkicownik VR: B cofa usunięcie bryły", r["wrocila"] and "Cofnięto" in r["msg"] and r["n"] == r["n0"], str(r))

    # szkic w goglach: prostokąt czubkiem kontrolera, wyciągnięcie ruchem ręki, B = cofnij
    r = E("""const n0 = S.projekt.bryly.length;
             const hv = await SZ.klik('tab:szkic');
             const s = () => S.szkic.s;
             T.tipAt('right', [0.35, 1.3, -0.55]); await T.frames(4);
             const kursor = !!S.szkic.kursor;
             await T.click('right', 'trigger');
             const o = s().odsuniecie, st = [...s().start];
             const wp = (du, dv, dn = 0) => { const p = S.zPlaszczyzny([st[0] + du, st[1] + dv], o + dn); return S.cadDoSwiata(p).toArray(); };
             for (const [du, dv] of [[60, 0], [60, 40], [0, 40], [0, 0]]) { T.tipAt('right', wp(du, dv)); await T.frames(3); await T.click('right', 'trigger'); }
             const zamkniety = s().zamkniety;
             await SZ.klik('sz:wyciagnij');
             T.tipAt('right', wp(30, 20, 40)); await T.frames(4);
             const hh = S.szkic.h, pod = S.szkicWidok.bryla.visible;
             await T.click('right', 'trigger'); await SZ.czekaj();
             const b = S.projekt.bryly[S.projekt.bryly.length - 1];
             const wynik = { n: S.projekt.bryly.length - n0, typ: b.def.typ, h: b.def.h, vol: b.objetosc };
             T.pose('right', [0.6, 1.6, 0.3], [1.5, 2.5, 0.5]); await T.frames(3);
             await T.click('right', 'b-button'); await SZ.czekaj();
             const poB = S.projekt.bryly.length - n0;
             await SZ.klik('tab:bryly');
             return { hv, kursor, zamkniety, hh, pod, ...wynik, poB, narz: S.narzedzie };""")
    check("szkicownik VR: szkic czubkiem kontrolera — obrys zamknięty", r["hv"] == "tab:szkic" and r["kursor"] and r["zamkniety"], str(r))
    check("szkicownik VR: wyciągnięcie ruchem ręki (40 mm) → bryła 60×40×40", r["pod"] and r["hh"] == 40 and r["n"] == 1 and r["typ"] == "wyciagniecie"
          and abs(r["vol"] - 96000) < 0.01, str(r))
    check("szkicownik VR: B cofa wyciągnięcie, zakładka Bryły = narzędzie Wybierz", r["poB"] == 0 and r["narz"] == "wybierz", str(r))

    # wstążka: oba spusty, ręce prowadzone razem → powierzchnia rozpięta między czubkami; B cofa
    r = E("""const n0 = S.projekt.bryly.length;
             const hv = await SZ.klik('tab:pow');
             await SZ.klik('narz:wstazka');
             const y = 1.3, z0 = -0.45;
             T.tipAt('left', [-0.1, y, z0]); T.tipAt('right', [0.1, y, z0]); await T.frames(3);
             T.btn('left', 'trigger', 1); T.btn('right', 'trigger', 1); await T.frames(3);
             const start = !!S.wstazka;
             for (let i = 1; i <= 15; i++) { T.tipAt('left', [-0.1, y, z0 - i * 0.01]); T.tipAt('right', [0.1, y + 0.002 * i, z0 - i * 0.01]); await T.frames(2); }
             const pary = S.wstazka ? S.wstazka.lewa.length : 0;
             T.btn('left', 'trigger', 0); T.btn('right', 'trigger', 0); await T.frames(3);
             await SZ.czekaj();
             const p = S.projekt.bryly[S.projekt.bryly.length - 1];
             const sw = new V.THREE.Vector3(); S.root.getWorldScale(sw);
             const wynik = { n: S.projekt.bryly.length - n0, typ: p && p.def.typ, pole: p && p.pole, oczek: 0.2 * 0.15 / (sw.x * sw.x) };
             T.pose('right', [0.6, 1.6, 0.3], [1.5, 2.5, 0.5]); await T.frames(3);
             await T.click('right', 'b-button'); await SZ.czekaj();
             await SZ.klik('tab:bryly');
             return { hv, start, pary, ...wynik, poB: S.projekt.bryly.length - n0 };""")
    check("szkicownik VR: wstążka z dwóch rąk → powierzchnia między czubkami kontrolerów",
          r["hv"] == "tab:pow" and r["start"] and r["pary"] >= 5 and r["n"] == 1 and r["typ"] == "powierzchnia" and abs(r["pole"] - r["oczek"]) / r["oczek"] < 0.1, str(r))
    check("szkicownik VR: B cofa wstążkę", r["poB"] == 0, str(r))

    # Belka w Szkicowniku: A → B czubkiem kontrolera, długość na siatce, gałka = bok a; B cofa
    r = E("""const n0 = S.projekt.bryly.length;
             const hv = await SZ.klik('narz:belka');
             const A = [0.2, 1.3, -0.5];
             T.tipAt('right', A); await T.frames(3);
             T.pose('left', [-0.25, 1.1, -0.25]); await T.frames(2);
             window.__xrDevice.controllers.right.updateAxes('thumbstick', 0, -1); await T.frames(10);
             window.__xrDevice.controllers.right.updateAxes('thumbstick', 0, 0); await T.frames(2);
             const a = S.belka.a;
             S.belka.a = 30; S.belka.b = 20;
             T.btn('right', 'trigger', 1); await T.frames(3);
             for (let i = 1; i <= 8; i++) { T.tipAt('right', [A[0], A[1], A[2] - i * 0.02]); await T.frames(2); }
             const opis = S.tworzenie && S.tworzenie.ksztalt && S.tworzenie.ksztalt.opis;
             T.btn('right', 'trigger', 0); await SZ.czekaj();
             const b = S.projekt.bryly[S.projekt.bryly.length - 1];
             const wynik = { n: S.projekt.bryly.length - n0, nazwa: b.nazwa, def: b.def, obr: b.obr, vol: b.objetosc };
             T.pose('right', [0.6, 1.6, 0.3], [1.5, 2.5, 0.5]); await T.frames(3);
             await T.click('right', 'b-button'); await SZ.czekaj();
             await SZ.klik('narz:wybierz');
             return { hv, a, opis, ...wynik, poB: S.projekt.bryly.length - n0 };""")
    d = r["def"]
    check("szkicownik VR: Belka od A do B (30 × 20 mm, długość na siatce 10 mm), gałka zmienia bok a",
          r["hv"] == "narz:belka" and r["a"] > 20 and r["opis"] and r["n"] == 1 and r["nazwa"].startswith("Belka") and d["typ"] == "prostopadloscian"
          and d["dx"] == 30 and d["dz"] == 20 and d["dy"] % 10 == 0 and d["dy"] > 0 and abs(r["vol"] - 600 * d["dy"]) < 0.1, str(r))
    check("szkicownik VR: B cofa belkę", r["poB"] == 0, str(r))

    # cięcie płaszczyznami z rąk: zaznacz bryłę, prawa ręka = płaszczyzna, spust = 2 kawałki; lewy spust = druga płaszczyzna → krawędź, 4 kawałki
    r = E("""const n0 = S.projekt.bryly.length;
             const sw = new V.THREE.Vector3(); S.root.getWorldScale(sw);
             const W = new V.THREE.Vector3(0.2, 1.3, -0.6), bokMM = Math.round(0.1 / sw.x);
             const nowa = async (nazwa) => { const b = await S.projekt.dodaj({ typ: 'prostopadloscian', dx: bokMM, dy: bokMM, dz: bokMM }, { nazwa, poz: S.swiatDoCad(W) }); await SZ.frames(2); return b; };
             const b1 = await nowa('DoCiecia');
             const hv = await SZ.klik('narz:ciecie');
             S.wybierz(b1.id);
             T.pose('right', [W.x + 0.02, W.y, W.z + 0.165], [W.x + 0.02, W.y, W.z - 1]); await T.frames(4);
             const kw = S.ciecie.widok && S.ciecie.widok.kw[0].visible;
             await T.click('right', 'trigger'); await SZ.czekaj();
             const kaw = S.projekt.bryly.filter(b => b.def.typ === 'ciecie').map(b => Math.round(b.objetosc / b1.objetosc * 100));
             // dwie płaszczyzny: lewa ręka wskazuje w bok (płaszczyzna prostopadła do drugiej)
             const b2 = await nowa('DoCiecia2');
             S.wybierz(b2.id);
             T.pose('left', [W.x + 0.165, W.y, W.z + 0.01], [W.x - 1, W.y, W.z + 0.01]); await T.frames(3);
             await T.click('left', 'trigger'); await T.frames(4);
             const dwie = S.ciecie.dwie, krawedz = S.ciecie.krawedz;
             const przed = S.projekt.bryly.length;
             await T.click('right', 'trigger'); await SZ.czekaj();
             const kaw4 = S.projekt.bryly.length - przed + 1;
             // płaszczyzna obok bryły → komunikat, nic się nie zmienia
             const b3 = await nowa('DoCiecia3');
             S.wybierz(b3.id); S.ciecie.dwie = false;
             T.pose('right', [W.x + 0.5, W.y, W.z + 0.165], [W.x + 0.5, W.y, W.z - 1]); await T.frames(4);
             await T.click('right', 'trigger'); await SZ.czekaj();
             const msg = S.msg, b3jest = !!S.bryla(b3.id);
             const limit = S.silnik.limity.CIECIE_TIMEOUT_MS;
             await S.projekt.usun(S.projekt.bryly.filter(b => b.nazwa.startsWith('DoCiecia')).map(b => b.id)); await SZ.frames(2);
             await SZ.klik('narz:wybierz'); T.pose('left', [-0.25, 1.1, -0.25]); await T.frames(2);
             return { hv, kw, kaw, dwie, krawedz, kaw4, msg, b3jest, limit };""")
    check("cięcie z rąk: kwadrat w ręce, spust tnie zaznaczoną bryłę na 2 kawałki (70 % / 30 %)",
          r["hv"] == "narz:ciecie" and r["kw"] and sorted(r["kaw"]) == [30, 70], str(r))
    check("cięcie z rąk: lewy spust = druga płaszczyzna, widać krawędź przecięcia, 4 kawałki", r["dwie"] and r["krawedz"] and r["kaw4"] == 4, str(r))
    check("cięcie z rąk: płaszczyzna obok bryły → komunikat; limit czasu 12 s", "nie przecina" in r["msg"] and r["b3jest"] and r["limit"] == 12000, str(r))

    # spust w pustym miejscu = odznacz
    E("T.pose('right', [0.6, 1.6, 0.3], [1.5, 2.5, 0.5]); await T.frames(3); await T.click('right', 'trigger');")
    check("szkicownik VR: spust w pustym miejscu odznacza", E("return S.zazn.length;") == 0)

    # eksport z gogli (pobranie)
    E("await SZ.klik('tab:plik');")
    with page.expect_download(timeout=30000) as d:
        E("await SZ.klik('eksport:wszystko'); await SZ.czekaj();")
    path = OUT / "szkicownik_vr_wszystko.step"
    d.value.save_as(str(path))
    check("szkicownik VR: eksport STEP z gogli", path.read_bytes().startswith(b"ISO-10303-21"), f"{path.stat().st_size} B")
    E("await SZ.klik('tab:bryly'); T.pose('left', [-0.12, 1.32, -0.35], [-0.12, 1.25, -0.9]); T.pose('right', [0.15, 1.3, -0.4], [-0.1, 1.35, -0.4]); await T.frames(8);")
    page.screenshot(path=str(OUT / "screenshot_szk_vr.png"))

    # powrót do podglądu
    E("T.pose('left', [-0.25, 1.1, -0.25]); await T.frames(3); await SZ.klik('tab:plik'); await SZ.klik('wroc'); await T.frames(5);")
    r = E("return { akt: S.aktywny, pal: V.pal.mesh.visible, op: V.parts.every(p => p.mesh.material.opacity === 1) };")
    check("szkicownik VR: „Wróć do podglądu” — panel viewera wraca", not r["akt"] and r["pal"] and r["op"], str(r))
    hv = E("await T.palClick('page:narzedzia'); return await T.palClick('tool:miarka');")
    check("po powrocie: panel viewera działa (klik w narzędzie)", E("return V.S.tool;") == "miarka", f"hover={hv}")
    r = E("""V.paletteAction('tool:wskaz'); V.paletteAction('grab:czesc'); await T.frames(3);
             const szk = V.parts.filter(p => p.zr && p.zr.typ === 'szkic');
             const m = szk[szk.length - 1].mesh;
             const bb = new V.THREE.Box3().setFromObject(m), c = bb.min.clone().lerp(bb.max, 0.12);
             const x0 = new Map(szk.map(p => [p.mesh, p.mesh.position.x]));
             T.tipAt('right', c.toArray()); await T.frames(4);
             T.btn('right', 'squeeze', 1); await T.frames(4);
             const held = T.ctrl('right').userData.held;
             T.tipAt('right', [c.x + 0.1, c.y, c.z]); await T.frames(4);
             const hm = held && held.meshes && held.meshes[0];
             const dx = hm && x0.has(hm) ? hm.position.x - x0.get(hm) : null;
             T.btn('right', 'squeeze', 0); await T.frames(3);
             return { n: szk.length, kind: held && held.kind, nazwy: held && held.meshes ? held.meshes.map(x => x.name) : [], dx, skala: V.pivot.scale.x };""")
    check("bryła ze Szkicownika w podglądzie: grip chwyta ją jak część i przesuwa",
          r["n"] == 2 and r["kind"] == "parts" and len(r["nazwy"]) == 1 and abs(r["dx"] - 0.1 / r["skala"]) < 0.003, str(r))
    page.close()
    ctx.close()
    check("szkicownik VR: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
# Migawka stanu pracy (do porównania przed zapisem i po otwarciu projektu)
STAN_JS = """(() => {
  const V = window.__viewer, r5 = (x) => Math.round(x * 1e5) / 1e5;
  const ms = (m) => (Array.isArray(m.material) ? m.material : [m.material]);
  const mt = (o) => { o.updateMatrix(); return Array.from(o.matrix.elements).map(r5); };
  return {
    czesci: V.parts.map((p) => ({ n: p.name, m: mt(p.mesh), v: p.mesh.visible, k: ms(p.mesh).map((x) => x.color.getHexString()),
                                 o: ms(p.mesh).map((x) => x.userData.origColor.getHexString()), pol: !!p.mesh.userData.ghost, bp: !!p.bezPrzekroju,
                                 g: p.grupa || null, kopia: !!p.kopia, typ: p.zr && p.zr.typ, man: !!p.manipulacja, sciezka: p.path.join('/'),
                                 tri: p.mesh.geometry.index ? p.mesh.geometry.index.count : 0 })),
    drzewo: V.treeRows.map((r) => r.name + (r.obj.visible ? '' : ' [ukryte]')),
    grupy: V.grupyCzesci.map((g) => g.id + ':' + g.nazwa + ':' + (g.opis || '')),
    opisy: V.parts.map((p) => p.opis || ''),
    rys: V.strokes.map((s) => [s.points.length, r5(s.radii[1]), s.color, s.grupa, mt(s.root).join()]),
    miary: V.measures.map((m) => m.text),
    kom: V.notes.map((n) => [n.num, n.text, n.part && n.part.name]),
    kartki: V.kartki.map((k) => [k.nazwa, k.rozmiar, k.warstwy.length, k.ileKresek(), k.kratka, mt(k.root).join()]),
    zdj: V.zdjecia.map((z) => [z.nazwa, z.bezTla, z.przezr, r5(z.szer), r5(z.wys), mt(z.root).join()]),
    mk: V.manekiny.map((m) => [m.nazwa, r5(m.H), m.nogi, m.root.position.toArray().map(r5).join()]),
    przekroj: [V.section.on, V.section.axis, r5(V.section.local.constant)],
    roz: V.rozstrzelF, gora: document.getElementById('upAxis').value,
    pliki: V.pliki.map((f) => f.id + ':' + f.nazwa),
  };
})()"""

def test_projekt(browser):
    print("\n=== CZĘŚĆ 11: PROJEKT .cadvr (zapis całej pracy, otwarcie, Google Drive, autozapis, Szkicownik) ===")
    errors = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    ctx.add_init_script(script=IWER_INIT + """
      localStorage.setItem('cad-vr-viewer-token', JSON.stringify({ token: 'tok-test', expires: Date.now() + 3600e3 }));
      localStorage.setItem('cad-vr-viewer-ustawienia', JSON.stringify({ clientId: 'test-client' }));""")
    gm = GoogleMock(); gm.install(ctx)
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    stl = OUT / "test_szescian.stl"
    zapisz_stl_szescian(stl)
    page.set_input_files("#fileAdd", str(stl))
    page.wait_for_function("window.__viewer.pliki.length === 2", timeout=30000)
    E = lambda js_: page.evaluate(f"(async () => {{ const V = window.__viewer, THREE = V.THREE; {js_} }})()")
    # różnorodna praca: przesunięcie, kolor, półprzezroczystość, ukrycie, bez przekroju, kopia, grupa, Montaż, rysunek, miara,
    # komentarz, kartka z kreską, zdjęcie, manekin, przekrój, rozstrzelenie
    E("""const P = V.parts;
         P[0].mesh.position.x += 0.05; P[0].mesh.updateMatrix();
         V.paintMeshes([P[1].mesh], '#ff2299');
         V.setGhost(P[2].mesh, true);
         V.hideObjects([P[3].mesh]);
         V.ustawBezPrzekroju([P[0].mesh], true);
         const [k] = V.copyParts([P[1].mesh]); k.position.y += 0.1; k.updateMatrix();
         V.selectObject(P[0].mesh); V.S.wiele = true; V.selectObject(P[4].mesh); V.grupujZaznaczone(); V.S.wiele = false;
         { const g = V.grupaCzesci(P[0]); g.nazwa = 'Zespół napędu'; g.opis = 'Silnik z przekładnią'; P[1].opis = 'Wspornik spawany'; }
         V.montazStan.kat = 'sruby'; V.montazStan.norma = 'DIN912'; V.montazStan.d = 8; V.montazStan.L = 40; V.wstawMontaz();
         V.montazStan.kat = 'klucze'; V.wstawMontaz();
         const s = new V.Stroke('#0a84ff');
         for (let i = 0; i < 6; i++) s.addPoint(new THREE.Vector3(0.01 * i, 0.02 * Math.sin(i), 0.05), 0.002 + 0.0005 * i);
         s.finish(); V.strokes.push(s);
         const m = new V.Measure(new THREE.Vector3(0, 0, 0)); m.setB(new THREE.Vector3(0.1234, 0, 0)); V.measures.push(m);
         V.annoRoot.updateMatrixWorld(true);
         const n = V.createNote(V.annoRoot.localToWorld(new THREE.Vector3(0.02, 0.02, 0.02)), null, P[0].mesh); n.setText('Sprawdzić luz ąęś');
         const kk = new V.Kartka({ rozmiar: 'A3', nazwa: 'Szkic testowy' });
         kk.warstwy[0].kreski.push({ rysik: 'olowek', kolor: '#202124', pkt: [[0.05, 0.05, 1], [0.15, 0.1, 0.5]] }); kk.przerysuj(kk.warstwy[0]);
         kk.ustawKratke(false); kk.root.position.set(0.1, 0.2, 0.3); kk.rodzic = V.annoRoot; V.annoRoot.add(kk.root); V.kartki.push(kk);
         const cv = document.createElement('canvas'); cv.width = 64; cv.height = 32; const x = cv.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, 64, 32); x.fillStyle = '#c00'; x.fillRect(10, 5, 20, 20);
         const zb = await new Promise((ok) => cv.toBlob(ok, 'image/png'));
         const z = await V.wstawZdjecie(zb, 'szkic_klienta.png'); V.akcjaZdjecia(z, 'tlo');
         const mk = V.dodajManekina(95); mk.root.position.x += 0.2; mk.ustawNogi('kuca');
         V.setSectionAxis('Y', 0.01);
         V.ustawRozstrzelenie(0.3);""")
    przed = page.evaluate(STAN_JS)
    with page.expect_download(timeout=60000) as d:
        page.click("#btnProjZapisz")
    plik = OUT / "projekt_test.cadvr"
    d.value.save_as(str(plik))
    import zipfile
    z = zipfile.ZipFile(plik)
    nazwy = z.namelist()
    pj = json.loads(z.read("projekt.json"))
    check("„Zapisz projekt”: jeden plik .cadvr (ZIP) — projekt.json, oba pliki CAD, siatki Montażu, zdjęcie",
          z.testzip() is None and d.value.suggested_filename == "test_zlozenie.cadvr" and sum(n.startswith("pliki/") for n in nazwy) == 2
          and any(n.endswith("test_zlozenie.step") for n in nazwy) and sum(n.startswith("geometrie/") for n in nazwy) == 2
          and sum(n.startswith("obrazy/") for n in nazwy) == 1 and pj["format"] == "cadvr", str(nazwy))
    check("projekt.json: części (z pliku po numerze, kopia, Montaż), rysunek, miara, komentarz, kartka, zdjęcie, manekin, widok",
          len(pj["czesci"]) == len(przed["czesci"]) and sum("nr" in c for c in pj["czesci"]) == 5 and sum("kopiaZ" in c for c in pj["czesci"]) == 1
          and sum("geo" in c for c in pj["czesci"]) == 2 and len(pj["rysunki"]) == 1 and len(pj["miary"]) == 1 and pj["komentarze"]["lista"][0]["tekst"] == "Sprawdzić luz ąęś"
          and len(pj["kartki"]) == 1 and len(pj["zdjecia"]) == 1 and len(pj["manekiny"]) == 1 and pj["widok"]["gora"] == "Z" and pj["widok"]["rozstrzel"] == 0.3,
          f"{len(pj['czesci'])} części")
    # inny model (zamyka pracę), potem otwarcie projektu
    page.set_input_files("#fileInput", str(stl))
    page.wait_for_function("window.__viewer.pliki.length === 1 && window.__viewer.parts.length === 1", timeout=30000)
    E("V.hideObjects([V.parts[0].mesh]);")
    page.select_option("#upAxis", "Y")
    page.set_input_files("#projFile", str(plik))
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Projekt') || document.getElementById('status').textContent.startsWith('Błąd')", timeout=90000)
    status = page.evaluate("document.getElementById('status').textContent")
    po = page.evaluate(STAN_JS)
    rozne = [k for k in przed if przed[k] != po[k]]
    check("otwarcie projektu: wszystko jak przed zapisem (części, kolory, ukrycia, kopie, grupy, Montaż, rysunki, miary, komentarze, kartka, zdjęcie, manekin, przekrój, rozstrzelenie, oś)",
          not rozne, status.replace("\n", " | ") + (f" RÓŻNICE: {rozne} " + str([(przed[k], po[k]) for k in rozne])[:600] if rozne else ""))
    r = E("""return { stol: V.placementMode, undo: V.undoStack.length, nazwa: V.projektPlik && V.projektPlik.nazwa, ost: V.recentList.map((x) => x.name),
                  wymiary: V.modelSize.toArray().map((x) => Math.round(x * 1000)), zmiana: V.licznikZmian === V.zmianyZapisane };""")
    check("po otwarciu: pusta lista cofania, projekt w „Ostatnich”, nic do autozapisu", r["undo"] == 0 and "projekt_test.cadvr" in r["ost"] and r["zmiana"]
          and r["nazwa"] == "projekt_test.cadvr", str(r))
    # dalsza praca na otwartym projekcie: przesunięcie kopii działa, zapis STEP dalej działa (części z pliku powiązane)
    E("const k = V.parts.find((p) => p.kopia); k.mesh.position.z += 0.02; k.mesh.updateMatrix();")
    with page.expect_download(timeout=120000) as d2:
        page.click("#btnSaveStep")
    sp = OUT / "zapis_projekt.step"
    d2.value.save_as(str(sp))
    lista = czytaj_step(sp)
    nazwy_step = sorted(x["nazwa"] for x in lista)
    check("otwarty projekt → „Zapisz STEP”: części z obu plików + kopia (ukryta część pominięta)",
          "test_szescian" in nazwy_step and sum("(kopia)" in n for n in nazwy_step) == 1 and len(lista) == 5, str(nazwy_step))

    # Google Drive: zapis do Mój dysk/CAD VR Viewer/vr, drugi zapis nadpisuje ten sam plik, otwarcie z Drive
    przed_up = len(gm.uploads)
    E("V.CONFIG.DRIVE_PROSTY_MAX_B = 2000;")
    page.click("#btnProjDrive")
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Zapisano projekt') || document.getElementById('status').textContent.startsWith('Błąd')", timeout=60000)
    up1 = gm.uploads[przed_up:]
    E("V.parts[0].mesh.position.z += 0.01; V.parts[0].mesh.updateMatrix(); document.getElementById('status').textContent = '';")
    page.click("#btnProjDrive")
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Zapisano projekt') || document.getElementById('status').textContent.startsWith('Błąd')", timeout=60000)
    up2 = gm.uploads[przed_up + len(up1):]
    pliki_cadvr = [f for f in gm.files.values() if f["name"] == "projekt_test.cadvr"]
    check("Drive: projekt w „CAD VR Viewer/vr/”, drugi zapis nadpisuje ten sam plik (bez kopii)",
          len(up1) == 1 and up1[0]["path"] == "CAD VR Viewer/vr/projekt_test.cadvr" and len(up2) == 1 and up2[0].get("aktualizacja")
          and len(pliki_cadvr) == 1 and up2[0]["dane"][:2] == b"PK", str([u["path"] for u in up1 + up2]))
    fid = pliki_cadvr[0]["id"]
    vr_folder = pliki_cadvr[0]["parents"][0]
    r = E(f"""V.browser.stack = [{{ id: 'root', name: 'Mój dysk' }}, {{ id: '{gm.files[vr_folder]['parents'][0]}', name: 'CAD VR Viewer' }}, {{ id: '{vr_folder}', name: 'vr' }}];
              await V.browserList();
              const i = V.browser.items.findIndex((x) => x.name === 'projekt_test.cadvr');
              V.hideObjects([V.parts[1].mesh]);
              document.getElementById('status').textContent = '';
              const it = V.browser.items[i];
              return {{ i, open: it && it.open }};""")
    E("""const it = V.browser.items.find((x) => x.name === 'projekt_test.cadvr');
         const i = V.browser.items.indexOf(it);
         V.paletteAction('drvi:' + i);""")
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Projekt') || document.getElementById('status').textContent.startsWith('Błąd')", timeout=90000)
    r2 = E("""return { widac: V.parts[1].mesh.visible, z: Math.round(V.parts[0].mesh.position.z * 1e5), proj: V.settings.project && V.settings.project.name,
                       drive: V.projektPlik && V.projektPlik.driveId };""")
    check("Drive: plik .cadvr widoczny w przeglądarce plików i otwiera się z Drive (stan z drugiego zapisu, folder projektu = nad „vr”)",
          r["open"] and r2["widac"] and r2["drive"] == fid and r2["proj"] == "CAD VR Viewer", str(r) + str(r2))

    # autozapis: zmiana → kopia w pamięci przeglądarki → nowe uruchomienie pyta „Przywrócić?”
    r = E("""V.hideObjects([V.parts[2].mesh]); const ok = await V.autozapis(); const drugi = await V.autozapis();
             return { ok, drugi, ile: V.autozapisStan.ile };""")
    check("autozapis: po zmianie zapisuje kopię, bez zmian nie powtarza", r["ok"] and not r["drugi"], str(r))
    page.close()
    page = ctx.new_page()
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html")
    page.wait_for_function("getComputedStyle(document.getElementById('autoBox')).display === 'block'", timeout=20000)
    tekst = page.evaluate("document.getElementById('autoText').textContent")
    page.click("#autoPrzywroc")
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Projekt') || document.getElementById('status').textContent.startsWith('Błąd')", timeout=90000)
    r = E("""return { ukryta: !V.parts[2].mesh.visible, n: V.parts.length, box: getComputedStyle(document.getElementById('autoBox')).display, niezapisane: V.zmianyZapisane !== V.licznikZmian };""")
    check("nowe uruchomienie: „Znaleziono niezapisaną pracę… Przywrócić?” → praca wraca (z ostatnią zmianą)",
          "projekt_test" in tekst and r["ukryta"] and r["n"] == len(przed["czesci"]) and r["box"] == "none" and r["niezapisane"], tekst + " " + str(r))
    # gogle: Menu → Zapisz projekt (Drive)
    page.wait_for_function("!document.getElementById('btnVR').disabled", timeout=10000)
    page.click("#btnVR")
    page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
    page.evaluate(HELPERS)
    page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
    E2 = lambda js_: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T, THREE = V.THREE; {js_} }})()")
    E2("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
          const p = T.ctrl('right').getWorldPosition(new THREE.Vector3()); T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3);
          T.pose('left', [-0.25, 1.1, -0.25]); T.pose('right', [0.3, 1.1, -0.3]); await T.frames(5);""")
    przed_up = len(gm.uploads)
    r = E2("""await T.palClick('page:menu'); const h = await T.palClick('proj:zapisz');
              for (let k = 0; k < 200 && !document.getElementById('status').textContent.startsWith('Zapisano projekt'); k++) await T.frames(2);
              return { h, st: document.getElementById('status').textContent, zap: V.zmianyZapisane === V.licznikZmian };""")
    png = E2("await T.frames(3); return V.pal.canvas.toDataURL('image/png');")
    (OUT / "panel_projekt.png").write_bytes(base64.b64decode(png.split(",")[1]))
    up = gm.uploads[przed_up:]
    check("gogle: Menu → „Zapisz projekt (Drive)” → plik w CAD VR Viewer/vr (nadpisany)", r["h"] == "proj:zapisz" and len(up) == 1 and up[0]["path"].endswith("vr/projekt_test.cadvr") and r["zap"],
          str(r["st"])[:120])
    page.close()
    ctx.close()
    check("projekt: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

def test_projekt_szkicownik(browser):
    print("\n=== CZĘŚĆ 12: PROJEKT + SZKICOWNIK (bryły zapisane w projekcie, dalsza edycja po otwarciu) ===")
    errors = []
    page = browser.new_page(viewport={"width": 1280, "height": 800}, accept_downloads=True)
    watch(page, errors)
    page.goto(f"http://localhost:{PORT}/test/index_local.html?model=test_zlozenie.step")
    wait_loaded(page)
    page.select_option("#upAxis", "Z")
    E = lambda js_: page.evaluate(f"(async () => {{ const V = window.__viewer, THREE = V.THREE; {js_} }})()")
    E("await V.przelaczSzkicownik(true);")
    page.wait_for_function("window.__viewer.szkicownik && window.__viewer.szkicownik.stanSilnika === 'gotowy'", timeout=120000)
    r = E("""const S = V.szkicownik;
             await S.przejmijOryginal();
             const b = await S.projekt.dodaj({ typ: 'prostopadloscian', dx: 120, dy: 60, dz: 30 }, { poz: [300, 0, 0] });
             const w = await S.projekt.dodaj({ typ: 'walec', r: 20, h: 80 }, { poz: [300, 150, 0] });
             const wynik = await S.projekt.boolean(b.id, w.id, 'roznica');
             await V.przelaczSzkicownik(false);
             return { bryly: S.projekt.bryly.length, czesci: V.parts.length, szk: V.parts.filter((p) => p.zr && p.zr.typ === 'szkic').length,
                      vol: Math.round(wynik.objetosc) };""")
    przed = page.evaluate(STAN_JS)
    with page.expect_download(timeout=60000) as d:
        page.click("#btnProjZapisz")
    plik = OUT / "projekt_szk_test.cadvr"
    d.value.save_as(str(plik))
    import zipfile
    zz = zipfile.ZipFile(plik)
    sz = json.loads(zz.read("projekt.json"))["szkicownik"]
    br = json.loads(zz.read("szkicownik/bryly.json"))
    check("projekt ze Szkicownikiem: bryły (oryginał + wynik operacji) i powiązania z częściami w pliku",
          len(br) == r["bryly"] and len(sz["powiazania"]) == r["bryly"] and any(b["def"]["typ"] == "boolean" for b in br) and any(b.get("brep") for b in br),
          f"{len(br)} brył, {len(sz['powiazania'])} powiązań, {r}")
    page.reload()
    page.wait_for_function("window.__viewer && document.getElementById('status')", timeout=20000)
    page.set_input_files("#projFile", str(plik))
    page.wait_for_function("document.getElementById('status').textContent.startsWith('Projekt') || document.getElementById('status').textContent.startsWith('Błąd')", timeout=90000)
    po = page.evaluate(STAN_JS)
    rozne = [k for k in przed if przed[k] != po[k]]
    check("otwarcie: części ze Szkicownika widać od razu (bez ładowania geometrii OpenCascade)",
          not rozne and E("return !V.szkicownik && !!V.szkZapis;"), str(rozne) + str([(przed[k], po[k]) for k in rozne])[:500])
    E("const p = V.parts.find((q) => q.zr && q.zr.typ === 'szkic'); p.mesh.position.x += 0.05; p.mesh.updateMatrix();")
    E("await V.przelaczSzkicownik(true);")
    page.wait_for_function("window.__viewer.szkicownik && window.__viewer.szkicownik.aktywny && window.__viewer.szkicownik.stanSilnika === 'gotowy' && !window.__viewer.szkZapis", timeout=120000)
    r2 = E("""const S = V.szkicownik;
              const b = S.projekt.bryly.find((x) => x.def.typ === 'boolean');
              const ile = S.projekt.bryly.length, wezly = S.wezly.size, pow = S.powiazania.size;
              const k = await S.projekt.kopiuj([b.id], [0, 0, 100]);
              await V.przelaczSzkicownik(false);
              return { ile, wezly, pow, poz: b.poz.map(Math.round), czesci: V.parts.length, szk: V.parts.filter((p) => p.zr && p.zr.typ === 'szkic').length };""")
    check("wejście w Szkicownik po otwarciu: bryły odtworzone (z powiązaniami), przesunięcie z podglądu przeniesione",
          r2["ile"] == r["bryly"] and r2["wezly"] == r["bryly"] and r2["pow"] == r["bryly"], str(r2))
    check("dalsza edycja: kopia bryły po wyjściu = jedna nowa część (bez dublowania starych)",
          r2["czesci"] == r["czesci"] + 1 and r2["szk"] == r["szk"] + 1, f"{r['czesci']} → {r2['czesci']}")
    page.close()
    check("projekt + Szkicownik: brak błędów w konsoli", not errors, "; ".join(errors[:5]))

# ---------------------------------------------------------------------------
# CZĘŚĆ 13: agent na PC — prawdziwy mostek Voice Bridge (kopia z łatką z most/) + atrapy Claude'a i Gemini.
# Mostka nie ma w repozytorium (to osobny program Roberta): ścieżka w zmiennej VOICE_BRIDGE_DIR, bez niej część jest pomijana.
import http.server, shutil, socket, tempfile, threading, urllib.request, zlib

def wolny_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

class GeminiMock:
    """Udaje Gemini: mowa → tekst (self.stt), tekst → mowa (cisza PCM), przeróbka odpowiedzi na wypowiedź."""
    def __init__(self):
        self.stt = "dodaj komentarz do tej części"
        self.ile_stt = 0; self.ile_tts = 0; self.ost_wav = b""
        mock = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
                parts = body.get("contents", [{}])[0].get("parts", [])
                if "AUDIO" in (body.get("generationConfig") or {}).get("responseModalities", []):
                    mock.ile_tts += 1
                    out = {"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": base64.b64encode(bytes(4800)).decode()}}
                elif any("inlineData" in p for p in parts):
                    mock.ile_stt += 1
                    mock.ost_wav = base64.b64decode(next(p for p in parts if "inlineData" in p)["inlineData"]["data"])
                    out = {"text": mock.stt}
                else:
                    tekst = " ".join(p.get("text", "") for p in parts)
                    out = {"text": tekst.split("--- ODPOWIEDŹ AGENTA ---")[-1].strip()[:200] or "działa"}
                dane = json.dumps({"candidates": [{"content": {"parts": [out]}}]}).encode()
                self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(dane))); self.end_headers()
                self.wfile.write(dane)
        self.port = wolny_port()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def stop(self): self.srv.shutdown()

def png_test(path, w=64, h=48):
    """Mały obraz PNG (szkic od agenta) bez dodatkowych bibliotek."""
    raw = b"".join(b"\x00" + bytes([200, 60 + y * 3, 40]) * w for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

def przygotuj_mostek(zrodlo, cel):
    """Kopia mostka + łatka z most/ + lib/cad.js (oryginał Roberta zostaje nietknięty)."""
    shutil.copytree(zrodlo, cel, ignore=shutil.ignore_patterns("data", "certs", "config.json", "node_modules", ".git", "*.log"))
    subprocess.run(["git", "apply", "--whitespace=nowarn", str(ROOT / "most" / "voice-bridge-cad.patch")], cwd=cel, check=True)
    shutil.copy(ROOT / "most" / "voice-bridge" / "lib" / "cad.js", cel / "lib" / "cad.js")
    atrapa = ROOT / "test" / "atrapa_claude.mjs"
    if os.name == "nt":
        w = cel / "atrapa_claude.cmd"; w.write_text(f'@node "{atrapa}" %*\r\n', encoding="utf-8")
    else:
        w = cel / "atrapa_claude.sh"; w.write_text(f'#!/bin/sh\nexec node "{atrapa}" "$@"\n', encoding="utf-8"); w.chmod(0o755)
    return w

def trasy_cdn(ctx):
    """Biblioteki z CDN → node_modules (test bez internetu); reszta normalnie."""
    mapy = [("/npm/three@0.187.0/", "three"), ("/npm/occt-import-js@0.0.23/", "occt-import-js"), ("/npm/three-mesh-bvh@0.9.16/", "three-mesh-bvh")]
    typy = {".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".json": "application/json"}
    def obsluz(route):
        u = urllib.parse.urlparse(route.request.url).path
        for pref, folder in mapy:
            if u.startswith(pref):
                f = ROOT / "node_modules" / folder / u[len(pref):]
                if f.is_file():
                    return route.fulfill(status=200, body=f.read_bytes(), headers={"content-type": typy.get(f.suffix, "application/octet-stream"), **CORS})
        return route.continue_()
    ctx.route("https://cdn.jsdelivr.net/**", obsluz)

def test_agent(browser):
    print("\n=== CZĘŚĆ 13: AGENT NA PC (Voice Bridge + atrapy Claude i Gemini) ===")
    vb = os.environ.get("VOICE_BRIDGE_DIR", "")
    if not vb or not (pathlib.Path(vb) / "server.js").is_file():
        print("  POMINIĘTE — ustaw VOICE_BRIDGE_DIR = folder voice-bridge (z server.js), żeby sprawdzić agenta")
        return
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="cadvr_agent_"))
    gem = GeminiMock()
    most = None
    try:
        cel = tmp / "voice-bridge"
        wrapper = przygotuj_mostek(pathlib.Path(vb), cel)
        (tmp / "projekt").mkdir()
        stl = tmp / "projekt" / "wspornik_od_agenta.stl"; zapisz_stl_szescian(stl, a=40.0, off=(0.0, 0.0, 300.0))
        szkic = tmp / "projekt" / "szkic.png"; png_test(szkic)
        log_atrapy = tmp / "atrapa.log"
        HTTP, HTTPS, TOKEN = wolny_port(), wolny_port(), "testtoken1"
        (cel / "config.json").write_text(json.dumps({
            "port": HTTP, "token": TOKEN, "geminiApiKey": "atrapa", "projectDir": str(tmp / "projekt"), "sessionsRoot": str(tmp),
            "contextMode": "new", "claudeCommand": str(wrapper), "cadViewerDir": str(ROOT), "phone": {"enabled": True, "httpsPort": HTTPS},
        }), encoding="utf-8")
        env = {**os.environ, "GEMINI_API_BASE": f"http://127.0.0.1:{gem.port}/v1beta/models", "ATRAPA_PORT": str(HTTP), "ATRAPA_TOKEN": TOKEN,
               "ATRAPA_LOG": str(log_atrapy), "ATRAPA_STL": str(stl), "ATRAPA_JPG": str(szkic), "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        log_mostka = tmp / "mostek.log"
        most = subprocess.Popen(["node", "server.js"], cwd=cel, env=env, stdout=open(log_mostka, "w", encoding="utf-8"), stderr=subprocess.STDOUT)
        kod = None
        for _ in range(150):
            m = re.search(r"KOD PAROWANIA:\s+(\d{6})", log_mostka.read_text(encoding="utf-8", errors="replace"))
            if m: kod = m.group(1); break
            time.sleep(0.2)
        tekst_logu = log_mostka.read_text(encoding="utf-8", errors="replace")
        check("mostek wystartował z HTTPS dla gogli i widzi viewer (/cad/)", kod and "[CAD VR Viewer] w goglach" in tekst_logu, tekst_logu[-600:].replace("\n", " | "))
        if not kod: return

        def api(sciezka, body=None):
            req = urllib.request.Request(f"http://127.0.0.1:{HTTP}{sciezka}", data=None if body is None else json.dumps(body).encode(),
                                         headers={"x-token": TOKEN, "content-type": "application/json"})
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=10) as r: return json.loads(r.read())
        def atrapa():
            return [json.loads(l) for l in log_atrapy.read_text(encoding="utf-8").splitlines()] if log_atrapy.exists() else []

        # /cad/ nie oddaje niczego poza plikami programu
        ssl_ctx = __import__("ssl")._create_unverified_context()
        def kod_http(sciezka):
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ssl_ctx)).open(f"https://127.0.0.1:{HTTPS}{sciezka}", timeout=10) as r: return r.status
            except urllib.error.HTTPError as e: return e.code
        kody = {s: kod_http(s) for s in ("/cad/", "/cad/agent.js", "/cad/test/test_zlozenie.step", "/cad/.git/config", "/cad/../server.js", "/cad/CLAUDE.md")}
        check("mostek /cad/: viewer i moduły tak; pliki CAD, .git, dokumenty i wyjście z folderu — nie",
              kody["/cad/"] == 200 and kody["/cad/agent.js"] == 200 and all(kody[k] in (403, 404) for k in list(kody)[2:]), str(kody))

        errors = []
        origin = f"https://127.0.0.1:{HTTPS}"
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
        ctx.add_init_script(script=IWER_INIT)
        ctx.grant_permissions(["microphone"], origin=origin)
        trasy_cdn(ctx)
        page = ctx.new_page()
        watch(page, errors)
        page.goto(origin + "/cad/")
        page.wait_for_function("window.__viewer && window.__viewer.agent.stan === 'token'", timeout=30000)
        check("viewer z mostka: sam pyta o parowanie (okienko Agent otwarte)", page.is_visible("#agKod"))
        page.fill("#agKod", kod)
        page.click("#agParuj")
        page.wait_for_function("window.__viewer.agent.stan === 'ok'", timeout=20000)
        check("parowanie kodem z okna mostka → połączono", True)
        E = lambda js: page.evaluate(f"(async () => {{ const V = window.__viewer, T = window.T; {js} }})()")

        page.set_input_files("#fileInput", str(STEP))
        wait_loaded(page)
        page.select_option("#upAxis", "Z")
        for _ in range(50):
            sc = api("/api/scene")
            if sc.get("cad") and sc["cad"]["parts"] > 0: break
            time.sleep(0.2)
        n_cz = E("return V.parts.length;")
        check("viewer zgłasza mostkowi model i części (obiekt „cad”)", sc.get("cad") and sc["cad"]["parts"] == n_cz and sc["cad"]["name"] == "test_zlozenie", str(sc.get("cad")))

        czekaj = lambda: page.wait_for_function("!window.__viewer.agent.busy && !window.__viewer.agent.wysyla", timeout=30000)
        def zapytaj(t):
            page.fill("#agTekst", t); page.click("#agWyslij")
            page.wait_for_function(f"window.__viewer.agent.ostPytanie === {json.dumps(t)}", timeout=20000)
            time.sleep(0.3); czekaj()

        # PC: zaznaczona część + pytanie tekstem → komentarz agenta na tej części
        E("V.selectObject(V.parts.find(p => p.name === 'Slup').mesh);")
        zapytaj("dodaj komentarz do tej części")
        page.wait_for_function("window.__viewer.notes.filter(n => n.zAgenta).length === 1", timeout=20000)
        r = E("""const n = V.notes.find(n => n.zAgenta); V.cadRoot.updateMatrixWorld(true);
                 const c = V.annoRoot.worldToLocal(new V.THREE.Box3().setFromObject(V.parts.find(p => p.name === 'Slup').mesh).getCenter(new V.THREE.Vector3()));
                 return { cz: n.part && n.part.name, t: n.text, d: n.anchor.distanceTo(c), kol: n.shaft.material.color.getHexString() };""")
        a = atrapa()[-1]
        check("Claude dostaje kontekst z viewera: model, lista części, wskazana część", "Otwarty model CAD „test_zlozenie”" in a["tekst"] and "wskazywał część „Slup”" in a["tekst"]
              and "Plyta_bazowa" in a["tekst"], a["tekst"][:300])
        check("komentarz agenta na wskazanej części (punkt = środek słupa, niebieska strzałka)",
              r["cz"] == "Slup" and r["t"] == "Sprawdzić luz" and r["d"] < 1e-6 and r["kol"] == CONFIG_AGENT_KOLOR, str(r))

        zapytaj("dodaj komentarz na wspornik")
        page.wait_for_function("window.__viewer.notes.filter(n => n.zAgenta).length === 2", timeout=20000)
        r = E("const n = V.notes.filter(n => n.zAgenta)[1]; return { cz: n.part && n.part.name, t: n.text };")
        check("agent nazwał inną część → komentarz na niej (Wspornik_L)", r == {"cz": "Wspornik_L", "t": "Wspornik: sprawdzić spoinę"}, str(r))

        zapytaj("pokaż model wspornika")
        page.wait_for_function(f"window.__viewer.parts.length === {n_cz + 1}", timeout=30000)
        r = E("return { p: V.pliki.map(f => f.nazwa), ost: V.parts.at(-1).name };")
        check("model od agenta (STL) dołożony do złożenia", r["p"][-1] == "wspornik_od_agenta.stl" and len(r["p"]) == 2, str(r))
        zapytaj("pokaż zdjęcie szkicu")
        page.wait_for_function("window.__viewer.zdjecia.length === 1", timeout=20000)
        check("obraz od agenta = zdjęcie w przestrzeni", True)

        r = E("const s = await V.stanProjektu(); return s.json.komentarze.lista.filter(x => x.agent).length;")
        check("projekt .cadvr pamięta komentarze agenta", r == 2, str(r))
        page.click("#agUsunKom")
        page.wait_for_function("window.__viewer.notes.filter(n => n.zAgenta).length === 0", timeout=10000)
        for _ in range(25):
            if not [c for c in api("/api/scene")["comments"] if c["objectId"] == "cad"]: break
            time.sleep(0.2)
        check("„Usuń komentarze agenta” czyści viewer i mostek", not [c for c in api("/api/scene")["comments"] if c["objectId"] == "cad"])

        # GOGLE: lewa gałka trzymana = mówisz, prawa ręka wskazuje część
        page.click("#btnVR")
        page.wait_for_function("window.__viewer.renderer.xr.isPresenting", timeout=20000)
        page.evaluate(HELPERS)
        page.wait_for_function("window.__viewer.controllers.filter(c => c.userData.inputSource).length === 2", timeout=10000)
        E("""T.pose('right', [0.3, 1.2, -0.3]); await T.frames(5);
             const p = T.ctrl('right').getWorldPosition(new V.THREE.Vector3()); T.off.set(p.x - 0.3, p.y - 1.2, p.z + 0.3);
             T.pose('left', [-0.25, 1.1, -0.25]); await T.frames(5);""")
        page.wait_for_function("window.__viewer.agent.mowiacy", timeout=10000)
        check("w goglach odpowiedzi czyta przeglądarka gogli (mostek przekazał głos)", True)
        png = E("await T.palClick('page:agent'); await T.frames(3); return V.pal.canvas.toDataURL('image/png');")
        (OUT / "panel_agent.png").write_bytes(base64.b64decode(png.split(",")[1]))
        check("panel gogli: zakładka Agent", E("return V.pal.page;") == "agent")

        gem.stt = "dodaj komentarz w tym miejscu"
        gr0 = E("return V.grupyCzesci.length;")
        r = E("""V.paletteAction('tool:wskaz'); await T.frames(2);
                 const p = T.centerOf('Slup'), e = [p.x + 0.05, p.y + 0.35, p.z + 0.1];
                 T.pose('right', e, p.toArray()); await T.frames(4);
                 const hit = V.pick(new V.THREE.Vector3(...e), p.clone().sub(new V.THREE.Vector3(...e)));
                 V.annoRoot.updateMatrixWorld();
                 const cel = hit ? V.annoRoot.worldToLocal(hit.point.clone()).toArray() : null;
                 T.btn('left', 'thumbstick', 1); await T.frames(3);
                 const nagrywa = V.agent.nagrywa;
                 await new Promise(r => setTimeout(r, 1200));
                 T.btn('left', 'thumbstick', 0); await T.frames(3);
                 return { cel, nagrywa, obiekt: hit && hit.object.name };""")
        check("lewa gałka trzymana = nagrywanie", r["nagrywa"], str(r))
        page.wait_for_function("window.__viewer.notes.filter(n => n.zAgenta).length === 1", timeout=30000)
        r2 = E("const n = V.notes.find(n => n.zAgenta); return { a: n.anchor.toArray(), cz: n.part && n.part.name };")
        d = sum((x - y) ** 2 for x, y in zip(r2["a"], r["cel"])) ** 0.5 if r["cel"] else 1
        check("głos z gogli → komentarz w punkcie wskazanym prawą ręką (< 2 mm)", r2["cz"] == r["obiekt"] == "Slup" and d < 0.002, f"{r2} d={d*1000:.2f} mm")
        wav = gem.ost_wav
        check("nagranie = WAV 16 kHz do rozpoznania mowy (Gemini)", wav[:4] == b"RIFF" and struct.unpack("<I", wav[24:28])[0] == 16000, f"{len(wav)} B")
        check("gałka przy mówieniu nie grupuje części", E("return V.grupyCzesci.length;") == gr0)
        check("pytanie z gogli ma wskazaną część w kontekście", "wskazywał część „Slup”" in atrapa()[-1]["tekst"])

        E("await T.click('right', 'a-button');")
        page.wait_for_function("window.__viewer.agent.zalaczniki.length === 1", timeout=20000)
        check("zrzut (A) czeka w rozmowie jako zdjęcie dla agenta", True)
        czekaj()                                  # poprzednia odpowiedź skończona (mostek przyjmuje jedno polecenie naraz)
        hv = E("return await T.palClick('ag:zdjecia');")
        try: page.wait_for_function("window.__viewer.agent.ostOdp.includes('Widzę')", timeout=30000)
        except Exception:
            print("  [stan agenta]", hv, E("const a = V.agent; return { blad: a.blad, log: a.log, zal: a.zalaczniki, busy: a.busy, ost: a.ostOdp, page: V.pal.page };"))
            raise
        a = atrapa()[-1]
        check("agent dostaje zrzut z gogli jako obraz", a["zdjec"] == 1 and "--input-format" in a["args"], str({k: a[k] for k in ("zdjec", "args")}))
        for _ in range(50):
            if gem.ile_tts: break
            time.sleep(0.2)
        check("odpowiedź czytana na głos (TTS przez mostek)", gem.ile_tts > 0, f"tts={gem.ile_tts}")
        E("await T.frames(3);")
        page.screenshot(path=str(OUT / "screenshot_agent.png"))
        E("await V.renderer.xr.getSession().end(); await new Promise(r => setTimeout(r, 300));")
        page.close(); ctx.close()
        bledy = [e for e in errors if "401" not in e and "ScriptProcessorNode" not in e]
        check("agent: brak błędów w konsoli", not bledy, "; ".join(bledy[:5]))
    finally:
        if most:
            most.terminate()
            try: most.wait(5)
            except Exception: most.kill()
        gem.stop()
        shutil.rmtree(tmp, ignore_errors=True)

CONFIG_AGENT_KOLOR = "4fc3ff"

# ---------------------------------------------------------------------------
server = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=ROOT,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=CHROME_ARGS)
        wszystkie = (test_pc, test_xr, test_xr_menu, test_manekin, test_szkic2d, test_montaz, test_pakiet, test_projekt, test_projekt_szkicownik, test_szkicownik_browser, test_szkicownik_pc, test_szkicownik_vr, test_agent)
        tylko = os.environ.get("TYLKO", "")      # np. TYLKO=test_xr — tylko wybrane części testu
        for t in [t for t in wszystkie if not tylko or t.__name__ in tylko.split(",")]:
            try:
                t(browser)
            except Exception as e:
                check(f"{t.__name__} przerwany", False, str(e).splitlines()[0][:300])
                import traceback; traceback.print_exc()
        browser.close()
finally:
    server.terminate()

bad = [c for c in checks if not c[1]]
print(f"\nWYNIK: {len(checks) - len(bad)}/{len(checks)} OK" + ("" if not bad else "  — BŁĘDY: " + ", ".join(c[0] for c in bad)))
sys.exit(1 if bad else 0)
