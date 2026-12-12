// Admin workspace
const modules = {
  admin: ['داشبورد مدیریت', 'layout-dashboard'],
  finance: ['مرکز مالی', 'wallet-cards'],
  users: ['مدیریت کاربران', 'users-round'],
  services: ['مدیریت سرویس‌ها', 'server'],
  catalog: ['پلن‌ها و قوانین', 'layers'],
  lessons: ['مدیریت آموزش‌ها', 'book-open'],
  telegram: ['ربات تلگرام', 'send'],
  automation: ['اتوماسیون', 'workflow'],
  crisis: ['مدیریت بحران', 'siren'],
  backup: ['پشتیبان‌گیری', 'database-backup'],
};
const adminViews = {},
  filters = { finance: '', users: '', services: '' },
  queries = { users: '', services: '', finance: '' };
let financeTab = 'tx',
  catalogTab = 'config';
const pendingTx = () => db.tx.filter((t) => t.status === 'pending_review'),
  waiting = () => db.users.filter((x) => x.role === 'user' && x.status === 'pending');
const tabset = (action, items, current) =>
  `<div class="types">${items.map(([k, l, i]) => btn(action, l, i, k === current ? 'selected' : '', k, `aria-pressed="${k === current}"`)).join('')}</div>`;
const loadSize = () => new Blob([JSON.stringify(state)]).size;
const sizeStr = (x) => n(Math.round(x / 1024)) + ' کیلوبایت';
const table = (cols, rows, title = 'موردی پیدا نشد.') =>
  rows.length
    ? `<div class="table-box tableWrap"><table><thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((v, i) => `<td data-label="${esc(cols[i])}">${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
    : empty(title);
const titleId = (title, key) => `<div><strong>${esc(title)}</strong><br>${mono(key)}</div>`;
const tools = (...items) => `<div class="actions tools">${items.join('')}</div>`;
const heading = (title, extra = '') =>
  `<div class="row"><h3>${esc(title)}</h3><div class="actions">${extra}</div></div>`;
const widget = (l, content, act = '') =>
  `<section class="glass panel stack">${heading(l, act)}${content}</section>`;
const csvBtn = (k, l = 'خروجی CSV') => btn('csv', l, 'file-spreadsheet', 'sm', k);
const explorer = {
  tron: 'https://tronscan.org/#/transaction/',
  bsc: 'https://bscscan.com/tx/',
  ton: 'https://tonviewer.com/transaction/',
};
function inspector(k) {
  const t = transaction(k);
  assert(t, 'این سفارش دیگر موجود نیست.');
  const pending = t.status === 'pending_review',
    ok = t.status === 'approved';
  show(
    'بررسی سفارش ' + k,
    `<div class="row"><h3>${esc(titleOf(t.m))}</h3>${statusTag(t.status)}</div>
 <div class="splitRows">${row('خریدار', esc(t.customer))}${row('ثبت', date(t.at)) + (t.paidAt ? row('تأیید پرداخت', date(t.paidAt)) : '')}${row('مبلغ', money(t.amount)) + row('شناسه کاربر', mono(t.uid))}${row('روش', methods[t.method])}
 ${t.code ? row('کد تخفیف', esc(t.code)) : ''}${t.extra ? row('مبلغ یکتا', money(t.extra)) : ''}${t.last ? row('چهار رقم مبدأ', mono(t.last)) : ''}${t.sid ? row('سرویس', mono(t.sid)) : ''}</div>
 ${t.destination ? row('مقصد', esc(t.destination)) : ''}${t.ref ? row('پیگیری', mono(t.ref)) : ''}
 ${t.chain ? row('مقدار ارز', mono(t.qty)) + `<a href="${explorer[t.chain] + encodeURIComponent(t.ref)}" target="_blank" rel="noopener noreferrer">بررسی TXID در مرورگر بلاک‌چین ${icon('external-link', 16)}</a>` : ''}
 ${t.receipt ? `<img class="receipt" alt="رسید پرداخت" src="${state.images[t.receipt]}">` : t.method === 'card' ? msg('تصویر این رسید بایگانی نشده یا پاک شده است.') : ''}
 ${t.reason ? msg(t.reason, 'crimson') : ''}${t.refunded ? msg('مبلغ به کیف پول برگشت.', 'emerald') : ''}
 <form class="stack" id="review"><input type="hidden" name="key" value="${t.id}">${area('note', 'یادداشت داخلی مدیر', t.note, 2)}
 ${pending ? field('reason', 'دلیل رد رسید (فقط برای رد)') : ok ? check('refund', 'هنگام لغو تأیید، مبلغ به کیف پول کاربر برگردد.') : ''}
 <div class="actions">${pending ? btn('review', db.settings.auto ? 'تأیید و تحویل سرویس' : 'تأیید پرداخت', 'check', 'good', 'approve') + btn('review', 'رد رسید', 'x', 'danger', 'reject') : ok ? (!t.sid ? btn('review', 'تحویل سرویس', 'package-check', 'primary', 'deliver') : '') + btn('review', 'لغو تأیید', 'undo-2', 'danger', 'revoke') : ''}${btn('review', 'ذخیره یادداشت', 'file-check-2', '', 'save')}</div></form>`,
    true,
  );
}
const resources = { cards: 'کارت بانکی', nets: 'شبکه ارزی', coupons: 'کد تخفیف' };
function resourceTable(r) {
  const first = db.cards.find((x) => x.active);
  const rows = db[r].map((x) => [
    titleId(x.name || x.code, r === 'cards' ? x.number : r === 'nets' ? x.address : n(x.percent) + '%'),
    r === 'cards' ? esc(x.owner) : r === 'nets' ? money(x.rate) : n(x.used) + ' از ' + n(x.max),
    x.active ? pill(r === 'cards' && first === x ? 'اصلی' : 'فعال', 'emerald') : pill('خاموش', 'crimson'),
    tools(
      mini('editResource', 'ویرایش', 'pencil', x.id),
      mini('toggleRes', x.active ? 'غیرفعال‌سازی' : 'فعال‌سازی', 'power', x.id, x.active ? '' : 'good'),
      r === 'cards' && first !== x && x.active
        ? mini('primaryCard', 'انتخاب کارت اصلی', 'badge-check', x.id)
        : '',
      mini('deleteRes', 'حذف', 'trash-2', x.id, 'danger'),
    ),
  ]);
  return widget(
    'مدیریت ' + resources[r],
    table(
      [
        resources[r],
        r === 'cards' ? 'صاحب حساب' : r === 'nets' ? 'نرخ تومانی' : 'دفعات استفاده',
        'وضعیت',
        'عملیات',
      ],
      rows,
    ),
    btn('editResource', 'افزودن ' + resources[r], 'plus', 'primary sm'),
  );
}
Object.assign(actions, {
  finTab(k) {
    financeTab = k;
    Router.render();
  },
  catalogTab(k) {
    catalogTab = k;
    Router.render();
  },
  inspect: inspector,
  review(act) {
    const d = trimForm($('#review')),
      fn = () => PaymentAdapter.review(d.key, act, d);
    if (act === 'revoke')
      ask(
        'لغو تأیید تراکنش',
        'پس از لغو، سرویس مربوط تعلیق می‌شود. ' +
          (d.refund ? 'مبلغ نیز به کیف پول برمی‌گردد.' : 'مبلغ به کیف پول برنمی‌گردد.'),
        fn,
        'لغو تأیید',
      );
    else fn();
  },
  approveUser: (k) => ApiAdapter.approve(k, 'approved'),
  impersonate(k) {
    assert(isAdmin() && account(k)?.status === 'approved', 'کاربر فعال نیست.');
    impersonated = k;
    Router.go('home');
  },
  deleteUser(k) {
    const u = account(k);
    assert(u.role === 'user', 'حذف مدیر مجاز نیست.');
    ask(
      'حذف حساب ' + u.fullName,
      'حساب و سرویس‌های این کاربر حذف می‌شوند. سوابق مالی باقی می‌مانند.',
      () =>
        adminChange('حذف حساب ' + u.fullName, (s) => {
          s.users = s.users.filter((x) => x.id !== k);
          s.services = s.services.filter((x) => x.uid !== k);
          for (const t of s.tx)
            if (t.uid === k && t.status === 'pending_review') {
              t.status = 'rejected';
              t.reason = 'حذف حساب کاربر';
            }
        }),
      'حذف حساب',
    );
  },
  extend: (k) =>
    adminChange('افزودن 30 روز • ' + k, (s) => {
      const srv = by(s.services, k);
      srv.end = Math.max(now(), srv.end) + 30 * DAY;
    }),
  suspend: (k) =>
    adminChange('تغییر وضعیت سرویس • ' + k, (s) => {
      const srv = by(s.services, k);
      srv.status = srv.status === 'active' ? 'suspended' : 'active';
    }),
  resetUsage: (k) =>
    ask(
      'ریست ترافیک',
      'مصرف ثبت‌شده سرویس ' + k + ' صفر شود؟',
      () => adminChange('ریست مصرف • ' + k, (s) => (by(s.services, k).usedGb = 0)),
      'ریست مصرف',
    ),
  deleteService: (k) =>
    ask(
      'حذف سرویس',
      'سرویس ' + k + ' حذف شود؟',
      () => adminChange('حذف سرویس • ' + k, (s) => (s.services = s.services.filter((x) => x.id !== k))),
      'حذف',
    ),
  deleteType: (k) =>
    ask(
      'حذف نوع سرویس',
      'تمامی پلن‌های این نوع حذف می‌شوند و امکان تمدید آن‌ها بسته می‌شود.',
      () => adminChange('حذف نوع سرویس', (s) => (s.types = s.types.filter((x) => x.id !== k))),
      'حذف نوع',
    ),
  deletePlan: (k) =>
    ask(
      'حذف پلن',
      'خرید و تمدید این پلن بسته می‌شود. ادامه می‌دهید؟',
      () =>
        adminChange('حذف پلن', (s) => {
          const [t] = planFor(k, s);
          t.plans = t.plans.filter((p) => p.id !== k);
        }),
      'حذف پلن',
    ),
});
forms.review = () => actions.review('save');

document.addEventListener('click', (e) => {
  if (e.target.matches('.receipt')) e.target.classList.toggle('zoom');
});

