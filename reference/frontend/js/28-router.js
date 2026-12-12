// Guard every route and refresh after local or other-tab changes.
const Router = {
  go(key) {
    if (location.hash !== '#' + key) {
      try {
        history.pushState(null, '', '#' + key);
      } catch {}
    }
    this.render(key);
    scrollTo(0, 0);
  },
  render(requested) {
    const oldNav = navPosition();
    closeDlg();
    if (!principal()) setUID('');
    if (!isAdmin() || account(impersonated)?.status !== 'approved') impersonated = '';
    let v = requested || location.hash.slice(1),
      u = me(),
      s = db.settings;
    if (!u) v = 'auth';
    else if (isAdmin() && !impersonated)
      v = typeof adminViews !== 'undefined' && Object.hasOwn(adminViews, v) ? v : 'admin';
    else if (u.role !== 'user' || u.status !== 'approved')
      v = u.role === 'user' && u.status === 'pending' ? 'pending' : 'blocked';
    else if (s.maintenance) v = 'maintenance';
    else if (!['home', 'hub', 'config', 'panel', 'renew-config', 'renew-panel', 'orders'].includes(v))
      v = 'home';
    view = v;
    const isAuth = v === 'auth';
    const sky = $('#sky');
    if (sky.hidden === isAuth) {
      $('#appStyle').media = isAuth ? 'not all' : 'all';
      $('#accessStyle').media = isAuth ? 'all' : 'not all';
      sky.hidden = !isAuth;
      $('#cyberCanvas').hidden = isAuth;
      $$('.aurora').forEach((el) => (el.hidden = isAuth));
    }
    if (location.hash !== '#' + v) {
      try {
        history.replaceState(null, '', '#' + v);
      } catch {}
    }
    const admin = isAdmin() && !impersonated;
    const banner =
      (volatile
        ? msg('ذخیره‌سازی در دسترس نیست. تغییرات این جلسه پس از بستن صفحه از بین می‌رود.', 'crimson')
        : '') +
      (impersonated
        ? `<div class="imp">نمای کاربر · ${esc(u.fullName)}${btn('backAdmin', 'بازگشت به مدیریت', 'undo-2', 'sm')}</div>`
        : '') +
      (s.broadcast && u?.status === 'approved' && (admin || !s.maintenance)
        ? `<div class="global ${s.level}">${icon('megaphone')} ${esc(s.message)}</div>`
        : '');
    $('#cyberCanvas').hidden = admin || isAuth;
    document.body.classList.toggle('is-admin', admin);
    document.body.classList.remove('drawer-on');
    document.title = admin
      ? modules[v][0] + ' | فونیکس وریفای'
      : ({ home: 'صفحه اصلی', hub: 'میز کار', pending: 'در انتظار تأیید', orders: 'سفارش‌های من' }[v] ||
          'Phoenix Verify') + ' | فونیکس وریفای';
    app.innerHTML =
      banner +
      (admin
        ? Views.admin(v)
        : v === 'auth'
          ? Views.auth()
          : ['maintenance', 'pending', 'blocked'].includes(v)
            ? Views.gate(v)
            : Views.customer(v));
    $$('img[data-badge]', app).forEach((el) => {
      el.src = badge;
    });
    if (isAuth) EntryCanvas.still();
    else CanvasEngine.still();
    if (admin && v === 'telegram') bindTelegram();
    MotionEngine.bindInteractive();
    moveNav(oldNav);
    if (typeof afterRender === 'function') afterRender();
  },
};
Object.assign(actions, {
  desk: () => {
    pvPage = 0;
    pvFilter = 'all';
    Router.go('hub');
  },
  home: () => {
    const pending = view === 'pending';
    Router.go(isAdmin() && !impersonated ? 'admin' : 'home');
    if (pending && view === 'pending') toast('درخواست شما همچنان در صف تأیید است.', 'amber');
  },
  logout: () => {
    pvPage = 0;
    pvFilter = 'all';
    resetTgUI();
    setUID('');
    isReg = false;
    Router.go('auth');
    toast('از حساب کاربری خارج شدید.', 'amber');
  },
  go: (k) => Router.go(k),
  orders: () => Router.go('orders'),
  backAdmin: () => {
    impersonated = '';
    Router.go('users');
  },
});
window.addEventListener('popstate', () => Router.render());
window.addEventListener('storage', (e) => {
  if (e.key === KEY || e.key === null) Store.refresh();
});
window.addEventListener('pageshow', (e) => {
  if (e.persisted && !volatile) {
    Store.refresh();
    Router.render();
  }
});
Store.init();
CanvasEngine.init();
EntryCanvas.init();
Router.render();

// Give the browser tab the same sRGB treatment as the on-page badge.
(function initTabIcon() {
  const logo = $('img[data-badge]');
  if (!logo) return;
  const render = () => {
    const tab = document.createElement('canvas');
    tab.width = tab.height = 64;
    const context = tab.getContext('2d');
    if (!context || !('filter' in context)) return;
    context.filter = 'url(#badge-red)';
    context.imageSmoothingQuality = 'high';
    context.drawImage(logo, 0, 0, 64, 64);
    const link = $('link[rel="icon"]');
    link.sizes = '64x64';
    link.href = tab.toDataURL('image/png');
  };
  if (logo.complete && logo.naturalWidth) render();
  else logo.addEventListener('load', render, { once: true });
})();
