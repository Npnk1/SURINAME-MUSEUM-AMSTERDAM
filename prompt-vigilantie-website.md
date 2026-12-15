# Prompt – Suriname Museum: interactief slavenschip "De Vigilantie"

Build a small, beautiful website in **plain HTML, CSS and vanilla JavaScript** (no frameworks, no build step, no backend). All visible text must be in **Dutch**. It must work by opening `index.html` (or with Live Server). Keep it simple: the interactive ship is the heart of the site, the other pages are short and clean.

## Context
School project (Mediacollege Amsterdam, UX module). Product for the Suriname Museum in Amsterdam:
- **Leerling** (mobile, 390 px): explores a cross-section model of the slave ship *De Vigilantie* (1778) and answers a short quiz.
- **Docent** (desktop/tablet): prepares the lesson, manages the quiz, shares a class code and sees submissions.

Tone: respectful, calm and factual – this is about the transatlantic slave trade. Always write "tot slaaf gemaakte mensen" or "slaafgemaakten", never "slaven". No playful effects on the ship page (no confetti, no badges, no jokes).

## Assets
- `img/vigilantie.jpg` – photo of the cross-section model, 1980 × 840 px (I will put it in the folder). Never crop or stretch it; hotspots depend on its aspect ratio.

## Work in 2 steps
1. **First build only `schip.html`** (with css/js) and make the hotspots perfect.
2. Then build the other pages.

---

## Step 1 – The interactive ship (`schip.html`)

**Layout**
- Title "De Vigilantie (1778)" + one intro sentence: "Beweeg over het schip (of tik op een punt) om te ontdekken wat er aan boord gebeurde."
- Deck tabs: **Alle · Bovendek · Middendek (tussendek) · Onderdek (ruim)**. A tab highlights the hotspots of that deck, fades the others to 30 % and shows a short deck text under the image.
- The ship image full-width in a `position: relative` wrapper. Hotspots are absolutely positioned with **percentages** (`left: x%; top: y%`) so they stay on the right spot at every screen size.
- Under the image: an accordion list with all points (same content) for mobile and accessibility.

**Hotspots**
- Each hotspot is a `<button>` with an `aria-label`: a 22 px circle with a thin brass ring and a slow pulse animation.
- **Desktop:** on hover or focus, an info card fades and scales in (200 ms) next to the hotspot, flipping left/right/up/down so it never leaves the screen. The rest of the image dims a little, with a soft spotlight (radial gradient) around the active point.
- **Mobile/touch:** a tap opens the info as a bottom sheet.
- Only one card is open at a time. Close it with ×, Esc or a click/tap outside it. Keyboard: Tab to the hotspots, Enter to open.
- The card shows the title, the text and a small grey line "Bron: …".
- All data lives in one array `HOTSPOTS` in `js/hotspots.js` (`id, deck, x, y, title, text, source`), so positions are easy to adjust.
- Dev helper: when the URL contains `?edit`, clicking the image logs the clicked position as `x%, y%` to the console.

**Hotspot data (use exactly; x/y in % of the image)**

| id | deck | x | y | titel | tekst | bron |
|---|---|---|---|---|---|---|
| schip | alle | 51.8 | 83 | De Vigilantie (1778) | De Vigilantie werd gebouwd op de werf van de Middelburgsche Commercie Compagnie (MCC) in Middelburg. Het was een snauw: een schip met twee dwarsgetuigde masten. Het was 22,6 meter lang en 7,1 meter breed. De naam betekent ‘waakzaamheid’. | Zeeuws Archief |
| reis | alle | 47.5 | 22 | De reis van 1778–1779 | Op 17 augustus 1778 vertrok het schip uit de Westerschelde. Aan de West-Afrikaanse kust (nu Liberia, Ivoorkust en Ghana) werden 246 mensen gekocht. 11 van hen overleefden de oversteek niet. In Paramaribo werden 235 mensen verkocht. Op 8 september 1779 was het schip terug in Middelburg. | Zeeuws Archief |
| vlag | bovendek | 4 | 9 | Onder Nederlandse vlag | Het schip voer voor de MCC uit Middelburg, de grootste Nederlandse slavenhandelaar van de 18e eeuw. Tussen 1730 en 1803 verhandelde de MCC ruim 31.000 tot slaaf gemaakte Afrikanen. | Zeeuws Archief, archief MCC |
| bovendek | bovendek | 42 | 27 | Bovendek – de bemanning | Op het bovendek werkte de bemanning: zeilen bedienen, sturen en wacht lopen. De bemanning bewaakte ook de slaafgemaakten. | Zeeuws Archief |
| kajuit | bovendek | 24 | 38 | Achterschip – de kajuit | Achter in het schip, onder het verhoogde achterdek, woonden de kapitein en de officieren. Kapitein Olfert Machielsen schreef op 10 mei 1779 aan de directie in Middelburg dat hij 90 mensen aan planters had verkocht. | Zeeuws Archief, archief MCC |
| aandek | bovendek | 53 | 40 | Overdag aan dek | Overdag werden groepen slaafgemaakten onder bewaking aan dek gebracht om te eten en frisse lucht te krijgen. Daarna moesten ze weer naar beneden. | Museumtekst bij het model |
| tussendek | tussendek | 22 | 52 | Het tussendek – 1,4 meter hoog | ’s Nachts werden de slaafgemaakten opgesloten op het tussendek. Dat was maar 1,4 meter hoog, dus rechtop staan kon niet. De scheepstimmerman bouwde houten platforms langs de wanden, zodat er nog meer mensen konden liggen. Het was er donker, benauwd en onhygiënisch, en ziektes verspreidden zich snel. | Museumtekst bij het model; Zeeuws Archief |
| scheiding | tussendek | 55.5 | 50 | Schotten en tralies | Het tussendek was afgesloten met schotten en tralies. Volgens scheepschirurg Gallandat werden de mannen op het tussendek vastgehouden en verbleven vrouwen en kinderen apart, onder het halfdek. ’s Nachts gingen er roosters over de luiken. | Zeeuws Archief, project ‘De Eenigheid’ |
| verzet | tussendek | 84 | 47 | Verzet aan boord | Slaafgemaakten verzetten zich tegen hun gevangenschap. Op de reis van 1780, kort nadat ze langs de kust van Sierra Leone aan boord waren gebracht, kwam een groot deel van hen in opstand. Daarna volgden nog meer opstanden. | Onderzoeksrapport a.s.r. (2025); SlaveVoyages |
| ruim | ruim | 68 | 63 | Het ruim – voorraden | Onderin het schip lagen vaten met drinkwater en voedsel voor de maandenlange oversteek. Op de heenreis lag hier ook de handelswaar waarmee aan de Afrikaanse kust mensen werden gekocht. | Zeeuws Archief |

