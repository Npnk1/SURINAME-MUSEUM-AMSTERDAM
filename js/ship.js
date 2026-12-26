/**
 * ship.js – De plaat: een genummerde lengtedoorsnede van De Vigilantie.
 *
 * Gegevens komen uit js/hotspots.js (HOTSPOTS en DECKS). De volgorde van
 * HOTSPOTS bepaalt de nummering 01, 02, …
 *
 * Breed scherm (vanaf 75em = 1200px)
 *   – genummerde labels boven en onder het schip, met dunne verwijslijnen
 *     naar kleine rondjes op het schip;
 *   – links de dekken (knoppen), rechts de maat van het tussendek;
 *   – onder de plaat: FIG. · naam | tekst | denkvraag.
 * Smal scherm
 *   – genummerde rondjes op de afbeelding;
 *   – keuzebalk BOVEN / MIDDEN / ONDER: het gekozen dek blijft licht,
 *     de rest van het schip vervaagt;
 *   – de lijst en de rondjes openen dezelfde beschrijving onder in beeld.
 *
 * Toetsenbord: labels, dekken en lijstknoppen zijn gewone <button>s.
 * Esc sluit het gekozen deel en zet de focus terug op de knop.
 *
 * ?edit in de adresbalk: klik op de afbeelding; de console toont de positie
 * als "x: 12.3, y: 45.6", klaar om in js/hotspots.js te plakken.
 */
