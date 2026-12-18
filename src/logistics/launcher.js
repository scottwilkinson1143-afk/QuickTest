// Launcher: lists the demo accounts from the Qlik app and opens the portal for the one picked.
(function () {
  var C = window.PORTAL_CONFIG;
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  var SEGMENTS = {
    SMB: { name: 'Small business', bg: '#dbf1d7',
      blurb: 'Sends a modest number of parcels and wants the essentials: where are my parcels, what needs attention, claims, and what do I owe.',
      sees: ['Overview of parcels on the way and needing attention', 'Parcel tracking with scan history', 'Claims', 'Statement, charges and itemised bill'] },
    ENT_ANALYTICS: { name: 'Enterprise analytics', bg: '#d5ecfa',
      blurb: 'A large shipper with several collection sites that wants tailored analytics on delivery performance against its SLA.',
      sees: ['Performance against SLA by week, region and site', 'Parcel tracking, alerts and team notes', 'Claims', 'Statement, charges and itemised bill'] },
    ENT_INTEGRATION: { name: 'Enterprise integration', bg: '#f2eff1',
      blurb: 'Takes its delivery data as raw feeds into its own systems, so it uses the portal for tracking, claims and billing rather than dashboards.',
      sees: ['Parcel tracking with scan history', 'Claims', 'Statement, charges and itemised bill'] }
  };
  var layout = 'challenger.html';

  function connect() {
    var slot = $('anchorSlot'), el = document.createElement('qlik-embed');
    el.setAttribute('ui', 'analytics/chart');
    el.setAttribute('app-id', C.appId);
    el.setAttribute('object-id', C.objects[slot.getAttribute('data-obj')]);
    el.id = 'anchor';
    slot.appendChild(el);
    return customElements.whenDefined('qlik-embed').then(function () {
      var tries = 0;
      return (function attempt() {
        return Promise.resolve().then(function () { return el.getRefApi(); })
          .then(function (ref) { return ref.getDoc(); })
          .catch(function (e) { if (++tries > 20) throw e; return new Promise(function (r) { setTimeout(r, 500); }).then(attempt); });
      })();
    });
  }

  function loadAccounts(doc) {
    var dims = ['Account Number', 'Customer Name', 'Segment Code', 'Segment (Sorted)'];
    var meas = ["Only({1<[Is Admin]={'Yes'}>} [User Name])", "Only({1<[Is Admin]={'Yes'}>} [Job Title])", 'Only({1} [Tenancy Model])',
      'Only({1} [Billing Frequency])', 'Only({1} [Payment Terms (Days)])', 'Only({1} [Industry])', 'Count({1} DISTINCT [Collection Site])', 'Only({1} [SLA Target %])'];
    var def = { qInfo: { qType: 'launcher-cube' }, qHyperCubeDef: {
      qDimensions: dims.map(function (f) { return { qDef: { qFieldDefs: [f] }, qNullSuppression: true }; }),
      qMeasures: meas.map(function (m) { return { qDef: { qDef: m } }; }),
      qInitialDataFetch: [{ qTop: 0, qLeft: 0, qWidth: dims.length + meas.length, qHeight: 100 }] } };
    return doc.unlockAll().then(function () { return doc.clearAll(false); })
      .then(function () { return doc.createSessionObject(def); })
      .then(function (o) { return o.getLayout(); })
      .then(function (l) {
        doc.destroySessionObject(l.qInfo.qId).catch(function () {});
        var page = l.qHyperCube.qDataPages[0];
        return (page ? page.qMatrix : []).map(function (x) {
          var n = function (c) { return typeof c.qNum === 'number' ? c.qNum : NaN; };
          return { id: x[0].qText, name: x[1].qText, seg: x[2].qText, order: n(x[3]), user: x[4].qText, title: x[5].qText,
            tenancy: x[6].qText, billing: x[7].qText, terms: n(x[8]), industry: x[9].qText, sites: n(x[10]), sla: n(x[11]) };
        }).sort(function (a, b) { return a.order - b.order || a.id.localeCompare(b.id); });
      });
  }

  function href(id) { return layout + location.search + '#' + encodeURIComponent(id); }
  function cap(s) { s = String(s || '').toLowerCase(); return s.charAt(0).toUpperCase() + s.slice(1); }

  function render(accounts) {
    var order = [];
    accounts.forEach(function (a) { if (order.indexOf(a.seg) < 0) order.push(a.seg); });
    $('segments').innerHTML = order.map(function (code) {
      var s = SEGMENTS[code] || { name: code, bg: '#eef1f5', blurb: '', sees: [] };
      var list = accounts.filter(function (a) { return a.seg === code; });
      return '<section class="seg-block"><div class="seg-head"><h2><span class="pill" style="background:' + s.bg + '">' + esc(s.name) + '</span></h2>' +
        '<p class="muted">' + esc(s.blurb) + '</p><p class="small muted">In the portal: ' + esc(s.sees.join(' · ')) + '</p></div>' +
        '<div class="acct-grid">' + list.map(function (a) {
          var facts = [
            ['Industry', a.industry],
            ['Collection sites', isNaN(a.sites) ? '' : String(a.sites)],
            ['Billing', cap(a.billing) + (isNaN(a.terms) ? '' : ', ' + a.terms + ' days to pay')],
            ['Tenancy', /shared/i.test(a.tenancy) ? 'Shared tenant' : 'Dedicated tenant'],
            ['SLA target', isNaN(a.sla) ? '' : (a.sla <= 1 ? (a.sla * 100) : a.sla).toFixed(0) + '% on time']
          ].filter(function (f) { return f[1] && f[1] !== '-'; });
          return '<a class="card acct" href="' + esc(href(a.id)) + '" data-id="' + esc(a.id) + '">' +
            '<div class="acct-head"><h3>' + esc(a.name) + '</h3><span class="mono small muted">' + esc(a.id) + '</span></div>' +
            '<dl class="facts">' + facts.map(function (f) { return '<dt>' + esc(f[0]) + '</dt><dd>' + esc(f[1]) + '</dd>'; }).join('') + '</dl>' +
            '<div class="acct-foot"><span class="small">Log in as <strong>' + esc(a.user) + '</strong>' + (a.title && a.title !== '-' ? ', ' + esc(a.title) : '') + '</span><span class="go">View account →</span></div></a>';
        }).join('') + '</div></section>';
    }).join('');
  }

  // Layout toggle: changes where every account card opens.
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-layout]'); if (!b) return;
    layout = b.getAttribute('data-layout');
    document.querySelectorAll('[data-layout]').forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); });
    document.querySelectorAll('a.acct').forEach(function (a) { a.setAttribute('href', href(a.getAttribute('data-id'))); });
  });

  connect().then(loadAccounts).then(function (accounts) {
    render(accounts);
    $('status').hidden = true;
  }).catch(function (e) {
    var s = $('status'); s.className = 'notice bad';
    s.textContent = 'Could not read the accounts from Qlik Cloud. (' + (e && e.message || e) + ')';
    console.error(e);
  });
})();
