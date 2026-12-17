/* Customer portal v1: one page that adapts to the selected customer's segment.
   Charts are Qlik objects (qlik-embed). Tiles, tables and the parcel history are read from the
   same engine session through the qlik-embed ref API, so the locked customer applies everywhere. */
(function () {
  'use strict';
  var C = window.PORTAL_CONFIG, M = C.measures;
  var doc = null, customers = [], current = null, view = 'home', billingRows = [];
  var $ = function (id) { return document.getElementById(id); };

  // ---------- formatting ----------
  var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var DOW = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
  function qDate(n) { return (n == null || isNaN(n)) ? null : new Date(Math.round((n - 25569) * 86400000)); }
  function dShort(d) { return d ? d.getUTCDate() + ' ' + MON[d.getUTCMonth()] : ''; }
  function dLong(d) { return d ? d.getUTCDate() + ' ' + MON[d.getUTCMonth()] + ' ' + d.getUTCFullYear() : ''; }
  function dTime(d) { if (!d) return ''; var h = d.getUTCHours(), m = d.getUTCMinutes(); return DOW[d.getUTCDay()] + ' ' + dShort(d) + ', ' + (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m; }
  function gbp(v) { if (isNaN(v)) v = 0; return (v < 0 ? '-' : '') + '£' + Math.abs(v || 0).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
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
        qInitialDataFetch: [{ qTop: 0, qLeft: 0, qWidth: width, qHeight: Math.min(opts.rows || 500, Math.floor(10000 / width)) }]
      }
    };
    if (opts.sortExpr) {
      def.qHyperCubeDef.qDimensions[0].qDef.qSortCriterias = [{ qSortByExpression: opts.sortDir || -1, qExpression: { qv: opts.sortExpr } }];
    }
    return doc.createSessionObject(def).then(function (obj) {
      return obj.getLayout().then(function (layout) {
        var id = layout.qInfo.qId;
        doc.destroySessionObject(id).catch(function () {});
        var page = layout.qHyperCube.qDataPages[0];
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
    SMB: { name: 'Small business', bg: '#dbf1d7', key: 'smb', tabs: [['home', 'My parcels'], ['billing', 'Account & billing']] },
    ENT_ANALYTICS: { name: 'Enterprise analytics', bg: '#d5ecfa', key: 'ent', tabs: [['home', 'Performance'], ['track', 'Track parcels'], ['billing', 'Account & billing']] },
    ENT_INTEGRATION: { name: 'Enterprise integration', bg: '#f2eff1', key: 'int', tabs: [['home', 'Data feeds'], ['billing', 'Account & billing']] }
  };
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
      var sel = $('customer');
      sel.innerHTML = customers.map(function (c) { return '<option value="' + esc(c.id) + '">' + esc(c.id + ' · ' + c.name) + '</option>'; }).join('');
      sel.disabled = false;
    });
  }

  function selectCustomer(id) {
    var c = customers.filter(function (x) { return x.id === id; })[0] || customers[0];
    current = c; view = 'home';
    $('customer').value = c.id;
    history.replaceState(null, '', '#' + c.id);
    var seg = SEG[c.seg] || SEG.SMB;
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
      .then(function () { renderTabs(); return refresh(); })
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
    window.dispatchEvent(new Event('resize'));
  }

  function status(msg, bad) {
    var s = $('status'); s.hidden = !msg; s.textContent = msg || ''; s.className = 'notice' + (bad ? ' bad' : '');
  }

  // ---------- data per view ----------
  function refresh() {
    var seg = (SEG[current.seg] || SEG.SMB).key;
    var jobs = [loadFreshness(), loadBilling()];
    if (seg === 'smb') jobs.push(loadSmb(), search());
    if (seg === 'ent') jobs.push(loadEnt(), search());
    if (seg === 'int') jobs.push(loadInt());
    clearHistory();
    return Promise.all(jobs);
  }

  function loadFreshness() {
    return kpis([{ lib: M.dataCompleteTo }]).then(function (r) {
      setText('freshness', 'Data complete to ' + (r[0] ? r[0].qText : '-') + ' · Showing ' + current.id + ' only');
    });
  }

  function tile(label, value, note, cls) {
    return '<div class="tile"><span class="lbl">' + esc(label) + '</span><span class="val ' + (cls || '') + '">' + esc(value) + '</span><span class="note">' + esc(note || '') + '</span></div>';
  }

  var PROBLEM = ['ADDRESS_ISSUE', 'DAMAGED', 'DELAYED', 'FAILED_ATTEMPT', 'LOST', 'RETURNED'];
  var OPEN_PROBLEM = ['ADDRESS_ISSUE', 'DAMAGED', 'DELAYED', 'FAILED_ATTEMPT'];
  var STATUS = {
    CREATED: ['Booked', 'info'], AT_HUB: ['In transit', 'info'], OUT_FOR_DELIVERY: ['Out for delivery', 'info'],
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
      { lib: M.inTransit },
      'Sum({<[Is Last 7 Days]={1}>} [Shipment Counter])',
      'Sum({<[Is Last 4 Weeks]={1}>} [Is On Time]) / Count({<[Is Last 4 Weeks]={1}>} [Is On Time])',
      'Sum({<[Current Status]=' + inList + '>} [Shipment Counter])',
      { lib: M.outstanding }, { lib: M.overdue },
      { lib: M.openClaims }, { lib: M.claims }, { lib: M.claimResolutionDays }
    ]).then(function (k) {
      var att = k[3].qNum || 0, overdue = k[5].qNum || 0;
      $('smbTiles').innerHTML =
        tile('In transit', int(k[0].qNum), 'Booked and on the way') +
        tile('Sent in the last 7 days', int(k[1].qNum), pct(k[2].qNum) + ' on time over the last 4 weeks', 'good') +
        tile('Needs attention', int(att), 'Failed attempts, delays, address or damage', att > 2 ? 'bad' : (att ? 'warn' : 'good')) +
        tile('Balance due', gbp(k[4].qNum || 0), overdue ? gbp(overdue) + ' overdue' : 'Nothing overdue', overdue ? 'bad' : '');
      var open = k[6].qNum || 0;
      setText('smbClaims', (open ? open + ' open claim' + (open === 1 ? '' : 's') : 'No open claims') + '. ' + int(k[7].qNum) + ' raised in the last 12 months' +
        (isNaN(k[8].qNum) ? '.' : ', settled in ' + k[8].qNum.toFixed(1) + ' days on average.'));
    });
    var p2 = shipments({ status: OPEN_PROBLEM, rows: 6 }).then(function (r) {
      $('attention').innerHTML = r.rows.length ? r.rows.map(function (s) {
        return '<tr><td><button class="link mono" type="button" data-hist="' + esc(s.ref) + '">' + esc(s.ref) + '</button></td><td>' + esc(s.to) + '</td><td>' + chip(s.status) + '</td><td class="muted">' + esc(NEXT[s.status] || '') + '</td></tr>';
      }).join('') : '<tr><td colspan="4" class="muted">Nothing needs your attention right now.</td></tr>';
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
        tile('Shipments (last 4 weeks)', int(k[0].qNum), int(k[1].qNum) + ' in the last 12 months') +
        tile('On time', pct(k[2].qNum), (isNaN(gap) ? '' : (gap >= 0 ? '+' : '') + gap.toFixed(1) + ' pts vs SLA ' + pct(k[4].qNum, 0)), gap < 0 ? 'bad' : 'good') +
        tile('First-attempt delivery', pct(k[5].qNum), 'Delivered first time') +
        tile('Open claims', int(k[6].qNum), gbp(k[7].qNum || 0) + ' claimed in 12 months') +
        tile('Cost per parcel', gbp(k[8].qNum || 0), int(k[9].qNum) + ' alerts not yet acknowledged');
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
        tile('Feed success', pct(k[0].qNum), int(k[1].qNum) + ' runs in the last 12 months', k[0].qNum < 0.99 ? 'warn' : 'good') +
        tile('Rows delivered', int(k[2].qNum), 'Into your own platform') +
        tile('Failed or partial runs', int(k[3].qNum), 'Retried automatically', k[3].qNum ? 'warn' : 'good') +
        tile('Active feeds', int(k[4].qNum), 'API, SFTP, Snowflake and Azure Blob');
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
  function shipments(o) {
    var mods = [];
    var st = o.status ? "[Current Status]={'" + o.status.join("','") + "'}" : '';
    var q = clean(o.q);
    if (q) {
      ['Tracking Number', 'Customer Reference', 'Destination Postcode', 'Destination City'].forEach(function (f) {
        mods.push('<[' + f + ']={"*' + q + '*"}' + (st ? ', ' + st : '') + '>');
      });
    } else {
      mods.push('<' + (st || '[Shipment Counter]={1}') + '>');
    }
    var set = '{' + mods.join(' + ') + '}';
    return cube(['Tracking Number'], [
      'Sum(' + set + ' [Shipment Counter])',
      'Only(' + set + ' [Destination City])', 'Only(' + set + ' [Destination Postcode])',
      'Only(' + set + ' [Service Code])', 'Num(Max(' + set + ' [Booked At]))', 'Only(' + set + ' [Current Status])'
    ], { rows: o.rows || 10, suppressZero: true, sortExpr: 'Max(' + set + ' [Booked At])' }).then(function (r) {
      return { total: r.total, rows: r.rows.map(function (x) {
        return { ref: x[0].qText, to: (x[2].qText + ' ' + x[3].qText).trim(), service: (x[4].qText || '').replace(/_/g, ' ').toLowerCase().replace(/^./, function (c) { return c.toUpperCase(); }), booked: qDate(x[5].qNum), status: x[6].qText };
      }) };
    });
  }
  var GROUPS = { transit: ['CREATED', 'AT_HUB', 'OUT_FOR_DELIVERY'], delivered: ['DELIVERED', 'DELIVERED_NBR', 'DELIVERED_SAFE'], problem: PROBLEM };
  var picked = null;
  function search() {
    var st = $('st').value;
    $('resultNote').textContent = 'Searching…';
    return shipments({ q: $('q').value, status: st === 'all' ? null : GROUPS[st], rows: 10 }).then(function (r) {
      $('results').innerHTML = r.rows.map(function (s) {
        return '<tr' + (s.ref === picked ? ' class="picked"' : '') + '><td class="mono">' + esc(s.ref) + '</td><td>' + esc(s.to) + '</td><td>' + esc(s.service) + '</td><td>' + esc(dShort(s.booked)) + '</td><td>' + chip(s.status) + '</td><td><button class="btn small" type="button" data-hist="' + esc(s.ref) + '">History</button></td></tr>';
      }).join('');
      $('resultNote').textContent = r.total ? 'Showing ' + r.rows.length + ' of ' + int(r.total) + ' matching parcels, newest first.' : 'No parcels match. Try a different tracking number, reference or postcode.';
    });
  }
  function clearHistory() { picked = null; $('history').innerHTML = '<p class="muted">Pick History on any parcel to see each scan from collection to delivery.</p>'; }
  function showHistory(ref) {
    picked = ref;
    document.querySelectorAll('#results tr').forEach(function (tr) { tr.classList.toggle('picked', !!tr.querySelector('[data-hist="' + ref.replace(/"/g, '') + '"]')); });
    var r1 = clean(ref);
    var set = "{<[Tracking Number]={'" + r1 + "'}, [Customer Visible]={'Yes'}>}";
    $('history').innerHTML = '<p class="muted">Loading ' + esc(ref) + '…</p>';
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
      var html = '<div class="small muted">Parcel history</div><strong style="font-size:16px;color:#182745">' + esc(ref) + '</strong>' +
        '<div class="small muted">' + esc(k[0].qText) + ' to ' + esc(k[1].qText) + ' · ' + esc((k[2].qText || '').replace(/_/g, ' ').toLowerCase()) + ' · ' + int(k[4].qNum) + ' parcel(s), ' + (k[3].qNum || 0).toFixed(1) + ' kg' +
        (k[6].qText && k[6].qText !== '-' ? ' · ref ' + esc(k[6].qText) : '') + '</div><ol>';
      html += ev.map(function (x, i) {
        var exc = x[4].qNum > 0;
        return '<li><div class="rail"><span class="dot' + (i === 0 ? ' first' : '') + (exc ? ' exc' : '') + '"></span><span class="line"></span></div><div class="ev"><strong class="' + (exc ? 'exc' : '') + '">' + esc(x[2].qText) + '</strong><span class="small muted">' + esc(dTime(qDate(x[0].qNum))) + ' · ' + esc(x[3].qText) + (x[5].qText && x[5].qText !== '-' ? ' · ' + esc(x[5].qText) : '') + '</span></div></li>';
      }).join('') + '</ol>';
      if (['DAMAGED', 'LOST', 'DELAYED'].indexOf(code) >= 0) html += '<button class="btn ghost" type="button">Raise a claim for this parcel</button>';
      $('history').innerHTML = html;
    }).catch(function (e) { $('history').innerHTML = '<p class="bad">Could not load the history.</p>'; console.error(e); });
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
      var unpaid = invs.filter(function (v) { return !v.paid; });
      var overdue = unpaid.filter(function (v) { return v.state === 'Overdue'; });
      var next = unpaid.filter(function (v) { return v.state === 'Due'; }).sort(function (a, b) { return a.due - b.due; })[0];
      var lastPay = tx.filter(function (t) { return t.type === 'Payment'; }).slice(-1)[0];
      $('billTiles').innerHTML =
        tile('Current balance', gbp(k[0].qNum || 0), unpaid.length ? unpaid.length + ' unpaid invoice' + (unpaid.length === 1 ? '' : 's') : 'All invoices paid') +
        tile('Overdue', gbp(k[1].qNum || 0), overdue.length ? overdue.length + ' invoice' + (overdue.length === 1 ? '' : 's') + ' past due date' : 'Nothing overdue', overdue.length ? 'bad' : 'good') +
        tile('Next payment due', next ? gbp(next.gross) : '£0.00', next ? 'By ' + dLong(next.due) : 'No upcoming invoices') +
        tile('Claim credits', gbp(k[2].qNum || 0), 'Credited on invoices in the last 12 months');
      $('payFacts').innerHTML =
        '<dt>Billing</dt><dd>' + esc(current.billing || '') + ', ' + int(current.terms) + ' days</dd>' +
        '<dt>Average days to pay</dt><dd>' + (isNaN(k[3].qNum) ? '-' : k[3].qNum.toFixed(0)) + '</dd>' +
        '<dt>Paid on time</dt><dd>' + pct(k[4].qNum, 0) + '</dd>' +
        '<dt>Last payment</dt><dd>' + (lastPay ? gbp(-lastPay.amt) + ' on ' + dLong(lastPay.d) : 'None yet') + '</dd>';
      $('payBtn').textContent = current.seg === 'SMB' ? (overdue.length ? 'Pay overdue now' : 'Pay balance') : 'Remittance details';
      setText('ledgerSub', 'Last 12 months, newest first · ' + invs.length + ' invoices');
      renderLedger();
      // Recent invoices on the small business home page
      $('smbInvoices').innerHTML = invs.slice(-4).reverse().map(function (v) {
        var cls = v.state === 'Paid' ? 'ok' : (v.state === 'Overdue' ? 'bad' : 'info');
        return '<tr><td class="mono">' + esc(v.ref) + '</td><td>' + esc(v.period) + '</td><td class="num">' + gbp(v.gross) + '</td><td>' + esc(dShort(v.due)) + '</td><td><span class="chip ' + cls + '">' + v.state + '</span></td></tr>';
      }).join('') || '<tr><td colspan="5" class="muted">No invoices yet.</td></tr>';
    });
  }
  function renderLedger() {
    var tt = $('tt').value;
    var rows = billingRows.filter(function (t) { return tt === 'all' ? true : (tt === 'open' ? t.open : t.type === tt); });
    $('ledger').innerHTML = rows.map(function (t) {
      return '<tr><td>' + esc(dLong(t.d)) + '</td><td><span class="chip ' + (t.type === 'Payment' ? 'ok' : 'info') + '">' + t.type + '</span></td><td class="mono">' + esc(t.ref) + '</td><td><div>' + esc(t.desc) + '</div>' +
        (t.sub ? '<div class="sub' + (t.subBad ? ' bad' : '') + '">' + esc(t.sub) + '</div>' : '') + '</td><td class="num">' + (t.amt > 0 ? gbp(t.amt) : '') + '</td><td class="num good">' + (t.amt < 0 ? gbp(-t.amt) : '') + '</td><td class="num"><strong>' + gbp(t.bal) + '</strong></td></tr>';
    }).join('') || '<tr><td colspan="7" class="muted">No transactions of this type.</td></tr>';
  }
  function downloadCsv() {
    var lines = [['Date', 'Type', 'Reference', 'Details', 'Charged', 'Paid', 'Balance']].concat(billingRows.map(function (t) {
      return [dLong(t.d), t.type, t.ref, t.desc, t.amt > 0 ? t.amt.toFixed(2) : '', t.amt < 0 ? (-t.amt).toFixed(2) : '', t.bal.toFixed(2)];
    }));
    var csv = lines.map(function (l) { return l.map(function (c) { return '"' + String(c).replace(/"/g, '""') + '"'; }).join(','); }).join('\r\n');
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    a.download = 'statement-' + current.id + '.csv';
    a.click();
  }

  // ---------- events ----------
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-tab],[data-hist],[data-goto]');
    if (!t) return;
    if (t.hasAttribute('data-tab') || t.hasAttribute('data-goto')) { view = t.getAttribute('data-tab') || t.getAttribute('data-goto'); renderTabs(); window.scrollTo(0, 0); }
    if (t.hasAttribute('data-hist')) {
      var ref = t.getAttribute('data-hist');
      showHistory(ref);
      if (!$('trackCard').classList.contains('on')) { view = current.seg === 'SMB' ? 'home' : 'track'; renderTabs(); }
      $('trackCard').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });
  $('customer').addEventListener('change', function () { selectCustomer(this.value); });
  $('searchForm').addEventListener('submit', function (e) { e.preventDefault(); search(); });
  $('st').addEventListener('change', search);
  $('clearSearch').addEventListener('click', function () { $('q').value = ''; $('st').value = 'all'; clearHistory(); search(); });
  $('tt').addEventListener('change', renderLedger);
  $('downloadCsv').addEventListener('click', downloadCsv);

  // ---------- start ----------
  mountCharts();
  status('Signing in to Qlik and opening the app…');
  connect().then(function (d) {
    doc = d;
    return doc.unlockAll().then(function () { return doc.clearAll(false); }).then(loadCustomers);
  }).then(function () {
    var want = (location.hash || '').replace('#', '') || C.defaultCustomer;
    return selectCustomer(want);
  }).catch(function (e) {
    status('Could not connect to Qlik Cloud. Check that you can sign in to the tenant and have access to the app. (' + (e && e.message || e) + ')', true);
    console.error(e);
  });
})();
