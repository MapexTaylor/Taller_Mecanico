(function () {
    'use strict';

    function setPanelState(button, open) {
        const panelId = button.getAttribute('aria-controls');
        const panel = document.getElementById(panelId);
        if (!panel) return;

        panel.hidden = !open;

        const opener = Array.from(document.querySelectorAll('[data-new-form-open]'))
            .find((candidate) => candidate.getAttribute('aria-controls') === panelId);
        if (opener) {
            opener.setAttribute('aria-expanded', String(open));
        }

        if (open) {
            const field = Array.from(panel.querySelectorAll('input:not([type="hidden"]), select, textarea'))
                .find((candidate) => !candidate.disabled && candidate.getClientRects().length > 0);
            if (field) field.focus();
        } else if (opener) {
            opener.focus();
        }
    }

    document.querySelectorAll('[data-new-form-open]').forEach((button) => {
        button.addEventListener('click', () => setPanelState(button, true));
    });

    document.querySelectorAll('[data-new-form-close]').forEach((button) => {
        button.addEventListener('click', () => setPanelState(button, false));
    });
})();
