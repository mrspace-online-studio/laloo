/* Laloo Team Portal: view only. Started by auth.js after sign-in.
   Reads public GitHub data for mrspace-online-studio/laloo in the browser.
   No tokens, no keys, no write calls of any kind. */
(function () {
  'use strict';

  var OWNER = 'mrspace-online-studio', REPO = 'laloo', BRANCH = 'main';
  var API = 'https://api.github.com/repos/' + OWNER + '/' + REPO + '/';
  var RAW = 'https://raw.githubusercontent.com/' + OWNER + '/' + REPO + '/' + BRANCH + '/';
  var SITE = location.origin + '/';
  var CACHE_MS = 2 * 60 * 1000;
  var usingSnapshot = false, snapshotPromise = null;

  var WORKFLOWS = {
    'Update bathrooms': {
      file: 'update.yml',
      what: 'Pulls new bathroom data from OpenStreetMap, finds addresses, scans Reddit tips and rebuilds city pages.',
      when: 'Five times a night (US Pacific evening and night).',
      hoursUtc: [3, 5, 7, 9, 11], minute: 0
    },
    'Build and deploy indexed pages': {
      file: 'indexing-pages.yml',
      what: 'Tests and builds the site, updates the sitemap, publishes laloo.org and tells search engines what changed.',
      when: 'After each data update, after code changes, and once a day.',
      hoursUtc: [8], minute: 41
    },
    'Weekly backup': {
      file: 'backup.yml',
      what: 'Makes an encrypted backup of the database every week.',
      when: 'Sundays.',
      weekday: 0, hoursUtc: [10], minute: 17
    }
  };

  /* ---------- helpers ---------- */
  function $(id) { return document.getElementById(id); }
  function el(tag, attrs, kids) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === 'text') e.textContent = attrs[k];
      else if (k === 'class') e.className = attrs[k];
      else if (k === 'style') e.style.cssText = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    (kids || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); return node; }
  function ago(iso) {
    if (!iso) return '';
    var s = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
    if (s < 0) return 'in ' + human(-s);
    return human(s) + ' ago';
  }
  function human(s) {
    if (s < 60) return s + ' sec';
    var m = Math.round(s / 60); if (m < 60) return m + ' min';
    var h = Math.round(m / 60); if (h < 48) return h + ' h';
    return Math.round(h / 24) + ' days';
  }
  function when(iso) {
    try { return new Date(iso).toLocaleString(undefined, { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }); }
    catch (e) { return iso; }
  }
  function took(r) {
    if (!r.run_started_at || !r.updated_at || r.status !== 'completed') return r.status === 'completed' ? '' : 'running';
    return human(Math.max(0, Math.round((new Date(r.updated_at) - new Date(r.run_started_at)) / 1000)));
  }
  function pill(r) {
    if (r.status !== 'completed') return el('span', { class: 'pill ' + (r.status === 'in_progress' ? 'run' : 'wait'), text: r.status === 'in_progress' ? 'Running' : 'Waiting' });
    if (r.conclusion === 'success') return el('span', { class: 'pill ok', text: 'Done' });
    if (r.conclusion === 'skipped' || r.conclusion === 'cancelled') return el('span', { class: 'pill wait', text: r.conclusion === 'skipped' ? 'Skipped' : 'Cancelled' });
    return el('span', { class: 'pill bad', text: 'Failed' });
  }
  var TRIGGERS = { schedule: 'On schedule', push: 'Code change', workflow_run: 'After data update', workflow_dispatch: 'Started by hand', pull_request: 'Check on a proposed change', dynamic: 'GitHub Pages' };

  /* Hide anything that looks like a key, token or password. */
  var SECRET_PATTERNS = [
    /sb_(?:secret|publishable)_[A-Za-z0-9_-]{8,}/g,
    /eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}/g,
    /\b(?:ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{16,}/g,
    /\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}/g,
    /\bAKIA[A-Z0-9]{12,}\b/g,
    /\bEAAA[A-Za-z0-9_-]{20,}/g,
    /\bxox[abpr]-[A-Za-z0-9-]{10,}/g,
    /-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----/g,
    /((?:password|passwd|secret|[A-Za-z_]*key|token)["']?\s*[:=]\s*["'])((?!\$\{)[^"'\n]{4,})(["'])/gi
  ];
  var HIDDEN = '\u0000HIDDEN\u0000';
  function maskSecrets(text) {
    SECRET_PATTERNS.forEach(function (re) {
      text = text.replace(re, function (m, a, b, c) { return (typeof b === 'string' && a) ? a + HIDDEN + c : HIDDEN; });
    });
    return text;
  }
  var BLOCKED_FILE = /(^|\/)(\.env[^/]*|[^/]*\.(pem|key|p12|pfx|sql)|id_rsa[^/]*|secrets?\.[a-z]+|[0-9a-f]{32}\.txt)$/i;

  function notice(msg) { var n = $('notice'); n.textContent = msg; n.hidden = !msg; }

  /* ---------- data ---------- */
  function cacheGet(k) {
    try { var v = JSON.parse(sessionStorage.getItem(k)); if (v && Date.now() - v.t < CACHE_MS) return v.d; } catch (e) {}
    return null;
  }
  function cacheSet(k, d) { try { sessionStorage.setItem(k, JSON.stringify({ t: Date.now(), d: d })); } catch (e) {} }
  function snapshot() {
    if (!snapshotPromise) snapshotPromise = fetch('snapshot.json', { credentials: 'same-origin' }).then(function (r) { return r.json(); });
    return snapshotPromise;
  }
  function fromSnapshot(path) {
    usingSnapshot = true;
    return snapshot().then(function (s) {
      $('data-source').textContent = 'Showing a saved copy from ' + when(s.taken_at) + '.';
      notice('Live data from GitHub could not be loaded right now, so this is a saved copy. Try Refresh in a few minutes.');
      if (path.indexOf('actions/runs') === 0) return { workflow_runs: s.runs };
      if (path.indexOf('actions/workflows/backup.yml/runs') === 0) return { workflow_runs: s.runs.filter(function (r) { return r.name === 'Weekly backup'; }) };
      if (path.indexOf('commits') === 0) return s.commits.map(function (c) { return { sha: c.sha, commit: { message: c.message, author: { date: c.date, name: c.author } }, author: { login: c.author } }; });
      if (path.indexOf('git/trees') === 0) return { tree: s.tree, truncated: s.tree_truncated };
      if (path.indexOf('branches') === 0) return s.branches;
      throw new Error('not in snapshot');
    });
  }
  function api(path, fresh) {
    var key = 'gh:' + path;
    if (!fresh) { var c = cacheGet(key); if (c) return Promise.resolve(c); }
    return fetch(API + path, { headers: { Accept: 'application/vnd.github+json' }, credentials: 'omit', referrerPolicy: 'no-referrer' })
      .then(function (r) { if (!r.ok) throw new Error('GitHub ' + r.status); return r.json(); })
      .then(function (d) { cacheSet(key, d); if (!usingSnapshot) $('data-source').textContent = 'Live from GitHub.'; return d; })
      .catch(function () { return fromSnapshot(path); });
  }
  function raw(path) {
    var key = 'raw:' + path, c = cacheGet(key);
    if (c != null) return Promise.resolve(c);
    var url = RAW + path.split('/').map(encodeURIComponent).join('/');
    function get(u, opts) { return fetch(u, opts).then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); }); }
    return get(url, { credentials: 'omit', referrerPolicy: 'no-referrer' })
      .catch(function () { return get('raw/' + path.split('/').map(encodeURIComponent).join('/'), { credentials: 'same-origin' }); })
      .then(function (t) { if (t.length < 400000) cacheSet(key, t); return t; });
  }

  /* ---------- tabs ---------- */
  var loaded = {};
  function show(tab) {
    if (!/^(overview|jobs|site|code|design)$/.test(tab)) tab = 'overview';
    document.querySelectorAll('.tab').forEach(function (s) { s.hidden = s.id !== 'tab-' + tab; });
    document.querySelectorAll('.tabs a').forEach(function (a) {
      if (a.dataset.tab === tab) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    if (!loaded[tab]) { loaded[tab] = true; ({ overview: loadOverview, jobs: loadJobs, site: loadSite, code: loadCode, design: loadDesign })[tab](); }
  }
  window.addEventListener('hashchange', function () { if (started) show(location.hash.slice(1)); });

  /* ---------- overview ---------- */
  function card(title, big, line, state) {
    return el('article', { class: 'card' }, [
      el('h3', { text: title }),
      state ? state : null,
      el('div', { class: 'big', text: big }),
      el('p', { text: line })
    ]);
  }
  function loadOverview() {
    Promise.all([api('actions/runs?per_page=40'), api('commits?per_page=8'), api('actions/workflows/backup.yml/runs?per_page=1')])
      .then(function (res) {
        var runs = res[0].workflow_runs || [], commits = res[1] || [], backups = (res[2] && res[2].workflow_runs) || [];
        var deploy = runs.find(function (r) { return r.name === 'Build and deploy indexed pages' && r.event !== 'pull_request'; });
        var update = runs.find(function (r) { return r.name === 'Update bathrooms'; });
        var backup = backups[0] || runs.find(function (r) { return r.name === 'Weekly backup'; });
        var cards = clear($('status-cards'));
        cards.appendChild(deploy ? card('Site', deploy.conclusion === 'success' ? 'Live' : 'Needs a look', 'Last published ' + ago(deploy.updated_at), pill(deploy)) : card('Site', 'Unknown', 'No publish found yet'));
        cards.appendChild(update ? card('Bathroom data', update.status === 'completed' ? 'Updated ' + ago(update.updated_at) : 'Updating now', 'Refreshes five times a night', pill(update)) : card('Bathroom data', 'Unknown', ''));
        cards.appendChild(backup ? card('Backup', 'Last ' + ago(backup.updated_at), 'Encrypted, every Sunday', pill(backup)) : card('Backup', 'Not seen yet', 'Runs every Sunday'));
        var c0 = commits[0];
        cards.appendChild(c0 ? card('Code', 'Changed ' + ago(c0.commit.author.date), firstLine(c0.commit.message)) : card('Code', 'Unknown', ''));
        renderCommits($('overview-commits'), commits.slice(0, 6));
      });
    loadFacts();
  }
  function firstLine(m) { return String(m || '').split('\n')[0]; }
  function renderCommits(list, commits) {
    clear(list);
    commits.forEach(function (c) {
      list.appendChild(el('li', null, [
        el('code', { text: String(c.sha).slice(0, 7) }),
        el('span', { class: 'msg', text: maskSecrets(firstLine(c.commit.message)).split(HIDDEN).join('[hidden]') }),
        el('span', { class: 'muted small', text: ago(c.commit.author.date) })
      ]));
    });
  }
  function loadFacts() {
    var facts = clear($('facts'));
    function fact(label, value) { facts.appendChild(el('div', null, [el('dt', { text: label }), el('dd', { text: value })])); }
    api('git/trees/' + BRANCH + '?recursive=1').then(function (t) {
      var files = (t.tree || []).filter(function (x) { return x.type === 'blob'; });
      var langs = ['tr', 'es', 'de', 'fr'].filter(function (l) { return files.some(function (f) { return f.path.indexOf(l + '/') === 0; }); });
      var routes = files.filter(function (f) { return /^routes\/[^/]+\/index\.html$/.test(f.path); }).length;
      var posts = files.filter(function (f) { return /^blog\/[^/]+\/index\.html$/.test(f.path); }).length;
      raw('cities.json').then(function (txt) { fact('Cities', String(JSON.parse(txt).length)); }).catch(function () {});
      fact('Languages', String(langs.length + 1));
      fact('Walking routes', String(routes));
      fact('City guides', String(posts));
      raw('sitemap.xml').then(function (x) { fact('Pages in sitemap', String((x.match(/<loc>/g) || []).length)); }).catch(function () {});
    });
  }

  /* ---------- jobs ---------- */
  function nextRun(w) {
    var now = new Date(), best = null;
    for (var d = 0; d < 8; d++) {
      w.hoursUtc.forEach(function (h) {
        var t = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + d, h, w.minute));
        if (w.weekday != null && t.getUTCDay() !== w.weekday) return;
        if (t > now && (!best || t < best)) best = t;
      });
    }
    return best;
  }
  function loadJobs(fresh) {
    api('actions/runs?per_page=30', fresh).then(function (res) {
      var runs = res.workflow_runs || [];
      var wf = clear($('workflows'));
      Object.keys(WORKFLOWS).forEach(function (name) {
        var w = WORKFLOWS[name], last = runs.find(function (r) { return r.name === name; }), next = nextRun(w);
        wf.appendChild(el('article', { class: 'card' }, [
          el('h3', { text: name }),
          last ? pill(last) : el('span', { class: 'pill wait', text: 'No recent run' }),
          el('p', { text: w.what }),
          el('p', { class: 'small', text: (last ? 'Last: ' + ago(last.updated_at) + '. ' : '') + 'Planned next: ' + (next ? when(next.toISOString()) : 'n/a') + '. ' + w.when })
        ]));
      });
      var body = clear($('runs'));
      runs.forEach(function (r) {
        body.appendChild(el('tr', null, [
          el('td', { text: r.name }), el('td', null, [pill(r)]),
          el('td', { text: when(r.run_started_at || r.created_at) }), el('td', { text: took(r) }),
          el('td', { class: 'muted', text: TRIGGERS[r.event] || r.event })
        ]));
      });
      $('jobs-updated').textContent = 'Checked ' + new Date().toLocaleTimeString() + '. GitHub sometimes starts scheduled jobs late; that is normal. This page checks again every few minutes while it is open.';
    });
  }
  $('refresh').addEventListener('click', function () { notice(''); usingSnapshot = false; loadJobs(true); });
  setInterval(function () { if (!document.hidden && !$('tab-jobs').hidden) loadJobs(true); }, 3 * 60 * 1000);

  /* ---------- site ---------- */
  var MAIN_PAGES = [
    ['', 'Map', 'The home page and live map'], ['cities/', 'Cities', 'Every city with its own page'],
    ['routes/', 'Loo Routes', 'Walking routes with every stop'], ['stories/', 'Stories', 'Tips and stories from people'],
    ['about/', 'About', 'What Laloo is, in 5 languages'], ['business.html', 'Business', 'For cafes and shops'],
    ['join/', 'Join', 'Early member sign-up'], ['tour/', 'Tour', 'The short animated intro'],
    ['tr/', 'Turkish', 'The site in Turkish'], ['es/', 'Spanish', 'The site in Spanish']
  ];
  function pageLink(path, title, sub) {
    var a = el('a', { href: SITE + path, target: '_blank', rel: 'noopener' }, [title, el('span', { text: sub })]);
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey || window.innerWidth < 860) return;
      e.preventDefault(); $('site-frame').src = SITE + path; $('frame-url').textContent = 'laloo.org/' + path;
    });
    return a;
  }
  function loadSite() {
    var fr = $('site-frame'); if (fr.getAttribute('src') === 'about:blank') fr.src = fr.getAttribute('data-src') || SITE;
    var ul = clear($('main-pages'));
    MAIN_PAGES.forEach(function (p) { ul.appendChild(el('li', null, [pageLink(p[0], p[1], p[2])])); });
    raw('cities.json').then(function (txt) {
      var cities = JSON.parse(txt).sort(function (a, b) { return a.name.localeCompare(b.name); });
      var list = $('cities');
      function draw(q) {
        clear(list);
        cities.filter(function (c) { return !q || c.name.toLowerCase().indexOf(q) >= 0; })
          .forEach(function (c) { list.appendChild(el('li', null, [pageLink(c.slug + '/', c.name, '')])); });
      }
      draw('');
      $('city-filter').addEventListener('input', function (e) { draw(e.target.value.trim().toLowerCase()); });
    }).catch(function () { $('cities').appendChild(el('li', null, [el('span', { text: 'City list could not load.' })])); });
  }

  /* ---------- code ---------- */
  var SOURCE_DIRS = /^(\.github|_notes|tools|tests|assets|tour|join|rate|hosts)\//;
  var SOURCE_EXTRA = /^(stories|routes|cities|sss|no-scrape)\/index\.html$/;
  var BINARY = /\.(png|jpe?g|gif|webp|ico|woff2?|ttf|mp3|mp4|pdf|zip)$/i;
  var IMAGE = /\.(png|jpe?g|gif|webp|svg|ico)$/i;
  var allFiles = [];
  function loadCode() {
    api('git/trees/' + BRANCH + '?recursive=1').then(function (t) {
      allFiles = (t.tree || []).filter(function (x) { return x.type === 'blob' && !BLOCKED_FILE.test(x.path); });
      drawTree('');
      $('file-filter').addEventListener('input', function (e) { drawTree(e.target.value.trim().toLowerCase()); });
    });
    api('branches?per_page=100').then(function (b) {
      var ul = clear($('branches'));
      b.forEach(function (x) { ul.appendChild(el('li', null, [el('span', { text: x.name })])); });
    });
  }
  function drawTree(q) {
    var list = clear($('file-list'));
    var groups = q
      ? [['Matches', allFiles.filter(function (f) { return f.path.toLowerCase().indexOf(q) >= 0; }).slice(0, 300)]]
      : [
          ['Main files', allFiles.filter(function (f) { return f.path.indexOf('/') < 0; })],
          ['Tools and notes', allFiles.filter(function (f) { return SOURCE_DIRS.test(f.path) || SOURCE_EXTRA.test(f.path); })],
          ['Generated pages', []]
        ];
    groups.forEach(function (g) {
      list.appendChild(el('li', { class: 'group', text: g[0] }));
      if (g[0] === 'Generated pages') {
        var gen = allFiles.length - groups[0][1].length - groups[1][1].length;
        list.appendChild(el('li', { class: 'small muted', text: gen + ' more files made by the nightly job (city pages, languages, guides). Type in the box above to find one.' }));
        return;
      }
      g[1].forEach(function (f) {
        var b = el('button', { type: 'button', title: f.path, text: f.path });
        b.addEventListener('click', function () {
          document.querySelectorAll('#file-list button[aria-current]').forEach(function (x) { x.removeAttribute('aria-current'); });
          b.setAttribute('aria-current', 'true'); openFile(f);
        });
        list.appendChild(el('li', null, [b]));
      });
    });
  }
  function openFile(f) {
    var body = clear($('file-body'));
    $('file-name').textContent = f.path;
    $('file-meta').textContent = f.size ? Math.max(1, Math.round(f.size / 1024)) + ' KB' : '';
    if (IMAGE.test(f.path)) {
      body.appendChild(el('code', null, [el('img', { src: RAW + f.path.split('/').map(encodeURIComponent).join('/'), alt: f.path, style: 'max-width:100%;max-height:520px', referrerpolicy: 'no-referrer' })]));
      return;
    }
    if (BINARY.test(f.path)) { body.appendChild(el('code', { text: 'This file is not text, so it is not shown here.' })); return; }
    body.appendChild(el('code', { text: 'Loading...' }));
    raw(f.path).then(function (txt) {
      var limit = /\.json$|\.xml$/.test(f.path) ? 400 : 4000;
      var lines = maskSecrets(txt).split('\n'), cut = lines.length > limit;
      if (cut) lines = lines.slice(0, limit);
      clear(body);
      var frag = document.createDocumentFragment();
      lines.forEach(function (line) {
        var span = el('span', { class: 'l' });
        line.split(HIDDEN).forEach(function (part, i) {
          if (i > 0) span.appendChild(el('span', { class: 'hidden-key', text: 'hidden' }));
          span.appendChild(document.createTextNode(part));
        });
        frag.appendChild(span);
      });
      body.appendChild(frag);
      if (cut) body.appendChild(el('span', { class: 'l muted', text: '... the rest of this file is long, so it is cut here. The full file is on GitHub.' }));
    }).catch(function () { clear(body).appendChild(el('code', { text: 'This file could not load. It is also on GitHub.' })); });
  }

  /* ---------- design ---------- */
  var COLORS = [
    ['Paper', '#fefef8', 'Page background'], ['Navy ink', '#10223d', 'Main text'], ['Laloo blue', '#1c4fa0', 'Links, buttons'],
    ['Green', '#1b7a3a', 'Open / good'], ['Muted', '#5f6b7d', 'Secondary text'], ['Line', '#e6e1d4', 'Borders'],
    ['Night background', '#111722', 'Dark mode'], ['Night card', '#172030', 'Dark mode cards']
  ];
  var PINS = [
    ['Public', '#1c4fa0', '#ffffff'], ['Cafe', '#82512d', '#fff8ed'], ['Business', '#805027', '#fff6e8'],
    ['Water', '#0b7286', '#f1fbfc'], ['Story / tip', '#7052a5', '#f7f4ff'], ['Closed', '#697587', '#f3f5f7']
  ];
  function swatch(name, hex, note, tint) {
    return el('div', { class: 'sw' }, [
      el('i', { style: 'background:' + hex + (tint ? ';box-shadow:inset 0 -14px 0 ' + tint : '') }),
      el('div', null, [el('b', { text: name }), el('code', { text: hex }), note ? el('span', { class: 'muted', text: ' ' + note }) : null])
    ]);
  }
  function loadDesign() {
    var s = clear($('swatches')); COLORS.forEach(function (c) { s.appendChild(swatch(c[0], c[1], c[2])); });
    var p = clear($('pins')); PINS.forEach(function (c) { p.appendChild(swatch(c[0], c[1], '', c[2])); });
    api('branches?per_page=100').then(function (b) {
      var ul = clear($('design-branches'));
      b.map(function (x) { return x.name; })
        .filter(function (n) { return /^(harita|rota|feat\/laloo-map|feat\/laloo-city|feature\/site-chat)/.test(n); })
        .forEach(function (n) { ul.appendChild(el('li', null, [el('span', { text: n })])); });
    });
  }

  var started = false;
  window.LalooPortal = { start: function () { if (started) return; started = true; show(location.hash.slice(1) || 'overview'); } };
})();
