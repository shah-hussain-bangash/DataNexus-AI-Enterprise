const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const { NextRequest } = require('next/server');

// Execute the actual TypeScript handlers with only their upstream fetch replaced.
// No API server, provider credentials or live data are needed.
function loadHandler(file, fetchImpl = async () => { throw Error('Unexpected fetch'); }) {
  const source = readFileSync(resolve(__dirname, '..', file), 'utf8');
  const { outputText } = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  });
  const sandbox = {
    exports: {}, require, URL, AbortSignal, fetch: fetchImpl,
    process: { env: {
      API_INTERNAL_URL: 'http://api.test:8000',
      DATANEXUS_PUBLIC_ORIGIN: 'http://portal.test', NODE_ENV: 'production',
    } },
  };
  vm.runInNewContext(outputText, sandbox, { filename: file });
  return sandbox.exports;
}

function request(path, token) {
  return new NextRequest(`http://portal.test${path}`, {
    headers: token ? { cookie: `datanexus_session=${token}` } : {},
  });
}
const portal = 'app/api/portal/[...path]/route.ts';
const context = (...path) => ({ params: Promise.resolve({ path }) });

test('anonymous data requests are denied before upstream access', async () => {
  const { GET } = loadHandler(portal);
  const response = await GET(request('/api/portal/overview'), context('overview'));
  assert.equal(response.status, 401);
});

test('unknown routes cannot turn the portal into an arbitrary proxy', async () => {
  const { GET } = loadHandler(portal);
  const response = await GET(request('/api/portal/admin', 'test-token'), context('admin'));
  assert.equal(response.status, 404);
});

test('async route params preserve the historical route and bearer token', async () => {
  let calls = 0;
  const { GET } = loadHandler(portal, async (url, options) => {
    calls++;
    assert.equal(url.href, 'http://api.test:8000/api/v1/nyc-tlc/reporting');
    assert.equal(options.headers.Authorization, 'Bearer test-token');
    assert.equal(options.cache, 'no-store');
    assert.ok(options.signal);
    return Response.json({ daily: [{ distance_sum: 3.5 }] });
  });
  const response = await GET(request('/api/portal/nyc-tlc/reporting', 'test-token'), context('nyc-tlc', 'reporting'));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');
  assert.equal((await response.json()).daily[0].distance_sum, 3.5);
  assert.equal(calls, 1);
});

test('event search remains bounded and untrusted query parameters are excluded', async () => {
  const { GET } = loadHandler(portal, async url => {
    assert.equal(url.searchParams.get('q').length, 80);
    assert.equal(url.searchParams.get('limit'), '100');
    assert.equal(url.searchParams.has('tenant_id'), false);
    return Response.json({ events: [] });
  });
  const response = await GET(request(`/api/portal/events?q=${'a'.repeat(200)}&tenant_id=other&limit=999999`, 'test-token'), context('events'));
  assert.equal(response.status, 200);
});

test('upstream rejects an invalid token and clears the local cookie', async () => {
  const { GET } = loadHandler(portal, async () => Response.json({ error: 'Unauthorized' }, { status: 401 }));
  const response = await GET(request('/api/portal/overview', 'invalid'), context('overview'));
  assert.equal(response.status, 401);
  assert.match(response.headers.get('set-cookie'), /Max-Age=0/);
});

test('upstream failure yields unavailable without leaking internal error text', async () => {
  const { GET } = loadHandler(portal, async () => { throw Error('private-upstream-detail'); });
  const response = await GET(request('/api/portal/overview', 'test-token'), context('overview'));
  assert.equal(response.status, 503);
  assert.equal((await response.json()).error, 'Portal API unavailable');
});

test('proxy retains the anonymous landing page redirect', () => {
  const { proxy, config } = loadHandler('proxy.ts');
  const response = proxy(request('/'));
  assert.equal(response.status, 307);
  assert.equal(response.headers.get('location'), 'http://portal.test/sign-in');
  assert.equal(config.matcher.join(','), '/');
  assert.equal(proxy(request('/', 'test-token')).headers.get('x-middleware-next'), '1');
});

test('sign-in rejects a foreign origin before contacting the auth server', async () => {
  const { POST } = loadHandler('app/api/auth/login/route.ts');
  const response = await POST(new NextRequest('http://portal.test/api/auth/login', {
    method: 'POST', headers: { origin: 'http://foreign.test' },
    body: JSON.stringify({ username: 'test', password: 'test' }),
  }));
  assert.equal(response.status, 403);
});
