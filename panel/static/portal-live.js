(() => {
  const status = document.querySelector('#portal-live-status');
  if (!status) return;
  let busy = false;
  async function update() {
    if (busy || document.hidden) return;
    busy = true;
    try {
      const r = await fetch(location.pathname + location.search, {credentials:'same-origin',cache:'no-store',redirect:'follow'});
      if (!r.ok) throw Error('request');
      const doc = new DOMParser().parseFromString(await r.text(),'text/html');
      const fresh = doc.querySelector('#portal-live[data-live="1"]');
      if (!fresh) { document.querySelector('#portal-live')?.remove(); location.reload(); return; }
      document.querySelector('#portal-live').replaceWith(fresh);
      status.textContent = doc.querySelector('#portal-live-status').textContent;
    } catch (_) { status.textContent = document.documentElement.lang === 'es' ? 'Sin actualización; comprueba la conexión.' : 'Not updated; check the connection.'; }
    finally { busy = false; }
  }
  setInterval(update,15000);
})();
