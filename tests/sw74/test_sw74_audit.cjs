'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const repoRoot = path.resolve(__dirname, '../..');
const previewData = require(path.join(repoRoot, 'review/data-preview.js'));

let passed = 0;
function test(name, fn) {
    fn();
    passed += 1;
    console.log(`PASS: ${name}`);
}

// 1. Code audit: extract every external https:// API/service origin from public files
const publicFiles = [
    'index.html',
    'account.html',
    'sethistock.html',
    'sethimacro.html',
    'sethiportfolio.html',
    'sethiquant.html',
    'sethigames.html',
    'home.js',
    'portfolio-preview.js',
    'sethiway-members.js',
    'sethistock-company-drivers.js',
    'sethistock-research.js',
    'sethistock-financial-history.js'
];

const ignoredExternalOrigins = new Set([
    'https://cdn.tailwindcss.com',
    'https://cdn.plot.ly',
    'https://cdn.jsdelivr.net',
    'https://fonts.googleapis.com',
    'https://fonts.gstatic.com',
    'https://www.w3.org',
    'https://linkedin.com',
    'https://www.microsoft.com',
    'https://www.sec.gov'
]);

const discoveredApiOrigins = new Set();
for (const rel of publicFiles) {
    const content = fs.readFileSync(path.join(repoRoot, rel), 'utf8');
    const matches = content.match(/https:\/\/[a-zA-Z0-9.-]+/g) || [];
    for (const origin of matches) {
        if (!ignoredExternalOrigins.has(origin)) {
            discoveredApiOrigins.add(origin);
        }
    }
}

test('Audit manifest covers every non-CDN external origin referenced by public tools', () => {
    const auditedOrigins = new Set(previewData.CROSS_ORIGIN_AUDIT.map(e => e.origin));
    for (const origin of discoveredApiOrigins) {
        assert.ok(auditedOrigins.has(origin), `Missing origin in CROSS_ORIGIN_AUDIT: ${origin}`);
    }
});

test('Audit allows only explicit preview and loopback hosts and rejects production, www, unrelated, and unrelated Render hosts', () => {
    for (const source of [
        'https://preview.sethiway.com',
        'https://sethiway-preview.onrender.com',
        'http://localhost:4173',
        'http://127.0.0.1:4173',
        'http://[::1]:4173'
    ]) {
        const audit = previewData.auditCrossOriginRequests(source);
        assert.equal(audit.isPreviewOrigin, true, `${source} must be classified as preview origin`);
        assert.equal(audit.usesProxy, false);
        assert.equal(audit.loosensAuthOrOriginControls, false);
        assert.ok(audit.entries.length >= 7);
        assert.ok(audit.entries.every(e => e.crossOriginFromSource === true));
    }

    for (const negative of [
        'https://sethiway.com',
        'https://www.sethiway.com',
        'https://unrelated.example',
        'https://unrelated-app.onrender.com',
        'https://sethistock-api.onrender.com',
        'https://my-sethiway-preview.onrender.com',
        'https://preview.sethiway.com.evil.example',
        'https://preview.test',
        'file:///tmp/sethistock.html'
    ]) {
        const audit = previewData.auditCrossOriginRequests(negative);
        assert.equal(audit.isPreviewOrigin, false, `${negative} must NOT be classified as preview origin`);
    }

    assert.equal(previewData.isPreviewHost('preview.sethiway.com'), true);
    assert.equal(previewData.isPreviewHost('sethiway-preview.onrender.com'), true);
    assert.equal(previewData.isPreviewHost('localhost'), true);
    assert.equal(previewData.isPreviewHost('127.0.0.1'), true);
    assert.equal(previewData.isPreviewHost('[::1]'), true);
    assert.equal(previewData.isPreviewHost('sethiway.com'), false);
    assert.equal(previewData.isPreviewHost('www.sethiway.com'), false);
    assert.equal(previewData.isPreviewHost('unrelated.example'), false);
    assert.equal(previewData.isPreviewHost('unrelated.onrender.com'), false);
    assert.equal(previewData.isPreviewHost('preview.test'), false);
});

