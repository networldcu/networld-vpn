// Only the dashboard's read-only regions are refreshed. Never navigate or reload.
(() => {
  const root = document.getElementById('dashboard-data');
  const status = document.getElementById('live-status');
  const toggle = document.getElementById('live-toggle');
  const last = document.getElementById('live-last');
  if (!root || !status || !toggle || !last) return;
  let paused = false, stopped = false, busy = false, timer = null;
  const interval = 5000;
  const setStatus = (key) => {
    status.textContent = status.dataset[key];
    status.dataset.state = key;
  };
  const showCurrent = () => setStatus(root.dataset.agentOnline === '1' && root.dataset.historyOnline === '1' && root.dataset.sampleFresh === '1' && root.dataset.historyFresh === '1' && root.dataset.quotaFresh === '1' ? 'live' : 'degraded');
  const stamp = () => {last.textContent = `${status.dataset.last}: ${new Date().toLocaleTimeString(document.documentElement.lang)}`;};
  function schedule(delay = interval) {
    clearTimeout(timer);
    if (!paused && !stopped && !document.hidden && !busy) timer = setTimeout(poll, delay);
  }
  async function poll() {
    if (paused || stopped || busy || document.hidden) return;
    busy = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 65000);
    try {
      const response = await fetch('/dashboard/live', {credentials:'same-origin', cache:'no-store', redirect:'error', signal:controller.signal});
      if (response.status === 401 || response.status === 403) {
        stopped = true;
        setStatus('expired');
        toggle.disabled = true;
        return;
      }
      if (!response.ok) throw new Error('HTTP error');
      const html = new DOMParser().parseFromString(await response.text(), 'text/html');
      const next = html.getElementById('dashboard-data');
      if (!next) throw new Error('Missing dashboard data');
      if (paused || document.hidden) return;
      const updates = Array.from(root.querySelectorAll('[data-live-region]')).map(region => {
        const source = next.querySelector(`[data-live-region="${region.dataset.liveRegion}"]`);
        if (!source) throw new Error('Missing region');
        return [region, source];
      });
      for (const [region, source] of updates) {
        if (region.innerHTML === source.innerHTML) continue;
        const scroller = region.querySelector('.chart-scroll');
        const left = scroller ? scroller.scrollLeft : 0;
        // The source is same-origin, authenticated, server-rendered and HTML-escaped.
        region.replaceChildren(...Array.from(source.childNodes, node => document.importNode(node, true)));
        const current = region.querySelector('.chart-scroll');
        if (current) current.scrollLeft = left;
      }
      root.dataset.agentOnline = next.dataset.agentOnline;
      root.dataset.historyOnline = next.dataset.historyOnline;
      root.dataset.sampleFresh = next.dataset.sampleFresh;
      root.dataset.historyFresh = next.dataset.historyFresh;
      root.dataset.quotaFresh = next.dataset.quotaFresh;
      showCurrent(); stamp();
    } catch (_) {
      if (!paused && !document.hidden) setStatus('error');
    } finally {
      clearTimeout(timeout);
      busy = false;
      schedule();
    }
  }
  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.setAttribute('aria-pressed', String(paused));
    toggle.textContent = paused ? toggle.dataset.resume : toggle.dataset.pause;
    if (paused) setStatus('paused');
    schedule(paused ? interval : 0);
  });
  document.addEventListener('visibilitychange', () => schedule(document.hidden ? interval : 0));
  showCurrent(); stamp(); schedule();
})();
