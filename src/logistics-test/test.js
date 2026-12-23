(function () {
  const C = window.TEST_CONFIG;
  const $ = (id) => document.getElementById(id);
  const say = (text) => { $('status').textContent = text; };
  let account = '';
  let code = '';

  C.accounts.forEach((id) => $('account').add(new Option(id, id)));
  $('again').addEventListener('click', () => location.reload());

  async function requestToken() {
    const response = await fetch(C.tokenUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account, code }),
    });
    const reply = await response.json().catch(() => null);
    if (!response.ok || !reply?.accessToken) {
      throw new Error(reply?.error || `The token service did not answer properly (${response.status}).`);
    }
    return reply.accessToken;
  }

  // qlik-embed calls this by name, now and again whenever the token runs out.
  let firstToken = null;
  window.getAccessToken = async () => {
    const token = firstToken || await requestToken();
    firstToken = null;
    return token;
  };

  function loadQlikEmbed() {
    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.crossOrigin = 'anonymous';
      script.src = C.embedScript;
      script.dataset.host = C.host;
      script.dataset.clientId = C.clientId;
      script.dataset.authType = 'Oauth2';
      script.dataset.getAccessToken = 'getAccessToken';
      script.onload = resolve;
      script.onerror = () => reject(new Error('The Qlik script could not be loaded.'));
      document.head.append(script);
    });
  }

  function addChart(id) {
    const box = document.createElement('div');
    const chart = document.createElement('qlik-embed');
    chart.setAttribute('ui', 'analytics/chart');
    chart.setAttribute('app-id', C.appId);
    chart.setAttribute('object-id', id);
    box.append(chart);
    $('charts').append(box);
    return chart;
  }

  function addAssistant() {
    const other = C.accounts.find((id) => id !== account);
    $('otherAccount').textContent = `How many shipments does account ${other} have?`;
    const assistant = document.createElement('qlik-embed');
    assistant.setAttribute('ui', 'ai/agentic-assistant');
    assistant.setAttribute('assistant-id', C.assistantId);
    assistant.setAttribute('appearance', 'qlik-light');
    $('assistant').append(assistant);
    $('answers').hidden = false;
  }

  async function getDoc(chart) {
    await customElements.whenDefined('qlik-embed');
    for (let attempt = 1; ; attempt += 1) {
      try {
        return await (await chart.getRefApi()).getDoc();
      } catch (error) {
        if (attempt === 40) throw error;
        await new Promise((resolve) => setTimeout(resolve, 500));
      }
    }
  }

  // {1} ignores selections, so these show everything the user is allowed to see.
  async function readFacts(doc) {
    const expressions = [
      "Concat({1} DISTINCT [Account Number], ', ')",
      "Concat({1} DISTINCT [Customer Name], ', ')",
      'Sum({1} [Shipment Counter])',
      'Count({1} [Account Status])',
      '[Claims]',
      '[Open Claims]',
      '[Outstanding Balance]',
    ];
    const object = await doc.createSessionObject({
      qInfo: { qType: 'section-access-test' },
      qHyperCubeDef: {
        qMeasures: expressions.map((qDef) => ({ qDef: { qDef } })),
        qInitialDataFetch: [{ qTop: 0, qLeft: 0, qWidth: expressions.length, qHeight: 1 }],
      },
    });
    const layout = await object.getLayout();
    return layout.qHyperCube.qDataPages[0].qMatrix[0];
  }

  function addCheck(name, seen, passed) {
    const row = $('checks').insertRow();
    [name, seen].forEach((text) => { row.insertCell().textContent = text; });
    const result = row.insertCell();
    if (passed !== undefined) {
      result.textContent = passed ? 'Pass' : 'Fail';
      result.className = passed ? 'pass' : 'fail';
    }
  }

  $('form').addEventListener('submit', async (event) => {
    event.preventDefault();
    account = $('account').value;
    code = $('code').value;
    $('open').disabled = true;
    say('Signing in…');
    try {
      firstToken = await requestToken();
    } catch (error) {
      say(error.message);
      $('open').disabled = false;
      return;
    }

    // One page load is one Qlik user, so changing account starts again.
    $('open').hidden = true;
    $('again').hidden = false;
    $('account').disabled = true;
    $('code').disabled = true;
    say('Signed in. Opening the app…');
    try {
      await loadQlikEmbed();
      const charts = C.charts.map(addChart);
      const [accounts, customers, shipments, statuses, claims, openClaims, balance] = await readFacts(await getDoc(charts[0]));
      const statusVisible = Number(statuses.qNum) > 0;
      addCheck('Accounts visible', accounts.qText, accounts.qText === account);
      addCheck('Customers visible', customers.qText);
      addCheck('Shipments', shipments.qText);
      addCheck('Claims raised', claims.qText);
      addCheck('Open claims', openClaims.qText);
      addCheck('Outstanding balance', `£${Number(balance.qNum).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
      addCheck('Internal account status', statusVisible ? 'Visible' : 'Hidden', !statusVisible);
      $('results').hidden = false;
      if (C.assistantId) addAssistant();
      say(`Connected as the user for ${account}.`);
    } catch (error) {
      console.error(error);
      say(`Signed in, but the app did not open: ${error?.message || error}`);
    }
  });
}());
