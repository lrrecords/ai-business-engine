const http = require('http');
const { randomUUID } = require('crypto');

const PORT = Number(process.env.PORT || 8787);
const HOST = process.env.HOST || '127.0.0.1';

const approvals = new Map();

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    'Content-Type': 'application/json; charset=utf-8',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
  });
  res.end(body);
}

function parseBody(req) {
  return new Promise((resolve, reject) => {
    let data = '';
    req.on('data', (chunk) => {
      data += chunk;
      if (data.length > 1_000_000) {
        reject(new Error('Request body too large'));
      }
    });
    req.on('end', () => {
      if (!data) {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(data));
      } catch {
        reject(new Error('Invalid JSON body'));
      }
    });
    req.on('error', reject);
  });
}

function getRoute(url) {
  const u = new URL(url, `http://${HOST}:${PORT}`);
  return { path: u.pathname, query: Object.fromEntries(u.searchParams.entries()) };
}

function createApproval(body) {
  const requestId = randomUUID();
  const createdAt = new Date().toISOString();
  const item = {
    requestId,
    status: 'pending',
    createdAt,
    updatedAt: createdAt,
    channel: body.channel || [],
    actionType: body.actionType || 'unspecified',
    risk: body.risk || 'medium',
    message: body.message || '',
    metadata: body.metadata || {},
    decision: null,
    reviewer: null,
  };
  approvals.set(requestId, item);
  return item;
}

function decideApproval(requestId, decision, reviewer) {
  const item = approvals.get(requestId);
  if (!item) {
    return null;
  }
  const normalized = String(decision || '').toLowerCase();
  if (normalized !== 'approved' && normalized !== 'rejected') {
    throw new Error('decision must be approved or rejected');
  }
  item.status = normalized;
  item.decision = normalized;
  item.reviewer = reviewer || 'local-tester';
  item.updatedAt = new Date().toISOString();
  approvals.set(requestId, item);
  return item;
}

function router(req, res) {
  if (req.method === 'OPTIONS') {
    sendJson(res, 204, {});
    return;
  }

  const { path, query } = getRoute(req.url || '/');

  if (req.method === 'GET' && path === '/health') {
    sendJson(res, 200, { status: 'ok', service: 'approval-gateway-mock' });
    return;
  }

  if (req.method === 'POST' && path === '/api/approvals') {
    parseBody(req)
      .then((body) => {
        const item = createApproval(body);
        sendJson(res, 201, item);
      })
      .catch((err) => sendJson(res, 400, { error: err.message }));
    return;
  }

  if (req.method === 'GET' && path === '/api/approvals/status') {
    const requestId = query.requestId;
    if (!requestId) {
      sendJson(res, 400, { error: 'requestId query parameter is required' });
      return;
    }
    const item = approvals.get(requestId);
    if (!item) {
      sendJson(res, 404, { error: 'approval request not found', requestId });
      return;
    }
    sendJson(res, 200, item);
    return;
  }

  if (req.method === 'POST' && path.startsWith('/api/approvals/') && path.endsWith('/decision')) {
    const parts = path.split('/').filter(Boolean);
    const requestId = parts.length >= 3 ? parts[2] : '';
    if (!requestId) {
      sendJson(res, 400, { error: 'requestId path parameter is required' });
      return;
    }
    parseBody(req)
      .then((body) => {
        const item = decideApproval(requestId, body.decision, body.reviewer);
        if (!item) {
          sendJson(res, 404, { error: 'approval request not found', requestId });
          return;
        }
        sendJson(res, 200, item);
      })
      .catch((err) => sendJson(res, 400, { error: err.message }));
    return;
  }

  if (req.method === 'GET' && path === '/api/approvals') {
    const items = Array.from(approvals.values());
    sendJson(res, 200, { count: items.length, items });
    return;
  }

  sendJson(res, 404, { error: 'not found', method: req.method, path });
}

const server = http.createServer(router);
server.listen(PORT, HOST, () => {
  // Keep startup output concise for terminal runners.
  console.log(`approval-gateway-mock listening on http://${HOST}:${PORT}`);
});
