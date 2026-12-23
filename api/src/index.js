const { app } = require('@azure/functions');
const { handleTokenRequest } = require('./token');

app.http('qlik-token', {
  route: 'qlik-token',
  methods: ['POST'],
  authLevel: 'anonymous',
  handler: (request, context) => handleTokenRequest(request, context, process.env, fetch),
});
