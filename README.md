# CAD VR Viewer

Przeglądarka modeli CAD (STEP / IGES / STL, np. eksport z SolidWorksa) w przeglądarce PC i w goglach Meta Quest (VR oraz AR/passthrough). Działa w całości w przeglądarce, bez instalacji. Pliki modeli nie są wysyłane na żaden serwer programu: plik jest odczytywany lokalnie na urządzeniu (opcjonalnie pobierany z Twojego Google Drive).

**Uruchom:** https://tevenenrk.github.io/VR-CAD-viewer/

**Model testowy od razu po otwarciu:** https://tevenenrk.github.io/VR-CAD-viewer/?model=test/test_zlozenie.step
(po wczytaniu przestaw w panelu „Góra: Z”).

## Agent na PC (v0.6) — pytasz głosem w goglach, odpowiada Claude z wiedzą o projekcie

Viewer łączy się z programem **Voice Bridge** na PC (Gemini = mowa, Claude Code = pliki i kontekst projektu na Twoim komputerze).
Viewer otwierasz w goglach **z mostka**: `https://IP-PC:8787/cad/` (mostek serwuje Twoją kopię repozytorium — pliki klientów nie wychodzą z PC).

- **Lewa gałka wciśnięta i trzymana** = mówisz do agenta; **prawa ręka wskazuje część** (agent wie, którą i w którym punkcie).
- Agent **odpowiada głosem** i napisem przed oczami, **dodaje komentarze** (niebieskie) do wskazanej albo nazwanej części.
- **A = zrzut** idzie też do agenta — zobaczy go z następnym pytaniem.
- Pliki, które agent pokaże albo zrobi (STEP / STL / GLB / OBJ, obrazy), pojawiają się w viewerze.
- Zakładka **Agent** w panelu gogli, na PC okienko „Agent na PC” (pytania tekstem, „Trzymaj i mów”).

Jednorazowa konfiguracja (łatka do Voice Bridge) i ograniczenia: **`most/INSTRUKCJA.md`**. Powrót do v0.5: `git checkout main`.

## Projekt (.cadvr) — zapis całej pracy i dalsza praca później

**Projekt** to jeden plik `.cadvr`, w którym jest wszystko, co zrobisz w programie: oryginalne pliki STEP / STL,
przesunięcia, kopie, kolory, ukrycia, półprzezroczystość, grupy, części „bez przekroju” i „do manipulacji”, przekrój,
rozstrzelenie, rysunki, miary, komentarze, kartki Szkicu 2D, zdjęcia w przestrzeni, manekiny (z zapamiętanymi pozycjami),
elementy Montażu, belki i **bryły Szkicownika** (dalej edytowalne — przy wejściu w Szkicownik wracają jako bryły).
Otwierasz go jak zwykły model i pracujesz dalej. Plik STEP do CAD robisz osobno („Zapisz STEP”), kiedy chcesz.

- **PC:** pole „Nazwa projektu” + **Zapisz projekt** (pobiera `nazwa.cadvr`), **Projekt na Drive**, **Otwórz projekt**
  (albo zwykłe „Otwórz”, albo przeciągnięcie pliku na okno).
- **Gogle:** X → Menu → **Zapisz projekt (Drive)** (bez połączenia z Drive: zapis do pamięci gogli, „Ostatnie”),
  **Pobierz .cadvr**. Otwieranie: Menu → Google Drive albo Ostatnie.
- **Google Drive:** `<folder projektu>/vr/<nazwa>.cadvr` (bez wybranego projektu: `Mój dysk/CAD VR Viewer/vr/`).
  Ponowny zapis **nadpisuje ten sam plik** — poprzednie wersje są w historii pliku na Drive (prawy klik → Zarządzaj wersjami).
  Projekt otwarty z `<projekt>/vr/` ustawia folder projektu na `<projekt>` (zrzuty, STEP, pakiety AI trafiają tam).
- **Autozapis:** co 3 minuty (i przy wyjściu z gogli / zamykaniu karty), tylko gdy coś się zmieniło, program trzyma kopię pracy
  w pamięci przeglądarki. Po zamknięciu bez zapisu przy następnym uruchomieniu pyta „Znaleziono niezapisaną pracę… Przywrócić?”
  (PC: ramka pod przyciskami; gogle: Menu → „Przywróć pracę z …”). Na Drive nic nie idzie samo.
- W Szkicowniku zapis projektu nie działa — najpierw „Wróć do podglądu”.
- Plik `.cadvr` to zwykły ZIP (`projekt.json` + `pliki/` + `geometrie/` + `obrazy/` + `szkicownik/`). Ma w środku pliki klienta —
  nie wrzucaj go do publicznego repozytorium (`.gitignore` go blokuje).

## Pliki: kilka plików w jednym złożeniu, zapis STEP

- **Otwórz STEP / STL** — zamyka poprzedni model. Zaznaczenie kilku plików naraz = jedno złożenie.
- **Dodaj plik** — dokłada kolejny STEP albo STL do tego, co już jest wczytane (te same współrzędne CAD).
  W goglach: X → Menu → „Otwórz: dodaj”, potem plik z Google Drive albo z „Ostatnich plików”.
  Przeciągnięcie plików na okno: kilka plików = złożenie, z klawiszem Shift = dołóż do wczytanego.
- **STL** — siatka trójkątów bez jednostek: program przyjmuje 1 jednostka = 1 mm (`CONFIG.STL_M_NA_JEDNOSTKE`).
- **Zapisz STEP** (PC i Menu w goglach) — całe zmienione złożenie jako **prawdziwe bryły**: części ze wszystkich plików
  w aktualnym położeniu i skali, kopie, bryły ze Szkicownika (gałąź „Szkicownik”), kolory i podzłożenia.
  **Ukryte części nie są zapisywane** — tak „usuwasz” części z pliku. STL trafia do STEP jako bryła z trójkątów.
  „Zapisz STEP na Drive” zapisuje do `<folder projektu>/cad/` (nowy plik `…_zmiany_<data>.step`, nic nie jest nadpisywane).
  Pierwszy zapis ładuje OpenCascade (23 MB) i czyta bryły z plików — przy dużych złożeniach to może potrwać.

## Sterowanie w goglach (Meta Quest)