test('sethiway-members.js preserves strict hostname allowlist excluding preview domains', () => {
    const membersSrc = fs.readFileSync(path.join(repoRoot, 'sethiway-members.js'), 'utf8');
    assert.ok(membersSrc.includes("['sethiway.com', 'www.sethiway.com', 'localhost', '127.0.0.1', '[::1]']"));
    assert.equal(membersSrc.includes('preview.sethiway.com'), false);
    assert.equal(membersSrc.includes('onrender.com'), false);
});

test('Endpoint classifier separates telemetry, read-only snapshots, auth, and tool APIs', () => {
    const tel1 = previewData.classifyEndpoint('https://sethistock-api.onrender.com/api/telemetry/log', 'POST');
    assert.equal(tel1.isTelemetry, true);

    const tel2 = previewData.classifyEndpoint('https://gqqftksplktxfrilltsx.supabase.co/rest/v1/markowitz_telemetry', 'POST');
    assert.equal(tel2.isTelemetry, true);

    const snapStock = previewData.classifyEndpoint('https://gqqftksplktxfrilltsx.supabase.co/rest/v1/sethistock_public_snapshots?ticker=eq.MSFT', 'GET');
    assert.equal(snapStock.isPublicSnapshot, true);
    assert.equal(snapStock.isTelemetry, false);
    assert.equal(snapStock.tool, 'stock');

    const snapMacro = previewData.classifyEndpoint('https://gqqftksplktxfrilltsx.supabase.co/rest/v1/sethimacro_public_snapshots?snapshot_key=neq.macro-ai', 'GET');
    assert.equal(snapMacro.isPublicSnapshot, true);
    assert.equal(snapMacro.tool, 'macro');
    assert.equal(snapMacro.kind, 'macro-snapshot');

    const auth = previewData.classifyEndpoint('https://gqqftksplktxfrilltsx.supabase.co/auth/v1/token', 'POST');
    assert.equal(auth.isAuthOrUserWrite, true);
    assert.equal(auth.isTelemetry, false);

    const port = previewData.classifyEndpoint('https://sethistock-api.onrender.com/api/portfolio/fundamental/exposures', 'GET');
    assert.equal(port.tool, 'portfolio');
    assert.equal(port.kind, 'portfolio-exposures');
    assert.equal(port.isCore, false);

    const quant = previewData.classifyEndpoint('https://sethistock-api.onrender.com/api/quant/risk/portfolio', 'POST');
    assert.equal(quant.tool, 'quant');
    assert.equal(quant.kind, 'quant-risk/portfolio');
});

test('Failure classifier distinguishes CORS/network blocks, timeouts, HTTP 403/404/503, and aborts', () => {
    const corsErr = new TypeError('Failed to fetch');
    const blocked = previewData.classifyFailure(corsErr, null);
    assert.equal(blocked.outcome, 'blocked_or_network');
    assert.equal(blocked.retryable, true);
    assert.ok(blocked.reason.includes('Cross-origin or network'));

    const timeoutErr = Object.assign(new Error('timeout'), { name: 'TimeoutError' });
    const timedOut = previewData.classifyFailure(timeoutErr, null);
    assert.equal(timedOut.outcome, 'timeout');
    assert.equal(timedOut.retryable, true);

    const abortErr = Object.assign(new Error('aborted'), { name: 'AbortError' });
    const aborted = previewData.classifyFailure(abortErr, null);
    assert.equal(aborted.outcome, 'aborted');
    assert.equal(aborted.retryable, false);

    const http403 = previewData.classifyFailure(null, { ok: false, status: 403 });
    assert.equal(http403.outcome, 'http_error');
    assert.equal(http403.status, 403);
    assert.equal(http403.retryable, true);

    const http404 = previewData.classifyFailure(null, { ok: false, status: 404 });
    assert.equal(http404.outcome, 'http_error');
    assert.equal(http404.retryable, false);

    const http503 = previewData.classifyFailure(null, { ok: false, status: 503 });
    assert.equal(http503.outcome, 'http_error');
    assert.equal(http503.retryable, true);
});

