/**
 * app.js – Algemene logica voor alle pagina's.
 *
 * Elke pagina zegt via <body> wie hij is:
 *   data-role="publiek | leerling | docent"
 *   data-page="home | inloggen | schip | quiz | voortgang |
 *              docent-inloggen | docent-home | docent-schip | docent-quiz | docent-resultaten"
 *
 * Inhoud:
 *   1. Opslag (localStorage)
 *   2. Quizgegevens (standaardvragen + modelantwoorden)
 *   3. Toegang & uitloggen
 *   4. Menu leerling
 *   5. Pagina's leerling: inloggen, schip (voortgang), quiz, voortgang
 *   6. Pagina's docent: inloggen, startscherm, quiz, resultaten
 *
 * Let op: dit is een prototype zonder server. Alles staat in localStorage
 * van deze browser; er is geen echte authenticatie.
 */
(function () {
  'use strict';

  /* ==========================================================================
     1. Opslag (localStorage)
     ========================================================================== */

  const KEYS = {
    student: 'vigilantie.leerling',      // { name }
    progress: 'vigilantie.voortgang',    // { [naam]: { bovendek, tussendek, ruim } }
    drafts: 'vigilantie.concepten',      // { [naam]: ['antwoord 1', ...] }
    submissions: 'vigilantie.inzendingen', // [{ name, date, answers: [{ question, answer }] }]
    quiz: 'vigilantie.quiz',             // { title, intro, questions: [{ id, text, answer }] }
    teacher: 'vigilantie.docent'         // { email }
  };

  const store = {
    get: function (key, fallback) {
      try {
        const raw = localStorage.getItem(key);
        return raw === null ? fallback : JSON.parse(raw);
      } catch (err) {
        return fallback;
      }
    },
    set: function (key, value) {
      try {
        localStorage.setItem(key, JSON.stringify(value));
        return true;
      } catch (err) {
        return false;
      }
    },
    remove: function (key) {
      try { localStorage.removeItem(key); } catch (err) { /* niets */ }
    }
  };

  /** Naam als sleutel: zonder spaties aan de randen, kleine letters. */
  function nameKey(name) {
    return String(name || '').trim().toLocaleLowerCase('nl-NL');
  }

  function getStudent() {
    const s = store.get(KEYS.student, null);
    return s && s.name ? s : null;
  }

  function getTeacher() {
    const t = store.get(KEYS.teacher, null);
    return t && t.email ? t : null;
  }

  function getSubmissions() {
    const list = store.get(KEYS.submissions, []);
    return Array.isArray(list) ? list : [];
  }

  function findSubmission(name) {
    const key = nameKey(name);
    return getSubmissions().find(function (s) { return nameKey(s.name) === key; }) || null;
  }

  function formatDate(iso) {
    const d = new Date(iso);
    if (isNaN(d)) return '';
    return d.toLocaleString('nl-NL', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  /** Klein hulpje om elementen te maken (tekst altijd via textContent). */
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  const $ = function (selector, scope) { return (scope || document).querySelector(selector); };
  const $$ = function (selector, scope) { return Array.from((scope || document).querySelectorAll(selector)); };

  /* ==========================================================================
     2. Quizgegevens
     ========================================================================== */

  const DEFAULT_QUIZ = {
    title: 'Leven aan boord van De Vigilantie',
    intro: 'Bekijk eerst het schip en de drie dekken. Beantwoord daarna de vragen in je eigen woorden.',
    questions: [
      {
        id: 'q1',
        text: 'Op welk dek verbleven tot slaaf gemaakte mensen?',
        answer: 'Op het tussendek (middendek), dat maar 1,4 meter hoog was. Overdag soms onder bewaking aan dek.'
      },
      {
        id: 'q2',
        text: 'Welk verschil zie je tussen het onderdek en het bovendek?',
        answer: 'In het ruim (onderdek) lagen voorraden zoals water, voedsel en handelswaar. Op het bovendek werkte de bemanning, met licht en frisse lucht.'
      },
      {
        id: 'q3',
        text: 'Wat vertellen de ruimtes over het leven aan boord?',
        answer: 'Tot slaaf gemaakte mensen hadden bijna geen ruimte en zaten in het donker opgesloten. De bemanning en de kapitein hadden veel meer ruimte. Mensen werden behandeld als lading.'
      }
    ]
  };

  /** Huidige quiz: aangepaste versie van de docent, anders de standaard. */
  function getQuiz() {
    const saved = store.get(KEYS.quiz, null);
    if (saved && Array.isArray(saved.questions) && saved.questions.length) return saved;
    return JSON.parse(JSON.stringify(DEFAULT_QUIZ));
  }

  /* ==========================================================================
     3. Toegang & uitloggen
     ========================================================================== */

  const body = document.body;
  const role = body.dataset.role;
  const page = body.dataset.page;
  const editMode = new URLSearchParams(window.location.search).has('edit');

  // Niet ingelogd? Terug naar het juiste inlogscherm (niet in ?edit-modus).
  if (!editMode) {
    if (role === 'leerling' && !getStudent()) {
      window.location.replace('inloggen.html');
      return;
    }
    if (role === 'docent' && !getTeacher()) {
      window.location.replace('docent-inloggen.html');
      return;
    }
  }

  $$('[data-logout]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      store.remove(role === 'docent' ? KEYS.teacher : KEYS.student);
      window.location.href = 'index.html';
    });
  });

  const student = getStudent();
  $$('[data-student-name]').forEach(function (node) {
    if (student) node.textContent = student.name;
  });

  const teacher = getTeacher();
  $$('[data-teacher-email]').forEach(function (node) {
    if (teacher) node.textContent = teacher.email;
  });

  /* ==========================================================================
     4. Menu (leerling en docent): menuknop op een smal scherm
     ========================================================================== */

  (function initMenu() {
    const toggle = $('.menu-toggle');
    const nav = toggle ? document.getElementById(toggle.getAttribute('aria-controls')) : null;
    if (!toggle || !nav) return;

    const label = $('.sr-only', toggle);

    function setOpen(open) {
      toggle.setAttribute('aria-expanded', String(open));
      nav.classList.toggle('is-open', open);
      if (label) label.textContent = open ? 'Menu sluiten' : 'Menu openen';
    }

    toggle.addEventListener('click', function () {
      setOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('is-open')) {
        setOpen(false);
        toggle.focus();
      }
    });

    document.addEventListener('click', function (e) {
      if (nav.classList.contains('is-open') && !nav.contains(e.target) && !toggle.contains(e.target)) {
        setOpen(false);
      }
    });

    // Breed scherm (vanaf 64em, zie style.css): menu staat altijd in de header.
    window.matchMedia('(min-width: 64em)').addEventListener('change', function () { setOpen(false); });
  })();

  /* ==========================================================================
     5. Pagina's leerling
     ========================================================================== */

  /* --- Inloggen: alleen een naam --- */
  function initStudentLogin() {
    const form = $('[data-login-form]');
    if (!form) return;
    const input = form.elements.naam;
    const error = $('.form-error', form);

    const current = getStudent();
    if (current) input.value = current.name;

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      const name = input.value.trim().replace(/\s+/g, ' ');
      if (!name) {
        error.textContent = 'Vul je naam in om verder te gaan.';
        error.hidden = false;
        input.setAttribute('aria-invalid', 'true');
        input.focus();
        return;
      }
      store.set(KEYS.student, { name: name });
      window.location.href = 'schip.html';
    });

    input.addEventListener('input', function () {
      error.hidden = true;
      input.removeAttribute('aria-invalid');
    });
  }

  /* --- Schip: bijhouden welke dekken een leerling heeft bekeken --- */
  function initProgressTracking() {
    document.addEventListener('ship:deckchange', function (e) {
      const deck = e.detail && e.detail.deck;
      if (!student || !deck || deck === 'alle') return;
      const all = store.get(KEYS.progress, {});
      const key = nameKey(student.name);
      all[key] = Object.assign({}, all[key]);
      all[key][deck] = true;
      store.set(KEYS.progress, all);
    });
  }

  /* --- Quiz: open vragen + Inleveren --- */
  function initQuiz() {
    const form = $('[data-quiz-form]');
    if (!form || !student) return;

    const quiz = getQuiz();
    const list = $('[data-quiz-questions]', form);
    const error = $('[data-quiz-error]', form);
    const notice = $('[data-quiz-notice]');
    const key = nameKey(student.name);

    $('[data-quiz-title]').textContent = quiz.title;
    $('[data-quiz-intro]').textContent = quiz.intro;

    // Eerder ingeleverd? Dan antwoorden tonen. Een concept gaat voor.
    const existing = findSubmission(student.name);
    const drafts = store.get(KEYS.drafts, {});
    const draft = Array.isArray(drafts[key]) ? drafts[key] : null;

    const fields = quiz.questions.map(function (q, i) {
      const item = el('li', 'quiz__item');
      const id = 'antwoord-' + (i + 1);

      const label = el('label', 'quiz__label');
      label.htmlFor = id;
      // Zichtbaar nummer is decoratief; een schermlezer hoort "Vraag 1: …".
      const num = el('span', 'quiz__num', String(i + 1).padStart(2, '0'));
      num.setAttribute('aria-hidden', 'true');
      const text = el('span');
      text.append(el('span', 'sr-only', 'Vraag ' + (i + 1) + ': '), document.createTextNode(q.text));
      label.append(num, text);

      const area = el('textarea');
      area.id = id;
      area.name = id;
      area.rows = 4;
      area.placeholder = 'Typ hier je antwoord…';

      if (draft && typeof draft[i] === 'string') {
        area.value = draft[i];
      } else if (existing && existing.answers[i]) {
        area.value = existing.answers[i].answer;
      }

      item.append(label, area);
      list.appendChild(item);
      return area;
    });

    if (existing) {
      showNotice('Je hebt deze quiz ingeleverd op ' + formatDate(existing.date) + '. Je kunt je antwoorden aanpassen en opnieuw inleveren.', false);
    }

    // Concept bewaren tijdens het typen.
    form.addEventListener('input', function (e) {
      if (e.target.tagName !== 'TEXTAREA') return;
      e.target.removeAttribute('aria-invalid');
      error.hidden = true;
      const all = store.get(KEYS.drafts, {});
      all[key] = fields.map(function (f) { return f.value; });
      store.set(KEYS.drafts, all);
    });

    form.addEventListener('submit', function (e) {
      e.preventDefault();

      const empty = fields.filter(function (f) { return !f.value.trim(); });
      fields.forEach(function (f) {
        if (f.value.trim()) f.removeAttribute('aria-invalid');
        else f.setAttribute('aria-invalid', 'true');
      });

      if (empty.length) {
        error.textContent = empty.length === 1
          ? 'Eén vraag is nog leeg. Vul alle vragen in voordat je inlevert.'
          : empty.length + ' vragen zijn nog leeg. Vul alle vragen in voordat je inlevert.';
        error.hidden = false;
        empty[0].focus();
        return;
      }

      const submission = {
        name: student.name,
        date: new Date().toISOString(),
        answers: quiz.questions.map(function (q, i) {
          return { question: q.text, answer: fields[i].value.trim() };
        })
      };

      // Eén inzending per naam: een nieuwe versie vervangt de oude.
      const others = getSubmissions().filter(function (s) { return nameKey(s.name) !== key; });
      others.push(submission);
      store.set(KEYS.submissions, others);

      const all = store.get(KEYS.drafts, {});
      delete all[key];
      store.set(KEYS.drafts, all);

      showNotice('Je antwoorden zijn ingeleverd. Je docent kan ze nu bekijken.', true);
    });

    function showNotice(message, focus) {
      notice.textContent = '';
      notice.append(el('p', '', message));
      const p = el('p');
      const link = el('a', '', 'Bekijk je voortgang');
      link.href = 'voortgang.html';
      p.appendChild(link);
      notice.appendChild(p);
      notice.hidden = false;
      if (focus) {
        notice.focus();
        notice.scrollIntoView({ block: 'center' });
      }
    }
  }

  /* --- Mijn Voortgang --- */
  function initProgress() {
    const list = $('[data-progress-list]');
    if (!list || !student) return;

    const progress = store.get(KEYS.progress, {})[nameKey(student.name)] || {};
    const submission = findSubmission(student.name);

    const items = [
      { label: 'Bovendek', done: !!progress.bovendek },
      { label: 'Middendek', done: !!progress.tussendek },
      { label: 'Onderdek', done: !!progress.ruim },
      { label: 'Quiz ingeleverd', done: !!submission, quiz: true }
    ];

    items.forEach(function (item) {
      const li = el('li', 'progress-item' + (item.done ? ' is-done' : ''));
      const icon = el('span', 'progress-icon', item.done ? '✓' : '');
      icon.setAttribute('aria-hidden', 'true');

      const state = el('span', 'progress-state');
      if (item.quiz) {
        state.textContent = item.done ? 'Ja' : 'Nee';
        if (item.done) state.appendChild(el('small', '', formatDate(submission.date)));
      } else {
        state.textContent = item.done ? 'Bekeken' : 'Nog niet bekeken';
      }

      li.append(icon, el('span', 'progress-label', item.label), state);
      list.appendChild(li);
    });

    const done = items.filter(function (i) { return i.done; }).length;
    $('[data-progress-text]').textContent = 'Je hebt ' + done + ' van de ' + items.length + ' onderdelen afgerond.';
    const bar = $('[data-progress-bar]');
    requestAnimationFrame(function () { bar.style.width = (done / items.length * 100) + '%'; });
  }

  /* ==========================================================================
     6. Pagina's docent
     ========================================================================== */

  /* --- Inloggen docent (nep: geen echte controle) --- */
  function initTeacherLogin() {
    const form = $('[data-teacher-login]');
    if (!form) return;
    const email = form.elements.email;
    const password = form.elements.wachtwoord;
    const error = $('.form-error', form);

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      const problems = [];
      const emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim());

      email.setAttribute('aria-invalid', String(!emailOk));
      password.setAttribute('aria-invalid', String(!password.value));
      if (!emailOk) problems.push('een geldig e-mailadres');
      if (!password.value) problems.push('een wachtwoord');

      if (problems.length) {
        error.textContent = 'Vul ' + problems.join(' en ') + ' in.';
        error.hidden = false;
        (emailOk ? password : email).focus();
        return;
      }

      // Alleen het e-mailadres bewaren, nooit het wachtwoord.
      store.set(KEYS.teacher, { email: email.value.trim() });
      window.location.href = 'docent.html';
    });

    form.addEventListener('input', function (e) {
      e.target.removeAttribute('aria-invalid');
      error.hidden = true;
    });
  }

  /* --- Startscherm docent: aantal inzendingen op de kaart --- */
  function initTeacherHome() {
    const count = $('[data-submission-count]');
    if (!count) return;
    const n = getSubmissions().length;
    count.textContent = n === 1 ? '1 inzending' : n + ' inzendingen';
  }

  /* --- Quiz & Antwoorden --- */
  function initTeacherQuiz() {
    const list = $('[data-question-list]');
    if (!list) return;

    const status = $('[data-status]');
    const toggleBtn = $('[data-toggle-answers]');
    const editDialog = $('#dialog-opdracht');
    const addDialog = $('#dialog-vraag');
    let showAnswers = false;
    let statusTimer = null;

    function say(message) {
      status.textContent = message;
      clearTimeout(statusTimer);
      statusTimer = setTimeout(function () { status.textContent = ''; }, 5000);
    }

    function render() {
      const quiz = getQuiz();
      $('[data-quiz-title]').textContent = quiz.title;
      $('[data-quiz-intro]').textContent = quiz.intro;

      list.textContent = '';
      quiz.questions.forEach(function (q, i) {
        const li = el('li', 'card question');
        li.append(el('p', 'question__num', 'Vraag ' + (i + 1)), el('p', 'question__text', q.text));

        const answer = el('div', 'question__answer' + (q.answer ? '' : ' is-empty'));
        answer.append(el('p', 'question__answer-label', 'Modelantwoord'), el('p', '', q.answer || 'Nog geen modelantwoord.'));
        answer.hidden = !showAnswers;
        li.appendChild(answer);

        list.appendChild(li);
      });
    }

    // Juiste antwoorden tonen / verbergen.
    toggleBtn.addEventListener('click', function () {
      showAnswers = !showAnswers;
      toggleBtn.setAttribute('aria-pressed', String(showAnswers));
      $$('.question__answer', list).forEach(function (a) { a.hidden = !showAnswers; });
    });

    // Dialogen sluiten: knop Annuleren of klik op de achtergrond.
    [editDialog, addDialog].forEach(function (dialog) {
      $$('[data-close-dialog]', dialog).forEach(function (btn) {
        btn.addEventListener('click', function () { dialog.close(); });
      });
      dialog.addEventListener('click', function (e) {
        if (e.target === dialog) dialog.close();
      });
    });

    /* Opdracht aanpassen: titel, instructie, vragen en modelantwoorden. */
    const editForm = $('form', editDialog);
    const editFields = $('[data-edit-questions]', editForm);
    const editError = $('.form-error', editForm);
    let draft = null; // werkkopie zolang de dialoog open is

    function readEditFields() {
      $$('.dialog__fieldset', editFields).forEach(function (set, i) {
        draft.questions[i].text = set.querySelector('[data-field="text"]').value;
        draft.questions[i].answer = set.querySelector('[data-field="answer"]').value;
      });
    }

    function renderEditFields() {
      editFields.textContent = '';
      draft.questions.forEach(function (q, i) {
        const set = el('fieldset', 'dialog__fieldset');
        set.appendChild(el('legend', '', 'Vraag ' + (i + 1)));

        const qField = el('div', 'field');
        const qLabel = el('label', '', 'Vraag');
        qLabel.htmlFor = 'edit-q-' + i;
        const qInput = el('textarea');
        qInput.id = 'edit-q-' + i;
        qInput.rows = 2;
        qInput.dataset.field = 'text';
        qInput.value = q.text;
        qField.append(qLabel, qInput);

        const aField = el('div', 'field');
        const aLabel = el('label', '', 'Modelantwoord');
        aLabel.htmlFor = 'edit-a-' + i;
        const aInput = el('textarea');
        aInput.id = 'edit-a-' + i;
        aInput.rows = 3;
        aInput.dataset.field = 'answer';
        aInput.value = q.answer || '';
        aField.append(aLabel, aInput);

        set.append(qField, aField);

        if (draft.questions.length > 1) {
          const remove = el('button', 'btn-link dialog__remove', 'Vraag ' + (i + 1) + ' verwijderen');
          remove.type = 'button';
          remove.addEventListener('click', function () {
            readEditFields();
            draft.questions.splice(i, 1);
            renderEditFields();
          });
          set.appendChild(remove);
        }

        editFields.appendChild(set);
      });
    }

    $('[data-open-edit]').addEventListener('click', function () {
      draft = getQuiz();
      editForm.elements.title.value = draft.title;
      editForm.elements.intro.value = draft.intro;
      editError.hidden = true;
      renderEditFields();
      editDialog.showModal();
    });

    editForm.addEventListener('submit', function (e) {
      e.preventDefault();
      readEditFields();
      draft.title = editForm.elements.title.value.trim();
      draft.intro = editForm.elements.intro.value.trim();
      draft.questions.forEach(function (q) {
        q.text = q.text.trim();
        q.answer = q.answer.trim();
      });

      if (!draft.title || draft.questions.some(function (q) { return !q.text; })) {
        editError.textContent = 'Geef de opdracht een titel en vul bij elke vraag de vraagtekst in.';
        editError.hidden = false;
        return;
      }

      store.set(KEYS.quiz, draft);
      editDialog.close();
      render();
      say('De opdracht is opgeslagen. Leerlingen zien de nieuwe versie in de quiz.');
    });

    $('[data-reset-quiz]').addEventListener('click', function () {
      if (!window.confirm('De standaardopdracht met de drie vragen terugzetten? Je aanpassingen gaan verloren.')) return;
      store.remove(KEYS.quiz);
      editDialog.close();
      render();
      say('De standaardopdracht is teruggezet.');
    });

    /* Vraag toevoegen. */
    const addForm = $('form', addDialog);
    const addError = $('.form-error', addForm);

    $('[data-open-add]').addEventListener('click', function () {
      addForm.reset();
      addError.hidden = true;
      addDialog.showModal();
    });

    addForm.addEventListener('submit', function (e) {
      e.preventDefault();
      const text = addForm.elements.vraag.value.trim();
      const answer = addForm.elements.modelantwoord.value.trim();

      if (!text) {
        addError.textContent = 'Vul de vraag in.';
        addError.hidden = false;
        addForm.elements.vraag.focus();
        return;
      }

      const quiz = getQuiz();
      quiz.questions.push({ id: 'q' + Date.now(), text: text, answer: answer });
      store.set(KEYS.quiz, quiz);
      addDialog.close();
      render();
      say('Vraag ' + quiz.questions.length + ' is toegevoegd.');
    });

    render();
  }

  /* --- Resultaten: tabel met ingeleverde antwoorden --- */
  function initResults() {
    const table = $('[data-results-table]');
    if (!table) return;

    const head = $('thead', table);
    const tbody = $('tbody', table);
    const wrap = $('[data-results-wrap]');
    const empty = $('[data-results-empty]');
    const count = $('[data-results-count]');
    const clearBtn = $('[data-clear-results]');

    function render() {
      const submissions = getSubmissions().slice().sort(function (a, b) {
        return new Date(b.date) - new Date(a.date);
      });
      const quiz = getQuiz();

      count.textContent = submissions.length === 1 ? '1 inzending' : submissions.length + ' inzendingen';
      wrap.hidden = submissions.length === 0;
      empty.hidden = submissions.length > 0;
      clearBtn.hidden = submissions.length === 0;

      // Aantal vraagkolommen: minstens het aantal vragen in de huidige quiz.
      const columns = submissions.reduce(function (max, s) {
        return Math.max(max, s.answers.length);
      }, quiz.questions.length);

      head.textContent = '';
      const headRow = el('tr');
      ['Naam', 'Datum'].forEach(function (t) {
        const th = el('th', '', t);
        th.scope = 'col';
        headRow.appendChild(th);
      });
      for (let i = 0; i < columns; i++) {
        const th = el('th', '', 'Vraag ' + (i + 1));
        th.scope = 'col';
        const qText = quiz.questions[i] ? quiz.questions[i].text : '';
        if (qText) th.appendChild(el('small', '', qText));
        headRow.appendChild(th);
      }
      head.appendChild(headRow);

      tbody.textContent = '';
      submissions.forEach(function (s) {
        const tr = el('tr');
        const name = el('th', '', s.name);
        name.scope = 'row';
        const date = el('td', 'date', formatDate(s.date));
        date.dataset.label = 'Datum';
        tr.append(name, date);
        for (let i = 0; i < columns; i++) {
          const a = s.answers[i];
          const td = el('td', 'answer', a ? a.answer : '–');
          td.dataset.label = 'Vraag ' + (i + 1); // kop per antwoord op een smal scherm
          if (a && a.question) td.title = a.question;
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
      });
    }

    clearBtn.addEventListener('click', function () {
      if (!window.confirm('Alle ingeleverde antwoorden wissen? Dit kan niet ongedaan worden gemaakt.')) return;
      store.remove(KEYS.submissions);
      render();
    });

    // Leerling levert in een ander tabblad in: tabel direct bijwerken.
    window.addEventListener('storage', function (e) {
      if (e.key === KEYS.submissions || e.key === KEYS.quiz) render();
    });

    render();
  }

  /* ==========================================================================
     Start: de juiste functie per pagina
     ========================================================================== */

  const pages = {
    'inloggen': initStudentLogin,
    'schip': initProgressTracking,
    'quiz': initQuiz,
    'voortgang': initProgress,
    'docent-inloggen': initTeacherLogin,
    'docent-home': initTeacherHome,
    'docent-quiz': initTeacherQuiz,
    'docent-resultaten': initResults
  };

  if (pages[page]) pages[page]();
})();
