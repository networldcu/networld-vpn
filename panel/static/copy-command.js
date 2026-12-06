document.querySelectorAll('[data-copy]').forEach(button => {
  button.addEventListener('click', async () => {
    const output = document.getElementById('copy-status');
    const source = document.getElementById(button.dataset.copy);
    if (!source || !output) return;
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      output.textContent = button.dataset.success;
    } catch (_) {
      output.textContent = button.dataset.error;
    }
  });
});
