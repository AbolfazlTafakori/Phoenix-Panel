function sampleReceipt() {
  const c = document.createElement('canvas');
  c.width = 760;
  c.height = 460;
  const g = c.getContext('2d');
  g.fillStyle = '#f6f7fc';
  g.fillRect(0, 0, 760, 460);
  g.textAlign = 'center';
  g.fillStyle = '#147964';
  g.font = 'bold 34px Vazirmatn, sans-serif';
  g.fillText('رسید آزمایشی انتقال وجه', 380, 74);
  g.fillStyle = '#18273a';
  [
    'مبلغ  390,000  تومان',
    'شماره پیگیری  551904',
    'کارت مبدأ  •••• 4521',
    'نمونه آموزشی  •  فاقد اعتبار بانکی',
  ].forEach((v, i) => g.fillText(v, 380, 160 + 75 * i));
  return c.toDataURL('image/jpeg', 0.84);
}
function makeService(uid, m, custom = {}) {
  const key = id(m.kind === 'panel' ? 'PNL' : 'CFG');
  return {
    id: key,
    uid,
    kind: m.kind,
    typeTitle: m.typeTitle,
    planId: m.planId,
    name: m.name,
    totalGb: m.totalGb,
    usedGb: 0,
    end: now() + m.days * DAY,
    status: 'active',
    location: 'فرانکفورت • DE-01',
    link: 'https://demo.invalid/' + m.kind + '/' + key,
    login: m.kind === 'panel' ? 'pv_' + key.slice(-6) : '',
    secret: m.kind === 'panel' ? id('demo') : '',
    ...custom,
  };
}
function seed() {
  const data = {
    users: clone(initialUsers),
    types: clone(initialCatalog),
    services: [],
    tx: [],
    logs: [],
    cards: [
      { id: 'bank-a', name: 'ملت', owner: 'حساب آزمایشی فونیکس', number: '0000000000001001', active: true },
      { id: 'bank-b', name: 'سامان', owner: 'حساب دوم آزمایشی', number: '0000000000001002', active: true },
    ],
    nets: [
      ['USDT TRC20', 92000, 'tron'],
      ['USDT BEP20', 92000, 'bsc'],
      ['TON', 285000, 'ton'],
      ['TRX', 26500, 'tron'],
    ].map(([name, rate, chain], i) => ({
      id: 'net-' + i,
      name,
      rate,
      chain,
      address: 'DEMO_INVALID_' + name.replace(' ', '_') + '_PHOENIX_VERIFY',
      active: true,
    })),
    coupons: [
      { id: 'c1', code: 'PHOENIX20', percent: 20, used: 0, max: 100, active: true },
      { id: 'c2', code: 'VIP10', percent: 10, used: 0, max: 50, active: true },
    ],
    settings: {
      auto: true,
      unique: true,
      crypto: false,
      policy: 'manual',
      invite: '',
      warn: 5,
      webhook: '',
      maintenance: false,
      notice: 'سامانه در حال به‌روزرسانی است. لطفاً کمی بعد دوباره وارد شوید.',
      freeze: false,
      lock: false,
      broadcast: false,
      message: 'برای دریافت تغییرات جدید، اشتراک خود را به‌روزرسانی کنید.',
      level: 'cyan',
    },
  };
  data.users
    .filter((x) => x.role === 'user')
    .forEach((x, i) => {
      const registered =
        now() -
        (x.status === 'pending' ? Math.max(1, i - 1) * 3600000 : ([16, 13, 0, 0, 0, 20][i] || 20) * DAY);
      x.phone = '+120255501' + String(i + 10);
      x.handle = x.contact;
      x.registered = registered;
      if (x.id === 'u-reza')
        x.tg = {
          userId: '710000002',
          at: now(),
          bot: '',
          alerts: ['ready', 'payment', 'expire', 'volume', 'service'],
          quiet: [],
        };
      x.createdAt = new Date(registered).toLocaleDateString('fa-IR-u-nu-latn', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      });
    });
  const ids = ['CFG-8801', 'CFG-4412', 'CFG-1095', 'PNL-301', 'PNL-512'];
  ['cp-12', 'cp-32', 'cp-22', 'pp-12', 'pp-32', 'cp-32'].forEach((pid, i) => {
    const m = order(...planFor(pid, data)),
      uid = i === 5 ? 'u-reza' : 'u-ali',
      sid = ids[i] || '',
      isCard = i === 5;
    if (sid)
      data.services.push(
        makeService(uid, m, {
          id: sid,
          usedGb: [34, 78, 21, 410, 2120][i],
          end: now() + [22, 3, 16, 18, 4][i] * DAY,
          location: ['آلمان • DE-01', 'ترکیه • TR-02', 'هلند • NL-04', 'آلمان • DE-03', 'فنلاند • FI-01'][i],
          link: 'https://demo.invalid/' + m.kind + '/' + sid,
        }),
      );
    const mockTime = new Date();
    mockTime.setDate(mockTime.getDate() - [6, 4, 3, 2, 1, 0][i]);
    const at = +mockTime;
    data.tx.unshift({
      id: 'TX-' + [9024, 9025, 9026, 9011, 9012, 9038][i],
      uid,
      customer: by(data.users, uid).fullName,
      m,
      amount: m.price,
      discount: 0,
      extra: 0,
      code: '',
      at,
      paidAt: isCard ? 0 : at,
      method: isCard ? 'card' : 'wallet',
      ref: isCard ? '551904' : '',
      last: isCard ? '4521' : '',
      destination: isCard ? 'ملت • 0000000000001001' : '',
      chain: '',
      qty: '',
      note: '',
      reason: '',
      refunded: false,
      status: isCard ? 'pending_review' : 'approved',
      sid,
      receipt: isCard ? 'demo' : '',
    });
  });
  log(data, 'تحویل پنل PNL-512 به علی رضایی');
  data.logs[0].at = now() - DAY;
  log(data, 'ثبت‌نام سارا محمدی در انتظار تأیید');
  data.logs[0].at = now() - 3600000;
  log(data, 'رسید TX-9038 در صف بررسی مالی');
  return { version: 1, rev: id(), data, images: { demo: sampleReceipt() }, history: [], snapshots: [] };
}
let state,
  db,
  uid = '',
  impersonated = '',
  volatile = false,
  view = 'auth';
