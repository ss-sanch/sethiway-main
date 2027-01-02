import test from 'node:test';
import assert from 'node:assert/strict';
import {
    validateRedirectUrl,
    validateClientConfig,
    canLaunchProvider,
    createMockAuthService
} from './auth-preview.js';

test('SW-66 client config rejects any client secret fields and defaults providers to disabled', () => {
    assert.throws(() => validateClientConfig({ clientSecret: 'should-never-exist' }), /never include secrets/i);
    assert.throws(() => validateClientConfig({ nested: { client_secret: 'abc' } }), /never include secrets/i);

    const cfg = validateClientConfig({});
    assert.equal(cfg.providersVerified.google, false);
    assert.equal(cfg.providersVerified.azure, false);
    assert.equal(canLaunchProvider('google', cfg).allowed, false);
    assert.equal(canLaunchProvider('azure', cfg).allowed, false);
});

test('SW-66 unverified gate blocks OAuth launch while email sign-in and recovery remain usable', async () => {
    const auth = createMockAuthService();
    const initialCount = auth.getUserCount();

    const oauthRes = await auth.signInWithOAuth({ provider: 'google' });
    assert.equal(oauthRes.data, null);
    assert.match(oauthRes.error.message, /disabled until provider registration/i);
    assert.equal(auth.getUserCount(), initialCount);

    const emailRes = await auth.signInWithPassword({
        email: 'member.email@example.com',
        password: 'SyntheticPassword!2027'
    });
    assert.equal(emailRes.error, null);
    assert.equal(emailRes.data.user.id, 'usr-email-001');
    assert.deepEqual(auth.getSnapshot().memberData.watchlist, ['AAPL', 'AZN.L']);
});

test('SW-66 redirect allowlist accepts SethiWay and local loopback account.html and blocks unsafe targets', () => {
    assert.equal(validateRedirectUrl('https://sethiway.com/account.html').valid, true);
    assert.equal(validateRedirectUrl('https://www.sethiway.com/account.html').valid, true);
    assert.equal(validateRedirectUrl('http://localhost:8000/account.html').valid, true);
    assert.equal(validateRedirectUrl('http://127.0.0.1:4173/account.html').valid, true);

    const unsafe = [
        'https://evil.example/account.html',
        'http://sethiway.com/account.html',
        'https://sethiway.com.evil.example/account.html',
        'https://sethiway.com@evil.example/account.html',
        'https://sethiway.com/admin.html',
        '//evil.example/account.html',
        'javascript:alert(1)',
        'data:text/html,<script>alert(1)</script>',
        ''
    ];
    for (const target of unsafe) {
        assert.equal(validateRedirectUrl(target).valid, false, `Expected reject for ${target}`);
    }
});

test('SW-66 OAuth cancellation creates no account, preserves guest watchlist and leaves email usable', async () => {
    const auth = createMockAuthService({
        config: { mockMode: true, providersVerified: { google: true, azure: true } }
    });
    const beforeUsers = auth.getUserCount();
    const beforeGuest = auth.getSnapshot().guestTickers;

    const launch = await auth.signInWithOAuth({
        provider: 'google',
        options: { redirectTo: 'https://sethiway.com/account.html' }
    });
    assert.equal(launch.error, null);
    const state = new URL(launch.data.url).searchParams.get('state');

    const cancelled = await auth.completeOAuthCallback({
        state,
        error: 'access_denied',
        errorDescription: 'User cancelled'
    });
    assert.equal(cancelled.data.session, null);
    assert.match(cancelled.error.message, /cancelled.*no account was created/i);
    assert.equal(auth.getUserCount(), beforeUsers);
    assert.equal(auth.getSnapshot().session, null);
    assert.deepEqual(auth.getSnapshot().guestTickers, beforeGuest);

    // Replay of the same state fails safely.
    const replay = await auth.completeOAuthCallback({
        state,
        persona: auth.getPersonas().find(p => p.id === 'persona-google-new')
    });
    assert.equal(replay.data.session, null);
    assert.equal(auth.getUserCount(), beforeUsers);

    // Email sign-in continues working immediately.
    const emailRes = await auth.signInWithPassword({
        email: 'member.email@example.com',
        password: 'SyntheticPassword!2027'
    });
    assert.equal(emailRes.error, null);
});

