// Shared navigation and customer workspace
function siteBar(guest = false) {
  const u = me(),
    activeUser = !guest && u?.status === 'approved';
  const warnings = activeUser
    ? new Set(
        tgAlerts(u, tgSettings().sale)
          .filter((x) => x.id)
          .map((x) => x.id),
      ).size
    : 0;
  const nav = (action, label, i, current = false) =>
    `<button data-a="${action}" ${current ? 'aria-current="page"' : ''} aria-label="${label}" title="${label}">${icon(i, 18)}<span>${label}</span></button>`;
  return `<header class="pvBar${activeUser ? ' memberBar' : ' guestBar'}"><div class="pvBarInner">
 <button class="pvLogo" data-a="home" aria-label="صفحه اصلی فونیکس وریفای">${pvMark()}</button>
 <nav class="pvNav" aria-label="ناوبری اصلی">
 ${activeUser ? nav('home', 'صفحه اصلی', 'house', ['home', 'config', 'panel', 'renew-panel', 'renew-config'].includes(view)) + nav('desk', 'میز کار', 'layout-dashboard', view === 'hub') + nav('orders', 'سفارش‌های من', 'receipt-text', view === 'orders') : ''}
 ${activeUser ? nav('lessons', 'آموزش‌ها', 'book-open') : nav('help', 'راهنما', 'circle-help')}
 </nav>${
   activeUser
     ? `<div class="pvBarTools">
 <button class="pvBell" data-a="tgInbox" title="اعلان‌ها و تلگرام" aria-label="اعلان‌ها و تلگرام">${icon('bell', 21)}${warnings ? `<em>${n(warnings)}</em>` : ''}</button><span class="pvDivider"></span>
 <button class="pvAccount" data-a="myProfile" aria-label="حساب من" title="${esc(u.fullName)}"><span class="memberName">${esc(u.fullName)}</span>${icon('chevron-down', 16)}</button>
 <button class="pvOut" data-a="${impersonated ? 'backAdmin' : 'logout'}" aria-label="${impersonated ? 'بازگشت به مدیریت' : 'خروج از حساب'}" title="${impersonated ? 'بازگشت به مدیریت' : 'خروج از حساب'}">${icon(impersonated ? 'undo-2' : 'log-out', 19)}</button>
 </div>`
     : ''
 }</div></header>`;
}
const contactFields = (u, signup = false) => `<div class="pvFields">
 ${field('phone', 'شماره تماس', mobileOf(u), 'autocomplete="tel" dir="ltr" type="tel" maxlength="24"', 'phone', '0912…')}
 ${field('handle', 'نام کاربری تلگرام', tgHandleOf(u), 'dir="ltr" spellcheck="false" maxlength="33" autocomplete="off"', 'at-sign', 'username')}
 <small>حداقل یک راه تماس وارد کنید.${signup ? ' اطلاعات این نسخه آزمایشی است.' : ''}</small></div>`;
const profileItem = (l, val = '', copy = false) =>
  `<div class="pvDatum"><small>${esc(l)}</small><div>${!val ? '<span class="dim">ثبت نشده</span>' : copy ? mono(val) : `<b>${esc(val)}</b>`}${copy && val ? mini('copy', 'کپی ' + l, 'copy', val, 'bare') : ''}</div></div>`;