const principal = () => account(uid),
  me = () => account(impersonated || uid),
  isAdmin = () => principal()?.role === 'admin' && principal().status === 'approved';
function setUID(k) {
  if (uid !== k) {
    $$('.toast').forEach((t) => t.remove());
    resetTgUI();
  }
  uid = k;
  impersonated = '';
  try {
    sessionStorage.setItem(SESSION, k);
  } catch {}
}
function publish(obj) {
  state = obj;
  db = obj.data;
}
function collect(s) {
  const used = new Set(
    [s.data, ...s.history.map((h) => h.data), ...s.snapshots.map((h) => h.data)].flatMap((d) =>
      d.tx.map((t) => t.receipt),
    ),
  );
  for (const k of Object.keys(s.images)) if (!used.has(k)) delete s.images[k];
}
const Store = {
  init() {
    let raw;
    try {
      raw = localStorage.getItem(KEY);
      uid = sessionStorage.getItem(SESSION) || '';
    } catch {
      volatile = true;
    }
    if (raw) {
      try {
        publish(validate(JSON.parse(raw)));
        return;
      } catch {
        volatile = true;
        uid = '';
      }
    }
    publish(seed());
    if (!volatile) {
      try {
        localStorage.setItem(KEY, JSON.stringify(state));
      } catch {
        volatile = true;
      }
    }
  },
  save(next) {
    next.rev = id();
    collect(next);
    if (!volatile) {
      const old = localStorage.getItem(KEY);
      if (old && JSON.parse(old).rev !== state.rev) {
        this.refresh();
        throw Error('اطلاعات در برگه دیگری تغییر کرد. دوباره تلاش کنید.');
      }
      while (true) {
        try {
          localStorage.setItem(KEY, JSON.stringify(next));
          break;
        } catch {
          if (next.history.length <= 1)
            throw Error('فضای مرورگر کافی نیست. بکاپ بگیرید و رسیدهای قدیمی یا نقاط بازیابی را پاک کنید.');
          next.history.pop();
          collect(next);
        }
      }
    }
    publish(next);
  },
  mutate(label, fn, admin = true) {
    if (admin) assert(isAdmin() && !impersonated, 'دسترسی مدیریت لازم است.');
    const next = {
      ...state,
      data: clone(db),
      history: [...state.history],
      snapshots: [...state.snapshots],
      images: { ...state.images },
    };
    if (admin) next.history = [{ id: id(), at: now(), label, data: db }, ...state.history].slice(0, 35);
    fn(next.data, next);
    log(next.data, label);
    this.save(next);
  },
  refresh() {
    try {
      const s = JSON.parse(localStorage.getItem(KEY));
      if (!s) {
        setUID('');
        location.reload();
        return;
      }
      if (s.rev === state.rev) return;
      publish(validate(s));
      Router.render();
      if (me()?.status === 'approved') toast('اطلاعات به‌روز شد.');
    } catch {
      setUID('');
      Router.go('auth');
      toast('دریافت تغییرات ممکن نشد.', 'crimson');
    }
  },
};
function adminChange(label, fn) {
  Store.mutate(label, fn);
  Router.render();
  toast(label);
}
async function hashPassword(pass, salt) {
  const encoder = new TextEncoder();
  assert(crypto.subtle, 'برای این بخش، فایل را در مرورگر به‌روز یا روی HTTPS باز کنید.');
  const key = await crypto.subtle.importKey('raw', encoder.encode(pass), 'PBKDF2', false, ['deriveBits']);
  const res = await crypto.subtle.deriveBits(
    { name: 'PBKDF2', hash: 'SHA-256', salt: encoder.encode(salt), iterations: 120000 },
    key,
    256,
  );
  return [...new Uint8Array(res)].map((x) => x.toString(16).padStart(2, '0')).join('');
}
