const ownerFilter = { users: '', services: '', finance: '' };
const orderBy = { users: 'pending', finance: 'new', services: 'end' };
const sortOptions = {
  users: [
    ['pending', 'ابتدا منتظرها'],
    ['name', 'نام کاربر'],
    ['wallet', 'بیشترین اعتبار'],
    ['count', 'بیشترین سرویس'],
  ],
  services: [
    ['end', 'نزدیک‌ترین انقضا'],
    ['usage', 'بیشترین مصرف نسبی'],
    ['name', 'نام سرویس'],
    ['remaining', 'بیشترین اعتبار'],
  ],
  finance: [
    ['new', 'جدیدترین'],
    ['old', 'قدیمی‌ترین'],
    ['amount', 'بیشترین مبلغ'],
    ['low', 'کمترین مبلغ'],
  ],
};
function sortedRows(k, rows) {
  const serviceCounts = new Map();
  if (k === 'users' && orderBy[k] === 'count')
    for (const s of db.services) if (active(s)) serviceCounts.set(s.uid, (serviceCounts.get(s.uid) || 0) + 1);
  const byName = new Intl.Collator('fa', { numeric: true });
  const compare = {
    pending: (a, b) => Number(b.status === 'pending') - Number(a.status === 'pending'),
    name: (a, b) => byName.compare(a.fullName || a.name, b.fullName || b.name),
    wallet: (a, b) => b.wallet - a.wallet,
    count: (a, b) => (serviceCounts.get(b.id) || 0) - (serviceCounts.get(a.id) || 0),
    end: (a, b) => a.end - b.end,
    remaining: (a, b) => b.end - a.end,
    usage: (a, b) => b.usedGb / b.totalGb - a.usedGb / a.totalGb,
    new: (a, b) => b.at - a.at,
    old: (a, b) => a.at - b.at,
    amount: (a, b) => b.amount - a.amount,
    low: (a, b) => a.amount - b.amount,
  };
  return rows.sort(compare[orderBy[k]]);
}
function bulkButton() {
  const count = listItems('users').filter((x) => x.status === 'pending').length;
  return btn(
    'bulk',
    count ? 'تأیید گروهی (' + n(count) + ')' : 'تأیید گروهی',
    'check-check',
    'sm primary',
    '',
    count ? '' : 'disabled',
  );
}
function contextualControls() {
  if (view === 'users' && $('.pageTop [data-a=bulk]')) $('.pageTop [data-a=bulk]').outerHTML = bulkButton();
  const restricted = !!ownerFilter[view],
    info = $('#ownerScope');
  if (info) {
    info.hidden = !restricted;
    info.innerHTML = restricted
      ? `<span>${icon('user-round', 16)} ${esc(account(ownerFilter[view])?.fullName || ownerFilter[view])}</span>` +
        btn('allPeople', 'حذف محدودیت کاربر', 'x', 'sm')
      : '';
  }
}
function accountLink(uid, fallback) {
  const u = account(uid);
  return u?.role === 'user'
    ? `<button class="userLink ownerLink" data-a="userProfile" data-id="${esc(uid)}">${esc(fallback || u.fullName)}</button>`
    : esc(fallback || 'حساب حذف‌شده');
}
function downloadServices() {
  const items = [
    ['شناسه', 'سرویس', 'مالک', 'نود', 'حجم مصرفی', 'حجم کل', 'روز باقی‌مانده', 'وضعیت'],
    ...listItems('services').map((s) => [
      s.id,
      s.name,
      account(s.uid)?.fullName || 'حساب حذف‌شده',
      s.location,
      s.usedGb,
      s.totalGb,
      dayLeft(s),
      s.status === 'suspended'
        ? 'تعلیق‌شده'
        : !dayLeft(s)
          ? 'منقضی'
          : s.usedGb >= s.totalGb
            ? 'اتمام حجم'
            : closeToEnd(s)
              ? 'نزدیک انقضا'
              : 'فعال',
    ]),
  ];
  const str = items
    .map((line) =>
      line
        .map(
          (v) => '"' + (/^\s*[+=@-]/.test(String(v)) ? "'" : '') + asciiText(v).replaceAll('"', '""') + '"',
        )
        .join(','),
    )
    .join('\r\n');
  download('Phoenix-services.csv', '\uFEFF' + str, 'text/csv;charset=utf-8');
}
Object.assign(actions, {
  byPerson(key) {
    const [k, u] = key.split(':');
    ownerFilter[k] = u;
    filters[k] = queries[k] = '';
    pages[k] = 1;
    financeTab = 'tx';
    Router.go(k);
  },
  allPeople() {
    ownerFilter[view] = '';
    pages[view] = 1;
    updateList();
  },
  csv(k) {
    if (k === 'services') downloadServices();
    else csv(k);
    toast('گزارش آماده شد.');
  },
  resetList() {
    ownerFilter[view] = filters[view] = queries[view] = '';
    orderBy[view] = sortOptions[view][0][0];
    pages[view] = 1;
    $('[name=orderBy]').value = orderBy[view];
    updateList();
  },
  bulk() {
    const pending = listItems('users').filter((u) => u.status === 'pending');
    assert(pending.length, 'درخواستی برای تأیید وجود ندارد.');
    const ids = new Set(pending.map((u) => u.id));
    const names =
      pending
        .slice(0, 4)
        .map((u) => u.fullName)
        .join('، ') + (ids.size > 4 ? ' و ' + n(ids.size - 4) + ' نفر دیگر' : '');
    ask(
      'تأیید گروهی عضویت',
      'عضویت ' + n(ids.size) + ' کاربر در همه صفحات نتایج فعلی تأیید شود؟ ' + names,
      () =>
        adminChange('تأیید گروهی ' + n(ids.size) + ' کاربر', (s) => {
          s.users.forEach((x) => {
            if (ids.has(x.id) && x.status === 'pending' && x.role === 'user') x.status = 'approved';
          });
        }),
      'تأیید ' + n(ids.size) + ' کاربر',
      false,
    );
  },
});
function polishPage() {
  if (!$('.ops')) return;
  const control = $('.bread button');
  if (control)
    control.setAttribute(
      'aria-expanded',
      !compactNav && matchMedia('(min-width:1001px)').matches ? 'true' : 'false',
    );
  if ($('#results')) {
    contextualControls();
    $('[name=orderBy]').onchange = (e) => {
      orderBy[view] = e.target.value;
      pages[view] = 1;
      updateList();
    };
  }
  if (view === 'admin') {
    for (const entry of $$('.legend button')) {
      const arc = $('.dial [data-key="' + entry.dataset.id.split(':')[1] + '"]');
      if (!arc) continue;
      entry.onpointerenter = entry.onfocus = () => arc.classList.add('peek');
      entry.onpointerleave = entry.onblur = () => arc.classList.remove('peek');
    }
  }
  if (view === 'crisis') {
    const f = $('#crisis'),
      preview = $('#broadcastPreview');
    const sync = () => {
      preview.innerHTML = msg(
        f.elements.message.value.trim() || 'متن اطلاعیه را وارد کنید.',
        f.elements.level.value,
        'megaphone',
      );
      preview.hidden = !f.elements.broadcast.checked;
    };
    f.addEventListener('input', sync);
    sync();
  }
}

