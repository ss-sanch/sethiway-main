/**
 * SW-66 Standalone Offline Auth & Account Preview Logic.
 *
 * Uses account.html, sethiway-account.js and sethiway-members.js at
 * a49cb8e5579a5a9108cdddc4b15bb102f12e7bcb as read-only references.
 * Pure offline mock with synthetic fixtures only — zero network calls or secrets.
 */

export const ALLOWED_REDIRECT_HOSTS = Object.freeze([
    'sethiway.com',
    'www.sethiway.com',
    'localhost',
    '127.0.0.1',
    '[::1]'
]);

export const PROVIDERS = Object.freeze({
    google: Object.freeze({
        id: 'google',
        supabaseProvider: 'google',
        label: 'Continue with Google',
        shortName: 'Google',
        hint: 'Google Workspace and Gmail accounts',
        scopes: 'openid email profile'
    }),
    azure: Object.freeze({
        id: 'azure',
        supabaseProvider: 'azure',
        label: 'Continue with Microsoft',
        shortName: 'Microsoft',
        hint: 'Outlook.com, Hotmail, Live and Microsoft 365',
        scopes: 'openid email profile User.Read'
    })
});

const SECRET_KEYS = new Set([
    'clientsecret',
    'client_secret',
    'secret',
    'service_role_key',
    'servicerolekey',
    'private_key',
    'privatekey'
]);

const TICKER_PATTERN = /^[A-Z0-9.^=-]{1,20}$/;

function deepClone(value) {
    return JSON.parse(JSON.stringify(value));
}

export function isLoopbackHost(hostname) {
    return hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]';
}

/**
 * Validates that a Supabase redirect target stays on an allowlisted SethiWay
 * origin and points to account.html without credentials or open redirects.
 */
export function validateRedirectUrl(targetUrl, currentHref = 'https://sethiway.com/account.html') {
    if (typeof targetUrl !== 'string' || !targetUrl.trim()) {
        return { valid: false, reason: 'Redirect URL is empty.' };
    }
    const trimmed = targetUrl.trim();
    if (trimmed.startsWith('//') || /^(javascript|data|vbscript):/i.test(trimmed)) {
        return { valid: false, reason: 'Disallowed redirect protocol or scheme-relative URL.' };
    }
    let parsed;
    try {
        parsed = new URL(trimmed, currentHref);
    } catch {
        return { valid: false, reason: 'Redirect URL is malformed.' };
    }
    if (parsed.username || parsed.password) {
        return { valid: false, reason: 'Redirect URL must not contain credentials.' };
    }
    const host = parsed.hostname.toLowerCase();
    if (!ALLOWED_REDIRECT_HOSTS.includes(host)) {
        return { valid: false, reason: `Redirect host "${host}" is not on the SethiWay allowlist.` };
    }
    if (!isLoopbackHost(host) && parsed.protocol !== 'https:') {
        return { valid: false, reason: 'Production redirect URLs must use HTTPS.' };
    }
    if (isLoopbackHost(host) && parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
        return { valid: false, reason: 'Local redirect URLs must use HTTP or HTTPS.' };
    }
    if (!parsed.pathname.endsWith('/account.html')) {
        return { valid: false, reason: 'Redirect path must target account.html.' };
    }
    const clean = new URL(parsed.origin + parsed.pathname);
    return { valid: true, url: clean.href };
}

/**
 * Ensures no client secret is ever present in frontend provider configuration
 * and resolves whether each provider is verified for interactive use.
 */
export function validateClientConfig(rawConfig = {}) {
    const forbidden = [];
    const stack = [rawConfig];
    while (stack.length) {
        const current = stack.pop();
        if (!current || typeof current !== 'object') continue;
        for (const [key, val] of Object.entries(current)) {
            if (SECRET_KEYS.has(key.toLowerCase())) {
                forbidden.push(key);
            } else if (val && typeof val === 'object') {
                stack.push(val);
            }
        }
    }
    if (forbidden.length) {
        throw new Error(`Client configuration must never include secrets (${forbidden.join(', ')}).`);
    }

    const verified = rawConfig.providersVerified || {};
    return {
        mockMode: Boolean(rawConfig.mockMode),
        providersVerified: {
            google: Boolean(verified.google),
            azure: Boolean(verified.azure)
        },
        duplicatePolicy: rawConfig.duplicatePolicy === 'verified_link' ? 'verified_link' : 'require_existing_signin'
    };
}