| Przycisk | Działanie |
|---|---|
| Spust | wybrane narzędzie: **Wskaż** (nazwa i wybór części), **Rysuj** (linia w powietrzu, grubość zależy od siły nacisku; kulka pędzla 8 cm przed kontrolerem), **Belka** (prosta bryła od A do B), **Gumka**, **Miarka** (od punktu do punktu na powierzchni), **Kolor** (maluje część), **Komentarz** (płytka ze strzałką), **Przekrój** (płaszczyzna cięcia w ręce) |
| Grip przy części | chwyć **część** albo **wszystko w sferze** (tryb w panelu); tak samo chwytasz **rysunki** z narzędzia Rysuj |
| Trzymasz część / rysunek + prawy spust | **kopia** zostaje w tym miejscu (cała grupa, jeśli trzymasz grupę), a Ty dalej trzymasz oryginał |
| Trzymasz kilka elementów + **wciśnięcie gałki** | trzymane części i rysunki stają się **grupą** (napis przy chwycie przypomina); ponowne wciśnięcie przy trzymanej grupie = rozgrupuj |
| Trzymasz część + A | **ukryj** trzymaną część (B – cofnij) |
| Wskaż + spust na części | **okienko przy części**: Ukryj, Półprzezroczysta, **Bez przekroju**, Tylko ta, kolory, Kolor oryginalny, Zaznaczaj wiele / Grupuj / Rozgrupuj, Więcej. Spust obok modelu albo ✕ zamyka |
| Grip w pustym miejscu | chwyć cały model |
| Oba gripy | obracaj i powiększaj trzymany element albo cały model |
| A | zrzut ekranu (błysk, dźwięk migawki i wibracja — błysku nie ma na zdjęciu) |
| B | cofnij |
| X | pokaż / ukryj panel (na lewym kontrolerze, klikasz promieniem prawego + spust) |
| Y | reset pozycji modelu |
| Lewa gałka wciśnięta i trzymana | mów do agenta na PC (v0.6, viewer otwarty z mostka); puszczasz = pytanie idzie do agenta |
| Prawa gałka ↑↓ | grubość pędzla / gumki, przy Przekroju przesuw płaszczyzny; w trybie chwytania **Sfera** – wielkość sfery; w innych przypadkach skala modelu |
| Lewa gałka ↑↓ | wielkość sfery chwytu (tryb Sfera) |

Panel w goglach wisi kilka centymetrów nad lewym kontrolerem (kontroler go nie zasłania); wygląda jak przyrząd: ciemna płyta ze świecącą krawędzią,
przyciski z ikonami pogrupowane w ramki, podświetlenie przy najechaniu. **Świecąca kropka pokazuje, gdzie celujesz**, a promień zmienia kolor nad panelem. Siedem zakładek (Montaż i Pakiet AI — opis niżej):
- **Narzędzia** – narzędzie (spust; jest tu też przycisk **Szkicownik**, który przełącza w tryb Szkicownika brył), chwytanie (grip) + „Grupuj zaznaczone / Rozgrupuj / Odznacz” + **Skok** (obrót i przesuw skokami), kolor, rozmiar, przekrój (Włącz / X / Y / Z / Odwróć / Tnij wszystko), zrzut, skala, resety.
- **Widok** – **tło dookoła** (kafelki z podglądem: Bez tła, Szczyt góry, Kosmos, Niebo, Zachód słońca, Studio, Łąka o świcie, Planeta, „Z internetu ▸”, „Własne zdjęcie (Drive)”, „Obróć tło 45°”), **rozstrzelenie modelu** (− / + / Złóż), usuwanie rysunków / miar / komentarzy.
- **Drzewo** – drzewo złożenia: kwadrat = pokaż/ukryj, kółko = półprzezroczysta, nazwa = wybierz część (świeci na pomarańczowo), „Pokaż wszystko”, „Tylko wybrana”, „Ukryj wybraną”.
- **Manekin** – postać człowieka: dodaj (wzrost 5 / 50 / 95 centyl), pozycje nóg i rąk, zapamiętane pozycje, **„Wciel się”** (opis niżej).
- **Menu** – plik z Google Drive albo z „Ostatnich plików”, **„Zdjęcie / szkic”** z Google Drive (płytka w przestrzeni), „Wczytaj ponownie”, oś góry Y/Z, „Na stół / Skala 1:1”, dokładność siatki, przełączenie VR ↔ AR, wyjście z gogli, stan chmury i wysyłanie zaległych zrzutów.

Do gogli można wejść bez wczytanego modelu — panel otworzy się wtedy na zakładce Menu.

**Komentarz:** narzędzie Komentarz → spust na części (tam będzie grot strzałki) → trzymając spust przesuń rękę w bok → puść. Płytka zawisa w powietrzu, a panel zamienia się w klawiaturę: pisz promieniem i spustem, „Mów” = dyktowanie, „Klaw. Quest” = klawiatura systemowa gogli (jeśli przeglądarka ją udostępnia), „Gotowe” = zapisz. Krótki klik bez przesuwania stawia płytkę automatycznie nad punktem. Klik w istniejącą płytkę = edycja, przeciągnięcie = przesunięcie, Gumka = usunięcie.

**Przekrój:** narzędzie Przekrój → trzymaj spust: płaszczyzna idzie za kontrolerem jak nóż (blisko osi X/Y/Z sama się do niej przyciąga), puść = zostaje. Prawa gałka przesuwa płaszczyznę. Powierzchnia przekroju jest zamalowana (kolor części zmieszany z pomarańczowym).

**Przekrój bez wybranych części:** Wskaż + spust na części → w okienku „Bez przekroju” — płaszczyzna jej nie tnie (np. wał w przeciętej obudowie).
„Tnij wszystko” (karta Przekrój w panelu) przywraca cięcie wszystkich części. Na PC: przycisk „Bez przekroju” przy wybranej części, w panelu „Przekrój” — „Tnij wszystkie części”.

**Grupy — sferą (części i rysunki):** tryb chwytania „Sfera”, ustaw wielkość (**prawa albo lewa gałka** ↑↓ — sfera na chwilę jaśnieje, co 1 cm lekka wibracja; albo − / +), złap gripem kilka elementów naraz
i **trzymając wciśnij gałkę** (kliknij drążek kciukiem) — złapane części i rysunki stają się jedną grupą (wibracja). Drugie wciśnięcie gałki przy
trzymanej grupie ją rozbija. Można też puścić — złapane elementy zostają zaznaczone (pomarańczowe) — i w panelu wybrać „Grupuj zaznaczone”.
Grupa zachowuje się jak jeden przedmiot: grip na dowolnym jej elemencie (także rysunku) chwyta całość, prawy spust kopiuje całość (B cofa jednym naciśnięciem).

