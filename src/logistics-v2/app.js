/* Customer portal v1: one page that adapts to the selected customer's segment.
   Charts are Qlik objects (qlik-embed). Tiles, tables and the parcel history are read from the
   same engine session through the qlik-embed ref API, so the locked customer applies everywhere. */
(function () {
  'use strict';
  var C = window.PORTAL_CONFIG, M = C.measures;
  var doc = null, customers = [], current = null, view = 'home', billingRows = [], invoices = [], lineCache = {}, openLines = {};
  var $ = function (id) { return document.getElementById(id); };

  // ---------- formatting ----------
  var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var DOW = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
  function qDate(n) { return (n == null || isNaN(n)) ? null : new Date(Math.round((n - 25569) * 86400000)); }
  function dShort(d) { return d ? d.getUTCDate() + ' ' + MON[d.getUTCMonth()] : ''; }
  function dLong(d) { return d ? d.getUTCDate() + ' ' + MON[d.getUTCMonth()] + ' ' + d.getUTCFullYear() : ''; }
  function dTime(d) { if (!d) return ''; var h = d.getUTCHours(), m = d.getUTCMinutes(); return DOW[d.getUTCDay()] + ' ' + dShort(d) + ', ' + (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m; }
  function gbp(v) { if (isNaN(v)) v = 0; v = Math.round(v * 100) / 100; if (v === 0) v = 0; return (v < 0 ? '-' : '') + '£' + Math.abs(v || 0).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function pct(v, dp) { return (v == null || isNaN(v)) ? '-' : (v * 100).toFixed(dp == null ? 1 : dp) + '%'; }
  function int(v) { return (v == null || isNaN(v)) ? '-' : Math.round(v).toLocaleString('en-GB'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function setText(id, t) { $(id).textContent = t; }

  // ---------- engine helpers ----------
  function meas(m) {
    return typeof m === 'string' ? { qDef: { qDef: m } } : { qLibraryId: m.lib, qDef: {} };
  }
  // Run a straight hypercube and return rows of cells ({qText, qNum}).
  function cube(dims, measures, opts) {
    opts = opts || {};
    var width = dims.length + measures.length;
    var def = {
      qInfo: { qType: 'portal-cube' },
      qHyperCubeDef: {
        qDimensions: dims.map(function (f) { return { qDef: { qFieldDefs: [f] }, qNullSuppression: true }; }),
        qMeasures: measures.map(meas),
        qSuppressZero: !!opts.suppressZero,
        qInitialDataFetch: [{ qTop: opts.top || 0, qLeft: 0, qWidth: width, qHeight: Math.min(opts.rows || 500, Math.floor(10000 / width)) }]
      }
    };
    if (opts.sortExpr) {
      def.qHyperCubeDef.qDimensions[0].qDef.qSortCriterias = [{ qSortByExpression: opts.sortDir || -1, qExpression: { qv: opts.sortExpr } }];
    }
    // Pages after the first are fetched explicitly with getHyperCubeData, because the engine
    // does not reliably honour qTop in qInitialDataFetch.
    var top = opts.top || 0, fetch = def.qHyperCubeDef.qInitialDataFetch[0];
    if (top) def.qHyperCubeDef.qInitialDataFetch = [];
    return doc.createSessionObject(def).then(function (obj) {
      return obj.getLayout().then(function (layout) {
        var pageP = top ? obj.getHyperCubeData('/qHyperCubeDef', [fetch]) : Promise.resolve(layout.qHyperCube.qDataPages);
        return pageP.then(function (pages) { return { layout: layout, pages: pages }; });
      }).then(function (res) {
        var layout = res.layout;
        var id = layout.qInfo.qId;
        doc.destroySessionObject(id).catch(function () {});
        var page = res.pages && res.pages[0];
        var rows = (page ? page.qMatrix : []).map(function (row) {
          return row.map(function (c) { return { qText: c.qText, qNum: typeof c.qNum === 'number' ? c.qNum : NaN }; });
        });
        return { rows: rows, total: layout.qHyperCube.qSize.qcy };
      });
    });
  }
  function kpis(measures) { return cube([], measures).then(function (r) { return r.rows[0] || []; }); }

  // ---------- qlik-embed elements ----------
  function mountCharts() {
    document.querySelectorAll('.qe').forEach(function (slot) {
      var el = document.createElement('qlik-embed');
      el.setAttribute('ui', 'analytics/chart');
      el.setAttribute('app-id', C.appId);
      el.setAttribute('object-id', C.objects[slot.getAttribute('data-obj')]);
      if (slot.id === 'anchorSlot') el.id = 'anchor';
      slot.appendChild(el);
    });
  }
  function connect() {
    return customElements.whenDefined('qlik-embed').then(function () {
      var el = $('anchor');
      var tries = 0;
      return (function attempt() {
        return Promise.resolve().then(function () { return el.getRefApi(); })
          .then(function (ref) { return ref.getDoc(); })
          .catch(function (e) {
            if (++tries > 20) throw e;
            return new Promise(function (r) { setTimeout(r, 500); }).then(attempt);
          });
      })();
    });
  }

  // ---------- customers ----------
  var SEG = {
    SMB: { name: 'Small business', bg: '#dbf1d7', key: 'smb', tabs: [['home', 'My parcels'], ['claims', 'Claims'], ['billing', 'Account & billing']] },
    ENT_ANALYTICS: { name: 'Enterprise analytics', bg: '#d5ecfa', key: 'ent', tabs: [['home', 'Performance'], ['track', 'Track parcels'], ['claims', 'Claims'], ['billing', 'Account & billing']] },
    ENT_INTEGRATION: { name: 'Enterprise integration', bg: '#f2eff1', key: 'int', tabs: [['home', 'Data feeds'], ['claims', 'Claims'], ['billing', 'Account & billing']] }
  };
  // A page can set window.PORTAL_LAYOUT = { smb: [[view, label], ...], ent: [...], int: [...] } to use its own tabs.
  if (window.PORTAL_LAYOUT) Object.keys(SEG).forEach(function (k) { var t = window.PORTAL_LAYOUT[SEG[k].key]; if (t) SEG[k].tabs = t; });
  var subOf = {};
  function loadCustomers() {
    return cube(['Account Number', 'Customer Name', 'Segment Code', 'Segment (Sorted)'], [
      "Only({1<[Is Admin]={'Yes'}>} [User Name])",
      "Only({1<[Is Admin]={'Yes'}>} [Job Title])",
      'Only({1} [Tenancy Model])',
      'Only({1} [Billing Frequency])',
      'Only({1} [Payment Terms (Days)])',
      'Only({1} [Industry])',
      'Count({1} DISTINCT [Collection Site])',
      'Only({1} [SLA Target %])'
    ]).then(function (r) {
      customers = r.rows.map(function (x) {
        return { id: x[0].qText, name: x[1].qText, seg: x[2].qText, order: x[3].qNum, user: x[4].qText, title: x[5].qText,
          tenancy: x[6].qText, billing: x[7].qText, terms: x[8].qNum, industry: x[9].qText, sites: x[10].qNum, sla: x[11].qNum };
      }).sort(function (a, b) { return a.order - b.order || a.id.localeCompare(b.id); });
      // Section Access: the signed-in user sees only its own account. Fall back to config.js if the row is missing.
      if (!customers.length && C.accounts) customers = C.accounts.map(function (x) { return Object.assign({ order: 0 }, x); });

    });
  }

  function selectCustomer(id) {
    var c = customers.filter(function (x) { return x.id === id; })[0];
    if (!c) { location.replace('launcher.html' + location.search); return Promise.resolve(); }
    var seg = SEG[c.seg] || SEG.SMB;
    current = c; view = seg.tabs[0][0]; subOf = {};
    setText('customer', c.id + ' · ' + c.name);
    history.replaceState(null, '', '#' + c.id);
    var pill = $('segPill'); pill.hidden = false; pill.textContent = seg.name; pill.style.background = seg.bg;
    setText('userName', c.user || '');
    setText('userRole', (c.title || '') + ' · ' + (/shared/i.test(c.tenancy) ? 'Shared tenant' : 'Dedicated tenant'));
    setText('custName', c.name);
    setText('custSub', [seg.name, c.industry, c.sites + (c.sites === 1 ? ' site' : ' sites'), (c.billing || '').toLowerCase() + ' billing'].filter(Boolean).join(' · '));
    status('Loading ' + c.name + '…');
    return doc.unlockAll()
      .then(function () { return doc.clearAll(false); })
      .then(function () { return doc.getField(C.customerField); })
      .then(function (f) { return f.selectValues([{ qText: c.id }], false, false).then(function () { return f.lock(); }); })
      .then(function () { renderTabs(); updateAppLink(); return refresh(); })
      .then(function () { status(null); })
      .catch(function (e) { status('Could not load this customer: ' + (e && e.message || e), true); console.error(e); });
  }

  function renderTabs() {
    var seg = SEG[current.seg] || SEG.SMB;
    $('tabs').innerHTML = seg.tabs.map(function (t) {
      return '<button type="button" role="tab" data-tab="' + t[0] + '" aria-selected="' + (t[0] === view) + '">' + esc(t[1]) + '</button>';
    }).join('');
    var key = seg.key + '-' + view;
    document.querySelectorAll('.view').forEach(function (v) {
      v.classList.toggle('on', v.getAttribute('data-views').split(' ').indexOf(key) >= 0);
    });
    renderSubs();
    layoutSplit();
    if (view === 'explore') mountExplore();
    window.dispatchEvent(new Event('resize'));
  }
  // Explore tab: Qlik sheets embedded with the same anonymous access and the same engine session, so the
  // account selected above applies. Section Access already limits the data to the signed-in account.
  // Above the sheet: buttons for the app's sheets, and Qlik's selection bar (back, forward, clear, current selections).
  var exploreSheet = null, guardOn = false;
  function mountExplore() {
    var slot = $('exploreSlot'); if (!slot || !current) return;
    if (slot.firstChild) return;
    var seg = (SEG[current.seg] || SEG.SMB).key, sheets = C.appSheets || {};
    exploreSheet = exploreSheet || sheets[seg] || sheets.all || '';
    var selBox = $('exploreSel');
    if (selBox && !selBox.firstChild) {
      var sel = document.createElement('qlik-embed');
      sel.setAttribute('ui', 'analytics/selections');
      sel.setAttribute('app-id', C.appId);
      selBox.appendChild(sel);
    }
    showSheet(exploreSheet);
    loadSheetList();
    guardAccount();
  }
  function showSheet(id) {
    var slot = $('exploreSlot'); if (!slot) return;
    exploreSheet = id;
    slot.innerHTML = '';
    var el = document.createElement('qlik-embed');
    el.setAttribute('ui', C.exploreUi || 'analytics/sheet');
    el.setAttribute('app-id', C.appId);
    if (id) el.setAttribute('sheet-id', id);
    slot.appendChild(el);
    document.querySelectorAll('#exploreNav [data-sheet]').forEach(function (b) { b.setAttribute('aria-current', String(b.getAttribute('data-sheet') === id)); });
  }
  // Sheets the visitor can open (published sheets), in the app's order. config.js hideSheets lists ids to leave out.
  function loadSheetList() {
    var nav = $('exploreNav'); if (!nav || nav.firstChild) return;
    var hide = C.hideSheets || [];
    doc.createSessionObject({ qInfo: { qType: 'portal-sheets' }, qAppObjectListDef: { qType: 'sheet', qData: { title: '/qMetaDef/title', rank: '/rank' } } })
      .then(function (obj) { return obj.getLayout().then(function (l) { doc.destroySessionObject(l.qInfo.qId).catch(function () {}); return l; }); })
      .then(function (l) {
        var items = (l.qAppObjectList && l.qAppObjectList.qItems || []).filter(function (it) { return hide.indexOf(it.qInfo.qId) < 0; })
          .map(function (it) { return { id: it.qInfo.qId, title: (it.qData && it.qData.title) || (it.qMeta && it.qMeta.title) || 'Sheet', rank: Number(it.qData && it.qData.rank) || 0 }; })
          .sort(function (a, b) { return a.rank - b.rank || (a.title > b.title ? 1 : -1); });
        if (items.length < 2) { nav.hidden = true; return; }
        if (!items.some(function (x) { return x.id === exploreSheet; })) showSheet(items[0].id);
        nav.innerHTML = items.map(function (x) {
          return '<button type="button" data-sheet="' + esc(x.id) + '" aria-current="' + (x.id === exploreSheet) + '">' + esc(x.title) + '</button>';
        }).join('');
        nav.hidden = false;
      }).catch(function (e) { nav.hidden = true; console.warn('Could not list sheets:', e && e.message || e); });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('#exploreNav [data-sheet]'); if (b && b.getAttribute('data-sheet') !== exploreSheet) showSheet(b.getAttribute('data-sheet'));
  });
  // The selection bar lets a visitor unlock or clear fields. If the account is no longer the only selected,
  // locked value, put it back. (Demo only: Section Access is what would stop this for real.)
  function guardAccount() {
    if (guardOn) return; guardOn = true;
    doc.createSessionObject({ qInfo: { qType: 'portal-cursel' }, qSelectionObjectDef: {} }).then(function (obj) {
      var busy = false;
      function check() {
        if (busy || !current) return;
        obj.getLayout().then(function (l) {
          var s = (l.qSelectionObject && l.qSelectionObject.qSelections || []).filter(function (x) { return x.qField === C.customerField; })[0];
          var ok = s && s.qLocked && s.qSelectedCount === 1 && (s.qSelected === current.id || (s.qSelectedFieldSelectionInfo || []).some(function (v) { return v.qName === current.id; }));
          if (ok) return;
          busy = true;
          return doc.getField(C.customerField)
            .then(function (f) { return f.unlock().then(function () { return f.selectValues([{ qText: current.id }], false, false); }).then(function () { return f.lock(); }); })
            .then(function () { busy = false; }, function (e) { busy = false; console.warn(e); });
        }).catch(function () {});
      }
      if (typeof obj.on === 'function') obj.on('changed', check);
      setInterval(check, 3000);
    }).catch(function (e) { console.warn('Account guard not running:', e && e.message || e); });
  }
  // The history side panel needs about 1120px beside the results table. Below that it is hidden and History opens a pop-up.
  var SPLIT_MIN = 1120;
  function splitStacked() { var sp = document.querySelector('#trackCard .split'); return !sp || sp.clientWidth < SPLIT_MIN; }
  function layoutSplit() {
    var sp = document.querySelector('#trackCard .split'); if (!sp || !sp.clientWidth) return;
    sp.classList.toggle('stacked', sp.clientWidth < SPLIT_MIN);
  }
  window.addEventListener('resize', function () { clearTimeout(layoutSplit.t); layoutSplit.t = setTimeout(layoutSplit, 150); });
  // Sub-options: a page can split a view into parts marked data-sub="id" data-sublabel="Label", listed in #subnav.
  function renderSubs() {
    var nav = $('subnav'); if (!nav) return;
    var parts = [], seen = {};
    document.querySelectorAll('.view.on[data-sub], .view.on [data-sub]').forEach(function (el) {
      var id = el.getAttribute('data-sub');
      if (!seen[id]) { seen[id] = 1; parts.push([id, el.getAttribute('data-sublabel') || id]); }
    });
    var cur = subOf[view];
    if (!seen[cur]) cur = subOf[view] = parts.length ? parts[0][0] : null;
    nav.hidden = parts.length < 2;
    document.body.classList.toggle('has-subs', parts.length > 1);
    nav.innerHTML = parts.map(function (p) {
      return '<button type="button" data-sub-go="' + esc(p[0]) + '" aria-current="' + (p[0] === cur) + '">' + esc(p[1]) + '</button>';
    }).join('');
    document.querySelectorAll('[data-sub]').forEach(function (el) { el.classList.toggle('sub-off', el.getAttribute('data-sub') !== cur); });
  }
  function goSub(id) { if (subOf[view] !== id) { subOf[view] = id; renderSubs(); layoutSplit(); window.dispatchEvent(new Event('resize')); } }
  function viewHas(id) {
    var el = $(id); if (!el) return false;
    var key = (SEG[current.seg] || SEG.SMB).key + '-';
    for (var v = el.closest('[data-views]'); v; v = v.parentElement && v.parentElement.closest('[data-views]')) {
      if (v.getAttribute('data-views').split(' ').some(function (k) { return k.indexOf(key) === 0; })) return true;
    }
    return false;
  }
  // Show the tab and sub-option that hold an element.
  function reveal(el) {
    var key = (SEG[current.seg] || SEG.SMB).key + '-';
    var v = el.closest('.view');
    if (v) {
      var tok = v.getAttribute('data-views').split(' ').filter(function (k) { return k.indexOf(key) === 0; })[0];
      if (tok) goView(tok.slice(key.length));
    }
    var sub = el.closest('[data-sub]');
    if (sub) goSub(sub.getAttribute('data-sub'));
  }

  function status(msg, bad) {
    var s = $('status'); s.hidden = !msg; s.textContent = msg || ''; s.className = 'notice' + (bad ? ' bad' : '');
  }

  // ---------- data per view ----------
  function refresh() {
    var seg = (SEG[current.seg] || SEG.SMB).key;
    var jobs = [loadFreshness(), loadInsight(), loadBilling(), loadClaims()];
    if (seg === 'smb') jobs.push(loadSmb());
    if (seg === 'ent') jobs.push(loadEnt());
    if (seg === 'int' && viewHas('intTiles')) jobs.push(loadInt());
    if (viewHas('trackCard')) jobs.push(search());
    clearHistory();
    return Promise.all(jobs);
  }

  function loadFreshness() {
    return kpis([{ lib: M.dataCompleteTo }]).then(function (r) {
      setText('freshness', 'Data complete to ' + (r[0] ? r[0].qText : '-') + ' · Showing ' + current.id + ' only');
    });
  }

  // Daily AI summary (written by Claude through Qlik Automate, loaded into the app's insights table).
  // Only the logged-in account's latest summary is shown: the account field is locked, and rows for any
  // other account are dropped here as well. The panel stays hidden if the app has no summary fields or rows yet.
  var F = C.insightFields || { account: C.customerField, date: 'Insight Date', head: 'Insight Headline', text: 'Insight Summary' };
  function loadInsight() {
    var box = $('insight'), btn = $('insightBtn'); if (!box || !btn) return Promise.resolve();
    showInsight(false); btn.hidden = true;
    return cube([F.account, F.date, F.head, F.text], [], { rows: 400 }).then(function (r) {
      var mine = r.rows.filter(function (row) { return row[0].qText === current.id && row[2].qText; });
      if (!mine.length) return;
      mine.sort(function (a, b) {
        var x = a[1].qNum, y = b[1].qNum;
        return !isNaN(x) && !isNaN(y) ? y - x : (b[1].qText > a[1].qText ? 1 : -1);
      });
      var row = mine[0];
      setText('insightHead', row[2].qText);
      setText('insightDate', '· ' + row[1].qText);
      $('insightBody').innerHTML = insightHtml(row[3].qText);
      btn.hidden = false;
    }).catch(function (e) { console.warn('No AI summary for this account:', e && e.message || e); });
  }
  // The summary text is split into sections: a line "## Heading" starts a section, "- " lines are bullets.
  // Sections with no text are skipped. Text with no headings (older rows) is shown as one bullet per sentence.
  var ICON = {
    delivery: '<path d="M3 7h11v9H3zM14 10h4l3 3v3h-7"/><circle cx="7" cy="17.5" r="1.5"/><circle cx="17" cy="17.5" r="1.5"/>',
    volume: '<path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/>',
    attention: '<path d="M12 3l9.5 17h-19z"/><path d="M12 10v4M12 17h.01"/>',
    claims: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
    billing: '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M7 15h4"/>',
    feeds: '<path d="M4 12a8 8 0 0 1 8-8M4 12a8 8 0 0 0 8 8M12 4a8 8 0 0 1 0 16"/>',
    glance: '<circle cx="12" cy="12" r="9"/><path d="M12 8v4l3 2"/>',
    other: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>'
  };
  function secKind(h) {
    h = h.toLowerCase();
    return /deliver|on-time|on time/.test(h) ? 'delivery' : /volume|shipment/.test(h) ? 'volume' : /attention|problem/.test(h) ? 'attention'
      : /claim/.test(h) ? 'claims' : /bill|invoice|balance/.test(h) ? 'billing' : /feed/.test(h) ? 'feeds' : /glance|summary/.test(h) ? 'glance' : 'other';
  }
  // A small status label, read from the wording of the section.
  function secChip(kind, text) {
    var t = text.toLowerCase();
    if (kind === 'delivery') {
      if (/\bbelow\b|\bmissed\b|\bunder\b/.test(t)) return ['Below target', 'bad'];
      if (/\bmet\b|\bmeets\b|\babove\b|\bahead of\b|\bon target\b/.test(t)) return ['On target', 'ok'];
    }
    if (kind === 'billing') {
      if (/no unpaid|none of (this|it) is overdue|nothing is overdue|no overdue/.test(t)) return ['Nothing overdue', 'ok'];
      if (/overdue/.test(t)) return ['Overdue', 'warn'];
    }
    if (kind === 'volume') {
      var m = /\b(up|down)\s+(\d+(?:\.\d+)?)%/.exec(t);
      if (m) return [(m[1] === 'up' ? '▲ ' : '▼ ') + m[2] + '%', 'info'];
    }
    return null;
  }
  function insightHtml(text) {
    var secs = [], cur = null;
    String(text || '').replace(/\\n/g, '\n').split(/\r?\n/).forEach(function (line) {
      var t = line.trim(); if (!t) return;
      var h = /^#{1,6}\s+(.*)$/.exec(t);
      if (h) { cur = { head: h[1].replace(/\*\*/g, '').trim(), lines: [] }; secs.push(cur); return; }
      if (!cur) { cur = { head: '', lines: [] }; secs.push(cur); }
      cur.lines.push(t);
    });
    // Older rows: one block of text. Show one bullet per sentence so it is easier to scan.
    if (secs.length === 1 && !secs[0].head) {
      var sentences = secs[0].lines.join(' ').split(/([.!?])\s+(?=[A-Z£\d])/).reduce(function (acc, part, i) { if (i % 2) acc[acc.length - 1] += part; else acc.push(part); return acc; }, []);
      secs[0].lines = sentences.map(function (x) { return '- ' + x.trim(); }).filter(function (x) { return x.length > 2; });
    }
    return secs.map(function (sec) {
      var out = '', list = [], all = sec.lines.join(' ');
      function flush() { if (list.length) { out += '<ul>' + list.map(function (li) { return '<li>' + inl(li) + '</li>'; }).join('') + '</ul>'; list = []; } }
      sec.lines.forEach(function (l) {
        var b = /^[-*•]\s+(.*)$/.exec(l);
        if (b) list.push(b[1]); else { flush(); out += '<p>' + inl(l) + '</p>'; }
      });
      flush();
      if (!out) return '';
      var kind = sec.head ? secKind(sec.head) : 'glance', chip = sec.head ? secChip(kind, all) : null;
      return '<section class="insight-sec k-' + kind + '">' +
        '<span class="insight-ico" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + ICON[kind] + '</svg></span>' +
        '<div class="insight-txt">' + (sec.head ? '<h3>' + esc(sec.head) + (chip ? ' <span class="ichip ' + chip[1] + '">' + esc(chip[0]) + '</span>' : '') + '</h3>' : '') + out + '</div></section>';
    }).join('');
  }
  // Text only (never HTML). Figures are made bold so they stand out: percentages, money, and counts of things.
  function inl(t) {
    return esc(t)
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/(£\s?[\d,]+(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?%|\b\d[\d,]*(?=\s+(?:of your\s+)?(?:shipments?|parcels?|open claims?|claims?|invoices?)\b))/g, '<b class="fig">$1</b>');
  }
  function showInsight(on) {
    var box = $('insight'), btn = $('insightBtn'); if (!box) return;
    box.hidden = !on; if (btn) { btn.setAttribute('aria-expanded', String(!!on)); btn.classList.toggle('on', !!on); }
  }
  // Qlik Answers assistant: runs as the signed-in account's Qlik user, so Section Access limits what it can answer.
  function showAssist(on) {
    var box = $('assist'), btn = $('askBtn'); if (!box) return;
    if (on) {
      showInsight(false);
      var slot = $('assistSlot');
      if (!slot.firstChild) {
        var el = document.createElement('qlik-embed');
        el.setAttribute('ui', 'ai/agentic-assistant');
        el.setAttribute('assistant-id', C.assistantId);
        el.setAttribute('appearance', 'qlik-light');
        slot.appendChild(el);
        widenAssistant(el);
      }
    }
    box.hidden = !on; if (btn) { btn.setAttribute('aria-expanded', String(!!on)); btn.classList.toggle('on', !!on); }
  }
  // Qlik draws the assistant as a centred column of about 480px. qlik-embed has no width setting, so this
  // looks through the assistant's elements (including open shadow roots) and lifts any narrow max-width or
  // fixed width on the column. If the column is inside an iframe or a closed shadow root it cannot be reached,
  // and the console says so.
  function widenAssistant(root) {
    if (C.assistantWidth === 'fit') return;
    var tries = 0, report = { iframes: 0, shadow: false, changed: [], narrow: [] }, slot = root.parentElement;
    function label(n) { return n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + (typeof n.className === 'string' && n.className ? '.' + n.className.trim().split(/\s+/).slice(0, 3).join('.') : ''); }
    function walk(node, depth) {
      if (!node || depth > 80) return;
      if (node.shadowRoot) { report.shadow = true; kids(node.shadowRoot, depth + 1); }
      if (node.nodeType === 1 && node !== root) {
        if (node.tagName === 'IFRAME') { report.iframes++; node.style.setProperty('width', '100%', 'important'); return; }
        var cs = getComputedStyle(node), mw = parseFloat(cs.maxWidth), w = node.getBoundingClientRect().width;
        var room = slot.clientWidth;
        // Any block between 300px and 900px that is clearly narrower than the space it sits in.
        if (w >= 300 && w < 900 && room > w + 120 && w < room * 0.8) {
          if (report.narrow.length < 12 && report.narrow.indexOf(label(node)) < 0) report.narrow.push(label(node) + ' ' + Math.round(w) + 'px (max-width ' + cs.maxWidth + ', width ' + cs.width + ', flex ' + cs.flex + ')');
          node.style.setProperty('max-width', 'none', 'important');
          node.style.setProperty('width', '100%', 'important');
          node.style.setProperty('flex', '1 1 auto', 'important');
          if (report.changed.indexOf(label(node)) < 0) report.changed.push(label(node));
        } else if (cs.maxWidth.indexOf('px') > 0 && mw >= 300 && mw < 900) {
          node.style.setProperty('max-width', 'none', 'important');
          if (report.changed.indexOf(label(node)) < 0) report.changed.push(label(node));
        }
      }
      kids(node, depth + 1);
    }
    function kids(n, d) { for (var c = n.firstElementChild; c; c = c.nextElementSibling) walk(c, d); }
    (function again() {
      if (!document.body.contains(root)) return;
      if (slot.clientWidth) walk(root, 0);
      if (++tries < 24) setTimeout(again, 750);
      else console.info('Assistant width: widened ' + report.changed.length + ' element(s), ' + report.iframes + ' iframe(s), ' + (report.shadow ? 'open shadow root found' : 'no open shadow root') +
        '. Narrow blocks seen: ' + (report.narrow.join(' | ') || 'none'));
    })();
  }
  if ($('askBtn') && C.assistantId) {
    $('askBtn').hidden = false;
    if (C.assistantWidth === 'fit') $('assist').classList.add('fit');
    $('askBtn').addEventListener('click', function () { showAssist($('assist').hidden); });
    $('assistClose').addEventListener('click', function () { showAssist(false); $('askBtn').focus(); });
    $('assistWide').addEventListener('click', function () {
      var full = $('assist').classList.toggle('full');
      this.textContent = full ? 'Smaller' : 'Full screen'; this.setAttribute('aria-pressed', String(full));
      window.dispatchEvent(new Event('resize'));
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !$('assist').hidden) showAssist(false); });
  }
  if ($('insightBtn')) {
    $('insightBtn').addEventListener('click', function () { if ($('insight').hidden) showAssist(false); showInsight($('insight').hidden); });
    $('insightClose').addEventListener('click', function () { showInsight(false); $('insightBtn').focus(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !$('insight').hidden) showInsight(false); });
  }

  function tile(label, value, note, cls, act, go) {
    var inner = '<span class="lbl">' + esc(label) + '</span><span class="val ' + (cls || '') + '">' + esc(value) + '</span><span class="note">' + esc(note || '') + '</span>';
    if (!act) return '<div class="tile">' + inner + '</div>';
    return '<button type="button" class="tile" data-act="' + act + '">' + inner + '<span class="go">' + esc(go || 'View') + ' →</span></button>';
  }

  var PROBLEM = ['ADDRESS_ISSUE', 'DAMAGED', 'DELAYED', 'FAILED_ATTEMPT', 'LOST', 'RETURNED'];
  var OPEN_PROBLEM = ['ADDRESS_ISSUE', 'DAMAGED', 'DELAYED', 'FAILED_ATTEMPT'];
  var STATUS = {
    CREATED: ['Booked', 'info'], COLLECTED: ['Collected', 'info'], AT_HUB: ['In transit', 'info'], OUT_FOR_DELIVERY: ['Out for delivery', 'info'],
    DELIVERED: ['Delivered', 'ok'], DELIVERED_NBR: ['With neighbour', 'ok'], DELIVERED_SAFE: ['Safe place', 'ok'],
    FAILED_ATTEMPT: ['Failed attempt', 'bad'], DELAYED: ['Delayed', 'warn'], ADDRESS_ISSUE: ['Address issue', 'warn'],
    DAMAGED: ['Damaged', 'bad'], LOST: ['Lost', 'bad'], RETURNED: ['Returned', 'lilac']
  };
  var NEXT = {
    FAILED_ATTEMPT: 'We will try again next working day, or collect from the depot',
    DELAYED: 'Running late in our network, new estimate shown in tracking',
    ADDRESS_ISSUE: 'Please confirm the delivery address',
    DAMAGED: 'You can raise a claim for this parcel'
  };
  function chip(code) { var s = STATUS[code] || [code, '']; return '<span class="chip ' + s[1] + '">' + esc(s[0]) + '</span>'; }

  function loadSmb() {
    var inList = "{'" + OPEN_PROBLEM.join("','") + "'}";
    var p1 = kpis([
      "Sum({<[Current Status]={'" + GROUPS.transit.join("','") + "'}>} [Shipment Counter])",
      'Sum({<[Is Last 7 Days]={1}>} [Shipment Counter])',
      'Sum({<[Is Last 4 Weeks]={1}>} [Is On Time]) / Count({<[Is Last 4 Weeks]={1}>} [Is On Time])',
      'Sum({<[Current Status]=' + inList + '>} [Shipment Counter])',
      { lib: M.outstanding }, { lib: M.overdue },
      { lib: M.openClaims }, { lib: M.claims }, { lib: M.claimResolutionDays }
    ]).then(function (k) {
      var att = k[3].qNum || 0, overdue = k[5].qNum || 0;
      $('smbTiles').innerHTML =
        tile('On the way', int(k[0].qNum), 'Booked, collected or in our network', '', 'search:transit', 'Track these') +
        tile('Sent in the last 7 days', int(k[1].qNum), pct(k[2].qNum) + ' on time over the last 4 weeks', 'good', 'search:bydate', 'See by day') +
        tile('Needs attention', int(att), 'Delayed, failed attempt, address issue or damaged', att > 2 ? 'bad' : (att ? 'warn' : 'good'), 'goto:attentionCard', 'See ' + (att === 1 ? 'this parcel' : 'these parcels')) +
        tile('Balance due', gbp(k[4].qNum || 0), overdue ? gbp(overdue) + ' overdue' : 'Nothing overdue', overdue ? 'bad' : '', 'bill:unpaid', 'See unpaid invoices');
      var open = k[6].qNum || 0;
      setText('smbClaims', (open ? open + ' open claim' + (open === 1 ? '' : 's') : 'No open claims') + '. ' + int(k[7].qNum) + ' raised in the last 12 months' +
        (isNaN(k[8].qNum) ? '.' : ', settled in ' + k[8].qNum.toFixed(1) + ' days on average.'));
    });
    // The list and the tile use the same statuses, so their counts agree. Lost and returned parcels are closed cases, not counted here.
    var ATT_ROWS = 25;
    var p2 = Promise.all([
      shipments({ status: OPEN_PROBLEM, rows: ATT_ROWS }),
      cube(['Current Status'], ["Sum({<[Current Status]=" + inList + ">} [Shipment Counter])"], { rows: 10, suppressZero: true, sortExpr: "Sum({<[Current Status]=" + inList + ">} [Shipment Counter])" })
    ]).then(function (res) {
      var r = res[0], parts = res[1].rows.map(function (x) {
        var n = x[1].qNum || 0, lbl = (STATUS[x[0].qText] || [x[0].qText])[0];
        return { code: x[0].qText, n: n, text: lbl + ': ' + int(n) };
      });
      var sum = $('attentionSum');
      if (sum) sum.innerHTML = r.total ? esc(int(r.total) + (r.total === 1 ? ' parcel needs' : ' parcels need') + ' action: ') +
        parts.map(function (p) { return chip(p.code).replace(/>[^<]*</, '>' + esc(p.text) + '<'); }).join(' ') : '';
      var rows = r.rows.map(function (s) {
        return '<tr><td><button class="link mono" type="button" data-hist="' + esc(s.ref) + '">' + esc(s.ref) + '</button></td><td>' + esc(s.to) + '</td><td>' + chip(s.status) + '</td><td class="muted">' + esc(NEXT[s.status] || '') + '</td></tr>';
      }).join('');
      if (r.total > r.rows.length) rows += '<tr><td colspan="4"><button class="link" type="button" data-act="search:attention">Showing ' + r.rows.length + ' of ' + int(r.total) + '. See them all in Track parcels</button></td></tr>';
      $('attention').innerHTML = rows || '<tr><td colspan="4" class="muted">Nothing needs your attention right now.</td></tr>';
    });
    return Promise.all([p1, p2]);
  }

  function loadEnt() {
    var p1 = kpis([
      'Sum({<[Is Last 4 Weeks]={1}>} [Shipment Counter])', { lib: M.shipments },
      { lib: M.onTime }, { lib: M.slaGap }, { lib: M.slaTarget },
      { lib: M.firstAttempt }, { lib: M.openClaims }, { lib: M.claimedValue }, { lib: M.revenuePerParcel }, { lib: M.unackAlerts }
    ]).then(function (k) {
      var gap = k[3].qNum;
      $('entTiles').innerHTML =
        tile('Shipments (last 4 weeks)', int(k[0].qNum), int(k[1].qNum) + ' in the last 12 months', '', 'search:bydate', 'Track by day') +
        tile('On time', pct(k[2].qNum), (isNaN(gap) ? '' : (gap >= 0 ? '+' : '') + gap.toFixed(1) + ' pts vs SLA ' + pct(k[4].qNum, 0)), gap < 0 ? 'bad' : 'good', 'goto:entWeekly', 'See trend') +
        tile('First-attempt delivery', pct(k[5].qNum), 'Delivered first time', '', 'search:problem', 'See problem parcels') +
        tile('Open claims', int(k[6].qNum), gbp(k[7].qNum || 0) + ' claimed in 12 months', '', 'claims:open', 'See open claims') +
        tile('Cost per parcel', gbp(k[8].qNum || 0), int(k[9].qNum) + ' alerts not yet acknowledged', '', 'bill:breakdown', 'See charges');
    });
    var p2 = cube(['Alert ID'], ['Num(Max([Alert Raised At]))', 'Only([Alert Type])', 'Only([Alert Message])', 'Sum([Alert Unacknowledged])'],
      { rows: 6, sortExpr: 'Max([Alert Raised At])', suppressZero: false }).then(function (r) {
      $('alerts').innerHTML = r.rows.length ? r.rows.map(function (x) {
        return '<li><div><strong>' + esc((x[2].qText || '').replace(/_/g, ' ').toLowerCase().replace(/^./, function (c) { return c.toUpperCase(); })) + '</strong>' + (x[4].qNum > 0 ? ' <span class="chip warn">New</span>' : '') + '</div><div class="small muted">' + esc(x[3].qText) + '</div><div class="small muted">' + esc(dTime(qDate(x[1].qNum))) + '</div></li>';
      }).join('') : '<li class="muted">No alerts.</li>';
    });
    var p3 = cube(['Note ID'], ['Num(Max([Note Created At]))', 'Only([Note])'], { rows: 4, sortExpr: 'Max([Note Created At])' }).then(function (r) {
      $('notes').innerHTML = r.rows.length ? r.rows.map(function (x) {
        return '<li><div>' + esc(x[2].qText) + '</div><div class="small muted">' + esc(dLong(qDate(x[1].qNum))) + '</div></li>';
      }).join('') : '<li class="muted">No notes yet.</li>';
    });
    return Promise.all([p1, p2, p3]);
  }

  function loadInt() {
    var p1 = kpis([{ lib: M.feedSuccess }, { lib: M.feedRuns }, { lib: M.feedRows }, 'Sum({<[Feed Run Succeeded]={0}>} [Feed Run Counter])', 'Count(DISTINCT [Feed Name])']).then(function (k) {
      $('intTiles').innerHTML =
        tile('Feed success', pct(k[0].qNum), int(k[1].qNum) + ' runs in the last 12 months', k[0].qNum < 0.99 ? 'warn' : 'good', 'goto:intSuccess', 'See by day') +
        tile('Rows delivered', int(k[2].qNum), 'Into your own platform', '', 'goto:intFeeds', 'See feeds') +
        tile('Failed or partial runs', int(k[3].qNum), 'Retried automatically', k[3].qNum ? 'warn' : 'good', 'goto:intFailed', 'See failures') +
        tile('Active feeds', int(k[4].qNum), 'API, SFTP, Snowflake and Azure Blob', '', 'goto:intFeeds', 'See feeds');
    });
    var p2 = cube(['Feed Run ID'], ['Sum({<[Feed Run Succeeded]={0}>} [Feed Run Counter])', 'Num(Max([Feed Run Started]))', 'Only([Feed Name])', 'Only([Feed Run Status])', 'Only([Feed Error])'],
      { rows: 8, sortExpr: 'Max([Feed Run Started])', suppressZero: true }).then(function (r) {
      $('failedRuns').innerHTML = r.rows.length ? r.rows.map(function (x) {
        return '<li><div><strong>' + esc(x[3].qText) + '</strong> <span class="chip warn">' + esc(x[4].qText) + '</span></div><div class="small muted">' + esc(dTime(qDate(x[2].qNum))) + (x[5].qText && x[5].qText !== '-' ? ' · ' + esc(x[5].qText) : '') + '</div></li>';
      }).join('') : '<li class="muted">No failed runs.</li>';
    });
    return Promise.all([p1, p2]);
  }

  // ---------- parcel search and history ----------
  function clean(q) { return String(q || '').replace(/["'*?{}<>=\[\]]/g, '').trim(); }
  function shipSet(o) {
    var mods = [];
    var extra = [];
    if (o.status) extra.push("[Current Status]={'" + o.status.join("','") + "'}");
    if (o.extra) extra.push(o.extra);
    var tail = extra.length ? ', ' + extra.join(', ') : '';
    var q = clean(o.q);
    if (q) {
      ['Tracking Number', 'Customer Reference', 'Destination Postcode', 'Destination City'].forEach(function (f) {
        mods.push('<[' + f + ']={"*' + q + '*"}' + tail + '>');
      });
    } else {
      mods.push('<[Shipment Counter]={1}' + tail + '>');
    }
    return '{' + mods.join(' + ') + '}';
  }
  function shipments(o) {
    var set = shipSet(o);
    return cube(['Tracking Number'], [
      'Sum(' + set + ' [Shipment Counter])',
      'Only(' + set + ' [Destination City])', 'Only(' + set + ' [Destination Postcode])',
      'Only(' + set + ' [Service Code])', 'Num(Max(' + set + ' [Booked At]))', 'Only(' + set + ' [Current Status])'
    ], { rows: o.rows || 10, top: o.top || 0, suppressZero: true, sortExpr: 'Max(' + set + ' [Booked At])' }).then(function (r) {
      return { total: r.total, rows: r.rows.map(function (x) {
        return { ref: x[0].qText, to: (x[2].qText + ' ' + x[3].qText).trim(), service: svcName(x[4].qText), booked: qDate(x[5].qNum), status: x[6].qText };
      }) };
    });
  }
  function svcName(code) { return (code || '').replace(/_/g, ' ').toLowerCase().replace(/^./, function (c) { return c.toUpperCase(); }); }
  var GROUPS = { transit: ['CREATED', 'COLLECTED', 'AT_HUB', 'OUT_FOR_DELIVERY'], attention: OPEN_PROBLEM, delivered: ['DELIVERED', 'DELIVERED_NBR', 'DELIVERED_SAFE'], problem: PROBLEM };
  var picked = null;
  var GROUP_BY = {
    to: { field: 'Destination City', label: function (g) { return g.text; }, sort: 'count' },
    service: { field: 'Service Code', label: function (g) { return svcName(g.text); }, sort: 'count' },
    date: { field: 'Collection Date', label: function (g) { return dTime(qDate(g.num)).replace(/, \d\d:\d\d$/, '') + ' ' + qDate(g.num).getUTCFullYear(); }, sort: 'value' },
    status: { field: 'Current Status', label: function (g) { return (STATUS[g.text] || [g.text])[0]; }, sort: 'count' }
  };
  var S = { list: [], total: 0, groups: null, params: null };
  function searchParams() { var st = $('st').value; return { q: $('q').value, status: st === 'all' ? null : GROUPS[st] }; }
  function parcelRow(s, inGroup) {
    return '<tr class="' + (s.ref === picked ? 'picked ' : '') + (inGroup ? 'in-grp' : '') + '"><td><button class="link mono" type="button" data-hist="' + esc(s.ref) + '">' + esc(s.ref) + '</button></td><td>' + esc(s.to) + '</td><td>' + esc(s.service) + '</td><td>' + esc(dShort(s.booked)) + '</td><td>' + chip(s.status) + '</td><td><button class="btn small" type="button" data-hist="' + esc(s.ref) + '">History</button></td></tr>';
  }
  function renderResults() {
    var html = '';
    if (S.groups) {
      S.groups.forEach(function (g, i) {
        html += '<tr class="grp"><td colspan="6"><button class="grp-btn" type="button" data-grp="' + i + '" aria-expanded="' + !!g.open + '"><span><span class="caret">' + (g.open ? '▾' : '▸') + '</span>' + esc(g.label) + '</span><span class="count">' + int(g.count) + ' parcel' + (g.count === 1 ? '' : 's') + '</span></button></td></tr>';
        if (g.open) {
          html += g.rows ? g.rows.map(function (s) { return parcelRow(s, true); }).join('') : '<tr class="in-grp"><td colspan="6" class="muted">Loading…</td></tr>';
          if (g.rows && g.rows.length < g.count) html += '<tr class="in-grp"><td colspan="6"><button class="link" type="button" data-grpmore="' + i + '">Show 25 more of ' + int(g.count - g.rows.length) + ' remaining</button></td></tr>';
        }
      });
      $('resultNote').textContent = S.total ? int(S.total) + ' matching parcels in ' + S.groups.length + ' groups' + (S.groups.length >= 50 ? ' (largest 50 shown)' : '') + '. Open a group to see its parcels.' : 'No parcels match. Try a different tracking number, reference or postcode.';
      $('moreResults').hidden = true;
    } else {
      html = S.list.map(function (s) { return parcelRow(s, false); }).join('');
      $('resultNote').textContent = S.total ? 'Showing ' + S.list.length + ' of ' + int(S.total) + ' matching parcels, newest first.' + (S.total > 25 ? ' Tip: group the results to narrow them down.' : '') : 'No parcels match. Try a different tracking number, reference or postcode.';
      $('moreResults').hidden = S.list.length >= S.total;
    }
    $('results').innerHTML = html;
  }
  function search() {
    S.params = searchParams();
    var gb = GROUP_BY[$('grp').value];
    $('resultNote').textContent = 'Searching…';
    if (!gb) {
      S.groups = null;
      return shipments(Object.assign({ rows: 10 }, S.params)).then(function (r) { S.list = r.rows; S.total = r.total; renderResults(); });
    }
    var set = shipSet(S.params);
    return Promise.all([
      cube([gb.field], ['Sum(' + set + ' [Shipment Counter])'], { rows: 50, suppressZero: true,
        sortExpr: gb.sort === 'count' ? 'Sum(' + set + ' [Shipment Counter])' : 'Max([' + gb.field + '])' }),
      kpis(['Sum(' + set + ' [Shipment Counter])'])
    ]).then(function (res) {
      S.total = res[1][0] ? res[1][0].qNum || 0 : 0;
      S.groups = res[0].rows.map(function (x) {
        var g = { text: x[0].qText, num: x[0].qNum, count: x[1].qNum || 0, field: gb.field, open: false, rows: null };
        g.label = gb.label(g);
        return g;
      });
      renderResults();
    });
  }
  function groupExtra(g) { return '[' + g.field + "]={'" + String(g.text).replace(/'/g, "''") + "'}"; }
  function toggleGroup(i) {
    var g = S.groups[i]; g.open = !g.open; renderResults();
    if (g.open && !g.rows) {
      shipments(Object.assign({ rows: 25, extra: groupExtra(g) }, S.params)).then(function (r) { g.rows = r.rows; renderResults(); });
    }
  }
  function moreInGroup(i) {
    var g = S.groups[i];
    shipments(Object.assign({ rows: 25, top: g.rows.length, extra: groupExtra(g) }, S.params)).then(function (r) { g.rows = g.rows.concat(r.rows); renderResults(); });
  }
  function moreResults() {
    $('moreResults').disabled = true;
    shipments(Object.assign({ rows: 25, top: S.list.length }, S.params)).then(function (r) { S.list = S.list.concat(r.rows); renderResults(); })
      .catch(function (e) { $('resultNote').textContent = 'Could not load more parcels.'; console.error(e); })
      .then(function () { $('moreResults').disabled = false; });
  }
  function clearHistory() { picked = null; $('history').innerHTML = '<p class="muted">Pick History on any parcel to see each scan from collection to delivery.</p>'; }
  function showHistory(ref, target) {
    var box = target || $('history');
    if (!target) {
      picked = ref;
      document.querySelectorAll('#results tr').forEach(function (tr) { tr.classList.toggle('picked', !!tr.querySelector('[data-hist="' + ref.replace(/"/g, '') + '"]')); });
    }
    var r1 = clean(ref);
    var set = "{<[Tracking Number]={'" + r1 + "'}, [Customer Visible]={'Yes'}>}";
    box.innerHTML = '<p class="muted">Loading ' + esc(ref) + '…</p>';
    return Promise.all([
      cube(['Scan Time'], ['Count(' + set + ' [Scan Time])', 'Only(' + set + ' [Scan Event])', 'Only(' + set + ' [Scan Depot])', 'Max(' + set + ' [Is Exception Scan])', 'Only(' + set + ' [Scan Note])'],
        { rows: 40, suppressZero: true, sortExpr: 'Max(' + set + ' [Scan Time])' }),
      kpis(["Only({<[Tracking Number]={'" + r1 + "'}>} [Collection Site])", "Only({<[Tracking Number]={'" + r1 + "'}>} [Destination City])",
        "Only({<[Tracking Number]={'" + r1 + "'}>} [Service Code])", "Sum({<[Tracking Number]={'" + r1 + "'}>} [Weight (kg)])",
        "Sum({<[Tracking Number]={'" + r1 + "'}>} [Parcel Count])", "Only({<[Tracking Number]={'" + r1 + "'}>} [Current Status])",
        "Only({<[Tracking Number]={'" + r1 + "'}>} [Customer Reference])"])
    ]).then(function (res) {
      var ev = res[0].rows, k = res[1];
      var code = k[5] && k[5].qText;
      var html = '<div class="small muted">Parcel history</div><strong id="histTitle" style="font-size:16px;color:#182745">' + esc(ref) + '</strong>' +
        '<div class="small muted">' + esc(k[0].qText) + ' to ' + esc(k[1].qText) + ' · ' + esc((k[2].qText || '').replace(/_/g, ' ').toLowerCase()) + ' · ' + int(k[4].qNum) + ' parcel(s), ' + (k[3].qNum || 0).toFixed(1) + ' kg' +
        (k[6].qText && k[6].qText !== '-' ? ' · ref ' + esc(k[6].qText) : '') + '</div><ol>';
      html += ev.map(function (x, i) {
        var exc = x[4].qNum > 0;
        return '<li><div class="rail"><span class="dot' + (i === 0 ? ' first' : '') + (exc ? ' exc' : '') + '"></span><span class="line"></span></div><div class="ev"><strong class="' + (exc ? 'exc' : '') + '">' + esc(x[2].qText) + '</strong><span class="small muted">' + esc(dTime(qDate(x[0].qNum))) + ' · ' + esc(x[3].qText) + (x[5].qText && x[5].qText !== '-' ? ' · ' + esc(x[5].qText) : '') + '</span></div></li>';
      }).join('') + '</ol>';
      if (['DAMAGED', 'LOST', 'DELAYED'].indexOf(code) >= 0) html += '<button class="btn ghost" type="button">Raise a claim for this parcel</button>';
      box.innerHTML = html;
    }).catch(function (e) { box.innerHTML = '<p class="bad">Could not load the history.</p>'; console.error(e); });
  }

  function popHistory(ref) {
    var dlg = $('histDialog');
    showHistory(ref, $('histBody'));
    if (dlg.showModal) { if (!dlg.open) dlg.showModal(); } else dlg.setAttribute('open', '');
  }

  // ---------- billing ----------
  function loadBilling() {
    var p1 = kpis([{ lib: M.outstanding }, { lib: M.overdue }, { lib: M.claimCredits }, { lib: M.avgDaysToPay }, { lib: M.paidOnTime }]);
    var p2 = cube(['Invoice Number'], ['Num(Only([Invoice Date]))', 'Num(Only([Invoice Period Start]))', 'Num(Only([Invoice Period End]))',
      'Sum([Invoice Gross])', 'Sum([Invoice Credits])', 'Only([Invoice Status])', 'Num(Only([Invoice Due Date]))', 'Num(Only([Invoice Paid Date]))'], { rows: 1000 });
    return Promise.all([p1, p2]).then(function (res) {
      var k = res[0], today = new Date();
      var invs = res[1].rows.map(function (x) {
        var due = qDate(x[7].qNum), paid = qDate(x[8].qNum);
        return { ref: x[0].qText, date: qDate(x[1].qNum), ps: qDate(x[2].qNum), pe: qDate(x[3].qNum), gross: x[4].qNum || 0, credits: x[5].qNum || 0,
          status: x[6].qText, due: due, paid: paid, state: paid ? 'Paid' : (due && due < today ? 'Overdue' : 'Due') };
      }).filter(function (v) { return v.date; }).sort(function (a, b) { return a.date - b.date; });
      var tx = [];
      invs.forEach(function (v) {
        var period = v.ps && v.pe ? (v.ps.getUTCMonth() === v.pe.getUTCMonth() && v.ps.getUTCDate() === 1 ? MON[v.ps.getUTCMonth()] + ' ' + v.ps.getUTCFullYear() : dShort(v.ps) + ' to ' + dShort(v.pe)) : '';
        v.period = period;
        tx.push({ d: v.date, type: 'Invoice', ref: v.ref, desc: 'Deliveries, ' + period + (v.credits ? ' (after ' + gbp(v.credits) + ' claim credits)' : ''),
          sub: v.paid ? 'Paid ' + dLong(v.paid) : (v.state === 'Overdue' ? 'Overdue, was due ' : 'Due ') + dLong(v.due), subBad: v.state === 'Overdue', amt: v.gross, open: !v.paid });
        if (v.paid) tx.push({ d: v.paid, type: 'Payment', ref: v.ref.replace('INV', 'PAY'), desc: 'Payment received for ' + v.ref, sub: '', amt: -v.gross });
      });
      tx.sort(function (a, b) { return a.d - b.d || (a.type === 'Invoice' ? -1 : 1); });
      var bal = 0; tx.forEach(function (t) { bal += t.amt; t.bal = bal; });
      billingRows = tx.slice().reverse();
      invoices = invs; lineCache = {}; openLines = {};
      var months = [], seen = {};
      invs.slice().reverse().forEach(function (v) { var k = v.date.getUTCFullYear() + '-' + v.date.getUTCMonth(); if (!seen[k]) { seen[k] = 1; months.push({ k: k, y: v.date.getUTCFullYear(), m: v.date.getUTCMonth() }); } });
      $('bp').innerHTML = '<option value="12">Last 12 months</option><option value="3">Last 3 months</option>' +
        months.map(function (o) { return '<option value="m:' + o.k + '">Invoiced in ' + MON[o.m] + ' ' + o.y + '</option>'; }).join('');
      $('itInv').innerHTML = invs.slice().reverse().map(function (v) { return '<option value="' + esc(v.ref) + '">' + esc(v.ref + ' · ' + (v.ps && v.pe ? dShort(v.ps) + ' to ' + dLong(v.pe) : '') + ' · ' + gbp(v.gross)) + '</option>'; }).join('');
      IT.rows = []; loadItems();
      var unpaid = invs.filter(function (v) { return !v.paid; });
      var overdue = unpaid.filter(function (v) { return v.state === 'Overdue'; });
      var next = unpaid.filter(function (v) { return v.state === 'Due'; }).sort(function (a, b) { return a.due - b.due; })[0];
      var lastPay = tx.filter(function (t) { return t.type === 'Payment'; }).slice(-1)[0];
      $('billTiles').innerHTML =
        tile('Current balance', gbp(k[0].qNum || 0), unpaid.length ? unpaid.length + ' unpaid invoice' + (unpaid.length === 1 ? '' : 's') : 'All invoices paid', '', 'bill:unpaid', 'See unpaid invoices') +
        tile('Overdue', gbp(k[1].qNum || 0), overdue.length ? overdue.length + ' invoice' + (overdue.length === 1 ? '' : 's') + ' past due date' : 'Nothing overdue', overdue.length ? 'bad' : 'good', 'bill:unpaid', 'See unpaid invoices') +
        tile('Next payment due', next ? gbp(next.gross) : '£0.00', next ? 'By ' + dLong(next.due) : 'No upcoming invoices', '', next ? 'bill:item:' + next.ref : 'bill:unpaid', next ? 'Itemise this invoice' : 'See statement') +
        tile('Claim credits', gbp(k[2].qNum || 0), 'Credited on invoices in the last 12 months', '', 'claims:SETTLED', 'See settled claims');
      $('payFacts').innerHTML =
        '<dt>Billing</dt><dd>' + esc(current.billing || '') + ', ' + int(current.terms) + ' days</dd>' +
        '<dt>Average days to pay</dt><dd>' + (isNaN(k[3].qNum) ? '-' : k[3].qNum.toFixed(0)) + '</dd>' +
        '<dt>Paid on time</dt><dd>' + pct(k[4].qNum, 0) + '</dd>' +
        '<dt>Last payment</dt><dd>' + (lastPay ? gbp(-lastPay.amt) + ' on ' + dLong(lastPay.d) : 'None yet') + '</dd>';
      $('payBtn').textContent = current.seg === 'SMB' ? (overdue.length ? 'Pay overdue now' : 'Pay balance') : 'Remittance details';
      setText('ledgerSub', 'Invoices and payments, newest first, with a running balance');
      renderLedger();
      // Recent invoices on the small business home page
      $('smbInvoices').innerHTML = invs.slice(-4).reverse().map(function (v) {
        var cls = v.state === 'Paid' ? 'ok' : (v.state === 'Overdue' ? 'bad' : 'info');
        return '<tr><td class="mono">' + esc(v.ref) + '</td><td>' + esc(v.period) + '</td><td class="num">' + gbp(v.gross) + '</td><td>' + esc(dShort(v.due)) + '</td><td><span class="chip ' + cls + '">' + v.state + '</span></td></tr>';
      }).join('') || '<tr><td colspan="5" class="muted">No invoices yet.</td></tr>';
    });
  }
  function inPeriod(d) {
    var p = $('bp').value;
    if (p === '12') return true;
    if (p === '3') { var from = new Date(); from.setMonth(from.getMonth() - 3); return d >= from; }
    var k = p.slice(2); return (d.getUTCFullYear() + '-' + d.getUTCMonth()) === k;
  }
  function periodInvoices() {
    var p = $('bp').value;
    return invoices.filter(function (v) { return p.indexOf('m:') === 0 ? inPeriod(v.date) : inPeriod(v.date); });
  }
  function filteredLedger() {
    var tt = $('tt').value, q = $('bq').value.trim().toLowerCase();
    var refs = {}; periodInvoices().forEach(function (v) { refs[v.ref] = 1; });
    return billingRows.filter(function (t) {
      if (t.type === 'Invoice' && !refs[t.ref]) return false;
      if (t.type === 'Payment' && !inPeriod(t.d) && $('bp').value.indexOf('m:') !== 0) return false;
      if (t.type === 'Payment' && $('bp').value.indexOf('m:') === 0 && !refs[t.ref.replace('PAY', 'INV')]) return false;
      if (tt === 'open' ? !t.open : (tt !== 'all' && t.type !== tt)) return false;
      if (q && (t.ref + ' ' + t.desc).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }
  function linesTable(ref) {
    var L = lineCache[ref];
    if (!L) return '<span class="muted">Loading lines…</span>';
    var lt = $('lt').value;
    var rows = L.filter(function (l) { return lt === 'all' || l.type === lt; });
    var net = L.reduce(function (a, l) { return a + l.net; }, 0);
    var inv = invoices.filter(function (v) { return v.ref === ref; })[0];
    return '<table class="inner"><thead><tr><th>Line</th><th>Type</th><th class="num">Quantity</th><th class="num">Unit price</th><th class="num">Net</th></tr></thead><tbody>' +
      (rows.map(function (l) {
        return '<tr><td>' + esc(l.desc) + '</td><td>' + esc(LINE[l.type] || l.type) + '</td><td class="num">' + int(l.qty) + '</td><td class="num">' + (l.type === 'SERVICE' ? gbp(l.unit) : '') + '</td><td class="num">' + gbp(l.net) + '</td></tr>';
      }).join('') || '<tr><td colspan="5" class="muted">No lines of this type.</td></tr>') +
      '</tbody><tfoot><tr><td colspan="4">Net ' + (lt !== 'all' ? '(all lines)' : '') + '</td><td class="num">' + gbp(net) + '</td></tr>' +
      (inv ? '<tr><td colspan="4">Invoice total including VAT</td><td class="num">' + gbp(inv.gross) + '</td></tr>' : '') + '</tfoot></table>';
  }
  var LINE = { SERVICE: 'Delivery charge', SURCHARGE: 'Surcharge', CREDIT: 'Claim credit' };
  function renderLedger() {
    var rows = filteredLedger();
    $('ledger').innerHTML = rows.map(function (t) {
      var isInv = t.type === 'Invoice';
      var main = '<tr><td>' + esc(dLong(t.d)) + '</td><td><span class="chip ' + (t.type === 'Payment' ? 'ok' : 'info') + '">' + t.type + '</span></td><td class="mono">' + esc(t.ref) + '</td><td><div>' + esc(t.desc) + '</div>' +
        (t.sub ? '<div class="sub' + (t.subBad ? ' bad' : '') + '">' + esc(t.sub) + '</div>' : '') + '</td><td class="num">' + (t.amt > 0 ? gbp(t.amt) : '') + '</td><td class="num good">' + (t.amt < 0 ? gbp(-t.amt) : '') + '</td><td class="num"><strong>' + gbp(t.bal) + '</strong></td>' +
        '<td class="acts">' + (isInv ? '<button class="btn small" type="button" data-lines="' + esc(t.ref) + '" aria-expanded="' + !!openLines[t.ref] + '">' + (openLines[t.ref] ? 'Hide lines' : 'Lines') + '</button><button class="btn small" type="button" data-act="bill:item:' + esc(t.ref) + '">Itemise</button>' : '') + '</td></tr>';
      if (isInv && openLines[t.ref]) main += '<tr class="lines"><td colspan="8">' + linesTable(t.ref) + '</td></tr>';
      return main;
    }).join('') || '<tr><td colspan="8" class="muted">No transactions match these filters.</td></tr>';
    setText('ledgerNote', rows.length + ' of ' + billingRows.length + ' transactions shown.');
    loadBreakdown();
  }
  function toggleLines(ref) {
    openLines[ref] = !openLines[ref];
    renderLedger();
    if (openLines[ref] && !lineCache[ref]) {
      var set = "{<[Invoice Number]={'" + ref.replace(/'/g, "''") + "'}>}";
      cube(['Invoice Line ID'], ['Count(' + set + ' [Invoice Line ID])', 'Only(' + set + ' [Invoice Line Type])', 'Only(' + set + ' [Invoice Line Description])',
        'Sum(' + set + ' [Invoice Line Quantity])', 'Only(' + set + ' [Invoice Line Unit Price])', 'Sum(' + set + ' [Invoice Line Net])'], { rows: 100, suppressZero: true }).then(function (r) {
        var order = { SERVICE: 0, SURCHARGE: 1, CREDIT: 2 };
        lineCache[ref] = r.rows.map(function (x) { return { type: x[2].qText, desc: x[3].qText, qty: x[4].qNum, unit: x[5].qNum, net: x[6].qNum || 0 }; })
          .sort(function (a, b) { return (order[a.type] - order[b.type]) || (b.net - a.net); });
        renderLedger();
      });
    }
  }
  var bdSeq = 0;
  function loadBreakdown() {
    var inv = periodInvoices(), seq = ++bdSeq, lt = $('lt').value, q = $('bq').value.trim();
    if (!inv.length) { $('breakdown').innerHTML = '<tr><td colspan="6" class="muted">No invoices in this period.</td></tr>'; $('breakdownFoot').innerHTML = ''; return; }
    var mods = "[Invoice Number]={'" + inv.map(function (v) { return v.ref.replace(/'/g, "''"); }).join("','") + "'}";
    if (lt !== 'all') mods += ", [Invoice Line Type]={'" + lt + "'}";
    var cq = clean(q);
    if (cq && !/^INV/i.test(cq)) mods += ', [Invoice Line Description]={"*' + cq + '*"}';
    var set = '{<' + mods + '>}';
    // Group credits into one row so each claim does not get its own line.
    var dim = "=If([Invoice Line Type]='CREDIT', 'Claim credits', [Invoice Line Description])";
    var def = {
      qInfo: { qType: 'portal-cube' },
      qHyperCubeDef: {
        qDimensions: [{ qDef: { qFieldDefs: [dim] }, qNullSuppression: true }],
        qMeasures: ['Count(' + set + ' DISTINCT [Invoice Line ID])', 'Only(' + set + ' [Invoice Line Type])', 'Count(' + set + ' DISTINCT [Invoice Number])', 'Sum(' + set + ' [Invoice Line Quantity])', 'Sum(' + set + ' [Invoice Line Net])'].map(meas),
        qSuppressZero: true,
        qInitialDataFetch: [{ qTop: 0, qLeft: 0, qWidth: 6, qHeight: 200 }]
      }
    };
    doc.createSessionObject(def).then(function (obj) { return obj.getLayout().then(function (l) { doc.destroySessionObject(l.qInfo.qId).catch(function () {}); return l; }); }).then(function (l) {
      if (seq !== bdSeq) return;
      var rows = (l.qHyperCube.qDataPages[0] ? l.qHyperCube.qDataPages[0].qMatrix : []).map(function (x) {
        var n = function (c) { return typeof c.qNum === 'number' ? c.qNum : NaN; };
        var t = x[2].qText === '-' || !x[2].qText ? (x[0].qText === 'Claim credits' ? 'CREDIT' : '') : x[2].qText;
        return { name: x[0].qText, type: t, invoices: n(x[3]), qty: n(x[4]), net: n(x[5]) || 0 };
      }).sort(function (a, b) { return b.net - a.net; });
      var total = rows.reduce(function (a, r) { return a + r.net; }, 0);
      $('breakdown').innerHTML = rows.map(function (r) {
        return '<tr><td>' + esc(r.name) + '</td><td>' + esc(LINE[r.type] || r.type) + '</td><td class="num">' + int(r.invoices) + '</td><td class="num">' + (r.type === 'CREDIT' ? '' : int(r.qty)) + '</td><td class="num">' + (r.type === 'SERVICE' && r.qty ? gbp(r.net / r.qty) : '') + '</td><td class="num">' + gbp(r.net) + '</td></tr>';
      }).join('') || '<tr><td colspan="6" class="muted">No charges match these filters.</td></tr>';
      $('breakdownFoot').innerHTML = rows.length ? '<tr><td colspan="5">Total net (before VAT)</td><td class="num">' + gbp(total) + '</td></tr>' : '';
      setText('breakdownSub', 'What you were charged for across ' + inv.length + ' invoice' + (inv.length === 1 ? '' : 's') + ' in the selected period');
    }).catch(function (e) { console.error(e); });
  }
  // ---------- itemised bill ----------
  var IT = { rows: [], total: 0, seq: 0 };
  function serial(d) { return Math.round(d.getTime() / 86400000) + 25569; }
  function itemSet() {
    var inv = invoices.filter(function (v) { return v.ref === $('itInv').value; })[0];
    if (!inv || !inv.ps || !inv.pe) return null;
    var base = '[Collection Date]={"=Floor(Num([Collection Date]))>=' + serial(inv.ps) + ' and Floor(Num([Collection Date]))<=' + serial(inv.pe) + '"}';
    if ($('itSvc').value) base += ", [Service Code]={'" + $('itSvc').value + "'}";
    if ($('itSur').value) base += ', [Surcharge]={">0"}';
    var q = clean($('itQ').value), mods = [];
    if (q) ['Tracking Number', 'Customer Reference', 'Destination Postcode', 'Destination City'].forEach(function (f) { mods.push('<' + base + ', [' + f + ']={"*' + q + '*"}>'); });
    else mods.push('<' + base + '>');
    return { set: '{' + mods.join(' + ') + '}', inv: inv, filtered: !!(q || $('itSvc').value || $('itSur').value) };
  }
  function itemQuery(set, top, rows) {
    return cube(['Tracking Number'], ['Sum(' + set + ' [Shipment Counter])', 'Num(Only(' + set + ' [Collection Date]))', 'Only(' + set + ' [Customer Reference])', 'Only(' + set + ' [Service Code])',
      'Only(' + set + ' [Destination City]) & \' \' & Only(' + set + ' [Destination Postcode])', 'Sum(' + set + ' [Parcel Count])', 'Sum(' + set + ' [Weight (kg)])',
      'Sum(' + set + ' [Shipping Charge])', 'Sum(' + set + ' [Surcharge])', 'Sum(' + set + ' [Shipping Revenue])'],
      { rows: rows, top: top, suppressZero: true, sortExpr: 'Min(' + set + ' [Booked At])', sortDir: 1 }).then(function (r) {
      return { total: r.total, rows: r.rows.map(function (x) {
        return { ref: x[0].qText, date: qDate(x[2].qNum), cref: x[3].qText === '-' ? '' : x[3].qText, svc: svcName(x[4].qText), to: x[5].qText, parcels: x[6].qNum, kg: x[7].qNum, charge: x[8].qNum || 0, sur: x[9].qNum || 0, total: x[10].qNum || 0 };
      }) };
    });
  }
  function itemRow(i, inGroup) {
    return '<tr' + (inGroup ? ' class="in-grp"' : '') + '><td>' + esc(dShort(i.date)) + '</td><td class="mono"><button class="link mono" type="button" data-pop="' + esc(i.ref) + '" title="Show parcel history">' + esc(i.ref) + '</button></td><td>' + esc(i.cref) + '</td><td>' + esc(i.svc) + '</td><td class="nw">' + esc(i.to) + '</td><td class="num">' + int(i.parcels) + '</td><td class="num">' + (isNaN(i.kg) ? '' : i.kg.toFixed(1) + ' kg') + '</td><td class="num">' + gbp(i.charge) + '</td><td class="num">' + (i.sur ? gbp(i.sur) : '') + '</td><td class="num"><strong>' + gbp(i.total) + '</strong></td></tr>';
  }
  function loadItems() {
    var S2 = itemSet(), seq = ++IT.seq;
    if (!S2) { $('items').innerHTML = '<tr><td colspan="10" class="muted">No invoice selected.</td></tr>'; $('itemsFoot').innerHTML = ''; setText('itemNote', ''); $('moreItems').hidden = true; return Promise.resolve(); }
    setText('itemNote', 'Loading…');
    IT.set = S2.set;
    return Promise.all([itemQuery(S2.set, 0, 50), loadItemGroups(S2.set), kpis(['Sum(' + S2.set + ' [Shipment Counter])', 'Sum(' + S2.set + ' [Shipping Charge])', 'Sum(' + S2.set + ' [Surcharge])', 'Sum(' + S2.set + ' [Shipping Revenue])', 'Sum(' + S2.set + ' [Parcel Count])'])]).then(function (res) {
      if (seq !== IT.seq) return;
      IT.rows = res[0].rows; IT.total = res[0].total;
      var k = res[2], inv = S2.inv;
      renderItems();
      var foot = '<tr><td colspan="5">' + int(k[0].qNum) + ' shipments' + (S2.filtered ? ' matching the filters' : '') + '</td><td class="num">' + int(k[4].qNum) + '</td><td></td><td class="num">' + gbp(k[1].qNum) + '</td><td class="num">' + gbp(k[2].qNum) + '</td><td class="num">' + gbp(k[3].qNum) + '</td></tr>';
      if (!S2.filtered) {
        var net = (k[3].qNum || 0) - inv.credits;
        foot += (inv.credits ? '<tr><td colspan="9">Less claim credits</td><td class="num">-' + gbp(inv.credits) + '</td></tr>' : '') +
          '<tr><td colspan="9">Net</td><td class="num">' + gbp(net) + '</td></tr>' +
          '<tr><td colspan="9">VAT at 20%</td><td class="num">' + gbp(inv.gross - net) + '</td></tr>' +
          '<tr><td colspan="9">Invoice total ' + esc(inv.ref) + '</td><td class="num">' + gbp(inv.gross) + '</td></tr>';
      }
      $('itemsFoot').innerHTML = foot;
    }).catch(function (e) { console.error(e); setText('itemNote', 'Could not load the itemised bill.'); });
  }
  var IT_GROUP = {
    service: { field: 'Service Code', label: function (g) { return svcName(g.text); }, sort: 'value' },
    date: { field: 'Collection Date', label: function (g) { var d = qDate(g.num); return d ? DOW[d.getUTCDay()] + ' ' + dLong(d) : g.text; }, sort: 'value' },
    to: { field: 'Destination City', label: function (g) { return g.text; }, sort: 'count' }
  };
  function renderItems() {
    var html = '';
    if (IT.groups) {
      IT.groups.forEach(function (g, i) {
        html += '<tr class="grp"><td colspan="10"><button class="grp-btn" type="button" data-itgrp="' + i + '" aria-expanded="' + !!g.open + '"><span><span class="caret">' + (g.open ? '▾' : '▸') + '</span>' + esc(g.label) + '</span><span class="count">' + int(g.count) + ' shipment' + (g.count === 1 ? '' : 's') + ' · charge ' + gbp(g.charge) + (g.sur ? ' · surcharge ' + gbp(g.sur) : '') + ' · <strong>' + gbp(g.total) + '</strong></span></button></td></tr>';
        if (g.open) {
          html += g.rows ? g.rows.map(function (r) { return itemRow(r, true); }).join('') : '<tr class="in-grp"><td colspan="10" class="muted">Loading…</td></tr>';
          if (g.rows && g.rows.length < g.count) html += '<tr class="in-grp"><td colspan="10"><button class="link" type="button" data-itgrpmore="' + i + '">Show 50 more of ' + int(g.count - g.rows.length) + ' remaining</button></td></tr>';
        }
      });
      $('items').innerHTML = html || '<tr><td colspan="10" class="muted">No shipments match these filters.</td></tr>';
      setText('itemNote', IT.groups.length ? IT.groups.length + ' groups' + (IT.groups.length >= 200 ? ' (first 200 shown)' : '') + '. Open a group to see its shipments.' : '');
      $('moreItems').hidden = true;
      return;
    }
    $('items').innerHTML = IT.rows.map(function (r) { return itemRow(r, false); }).join('') || '<tr><td colspan="10" class="muted">No shipments match these filters.</td></tr>';
    setText('itemNote', IT.total ? 'Showing ' + IT.rows.length + ' of ' + int(IT.total) + ' shipments, in collection order.' : '');
    $('moreItems').hidden = IT.rows.length >= IT.total;
  }
  function loadItemGroups(set) {
    var gb = IT_GROUP[$('itGrp').value];
    if (!gb) { IT.groups = null; return Promise.resolve(); }
    return cube([gb.field], ['Sum(' + set + ' [Shipment Counter])', 'Sum(' + set + ' [Shipping Charge])', 'Sum(' + set + ' [Surcharge])', 'Sum(' + set + ' [Shipping Revenue])'],
      { rows: 200, suppressZero: true, sortExpr: gb.sort === 'count' ? 'Sum(' + set + ' [Shipment Counter])' : 'Max([' + gb.field + '])', sortDir: gb.sort === 'count' ? -1 : 1 }).then(function (r) {
      IT.groups = r.rows.map(function (x) {
        var g = { text: x[0].qText, num: x[0].qNum, field: gb.field, count: x[1].qNum || 0, charge: x[2].qNum || 0, sur: x[3].qNum || 0, total: x[4].qNum || 0, open: false, rows: null };
        g.label = gb.label(g); return g;
      });
    });
  }
  function itemGroupSet(g) {
    // Add the group's value to every element of the item set.
    return IT.set.replace(/>(?= \+ <|}$)/g, ', [' + g.field + "]={'" + String(g.text).replace(/'/g, "''") + "'}>");
  }
  function toggleItemGroup(i) {
    var g = IT.groups[i]; g.open = !g.open; renderItems();
    if (g.open && !g.rows) itemQuery(itemGroupSet(g), 0, 50).then(function (r) { g.rows = r.rows; renderItems(); });
  }
  function moreItemGroup(i) {
    var g = IT.groups[i];
    itemQuery(itemGroupSet(g), g.rows.length, 50).then(function (r) { g.rows = g.rows.concat(r.rows); renderItems(); });
  }
  function moreItems() { itemQuery(IT.set, IT.rows.length, 50).then(function (r) { IT.rows = IT.rows.concat(r.rows); renderItems(); }); }
  function itemCsv() {
    var all = [], btn = $('itemCsv'), set = IT.set, label = btn.textContent;
    if (!set) return;
    btn.disabled = true;
    (function page(top) {
      btn.textContent = 'Preparing… ' + int(all.length);
      return itemQuery(set, top, 900).then(function (r) {
        all = all.concat(r.rows);
        if (all.length < r.total && all.length < 50000 && r.rows.length) return page(all.length);
      });
    })(0).then(function () {
      var lines = [['Collected', 'Tracking number', 'Your reference', 'Service', 'To', 'Parcels', 'Weight kg', 'Charge', 'Surcharge', 'Total']].concat(all.map(function (i) {
        return [dLong(i.date), i.ref, i.cref, i.svc, i.to, i.parcels, isNaN(i.kg) ? '' : i.kg.toFixed(2), i.charge.toFixed(2), i.sur.toFixed(2), i.total.toFixed(2)];
      }));
      saveCsv(lines, 'itemised-' + $('itInv').value + '.csv');
    }).catch(function (e) { console.error(e); }).then(function () { btn.disabled = false; btn.textContent = label; });
  }
  function saveCsv(lines, name) {
    var csv = lines.map(function (l) { return l.map(function (c) { return '"' + String(c == null ? '' : c).replace(/"/g, '""') + '"'; }).join(','); }).join('\r\n');
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = name;
    a.click();
  }

  // ---------- claims ----------
  var CLAIM_STATUS = { OPEN: ['Open', 'info'], IN_REVIEW: ['In review', 'warn'], SETTLED: ['Settled', 'ok'], REJECTED: ['Rejected', 'bad'] };
  var CLAIM_TYPE = { DAMAGED: 'Damaged', LOST: 'Lost', LATE: 'Late', MISDELIVERED: 'Misdelivered' };
  var CG = {
    type: { field: 'Claim Type', label: function (g) { return CLAIM_TYPE[g.text] || g.text; }, sort: 'count' },
    status: { field: 'Claim Status', label: function (g) { return (CLAIM_STATUS[g.text] || [g.text])[0]; }, sort: 'count' },
    month: { field: 'Claim Raised Month', label: function (g) { var d = qDate(g.num); return d ? MON[d.getUTCMonth()] + ' ' + d.getUTCFullYear() : g.text; }, sort: 'value' }
  };
  var CL = { rows: [], total: 0, groups: null, set: '' };
  function claimSet() {
    var base = '[Claim Counter]={1}', st = $('cst').value;
    if (st === 'open') base += ", [Claim Status]={'OPEN','IN_REVIEW'}";
    else if (st !== 'all') base += ", [Claim Status]={'" + st + "'}";
    if ($('cty').value) base += ", [Claim Type]={'" + $('cty').value + "'}";
    var q = clean($('cq').value), mods = [];
    if (q) ['Claim Number', 'Tracking Number'].forEach(function (f) { mods.push('<' + base + ', [' + f + ']={"*' + q + '*"}>'); });
    else mods.push('<' + base + '>');
    return '{' + mods.join(' + ') + '}';
  }
  function claimQuery(set, top, rows) {
    return cube(['Claim Number'], ['Sum(' + set + ' [Claim Counter])', 'Num(Max(' + set + ' [Claim Raised At]))', 'Only(' + set + ' [Claim Type])', 'Only(' + set + ' [Tracking Number])',
      'Only(' + set + ' [Claim Status])', 'Sum(' + set + ' [Claimed Value])', 'Sum(' + set + ' [Settled Value])', 'Only(' + set + ' [Rejection Reason])',
      'Only(' + set + ' [Credited On Invoice])', 'Max(' + set + ' [Claim Resolution Days])'],
      { rows: rows, top: top, suppressZero: true, sortExpr: 'Max(' + set + ' [Claim Raised At])' }).then(function (r) {
      return { total: r.total, rows: r.rows.map(function (x) {
        var t = function (c) { return c.qText && c.qText !== '-' ? c.qText : ''; };
        return { no: x[0].qText, raised: qDate(x[2].qNum), type: x[3].qText, ref: t(x[4]), status: x[5].qText, claimed: x[6].qNum || 0, settled: x[7].qNum || 0, reason: t(x[8]), inv: t(x[9]), days: x[10].qNum };
      }) };
    });
  }
  function claimRow(c, inGroup) {
    var st = CLAIM_STATUS[c.status] || [c.status, ''];
    var outcome = c.status === 'SETTLED' ? 'Settled in ' + (isNaN(c.days) ? '?' : Math.round(c.days)) + ' days' + (c.inv ? ', credited on ' + c.inv : ', credit due on next invoice')
      : c.status === 'REJECTED' ? (c.reason || 'Rejected') : (c.status === 'IN_REVIEW' ? 'Being assessed' : 'Awaiting review');
    return '<tr' + (inGroup ? ' class="in-grp"' : '') + '><td class="mono">' + esc(c.no) + '</td><td>' + esc(dShort(c.raised)) + '</td><td>' + esc(CLAIM_TYPE[c.type] || c.type) + '</td><td>' +
      (c.ref ? '<button class="link mono" type="button" data-pop="' + esc(c.ref) + '" title="Show parcel history">' + esc(c.ref) + '</button>' : '') + '</td><td><span class="chip ' + st[1] + '">' + esc(st[0]) + '</span></td><td class="num">' + gbp(c.claimed) +
      '</td><td class="num">' + (c.settled ? gbp(c.settled) : '') + '</td><td class="small ' + (c.status === 'REJECTED' ? 'bad' : 'muted') + '">' + esc(outcome) + '</td></tr>';
  }
  function renderClaims() {
    var html = '';
    if (CL.groups) {
      CL.groups.forEach(function (g, i) {
        html += '<tr class="grp"><td colspan="8"><button class="grp-btn" type="button" data-cgrp="' + i + '" aria-expanded="' + !!g.open + '"><span><span class="caret">' + (g.open ? '▾' : '▸') + '</span>' + esc(g.label) + '</span><span class="count">' + int(g.count) + ' claim' + (g.count === 1 ? '' : 's') + ' · claimed ' + gbp(g.claimed) + ' · settled ' + gbp(g.settled) + '</span></button></td></tr>';
        if (g.open) {
          html += g.rows ? g.rows.map(function (c) { return claimRow(c, true); }).join('') : '<tr class="in-grp"><td colspan="8" class="muted">Loading…</td></tr>';
          if (g.rows && g.rows.length < g.count) html += '<tr class="in-grp"><td colspan="8"><button class="link" type="button" data-cgrpmore="' + i + '">Show 25 more of ' + int(g.count - g.rows.length) + ' remaining</button></td></tr>';
        }
      });
      $('claims').innerHTML = html || '<tr><td colspan="8" class="muted">No claims match these filters.</td></tr>';
      setText('claimNote', CL.groups.length ? int(CL.total) + ' claims in ' + CL.groups.length + ' groups. Open a group to see its claims.' : '');
      $('moreClaims').hidden = true;
      return;
    }
    $('claims').innerHTML = CL.rows.map(function (c) { return claimRow(c, false); }).join('') || '<tr><td colspan="8" class="muted">No claims match these filters.</td></tr>';
    setText('claimNote', CL.total ? 'Showing ' + CL.rows.length + ' of ' + int(CL.total) + ' claims.' : '');
    $('moreClaims').hidden = CL.rows.length >= CL.total;
  }
  function searchClaims() {
    var set = claimSet(), gb = CG[$('cgrp').value];
    CL.set = set;
    setText('claimNote', 'Searching…');
    if (!gb) { CL.groups = null; return claimQuery(set, 0, 25).then(function (r) { CL.rows = r.rows; CL.total = r.total; renderClaims(); }); }
    return Promise.all([
      cube([gb.field], ['Sum(' + set + ' [Claim Counter])', 'Sum(' + set + ' [Claimed Value])', 'Sum(' + set + ' [Settled Value])'],
        { rows: 60, suppressZero: true, sortExpr: gb.sort === 'count' ? 'Sum(' + set + ' [Claim Counter])' : 'Max([' + gb.field + '])' }),
      kpis(['Sum(' + set + ' [Claim Counter])'])
    ]).then(function (res) {
      CL.total = res[1][0] ? res[1][0].qNum || 0 : 0;
      CL.groups = res[0].rows.map(function (x) { var g = { text: x[0].qText, num: x[0].qNum, field: gb.field, count: x[1].qNum || 0, claimed: x[2].qNum || 0, settled: x[3].qNum || 0, open: false, rows: null }; g.label = gb.label(g); return g; });
      renderClaims();
    });
  }
  function claimGroupSet(g) { return CL.set.replace(/>(?= \+ <|}$)/g, ', [' + g.field + "]={'" + String(g.text).replace(/'/g, "''") + "'}>"); }
  function toggleClaimGroup(i) {
    var g = CL.groups[i]; g.open = !g.open; renderClaims();
    if (g.open && !g.rows) claimQuery(claimGroupSet(g), 0, 25).then(function (r) { g.rows = r.rows; renderClaims(); });
  }
  function moreClaimGroup(i) { var g = CL.groups[i]; claimQuery(claimGroupSet(g), g.rows.length, 25).then(function (r) { g.rows = g.rows.concat(r.rows); renderClaims(); }); }
  function moreClaims() { claimQuery(CL.set, CL.rows.length, 25).then(function (r) { CL.rows = CL.rows.concat(r.rows); renderClaims(); }); }
  function loadClaims() {
    var p1 = kpis([{ lib: M.openClaims }, { lib: M.claims }, { lib: M.claimedValue }, "Sum({<[Claim Status]={'SETTLED'}>} [Settled Value])",
      "Sum({<[Claim Status]={'SETTLED'}>} [Claim Counter]) / Sum({<[Claim Status]={'SETTLED','REJECTED'}>} [Claim Counter])", { lib: M.claimResolutionDays },
      { lib: M.claimsPer1000 }, "Sum({<[Claim Status]={'IN_REVIEW'}>} [Claim Counter])", { lib: M.claimCredits }]).then(function (k) {
      $('claimTiles').innerHTML =
        tile('Open claims', int(k[0].qNum), int(k[7].qNum) + ' being assessed', k[0].qNum ? 'warn' : 'good', 'claims:open', 'See open claims') +
        tile('Claims raised', int(k[1].qNum), (isNaN(k[6].qNum) ? '' : k[6].qNum.toFixed(1) + ' per 1,000 shipments'), '', 'claims:all', 'See all claims') +
        tile('Claimed value', gbp(k[2].qNum || 0), gbp(k[3].qNum || 0) + ' settled', '', 'claims:SETTLED', 'See settled claims') +
        tile('Settlement rate', pct(k[4].qNum, 0), isNaN(k[5].qNum) ? '' : 'Resolved in ' + k[5].qNum.toFixed(1) + ' days on average', '', 'claims:REJECTED', 'See rejected claims');
      $('claimFacts').innerHTML = '<dt>Credited on invoices</dt><dd>' + gbp(k[8].qNum || 0) + '</dd><dt>Average time to resolve</dt><dd>' + (isNaN(k[5].qNum) ? '-' : k[5].qNum.toFixed(1) + ' days') + '</dd>';
    });
    $('cq').value = ''; $('cst').value = 'all'; $('cty').value = ''; $('cgrp').value = '';
    return Promise.all([p1, searchClaims()]);
  }

  // ---------- KPI links ----------
  function focusCard(id) {
    var el = $(id); if (!el) return;
    reveal(el);
    el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
  }
  function goView(v) {
    var seg = SEG[current.seg] || SEG.SMB;
    if (view !== v && seg.tabs.some(function (t) { return t[0] === v; })) { view = v; renderTabs(); }
  }
  function doAct(act) {
    var parts = act.split(':'), kind = parts[0], arg = parts.slice(1).join(':');
    var trackView = current.seg === 'SMB' ? 'home' : 'track';
    if (kind === 'search') {
      goView(trackView);
      $('q').value = ''; $('grp').value = ''; $('st').value = 'all';
      if (arg === 'transit') $('st').value = 'transit';
      if (arg === 'problem') { $('st').value = 'problem'; $('grp').value = 'status'; }
      if (arg === 'attention') { $('st').value = 'attention'; }
      if (arg === 'bydate') $('grp').value = 'date';
      clearHistory(); search(); focusCard('trackCard');
    } else if (kind === 'claims') {
      goView('claims');
      $('cq').value = ''; $('cty').value = ''; $('cgrp').value = '';
      $('cst').value = arg === 'open' || arg === 'SETTLED' || arg === 'REJECTED' ? arg : 'all';
      searchClaims(); focusCard('claimsCard');
    } else if (kind === 'goto') {
      focusCard(arg);
    } else if (kind === 'bill') {
      goView('billing');
      if (arg === 'unpaid') { $('bp').value = '12'; $('tt').value = 'open'; $('bq').value = ''; $('lt').value = 'all'; renderLedger(); focusCard('ledgerCard'); }
      else if (arg === 'credits') { $('bp').value = '12'; $('tt').value = 'all'; $('bq').value = ''; $('lt').value = 'CREDIT'; renderLedger(); focusCard('breakdownCard'); }
      else if (arg === 'breakdown') { focusCard('breakdownCard'); }
      else if (arg.indexOf('item:') === 0) { $('itInv').value = arg.slice(5); $('itQ').value = ''; $('itSvc').value = ''; $('itSur').value = ''; $('itGrp').value = ''; loadItems(); focusCard('itemCard'); }
    }
  }

  function downloadCsv() {
    var lines = [['Date', 'Type', 'Reference', 'Details', 'Charged', 'Paid', 'Balance']].concat(filteredLedger().map(function (t) {
      return [dLong(t.d), t.type, t.ref, t.desc, t.amt > 0 ? t.amt.toFixed(2) : '', t.amt < 0 ? (-t.amt).toFixed(2) : '', t.bal.toFixed(2)];
    }));
    saveCsv(lines, 'statement-' + current.id + '.csv');
  }

  // ---------- events ----------
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-tab],[data-hist],[data-goto],[data-grp],[data-grpmore],[data-lines],[data-act],[data-pop],[data-cgrp],[data-cgrpmore],[data-itgrp],[data-itgrpmore],[data-close],[data-sub-go]');
    if (!t) return;
    if (t.hasAttribute('data-sub-go')) { goSub(t.getAttribute('data-sub-go')); window.scrollTo(0, 0); return; }
    if (t.hasAttribute('data-pop')) { popHistory(t.getAttribute('data-pop')); return; }
    if (t.hasAttribute('data-cgrp')) { toggleClaimGroup(+t.getAttribute('data-cgrp')); return; }
    if (t.hasAttribute('data-cgrpmore')) { moreClaimGroup(+t.getAttribute('data-cgrpmore')); return; }
    if (t.hasAttribute('data-itgrp')) { toggleItemGroup(+t.getAttribute('data-itgrp')); return; }
    if (t.hasAttribute('data-itgrpmore')) { moreItemGroup(+t.getAttribute('data-itgrpmore')); return; }
    if (t.hasAttribute('data-close')) { var d = $('histDialog'); if (d.close) d.close(); else d.removeAttribute('open'); return; }
    if (t.hasAttribute('data-act')) { doAct(t.getAttribute('data-act')); return; }
    if (t.hasAttribute('data-grp')) { toggleGroup(+t.getAttribute('data-grp')); return; }
    if (t.hasAttribute('data-grpmore')) { moreInGroup(+t.getAttribute('data-grpmore')); return; }
    if (t.hasAttribute('data-lines')) { toggleLines(t.getAttribute('data-lines')); return; }
    if (t.hasAttribute('data-tab') || t.hasAttribute('data-goto')) { view = t.getAttribute('data-tab') || t.getAttribute('data-goto'); renderTabs(); window.scrollTo(0, 0); }
    if (t.hasAttribute('data-hist')) {
      // In Track parcels with room for the side panel, show the history there; otherwise (narrow screen, or a list elsewhere) pop it up.
      var ref = t.getAttribute('data-hist');
      if (t.closest('#trackCard') && !splitStacked()) { showHistory(ref); $('history').scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }
      else popHistory(ref);
    }
  });
  $('searchForm').addEventListener('submit', function (e) { e.preventDefault(); search(); });
  $('st').addEventListener('change', search);
  $('clearSearch').addEventListener('click', function () { $('q').value = ''; $('st').value = 'all'; $('grp').value = ''; clearHistory(); search(); });
  $('tt').addEventListener('change', renderLedger);
  $('bp').addEventListener('change', renderLedger);
  $('lt').addEventListener('change', renderLedger);
  var bqTimer; $('bq').addEventListener('input', function () { clearTimeout(bqTimer); bqTimer = setTimeout(renderLedger, 300); });
  $('grp').addEventListener('change', search);
  $('moreResults').addEventListener('click', moreResults);
  $('itInv').addEventListener('change', loadItems);
  $('itSvc').addEventListener('change', loadItems);
  $('itSur').addEventListener('change', loadItems);
  $('itGrp').addEventListener('change', loadItems);
  $('claimForm').addEventListener('submit', function (e) { e.preventDefault(); searchClaims(); });
  ['cst', 'cty', 'cgrp'].forEach(function (id) { $(id).addEventListener('change', searchClaims); });
  $('moreClaims').addEventListener('click', moreClaims);
  $('histDialog').addEventListener('click', function (e) { if (e.target === this && this.close) this.close(); });
  var itTimer; $('itQ').addEventListener('input', function () { clearTimeout(itTimer); itTimer = setTimeout(loadItems, 350); });
  $('moreItems').addEventListener('click', moreItems);
  $('itemCsv').addEventListener('click', itemCsv);
  $('downloadCsv').addEventListener('click', downloadCsv);

  // Check that every chart and master measure in config.js exists in this app (they can differ in a copied app).
  function checkItems() {
    var jobs = [];
    Object.keys(C.objects).forEach(function (k) {
      jobs.push(Promise.resolve().then(function () { return doc.getObject(C.objects[k]); }).then(function (o) { return o ? null : 'chart ' + k; }, function () { return 'chart ' + k; }));
    });
    Object.keys(C.measures).forEach(function (k) {
      jobs.push(Promise.resolve().then(function () { return doc.getMeasure(C.measures[k]); }).then(function (o) { return o ? null : 'measure ' + k; }, function () { return 'measure ' + k; }));
    });
    return Promise.all(jobs).then(function (r) {
      var missing = r.filter(Boolean);
      if (!missing.length) return;
      var n = document.createElement('div');
      n.className = 'notice bad'; n.id = 'setupWarn';
      n.textContent = 'This app is missing ' + missing.length + ' item(s) named in config.js, so some tiles or charts will be blank: ' + missing.join(', ') + '. Copy the master items and the Web portal sheet into the app, or put this app\'s ids in config.js.';
      $('status').parentNode.insertBefore(n, $('status'));
      console.warn('Missing in app ' + C.appId + ':', missing);
    });
  }

  // Keep ?tenant=... when moving between the two layouts.
  if (location.search) document.querySelectorAll('.foot a[href$=".html"], a.logoff').forEach(function (a) { a.setAttribute('href', a.getAttribute('href') + location.search); });
  var foot = document.querySelector('.foot');
  if (foot && C.appLink) foot.firstElementChild.insertAdjacentHTML('beforeend', ' · <a id="qlikAppLink" href="' + esc(C.appLink) + '" target="_blank" rel="noopener">Open the full Qlik app</a>');
  // Deep link: /sense/app/<app>/sheet/<sheet>/state/analysis?eac=<code>
  function updateAppLink() {
    var a = $('qlikAppLink'); if (!a || !current || !C.appSheets) return;
    var seg = (SEG[current.seg] || SEG.SMB).key, sheet = C.appSheets[seg] || C.appSheets.all;
    if (!sheet) return;
    var base = C.appLink.split('?')[0], q = C.appLink.indexOf('?') >= 0 ? C.appLink.slice(C.appLink.indexOf('?')) : '';
    // Anonymous links may open a sheet, but /select and /bookmark paths are refused (AUTH-43), so no account selection here.
    a.href = base + '/sheet/' + encodeURIComponent(sheet) + '/state/analysis' + q;
  }
  if (foot && C.anonymous) foot.insertAdjacentHTML('beforeend', '<span>Anonymous access: no sign-in needed</span>');

  // Switching layout keeps the account: add the current #account to the footer layout link when it is clicked.
  document.querySelectorAll('.foot a[href$=".html"], .foot a[href*=".html?"]').forEach(function (a) {
    a.addEventListener('click', function () { a.setAttribute('href', a.getAttribute('href').split('#')[0] + location.hash); });
  });
  window.addEventListener('hashchange', function () { location.reload(); });

  // The launcher stands in for a portal login: without an account in the address, go back to it.
  if (!(location.hash || '').replace('#', '')) { location.replace('launcher.html' + location.search); return; }

  // ---------- start ----------
  mountCharts();
  status(C.anonymous ? 'Opening the app…' : 'Signing in to Qlik and opening the app…');
  connect().then(function (d) {
    doc = d;
    checkItems();
    return doc.unlockAll().then(function () { return doc.clearAll(false); }).then(loadCustomers);
  }).then(function () {
    var want = (location.hash || '').replace('#', '') || C.defaultCustomer;
    return selectCustomer(want);
  }).catch(function (e) {
    status((C.anonymous ? 'Could not open the anonymous app. Check the embed access code, the anonymous OAuth client and that this site is an allowed origin on it.' : 'Could not connect to Qlik Cloud. Check that you can sign in to the tenant and have access to the app.') + ' (' + (e && e.message || e) + ')', true);
    console.error(e);
  });
})();
