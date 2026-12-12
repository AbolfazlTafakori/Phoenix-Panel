// Data model and local adapter. Receipts are shared between restore points.
const KEY = 'phoenix.verify.private.preview.1',
  SESSION = KEY + '.uid',
  now = () => Date.now(),
  clone = (o) => JSON.parse(JSON.stringify(o));
const userStatus = { pending: 'در انتظار تأیید', approved: 'تأییدشده', rejected: 'مسدود' };
const txStatus = {
  pending_review: 'منتظر بررسی',
  approved: 'تأییدشده',
  revoked: 'لغو تأیید',
  rejected: 'رد شده',
};
const methods = { card: 'کارت‌به‌کارت', crypto: 'رمزارز', wallet: 'کیف پول' },
  kinds = { config: 'کانفیگ', panel: 'پنل' };
const colors = { crimson: 'قرمز', cyan: 'فیروزه‌ای', amber: 'نقره‌ای', emerald: 'زمردی', violet: 'بنفش' };
const statusTag = (s, person = false) =>
  pill(
    (person ? userStatus[s] : txStatus[s]) || userStatus[s],
    s === 'approved' ? 'emerald' : s.startsWith('pending') ? 'amber' : 'crimson',
  );
const by = (list, k) => list.find((x) => x.id === k),
  dayLeft = (s) => Math.max(0, Math.ceil((s.end - now()) / DAY)),
  active = (s) => s.status === 'active' && dayLeft(s) > 0 && s.totalGb > s.usedGb;
const account = (k) => by(db.users, k),
  service = (k) => by(db.services, k),
  transaction = (k) => by(db.tx, k);
const planFor = (pid, d = db) => {
  const t = d.types.find((t) => by(t.plans, pid));
  return [t, t && by(t.plans, pid)];
};
const log = (s, txt) => {
  s.logs.unshift({ at: now(), txt });
  s.logs.length = Math.min(100, s.logs.length);
};
const order = (t, p, sid = '') => ({
  kind: t.kind,
  typeId: t.id,
  typeTitle: t.title,
  planId: p.id,
  name: p.name,
  price: p.price,
  days: p.days,
  totalGb: p.totalGb,
  renew: sid,
});
const titleOf = (m) =>
  (m.renew ? 'تمدید ' : 'خرید ') +
  (m.name.startsWith(kinds[m.kind] + ' ') ? '' : kinds[m.kind] + ' ') +
  m.name;
const mobileOf = (u) =>
  u.phone ?? (/^\+?[0-9][0-9() -]{6,19}$/.test(digits(u.contact)) ? digits(u.contact) : '');
const tgHandleOf = (u) => u.handle ?? (/^@[a-zA-Z0-9_]{1,32}$/.test(u.contact) ? u.contact : '');
const tgNumberOf = (u) => u.tg?.userId || '';
function contactValues(d) {
  const phone = digits(d.phone)
      .replace(/[\s()-]/g, '')
      .replace(/^00/, '+'),
    raw = digits(d.handle || ''),
    handle = raw ? '@' + raw.replace(/^@/, '') : '';
  assert(phone || handle, 'شماره تماس یا نام کاربری تلگرام را وارد کنید.');
  assert(
    !phone || (/^\+?[0-9]{7,15}$/.test(phone) && !/^\+?0+$/.test(phone)),
    'شماره تماس باید بین 7 و 15 رقم باشد.',
  );
  assert(
    !handle || /^@[A-Za-z][A-Za-z0-9_]{3,30}[A-Za-z0-9]$/.test(handle),
    'نام کاربری تلگرام باید با حرف لاتین شروع شود و 5 تا 32 حرف، عدد یا زیرخط داشته باشد.',
  );
  return { phone, handle, contact: phone || handle };
}
