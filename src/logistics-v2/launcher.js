// Launcher: lists the demo accounts (from config.js), checks the access code and signs in as the chosen account's Qlik user.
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
  var layout = 'challenger.html'; // the portal page every account opens

  function href(id) { return layout + '#' + encodeURIComponent(id); }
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
          var tag = 'a';
          return '<' + tag + ' class="card acct' + (a.ready === false ? ' soon' : '') + '"' + (a.ready === false ? ' aria-disabled="true"' : ' href="' + esc(href(a.id)) + '"') + ' data-id="' + esc(a.id) + '">' +
            '<div class="acct-head"><h3>' + esc(a.name) + '</h3><span class="mono small muted">' + esc(a.id) + '</span></div>' +
            '<dl class="facts">' + facts.map(function (f) { return '<dt>' + esc(f[0]) + '</dt><dd>' + esc(f[1]) + '</dd>'; }).join('') + '</dl>' +
            '<div class="acct-foot"><span class="small">Signs in as <strong>' + esc(a.user) + '</strong>' + (a.title && a.title !== '-' ? ', ' + esc(a.title) : '') + '</span>' + (a.ready === false ? '<span class="small muted">Coming soon</span>' : '<span class="go">Sign in →</span>') + '</div></' + tag + '>';
        }).join('') + '</div></section>';
    }).join('');
  }

  function status(msg, bad) { var el = $('status'); el.hidden = !msg; el.textContent = msg || ''; el.className = 'notice' + (bad ? ' bad' : ''); }

  // Signing in: check the code by asking for this account's token, keep both for this tab, then open the portal.
  var A = window.PORTAL_AUTH, busy = false;
  document.addEventListener('click', function (e) {
    var card = e.target.closest('a.acct'); if (!card) return;
    if (card.classList.contains('soon')) { e.preventDefault(); status(card.getAttribute('data-id') + ' is not set up to sign in yet.'); return; }
    e.preventDefault();
    if (busy) return;
    var id = card.getAttribute('data-id'), code = C.askCode === false ? '' : $('code').value.trim();
    if (C.askCode === true && !code) { status('Enter the demo access code first.', true); $('code').focus(); return; }
    busy = true; card.classList.add('busy');
    status('Signing in as ' + id + '…');
    A.request(id, code).then(function (b) {
      A.set({ account: id, code: code, token: b.accessToken, expires: Date.now() + (Number(b.expiresIn) || 3600) * 1000 });
      location.href = href(id);
    }).catch(function (err) {
      busy = false; card.classList.remove('busy');
      if (err.status === 401 && C.askCode === 'auto' && $('signin').hidden) { $('signin').hidden = false; $('code').focus(); status('This demo needs an access code. Enter it, then pick the account again.'); return; }
      status(err.status === 401 ? (C.askCode === false ? 'The sign-in service still expects an access code.' : 'That access code is not correct.') : err.status === 403 ? 'This account cannot sign in yet.' : err.message, true);
    });
  });
  $('signin').addEventListener('submit', function (e) { e.preventDefault(); });

  A.clear(); // arriving here means logged off
  if (C.askCode !== true) $('signin').hidden = true;
  if (/signin=expired/.test(location.search)) status('Your sign-in has ended. Pick the account again.', true);
  render(C.accounts.slice().sort(function (a, b) {
    var o = { SMB: 1, ENT_ANALYTICS: 2, ENT_INTEGRATION: 3 };
    return (o[a.seg] || 9) - (o[b.seg] || 9) || a.id.localeCompare(b.id);
  }));
})();
