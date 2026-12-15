/**
 * hotspots.js – Alle gegevens voor de interactieve doorsnede van De Vigilantie.
 *
 * Afbeelding: img/vigilantie-cutout.png (uitgesneden scheepsmodel, 1471 × 632 px).
 * x en y zijn percentages van die afbeelding:
 *   x = 0 is de linkerrand, 100 de rechterrand
 *   y = 0 is de bovenrand, 100 de onderrand
 *
 * De volgorde van deze lijst is de nummering op de plaat (01, 02, …):
 * eerst de labels boven het schip van links naar rechts, dan die eronder.
 *
 * Velden:
 *   id       unieke naam
 *   deck     'alle' | 'bovendek' | 'tussendek' | 'ruim'
 *   x, y     positie van het punt (in %)
 *   focus    middelpunt van de uitsnede (x, y in dezelfde %) en vergroting
 *            (scale: 1 = hele plaat). Het rondje blijft op zijn eigen x, y.
 *   row      'top' of 'bottom': rij van het label op desktop
 *   label    korte naam voor het label (01 VLAG)
 *   title    titel
 *   text     tekst
 *   source   bron
 *   question denkvraag voor de leerling (geen nieuw historisch feit)
 *   figure   (optioneel) groot getal met eenheid, bijv. 1,40 m hoogte
 *
 * Positie aanpassen? Open schip.html?edit en klik op de afbeelding:
 * de console toont dan de aangeklikte positie als "x%, y%".
 */