**Grupy części — wskazywaniem:** Wskaż + spust na pierwszej części → w okienku „Zaznaczaj wiele” → spust na kolejnych częściach → „Grupuj”. Grupa zostaje grupą:
grip na dowolnej jej części chwyta całą grupę, kopia kopiuje całą grupę, w drzewie przy nazwie widać ⟨Grupa N⟩, a „Zapisz STEP” zapisuje ją jako podzłożenie.
Rozbicie: spust na części z grupy (zaznacza się cała grupa) → „Rozgrupuj”. Na PC: Ctrl + klik = kilka części, przyciski „Grupuj zaznaczone” / „Rozgrupuj”.

**Belka:** narzędzie Belka → spust w punkcie A, przeciągnij do B, puść — powstaje prosta bryła na tej długości (napis pokazuje długość w mm,
kierunek bliski osi X / Y / Z sam się do niej przyciąga). Przekrój w panelu: **Prostokąt** (prawa gałka = bok a, lewa gałka = bok b) albo **Okrąg**
(prawa gałka = średnica); to samo przyciskami a− / a+ / b− / b+. Kolor z palety. Belka jest zwykłą częścią (gałąź „Belki” w drzewie): chwytasz ją,
grupujesz, kopiujesz, ukrywasz, a „Zapisz STEP” zapisuje ją jako prawdziwą bryłę. B cofa. Działa też bez wczytanego modelu.

**Rysunki jako obiekty:** linie z narzędzia Rysuj chwytasz gripem tak jak części (w trybie Część — najbliższy rysunek albo część, w trybie Sfera — wszystko w sferze),
przesuwasz, obracasz dwiema rękami, prawy spust = kopia, A ukrywa trzymany rysunek, gałka = grupa, B cofa.

**Rozstrzelenie (explode):** zakładka Widok → „+” odsuwa części od środka złożenia (co 10 %, do 200 %), „Złóż” wraca. Zapis STEP i Szkicownik
zawsze używają złożonego modelu (rozstrzelenie to tylko widok).

**Tryb hologramu:** zakładka Widok → „Hologram” (PC: panel Widok → „Tryb hologramu”). Części stają się półprzezroczyste i świecą
na krawędziach, przesuwają się po nich linie skanowania, a pod modelem stoi projektor ze stożkiem światła. Kolory, przekrój, chwytanie działają dalej.
Najlepiej wygląda z tłem „Warsztat hi‑tech”.

**Tła:** zakładka Widok (jest też „Warsztat hi‑tech” — ciemna hala ze świecącą siatką na podłodze, pasami LED i stołami z ekranami). Wbudowane tła rysuje program (działają bez internetu), „Łąka o świcie” i „Planeta” są zdjęciami w repozytorium,
„Z internetu ▸” pobiera darmowe panoramy z Poly Haven (licencja CC0, kilka MB — gogle muszą mieć internet), „Własne zdjęcie (Drive)” —
dowolne zdjęcie 360° (panorama 2:1, JPG / PNG) z Twojego Google Drive. Wybór jest zapamiętany. W trybie AR tła nie ma (widzisz pokój).
Na PC: panel „Widok” — lista teł, „Własne zdjęcie 360°” z dysku, suwak rozstrzelenia.

**Zdjęcia i szkice w przestrzeni:** Menu → „Zdjęcie / szkic” → wybierz JPG / PNG z Google Drive → płytka staje ok. 70 cm przed Tobą
(stoi w pokoju, nie przesuwa się razem z modelem). Grip na zdjęciu = chwyć i przenieś, dwie ręce = obrót i powiększenie, spust przy trzymaniu = kopia,
A przy trzymaniu = ukryj. Wskaż + spust na zdjęciu = okienko: **Przypnij** (grip go nie ruszy, ramka pomarańczowa), **Usuń białe tło** (zostają same kreski szkicu;
Próg − / + gdy tło szare), **Krycie** 100 / 70 / 40 %, większe / mniejsze, „Do mnie” (obraca do oczu), Usuń. B cofa każdą zmianę.
Zdjęcia z telefonu w formacie HEIC trzeba zapisać jako JPG. Na PC: przycisk „Wstaw zdjęcie” (z dysku), klik w zdjęcie = te same opcje + suwaki progu i wielkości.
Zdjęcia nie są jeszcze zapamiętywane po zamknięciu programu (przyjdzie z zapisem `adnotacje.json`).

**Pakiet dla AI:** zakładka **Pakiet AI** (gogle) albo sekcja „Pakiet dla AI” (PC) → „Zacznij pakiet”. Od teraz u góry widać pomarańczowy napis
„● PAKIET AI” — **A (zrzut) zapisuje zdjęcie TYLKO do pakietu** (pomarańczowy błysk; zwykłe zrzuty się nie zmieniają), razem z położeniem
i kierunkiem kamery, nazwą części na środku kadru i listą części w kadrze (działa też jako manekin — zdjęcie z jego oczu).
„Rzuty standardowe” robi 7 rzutów prostokątnych (przód, tył, lewo, prawo, góra, 2 izometrie) na białym tle z podpisem „1 piksel = … mm” i podziałką 100 mm.
„Napisz / dyktuj” = opis dla AI (klawiatura w goglach, klawiatura Quest albo głos). „Zapisz na Google Drive” tworzy folder
`<projekt>/vr/pakiety_ai/<nazwa pakietu>/` (bez projektu: `Mój dysk/CAD VR Viewer/vr/pakiety_ai/…`): `zdjecia/`, `rzuty/`, `pakiet.json`
(kamery, części z wymiarami w mm, grupy), `CZYTAJ_MNIE_AI.md` (opis i czego oczekujemy: analiza, scenariusz ruchu w JSON, uproszczony model jako bryły)
i opcjonalnie `model/` (plik STEP / STL / GLB). „Pobierz ZIP” — to samo jako jeden plik, bez internetu. **Nic nie idzie do AI samo** —
folder (albo ZIP) przesyłasz sam do wybranej AI (Claude, Gemini…), np. przeciągając pliki do okna czatu.