test('SW-66 new and existing Google and Microsoft (Outlook.com) users preserve identity, saved data and guest import', async () => {
    const auth = createMockAuthService({
        config: { mockMode: true, providersVerified: { google: true, azure: true } }
    });
    const personas = auth.getPersonas();

    // 1. Existing Microsoft / Outlook.com user
    const msStart = await auth.signInWithOAuth({
        provider: 'azure',
        options: { redirectTo: 'https://www.sethiway.com/account.html' }
    });
    const msState = new URL(msStart.data.url).searchParams.get('state');
    const msExisting = await auth.completeOAuthCallback({
        state: msState,
        persona: personas.find(p => p.id === 'persona-azure-existing')
    });
    assert.equal(msExisting.error, null);
    assert.equal(msExisting.data.user.id, 'usr-azure-003');
    assert.equal(msExisting.data.user.email, 'alex.taylor@outlook.com');
    assert.deepEqual(auth.getSnapshot().memberData.watchlist, ['JPM', 'HSBA.L', 'GOOGL']);
    assert.equal(auth.getSnapshot().memberData.workspace.paper_portfolio.name, 'Dividend Income');

    // Sign out clears session cleanly
    await auth.signOut({ scope: 'local' });
    assert.equal(auth.getSnapshot().session, null);
    assert.equal(auth.getSnapshot().memberData, null);

    // 2. New Google user creates 1 account and imports guest watchlist without duplicates
    const beforeCount = auth.getUserCount();
    const gStart = await auth.signInWithOAuth({
        provider: 'google',
        options: { redirectTo: 'https://sethiway.com/account.html' }
    });
    const gState = new URL(gStart.data.url).searchParams.get('state');
    const gNew = await auth.completeOAuthCallback({
        state: gState,
        persona: personas.find(p => p.id === 'persona-google-new')
    });
    assert.equal(gNew.error, null);
    assert.equal(auth.getUserCount(), beforeCount + 1);
    assert.deepEqual(auth.getSnapshot().memberData.watchlist, []);

    await auth.importGuestWatchlist();
    await auth.importGuestWatchlist(); // Idempotent import: no duplicates
    assert.deepEqual(auth.getSnapshot().memberData.watchlist, ['MSFT', 'VWRP.L']);
});

test('SW-66 duplicate email handles both conflict rejection and verified linking without creating duplicate accounts', async () => {
    const auth = createMockAuthService({
        config: {
            mockMode: true,
            providersVerified: { google: true, azure: true },
            duplicatePolicy: 'require_existing_signin'
        }
    });
    const personas = auth.getPersonas();
    const dupPersona = personas.find(p => p.id === 'persona-azure-duplicate');
    const initialCount = auth.getUserCount();

    // Policy 1: Require existing sign-in -> blocks unlinked OAuth login, creates 0 duplicate rows
    const launch1 = await auth.signInWithOAuth({ provider: 'azure' });
    const state1 = new URL(launch1.data.url).searchParams.get('state');
    const res1 = await auth.completeOAuthCallback({ state: state1, persona: dupPersona });
    assert.equal(res1.data.session, null);
    assert.match(res1.error.message, /already exists with email and password/i);
    assert.equal(auth.getUserCount(), initialCount);

    // Policy 2: Verified linking -> resolves to same existing user id and preserves saved data
    auth.setConfig({ duplicatePolicy: 'verified_link' });
    const launch2 = await auth.signInWithOAuth({ provider: 'azure' });
    const state2 = new URL(launch2.data.url).searchParams.get('state');
    const res2 = await auth.completeOAuthCallback({ state: state2, persona: dupPersona });
    assert.equal(res2.error, null);
    assert.equal(res2.data.user.id, 'usr-dup-004');
    assert.equal(auth.getUserCount(), initialCount);
    assert.deepEqual(auth.getSnapshot().memberData.watchlist, ['TSM', 'VWRP.L']);
    assert.deepEqual(res2.data.user.app_metadata.providers, ['email', 'azure']);
});

test('SW-66 password reset, recovery and sign-out preserve member identity and reject unsafe redirectTo', async () => {
    const auth = createMockAuthService();
    const badReset = await auth.resetPasswordForEmail('member.email@example.com', {
        redirectTo: 'https://evil.example/account.html'
    });
    assert.notEqual(badReset.error, null);

    const okReset = await auth.resetPasswordForEmail('member.email@example.com', {
        redirectTo: 'https://sethiway.com/account.html'
    });
    assert.equal(okReset.error, null);
    assert.equal(auth.getSnapshot().lastResetEmail.redirectTo, 'https://sethiway.com/account.html?recovery=1');

    auth.triggerRecoverySession('member.email@example.com');
    const updated = await auth.updateUser({ password: 'NewSyntheticPassword!2027' });
    assert.equal(updated.error, null);
    await auth.signOut({ scope: 'local' });

    const signInNew = await auth.signInWithPassword({
        email: 'member.email@example.com',
        password: 'NewSyntheticPassword!2027'
    });
    assert.equal(signInNew.error, null);
    assert.equal(signInNew.data.user.id, 'usr-email-001');
    assert.deepEqual(auth.getSnapshot().memberData.watchlist, ['AAPL', 'AZN.L']);
});
