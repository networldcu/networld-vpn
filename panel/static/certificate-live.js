'use strict';
// Read-only polling. Never resend a POST or discard password / TOTP input.
(() => {
    const root = document.getElementById('certificate-live');
    if (!root) return;
    const form = document.querySelector('form[action="/server/certificate"]');
    const notice = document.getElementById('certificate-live-notice');
    const countdown = document.getElementById('certificate-countdown');
    let dirty = false, busy = false, offset = 0;
    const active = ['starting','waiting','dns_not_ready','validating','applying'];
    if (form) form.addEventListener('input', () => { dirty = true; });
    function tick() {
        if (!countdown) return;
        const left = Math.max(0, Number(root.dataset.expires) - Math.floor(Date.now()/1000 + offset));
        countdown.textContent = `${Math.floor(left/60)}:${String(left%60).padStart(2,'0')}`;
    }
    async function poll() {
        if (busy || document.hidden) return;
        busy = true;
        try {
            const response = await fetch('/server/certificate/status', {cache:'no-store', credentials:'same-origin'});
            if (!response.ok) throw new Error('Status unavailable');
            const state = await response.json();
            if (!state.ready) throw new Error('Controller unavailable');
            offset = state.now - Date.now()/1000;
            if (state.job !== (root.dataset.job || undefined) || (state.phase || '') !== root.dataset.phase) {
                if (dirty || (form && form.contains(document.activeElement))) {
                    notice.textContent = root.dataset.changed;
                } else { location.reload(); return; }
            } else notice.textContent = '';
            tick();
        } catch (_) { notice.textContent = root.dataset.offline; }
        finally { busy = false; }
    }
    tick();
    if (countdown) setInterval(tick, 1000);
    if (active.includes(root.dataset.phase)) { poll(); setInterval(poll, 3000); }
})();