**Nazwy i opisy grup / części (dla AI):** zgrupuj elementy (Grupuj), potem Wskaż + spust na części z grupy → w okienku
**„Nazwij grupę”**, **„Opisz grupę”**, **„Opisz część”** (to samo na stronie „Więcej” i na PC w panelu wskazanej części).
W goglach edytor **od razu słucha** — mówisz, np. „Chwytak lewy”, potem „Gotowe” (zatrzyma nagranie, rozpozna tekst i sam zapisze).
Można też pisać na klawiaturze. Nazwa grupy pojawia się w drzewie (⟨Chwytak lewy⟩), w STEP (podzłożenie) i w pakiecie dla AI;
opisy trafiają tylko do pakietu (`pakiet.json` i sekcja „Grupy i opisy elementów” w `CZYTAJ_MNIE_AI.md`) i do projektu .cadvr.
Dzięki temu AI wie, co jest co, bez opisywania każdej części osobno. Kopia grupy dostaje nazwę „… (kopia)”. B cofa zmianę.

**Montaż (śruby i narzędzia w prawdziwym rozmiarze):** zakładka **Montaż** (gogle) albo sekcja „Montaż” (PC). Wybierasz rodzaj:
**śruby** — norma (DIN 933 łeb sześciokątny, DIN 912 łeb walcowy z gniazdem, DIN 7984 łeb niski z gniazdem, DIN 7991 łeb stożkowy),
gwint M3–M14, długość 10–80 mm; **klucze imbusowe** DIN 911 (2–12), **klucze płasko-oczkowe** (5,5–22), **wkrętaki** płaskie i krzyżowe PH0–PH3,
**szczypce** (kombinerki, półokrągłe, boczne, obcęgi, nastawne). Opis pokazuje rozmiar klucza i wymiary łba. „Wstaw przy ręce” — element pojawia się
przy prawej ręce (PC: w punkcie, na który patrzy kamera), w skali modelu, w drzewie w gałęzi „Montaż”. Model ma **prawdziwy rozmiar**:
grip go chwyta, dwie ręce tylko obracają (bez powiększania), spust przy trzymaniu = kopia, B cofa. „Ukryj wstawione” chowa wszystkie.
Modele są uproszczone (gwint = gładki walec), wymiary z tabel DIN; przy „Zapisz STEP” elementy Montażu są pomijane.

**Podłoga złożenia i klejenie:** złożenie ma **własną podłogę** (niebieska półprzezroczysta płyta z kratką i ramką) — to NIE jest podłoga pokoju.
Leży pod modelem (na wysokości najniższego punktu części) i jest „częścią układu”: gdy chwytasz, obracasz albo skalujesz cały model, podłoga
obraca się i przesuwa razem z nim. Zakładka Widok → karta „Podłoga złożenia”: **Podłoga: widać / ukryta**, **Klejenie: TAK / NIE**,
**Pod model** (podłoga na spód modelu) albo **Zero CAD** (podłoga na poziomie 0 z SolidWorksa). Rozmiar i kratka (1 cm … 5 m) dobierają się same do modelu.
**Klejenie:** trzymaną część (albo grupę) zbliżasz do podłogi — gdy jej spód jest bliżej niż 2 cm (nad albo pod podłogą), część dosuwa się
i stoi równo na podłodze; przy pierwszym dotknięciu kontroler wibruje, a podłoga mignie. Podniesienie wyżej niż 2 cm odkleja, a mocne
pchnięcie w dół przechodzi przez podłogę (gdy chcesz coś schować pod nią). Część, która już na starcie leży blisko podłogi, ale jej nie dotyka
(np. na cienkiej płycie), nie skacze przy chwycie — klejenie włącza się dopiero, gdy raz wyjdziesz ze strefy 2 cm. Na PC: pola i przyciski w sekcji „Widok”.
Położenie podłogi zapisuje się w projekcie .cadvr.

**Skok (obrót i przesuw skokami, jak w Szkicowniku):** zakładka Narzędzia → karta Chwytanie → **„Skok: TAK”**. Trzymana część (albo grupa)
obraca się wtedy co **Kąt** (5° / 15° / 45° / 90° — kolejne kliknięcia zmieniają) i przesuwa po siatce co **Siatka** (wył. / 1 / 5 / 10 / 50 / 100 mm,
liczone względem miejsca chwytu, w osiach modelu). Mały ruch ręki (mniej niż pół kroku) nie zmienia nic, przy każdym przeskoku lekka wibracja.
Skala dwiema rękami skacze co 5 %. Działa w goglach na części i grupy (cały model obraca się płynnie). Kliknięcie „Kąt” albo „Siatka” od razu włącza skok.

**Szkic 2D na kartce:** narzędzie **Szkic 2D** (zakładka Narzędzia). Wybierz rozmiar (A3 / A2 / A1) i ustawienie
(pionowo do Ciebie / poziomo jak stół / jak kontroler), spust = kartka staje przy rysiku; celujesz promieniem w część = kartka kładzie się na jej ścianie.
Rysujesz kulką rysika przy kartce (do 3 cm przed / za nią): **im mocniej wciśnięty spust, tym grubsza i ciemniejsza kreska**.
Rysiki: ołówek (luźny, półprzezroczysty), cienkopis (dokładny), marker, gumka (usuwa całe kreski aktywnej warstwy); 7 kolorów.
**Warstwy:** na start „Szkic” (ołówek) i „Dokładny” (cienkopis), „+ Warstwa” (do 4); kwadrat = pokaż / ukryj, nazwa = rysuj na tej warstwie.
Tło kartki (kalka) i kratka do wyłączenia. B cofa kreskę / gumkę / ukrycie warstwy. **„Gotowe — jeden element”**: kartka z całym rysunkiem
chwyta się gripem jak jedna rzecz (porusza się razem z modelem); Wskaż + spust na kartce = okienko: Rysuj dalej, warstwy, tło, Usuń.
Kartki nie są jeszcze zapisywane po zamknięciu programu (przyjdzie z `adnotacje.json`).

**Manekin (postać człowieka w skali modelu):** zakładka Manekin → „Dodaj manekina” — staje obok modelu, na jego podłodze
(przy „Na stół” jest mały jak model, w skali 1:1 ma prawdziwą wielkość — do sprawdzania zasięgów i ergonomii).
Wzrost: 5 / 50 / 95 centyl (163 / 175 / 187 cm). Ustawianie gripem (przy kontrolerze pojawia się niebieska kulka uchwytu):
**dłoń / stopa** — ciągniesz, a łokieć / kolano układają się same (zginają się tylko w jedną stronę), **miednica** — przenosisz całego manekina,
**tułów** — pochylenie, **głowa** — kierunek patrzenia (z ograniczeniem zakresu). Gotowe pozycje nóg: stoi, krok, siedzi, klęczy, przyklęk, kuca;
ręce: luźno, przed sobą, do góry; „Obróć 45°”. „Zapamiętaj” zapisuje pozycję, przycisk z jej nazwą do niej wraca. Kilka manekinów: M1, M2…, Ukryj / Pokaż, Usuń. B cofa.

