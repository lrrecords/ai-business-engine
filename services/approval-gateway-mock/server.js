const http = require('http');
const { randomUUID } = require('crypto');

const PORT = Number(process.env.PORT || 8787);
const HOST = process.env.HOST || '127.0.0.1';

const approvals = new Map();
const escalations = [];

function normalizeDecision(value) {
  const normalized = String(value || '').toLowerCase();
  if (normalized === 'approved' || normalized === 'rejected') {
    return normalized;
  }
  return '';
}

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
    simulate: {
      decision: normalizeDecision(body.simulateDecision),
      delaySeconds: Number(body.simulateDelaySeconds || 0),
    },
  };
  approvals.set(requestId, item);

  const simulateDecision = item.simulate.decision;
  const simulateDelaySeconds = item.simulate.delaySeconds;
  if (simulateDecision && Number.isFinite(simulateDelaySeconds) && simulateDelaySeconds >= 0) {
    setTimeout(() => {
      // Best-effort simulation for local testing. If already decided, do nothing.
      const latest = approvals.get(requestId);
      if (!latest || latest.status !== 'pending') {
        return;
      }
      decideApproval(requestId, simulateDecision, 'mock-auto-simulator');
    }, simulateDelaySeconds * 1000);
  }

  return item;
}

function decideApproval(requestId, decision, reviewer) {
  const item = approvals.get(requestId);
  if (!item) {
    return null;
  }
  const normalized = normalizeDecision(decision);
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

  if (req.method === 'POST' && path === '/api/approvals/simulate') {
    parseBody(req)
      .then((body) => {
        const item = createApproval({
          channel: body.channel || ['telegram', 'whatsapp'],
          actionType: body.actionType || 'simulated_approval',
          risk: body.risk || 'low',
          message: body.message || 'Simulated approval request',
          metadata: body.metadata || {},
          simulateDecision: body.simulateDecision || '',
          simulateDelaySeconds: body.simulateDelaySeconds || 0,
        });
        sendJson(res, 201, item);
      })
      .catch((err) => sendJson(res, 400, { error: err.message }));
    return;
  }

  if (req.method === 'POST' && path === '/api/escalations') {
    parseBody(req)
      .then((body) => {
        const item = {
          escalationId: randomUUID(),
          createdAt: new Date().toISOString(),
          severity: body.severity || 'high',
          channel: body.channel || ['telegram', 'whatsapp'],
          message: body.message || 'Escalation triggered',
          metadata: body.metadata || {},
        };
        escalations.push(item);
        sendJson(res, 201, item);
      })
      .catch((err) => sendJson(res, 400, { error: err.message }));
    return;
  }

  if (req.method === 'GET' && path === '/api/escalations') {
    sendJson(res, 200, { count: escalations.length, items: escalations });
    return;
  }

  sendJson(res, 404, { error: 'not found', method: req.method, path });
}

const server = http.createServer(router);
server.listen(PORT, HOST, () => {
  // Keep startup output concise for terminal runners.
  console.log(`approval-gateway-mock listening on http://${HOST}:${PORT}`);
});