**Deck texts (shown under the image when a tab is active)**
- Bovendek: "Hier werkte de bemanning en woonden de kapitein en officieren. Slaafgemaakten kwamen hier alleen onder bewaking."
- Middendek (tussendek): "Op dit lage tussendek werden de slaafgemaakten maandenlang opgesloten tijdens de oversteek."
- Onderdek (ruim): "Onderin het schip: drinkwater, voedsel en handelswaar."

Footer of the page: "Foto: model van De Vigilantie (1778), Suriname Museum Amsterdam – eigen opname. Bronnen: Zeeuws Archief (archief MCC), museumteksten."

---

## Step 2 – The other pages (follow this sitemap)

**Leerling (mobile-first, hamburger menu: 3D slavenschip · Quiz · Mijn Voortgang · Uitloggen)**
- `index.html` – Startscherm: "Welkom bij het Suriname Museum", buttons "Ik ben leerling" / "Ik ben docent".
- `inloggen.html` – klascode + naam (saved in localStorage) → goes to `schip.html`.
- `schip.html` – step 1.
- `quiz.html` – 3 open questions with a textarea each, button "Inleveren" (answers saved in localStorage):
  1. Op welk dek verbleven tot slaaf gemaakte mensen?
  2. Welk verschil zie je tussen het onderdek en het bovendek?
  3. Wat vertellen de ruimtes over het leven aan boord?
- `voortgang.html` – Mijn Voortgang: Bovendek / Middendek / Onderdek bekeken (✓ when the tab was opened, saved in localStorage), quiz ingeleverd yes/no, button "Naar de quiz".

**Docent (desktop, top navigation: Startscherm · 3D slavenschip · Quiz & Antwoorden · Mijn Klas & Resultaten)**
- `docent-inloggen.html` – e-mail + wachtwoord (fake login, no real authentication).
- `docent.html` – Startscherm with 3 cards that link to the sections.
- `docent-schip.html` – the same interactive ship + a box "Tips voor de les".
- `docent-quiz.html` – Quiz & Antwoorden: the 3 questions, buttons "Juiste antwoorden" (shows model answers), "Opdracht aanpassen" and "Vraag toevoegen" (simple forms, saved in localStorage). Model answers:
  1. Op het tussendek (middendek), dat maar 1,4 meter hoog was. Overdag soms onder bewaking aan dek.
  2. In het ruim (onderdek) lagen voorraden zoals water, voedsel en handelswaar. Op het bovendek werkte de bemanning, met licht en frisse lucht.
  3. Tot slaaf gemaakte mensen hadden bijna geen ruimte en zaten in het donker opgesloten. De bemanning en de kapitein hadden veel meer ruimte. Mensen werden behandeld als lading.
- `docent-klas.html` – Mijn Klas & Resultaten: "Klascode genereren" (one random code like `SUR-204`, shown large) and "Inzendingen bekijken" (a table that reads the quiz answers from localStorage).
- **Do NOT build a system to add or manage classes** (no "Klas aanmaken", no list of classes, no class forms). There is just one class.

---

## Design
- Dark, warm museum atmosphere: background `#0f0d0b` → `#1a1511`, brass accent `#c9a46a`, text `#f3ede4`, muted `#a89f93`.
- Fonts (Google Fonts): headings "Cormorant Garamond" (serif), body "Inter".
- The ship image with a soft shadow and a subtle vignette; cards with `backdrop-filter: blur()`, 14 px radius, a thin brass border.
- Lots of whitespace, max-width 1200 px, smooth but subtle animations. Respect `prefers-reduced-motion`.
- Responsive at 390 px, 768 px and 1280 px. Contrast WCAG AA, visible focus states, an alt text on the ship image.

## File structure
```
index.html, inloggen.html, schip.html, quiz.html, voortgang.html,
docent-inloggen.html, docent.html, docent-schip.html, docent-quiz.html, docent-klas.html
css/style.css
js/hotspots.js   (HOTSPOTS data)
js/ship.js       (hotspot logic)
js/app.js        (menu, localStorage, quiz, class code)
img/vigilantie.jpg
```
Clean, commented code. No libraries besides Google Fonts.

## Done when
- Hotspots sit on the right part of the ship at 390, 768 and 1280 px.
- Hover, tap and keyboard all work, cards never leave the screen.
- All menu links work, there are no console errors, and the localStorage data shows up on the docent pages.
