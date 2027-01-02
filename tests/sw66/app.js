import {
    PROVIDERS,
    createMockAuthService
} from './auth-preview.js';

const $ = id => document.getElementById(id);

const params = new URLSearchParams(location.search);
const initialVerified = params.get('mockProviders') === 'verified';
const initialTheme = ['light', 'dark', 'match'].includes(params.get('theme'))
    ? params.get('theme')
    : 'light';

const authService = createMockAuthService({
    currentHref: 'https://sethiway.com/account.html',
    config: {
        mockMode: true,
        providersVerified: {
            google: initialVerified,
            azure: initialVerified
        },
        duplicatePolicy: params.get('duplicatePolicy') === 'verified_link'
            ? 'verified_link'
            : 'require_existing_signin'
    }
});

let themePref = initialTheme;
let authMode = 'signin';
let activeOAuthAttempt = null;
let busy = false;

function applyTheme() {
    const prefersDark = window.matchMedia?.('(prefers-color-scheme: dark)').matches;
    const isDark = themePref === 'match' ? prefersDark : themePref === 'dark';
    document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
    const labelMap = { light: 'Light', dark: 'Dark', match: 'Match system' };
    const appearanceBtn = $('sw-appearance');
    if (appearanceBtn) {
        appearanceBtn.title = `Appearance · ${labelMap[themePref]}`;
        appearanceBtn.setAttribute('aria-label', `Appearance, ${labelMap[themePref]}`);
    }
    for (const btn of document.querySelectorAll('#sw-modes button')) {
        btn.setAttribute('aria-pressed', String(btn.value === themePref));
    }
}

function setStatus(text, tone = 'info') {
    const el = $('account-status');
    el.textContent = text || '';
    el.hidden = !text;
    el.classList.remove('account-status--error', 'account-status--warn');
    if (tone === 'error') el.classList.add('account-status--error');
    if (tone === 'warn') el.classList.add('account-status--warn');
}

function setAuthMode(next) {
    authMode = next;
    const settingPassword = next === 'recovery' || next === 'invite';
    const labels = {
        signin: [
            'Sign in to SethiWay',
            'Save stocks, follow macro topics and pin your favourite tools.',
            'Sign in'
        ],
        forgot: [
            'Reset your password',
            'We’ll email you a password reset link.',
            'Send reset link'
        ],
        recovery: [
            'Choose a new password',
            'Use at least eight characters.',
            'Update password'
        ],
        invite: [
            'Accept your SethiWay invite',
            'Choose a password with at least eight characters.',
            'Accept invite'
        ]
    };
    const [title, intro, button] = labels[next];
    $('auth-title').textContent = title;
    $('auth-intro').textContent = intro;
    $('auth-submit').textContent = button;
    $('oauth-block').hidden = next !== 'signin';
    $('email-field').hidden = settingPassword;
    $('account-email').required = !settingPassword;
    $('password-field').hidden = next === 'forgot';
    $('account-password').required = next !== 'forgot';
    $('account-password').autocomplete = settingPassword ? 'new-password' : 'current-password';
    $('account-password').minLength = settingPassword ? 8 : 0;
    $('account-password').value = '';
    $('auth-links').hidden = settingPassword;
    for (const btn of document.querySelectorAll('[data-auth-mode]')) {
        btn.hidden = next === 'signin'
            ? btn.dataset.authMode === 'signin'
            : btn.dataset.authMode !== 'signin';
    }
}

function renderHarnessBar() {
    const snap = authService.getSnapshot();
    const verified = snap.config.providersVerified.google && snap.config.providersVerified.azure;
    $('harness-user-count').textContent = String(snap.userCount);
    $('harness-session-state').textContent = snap.session
        ? `Signed in (${snap.session.user.email})`
        : 'Signed out';
    $('toggle-mock-providers').setAttribute('aria-pressed', String(verified));
    $('toggle-mock-providers').textContent = verified
        ? 'Mock OAuth: Verified (interactive)'
        : 'Mock OAuth: Unverified (disabled)';
    $('toggle-dup-policy').setAttribute(
        'aria-pressed',
        String(snap.config.duplicatePolicy === 'verified_link')
    );
    $('toggle-dup-policy').textContent = snap.config.duplicatePolicy === 'verified_link'
        ? 'Duplicate policy: Link verified email'
        : 'Duplicate policy: Require existing sign-in';
}

