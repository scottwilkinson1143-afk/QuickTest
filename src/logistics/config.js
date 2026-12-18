// Portal settings. The page uses the anonymous-access tenant by default (no sign-in).
// Add ?tenant=ukdemosaas to the page address to use the UKDemoSaaS tenant with Qlik sign-in instead.
(function () {
  var TENANTS = {
    // Phase 1: viewers sign in with Qlik through the OAuth single-page app client.
    ukdemosaas: {
      label: 'UKDemoSaaS (Qlik sign-in)',
      authType: 'Oauth2',
      host: 'https://ukdemosaas.eu.qlikcloud.com',
      clientId: 'a6c0a95b5e3ad86f95aa94a9de35c610',
      // Must be registered on the OAuth client exactly as written.
      redirectUri: 'https://witty-field-0c6615903.3.azurestaticapps.net/oauth-callback.html',
      appId: '5402c41f-1f75-4f61-ac3e-9c5627e16b24',
      appLink: 'https://ukdemosaas.eu.qlikcloud.com/sense/app/5402c41f-1f75-4f61-ac3e-9c5627e16b24'
    },
    // Phase 2: anyone can open the portal, no sign-in. Uses an anonymous OAuth client and the app's embed access code.
    anonymous: {
      label: 'Anonymous access',
      authType: 'anonymous',
      host: 'https://uk-presales-anon.se.qlikcloud.com',
      clientId: '01a144b83e5e8c200901d7edaab5eef9',
      accessCode: '1d4f5f09-ca34-401d-a7aa-7e189a14ca16.FvA8-0hvjkeyxRp81y2frKpiUjTeQWEoJ-bIK1yP9mU',
      appId: '81126425-b54d-4237-81f7-9e5cc176eba9',
      // Link to the full Qlik app, shown in the page footer.
      appLink: 'https://uk-presales-anon.se.qlikcloud.com/sense/app/81126425-b54d-4237-81f7-9e5cc176eba9?eac=1d4f5f09-ca34-401d-a7aa-7e189a14ca16.FvA8-0hvjkeyxRp81y2frKpiUjTeQWEoJ-bIK1yP9mU'
      // If this app's chart or master measure ids differ from the UKDemoSaaS app, add
      // objects: { ... } and/or measures: { ... } here with only the ids that differ.
    }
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

  var name = (new URLSearchParams(location.search).get('tenant') || '').toLowerCase();
  if (!TENANTS[name]) name = 'anonymous';
  var t = TENANTS[name], c = {};
  Object.keys(shared).forEach(function (k) { c[k] = shared[k]; });
  Object.keys(t).forEach(function (k) {
    c[k] = (k === 'objects' || k === 'measures') ? Object.assign({}, shared[k], t[k]) : t[k];
  });
  c.tenant = name;
  c.anonymous = t.authType === 'anonymous';
  window.PORTAL_CONFIG = c;

  // Load qlik-embed for the chosen tenant.
  var s = document.createElement('script');
  s.crossOrigin = 'anonymous';
  s.type = 'application/javascript';
  s.src = 'https://cdn.jsdelivr.net/npm/@qlik/embed-web-components@1/dist/index.min.js';
  s.setAttribute('data-host', c.host);
  s.setAttribute('data-client-id', c.clientId);
  if (c.anonymous) {
    s.setAttribute('data-auth-type', 'anonymous');
    s.setAttribute('data-access-code', c.accessCode);
  } else {
    s.setAttribute('data-auth-type', 'Oauth2');
    s.setAttribute('data-redirect-uri', c.redirectUri);
    s.setAttribute('data-access-token-storage', 'session');
    s.setAttribute('data-auto-redirect', 'true');
  }
  document.head.appendChild(s);
})();
