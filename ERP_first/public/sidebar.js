(() => {
  const key = 'venfit-sidebar-collapsed';
  const mobile = matchMedia('(max-width: 900px)');
  const sidebar = document.getElementById('erp-sidebar');
  const toggle = document.getElementById('sidebar-toggle');
  const close = document.getElementById('sidebar-close');
  const backdrop = document.getElementById('sidebar-backdrop');
  const workspace = document.querySelector('.workspace');
  const launcher = document.getElementById('chat-launcher');
  let desktopOpen = sessionStorage.getItem(key) !== 'true';
  let drawerOpen = false;

  function renderSidebar() {
    const drawer = mobile.matches && drawerOpen;
    const open = mobile.matches ? drawer : desktopOpen;
    document.body.classList.toggle('sidebar-collapsed', !desktopOpen);
    document.body.classList.toggle('sidebar-drawer-open', drawer);
    sidebar.inert = !open;
    workspace.inert = drawer;
    launcher.inert = drawer;
    backdrop.hidden = !drawer;
    toggle.setAttribute('aria-expanded', String(open));
  }

  function dismissDrawer(focusTarget = toggle) {
    drawerOpen = false;
    renderSidebar();
    focusTarget.focus({ preventScroll: true });
  }

  toggle.addEventListener('click', () => {
    if (mobile.matches) {
      drawerOpen = true;
      renderSidebar();
      close.focus({ preventScroll: true });
      return;
    }
    desktopOpen = !desktopOpen;
    sessionStorage.setItem(key, String(!desktopOpen));
    renderSidebar();
  });
  close.addEventListener('click', () => dismissDrawer());
  backdrop.addEventListener('click', () => dismissDrawer());
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && drawerOpen) {
      event.preventDefault();
      dismissDrawer();
    }
  });
  sidebar.addEventListener('click', event => {
    if (drawerOpen && event.target.closest('a[href]')) {
      dismissDrawer(document.getElementById('view'));
      window.scrollTo(0, 0);
    }
  });
  mobile.addEventListener('change', () => {
    const focused = sidebar.contains(document.activeElement);
    drawerOpen = false;
    renderSidebar();
    if (focused && sidebar.inert) toggle.focus({ preventScroll: true });
  });
  renderSidebar();
})();