function renderProviderControls() {
    const { providersVerified } = authService.getConfig();
    const googleBtn = $('oauth-google');
    const msBtn = $('oauth-microsoft');
    const notice = $('oauth-notice');
    googleBtn.disabled = !providersVerified.google;
    msBtn.disabled = !providersVerified.azure;
    const bothVerified = providersVerified.google && providersVerified.azure;
    notice.dataset.verified = String(bothVerified);
    notice.textContent = bothVerified
        ? 'Mock preview active: Google and Microsoft (including Outlook.com) simulate Supabase PKCE OAuth locally without external requests.'
        : 'Provider sign-in is disabled pending OAuth registration and redirect verification. Email sign-in below remains available.';
}

function renderWorkspace() {
    const snap = authService.getSnapshot();
    const user = snap.session?.user;
    const isPasswordStep = authMode === 'recovery' || authMode === 'invite';

    renderHarnessBar();
    renderProviderControls();

    if (!user || isPasswordStep) {
        $('auth-panel').hidden = false;
        $('workspace').hidden = true;
        $('profile-trigger').hidden = true;
        $('profile-menu').hidden = true;
        $('profile-trigger').setAttribute('aria-expanded', 'false');
        return;
    }

    $('auth-panel').hidden = true;
    $('workspace').hidden = false;
    $('profile-trigger').hidden = false;
    $('profile-trigger').textContent = (user.user_metadata?.full_name || user.email || 'M')[0].toUpperCase();
    $('profile-email').textContent = user.email || 'Signed in';

    const providerKey = user.app_metadata?.provider || 'email';
    const providerLabel = providerKey === 'azure'
        ? 'Microsoft / Outlook.com'
        : (PROVIDERS[providerKey]?.shortName || 'Email');

    $('member-identity').textContent = `${user.user_metadata?.full_name || user.email} · ${user.email}`;
    $('member-provider-pill').textContent = `Signed in via ${providerLabel}`;

    const portfolio = snap.memberData?.workspace?.paper_portfolio || {
        name: 'My Paper Portfolio',
        valueGbp: 10000,
        cashGbp: 10000,
        holdings: 0
    };
    $('paper-name').textContent = portfolio.name;
    $('paper-value').textContent = new Intl.NumberFormat('en-GB', {
        style: 'currency',
        currency: 'GBP'
    }).format(portfolio.valueGbp);
    $('paper-cash').textContent = new Intl.NumberFormat('en-GB', {
        style: 'currency',
        currency: 'GBP'
    }).format(portfolio.cashGbp);
    $('paper-holdings-count').textContent = String(portfolio.holdings);

    const tickers = snap.memberData?.watchlist || [];
    $('empty-watchlist').hidden = tickers.length > 0;
    const canImport = snap.guestTickers.some(t => !tickers.includes(t));
    $('import-watchlist').hidden = !canImport;

    const list = $('saved-tickers');
    list.replaceChildren(...tickers.map(ticker => {
        const li = document.createElement('li');
        const left = document.createElement('div');
        left.className = 'ticker-row-left';
        const badge = document.createElement('span');
        badge.className = 'monogram';
        badge.setAttribute('aria-hidden', 'true');
        badge.textContent = ticker.slice(0, 1);
        const sym = document.createElement('span');
        sym.className = 'ticker-symbol';
        sym.textContent = ticker;
        left.append(badge, sym);

        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'remove-ticker-btn';
        remove.setAttribute('aria-label', `Remove ${ticker}`);
        remove.textContent = '×';
        remove.addEventListener('click', async () => {
            try {
                await authService.setTicker(ticker, false);
                setStatus(`${ticker} removed from watchlist.`);
                renderWorkspace();
            } catch (error) {
                setStatus(error.message, 'error');
            }
        });

        li.append(left, remove);
        return li;
    }));
}