export function canLaunchProvider(providerId, config) {
    const provider = PROVIDERS[providerId];
    if (!provider) {
        return { allowed: false, reason: 'Unknown sign-in provider.' };
    }
    if (!config.providersVerified?.[providerId]) {
        return {
            allowed: false,
            reason: `${provider.shortName} sign-in is disabled until provider registration and redirect verification are complete.`
        };
    }
    return { allowed: true, provider };
}

export function createSyntheticFixtures() {
    return {
        guestTickers: ['MSFT', 'VWRP.L'],
        users: [
            {
                id: 'usr-email-001',
                email: 'member.email@example.com',
                password: 'SyntheticPassword!2027',
                emailVerified: true,
                primaryProvider: 'email',
                linkedProviders: ['email'],
                fullName: 'Claire Bennett',
                isOwner: false,
                watchlist: ['AAPL', 'AZN.L'],
                workspace: {
                    paper_portfolio: { name: 'UK Core Growth', valueGbp: 24850.4, cashGbp: 3200.0, holdings: 4 },
                    pinned_tools: ['SethiStock', 'SethiPortfolio']
                }
            },
            {
                id: 'usr-google-002',
                email: 'sam.patel@gmail.com',
                password: null,
                emailVerified: true,
                primaryProvider: 'google',
                linkedProviders: ['google'],
                fullName: 'Sam Patel',
                isOwner: false,
                watchlist: ['NVDA', 'MSFT'],
                workspace: {
                    paper_portfolio: { name: 'Tech & Semis', valueGbp: 18420.0, cashGbp: 1500.0, holdings: 3 },
                    pinned_tools: ['SethiStock', 'SethiMacro']
                }
            },
            {
                id: 'usr-azure-003',
                email: 'alex.taylor@outlook.com',
                password: null,
                emailVerified: true,
                primaryProvider: 'azure',
                linkedProviders: ['azure'],
                fullName: 'Alex Taylor',
                isOwner: false,
                watchlist: ['JPM', 'HSBA.L', 'GOOGL'],
                workspace: {
                    paper_portfolio: { name: 'Dividend Income', valueGbp: 31200.75, cashGbp: 4800.0, holdings: 5 },
                    pinned_tools: ['SethiPortfolio', 'SethiQuant']
                }
            },
            {
                id: 'usr-dup-004',
                email: 'morgan.lee@outlook.com',
                password: 'ExistingOutlookPassword!2027',
                emailVerified: true,
                primaryProvider: 'email',
                linkedProviders: ['email'],
                fullName: 'Morgan Lee',
                isOwner: false,
                watchlist: ['TSM', 'VWRP.L'],
                workspace: {
                    paper_portfolio: { name: 'Index & Compounders', valueGbp: 15600.0, cashGbp: 2100.0, holdings: 2 },
                    pinned_tools: ['SethiStock']
                }
            }
        ],
        oauthPersonas: [
            {
                id: 'persona-google-existing',
                provider: 'google',
                email: 'sam.patel@gmail.com',
                fullName: 'Sam Patel',
                emailVerified: true,
                kind: 'existing'
            },
            {
                id: 'persona-azure-existing',
                provider: 'azure',
                email: 'alex.taylor@outlook.com',
                fullName: 'Alex Taylor',
                emailVerified: true,
                kind: 'existing'
            },
            {
                id: 'persona-google-new',
                provider: 'google',
                email: 'priya.shah@gmail.com',
                fullName: 'Priya Shah',
                emailVerified: true,
                kind: 'new'
            },
            {
                id: 'persona-azure-new',
                provider: 'azure',
                email: 'liam.evans@outlook.com',
                fullName: 'Liam Evans',
                emailVerified: true,
                kind: 'new'
            },
            {
                id: 'persona-azure-duplicate',
                provider: 'azure',
                email: 'morgan.lee@outlook.com',
                fullName: 'Morgan Lee',
                emailVerified: true,
                kind: 'duplicate'
            }
        ]
    };
}

