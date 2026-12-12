// Search, filtering and paging always derive from current data.
const pages = { users: 1, services: 1, finance: 1 },
  pageSize = 10;
const statesOf = {
  users: () => ({ ...userStatus, hasService: 'دارای سرویس فعال', noService: 'بدون سرویس فعال' }),
  services: () => ({
    active: 'فعال',
    soon: 'نزدیک انقضا',
    expired: 'منقضی',
    spent: 'اتمام حجم',
    suspended: 'تعلیق‌شده',
    ...kinds,
  }),
  finance: () => ({ ...txStatus, due: 'آماده تحویل' }),
};
const listHints = {
  users: 'نام، نام کاربری، شناسه یا تماس',
  services: 'سرویس، شناسه، نود یا مالک',
  finance: 'نام کاربر، شناسه سفارش یا پیگیری',
};
const baseItems = (k) => {
  const rows = k === 'users' ? members() : k === 'services' ? db.services : db.tx;
  return ownerFilter[k] ? rows.filter((x) => x.uid === ownerFilter[k]) : rows;
};
function isMatch(item, k, f) {
  if (!f) return true;
  if (k === 'users') return item.status === f;
  if (k === 'finance') return f === 'due' ? item.status === 'approved' && !item.sid : item.status === f;
  if (f === 'active') return active(item);
  if (f === 'soon') return closeToEnd(item);
  if (f === 'expired') return item.status === 'active' && !dayLeft(item);
  if (f === 'spent') return item.status === 'active' && dayLeft(item) > 0 && item.usedGb >= item.totalGb;
  return item.status === f || item.kind === f;
}
function listItems(k) {
  const q = normalized(queries[k]),
    match = (...values) => normalized(values.join(' ')).includes(q);
  const ownerSet =
    k === 'users' && ['hasService', 'noService'].includes(filters[k])
      ? new Set(db.services.filter(active).map((s) => s.uid))
      : null;
  const result = baseItems(k).filter(
    (x) =>
      (ownerSet ? ownerSet.has(x.id) === (filters[k] === 'hasService') : isMatch(x, k, filters[k])) &&
      (!q ||
        (k === 'users'
          ? match(x.fullName, x.username, x.contact, mobileOf(x), tgHandleOf(x), tgNumberOf(x), x.id)
          : k === 'finance'
            ? match(x.id, x.customer, x.m.name, x.ref, account(x.uid)?.username, x.uid, x.sid)
            : match(x.id, x.name, x.location, x.uid, account(x.uid)?.username, account(x.uid)?.fullName))),
  );
  return sortedRows(k, result);
}
function listStats() {
  const k = view,
    data = baseItems(k),
    sets =
      k === 'users'
        ? [
            ['', 'همه کاربران', 'users-round', 'sky'],
            ['pending', 'در انتظار تأیید', 'clock-3', 'gold'],
            ['approved', 'تأییدشده', 'user-check', 'mint'],
            ['rejected', 'مسدود', 'user-x', 'ruby'],
          ]
        : k === 'finance'
          ? [
              ['', 'کل تراکنش‌ها', 'receipt-text', 'sky'],
              ['pending_review', 'در انتظار بررسی', 'scan-line', 'gold'],
              ['approved', 'تأییدشده', 'circle-check', 'mint'],
              ['due', 'آماده تحویل', 'package', 'sky'],
              ['revoked', 'لغو تأیید', 'rotate-ccw', 'ruby'],
              ['rejected', 'رد شده', 'circle-x', 'ruby'],
            ]
          : [
              ['', 'کل سرویس‌ها', 'layers', 'sky'],
              ['active', 'فعال', 'activity', 'mint'],
              ['soon', 'نزدیک انقضا', 'calendar-clock', 'gold'],
              ['expired', 'منقضی', 'timer', 'ruby'],
              ['spent', 'اتمام حجم', 'gauge', 'sky'],
              ['suspended', 'تعلیق‌شده', 'circle-pause', 'ruby'],
            ];
  return `<div class="filterChips ${k}">${sets.map(([key, l, i, c]) => `<button class="${c}" data-a="statusFilter" data-id="${key}" aria-pressed="${filters[k] === key}">${icon(i, 19)}<span>${l}</span>${num(data.filter((x) => isMatch(x, k, key)).length)}</button>`).join('')}</div>`;
}
function listView() {
  const k = view;
  return `<div id="listStats">${listStats()}</div><section class="sheet panel adminList">
 <div id="ownerScope" hidden></div><div class="filterBar">${field('query', '', queries[k], 'autocomplete="off" aria-label="جستجو در فهرست"', 'search', listHints[k])}
 ${select('status', 'فیلتر وضعیت', [['', 'همه وضعیت‌ها'], ...Object.entries(statesOf[k]())], filters[k])}
 ${select('orderBy', 'مرتب‌سازی', sortOptions[k], orderBy[k])}${btn('resetList', 'پاک کردن فیلتر', 'list-restart', 'sm')}
 </div><div id="results" aria-live="polite">${results()}</div></section>`;
}
function results() {
  const k = view,
    found = listItems(k),
    count = found.length,
    size = Math.max(1, Math.ceil(count / pageSize));
  if (!count)
    return empty(
      'موردی پیدا نشد.',
      filters[k] || queries[k]
        ? 'فیلترها را پاک کنید یا جستجو را تغییر دهید.'
        : 'هیچ رکوردی در این بخش ثبت نشده است.',
      'folder-search',
    );
  const page = (pages[k] = Math.min(size, Math.max(1, pages[k]))),
    index = (page - 1) * pageSize,
    rows = found.slice(index, index + pageSize);
  const render = { users: userTable, finance: txTable, services: serviceTable }[k];
  return (
    render(rows) +
    `<div class="listFoot"><span>نمایش ${n(index + 1)} تا ${n(index + rows.length)} از ${n(count)} مورد</span>
 ${k === 'finance' ? `<strong>جمع فروش تأییدشده در نتایج · ${money(sumTx(found.filter((t) => t.status === 'approved')))}</strong>` : ''}
 ${size > 1 ? `<div class="actions">${btn('changePage', 'قبلی', 'chevron-right', 'sm', page - 1, page === 1 ? 'disabled' : '')}<bdi>${page} / ${size}</bdi>${btn('changePage', 'بعدی', 'chevron-left', 'sm', page + 1, page === size ? 'disabled' : '')}</div>` : ''}</div>`
  );
}
function userTable(list) {
  const counts = new Map();
  for (const s of db.services) if (active(s)) counts.set(s.uid, (counts.get(s.uid) || 0) + 1);
  return table(
    ['کاربر', 'اطلاعات تماس', 'عضویت', 'سرویس فعال', 'اعتبار (تومان)', 'وضعیت', 'عملیات'],
    list.map((u) => [
      `<button type="button" class="userLink" title="جزئیات ${esc(u.id)}" data-a="userProfile" data-id="${u.id}">${who(u)}</button>`,
      `<span class="pvContact">${mobileOf(u) ? mono(mobileOf(u)) : !tgHandleOf(u) ? mono(u.contact) : ''}${tgHandleOf(u) ? mono(tgHandleOf(u)) : ''}</span>`,
      mono(u.createdAt),
      num(counts.get(u.id) || 0),
      num(u.wallet),
      statusTag(u.status, true),
      tools(
        u.status !== 'approved'
          ? btn('approveUser', u.status === 'pending' ? 'تأیید' : 'رفع مسدودی', 'check', 'sm good', u.id)
          : mini('impersonate', 'ورود با نمای کاربر', 'eye', u.id),
        mini('userProfile', 'پرونده کامل کاربر', 'user-round-search', u.id),
        mini('editUser', 'ویرایش و کیف پول', 'user-round-cog', u.id),
        u.status !== 'rejected'
          ? mini('block', u.status === 'pending' ? 'رد درخواست' : 'مسدود کردن', 'ban', u.id)
          : '',
        mini('deleteUser', 'حذف کاربر', 'trash-2', u.id, 'danger'),
      ),
    ]),
  );
}
function serviceTable(list) {
  return table(
    ['سرویس', 'مالک', 'مصرف / ظرفیت (GB)', 'اعتبار', 'وضعیت', 'عملیات'],
    list.map((s) => [
      titleId(s.name, s.id) + `<small class='serverPlace'>${esc(s.location)}</small>`,
      accountLink(s.uid),
      `<div class="traffic">${mono(n(s.usedGb) + ' / ' + n(s.totalGb))}<progress max="${s.totalGb}" value="${s.usedGb}"></progress></div>`,
      `<span class='daysLeft'>${num(dayLeft(s), 'روز')}</span>`,
      closeToEnd(s) ? pill('نزدیک انقضا', 'amber') : serviceStatus(s),
      tools(
        btn('extend', '‎+30 روز', '', 'sm', s.id),
        mini('resetUsage', 'ریست ترافیک', 'rotate-ccw', s.id),
        mini('editService', 'ویرایش سرویس', 'pencil', s.id),
        mini(
          'suspend',
          s.status === 'active' ? 'تعلیق' : 'فعال‌سازی',
          s.status === 'active' ? 'pause' : 'play',
          s.id,
        ),
        mini('deleteService', 'حذف', 'trash-2', s.id, 'danger'),
      ),
    ]),
  );
}
function txTable(list) {
  return table(
    ['سفارش', 'کاربر', 'زمان ثبت', 'مبلغ (تومان)', 'روش', 'وضعیت', 'عملیات'],
    list.map((t) => [
      titleId(t.m.name, t.id),
      accountLink(t.uid, t.customer),
      date(t.at),
      num(t.amount),
      methods[t.method],
      statusTag(t.status) + (t.status === 'approved' && !t.sid ? '<small> • تحویل نشده</small>' : ''),
      btn(
        'inspect',
        t.status === 'pending_review' ? 'بررسی رسید' : t.status === 'approved' && !t.sid ? 'تحویل' : 'جزئیات',
        'scan-line',
        t.status === 'pending_review' ? 'sm primary' : 'sm',
        t.id,
      ),
    ]),
  );
}
adminViews.users = adminViews.services = listView;
adminViews.finance = () =>
  tabset(
    'finTab',
    [
      ['tx', 'تراکنش‌ها', 'receipt-text'],
      ['cards', 'کارت‌ها', 'credit-card'],
      ['nets', 'کیف پول ارزی', 'bitcoin'],
      ['coupons', 'کد تخفیف', 'ticket-percent'],
    ],
    financeTab,
  ) + (financeTab === 'tx' ? listView() : resourceTable(financeTab));
