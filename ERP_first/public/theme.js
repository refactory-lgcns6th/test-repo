(() => {
  const key = 'venfit-theme';
  const systemDark = matchMedia('(prefers-color-scheme: dark)');
  const root = document.documentElement;
  const readTheme = () => {
    try { return localStorage.getItem(key); }
    catch { return null; }
  };
  let preference = readTheme();

  function applyTheme() {
    const dark = preference === 'dark' || (preference !== 'light' && systemDark.matches);
    root.dataset.theme = dark ? 'dark' : 'light';
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
      button.setAttribute('aria-pressed', String(dark));
    });
  }

  applyTheme();
  document.addEventListener('DOMContentLoaded', applyTheme);
  document.addEventListener('click', event => {
    if (!event.target.closest('[data-theme-toggle]')) return;
    preference = root.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(key, preference); } catch { /* Apply in this window. */ }
    applyTheme();
  });
  systemDark.addEventListener('change', applyTheme);
  window.addEventListener('storage', event => {
    if (event.key !== key && event.key !== null) return;
    preference = readTheme();
    applyTheme();
  });
})();
