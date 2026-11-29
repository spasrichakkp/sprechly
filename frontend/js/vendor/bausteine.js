/* @ds-bundle: {"format":4,"namespace":"Bausteine","components":[{"name":"Brick"},{"name":"Coupling"},{"name":"Baseplate"},{"name":"ChunkCard"},{"name":"BrickTray"}]} */
(function () {
  'use strict';
  var SVGNS = 'http://www.w3.org/2000/svg';
  // Geometry mirrors the brick-* tokens: coupling depth 10, height 18, stud height 5, stud width 14 (10 on sm), corner 3.
  var DIM = { cw: 10, ch: 18, sh: 5, sw: 14, swSm: 10, r: 3, drop: 4 };

  var FAMILIES = {
    verb: { name: 'Verb', tag: 'VERB' },
    nomen: { name: 'Nomen', tag: 'NOMEN' },
    konnektor: { name: 'Konnektor', tag: 'KONNEKTOR' },
    angabe: { name: 'Angabe', tag: 'ANGABE' },
    redemittel: { name: 'Redemittel', tag: 'REDEMITTEL' }
  };
  var FAMILY_ORDER = ['verb', 'nomen', 'konnektor', 'angabe', 'redemittel'];
  var CASES = {
    N: { name: 'Nominativ', tag: 'NOM', question: 'Wer? Was?', hint: 'der · die · das · die', shape: 'flat' },
    A: { name: 'Akkusativ', tag: 'AKK', question: 'Wen? Was?', hint: 'den · die · das · die', shape: 'square' },
    D: { name: 'Dativ', tag: 'DAT', question: 'Wem?', hint: 'dem · der · dem · den', shape: 'round' },
    G: { name: 'Genitiv', tag: 'GEN', question: 'Wessen?', hint: 'des · der · des · der', shape: 'point' },
    S: { name: 'Nebensatz', tag: 'SATZ', question: '…, dass / ob / weil …', hint: 'Verb ans Ende', shape: 'step' }
  };
  var ORDER = { end: 'Verb ans Ende', invert: 'Verb danach', zero: 'Position 0' };
  var MASTERY = { 'new': 'new', learning: 'learning', known: 'known', automatic: 'automatic' };
  var MASTERY_ORDER = ['automatic', 'known', 'learning', 'new'];

  // ---------- helpers ----------
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function svgEl(tag, cls) {
    var n = document.createElementNS(SVGNS, tag);
    if (cls) n.setAttribute('class', cls);
    return n;
  }
  function arr(v) { return v == null ? [] : (Array.isArray(v) ? v : [v]); }
  function f(n) { return Math.round(n * 10) / 10; }
  function pt(x, y) { return f(x) + ' ' + f(y); }
  function countWords(t) {
    var n = String(t || '').replace(/[…,.;:!?]/g, ' ').split(/\s+/).filter(Boolean).length;
    return Math.max(1, Math.min(8, n));
  }

  // Notch cut into the right edge, path travelling downward at x.
  function notch(x, cy, k) {
    var h = DIM.ch / 2, d = DIM.cw, s = '';
    if (k === 'A') s = ' L' + pt(x, cy - h) + ' L' + pt(x - d, cy - h) + ' L' + pt(x - d, cy + h) + ' L' + pt(x, cy + h);
    else if (k === 'D') s = ' L' + pt(x, cy - h) + ' A' + h + ' ' + h + ' 0 0 0 ' + pt(x, cy + h);
    else if (k === 'G') s = ' L' + pt(x, cy - h) + ' L' + pt(x - d, cy) + ' L' + pt(x, cy + h);
    else if (k === 'S') s = ' L' + pt(x, cy - h) + ' L' + pt(x - d / 2, cy - h) + ' L' + pt(x - d / 2, cy - h / 2) + ' L' + pt(x - d, cy - h / 2) + ' L' + pt(x - d, cy + h / 2) + ' L' + pt(x - d / 2, cy + h / 2) + ' L' + pt(x - d / 2, cy + h) + ' L' + pt(x, cy + h);
    return s;
  }
  // Tab sticking out of the left edge, path travelling upward at x. Same outline as the notch, so they nest.
  function tab(x, cy, k) {
    var h = DIM.ch / 2, d = DIM.cw, s = '';
    if (k === 'A') s = ' L' + pt(x, cy + h) + ' L' + pt(x - d, cy + h) + ' L' + pt(x - d, cy - h) + ' L' + pt(x, cy - h);
    else if (k === 'D') s = ' L' + pt(x, cy + h) + ' A' + h + ' ' + h + ' 0 0 1 ' + pt(x, cy - h);
    else if (k === 'G') s = ' L' + pt(x, cy + h) + ' L' + pt(x - d, cy) + ' L' + pt(x, cy - h);
    else if (k === 'S') s = ' L' + pt(x, cy + h) + ' L' + pt(x - d / 2, cy + h) + ' L' + pt(x - d / 2, cy + h / 2) + ' L' + pt(x - d, cy + h / 2) + ' L' + pt(x - d, cy - h / 2) + ' L' + pt(x - d / 2, cy - h / 2) + ' L' + pt(x - d / 2, cy - h) + ' L' + pt(x, cy - h);
    return s;
  }

  // Outline of one brick: body w×h placed at (ox, oy), studs on top, optional notch (right) and tab (left).
  function geometry(w, h, o) {
    o = o || {};
    var ox = o.ox != null ? o.ox : DIM.cw, oy = o.oy != null ? o.oy : DIM.sh;
    var x0 = ox, y0 = oy, x1 = ox + w, y1 = oy + h, r = DIM.r, cy = oy + h / 2, sh = DIM.sh;
    var sw = o.sw || DIM.sw;
    var n = o.studs || 0;
    var maxN = Math.max(1, Math.floor((w - 2 * r - 4) / (sw + 6)));
    if (n > maxN) n = maxN;
    var d = 'M' + pt(x0 + r, y0), shine = '';
    for (var i = 0; i < n; i++) {
      var cx = x0 + w * (i + 0.5) / n, a = cx - sw / 2, b = cx + sw / 2;
      d += ' L' + pt(a, y0) + ' L' + pt(a, y0 - sh + 1.5) + ' Q' + pt(a, y0 - sh) + ' ' + pt(a + 1.5, y0 - sh) +
        ' L' + pt(b - 1.5, y0 - sh) + ' Q' + pt(b, y0 - sh) + ' ' + pt(b, y0 - sh + 1.5) + ' L' + pt(b, y0);
      shine += 'M' + pt(a + 1.5, y0 - sh + 1) + ' h' + f(sw - 3) + ' v' + f(sh - 1.5) + ' h' + f(-(sw - 3)) + ' Z ';
    }
    d += ' L' + pt(x1 - r, y0) + ' Q' + pt(x1, y0) + ' ' + pt(x1, y0 + r);
    if (o.notch && CASES[o.notch] && o.notch !== 'N') d += notch(x1, cy, o.notch);
    d += ' L' + pt(x1, y1 - r) + ' Q' + pt(x1, y1) + ' ' + pt(x1 - r, y1);
    d += ' L' + pt(x0 + r, y1) + ' Q' + pt(x0, y1) + ' ' + pt(x0, y1 - r);
    if (o.tab && CASES[o.tab] && o.tab !== 'N') d += tab(x0, cy, o.tab);
    d += ' L' + pt(x0, y0 + r) + ' Q' + pt(x0, y0) + ' ' + pt(x0 + r, y0) + ' Z';
    var seam = '';
    if (o.part) {
      var m = /^(\d+)\s*\/\s*(\d+)$/.exec(String(o.part));
      if (m) {
        var idx = +m[1], tot = +m[2];
        if (idx < tot) seam += 'M' + pt(x1 - 5, y0 + 6) + ' L' + pt(x1 - 5, y1 - 6) + ' ';
        if (idx > 1) seam += 'M' + pt(x0 + 5, y0 + 6) + ' L' + pt(x0 + 5, y1 - 6) + ' ';
      }
    }
    return { d: d, shine: shine, seam: seam };
  }

  function labelFor(p, fam, needs) {
    var parts = [FAMILIES[fam].tag];
    if (p.part) parts.push(p.part);
    if (p.fills && CASES[p.fills]) parts.push(CASES[p.fills].tag);
    needs.forEach(function (k) {
      if (!CASES[k]) return;
      if (k === 'S' && p.order) return;
      parts.push('+' + CASES[k].tag);
    });
    if (p.order && ORDER[p.order]) parts.push(ORDER[p.order]);
    return parts.join(' · ');
  }

  function ariaFor(p, fam, needs, mastery) {
    var s = (p.text || '') + '. ' + FAMILIES[fam].name;
    if (p.part) s += ', part ' + p.part;
    if (p.fills && CASES[p.fills]) s += ', fills ' + CASES[p.fills].name;
    if (needs.length) s += ', needs ' + needs.map(function (k) { return CASES[k] ? CASES[k].name : k; }).join(' and ');
    if (p.order && ORDER[p.order]) s += ', ' + ORDER[p.order];
    s += '. ' + mastery + '.';
    return s;
  }

  var ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(function (entries) {
    entries.forEach(function (e) { var b = e.target.__bsBrick; if (b) b(); });
  }) : null;

  // ---------- Brick ----------
  function Brick(props) {
    var p = props || {};
    var fam = FAMILIES[p.family] ? p.family : 'verb';
    var mastery = MASTERY[p.mastery] ? p.mastery : 'known';
    var needs = arr(p.needs).filter(function (k) { return CASES[k]; });
    var size = p.size === 'sm' ? 'sm' : 'md';
    var couplings = p.couplings !== false;
    var node = el(p.onClick ? 'button' : 'span', 'bs-brick' + (p.className ? ' ' + p.className : ''));
    if (p.onClick) { node.type = 'button'; node.addEventListener('click', p.onClick); }
    else node.setAttribute('role', 'img');
    node.dataset.family = fam;
    node.dataset.mastery = mastery;
    node.dataset.size = size;
    if (couplings && needs.length && needs[0] !== 'N') node.dataset.notch = needs[0];
    if (couplings && p.fills && p.fills !== 'N') node.dataset.tab = p.fills;
    if (p.part) node.dataset.part = p.part;
    node.setAttribute('aria-label', ariaFor(p, fam, needs, mastery));

    var svg = svgEl('svg', 'bs-shape');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var body = svgEl('path', 'bs-body'), shine = svgEl('path', 'bs-shine'), seam = svgEl('path', 'bs-seam');
    svg.appendChild(body); svg.appendChild(shine); svg.appendChild(seam);

    var face = el('span', 'bs-face');
    face.setAttribute('aria-hidden', 'true');
    if (size === 'md' && p.showLabel !== false) face.appendChild(el('span', 'bs-label', labelFor(p, fam, needs)));
    var t = el('span', 'bs-text', p.text || '');
    t.lang = 'de';
    face.appendChild(t);
    node.appendChild(svg);
    node.appendChild(face);

    var studs = p.studs != null ? p.studs : countWords(p.text);
    function draw() {
      var w = face.offsetWidth, h = face.offsetHeight;
      if (!w || !h) return;
      var W = w + DIM.cw, H = h + DIM.sh + DIM.drop;
      svg.setAttribute('width', W);
      svg.setAttribute('height', H);
      svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
      var g = geometry(w, h, {
        studs: studs, sw: size === 'sm' ? DIM.swSm : DIM.sw,
        notch: couplings ? needs[0] : null, tab: couplings ? p.fills : null, part: p.part
      });
      body.setAttribute('d', g.d);
      shine.setAttribute('d', g.shine || 'M0 0');
      seam.setAttribute('d', g.seam || 'M0 0');
    }
    face.__bsBrick = draw;
    if (ro) ro.observe(face);
    if (typeof requestAnimationFrame !== 'undefined') requestAnimationFrame(draw);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
    node.redraw = draw;
    return node;
  }

  // A row of bricks; a brick whose tab matches the previous brick's notch is drawn coupled (touching).
  // Coupled bricks are wrapped together in a .bs-pair so a line break never separates a tab from its notch.
  function BrickRow(list, opts) {
    var row = el('span', 'bs-row' + (opts && opts.className ? ' ' + opts.className : ''));
    var prevNeed = null, prevBrick = null, unit = null;
    arr(list).forEach(function (item) {
      var b = item instanceof Node ? item : Brick(item);
      var fills = item instanceof Node ? b.dataset.tab : item.fills;
      if (prevBrick && prevNeed && fills && fills === prevNeed) {
        b.classList.add('bs-coupled');
        if (!unit || !unit.classList.contains('bs-pair')) {
          var pair = el('span', 'bs-pair');
          row.replaceChild(pair, prevBrick);
          pair.appendChild(prevBrick);
          unit = pair;
        }
        unit.appendChild(b);
      } else {
        row.appendChild(b);
        unit = b;
      }
      prevBrick = b;
      prevNeed = item instanceof Node ? b.dataset.notch : (arr(item.needs)[0] || null);
    });
    return row;
  }

  // ---------- Coupling ----------
  function Coupling(props) {
    var p = props || {};
    var k = CASES[p.kase] ? p.kase : 'A';
    var c = CASES[k];
    var node = el('span', 'bs-coupling');
    node.dataset.case = k;
    var w = 34, h = 28, gap = p.apart === false ? 0 : 8;
    var W = DIM.cw + w + gap + w + 2, H = h + DIM.sh + DIM.drop;
    var svg = svgEl('svg', 'bs-coupling-glyph');
    svg.setAttribute('width', W); svg.setAttribute('height', H);
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('aria-hidden', 'true');
    var need = svgEl('path', 'bs-glyph-need');
    need.setAttribute('d', geometry(w, h, { studs: 1, sw: 10, notch: k }).d);
    var fill = svgEl('path', 'bs-glyph-fill');
    fill.setAttribute('d', geometry(w, h, { studs: 1, sw: 10, tab: k, ox: DIM.cw + w + gap }).d);
    svg.appendChild(need); svg.appendChild(fill);
    node.appendChild(svg);
    if (p.showText !== false) {
      var txt = el('span', 'bs-coupling-text');
      txt.appendChild(el('span', 'bs-coupling-name', c.name));
      [c.question, c.hint].forEach(function (line) {
        var meta = el('span', 'bs-coupling-meta', line);
        meta.lang = 'de';
        txt.appendChild(meta);
      });
      node.appendChild(txt);
    } else {
      node.setAttribute('role', 'img');
      node.setAttribute('aria-label', c.name + ' coupling');
    }
    return node;
  }

  // ---------- Baseplate ----------
  var FIELDS = {
    main: [
      { key: 'vf', name: 'Vorfeld', rule: 'genau 1 Baustein' },
      { key: 'lk', name: 'Verb ①', rule: 'Position 2', bracket: true },
      { key: 'mf', name: 'Mittelfeld', rule: 'Ergänzungen und Angaben' },
      { key: 'rk', name: 'Verb ②', rule: 'Rest des Verbs', bracket: true },
      { key: 'nf', name: 'Nachfeld', rule: 'optional' }
    ],
    question: [
      { key: 'vf', name: 'Vorfeld', rule: 'bleibt leer' },
      { key: 'lk', name: 'Verb ①', rule: 'Position 1', bracket: true },
      { key: 'mf', name: 'Mittelfeld', rule: 'Ergänzungen und Angaben' },
      { key: 'rk', name: 'Verb ②', rule: 'Rest des Verbs', bracket: true },
      { key: 'nf', name: 'Nachfeld', rule: 'optional' }
    ],
    sub: [
      { key: 'vf', name: 'Vorfeld', rule: 'gibt es nicht', off: true },
      { key: 'lk', name: 'Konnektor', rule: 'dass, weil, obwohl', bracket: true },
      { key: 'mf', name: 'Mittelfeld', rule: 'Ergänzungen und Angaben' },
      { key: 'rk', name: 'Verb', rule: 'ganzes Verb', bracket: true },
      { key: 'nf', name: 'Nachfeld', rule: 'optional' }
    ]
  };
  var KIND_NAME = { main: 'Hauptsatz · Verb auf Position 2', question: 'Ja/Nein-Frage · Verb auf Position 1', sub: 'Nebensatz · Verb am Ende' };

  function Baseplate(props) {
    var p = props || {};
    var kind = FIELDS[p.kind] ? p.kind : 'main';
    var fig = el('figure', 'bs-plate');
    fig.dataset.kind = kind;
    if (p.sentence || p.gloss || p.showKind !== false) {
      var cap = el('figcaption', 'bs-plate-caption');
      if (p.showKind !== false) cap.appendChild(el('span', 'bs-plate-kind', p.kindLabel || KIND_NAME[kind]));
      if (p.sentence) { var s = el('span', 'bs-plate-sentence', p.sentence); s.lang = 'de'; cap.appendChild(s); }
      if (p.gloss) cap.appendChild(el('span', 'bs-plate-gloss', p.gloss));
      fig.appendChild(cap);
    }
    var grid = el('div', 'bs-plate-grid');
    var fields = p.fields || {};
    FIELDS[kind].forEach(function (def) {
      var cell = el('div', 'bs-field' + (def.bracket ? ' bs-field-bracket' : ''));
      cell.dataset.field = def.key;
      if (def.off) cell.dataset.off = '';
      var head = el('div', 'bs-field-head');
      head.appendChild(el('span', 'bs-field-name', def.name));
      head.appendChild(el('span', 'bs-field-rule', def.rule));
      cell.appendChild(head);
      var slot = el('div', 'bs-field-slot');
      var list = arr(fields[def.key]);
      if (list.length) slot.appendChild(BrickRow(list));
      else if (!def.off) slot.appendChild(el('span', 'bs-empty', 'leer'));
      cell.appendChild(slot);
      grid.appendChild(cell);
    });
    var k = el('div', 'bs-klammer');
    k.setAttribute('aria-hidden', 'true');
    k.appendChild(el('span', 'bs-klammer-line'));
    k.appendChild(el('span', 'bs-klammer-label', 'Satzklammer'));
    grid.appendChild(k);
    fig.appendChild(grid);
    return fig;
  }

  // ---------- ChunkCard ----------
  function marked(text, fam) {
    var frag = document.createDocumentFragment();
    String(text || '').split(/(\[\[[^\]]+\]\])/).forEach(function (seg) {
      if (!seg) return;
      var m = /^\[\[([^\]]+)\]\]$/.exec(seg);
      if (m) { var mk = el('mark', 'bs-mark', m[1]); mk.dataset.family = fam; frag.appendChild(mk); }
      else frag.appendChild(document.createTextNode(seg));
    });
    return frag;
  }

  function ChunkCard(props) {
    var p = props || {};
    var c = p.chunk || {};
    var fam = FAMILIES[c.family] ? c.family : 'verb';
    var card = el('article', 'bs-card');
    card.dataset.family = fam;
    var top = el('div', 'bs-card-top');
    top.appendChild(Brick({ text: c.text, family: fam, needs: c.needs, fills: c.fills, order: c.order, mastery: c.mastery, part: c.part }));
    if (c.level || c.register) {
      var tags = el('div', 'bs-card-tags');
      if (c.level) tags.appendChild(el('span', 'bs-pill', c.level));
      if (c.register) tags.appendChild(el('span', 'bs-pill', c.register));
      top.appendChild(tags);
    }
    card.appendChild(top);
    if (c.gloss) card.appendChild(el('p', 'bs-card-gloss', c.gloss));
    if (c.example) {
      var ex = el('p', 'bs-card-example');
      ex.lang = 'de';
      ex.appendChild(marked(c.example, fam));
      card.appendChild(ex);
      if (c.exampleGloss) card.appendChild(el('p', 'bs-card-example-gloss', c.exampleGloss));
    }
    var meta = el('dl', 'bs-card-meta');
    [['Status', c.mastery || 'known'], ['Next review', c.due], ['Said unprompted', c.spoken != null ? c.spoken + '×' : null], ['Set', c.setName || c.set]].forEach(function (pair) {
      if (pair[1] == null || pair[1] === '') return;
      var d = el('div');
      d.appendChild(el('dt', null, pair[0]));
      d.appendChild(el('dd', null, String(pair[1])));
      meta.appendChild(d);
    });
    card.appendChild(meta);
    var actions = el('div', 'bs-card-actions');
    var speak = el('button', 'bs-btn bs-btn-primary', p.speakLabel || 'Say it');
    speak.type = 'button';
    if (p.onSpeak) speak.addEventListener('click', function () { p.onSpeak(c); });
    var listen = el('button', 'bs-btn', p.listenLabel || 'Listen');
    listen.type = 'button';
    if (p.onListen) listen.addEventListener('click', function () { p.onListen(c); });
    actions.appendChild(speak); actions.appendChild(listen);
    card.appendChild(actions);
    return card;
  }

  // ---------- BrickTray ----------
  function BrickTray(props) {
    var p = props || {};
    var chunks = arr(p.chunks);
    var tray = el('section', 'bs-tray');
    var counts = { automatic: 0, known: 0, learning: 0, 'new': 0 };
    chunks.forEach(function (c) { var m = MASTERY[c.mastery] ? c.mastery : 'known'; counts[m]++; });
    var solid = counts.automatic + counts.known;

    var head = el('header', 'bs-tray-head');
    var titles = el('div', 'bs-tray-titles');
    if (p.title) titles.appendChild(el('h3', 'bs-tray-title', p.title));
    if (p.subtitle) titles.appendChild(el('p', 'bs-tray-sub', p.subtitle));
    head.appendChild(titles);
    var score = el('p', 'bs-tray-score');
    score.appendChild(el('strong', null, String(solid)));
    score.appendChild(document.createTextNode(' of ' + chunks.length + ' known'));
    head.appendChild(score);
    tray.appendChild(head);

    var bar = el('div', 'bs-tray-bar');
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', MASTERY_ORDER.map(function (m) { return counts[m] + ' ' + m; }).join(', '));
    MASTERY_ORDER.forEach(function (m) {
      if (!counts[m]) return;
      var seg = el('span', 'bs-tray-seg');
      seg.dataset.mastery = m;
      seg.style.flexGrow = counts[m];
      bar.appendChild(seg);
    });
    tray.appendChild(bar);

    var legend = el('ul', 'bs-tray-legend');
    MASTERY_ORDER.forEach(function (m) {
      var li = el('li');
      var sw = el('span', 'bs-tray-swatch'); sw.dataset.mastery = m;
      li.appendChild(sw);
      li.appendChild(document.createTextNode(m + ' ' + counts[m]));
      legend.appendChild(li);
    });
    tray.appendChild(legend);

    var bins = el('div', 'bs-tray-bins');
    FAMILY_ORDER.forEach(function (fam) {
      var list = chunks.filter(function (c) { return (FAMILIES[c.family] ? c.family : 'verb') === fam; });
      if (!list.length) return;
      list.sort(function (a, b) { return MASTERY_ORDER.indexOf(a.mastery) - MASTERY_ORDER.indexOf(b.mastery); });
      var bin = el('div', 'bs-bin');
      bin.dataset.family = fam;
      var bh = el('div', 'bs-bin-head');
      bh.appendChild(el('span', 'bs-bin-name', FAMILIES[fam].name));
      bh.appendChild(el('span', 'bs-bin-count', String(list.length)));
      bin.appendChild(bh);
      var wrap = el('div', 'bs-bin-bricks');
      list.forEach(function (c) {
        wrap.appendChild(Brick({ text: c.text, family: fam, needs: c.needs, fills: c.fills, order: c.order, mastery: c.mastery, size: 'sm', onClick: p.onSelect ? function () { p.onSelect(c); } : null }));
      });
      bin.appendChild(wrap);
      bins.appendChild(bin);
    });
    tray.appendChild(bins);
    return tray;
  }

  var api = {
    Brick: Brick, BrickRow: BrickRow, Coupling: Coupling, Baseplate: Baseplate, ChunkCard: ChunkCard, BrickTray: BrickTray,
    FAMILIES: FAMILIES, CASES: CASES, ORDER: ORDER, geometry: geometry
  };
  window.Bausteine = window.Bausteine || {};
  for (var key in api) window.Bausteine[key] = api[key];
})();