**Wcielenie (patrzysz oczami manekina):** najpierw oznacz części, które manekin może chwytać: Wskaż + spust na części → okienko →
**„Do manipulacji”** (w drzewie dopisek „[do ręki]”). Potem zakładka Manekin → **„Wciel się”**: model przełącza się na skalę 1:1,
Twoje oczy są w miejscu oczu manekina, manekin chodzi i schyla się razem z Tobą, ręce idą za kontrolerami.
**Odłóż kontrolery** — gogle przełączą się na śledzenie dłoni: widzisz swoje dłonie jak dłonie manekina, a część „do manipulacji”
chwytasz **pięścią albo szczypnięciem** (kciuk + palec wskazujący); otwarcie dłoni puszcza. Innych części nie da się ruszyć.
Z kontrolerami: grip = chwyć, lewa gałka = chodzenie, prawa gałka = obrót o 30°, A = zrzut ekranu (z perspektywy manekina), B = cofnij, **Y = wyjdź**.
Bez kontrolerów: panel pokazuje się nad lewą dłonią, gdy obrócisz ją wnętrzem do siebie; klik = celowanie prawą dłonią + szczypnięcie.
„Kalibruj: stań prosto” — stojąc prosto patrzysz z wysokości oczu manekina (np. sprawdzasz widok osoby niższej / wyższej).
**Ręce zostają:** gdy jako manekin odłożysz dłonie albo weźmiesz kontrolery, ręce manekina zostają w ostatniej pozycji (względem ciała).
Y = wyjście i ręce zostają tak, jak je ułożyłeś; spust kontrolera (nie na panelu) = ta ręka znów idzie za kontrolerem.
**Kolizje (od pasa w górę):** części bez „Do manipulacji” są twarde — dłoń manekina zatrzymuje się na ich powierzchni (Twoja ręka idzie dalej,
manekin nie), miejsce dotyku świeci na czerwono (kulka + czerwona część), kontroler wibruje mocniej, im głębiej wchodzisz, słychać stuknięcie.
Ramiona, łokcie, tułów i głowa też dają sygnał (bez oporu). Przełącznik „Kolizje: TAK / NIE” w zakładce Manekin.
Nogi: Stoi / Krok = stopy przestawiają się same, gdy idziesz; Siedzi / Klęczy / Kuca = nogi w tej pozycji. Po wyjściu manekin: zostaje w ostatniej pozycji,
wraca na miejsce albo zostaje nowy manekin (przyciski „Po wyjściu”). Manekiny nie są jeszcze zapamiętywane po zamknięciu programu.
W goglach Quest śledzenie dłoni musi być włączone (Ustawienia → Ruch / Śledzenie dłoni).

**PC:** panel „Manekin”: dodaj (wzrost), wybór manekina, pozycja nóg / rąk, obrót, ukryj, usuń; w panelu części przycisk „Do manipulacji”.

**PC:** lewy przycisk myszy – obrót, prawy – przesuw, kółko – zoom, klik – wybór części (zmiana koloru w panelu), Ctrl + klik – kilka części, Ctrl+Z – cofnij. „Dodaj komentarz” → klik w model → wpisz tekst (albo „Dyktuj”) → „Zapisz”. Klik w płytkę = edycja. Panel „Przekrój”: Włącz, osie X/Y/Z, suwak położenia, Odwróć. Panel „Drzewo złożenia”: pokaż/ukryj, wybór, „Tylko wybrana”.

## Zrzuty ekranu — gdzie lądują

1. **Zawsze** najpierw w pamięci przeglądarki na urządzeniu, na którym zrobiono zrzut (na Quest: pamięć przeglądarki Quest dla tej strony). Podgląd i pobieranie: panel na ekranie 2D → „Zrzuty ekranu” → „Pobierz” (na Quest plik trafia do folderu Pobrane).
2. **Jeśli Google Drive jest połączony** i zaznaczone „Wysyłaj zrzuty od razu do chmury” — zrzut od razu idzie do:
   - `<folder projektu>/vr/screeny/` — folder projektu ustawia się sam, gdy otworzysz plik z Drive (plik z `Projekt/cad/` → folder projektu = `Projekt`), albo ręcznie przyciskiem „Folder projektu = ten”,
   - a jeśli folderu projektu nie ma: `Mój dysk/CAD VR Viewer/vr/screeny/`.
   Brakujące foldery tworzą się same. Zrzut zrobiony bez połączenia czeka w przeglądarce i wysyła się po połączeniu (albo przyciskiem „Wyślij zaległe”).

## Google Drive — jednorazowa konfiguracja (ok. 10 minut)

Strona działa bez serwera, więc Google wymaga własnego „identyfikatora aplikacji” (Client ID). Robisz to raz:

1. Wejdź na https://console.cloud.google.com i zaloguj się kontem Google, na którym jest Twój Drive. Utwórz nowy projekt, np. „CAD VR Viewer”.
2. Menu → „Interfejsy API i usługi” → „Biblioteka” → wyszukaj **Google Drive API** → „Włącz”.
3. Menu → „Google Auth Platform” (dawniej „Ekran zgody OAuth”) → „Rozpocznij”: nazwa aplikacji „CAD VR Viewer”, Twój e-mail, odbiorcy: **Zewnętrzni**. Potem „Odbiorcy” → „Użytkownicy testowi” → dodaj swój adres Gmail. Aplikacja zostaje w trybie „Testowanie” — to wystarcza do własnego użytku.
4. „Klienci” → „Utwórz klienta” → typ **Aplikacja internetowa** → „Autoryzowane źródła JavaScriptu” → dodaj `https://tevenenrk.github.io`. Identyfikatorów przekierowania nie trzeba. Zapisz.
5. Skopiuj **Client ID** (kończy się na `.apps.googleusercontent.com`). To nie jest hasło — można go wpisać na stałe w `CONFIG.GOOGLE_CLIENT_ID` w `index.html` (wtedy działa od razu także na Quest, bez przepisywania), albo wkleić w panelu → „Ustawienia” → „Zapisz”.
6. Panel → „Chmura (Google Drive)” → „Połącz z Google Drive”. Za pierwszym razem Google pokaże ostrzeżenie „Aplikacja nie została zweryfikowana” → „Zaawansowane” → „Przejdź do CAD VR Viewer” → zezwól na dostęp do Dysku. To Twoja własna aplikacja, nikt inny nie ma do niej dostępu.