(function () {
  'use strict';

  const root = document.querySelector('[data-ship]');
  if (!root || typeof HOTSPOTS === 'undefined' || typeof DECKS === 'undefined') return;

  const plate = root.querySelector('[data-plate]');
  const stage = root.querySelector('[data-plate-stage]');
  const baseImage = stage.querySelector('.plate__img--base');
  const deckGroup = root.querySelector('[data-plate-decks]');
  const deckText = root.querySelector('[data-deck-text]');
  const detail = root.querySelector('[data-detail]');
  const entryList = root.querySelector('[data-entries]');
  const status = root.querySelector('[data-status]');

  const wide = window.matchMedia('(min-width: 75em)'); // zelfde grens als in style.css
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const editMode = new URLSearchParams(window.location.search).has('edit');

  const GAP = 10;    // minimale ruimte tussen twee labels (px)
  const INSET = 6;   // een verwijslijn begint minstens zo ver van de rand van zijn label

  // Tekst onder de plaat zolang er niets gekozen is.
  const LEGEND = {
    title: 'Kies een genummerd deel',
    text: 'Klik op een genummerd label of op een rondje op het schip. Hier lees je dan wat er op die plek gebeurde. Met de dekken links licht je een deel van het schip uit.',
    question: 'Kijk eerst rustig naar het hele schip. Wat valt je als eerste op?'
  };

  let active = null;
  let deck = null;
  let opener = null;
  let overviewY = 0;

  // De camera en de rondjes volgen dezelfde CSS-overgang. Ook bij een nieuwe
  // keuze halverwege een beweging neemt de browser de huidige positie over.
  const FLIGHT = 1220;
  const PAN = 1170;
  const EASE = 'cubic-bezier(.22, .61, .28, 1)';
  let geometry;
  let viewer;
  const canvas = stage.querySelector('canvas');
  const help = stage.querySelector('#model-help');
  help.prepend(baseImage.alt + ' ');
  const modelButton = root.querySelector('[data-mode="model"]');
  const photoButton = root.querySelector('[data-mode="photo"]');
  const actions = root.querySelector('.tools__actions');
  const inModel = () => root.dataset.view === 'model';

  /* ==========================================================================
     Hulpjes
     ========================================================================== */

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function pad(n) {
    return String(n).padStart(2, '0');
  }

  /* ==========================================================================
     1. Opbouw
     ========================================================================== */

  // Rijen voor de labels (boven en onder het schip), vóór de afbeelding in de
  // DOM: de tabvolgorde is dan 01 … 10 en daarna de dekken.
  const rows = {
    top: el('div', 'plate__row plate__row--top'),
    bottom: el('div', 'plate__row plate__row--bottom')
  };
  plate.insertBefore(rows.bottom, plate.firstChild);
  plate.insertBefore(rows.top, rows.bottom);

  // Het venster is vast. Alleen de foto en de belichting reizen mee.
  const frame = el('div', 'plate__frame');
  const camera = el('div', 'plate__camera');
  const lit = stage.querySelector('.plate__img--lit');
  const lights = [lit, lit.cloneNode(false)];
  camera.append(baseImage, ...lights);
  frame.appendChild(camera);
  stage.appendChild(frame);

  const markerLayer = el('div', 'plate__markers');
  stage.appendChild(markerLayer);

  const leaders = el('div', 'plate__leaders');
  const pointer = el('div', 'leader leader--focus');
  leaders.setAttribute('aria-hidden', 'true');
  pointer.setAttribute('aria-hidden', 'true');
  plate.append(leaders, pointer);

  // Altijd bereikbaar op de telefoon, ook als het gekozen kader de andere
  // punten buiten beeld brengt.
  const index = el('div', 'detail__index');
  index.setAttribute('role', 'group');
  index.setAttribute('aria-label', 'Genummerde delen');

  const parts = HOTSPOTS.map(function (data, i) {
    const num = pad(i + 1);
    const row = data.row === 'bottom' ? 'bottom' : 'top';

    // Label in een kader (breed scherm)
    const label = el('button', 'label');
    label.type = 'button';
    label.dataset.id = data.id;
    label.setAttribute('aria-pressed', 'false');
    label.setAttribute('aria-controls', 'plate-detail');
    // De spatie houdt nummer en naam uit elkaar voor een schermlezer ("07 Tussendek").
    label.append(el('span', 'label__num', num), ' ', el('span', 'label__name', data.label || data.title));
    rows[row].appendChild(label);

    // Rondje op het schip. Niet in de tabvolgorde: het label (breed) en de
    // lijstknop (smal) zijn dezelfde keuze voor toetsenbord en schermlezer.
    const marker = el('button', 'marker');
    marker.type = 'button';
    marker.tabIndex = -1;
    marker.dataset.id = data.id;
    marker.setAttribute('aria-hidden', 'true');
    marker.title = num + ' ' + data.label;
    marker.style.left = data.x + '%';
    marker.style.top = data.y + '%';
    marker.appendChild(el('span', 'marker__num', num));
    markerLayer.appendChild(marker);

    // Verwijslijn van label naar rondje
    const dot = el('span', 'plate__dot');
    markerLayer.appendChild(dot);
    dot.addEventListener('click', () => choose(byId.get(data.id), marker));
    const line = el('div', 'leader');
    leaders.appendChild(line);

    // Genummerde lijst (smal scherm)
    const entry = el('li', 'entry');
    const heading = el('h3', 'entry__heading');
    const toggle = el('button', 'entry__toggle');
    toggle.type = 'button';
    toggle.dataset.id = data.id;
    toggle.setAttribute('aria-expanded', 'false');
    toggle.setAttribute('aria-controls', 'plate-detail');
    toggle.append(el('span', 'entry__num', num), ' ', el('span', 'entry__title', data.title));
    heading.appendChild(toggle);

    entry.appendChild(heading);
    entryList.appendChild(entry);

    const jump = el('button', 'detail__jump', num);
    jump.type = 'button';
    jump.setAttribute('aria-label', num + ' ' + data.label);
    jump.setAttribute('aria-pressed', 'false');
    index.appendChild(jump);

    return { data, num, row, label, marker, dot, line, entry, toggle, jump };
  });

  // Dekken: haken links van het schip (breed) of keuzebalk (smal)
  const deckButtons = Object.keys(DECKS).map(function (key) {
    const d = DECKS[key];
    const btn = el('button', 'deck');
    btn.type = 'button';
    btn.dataset.deck = key;
    btn.setAttribute('aria-pressed', 'false');
    btn.setAttribute('aria-controls', 'plate-detail');
    btn.style.setProperty('--top', d.band[0]);
    btn.style.setProperty('--bottom', d.band[1]);

    const long = el('span', 'deck__long', d.label);
    if (d.sub) long.append(' ', el('span', 'deck__sub', d.sub));
    btn.append(long, el('span', 'deck__short', d.segment));
    deckGroup.appendChild(btn);
    return btn;
  });

  // Maat rechts van het schip (bijv. 1,40 m hoogte van het tussendek).
  // Alleen beeld: dezelfde maat staat in de tekst van dat deel.
  const measured = parts.find(function (p) { return p.data.figure && DECKS[p.data.deck]; });
  const measure = el('span', 'measure');
  if (measured) {
    const band = DECKS[measured.data.deck].band;
    const wrap = el('p', 'plate__measure');
    wrap.setAttribute('aria-hidden', 'true');
    measure.style.setProperty('--top', band[0]);
    measure.style.setProperty('--bottom', band[1]);
    measure.append(
      el('span', 'measure__value', measured.data.figure.value),
      el('span', 'measure__unit', measured.data.figure.label)
    );
    wrap.appendChild(measure);
    plate.appendChild(wrap);
  }

  detail.id = 'plate-detail';
  detail.tabIndex = -1;
  const back = el('button', 'detail__back', 'Terug naar het hele schip');
  const close = el('button', 'plate__close');
  back.type = close.type = 'button';
  close.setAttribute('aria-label', 'Sluiten');
  const bar = el('div', 'detail__bar');
  const reader = el('div', 'detail__reader');
  bar.append(index, close);
  detail.append(bar, reader);

  /* ==========================================================================
     2. Het bijschrift. Eén tekst voor de plaat en het leesvenster op mobiel.
     ========================================================================== */

  function reveal(node, delay, duration, rise = 0) {
    const fadeOnly = reducedMotion.matches;
    const start = { opacity: 0 };
    if (rise && !fadeOnly) start.transform = 'translateY(' + rise + 'px)';
    node.animate([start, { opacity: 1 }], {
      delay: fadeOnly ? 0 : delay, duration: fadeOnly ? 180 : duration,
      easing: EASE, fill: 'backwards'
    });
  }

  // Lees de regelafbrekingen één keer, vóór de animatie. Inline spans houden
  // de tekst selecteerbaar en laten hem vanzelf omlopen na een resize.
  function revealLines(paragraph, delay) {
    if (reducedMotion.matches) {
      reveal(paragraph, 0, 180);
      return 0;
    }
    const text = paragraph.textContent;
    if (paragraph.childElementCount) paragraph.textContent = text;
    const range = document.createRange();
    const lines = [];
    let lastTop;
    for (const word of text.matchAll(/\S+/g)) {
      range.setStart(paragraph.firstChild, word.index);
      range.setEnd(paragraph.firstChild, word.index + word[0].length);
      const top = range.getBoundingClientRect().top;
      if (top !== lastTop) lines.push(word.index);
      lastTop = top;
    }
    const spans = lines.map((start, i) => el('span', '', text.slice(start, lines[i + 1])));
    paragraph.replaceChildren(...spans);
    spans.forEach((span, i) => reveal(span, delay + i * 95, 490));
    return delay + spans.length * 95;
  }

  // Splits alleen de langere verhalen, steeds na de tweede volledige zin.
  // Geen kopieën van de historische tekst en geen splitsing op 31.000.
  function passages(data) {
    if (!['reis', 'tussendek', 'schip'].includes(data.id)) return [data.text];
    const end = Array.from(data.text.matchAll(/[.!?] /g))[1];
    return end ? [data.text.slice(0, end.index + 1), data.text.slice(end.index + 2)] : [data.text];
  }

  function addSteps(body, pages, delay) {
    const controls = el('div', 'detail__steps');
    const dots = el('span', 'detail__dots');
    const next = el('button', 'detail__next', 'Volgende');
    next.type = 'button';
    const steps = pages.map((page, i) => {
      page.inert = i !== 0;
      const dot = el('button', 'detail__dot');
      dot.type = 'button';
      dot.setAttribute('aria-label', 'Stap ' + (i + 1) + ' van ' + pages.length);
      dot.setAttribute('aria-pressed', String(i === 0));
      dot.addEventListener('click', () => show(i));
      dots.appendChild(dot);
      return dot;
    });
    let current = 0;
    function show(i) {
      if (current === i) return;
      pages[current].inert = true;
      steps[current].setAttribute('aria-pressed', 'false');
      current = i;
      const page = pages[i];
      page.inert = false;
      steps[i].setAttribute('aria-pressed', 'true');
      next.textContent = i === 0 ? 'Volgende' : 'Vorige';
      next.classList.toggle('is-previous', i > 0);
      status.textContent = 'Stap ' + (i + 1) + ' van ' + pages.length + '. ' + page.textContent;
      revealLines(page, 40);
      if (page.getBoundingClientRect().top < reader.getBoundingClientRect().top) {
        reader.scrollTo({ top: 0, behavior: reducedMotion.matches ? 'instant' : 'smooth' });
      }
    }
    next.addEventListener('click', () => show(1 - current));
    controls.append(dots, next);
    body.appendChild(controls);
    reveal(controls, delay, 360);
  }

  function renderDetail(delay) {
    const selected = !!(active || deck);
    const data = active ? active.data : deck ? DECKS[deck] : LEGEND;
    const old = reader.firstElementChild;
    if (old) {
      old.inert = true;
      old.querySelector('h2').removeAttribute('id');
      const exit = old.animate({ opacity: 0 }, { duration: 180, fill: 'forwards' });
      exit.onfinish = () => old.remove();
    }
    const page = el('div', 'detail__page');
    const head = el('div', 'detail__head');
    const body = el('div', 'detail__body');
    const aside = el('div', 'detail__aside');
    const name = deck ? data.label + (data.sub ? ' ' + data.sub : '') : data.title;
    const title = el('h2', 'detail__title', name);
    title.id = 'detail-title';
    const fig = el('p', 'detail__fig', active ? 'Fig. ' + active.num + ' · ' + data.label : deck ? 'Dek' : 'Legenda');
    head.append(fig, title);
    if (data.figure) {
      const size = el('p', 'detail__measure');
      size.append(el('span', 'measure__value', data.figure.value), el('span', 'measure__unit', data.figure.label));
      head.appendChild(size);
    }
    const story = el('div', 'detail__story');
    const pages = passages(data).map(text => {
      const p = deck ? deckText : el('p', 'detail__text');
      p.textContent = text;
      story.appendChild(p);
      return p;
    });
    body.appendChild(story);
    if (pages.length > 1) addSteps(body, pages, delay + 550);
    if (data.source) body.appendChild(el('p', 'detail__source', 'Bron: ' + data.source));
    aside.append(el('p', 'detail__label', 'Denkvraag'), el('p', 'detail__question', data.question || LEGEND.question));
    page.append(head, body, aside);
    back.getAnimations().forEach(a => a.cancel());
    if (selected) page.appendChild(back);
    else back.remove();
    reader.prepend(page);
    reader.scrollTop = 0;
    if (!old) return;

    if (!selected || reducedMotion.matches) {
      reveal(page, 200, 520);
      return;
    }
    reveal(fig, delay, 460);
    reveal(title, delay + 75, 630, 9);
    reveal(back, delay + 300, 450);
    if (data.figure) reveal(head.querySelector('.detail__measure'), delay + 180, 550);
    const end = revealLines(pages[0], delay + 275);
    if (data.source) reveal(body.lastElementChild, end + 50, 440);
    reveal(aside, end + 95, 550, 5);
  }

  /* ==========================================================================
     3. Camera en belichting
     ========================================================================== */

  // De maskers zelf staan stil op de foto. Alleen de dekking van de twee
  // lichtlagen verandert, zodat ook een overgang van dek naar deel zacht is.
  let currentLight = 0;
  function illuminate() {
    lights[currentLight].classList.remove('is-lit');
    if (!active && !deck) return;
    currentLight = 1 - currentLight;
    const light = lights[currentLight];
    let mask;
    if (deck) {
      const [top, bottom] = DECKS[deck].band;
      mask = 'linear-gradient(transparent ' + (top - 3) + '%, black ' + top +
        '%, black ' + bottom + '%, transparent ' + (bottom + 3) + '%)';
    } else {
      const { x, y, focus } = active.data;
      // Geef ook de omgeving van het punt licht, vooral bij de snijranden.
      const cx = x * .65 + focus.x * .35;
      const cy = y * .65 + focus.y * .35;
      mask = 'radial-gradient(ellipse 17% 23% at ' + cx + '% ' + cy +
        '%, black 35%, rgba(0,0,0,.92) 49%, transparent 100%)';
    }
    light.style.maskImage = mask;
    light.classList.add('is-lit');
  }

  function view(width) {
    if (reducedMotion.matches || editMode) return { x: 0, y: 0, scale: 1 };
    if (active) {
      const { x, y, scale } = active.data.focus;
      // Op een telefoon mag de uitsnede iets krapper zijn.
      const zoom = scale * (width < 560 ? 1.24 : 1);
      return { x: 50 - x * zoom, y: 50 - y * zoom, scale: zoom };
    }
    if (deck) {
      const [top, bottom] = DECKS[deck].band;
      const scale = 1.46;
      // Alle drie de haken blijven op de plaat; het gekozen dek nadert het midden.
      const y = Math.max(41.5, Math.min(54.5, (top + bottom) / 2));
      return { x: 50 - 50 * scale, y: 50 - y * scale, scale };
    }
    return { x: 0, y: 0, scale: 1 };
  }

  // Eén projectie voor de foto, de knoppen, de maat en het uiteinde van de
  // lijn. Geen metingen of JavaScript-werk tijdens de camerabeweging.
  function frameShot(duration) {
    if (inModel()) {
      if (duration !== undefined) {
        viewer.select(active?.data.id, deck, duration);
        if (reducedMotion.matches) reveal(canvas, 0, 180);
      }
      return;
    }
    const { width, height, left, top } = geometry;
    if (!width) return;
    const shot = view(width);
    const projectX = x => shot.x + x * shot.scale;
    const projectY = y => shot.y + y * shot.scale;
    camera.style.transform = 'translate(' + shot.x + '%, ' + shot.y + '%) scale(' + shot.scale + ')';

    parts.forEach(p => {
      const { x, y } = p.data;
      const mx = projectX(x);
      const my = projectY(y);
      const dx = (mx - x) * width / 100;
      const dy = (my - y) * height / 100;
      p.marker.style.transform = 'translate3d(' + dx + 'px, ' + dy + 'px, 0) scale(var(--pin-scale, 1))';
      const outside = shot.scale > 1 && (mx < 3 || mx > 97 || my < 3 || my > 97);
      p.marker.classList.toggle('is-outside', outside);
      if (p === active) {
        const px = left + mx * width / 100;
        const py = top + my * height / 100;
        const end = wide.matches ? p.anchor : { x: px, y: top + height + 20 };
        positionLine(pointer, px, py, end.x, end.y);
      }
    });

    function placeBand(node, band, follow) {
      const center = (band[0] + band[1]) / 2;
      const shift = follow ? (projectY(center) - center) * height / 100 : 0;
      node.style.transform = 'translateY(' + shift + 'px)';
      node.style.setProperty('--magnification', follow ? shot.scale : 1);
    }
    deckButtons.forEach(btn => placeBand(btn, DECKS[btn.dataset.deck].band, !!deck && wide.matches));
    if (measured) {
      const band = DECKS[measured.data.deck].band;
      const visible = projectY(band[0]) >= 0 && projectY(band[1]) <= 100;
      measure.classList.toggle('is-hidden', !visible);
      placeBand(measure, band, visible);
    }

    if (duration !== undefined) {
      pointer.getAnimations().forEach(animation => animation.cancel());
      if (!active) return;
      const start = { opacity: 0 };
      if (!reducedMotion.matches) start.transform = 'scaleX(0)';
      pointer.animate([start, { opacity: 1 }], {
        duration: reducedMotion.matches ? 180 : 560,
        delay: Math.max(0, duration - 240), fill: 'backwards', easing: EASE
      });
    }
  }

  function positionLine(node, x1, y1, x2, y2) {
    const dx = x2 - x1;
    const dy = y2 - y1;
    const vertical = !dx && node !== pointer;
    node.style.left = (vertical ? Math.round(x1) : x1) + 'px';
    node.style.top = (vertical ? Math.min(y1, y2) : y1) + 'px';
    node.style.width = vertical ? '1px' : Math.hypot(dx, dy) + 'px';
    node.style.height = vertical ? Math.abs(dy) + 'px' : '';
    node.style.rotate = vertical ? '' : Math.atan2(dy, dx) + 'rad';
  }

  /* ==========================================================================
     4. Labels en verwijslijnen plaatsen (breed scherm)
     ========================================================================== */

  /**
   * Zet labels zo dicht mogelijk boven (of onder) hun rondje, zonder dat ze
   * elkaar raken of buiten de plaat vallen.
   */
  function spread(items, width) {
    items.forEach(function (it) { it.left = it.target - it.width / 2; });

    // Overlappende buren elk de helft opzij schuiven, tot alles past.
    for (let pass = 0; pass < 100; pass++) {
      let moved = false;
      items.forEach(function (it) { it.left = Math.max(0, Math.min(it.left, width - it.width)); });
      for (let i = 1; i < items.length; i++) {
        const a = items[i - 1];
        const b = items[i];
        const overlap = a.left + a.width + GAP - b.left;
        if (overlap > 0.5) {
          a.left -= overlap / 2;
          b.left += overlap / 2;
          moved = true;
        }
      }
      if (!moved) break;
    }

    // Laatste controle: van links naar rechts geen overlap, en binnen de plaat.
    for (let i = 1; i < items.length; i++) {
      items[i].left = Math.max(items[i].left, items[i - 1].left + items[i - 1].width + GAP);
    }
    for (let i = items.length - 1; i >= 0; i--) {
      const limit = i === items.length - 1
        ? width - items[i].width
        : items[i + 1].left - GAP - items[i].width;
      items[i].left = Math.round(Math.max(0, Math.min(items[i].left, limit)));
    }
  }

  function layout() {
    const parent = wide.matches ? plate : bar;
    if (close.parentNode !== parent) parent.appendChild(close);
    detail.inert = !wide.matches && !active && !deck;
    const pr = plate.getBoundingClientRect();
    const sr = stage.getBoundingClientRect();
    const resized = geometry && (geometry.width !== sr.width || geometry.wide !== wide.matches);
    geometry = { width: sr.width, height: sr.height, left: sr.left - pr.left, top: sr.top - pr.top, wide: wide.matches };
    if (wide.matches) layoutLabels(pr, sr);
    else detail.style.setProperty('--plate-height', pr.height + 'px');
    plate.style.setProperty('--flight', '0ms');
    if (inModel()) viewer.resize(sr.width, sr.height);
    else frameShot();
    if (resized && (active || deck)) keepInView();
  }

  function layoutLabels(pr, sr) {
    ['top', 'bottom'].forEach(function (row) {
      const rr = rows[row].getBoundingClientRect();
      const rowLeft = rr.left - pr.left;

      const items = parts
        .filter(function (p) { return p.row === row; })
        .map(function (p) {
          return {
            part: p,
            width: p.label.offsetWidth,
            height: p.label.offsetHeight,
            target: sr.left - rr.left + sr.width * p.data.x / 100
          };
        })
        .sort(function (a, b) { return a.target - b.target; });

      spread(items, rr.width);

      items.forEach(function (it) {
        const p = it.part;
        p.label.style.left = it.left + 'px';

        // Rondje en begin van de lijn, in coördinaten van de plaat
        const mx = sr.left - pr.left + sr.width * p.data.x / 100;
        const my = sr.top - pr.top + sr.height * p.data.y / 100;
        const ax = Math.min(Math.max(mx, rowLeft + it.left + INSET), rowLeft + it.left + it.width - INSET);
        const ay = row === 'top' ? rr.top - pr.top + it.height : rr.top - pr.top;

        // Recht naar beneden als het rondje onder het label ligt, anders schuin.
        p.anchor = { x: ax, y: ay };
        positionLine(p.line, ax, ay, mx, my);
      });
    });
  }

  let layoutFrame = 0;
  function scheduleLayout() {
    cancelAnimationFrame(layoutFrame);
    layoutFrame = requestAnimationFrame(layout);
  }

  /* ==========================================================================
     5. Kiezen en sluiten
     ========================================================================== */

  // Gebruik de normale paginascroll alleen als het bijschrift of de plaat
  // anders uit beeld valt. De camerabeweging blijft binnen de vaste plaat.
  function keepInView() {
    const rect = plate.getBoundingClientRect();
    if (!wide.matches) detail.style.setProperty('--plate-height', rect.height + 'px');
    const available = wide.matches ? window.innerHeight : window.innerHeight - detail.offsetHeight;
    const bottom = wide.matches ? rect.bottom + Math.min(detail.offsetHeight, 285) : rect.bottom + 14;
    if (wide.matches && rect.top >= -1 && bottom <= available + 1) return;
    const target = wide.matches ? 8 : Math.max(0, Math.min(12, available - rect.height - 14));
    if (Math.abs(rect.top - target) < 1) return;
    window.scrollBy({ top: rect.top - target, behavior: reducedMotion.matches ? 'instant' : 'smooth' });
  }

  function select(part, nextDeck, source) {
    const previousDeck = deck;
    const switching = (active || deck) && (part || nextDeck);
    const duration = reducedMotion.matches || editMode ? 0 : switching ? PAN : FLIGHT;
    if (!active && !deck) overviewY = window.scrollY;
    active = part;
    deck = nextDeck;
    const selected = !!(active || deck);

    if (source && !index.contains(source)) opener = source;
    plate.style.setProperty('--flight', duration + 'ms');
    plate.classList.toggle('has-part', !!active);
    plate.classList.toggle('has-deck', !!deck);
    root.classList.toggle('has-selection', selected);
    close.inert = !selected;
    detail.inert = !selected && !wide.matches;

    parts.forEach(p => {
      const on = p === active;
      p.label.setAttribute('aria-pressed', String(on));
      p.marker.classList.toggle('is-active', on);
      p.entry.classList.toggle('is-active', on);
      p.toggle.setAttribute('aria-expanded', String(on));
      p.jump.setAttribute('aria-pressed', String(on));
    });
    deckButtons.forEach(btn => btn.setAttribute('aria-pressed', String(deck === btn.dataset.deck)));
    if (deck !== previousDeck) {
      // app.js registreert alleen een expliciet gekozen dek als bekeken.
      root.dispatchEvent(new CustomEvent('ship:deckchange', { bubbles: true, detail: { deck: deck || 'alle' } }));
    }

    if (!inModel()) illuminate();
    frameShot(duration);
    renderDetail(selected ? Math.max(0, duration - (inModel() ? 430 : 0)) : 150);

    status.textContent = active
      ? 'Fig. ' + active.num + ': ' + active.data.title + (wide.matches ? '. De beschrijving staat onder de plaat.' : '.')
      : deck ? DECKS[deck].label + '. ' + DECKS[deck].text : '';
    if (selected) {
      keepInView();
      if (active && !wide.matches && (source === active.toggle || source === active.marker)) {
        active.jump.focus({ preventScroll: true });
      }
    }
  }

  function dismiss() {
    const fallback = active && (wide.matches ? active.label : active.toggle);
    const target = opener && opener.getClientRects().length && !opener.classList.contains('marker')
      ? opener : fallback;
    const keyboard = document.activeElement.matches(':focus-visible');
    select(null, null);
    if (target) target.focus({ preventScroll: !keyboard || opener?.classList.contains('marker') });
    const plateY = plate.getBoundingClientRect().top + window.scrollY;
    if (overviewY <= plateY && window.scrollY - plateY < 40) {
      window.scrollTo({ top: overviewY, behavior: reducedMotion.matches ? 'instant' : 'smooth' });
    }
    opener = null;
  }

  function choose(p, source) {
    if (active === p) dismiss();
    else select(p, null, source);
  }

  function setHover(id) {
    parts.forEach(p => {
      const on = p.data.id === id;
      p.label.classList.toggle('is-hover', on);
      p.marker.classList.toggle('is-hover', on);
      p.line.classList.toggle('is-hover', on);
    });
  }

  parts.forEach(p => {
    const id = p.data.id;
    p.label.addEventListener('click', () => choose(p, p.label));
    p.toggle.addEventListener('click', () => choose(p, p.toggle));
    p.marker.addEventListener('click', () => choose(p, wide.matches ? p.label : p.marker));
    p.jump.addEventListener('click', () => choose(p, p.jump));

    [p.label, p.marker].forEach(node => {
      node.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') setHover(id); });
      node.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') setHover(null); });
    });
    p.label.addEventListener('focus', () => setHover(id));
    p.label.addEventListener('blur', () => setHover(null));
  });

  deckButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      if (deck === btn.dataset.deck) dismiss();
      else select(null, btn.dataset.deck, btn);
    });
  });
  back.addEventListener('click', dismiss);
  close.addEventListener('click', dismiss);

  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || (!active && !deck)) return;
    const focus = document.activeElement;
    if (!root.contains(focus) && focus !== document.body) return;
    dismiss();
  });

  if ('ResizeObserver' in window) {
    new ResizeObserver(scheduleLayout).observe(plate);
  } else {
    window.addEventListener('resize', scheduleLayout);
  }
  wide.addEventListener('change', scheduleLayout);
  reducedMotion.addEventListener('change', () => {
    if (reducedMotion.matches) root.getAnimations({ subtree: true }).forEach(a => a.finish());
    scheduleLayout();
  });
  baseImage.addEventListener('load', scheduleLayout);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(scheduleLayout);

  /* ==========================================================================
     6. ?edit: posities meten
     ========================================================================== */

  if (editMode) {
    plate.classList.add('is-edit');
    parts.forEach(function (p) { p.marker.appendChild(el('span', 'marker__tag', p.data.id)); });

    const probe = el('span', 'plate__probe');
    probe.hidden = true;
    stage.appendChild(probe);

    stage.addEventListener('click', function (e) {
      if (e.target.closest('.marker')) return;
      const r = stage.getBoundingClientRect();
      const x = ((e.clientX - r.left) / r.width * 100).toFixed(1);
      const y = ((e.clientY - r.top) / r.height * 100).toFixed(1);
      probe.style.left = x + '%';
      probe.style.top = y + '%';
      probe.hidden = false;
      console.log('x: ' + x + ', y: ' + y);
    });

    console.info('[De Vigilantie] ?edit staat aan: klik op de afbeelding om een positie te meten. De console toont dan "x: …, y: …" voor js/hotspots.js.');
  }

  /* ==========================================================================
     Start
     ========================================================================== */

  const byId = new Map(parts.map(p => [p.data.id, p]));
  const loading = root.querySelector('progress');
  // Houd op smalle schermen de nummers buiten de doorsnede. De kleine
  // stippen aan het eind van de lijnen blijven op de echte 3D-posities.
  const numbers = {
    vlag:[.055,0], kajuit:[.22,0], bovendek:[.36,0], reis:[.50,0],
    aandek:[.64,0], verzet:[.79,0], tussendek:[.22,1], scheiding:[.48,1],
    ruim:[.65,1], schip:[.89,1]
  };
  function place(id, x, y, hidden) {
    const p = byId.get(id);
    const {width, height, left, top} = geometry;
    const px = x * width, py = y * height;
    const mobile = !wide.matches && !active && !deck;
    if (deck && p.data.deck !== deck) hidden = true;
    p.marker.classList.toggle('is-outside', hidden);
    p.dot.hidden = hidden || !mobile;
    if (hidden) {
      p.line.hidden = true;
      return;
    }
    const [column, bottom] = numbers[id];
    const mx = mobile ? width * column : px;
    const my = mobile ? (bottom ? height + 5 : -5) : py;
    p.marker.style.transform = 'translate3d(' + mx + 'px,' + my + 'px,0) scale(var(--pin-scale,1))';
    if (mobile) p.dot.style.transform = 'translate(' + px + 'px,' + py + 'px)';
    if (!active && !deck) {
      const anchor = mobile ? {x:left+mx, y:top+my} : p.anchor;
      const dx = left + px - anchor.x, dy = top + py - anchor.y;
      p.line.hidden = false;
      // De lijn is in css/ship.css 100px breed, vandaar het delen door 100.
      p.line.style.transform = 'translate(' + anchor.x + 'px,' + anchor.y +
        'px) rotate(' + Math.atan2(dy, dx) + 'rad) scaleX(' + Math.hypot(dx, dy) / 100 + ')';
    }
  }

  function display(mode, intro = false) {
    const model = mode === 'model';
    root.dataset.view = mode;
    modelButton.setAttribute('aria-pressed', String(mode !== 'photo'));
    photoButton.setAttribute('aria-pressed', String(mode === 'photo'));
    actions.inert = !model;
    canvas.inert = !model;
    if (viewer) viewer.show(model);
    for (const p of parts) {
      p.dot.hidden = true;
      p.line.hidden = false;
      p.line.style.cssText = '';
    }
    for (const node of [...deckButtons, measure]) node.style.transform = '';
    pointer.getAnimations().forEach(a => a.cancel());
    layout();
    if (model) {
      measure.classList.remove('is-hidden');
      for (const node of [...deckButtons, measure]) node.style.removeProperty('--magnification');
      viewer.select(active?.data.id, deck, intro && !active && !deck ? 1650 : 0, intro && !active && !deck);
    } else if (mode === 'photo') illuminate();
  }

  function fallback() {
    modelButton.disabled = true;
    modelButton.title = '3D is niet beschikbaar. Je kunt de foto verkennen.';
    display('photo');
    status.textContent = modelButton.title;
  }

  async function loadViewer() {
    if (editMode || location.protocol === 'file:' || !window.WebAssembly) return fallback();
    try {
      const context = canvas.getContext('webgl2', {alpha:true, antialias:true});
      if (!context) return fallback();
      canvas.addEventListener('webglcontextlost', fallback, {once:true});
      const { createViewer } = await import('./ship-model.js');
      loading.value = .12;
      viewer = await createViewer({
        canvas, context, place, ids:[...byId.keys()], reducedMotion,
        progress(value) { loading.value = value; }
      });
      loading.value = 1;
      if (root.dataset.view === 'loading') display('model', true);
    } catch (error) {
      fallback();
      console.warn('3D-model niet beschikbaar', error);
    }
  }
  function reset() {
    if (active || deck) dismiss();
    else if (inModel()) viewer.select(null, null, reducedMotion.matches ? 0 : FLIGHT);
  }
  modelButton.addEventListener('click', () => {
    if (!inModel()) display(viewer ? 'model' : 'loading');
  });
  photoButton.addEventListener('click', () => display('photo'));
  root.querySelector('[data-reset]').addEventListener('click', reset);
  root.querySelectorAll('[data-zoom]').forEach(btn => btn.addEventListener('click', () => {
    if (inModel()) viewer.zoom(btn.dataset.zoom === 'in' ? .8 : 1.25);
  }));
  canvas.addEventListener('keydown', e => {
    if (e.key === 'Home') {
      e.preventDefault();
      reset();
    }
  });
  actions.inert = canvas.inert = close.inert = true;
  renderDetail(0);
  layout();
  loadViewer();
})();