const HOTSPOTS = [
  {
    id: 'vlag',
    deck: 'bovendek',
    x: 3.6,
    y: 8.7,
    focus: { x: 19, y: 18, scale: 2.1 },
    row: 'top',
    label: 'Vlag',
    title: 'Onder Nederlandse vlag',
    text: 'Het schip voer voor de MCC uit Middelburg, de grootste Nederlandse slavenhandelaar van de 18e eeuw. Tussen 1730 en 1803 verhandelde de MCC ruim 31.000 tot slaaf gemaakte Afrikanen.',
    source: 'Zeeuws Archief, archief MCC',
    question: 'Waarom is het belangrijk om te weten onder welke vlag en voor welk bedrijf dit schip voer?'
  },
  {
    id: 'kajuit',
    deck: 'bovendek',
    x: 20.7,
    y: 37.8,
    focus: { x: 24, y: 37, scale: 2.15 },
    row: 'top',
    label: 'Kajuit',
    title: 'Achterschip – de kajuit',
    text: 'Achter in het schip, onder het verhoogde achterdek, woonden de kapitein en de officieren. Kapitein Olfert Machielsen schreef op 10 mei 1779 aan de directie in Middelburg dat hij 90 mensen aan planters had verkocht.',
    source: 'Zeeuws Archief, archief MCC',
    question: 'Wat zegt de brief van de kapitein over hoe hij naar de mensen aan boord keek?'
  },
  {
    id: 'bovendek',
    deck: 'bovendek',
    x: 31.3,
    y: 28,
    focus: { x: 34, y: 31, scale: 2.05 },
    row: 'top',
    label: 'Bemanning',
    title: 'Bovendek – de bemanning',
    text: 'Op het bovendek werkte de bemanning: zeilen bedienen, sturen en wacht lopen. De bemanning bewaakte ook de slaafgemaakten.',
    source: 'Zeeuws Archief',
    question: 'De bemanning voer het schip én bewaakte de slaafgemaakten. Wat zegt dat over het werk aan boord?'
  },
  {
    id: 'reis',
    deck: 'alle',
    x: 44.1,
    y: 24.1,
    focus: { x: 46, y: 34, scale: 1.8 },
    row: 'top',
    label: 'De reis',
    title: 'De reis van 1778–1779',
    text: 'Op 17 augustus 1778 vertrok het schip uit de Westerschelde. Aan de West-Afrikaanse kust (nu Liberia, Ivoorkust en Ghana) werden 246 mensen gekocht. 11 van hen overleefden de oversteek niet. In Paramaribo werden 235 mensen verkocht. Op 8 september 1779 was het schip terug in Middelburg.',
    source: 'Zeeuws Archief',
    question: 'Wat vertellen de getallen 246 en 235 je, en wat vertellen ze juist niet over de mensen zelf?'
  },
  {
    id: 'aandek',
    deck: 'bovendek',
    x: 60.8,
    y: 41,
    focus: { x: 58, y: 40, scale: 2.3 },
    row: 'top',
    label: 'Aan dek',
    title: 'Overdag aan dek',
    text: 'Overdag werden groepen slaafgemaakten onder bewaking aan dek gebracht om te eten en frisse lucht te krijgen. Daarna moesten ze weer naar beneden.',
    source: 'Museumtekst bij het model',
    question: 'Waarom denk je dat de slaafgemaakten alleen onder bewaking aan dek werden gebracht?'
  },
  {
    id: 'verzet',
    deck: 'tussendek',
    x: 81.9,
    y: 51.7,
    focus: { x: 74, y: 51, scale: 2.15 },
    row: 'top',
    label: 'Verzet',
    title: 'Verzet aan boord',
    text: 'Slaafgemaakten verzetten zich tegen hun gevangenschap. Op de reis van 1780, kort nadat ze langs de kust van Sierra Leone aan boord waren gebracht, kwam een groot deel van hen in opstand. Daarna volgden nog meer opstanden.',
    source: 'Onderzoeksrapport a.s.r. (2025); SlaveVoyages',
    question: 'Wat vertelt het verzet aan boord over de mensen die gevangen werden gehouden?'
  },
  {
    id: 'tussendek',
    deck: 'tussendek',
    x: 12.2,
    y: 51.7,
    focus: { x: 22, y: 52, scale: 2.35 },
    row: 'bottom',
    label: 'Tussendek',
    title: 'Het tussendek – 1,4 meter hoog',
    text: '’s Nachts werden de slaafgemaakten opgesloten op het tussendek. Dat was maar 1,4 meter hoog, dus rechtop staan kon niet. De scheepstimmerman bouwde houten platforms langs de wanden, zodat er nog meer mensen konden liggen. Het was er donker, benauwd en onhygiënisch, en ziektes verspreidden zich snel.',
    source: 'Museumtekst bij het model; Zeeuws Archief',
    question: 'Meet in je klas 1,40 meter af. Wat valt je op?',
    figure: { value: '1,40 m', label: 'Hoogte' }
  },
  {
    id: 'scheiding',
    deck: 'tussendek',
    x: 52.3,
    y: 52.1,
    focus: { x: 52, y: 52, scale: 2.45 },
    row: 'bottom',
    label: 'Tralies',
    title: 'Schotten en tralies',
    text: 'Het tussendek was afgesloten met schotten en tralies. Volgens scheepschirurg Gallandat werden de mannen op het tussendek vastgehouden en verbleven vrouwen en kinderen apart, onder het halfdek. ’s Nachts gingen er roosters over de luiken.',
    source: 'Zeeuws Archief, project ‘De Eenigheid’',
    question: 'Waarom denk je dat het tussendek werd afgesloten met schotten en tralies?'
  },
  {
    id: 'ruim',
    deck: 'ruim',
    x: 65.6,
    y: 66,
    focus: { x: 61, y: 64, scale: 2.1 },
    row: 'bottom',
    label: 'Ruim',
    title: 'Het ruim – voorraden',
    text: 'Onderin het schip lagen vaten met drinkwater en voedsel voor de maandenlange oversteek. Op de heenreis lag hier ook de handelswaar waarmee aan de Afrikaanse kust mensen werden gekocht.',
    source: 'Zeeuws Archief',
    question: 'Met de handelswaar uit het ruim werden mensen gekocht. Wat zegt dat over hoe zij werden gezien?'
  },
  {
    id: 'schip',
    deck: 'alle',
    x: 93,
    y: 37,
    focus: { x: 79, y: 39, scale: 1.95 },
    row: 'bottom',
    label: 'Het schip',
    title: 'De Vigilantie (1778)',
    text: 'De Vigilantie werd gebouwd op de werf van de Middelburgsche Commercie Compagnie (MCC) in Middelburg. Het was een snauw: een schip met twee dwarsgetuigde masten. Het was 22,6 meter lang en 7,1 meter breed. De naam betekent ‘waakzaamheid’.',
    source: 'Zeeuws Archief',
    question: 'Het schip heette ‘waakzaamheid’. Wat vind je van die naam, nu je weet wat er aan boord gebeurde?'
  }
];

/**
 * De drie dekken.
 * - label:   naam bij de haak links van het schip (desktop)
 * - sub:     tweede regel bij die naam
 * - segment: knop in de keuzebalk op mobiel
 * - text:    korte tekst als het dek gekozen is
 * - band:    [boven, onder] in % van de hoogte van de afbeelding;
 *            dit deel blijft licht, de rest vervaagt
 */
const DECKS = {
  bovendek: {
    label: 'Bovendek',
    sub: '',
    segment: 'Boven',
    text: 'Hier werkte de bemanning en woonden de kapitein en officieren. Slaafgemaakten kwamen hier alleen onder bewaking.',
    band: [20, 45.5]
  },
  tussendek: {
    label: 'Middendek',
    sub: '(tussendek)',
    segment: 'Midden',
    text: 'Op dit lage tussendek werden de slaafgemaakten maandenlang opgesloten tijdens de oversteek.',
    band: [45.5, 57.5]
  },
  ruim: {
    label: 'Onderdek',
    sub: '(ruim)',
    segment: 'Onder',
    text: 'Onderin het schip: drinkwater, voedsel en handelswaar.',
    band: [57.5, 76]
  }
};