adminViews.catalog = () => {
  const items = db.types.filter((t) => t.kind === catalogTab);
  return (
    tabset(
      'catalogTab',
      [
        ['config', 'انواع کانفیگ', 'network'],
        ['panel', 'انواع پنل', 'server'],
      ],
      catalogTab,
    ) +
    `<div class="productGrid">${
      items
        .map(
          (
            t,
          ) => `<section class="sheet product"><div class="chartHead"><h2>${icon(t.kind === 'config' ? 'network' : 'server', 19)}${esc(t.title)}</h2>${pill(t.active ? 'فعال' : 'مخفی', t.active ? 'emerald' : 'crimson')}</div>
 <details class="planInfo"><summary>${n(t.plans.length)} پلن · توضیحات سرویس ${icon('chevron-down', 16)}</summary><p>${esc(t.description)}</p></details><div class="productPlans">${
   t.plans
     .map(
       (
         p,
       ) => `<div><div><b>${esc(p.name)}</b><small>${n(p.days)} روز • ${esc(p.capacity)}</small></div><strong>${num(p.price, 'تومان')}</strong>
 ${tools(mini('editPlan', 'ویرایش', 'pencil', p.id), mini('deletePlan', 'حذف', 'trash-2', p.id, 'danger'))}</div>`,
     )
     .join('') || empty('هنوز پلنی تعریف نشده است.')
 }</div>
 <div class="actions">${btn('addPlan', 'پلن جدید', 'plus', 'sm', t.id)}${btn('editType', 'ویرایش و قوانین', 'pencil', 'sm', t.id)}${mini('deleteType', 'حذف نوع', 'trash-2', t.id, 'danger')}</div></section>`,
        )
        .join('') || empty('هنوز نوعی ایجاد نشده است.')
    }</div>`
  );
};
function updateList() {
  $('#listStats').innerHTML = listStats();
  $('#results').innerHTML = results();
  $('[name=status]').value = filters[view];
  $('[name=query]').value = queries[view];
  contextualControls();
}
Object.assign(actions, {
  changePage(k) {
    pages[view] = +k;
    updateList();
    $('.adminList').scrollIntoView({ block: 'start' });
  },
  statusFilter(k) {
    filters[view] = k;
    pages[view] = 1;
    updateList();
    $('.filterChips [aria-pressed=true]')?.focus({ preventScroll: true });
  },
  block(k) {
    const u = account(k);
    assert(u && u.role === 'user', 'این حساب پیدا نشد.');
    const pending = u.status === 'pending';
    ask(
      pending ? 'رد درخواست عضویت' : 'مسدود کردن حساب',
      pending ? 'درخواست ' + u.fullName + ' رد و حساب مسدود شود؟' : 'دسترسی ' + u.fullName + ' قطع شود؟',
      () => ApiAdapter.approve(k, 'rejected'),
      pending ? 'رد درخواست' : 'مسدود کردن',
    );
  },
});
function afterRender() {
  if (!$('.ops')) return;
  polishPage();
  bindChart();
  if ($('#results')) {
    const q = $('[name=query]'),
      filter = $('[name=status]');
    q.oninput = () => {
      queries[view] = q.value;
      pages[view] = 1;
      $('#results').innerHTML = results();
      contextualControls();
    };
    filter.onchange = () => actions.statusFilter(filter.value);
  }
  if (view === 'admin') {
    for (const circle of $$('.dial circle[data-key]')) {
      circle.onclick = () => openList('users', circle.dataset.key);
      circle.onpointerenter = () => $('.legend .' + circle.getAttribute('class'))?.classList.add('peek');
      circle.onpointerleave = () => $('.legend .peek')?.classList.remove('peek');
    }
  }
  if (view === 'backup') {
    const [pairs, snaps, history, clean] = $$('.opsMain > :is(.two,.panel)');
    const grid = document.createElement('div');
    grid.className = 'backupGrid';
    if (snaps && history) {
      snaps.before(grid);
      grid.append(snaps, history);
    }
  }
}