async function openMockOAuthDialog(providerId, redirectOverride = null) {
    const provider = PROVIDERS[providerId];
    const redirectTo = redirectOverride || 'https://sethiway.com/account.html';
    const { data, error } = await authService.signInWithOAuth({
        provider: providerId,
        options: { redirectTo, scopes: provider.scopes }
    });
    if (error) {
        setStatus(error.message, 'error');
        return;
    }

    const urlObj = new URL(data.url);
    activeOAuthAttempt = {
        providerId,
        state: urlObj.searchParams.get('state'),
        redirectTo
    };

    const dialog = $('mock-oauth-dialog');
    $('mock-oauth-title').textContent = `${provider.shortName} mock sign-in`;
    $('mock-oauth-desc').textContent = `Simulated Supabase PKCE request to ${provider.shortName} (${provider.scopes}) returning to ${redirectTo}. Choose a synthetic outcome or cancel.`;

    const personas = authService.getPersonas().filter(p => p.provider === providerId);
    const list = $('mock-persona-list');
    list.replaceChildren(...personas.map(persona => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'persona-btn';
        const title = document.createElement('strong');
        const kindLabel = persona.kind === 'existing'
            ? 'Existing user'
            : persona.kind === 'duplicate'
                ? 'Duplicate email collision'
                : 'New user';
        title.textContent = `${persona.fullName} (${persona.email})`;
        const sub = document.createElement('span');
        sub.textContent = `${kindLabel} · Verified ${provider.shortName} identity`;
        btn.append(title, sub);
        btn.addEventListener('click', async () => {
            const attempt = activeOAuthAttempt;
            activeOAuthAttempt = null;
            dialog.close();
            const result = await authService.completeOAuthCallback({
                state: attempt.state,
                persona
            });
            if (result.error) {
                setStatus(result.error.message, 'warn');
            } else {
                setStatus('');
            }
            renderWorkspace();
        });
        return btn;
    }));

    dialog.showModal();
}

async function cancelMockOAuthDialog() {
    const dialog = $('mock-oauth-dialog');
    if (dialog.open) dialog.close();
    if (!activeOAuthAttempt) return;
    const attempt = activeOAuthAttempt;
    activeOAuthAttempt = null;
    const result = await authService.completeOAuthCallback({
        state: attempt.state,
        error: 'access_denied',
        errorDescription: 'User cancelled sign-in at provider prompt.'
    });
    setStatus(result.error?.message || 'Sign-in was cancelled. No account was created.', 'warn');
    renderWorkspace();
}

