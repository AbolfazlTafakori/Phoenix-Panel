// Administration. The customer-facing site keeps its original shell.
const members = () => db.users.filter((x) => x.role === 'user');
const due = () => db.tx.filter((t) => t.status === 'approved' && !t.sid);
const closeToEnd = (s) => active(s) && dayLeft(s) <= db.settings.warn;
const approvedTx = () => db.tx.filter((t) => t.status === 'approved');
const sumTx = (arr) => arr.reduce((v, t) => v + t.amount, 0);
const locale = 'fa-IR-u-ca-persian-nu-latn';
const dayFormat = (at, fmt) =>
  fmt
    ? new Date(at).toLocaleDateString(locale, fmt)
    : ['weekday', 'day', 'month', 'year']
        .map((key, i) =>
          new Intl.DateTimeFormat(locale, { [key]: i === 0 || i === 2 ? 'long' : 'numeric' }).format(at),
        )
        .join(' ');
const asciiText = (s) => digits(s).replaceAll('٬', ',').replaceAll('٫', '.').replaceAll('٪', '%');
const normalized = (s) =>
  asciiText(s)
    .toLowerCase()
    .replace(/ي/g, 'ی')
    .replace(/ك/g, 'ک')
    .replace(/[\s‌ـ]/g, '');
const num = (x, unit = '') =>
  `<bdi class="amount" dir="ltr">${n(x)}</bdi>${unit ? ' <small>' + esc(unit) + '</small>' : ''}`;
const dot = (color = 'mint') => `<i aria-hidden="true" class="signal ${color}"></i>`;
const av = (u) =>
  `<span class="avatar tone${(u.username.charCodeAt(0) || 0) % 5}" aria-hidden="true">${esc(
    u.fullName
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => Array.from(p)[0])
      .join('‌'),
  )}</span>`;
const who = (u) =>
  `<div class="who">${av(u)}<div><strong>${esc(u.fullName)}</strong><small dir="ltr">${esc(u.username)}</small></div></div>`;
const navButton = (a, k, title, i, cl = '', attrs = '') =>
  `<button type="button" class="${cl}" data-a="${a}" data-id="${esc(k)}" title="${esc(title)}" aria-label="${esc(title)}" ${attrs}>${icon(i, 19)}</button>`;
const shortLink = (a, k, l) =>
  `<button type="button" class="moreLink" data-a="${a}" data-id="${esc(k)}">${l}</button>`;