function profileHead(u) {
  return `<div class="pvIdentityHead"><div><strong>${esc(u.fullName)}</strong>${mono(u.username)}</div>${statusTag(u.status, true)}</div>`;
}
function profileInfo(u) {
  const linked = tgLinked(u);
  return `<div class="pvInfo">${profileItem('شناسه حساب', u.id, true)}${profileItem('عضویت', u.createdAt + (u.registered ? ' · ' + new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' }).format(u.registered) : ''))}
 ${profileItem('شماره تماس', mobileOf(u), true)}${profileItem('نام کاربری تلگرام', tgHandleOf(u), true)}
 ${!tgHandleOf(u) && !mobileOf(u) && u.contact ? profileItem('راه تماس قبلی', u.contact, true) : ''}
 ${profileItem('شناسه عددی تلگرام', linked ? tgNumberOf(u) : '', true)}${profileItem('وضعیت اتصال ربات', linked ? 'اتصال آزمایشی · ' + date(u.tg.at) : 'متصل نیست')}</div>`;
}
function openProfile(u) {
  requireTgAdmin();
  const k = u.id,
    srv = db.services.filter((s) => s.uid === k),
    tx = db.tx.filter((t) => t.uid === k),
    paid = tx.filter((t) => t.status === 'approved');
  const activeCount = srv.filter(active).length;
  show(
    'پرونده کاربر',
    `<div class="pvProfile">${profileHead(u)}${profileInfo(u)}
 <small class="pvCaption">شماره و نام کاربری تلگرام را کاربر یا مدیر وارد می‌کند. شناسه عددی در این نسخه از اتصال آزمایشی می‌آید.</small>
 <div class="pvStatsDetail">${profileItem('کیف پول', money(u.wallet))}${profileItem('مجموع پرداخت تأییدشده', money(sumTx(paid)))}${profileItem('سرویس‌های فعال', n(activeCount) + ' از ' + n(srv.length))}${profileItem('سفارش‌های تأییدشده', n(paid.length) + ' از ' + n(tx.length))}</div>
 <div class="pvProfileLinks">${btn('byPerson', 'همه سفارش‌ها (' + n(tx.length) + ')', 'receipt-text', 'sm', 'finance:' + k)}${btn('byPerson', 'سرویس‌ها (' + n(srv.length) + ')', 'server', 'sm', 'services:' + k)}</div>
 ${u.tg ? `<div class="pvCaption">اعلان‌های انتخابی کاربر · ${u.tg.alerts.map((x) => esc(tgEvents[x][0])).join('، ') || 'هیچ‌کدام'}</div>` : ''}
 ${u.note ? `<div class="pvCaption"><b>یادداشت مدیر</b><p>${esc(u.note)}</p></div>` : ''}
 <div class="actions">${u.status !== 'approved' ? btn('approveUser', u.status === 'pending' ? 'تأیید عضویت' : 'رفع مسدودی', 'check', 'good', k) : btn('impersonate', 'نمای کاربر', 'eye', '', k)}
 ${btn('editUser', 'ویرایش و اعتبار', 'pencil', 'primary', k)}${u.status !== 'rejected' ? btn('block', u.status === 'pending' ? 'رد درخواست' : 'مسدودسازی', 'ban', 'danger', k) : ''}</div></div>`,
    true,
  );
}
actions.myProfile = () => {
  const u = requireCustomer();
  show(
    'حساب من',
    `<div class="pvProfile">${profileHead(u)}${profileInfo(u)}
 <div class="actions">${!impersonated ? btn('myContact', 'ویرایش اطلاعات تماس', 'pencil', 'primary') : ''}${btn('tgMe', 'تلگرام و اعلان‌ها', 'bell')}${!impersonated ? btn('logout', 'خروج', 'log-out', 'bare') : ''}</div></div>`,
  );
};
actions.myContact = () => {
  const u = requireCustomer();
  assert(!impersonated, 'فقط صاحب حساب مجاز است.');
  edit(
    'ویرایش اطلاعات تماس',
    contactFields(u) + `<small>تغییر نام کاربری تلگرام، اتصال ربات را تغییر نمی‌دهد.</small>`,
    (d) => {
      assert(!impersonated && requireCustomer().id === u.id, 'حساب تغییر کرده است.');
      const fields = contactValues(d);
      Store.mutate('تغییر اطلاعات تماس', (s) => Object.assign(by(s.users, u.id), fields), false);
      Router.render();
      actions.myProfile();
    },
  );
};
