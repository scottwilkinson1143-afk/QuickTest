// Settings for the Section Access test page. Nothing here is secret: the client secret and access code are kept in Azure.
window.TEST_CONFIG = {
  host: 'https://ukdemosaas.eu.qlikcloud.com',
  clientId: '01a2a22da15c62122231cfa0f0557e1a',
  appId: '8837342b-8f7c-4afb-8061-2f55f0e30797',
  tokenUrl: '/api/qlik-token',
  embedScript: 'https://cdn.jsdelivr.net/npm/@qlik/embed-web-components@1/dist/index.min.js',
  assistantId: 'bbb2c50c-c55e-4d65-9d0b-e32733b21dc7', // paste the Qlik Answers assistant's ID between the quotes
  accounts: ['ACC200201', 'ACC100101'],
  charts: [
    '794b431c-8c60-44c6-ad78-200ef4947388',
    '9ac9fb57-4d70-4662-8af4-cd97c1e1d2fc',
    'f0411caa-c407-45d7-be07-5bbaf2ed64cd'
  ]
};