const smallBadge = (c) => (c ? `<span class="numBadge" dir="ltr">${n(c)}</span>` : '');
const allTasks = () => waiting().length + pendingTx().length + due().length;
let compactNav = false;
function navItem(k) {
  const [name, i] = modules[k],
    badgeCount = k === 'users' ? waiting().length : k === 'finance' ? pendingTx().length + due().length : 0;
  const txt = {
    admin: 'نمای کلی',
    users: 'کاربران',
    services: 'سرویس‌ها',
    catalog: 'پلن‌ها و قوانین',
    lessons: 'آموزش‌ها',
    telegram: 'ربات تلگرام',
    automation: 'اتوماسیون',
    crisis: 'مدیریت بحران',
    backup: 'پشتیبان‌گیری',
    finance: 'امور مالی',
  }[k];
  return `<button type="button" data-a="go" data-id="${k}" ${view === k ? 'aria-current="page"' : ''} aria-label="${name}" title="${name}">${icon(i, 19)}<span>${txt}</span>${smallBadge(badgeCount)}</button>`;
}
function pageActions(v) {
  const shortcuts = {
    admin: () =>
      btn('quick', 'ثبت نقطه بازیابی', 'database-backup', 'sm') +
      btn('opsReport', 'دریافت گزارش', 'download', 'sm primary'),
    users: () => csvBtn('users', 'خروجی کاربران') + bulkButton(),
    services: () =>
      csvBtn('services', 'خروجی سرویس‌ها') + btn('editService', 'صدور سرویس', 'plus', 'primary sm'),
    finance: () => (financeTab === 'tx' ? csvBtn('tx', 'خروجی تراکنش‌ها') : ''),
    catalog: () => btn('editType', 'افزودن نوع', 'plus', 'primary sm'),
    backup: () => btn('quick', 'ذخیره سریع', 'database-backup', 'sm primary'),
    lessons: () =>
      btn('lessons', 'نمای خریدار', 'eye', 'sm') + btn('lessonEdit', 'آموزش جدید', 'plus', 'sm primary'),
    telegram: () => btn('tgGuide', 'راهنمای راه‌اندازی', 'circle-help', 'sm'),
    automation: () => btn('testSync', 'گزارش نودها', 'activity', 'sm'),
    crisis: () => btn('quick', 'ذخیره پیش از تغییر', 'database-backup', 'sm'),
  };
  return shortcuts[v]();
}
const pageIntros = {
  lessons: 'ویرایش، ترتیب و وضعیت انتشار راهنماهای سایت',
  telegram: 'تنظیمات و ارسال پیام در این نسخه آزمایشی‌اند.',
  users: 'عضویت، دسترسی و اعتبار حساب‌های کاربری',
  services: 'مصرف، انقضا و وضعیت سرویس‌های کاربران',
  finance: 'بررسی سفارش‌ها، پرداخت‌ها و روش‌های تسویه',
  catalog: 'تعرفه‌ها، ظرفیت، قوانین و پرسش‌های متداول',
  backup: 'خروجی داده‌ها و بازگردانی تغییرات',
  automation: 'سیاست عضویت، پرداخت و تحویل سرویس',
  crisis: 'کنترل دسترسی، اطلاع‌رسانی و جبران اختلال',
};
Views.admin = (v) => {
  const last = state.history[0],
    s = db.settings,
    u = principal(),
    jobs = allTasks();
  const totalSize = loadSize(),
    crit = s.freeze || s.maintenance || s.lock,
    tools = pageActions(v);
  return `<div class="ops ${compactNav ? 'compact' : ''}">
 <button class="navShade" data-a="drawer" aria-label="بستن فهرست" tabindex="-1"></button>
 <aside class="rail" id="adminNav" aria-label="مدیریت">
 <div class="railTop"><button class="brand" data-a="go" data-id="admin" aria-label="فونیکس وریفای">${pvMark()}</button>${navButton('drawer', '', 'بستن فهرست', 'x', 'toolIcon closeRail')}</div>
 <nav class="railNav" aria-label="بخش‌های مدیریت">
 <small>پیشخوان</small>${navItem('admin')}
 <small>مدیریت فروش</small>${['users', 'services', 'finance', 'catalog'].map(navItem).join('')}
 <small>تنظیمات سامانه</small>${['telegram', 'lessons', 'automation', 'crisis', 'backup'].map(navItem).join('')}
 </nav>
 <div class="railBottom">
 <button class="storageBox" data-a="go" data-id="backup" title="پشتیبان‌گیری و مدیریت فضای مرورگر">
 <span>${icon('hard-drive', 16)} حافظه مرورگر <bdi dir="ltr">${n(Math.round(totalSize / 1024))} KB</bdi></span>
 <progress max="5242880" value="${totalSize}"></progress><small>${n(state.snapshots.length)} نقطه بازیابی · ${volatile ? 'ذخیره موقت' : 'آزمایشی'}</small>
 </button>
 <div class="profile"><span class="avatar">${icon('shield-check', 20)}</span><div><strong title="${esc(u.fullName)}">${esc(u.fullName)}</strong><small>مدیر کل</small></div>${navButton('logout', '', 'خروج از حساب', 'log-out', 'toolIcon')}</div>
 </div></aside>
 <div class="opsBody">
 <header class="opsBar">
 <div class="bread">${navButton('drawer', '', 'فهرست مدیریت', 'panel-right', 'toolIcon', 'aria-controls="adminNav"')}<i class="barSep"></i>
 <button class="omni" data-a="findAny" aria-label="جستجوی سراسری">${icon('search', 19)}<span>جستجوی کاربر، سرویس یا سفارش</span><kbd dir="ltr">Ctrl K</kbd></button></div>
 <div class="barTools"><time class="today">${icon('calendar-days', 17)}${dayFormat(now())}</time>
 <i class="barSep"></i>
 <button data-a="undo" class="undoControl toolIcon" aria-label="لغو آخرین عملیات" ${last ? '' : 'disabled'} title="${esc(last ? 'لغو آخرین عملیات • ' + last.label : 'هنوز عملیاتی برای لغو وجود ندارد')}">${icon('undo-2', 19)}</button>
 <button data-a="notifications" class="toolIcon alerts" title="موارد در انتظار" aria-label="${n(jobs)} مورد در صف بررسی">${icon('bell', 20)}${smallBadge(jobs)}</button>
 <button class="customerView" data-a="customerMode" title="نمای کاربری" aria-label="نمای کاربری">${icon('eye', 18)}<span>نمای کاربری</span></button>
 </div></header>
 <main class="opsMain" data-section="${v}">
 <div class="pageTop"><div><h1>${modules[v][0]}${v === 'admin' ? `<button class="systemDot" data-a="go" data-id="${crit ? 'crisis' : 'automation'}">${dot(crit ? 'ruby' : 'mint')}${crit ? 'محدودیت فعال' : s.auto ? 'تحویل خودکار فعال' : 'تحویل دستی'}</button>` : ''}</h1>
 ${v === 'admin' ? '<p class="phoneDate">' + dayFormat(now()) + '</p>' : '<p>' + pageIntros[v] + '</p>'}</div>${tools ? `<div class="actions">${tools}</div>` : ''}</div>
 ${crit && v !== 'crisis' ? `<div class="crisisLine">${icon('triangle-alert', 17)}<span>${[s.maintenance ? 'تعمیرات سامانه' : '', s.freeze ? 'توقف فروش' : '', s.lock ? 'توقف ثبت‌نام' : ''].filter(Boolean).join(' • ')}</span>${shortLink('go', 'crisis', 'بررسی')}</div>` : ''}
 ${adminViews[v]()}</main></div></div>`;
};
function openList(kind, filter = '', q = '') {
  ownerFilter[kind] = '';
  filters[kind] = filter;
  queries[kind] = q;
  pages[kind] = 1;
  financeTab = 'tx';
  Router.go(kind);
}
function findResults(value) {
  const q = normalized(value),
    match = (...values) => normalized(values.join(' ')).includes(q);
  const choices = [
    ...Object.entries(modules)
      .filter(([k, [name]]) => match(name, k))
      .map(([k, [name, i]]) => ['go', k, name, 'بخش مدیریت', i]),
    ...members()
      .filter((u) =>
        match(u.fullName, u.username, u.contact, mobileOf(u), tgHandleOf(u), tgNumberOf(u), u.id),
      )
      .map((u) => ['userProfile', u.id, u.fullName, u.username, 'user-round']),
    ...db.tx
      .filter((t) => match(t.id, t.customer, t.m.name, t.ref))
      .map((t) => ['inspect', t.id, t.customer, t.id, 'receipt-text']),
    ...db.services
      .filter((t) => match(t.id, t.name, account(t.uid)?.fullName, t.location))
      .map((t) => ['editService', t.id, t.name, t.id, 'server']),
  ];
  return (
    choices
      .slice(0, 40)
      .map(
        ([a, k, title, sub, i]) =>
          `<button type="button" data-a="${a}" data-id="${esc(k)}">${icon(i, 18)}<strong>${esc(title)}</strong><bdi>${esc(sub)}</bdi>${icon('chevron-left', 17)}</button>`,
      )
      .join('') || empty('موردی پیدا نشد.', 'نام، شناسه یا شماره پیگیری دیگری را امتحان کنید.', 'search')
  );
}
Object.assign(actions, {
  drawer() {
    if (matchMedia('(max-width:1000px)').matches) {
      const on = document.body.classList.toggle('drawer-on');
      $('.bread button')?.setAttribute('aria-expanded', on);
      $('.opsBody').inert = on;
      $(on ? '.closeRail' : '.bread button')?.focus();
    } else {
      $('.ops').classList.toggle('compact', (compactNav = !compactNav));
      $('.bread button')?.setAttribute('aria-expanded', !compactNav);
    }
  },
  findAny() {
    show(
      'جستجو در پنل',
      field(
        'look',
        '',
        '',
        'autocomplete="off" aria-label="جستجو"',
        'search',
        'نام کاربر، شناسه سرویس، پیگیری یا بخش مدیریت',
      ) +
        '<div class="selectionList" id="matches">' +
        findResults('') +
        '</div>',
    );
    const input = $('[name=look]', modal);
    input.focus();
    input.oninput = () => ($('#matches').innerHTML = findResults(input.value));
    input.onkeydown = (e) => {
      if (e.key === 'Enter' || e.key === 'ArrowDown') {
        e.preventDefault();
        const first = $('#matches button');
        if (first) e.key === 'Enter' ? first.click() : first.focus();
      }
    };
  },
  notifications() {
    const todos = [
      ['users:pending', 'عضویت در انتظار تأیید', waiting().length, 'user-round-plus'],
      ['finance:pending_review', 'پرداخت در انتظار بررسی', pendingTx().length, 'receipt-text'],
      ['finance:due', 'پرداخت تأییدشده بدون تحویل', due().length, 'package'],
      ['services:soon', 'سرویس نزدیک انقضا', db.services.filter(closeToEnd).length, 'calendar-clock'],
    ];
    show(
      'صف بررسی و هشدارهای انقضا',
      `<div class="selectionList">${todos.map(([key, title, count, i]) => `${key === 'services:soon' ? '<div class="noticeSplit">هشدارهای سرویس</div>' : ''}<button data-a="openList" data-id="${key}">${icon(i, 18)}<strong>${title}</strong>${num(count)}${icon('chevron-left', 16)}</button>`).join('')}</div>`,
    );
  },
  openList: (key) => openList(...key.split(':')),
  userProfile(k) {
    const u = account(k);
    assert(u && u.role === 'user', 'این حساب پیدا نشد.');
    openProfile(u);
  },
});
document.addEventListener('keydown', (e) => {
  if (!$('.ops')) return;
  if (e.key === 'Escape' && document.body.classList.contains('drawer-on')) actions.drawer();
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    if (!modal.open) {
      if (document.body.classList.contains('drawer-on')) actions.drawer();
      actions.findAny();
    }
  }
});
matchMedia('(max-width:1000px)').addEventListener('change', () => {
  document.body.classList.remove('drawer-on');
  if ($('.opsBody')) {
    $('.opsBody').inert = false;
    $('.bread button')?.setAttribute(
      'aria-expanded',
      !compactNav && matchMedia('(min-width:1001px)').matches,
    );
  }
});
// Normalize displayed numerals, including records from earlier backups. Never change credentials or payloads.
const latinize = (root) => {
  const convert = (node) => {
    if (
      node.nodeType === 3 &&
      /[\u06F0-\u06F9\u0660-\u0669٫٬٪]/.test(node.nodeValue) &&
      !node.parentElement?.closest('textarea,script,style,[data-raw],.copybox')
    )
      node.nodeValue = asciiText(node.nodeValue);
  };
  if (root.nodeType === 3) return convert(root);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) convert(walker.currentNode);
};
const numberObserver = new MutationObserver((records) => {
  for (const r of records)
    for (const nd of r.addedNodes) if (nd.nodeType === 3 || nd.nodeType === 1) latinize(nd);
});
numberObserver.observe(document.body, { subtree: true, childList: true });
document.addEventListener(
  'input',
  (e) => {
    const el = e.target;
    if (
      el.matches(
        'input[inputmode=numeric],input[name=query],input[name=look],input[name=contact],input[name=phone],input[name=last],input[name=ref],input[name=number],input[name=title],input[name=fullName],input[name=nickname],input[name=name],textarea',
      ) &&
      el.type !== 'password' &&
      asciiText(el.value) !== el.value
    ) {
      const pos = el.selectionStart,
        end = el.selectionEnd;
      el.value = asciiText(el.value);
      if (pos !== null) el.setSelectionRange(pos, end);
    }
  },
  true,
);

