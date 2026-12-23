const { createHash, timingSafeEqual } = require('node:crypto');

const REQUIRED_SETTINGS = [
  'QLIK_TENANT_HOST',
  'QLIK_CLIENT_ID',
  'QLIK_CLIENT_SECRET',
  'PORTAL_ACCOUNTS',
];

const reply = (status, jsonBody) => ({
  status,
  jsonBody,
  headers: { 'Cache-Control': 'no-store' },
});

// Hashing first gives equal lengths, which timingSafeEqual needs.
const digest = (text) => createHash('sha256').update(text).digest();
const sameText = (a, b) => timingSafeEqual(digest(a), digest(b));

async function handleTokenRequest(request, context, settings, fetchFn) {
  const missing = REQUIRED_SETTINGS.filter((name) => !settings[name]);
  // Without an access code anyone can get a token, so the scope must have been chosen on purpose.
  if (!settings.PORTAL_ACCESS_CODE && !settings.QLIK_TOKEN_SCOPE) missing.push('PORTAL_ACCESS_CODE or QLIK_TOKEN_SCOPE');
  if (missing.length > 0) {
    context.error(`Missing application settings: ${missing.join(', ')}`);
    return reply(500, { error: 'The token service is not set up yet.' });
  }

  let body;
  try {
    body = await request.json();
  } catch {
    return reply(400, { error: 'The request must be JSON.' });
  }

  // Remove PORTAL_ACCESS_CODE in Azure to open the portal to anyone. QLIK_TOKEN_SCOPE must then be set.
  const accessCode = settings.PORTAL_ACCESS_CODE;
  if (accessCode && (typeof body?.code !== 'string' || !sameText(body.code, accessCode))) {
    return reply(401, { error: 'The access code is not correct.' });
  }

  // Only listed accounts are allowed, so the page can never ask for another Qlik user.
  const accounts = settings.PORTAL_ACCOUNTS.split(',').map((account) => account.trim()).filter(Boolean);
  if (!accounts.includes(body?.account)) {
    return reply(403, { error: 'This account is not available.' });
  }

  let response;
  try {
    response = await fetchFn(`https://${settings.QLIK_TENANT_HOST}/oauth/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        client_id: settings.QLIK_CLIENT_ID,
        client_secret: settings.QLIK_CLIENT_SECRET,
        grant_type: 'urn:qlik:oauth:user-impersonation',
        user_lookup: { field: 'subject', value: `logistics_${body.account}` },
        // QLIK_TOKEN_SCOPE narrows what a visitor's token can do. Its scopes must also be allowed on the OAuth client.
        scope: settings.QLIK_TOKEN_SCOPE || 'user_default',
      }),
    });
  } catch (error) {
    context.error(`Could not reach Qlik: ${error.message}`);
    return reply(502, { error: 'Qlik could not be reached.' });
  }

  if (!response.ok) {
    context.error(`Qlik refused the token request: ${response.status} ${await response.text()}`);
    return reply(502, { error: 'Qlik refused the sign-in.' });
  }

  const token = await response.json();
  return reply(200, { accessToken: token.access_token, expiresIn: token.expires_in });
}

module.exports = { handleTokenRequest };