export function createMockAuthService(options = {}) {
    const config = validateClientConfig(options.config || {
        mockMode: true,
        providersVerified: { google: false, azure: false },
        duplicatePolicy: 'require_existing_signin'
    });
    const fixtures = deepClone(options.fixtures || createSyntheticFixtures());
    const users = fixtures.users;
    let guestTickers = [...fixtures.guestTickers];
    let session = null;
    let pendingOAuth = null;
    let pendingRecoveryUserId = null;
    let pendingInviteToken = options.inviteToken || null;
    let lastResetEmail = null;
    let nextIdCounter = 100;
    const listeners = new Set();

    function emit(eventName) {
        for (const fn of listeners) {
            fn(eventName, session ? deepClone(session) : null);
        }
    }

    function publicUser(user) {
        return {
            id: user.id,
            email: user.email,
            is_anonymous: false,
            app_metadata: {
                provider: user.primaryProvider,
                providers: [...user.linkedProviders]
            },
            user_metadata: {
                full_name: user.fullName
            }
        };
    }

    function findUserById(id) {
        return users.find(u => u.id === id) || null;
    }

    function findUserByEmail(email) {
        const norm = String(email || '').trim().toLowerCase();
        return users.find(u => u.email.toLowerCase() === norm) || null;
    }

    function getUserCount() {
        return users.length;
    }

    function getSnapshot() {
        const currentUser = session ? findUserById(session.user.id) : null;
        return {
            config: deepClone(config),
            userCount: users.length,
            guestTickers: [...guestTickers],
            session: session ? deepClone(session) : null,
            pendingOAuth: pendingOAuth ? deepClone(pendingOAuth) : null,
            lastResetEmail,
            memberData: currentUser
                ? {
                    watchlist: [...currentUser.watchlist],
                    workspace: deepClone(currentUser.workspace),
                    isOwner: Boolean(currentUser.isOwner)
                }
                : null
        };
    }

    function setConfig(patch) {
        const next = validateClientConfig({ ...config, ...patch });
        config.mockMode = next.mockMode;
        config.providersVerified = next.providersVerified;
        config.duplicatePolicy = next.duplicatePolicy;
        return deepClone(config);
    }

    function onAuthStateChange(fn) {
        listeners.add(fn);
        return () => listeners.delete(fn);
    }

    function setGuestTickers(tickers) {
        guestTickers = [...new Set(
            (Array.isArray(tickers) ? tickers : [])
                .map(t => String(t).trim().toUpperCase())
                .filter(t => TICKER_PATTERN.test(t))
        )];
        return [...guestTickers];
    }

    async function signInWithPassword({ email, password }) {
        const norm = String(email || '').trim().toLowerCase();
        const user = findUserByEmail(norm);
        if (!user || !user.password || user.password !== password) {
            return {
                data: { user: null, session: null },
                error: new Error('Could not sign in. Check your details and confirm your email first.')
            };
        }
        session = {
            access_token: `mock-access-${user.id}`,
            token_type: 'bearer',
            user: publicUser(user)
        };
        emit('SIGNED_IN');
        return { data: { user: deepClone(session.user), session: deepClone(session) }, error: null };
    }

    async function resetPasswordForEmail(email, { redirectTo } = {}) {
        const redirectCheck = validateRedirectUrl(redirectTo || 'https://sethiway.com/account.html', options.currentHref);
        if (!redirectCheck.valid) {
            return { data: null, error: new Error(redirectCheck.reason) };
        }
        const norm = String(email || '').trim().toLowerCase();
        if (!norm || !norm.includes('@')) {
            return { data: null, error: new Error('Enter a valid email address.') };
        }
        const user = findUserByEmail(norm);
        lastResetEmail = { email: norm, redirectTo: redirectCheck.url + '?recovery=1' };
        if (user) {
            pendingRecoveryUserId = user.id;
        }
        return { data: {}, error: null };
    }

    function triggerRecoverySession(email) {
        const user = findUserByEmail(email) || (pendingRecoveryUserId && findUserById(pendingRecoveryUserId));
        if (!user) throw new Error('No synthetic recovery target found.');
        session = {
            access_token: `mock-recovery-${user.id}`,
            token_type: 'bearer',
            user: publicUser(user)
        };
        emit('PASSWORD_RECOVERY');
        return deepClone(session);
    }

    async function updateUser({ password }) {
        if (!session) {
            return { data: { user: null }, error: new Error('Your session has ended. Sign in again.') };
        }
        if (typeof password !== 'string' || password.length < 8) {
            return { data: { user: null }, error: new Error('Use at least eight characters.') };
        }
        const user = findUserById(session.user.id);
        if (!user) {
            return { data: { user: null }, error: new Error('Account not found.') };
        }
        user.password = password;
        if (!user.linkedProviders.includes('email')) {
            user.linkedProviders.push('email');
        }
        pendingRecoveryUserId = null;
        pendingInviteToken = null;
        session.user = publicUser(user);
        emit('USER_UPDATED');
        return { data: { user: deepClone(session.user) }, error: null };
    }

    async function verifyInvite(tokenHash) {
        if (!pendingInviteToken || tokenHash !== pendingInviteToken) {
            return { data: { session: null }, error: new Error('Your invite session has ended. Request a new invite.') };
        }
        const newInviteUser = {
            id: `usr-invite-${++nextIdCounter}`,
            email: 'invited.member@example.com',
            password: null,
            emailVerified: true,
            primaryProvider: 'email',
            linkedProviders: ['email'],
            fullName: 'Invited Member',
            isOwner: false,
            watchlist: [],
            workspace: {
                paper_portfolio: { name: 'Starter Portfolio', valueGbp: 10000, cashGbp: 10000, holdings: 0 },
                pinned_tools: ['SethiStock']
            }
        };
        users.push(newInviteUser);
        session = {
            access_token: `mock-invite-${newInviteUser.id}`,
            token_type: 'bearer',
            user: publicUser(newInviteUser)
        };
        emit('SIGNED_IN');
        return { data: { session: deepClone(session) }, error: null };
    }

    /**
     * Initiates PKCE OAuth without creating any account or session yet.
     */
    async function signInWithOAuth({ provider, options: oauthOptions = {} }) {
        const gate = canLaunchProvider(provider, config);
        if (!gate.allowed) {
            return { data: null, error: new Error(gate.reason) };
        }
        const redirectTarget = oauthOptions.redirectTo || 'https://sethiway.com/account.html';
        const redirectCheck = validateRedirectUrl(redirectTarget, options.currentHref);
        if (!redirectCheck.valid) {
            return { data: null, error: new Error(redirectCheck.reason) };
        }
        const state = `pkce_${provider}_${++nextIdCounter}`;
        pendingOAuth = {
            provider,
            state,
            codeVerifier: `verifier_${state}`,
            redirectTo: redirectCheck.url,
            scopes: oauthOptions.scopes || PROVIDERS[provider].scopes
        };
        return {
            data: {
                provider,
                url: `https://mock-supabase.local/auth/v1/authorize?provider=${encodeURIComponent(provider)}&redirect_to=${encodeURIComponent(redirectCheck.url)}&state=${encodeURIComponent(state)}`
            },
            error: null
        };
    }

    /**
     * Completes or cancels a pending PKCE OAuth attempt.
     * Cancellation creates NO user and NO session.
     */
    async function completeOAuthCallback({ state, error, errorDescription, persona }) {
        if (!pendingOAuth || !state || state !== pendingOAuth.state) {
            pendingOAuth = null;
            return {
                data: { user: null, session: null },
                error: new Error('Sign-in state expired or did not match. Please try again.')
            };
        }
        const expectedProvider = pendingOAuth.provider;
        pendingOAuth = null;

        if (error) {
            if (error === 'access_denied') {
                return {
                    data: { user: null, session: null },
                    error: new Error('Sign-in was cancelled. No account was created and you can continue with email or try again.')
                };
            }
            return {
                data: { user: null, session: null },
                error: new Error(errorDescription || 'The sign-in provider returned an error. No account was created.')
            };
        }

        if (!persona || persona.provider !== expectedProvider) {
            return {
                data: { user: null, session: null },
                error: new Error('Provider response did not match the requested sign-in provider.')
            };
        }

        const existingByEmail = findUserByEmail(persona.email);
        let resolvedUser;

        if (existingByEmail) {
            const alreadyLinked = existingByEmail.linkedProviders.includes(expectedProvider);
            if (!alreadyLinked) {
                if (config.duplicatePolicy !== 'verified_link' || !persona.emailVerified || !existingByEmail.emailVerified) {
                    return {
                        data: { user: null, session: null },
                        error: new Error(
                            `An account for ${existingByEmail.email} already exists with ${existingByEmail.primaryProvider === 'email' ? 'email and password' : existingByEmail.primaryProvider}. Sign in using that method to keep your saved watchlist and portfolio.`
                        )
                    };
                }
                existingByEmail.linkedProviders.push(expectedProvider);
            }
            resolvedUser = existingByEmail;
        } else {
            resolvedUser = {
                id: `usr-${expectedProvider}-${++nextIdCounter}`,
                email: persona.email.toLowerCase(),
                password: null,
                emailVerified: Boolean(persona.emailVerified),
                primaryProvider: expectedProvider,
                linkedProviders: [expectedProvider],
                fullName: persona.fullName || persona.email,
                isOwner: false,
                watchlist: [],
                workspace: {
                    paper_portfolio: { name: 'My Paper Portfolio', valueGbp: 10000, cashGbp: 10000, holdings: 0 },
                    pinned_tools: ['SethiStock', 'SethiMacro']
                }
            };
            users.push(resolvedUser);
        }

        session = {
            access_token: `mock-oauth-${resolvedUser.id}`,
            token_type: 'bearer',
            user: publicUser(resolvedUser)
        };
        emit('SIGNED_IN');
        return { data: { user: deepClone(session.user), session: deepClone(session) }, error: null };
    }

    async function signOut({ scope = 'local' } = {}) {
        pendingOAuth = null;
        if (scope !== 'local' && scope !== 'global') {
            return { error: new Error('Invalid sign-out scope.') };
        }
        session = null;
        emit('SIGNED_OUT');
        return { error: null };
    }

    async function setTicker(ticker, save) {
        const clean = String(ticker || '').trim().toUpperCase();
        if (!TICKER_PATTERN.test(clean)) {
            throw new Error('Enter a valid ticker.');
        }
        if (!session) {
            guestTickers = guestTickers.filter(item => item !== clean);
            if (save) guestTickers.push(clean);
            return [...guestTickers];
        }
        const user = findUserById(session.user.id);
        if (!user) throw new Error('Your account changed. Try again.');
        user.watchlist = user.watchlist.filter(item => item !== clean);
        if (save) user.watchlist.push(clean);
        return [...user.watchlist];
    }

    async function importGuestWatchlist() {
        if (!session || !guestTickers.length) return [];
        const user = findUserById(session.user.id);
        if (!user) throw new Error('Your account changed. Try again.');
        for (const ticker of guestTickers) {
            if (!user.watchlist.includes(ticker)) {
                user.watchlist.push(ticker);
            }
        }
        return [...user.watchlist];
    }

    return {
        getConfig: () => deepClone(config),
        setConfig,
        getSnapshot,
        getUserCount,
        getPersonas: () => deepClone(fixtures.oauthPersonas),
        onAuthStateChange,
        setGuestTickers,
        signInWithPassword,
        resetPasswordForEmail,
        triggerRecoverySession,
        updateUser,
        verifyInvite,
        signInWithOAuth,
        completeOAuthCallback,
        signOut,
        setTicker,
        importGuestWatchlist
    };
}