**Ważne:** połączenie z Google działa 1 godzinę (tak działa logowanie Google bez serwera). Połącz się na ekranie 2D **przed** wejściem w gogle. Gdy wygaśnie, zrzuty czekają w przeglądarce; po „Odnów połączenie” wyślą się same.

**Pliki SolidWorks (.sldprt / .sldasm):** przeglądarka nie potrafi ich otworzyć (zamknięty format SolidWorksa). Widać je na liście, ale wyszarzone. Trzeba je zapisać jako STEP (Plik → Zapisz jako → STEP AP214). Najwygodniej: zainstaluj na PC „Dysk Google na komputer” i zapisuj STEP-y prosto do folderu `projekt/cad/` na Dysku — od razu będą widoczne w goglach.

## Dyktowanie głosem

Działa wszędzie, gdzie wpisujesz tekst: komentarze, nazwy i opisy grup, opisy części, opis pakietu AI.
W goglach edytor zaczyna słuchać od razu po otwarciu (`CONFIG.DYKTUJ_OD_RAZU_GOGLE`) i kończy sam po ok. 2,5 s ciszy
(`VOICE_CISZA_S`, próg głośności `VOICE_PROG_GLOSNOSCI`); „Gotowe” w trakcie mówienia = zakończ, rozpoznaj i zapisz. Na PC — przycisk „Dyktuj”.

Przeglądarka Quest nie ma wbudowanego rozpoznawania mowy, dlatego dyktowanie używa **Gemini** (Google AI) z Twoim kluczem (darmowy limit wystarcza do dyktowania):
1. https://aistudio.google.com → „Get API key” → utwórz klucz. Najprościej zrobić to **w przeglądarce gogli** (zaloguj się na Google, skopiuj klucz).
2. Panel → „Ustawienia” → „Klucz Gemini API” → wklej → „Zapisz” → „Sprawdź mikrofon” (przeglądarka zapyta o zgodę — zezwól).
Klucz zostaje tylko w tej przeglądarce (ustawienia są osobne na PC i na Quest), nie trafia do repozytorium. Nagranie (max 30 s) jest wysyłane do Gemini, wraca sam tekst. Model ustawiasz w „Ustawieniach” (domyślnie `gemini-flash-latest`). Bez klucza działa rozpoznawanie mowy przeglądarki, jeśli przeglądarka je ma (Chrome na PC tak, Quest raczej nie).

## Pomysły na dalsze kroki

Zapisane z oceną, co jest możliwe i jakie są ryzyka: `docs/pomysly.md` (zdjęcia i szkice z Drive w przestrzeni, manekin ze stawami
i wcielanie się w niego, pakiet „wersja ukończona” dla AI z animacją i modelem do kolejnej iteracji).

## Stan

- v0.1: wczytanie STEP, drzewo części z nazwami, kolory, wskazywanie części, wymiary, wejście w VR/AR.
- v0.2: panel narzędzi w goglach, rysowanie w powietrzu, gumka, miarka, malowanie części, chwytanie części / grupy w sferze, skalowanie dwiema rękami, zrzut ekranu, cofanie.
- v0.6 (w toku): agent na PC przez Voice Bridge — pytania głosem z gogli (lewa gałka), wskazywanie części prawą ręką, odpowiedzi głosem, komentarze agenta, zrzuty dla agenta, pliki od agenta (modele i obrazy), wczytywanie OBJ.
- v0.5: nazwy i opisy grup oraz opisy części dla pakietu AI, dyktowanie od razu w goglach (koniec po ciszy); projekt `.cadvr` (cała praca w jednym pliku, Google Drive, autozapis z przywracaniem); podłoga złożenia obracająca się z modelem (z klejeniem części), skok obrotu i przesuwu przy chwytaniu części, wielkość sfery prawą gałką; zakładka Montaż (śruby DIN i narzędzia w prawdziwym rozmiarze); pakiet dla AI (zdjęcia z kamerą, rzuty standardowe, opis → folder na Google Drive / ZIP); wczytywanie plików GLB / glTF; szkic 2D na kartce (warstwy, rysiki, nacisk spustu); kolizje manekina z częściami (opór, czerwone świecenie, wibracja, dźwięk); ręce manekina zostają po odłożeniu dłoni; manekin ze stawami (IK, pozycje, wzrost), wcielanie się w manekina (widok z jego oczu, chodzenie, dłonie ze śledzenia dłoni, chwytanie części „do manipulacji”).
- v0.4: zdjęcia i szkice z Google Drive / dysku w przestrzeni (przypinanie, usuwanie białego tła, przezroczystość); belka od punktu A do B; cięcie brył płaszczyznami z rąk; szkic na dowolnej płaszczyźnie / ścianie bryły; tryb hologramu; nowy wygląd paneli; Szkicownik: łuk styczny, zaokrąglenia, powierzchnie (płaska, wstążka, między krzywymi), cięcie brył powierzchnią, pogrubianie; okienko przy części, przekrój bez wybranych części, grupy ze sfery, chwytanie rysunków, rozstrzelenie, tła 360°, błysk przy zrzucie; Szkicownik brył (szkic, cofanie).
- v0.3: drzewo złożenia w goglach, przekrój (zamalowany), komentarze na płytkach ze strzałką (klawiatura w goglach, klawiatura Quest, dyktowanie Gemini), menu główne w goglach (plik, oś, tryb VR/AR), Google Drive: otwieranie STEP i automatyczny zapis zrzutów, ostatnio otwierane pliki.

Sprawdzone automatycznie w Chrome i w emulatorze Meta Quest 3 (IWER). Na prawdziwych goglach czeka na test.

## Szkicownik brył (w budowie — etap 4 z 5)

Tryb do szybkiego tworzenia brył zastępczych (gabarytów) w goglach, z eksportem do STEP (prawdziwe bryły, nie siatka).
Plan: `docs/szkicownik-plan.md`. Wejście: przycisk **„Szkicownik brył”** w panelu na PC albo w goglach **X → Menu → „Szkicownik brył ▸”**.
Pierwsze wejście ładuje OpenCascade (23 MB), potem przeglądarka trzyma go w pamięci.

