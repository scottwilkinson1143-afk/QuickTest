// Portal settings: UKDemoSaaS, signed in as each account's own Qlik user (OAuth impersonation through /api/qlik-token).
// Nothing here is secret: the OAuth client secret and the access code are kept in the Azure settings.
(function () {
  var tenant = {
    host: 'https://ukdemosaas.eu.qlikcloud.com',
    clientId: '01a2a22da15c62122231cfa0f0557e1a',
    // App with Section Access: each account's Qlik user only ever loads its own rows.
    appId: '8837342b-8f7c-4afb-8061-2f55f0e30797',
    tokenUrl: '/api/qlik-token',
    // Access code: 'auto' signs straight in when the sign-in service allows it, and asks for the code
    // only if the service says one is needed (PORTAL_ACCESS_CODE set in Azure). true always asks, false never does.
    askCode: 'auto',
    // Qlik Answers assistant shown behind the "Ask" button. Leave empty to hide the button.
    assistantId: 'bbb2c50c-c55e-4d65-9d0b-e32733b21dc7',
    // 'wide': a wide pop-up that tries to stretch Qlik's assistant column. 'fit': a narrow pop-up sized to Qlik's own column.
    assistantWidth: 'wide',
    // The Explore tab opens this sheet first; it lists the other published sheets as buttons.
    appSheets: { all: '1a25bdf9-e105-4c1b-b1d4-421e9c7fd1ab', smb: '', ent: '', int: '' },
    exploreUi: 'analytics/sheet',
    // "AI summary inputs" feeds the daily summaries and is not for customers.
    hideSheets: ['13b9c7bd-b2fd-4100-95a5-47c13d98f98b'],
    // Accounts on the launcher. Only accounts with a Qlik user (Azure setting PORTAL_ACCOUNTS) can sign in;
    // set ready: false for the others so they show as "coming soon".
    accounts: [
      { id: 'ACC100101', name: 'Cobble Lane Books', seg: 'SMB', user: 'Ellie Marsh', title: 'Owner', tenancy: 'SHARED', billing: 'MONTHLY', terms: 30, industry: 'Retail - Books', sites: 1, sla: 0.95, ready: true },
      { id: 'ACC100102', name: 'Hartley & Finch Ceramics', seg: 'SMB', user: 'Martin Hartley', title: 'Director', tenancy: 'SHARED', billing: 'WEEKLY', terms: 30, industry: 'Homeware - Ceramics', sites: 1, sla: 0.95, ready: true },
      { id: 'ACC100103', name: 'Northern Pedal Co.', seg: 'SMB', user: 'Jess Whitaker', title: 'Founder', tenancy: 'SHARED', billing: 'MONTHLY', terms: 30, industry: 'Retail - Cycling', sites: 1, sla: 0.95, ready: true },
      { id: 'ACC100104', name: 'Little Thistle Gifts', seg: 'SMB', user: 'Fiona Grant', title: 'Owner', tenancy: 'SHARED', billing: 'MONTHLY', terms: 30, industry: 'Retail - Gifts', sites: 1, sla: 0.95, ready: true },
      { id: 'ACC200201', name: 'Meridian Home & Living', seg: 'ENT_ANALYTICS', user: 'Claire Donnelly', title: 'Head of Logistics', tenancy: 'DEDICATED', billing: 'MONTHLY', terms: 30, industry: 'Retail - Home & Furniture', sites: 3, sla: 0.96, ready: true },
      { id: 'ACC200202', name: 'Calder Health Supplies', seg: 'ENT_ANALYTICS', user: 'Dr Amira Haddad', title: 'Operations Director', tenancy: 'DEDICATED', billing: 'MONTHLY', terms: 30, industry: 'Healthcare - Medical Supplies', sites: 2, sla: 0.97, ready: true },
      { id: 'ACC300301', name: 'Vantage Electricals Group', seg: 'ENT_INTEGRATION', user: 'Ravi Menon', title: 'Lead Data Engineer', tenancy: 'DEDICATED', billing: 'MONTHLY', terms: 45, industry: 'Retail - Consumer Electronics', sites: 2, sla: 0.955, ready: true }
    ]
  };

  var shared = {
    customerField: 'Account Number',
    defaultCustomer: 'ACC100101',
    // Charts on the app's "Web portal" sheet.
    objects: {
      onTimeWeekly: '794b431c-8c60-44c6-ad78-200ef4947388',
      onTimeMonthly: 'ff7860c7-4434-4db8-88b6-2fe9c0f58873',
      onTimeRegion: '9b2447d5-4de6-4485-9996-aa5eb18498d2',
      siteTable: 'd10f41c5-b441-40a5-a512-48262028aa80',
      invoicedByMonth: '9ac9fb57-4d70-4662-8af4-cd97c1e1d2fc',
      claimsByMonth: 'f0411caa-c407-45d7-be07-5bbaf2ed64cd',
      feedSuccess: 'dd6bd9eb-6dd3-4fef-82b7-76140a2d11b6',
      feedTable: 'cfcdaf5c-456c-4e80-b641-471af5aa27a9'
    },
    // Master measures (library ids) used for KPI tiles.
    measures: {
      shipments: '5cf8ad9a-f8a9-4336-9e1a-40cc41dd30a6',
      onTime: '7fd6b1a8-b665-4012-bb0a-b0b40dbfac17',
      slaTarget: '42d50888-9cee-4bc2-89b4-5fd127fb20e9',
      slaGap: '01811716-9756-410c-8a75-d5aebe69f8b3',
      firstAttempt: '41aa22f0-fb5d-471f-a28c-8557a44e2799',
      inTransit: '387fdb68-d5a0-434c-8c58-e3a775c7d04e',
      revenuePerParcel: 'ea0a4c08-772f-4b9e-b3c6-9d455980329f',
      claimsPer1000: '25c7f66a-84b5-465e-9dc0-e2067fb52f96',
      claims: '24e7588d-dae0-4864-9ee8-e089f6b6b028',
      openClaims: 'bf33d2fd-12b5-4ab7-838b-8980e270ccaa',
      claimResolutionDays: '8dcfc6c3-dc7a-43e4-9d1d-9b0452da2eb2',
      claimedValue: '3b7eb63c-acf7-4777-95c7-ef8bc410df6b',
      unackAlerts: '70e14cf5-c970-4486-8d81-01c026a832c8',
      outstanding: 'e29df535-c389-471b-9ba1-31b543c33986',
      overdue: '204d6969-fab9-4a36-9e34-ea191a9eac6a',
      avgDaysToPay: '3b96ed6b-6526-452a-bf8f-80835b7eae0b',
      paidOnTime: '9430f7c8-16b8-4655-816d-ce01f285e023',
      claimCredits: '53d4a24b-94af-488f-98c9-ecf32671a152',
      feedRuns: '3f601cc6-bf2f-4ff1-bb79-3870085e5f70',
      feedSuccess: 'dfb4162d-649f-4dcb-b6d4-ecee7848e6de',
      feedRows: '369dcb35-e39f-47b8-8890-edc0c0203826',
      dataCompleteTo: '43c37ca6-6b68-4fb6-922b-7842ba900cb2'
    }
  };

  var c = {};
  Object.keys(shared).forEach(function (k) { c[k] = shared[k]; });
  Object.keys(tenant).forEach(function (k) { c[k] = tenant[k]; });
  c.tenant = 'ukdemosaas';
  c.anonymous = false;
  window.PORTAL_CONFIG = c;

  // ---------- sign-in ----------
  // The launcher checks the access code and stores it for this browser tab only (sessionStorage).
  // Each portal page asks /api/qlik-token for a token for its account; qlik-embed calls getAccessToken
  // again by name whenever the token runs out.
  var KEY = 'portalSignIn';
  var auth = window.PORTAL_AUTH = {
    get: function () { try { return JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch (e) { return null; } },
    set: function (v) { sessionStorage.setItem(KEY, JSON.stringify(v)); },
    clear: function () { sessionStorage.removeItem(KEY); },
    request: function (account, code) {
      return fetch(c.tokenUrl, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(code ? { account: account, code: code } : { account: account }) })
        .then(function (r) {
          return r.json().catch(function () { return null; }).then(function (b) {
            if (!r.ok || !b || !b.accessToken) { var e = new Error((b && b.error) || 'The sign-in service did not answer properly (' + r.status + ').'); e.status = r.status; throw e; }
            return b;
          });
        });
    }
  };
  window.getAccessToken = function () {
    var s = auth.get();
    if (!s || !s.account || (c.askCode === true && !s.code)) { location.replace('launcher.html'); return Promise.reject(new Error('Not signed in')); }
    // Use the token the launcher already fetched, once, while it is still fresh.
    if (s.token && s.expires > Date.now() + 60000) { var t = s.token; delete s.token; auth.set(s); return Promise.resolve(t); }
    return auth.request(s.account, s.code).then(function (b) { return b.accessToken; }, function (e) {
      if (e.status === 401 || e.status === 403) { auth.clear(); location.replace('launcher.html?signin=expired'); }
      throw e;
    });
  };

  // Portal pages only: load qlik-embed for the signed-in account. The launcher needs no Qlik session.
  if (window.PORTAL_PAGE === 'launcher') return;
  var s0 = auth.get(), want = (location.hash || '').replace('#', '');
  if (!s0 || !s0.account || (want && want !== s0.account)) { location.replace('launcher.html'); return; }
  if (!want) history.replaceState(null, '', '#' + s0.account);
  var s = document.createElement('script');
  s.crossOrigin = 'anonymous';
  s.type = 'application/javascript';
  s.src = 'https://cdn.jsdelivr.net/npm/@qlik/embed-web-components@1/dist/index.min.js';
  s.setAttribute('data-host', c.host);
  s.setAttribute('data-client-id', c.clientId);
  s.setAttribute('data-auth-type', 'Oauth2');
  s.setAttribute('data-get-access-token', 'getAccessToken');
  document.head.appendChild(s);
})();