function wireEvents() {
    const appearanceBtn = $('sw-appearance');
    const modesMenu = $('sw-modes');
    appearanceBtn.addEventListener('click', () => {
        const open = modesMenu.hidden;
        modesMenu.hidden = !open;
        appearanceBtn.setAttribute('aria-expanded', String(open));
        $('profile-menu').hidden = true;
        $('profile-trigger').setAttribute('aria-expanded', 'false');
    });

    for (const btn of modesMenu.querySelectorAll('button')) {
        btn.addEventListener('click', () => {
            themePref = btn.value;
            applyTheme();
            modesMenu.hidden = true;
            appearanceBtn.setAttribute('aria-expanded', 'false');
            appearanceBtn.focus();
        });
    }

    const profileBtn = $('profile-trigger');
    const profileMenu = $('profile-menu');
    profileBtn.addEventListener('click', () => {
        const open = profileMenu.hidden;
        profileMenu.hidden = !open;
        profileBtn.setAttribute('aria-expanded', String(open));
        modesMenu.hidden = true;
        appearanceBtn.setAttribute('aria-expanded', 'false');
    });

    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            if (!modesMenu.hidden) {
                modesMenu.hidden = true;
                appearanceBtn.setAttribute('aria-expanded', 'false');
                appearanceBtn.focus();
            }
            if (!profileMenu.hidden) {
                profileMenu.hidden = true;
                profileBtn.setAttribute('aria-expanded', 'false');
                profileBtn.focus();
            }
        }
    });

    document.addEventListener('click', event => {
        if (!event.target.closest('.site-header__actions')) {
            modesMenu.hidden = true;
            appearanceBtn.setAttribute('aria-expanded', 'false');
            profileMenu.hidden = true;
            profileBtn.setAttribute('aria-expanded', 'false');
        }
    });

    $('oauth-google').addEventListener('click', () => openMockOAuthDialog('google'));
    $('oauth-microsoft').addEventListener('click', () => openMockOAuthDialog('azure'));
    $('mock-oauth-cancel').addEventListener('click', () => cancelMockOAuthDialog());
    $('mock-oauth-close').addEventListener('click', () => cancelMockOAuthDialog());
    $('mock-oauth-dialog').addEventListener('cancel', event => {
        event.preventDefault();
        cancelMockOAuthDialog();
    });

    for (const link of document.querySelectorAll('[data-auth-mode]')) {
        link.addEventListener('click', () => {
            setAuthMode(link.dataset.authMode);
            setStatus('');
            renderWorkspace();
        });
    }

    $('auth-form').addEventListener('submit', async event => {
        event.preventDefault();
        if (busy) return;
        const email = $('account-email').value.trim();
        const password = $('account-password').value;
        const submitBtn = $('auth-submit');
        const submittedMode = authMode;
        busy = submitBtn.disabled = true;
        try {
            let result;
            if (submittedMode === 'signin') {
                result = await authService.signInWithPassword({ email, password });
            } else if (submittedMode === 'forgot') {
                result = await authService.resetPasswordForEmail(email, {
                    redirectTo: 'https://sethiway.com/account.html'
                });
            } else {
                result = await authService.updateUser({ password });
            }
            if (result.error) throw result.error;
            if (submittedMode === 'forgot') {
                setAuthMode('signin');
                setStatus('If an account exists for that address, you’ll receive a reset link.');
            } else if (submittedMode === 'recovery' || submittedMode === 'invite') {
                setAuthMode('signin');
                setStatus('Password updated.');
            } else {
                setStatus('');
            }
        } catch (error) {
            setStatus(
                submittedMode === 'signin'
                    ? 'Could not sign in. Check your details and confirm your email first.'
                    : error.message || 'Something went wrong. Try again.',
                'error'
            );
        } finally {
            busy = submitBtn.disabled = false;
            $('account-password').value = '';
            renderWorkspace();
        }
    });

    $('sign-out').addEventListener('click', async () => {
        $('sign-out').disabled = true;
        try {
            const { error } = await authService.signOut({ scope: 'local' });
            if (error) throw error;
            setAuthMode('signin');
            setStatus('Signed out.');
            renderWorkspace();
        } catch {
            setStatus('Could not sign out. Try again.', 'error');
        } finally {
            $('sign-out').disabled = false;
        }
    });

    $('add-ticker').addEventListener('submit', async event => {
        event.preventDefault();
        const raw = $('workspace-ticker').value.trim().toUpperCase();
        try {
            await authService.setTicker(raw, true);
            $('workspace-ticker').value = '';
            setStatus(`${raw} saved.`);
            renderWorkspace();
        } catch (error) {
            setStatus(error.message, 'error');
        }
    });

    $('import-watchlist').addEventListener('click', async () => {
        try {
            await authService.importGuestWatchlist();
            setStatus('Tickers from this browser added to your account.');
            renderWorkspace();
        } catch (error) {
            setStatus(error.message, 'error');
        }
    });

    $('toggle-mock-providers').addEventListener('click', () => {
        const current = authService.getConfig().providersVerified;
        const nextVal = !(current.google && current.azure);
        authService.setConfig({ providersVerified: { google: nextVal, azure: nextVal } });
        setStatus(
            nextVal
                ? 'Mock preview enabled: Google and Microsoft buttons are interactive locally.'
                : 'Provider verification gate restored: Google and Microsoft buttons are disabled.'
        );
        renderWorkspace();
    });

    $('toggle-dup-policy').addEventListener('click', () => {
        const current = authService.getConfig().duplicatePolicy;
        const nextPolicy = current === 'verified_link'
            ? 'require_existing_signin'
            : 'verified_link';
        authService.setConfig({ duplicatePolicy: nextPolicy });
        renderWorkspace();
    });

    $('test-bad-redirect').addEventListener('click', async () => {
        const res = await authService.signInWithOAuth({
            provider: 'google',
            options: { redirectTo: 'https://evil.example/steal' }
        });
        setStatus(res.error ? `Blocked redirect: ${res.error.message}` : 'Unexpected allow', 'warn');
        renderWorkspace();
    });
}

applyTheme();
setAuthMode('signin');
wireEvents();
renderWorkspace();
setStatus('');

// Expose read-only inspection helper for offline automated tests only.
window.__SW66_PREVIEW__ = {
    authService,
    getTheme: () => document.documentElement.dataset.theme
};