Co już działa: prostopadłościan, walec, kula **tworzone rozciąganiem ręką** (jak w Gravity Sketch: narzędzie bryły, spust w punkcie A,
przeciągnij do B, puść — podgląd z wymiarami na żywo, snap do siatki), lista brył (pokaż/ukryj, wybór),
przesuwanie / obracanie / skalowanie ze snapem (domyślnie 10 mm i 15°), położenie, obrót i skala wpisywane liczbą,
suma / różnica / część wspólna, kopiowanie, grupy, **szkic 2D** (linie i łuki na płaszczyźnie XY / XZ / YZ) zamieniany w bryłę
**wyciągnięciem** albo **obrotem wokół krawędzi obrysu**, **cofanie** (B w goglach, Ctrl+Z na PC, do 40 kroków),
**przejęcie oryginalnego modelu** jako elementów złożenia
(można je przesuwać, kopiować i grupować), eksport STEP: wszystko / tylko nowe / sam oryginał / zaznaczone.
Wczytany model jest półprzezroczystym tłem i Szkicownik pracuje w jego współrzędnych — gabaryty trafią w SolidWorksie na swoje miejsce.
Zbyt długa operacja (ponad 5 s) jest przerywana, bryły zostają bez zmian.

**Gogle:**

| Przycisk | Działanie |
|---|---|
| Narzędzie Prostopadłościan / Walec / Kula + spust | rozciągnij bryłę: prostopadłościan od narożnika do narożnika, walec od środka podstawy (w bok = promień, w górę = wysokość), kula od środka (promień) |
| Spust na bryle | wybierz (bryła w grupie → cała grupa) — narzędzie Wybierz |
| Spust w pustym miejscu | odznacz |
| Grip na bryle (promień) | chwyć i przesuń / obróć ręką — snap po siatce. Żółty punkt = tu złapiesz, zielony = tu trzymasz |
| Trzymasz bryłę + prawy spust | kopia zostaje w miejscu, dalej trzymasz oryginał |
| Trzymasz bryłę + A | usuń trzymaną bryłę (B — cofnij) |
| Grip w pustym miejscu | przesuń całą scenę |
| Oba gripy | obrót + skala trzymanej bryły (albo sceny) |
| Prawa gałka ↑↓ | skala całej sceny |
| B | **cofnij** (w szkicu: usuń ostatni odcinek) |
| A (nic nie trzymasz) | zrzut ekranu · **X** panel · **Y** reset widoku |

Panel (lewy kontroler, kilka cm nad nim, przyciski z ikonami pogrupowane w ramki): **Bryły** (narzędzia Wybierz / Prostopadłościan / Walec / Kula / **Belka**
— od A do B, przekrój prostokąt a × b albo okrąg Ø, gałki: prawa a / Ø, lewa b, długość na siatce snapu; Cofnij, Kopiuj, Usuń, Grupuj, Rozgrupuj;
lista brył, przejmij oryginał) · **Szkic** (płaszczyzna, Linia / Łuk styczny / Łuk 3 pkt / Zaokrąglij + promień, Usuń ostatni, Zamknij, Anuluj; Wyciągnij, Wpisz wysokość, Obrót, kąt obrotu, Powierzchnia)
· **Powierzchnie** (Płaska ze szkicu, Wstążka, Między 2 krzywymi; Tnij bryłę, Pogrub, grubość) · **Edycja** (dokładne wymiary, położenie,
obrót, skala — klik w pole otwiera klawiaturę numeryczną; Suma / Różnica / Część wspólna: wybrana bryła = A, potem wskaż B;
snap; kolor) · **Plik** (eksport STEP, powrót do podglądu).

**Szkic → bryła:** zakładka **Szkic** → wybierz płaszczyznę (domyślnie pozioma) → spust = kolejne punkty obrysu (gogle: czubek kontrolera
rzutowany na płaszczyznę, pierwszy punkt ustala, na jakiej wysokości leży płaszczyzna; PC: klik). Rodzaje łuków:
**Łuk styczny** — jeden punkt: łuk płynnie przedłuża poprzedni odcinek (jak w SolidWorksie; pierwszy odcinek to zawsze linia),
**Łuk 3 pkt** — początek, punkt na łuku, koniec, **Zaokrąglij** — spust przy narożniku między dwiema liniami (świeci na żółto) wstawia promień
(„Promień”: 2 / 5 / 10 / 20 / 50 mm; działa też na zamkniętym obrysie, B cofa).
Punkty przyciągają się do siatki i do istniejących punktów. Punkt na pierwszym punkcie (albo „Zamknij”) zamyka obrys.
Odcinek, który przecinałby obrys, świeci na czerwono i nie zostanie dodany. B / „Usuń ostatni” = cofnij odcinek.
Potem: **Wyciągnij** — odsuń rękę (mysz) od płaszczyzny, podgląd pokazuje bryłę, spust = gotowe (albo „Wpisz wysokość”, minus = w drugą stronę);
**Obrót** — wskaż prosty odcinek obrysu jako oś (żółty), spust = bryła obrotowa (360°, „Zmień kąt”: 270 / 180 / 90°).

**Cięcie płaszczyznami z rąk** (zakładka Bryły → „Tnij”): spust na bryle = zaznacz, potem w prawej ręce masz kwadratową płaszczyznę
(jak ostrze — leży wzdłuż kierunku wskazywania kontrolera); gałka zmienia jej wielkość. Lewy spust włącza drugą płaszczyznę w lewej ręce —
tam, gdzie płaszczyzny się przetną, świeci biała linia (to będzie krawędź). Spust = cięcie: bryła dzieli się na kawałki (1 płaszczyzna → 2,
dwie → do 4), każdy jest osobną bryłą (chwyć, odsuń, A usuwa). Płaszczyzna tnie tylko w obrębie swojego kwadratu; ustawiona prawie
prostopadle do osi X / Y / Z przyciąga się dokładnie. Płaszczyzna obok bryły → komunikat. Za trudne cięcie jest przerywane po **12 s**
(do zmiany: Plik → „Limit czasu cięcia” 5–30 s). PC: klik w zaznaczoną bryłę = cięcie pionowe przez ten punkt.

**Szkic na postawionej płaszczyźnie:** zakładka Szkic → „Postaw płaszczyznę” → spust na ścianie bryły (płaszczyzna leży dokładnie na tej ścianie)
albo w powietrzu (płaszczyzna jak tablet: góra kontrolera = kierunek „z płaszczyzny”, prawie prosto = dokładnie wzdłuż osi). Potem rysujesz
obrys jak zwykle i robisz Wyciągnij / Obrót / Powierzchnię — bryła powstaje na tej płaszczyźnie. PC: klik na ścianie bryły.