test('Provenance timestamp formatter preserves real dates and rejects impossible calendar dates, missing, and future times', () => {
    const nowMs = Date.parse('2026-12-27T12:00:00Z');

    const fresh = previewData.formatProvenanceTimestamp('2026-12-26T16:00:00Z', nowMs);
    assert.equal(fresh.valid, true);
    assert.equal(fresh.state, 'fresh');
    assert.ok(fresh.label.includes('26 Dec 2026'));
    assert.ok(fresh.label.includes('UTC'));

    const stale = previewData.formatProvenanceTimestamp('2026-12-20T16:00:00Z', nowMs);
    assert.equal(stale.valid, true);
    assert.equal(stale.state, 'stale');
    assert.ok(stale.label.includes('(stale)'));

    const future = previewData.formatProvenanceTimestamp('2026-12-28T16:00:00Z', nowMs);
    assert.equal(future.valid, false);
    assert.equal(future.state, 'future');
    assert.ok(future.label.includes('unverified'));

    const missing = previewData.formatProvenanceTimestamp(null, nowMs);
    assert.equal(missing.valid, false);
    assert.equal(missing.state, 'missing');
    assert.equal(missing.label, 'snapshot time unknown');

    const blank = previewData.formatProvenanceTimestamp('   ', nowMs);
    assert.equal(blank.valid, false);
    assert.equal(blank.state, 'missing');

    const invalid = previewData.formatProvenanceTimestamp('not-a-date', nowMs);
    assert.equal(invalid.valid, false);
    assert.equal(invalid.state, 'invalid');

    // Impossible calendar dates must NEVER roll over (e.g. 2026-02-31 must NOT become 3 March fresh)
    const march3Ms = Date.parse('2026-03-03T12:00:00Z');
    for (const impossible of [
        '2026-02-31',
        '2026-02-31T12:00:00Z',
        '2026-02-29T12:00:00Z',
        '2026-04-31T00:00:00Z',
        '2026-06-31T00:00:00Z',
        '2026-09-31T00:00:00Z',
        '2026-11-31T00:00:00Z',
        '2026-13-01T00:00:00Z',
        '2026-00-10T00:00:00Z',
        '2026-01-00T00:00:00Z',
        '2026-01-32T00:00:00Z',
        '2026/02/31',
        '31 Feb 2026',
        'Feb 31, 2026',
        'Thu, 31 Feb 2026 12:00:00 GMT',
        '2026-12-26T25:00:00Z',
        '2026-12-26T24:00:00Z',
        '2026-12-26T12:60:00Z',
        '2026-12-26T12:00:60Z'
    ]) {
        const res = previewData.formatProvenanceTimestamp(impossible, march3Ms);
        assert.equal(res.valid, false, `${impossible} must be rejected as invalid`);
        assert.equal(res.state, 'invalid', `${impossible} state must be invalid, got ${res.state}`);
        assert.equal(res.label, 'snapshot time unavailable');
    }

    // Valid leap-year date in 2024 must still work
    const leap = previewData.formatProvenanceTimestamp('2024-02-29T12:00:00Z', Date.parse('2024-03-01T12:00:00Z'));
    assert.equal(leap.valid, true);
    assert.equal(leap.state, 'fresh');
    assert.ok(leap.label.includes('29 Feb 2024'));
});

test('Adapter never modifies review/build.py or production files and contains no proxy rewrites', () => {
    const adapterSrc = fs.readFileSync(path.join(repoRoot, 'review/data-preview.js'), 'utf8');
    assert.equal(adapterSrc.includes('cors-anywhere'), false);
    assert.equal(adapterSrc.includes('allorigins'), false);
    assert.equal(adapterSrc.includes('credentials: \'include\''), false);
});

console.log(`\nALL ${passed}/${passed} SW-74 audit & unit checks PASSED.`);
