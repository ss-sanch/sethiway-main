// Runs in the head before page styles, including when storage is unavailable.
(() => {
    const root = document.documentElement;
    const key = 'sw-appearance';
    const system = matchMedia('(prefers-color-scheme: dark)');
    const options = {light:'Light',dark:'Dark',match:'Match system'};
    let preference = 'match';
    try {
        const saved = localStorage.getItem(key);
        if (Object.hasOwn(options,saved)) preference = saved;
    } catch {}
    let control;
    function apply() {
        const dark = preference === 'match' ? system.matches : preference === 'dark';
        root.dataset.theme = dark ? 'dark' : 'light';
        if (control) {
            control.title = 'Appearance · ' + options[preference];
            control.setAttribute('aria-label','Appearance, ' + options[preference]);
            for (const btn of document.querySelectorAll('#sw-modes button')) {
                btn.setAttribute('aria-pressed',String(btn.value === preference));
            }
        }
        window.redrawHome?.();
    }
    apply();
    system.addEventListener('change',apply);
    addEventListener('storage', e => {
        if (e.key !== key) return;
        preference = Object.hasOwn(options,e.newValue) ? e.newValue : 'match';
        apply();
    });
    document.addEventListener('DOMContentLoaded', () => {
        const actions = document.querySelector('.site-header__actions');
        if (!actions) return;
        control = document.createElement('button');
        control.id = 'sw-appearance';
        control.type = 'button';
        control.setAttribute('popovertarget','sw-modes');
        control.innerHTML = '<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18Z" fill="currentColor"/></svg>';
        const menu = document.createElement('div');
        menu.id = 'sw-modes';
        menu.popover = 'auto';
        menu.setAttribute('role','group');
        menu.setAttribute('aria-label','Appearance');
        const title = document.createElement('strong');
        title.textContent = 'Appearance';
        menu.append(title);
        for (const [mode,label] of Object.entries(options)) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = label;
            button.value = mode;
            button.onclick = () => {
                preference = mode;
                try { localStorage.setItem(key,mode); } catch {}
                apply();
                menu.hidePopover();
                control.focus();
            };
            menu.append(button);
        }
        actions.prepend(control,menu);
        menu.addEventListener('beforetoggle', () => {
            const rect = control.getBoundingClientRect();
            menu.style.top = (rect.bottom + 8) + 'px';
            menu.style.left = Math.max(8, Math.min(innerWidth-204,rect.right-196)) + 'px';
        });
        apply();
    });
})();