**Powierzchnie** (zakładka Powierzchnie):
- **Płaska ze szkicu** — zamknięty obrys z zakładki Szkic zamienia się w płaską powierzchnię (bez grubości).
- **Wstążka (2 ręce)** — trzymaj OBA spusty i prowadź ręce; powierzchnia rozpina się między czubkami kontrolerów. Puść = gotowe.
- **Między 2 krzywymi** — dwa razy: trzymaj spust i prowadź rękę (krzywa); po drugiej krzywej powstaje powierzchnia pomiędzy nimi. PC: klikaj punkty, Enter kończy krzywą.
- **Tnij bryłę** — wybierz powierzchnię → „Tnij bryłę” → wskaż bryłę: powstają dwie części (nad i pod powierzchnią), powierzchnia się chowa.
  Powierzchnia musi przechodzić przez całą bryłę (bryła poza zasięgiem powierzchni zostaje w części „pod”).
- **Pogrub** — powierzchnia staje się bryłą o grubości 1–20 mm („Wpisz grubość”: dowolna, minus = w drugą stronę); grubość można później zmienić w Edycji.
Powierzchnie zapisują się w STEP jako powierzchnie (w SolidWorksie: Powierzchnia‑Import). Wszystko można cofnąć (B / Ctrl+Z).

**Cofanie:** każda zmiana brył (dodanie, przesunięcie, obrót, skala, wymiary, boolean, kopia, usunięcie, grupy, kolor, widoczność) zapisuje
stan sprzed zmiany; B / Ctrl+Z / „Cofnij” przywraca go (do 40 kroków). „Przejmij oryginał” nie da się cofnąć — historia zaczyna się od tego miejsca.

**PC (test bez gogli):** panel 3D po prawej stronie ekranu klikasz myszą (klik = spust). Narzędzie bryły: przeciągnij myszą po płaszczyźnie
(poziom środka obrotu kamery albo wierzch wskazanej bryły; wysokość prostopadłościanu = krótszy bok, potem można ją zmienić w Edycji),
Esc = wróć do Wybierz. Klik w bryłę = wybór, uchwyty
przesuwu/obrotu/skali (W / E / R), strzałki i PageUp/PageDown = krok siatki (Shift ×10), Q / Shift+Q = obrót o kąt snapu,
+ / − = skala, Del = usuń, Ctrl+D = kopiuj, Ctrl+G = grupuj (Ctrl+Shift+G rozgrupuj), Ctrl+A = zaznacz wszystko,
Ctrl+Z = cofnij, Esc = odznacz, cyfry + Enter w klawiaturze numerycznej. W szkicu: klik = punkt (przeciąganie dalej obraca widok),
Backspace = usuń ostatni, Enter = zamknij obrys, L / A = linia / łuk, Esc = wyjście ze szkicu.

Po „Wróć do podglądu” bryły ze Szkicownika stają się **zwykłymi częściami podglądu** (w drzewie pod „Szkicownik”): chwytasz je,
powiększasz dwiema rękami, kopiujesz prawym spustem, ukrywasz, a „Zapisz STEP” zapisuje je razem z resztą. Przesunięcia części
oryginału zrobione w Szkicowniku są widoczne w podglądzie, a przesunięcia z podglądu — w Szkicowniku (przy każdym wejściu).

Test manekina (Node.js): `node test/manekin_test.mjs` — proporcje, pozycje, IK, ograniczenia stawów, wcielenie, gesty dłoni.
Test silnika (w folderze projektu, Node.js): `node test/szkicownik_test.mjs` — zapisuje do `test/` pliki STEP do obejrzenia w SolidWorksie.

## Pliki

- `index.html` – cały program.
- `test/test_zlozenie.step` – małe złożenie testowe (własne, wygenerowane skryptem).
- `test/make_test_step.py` – generator złożenia testowego (CadQuery).
- `panele3d.js` – wygląd paneli w 3D (ramka, świecąca krawędź, kropka celowania).
- `manekin.js` – manekin (szkielet, IK, pozycje, wcielenie) i dłonie ze śledzenia dłoni.
- `kartka.js` – Szkic 2D: kartka z warstwami, rysiki z naciskiem.
- `montaz.js` – Montaż: uproszczone śruby DIN i narzędzia (geometria liczona w przeglądarce, wymiary z tabel DIN).
- `test/montaz_test.mjs` – testy wymiarów elementów Montażu w Node (12 sprawdzeń).
- `agent.js` – połączenie z agentem na PC (Voice Bridge): parowanie, głos, zdjęcia, czytanie odpowiedzi.
- `most/` – dodatek do Voice Bridge (`voice-bridge-cad.patch` + `voice-bridge/lib/cad.js`) i `INSTRUKCJA.md`.
- `test/atrapa_claude.mjs` – atrapa Claude Code dla testu agenta.
- `docs/pomysly.md` – pomysły Roberta na dalsze kroki z oceną wykonalności.
- `tla.js`, `tla/` – tła 360° (rysowane przez program + 2 zdjęcia, licencje w `tla/LICENCJE.md`).
- `szkicownik/` – Szkicownik brył (silnik geometrii, biblioteki w `szkicownik/lib/`).
- `test/szkicownik_test.mjs` – testy geometrii Szkicownika w Node.
- `test/manekin_test.mjs` – testy manekina w Node (34 sprawdzenia).
- `test/run_headless.py` – automatyczny test w Chrome bez okna, z emulatorem gogli (268 sprawdzeń, w tym agent na PC z prawdziwym mostkiem — gdy `VOICE_BRIDGE_DIR` wskazuje folder Voice Bridge, projekt .cadvr, nazwy i opisy grup dla AI, dyktowanie, manekin ze śledzeniem dłoni i kolizjami, Szkic 2D, Montaż, podłoga złożenia, skok i sfera, pakiet dla AI, Szkicownik na PC i w emulatorze gogli; Google Drive i Gemini są w teście symulowane, bez logowania). Przed pierwszym uruchomieniem:
  `pip install playwright` oraz w folderze projektu
  `npm install --no-save three@0.187.0 occt-import-js@0.0.23 three-mesh-bvh@0.9.16 iwer@2.6.0`.

## Uwaga

Repozytorium jest publiczne. Pliki STEP klientów nie trafiają do repozytorium: blokuje je `.gitignore`.

Biblioteki: [three.js](https://threejs.org/) 0.187.0, [occt-import-js](https://github.com/kovacsv/occt-import-js) 0.0.23 (OpenCascade), [three-mesh-bvh](https://github.com/gkjohnson/three-mesh-bvh) 0.9.16. Testy: [IWER](https://github.com/meta-quest/immersive-web-emulation-runtime) 2.6.0.
