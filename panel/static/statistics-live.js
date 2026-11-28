// Refresh only the read-only statistics, keeping forms and the current URL intact.
(() => {
  const root = document.getElementById('statistics-data');
  const status = document.getElementById('statistics-status');
  const toggle = document.getElementById('statistics-toggle');
  const last = document.getElementById('statistics-last');
  if (!root || !status || !toggle || !last) return;
  const interval = 30000;
  let paused = false, stopped = false, busy = false, timer, generation = 0;
  const show = state => { status.textContent = status.dataset[state]; status.dataset.state = state; };
  const stamp = () => { last.textContent = `${status.dataset.last}: ${new Date().toLocaleTimeString(document.documentElement.lang)}`; };
  function schedule(delay = interval) {
    clearTimeout(timer);
    if (!paused && !stopped && !busy && !document.hidden) timer = setTimeout(poll, delay);
  }
  async function poll() {
    if (paused || stopped || busy || document.hidden) return;
    busy = true;
    const current = generation;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    try {
      const response = await fetch('/statistics/live' + location.search, {credentials:'same-origin', cache:'no-store', redirect:'error', signal:controller.signal});
      if (response.status === 401 || response.status === 403) {
        stopped = true; show('expired'); toggle.disabled = true; return;
      }
      if (!response.ok) throw new Error('HTTP error');
      const next = new DOMParser().parseFromString(await response.text(), 'text/html').getElementById('statistics-data');
      if (paused || document.hidden || current !== generation) return;
      if (!next || next.dataset.historyOnline !== '1') throw new Error('History unavailable');
      if (root.innerHTML !== next.innerHTML) {
        const offsets = Array.from(root.querySelectorAll('.chart-scroll, .scroll'), el => el.scrollLeft);
        root.replaceChildren(...Array.from(next.childNodes, node => document.importNode(node, true)));
        root.querySelectorAll('.chart-scroll, .scroll').forEach((el,i) => { el.scrollLeft = offsets[i] || 0; });
      }
      root.dataset.historyOnline = '1'; show('live'); stamp();
    } catch (_) {
      if (!paused && !document.hidden && current === generation) show('error');
    } finally {
      clearTimeout(timeout); busy = false; schedule(current === generation ? interval : 0);
    }
  }
  toggle.addEventListener('click', () => {
    if (stopped) return;
    paused = !paused; generation++;
    toggle.setAttribute('aria-pressed', String(paused));
    toggle.textContent = paused ? toggle.dataset.resume : toggle.dataset.pause;
    if (paused) show('paused');
    schedule(0);
  });
  document.addEventListener('visibilitychange', () => { generation++; schedule(0); });
  show(root.dataset.historyOnline === '1' ? 'live' : 'error');
  if (root.dataset.historyOnline === '1') stamp();
  schedule();
})();
