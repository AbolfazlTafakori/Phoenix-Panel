// Local payment ledger. Approval and provisioning are separate operations.
const PaymentAdapter = {
  unique(base) {
    const reserved = new Set(
      db.tx.filter((t) => t.status === 'pending_review' && t.method === 'card').map((t) => t.amount),
    );
    let extra = 1 + Math.floor(Math.random() * 999);
    for (let i = 0; i < 999; i++, extra = (extra % 999) + 1) if (!reserved.has(base + extra)) return extra;
    throw Error('شناسه مبلغ آزاد نیست. روش دیگری انتخاب کنید.');
  },
  quote(c) {
    const coupon = c.code ? db.coupons.find((x) => x.code === c.code && x.active && x.used < x.max) : null;
    assert(!c.code || coupon, 'کد تخفیف نامعتبر یا تمام شده است.');
    const discount = coupon ? Math.round((c.m.price * coupon.percent) / 100) : 0;
    const base = c.m.price - discount;
    const extra = base > 0 && c.method === 'card' && db.settings.unique ? c.extra || this.unique(base) : 0;
    const amount = base + extra;
    const net = by(db.nets, c.net);
    let qty = '';
    if (c.method === 'crypto' && net) {
      const scale = net.chain === 'ton' ? 9 : net.chain === 'bsc' ? 18 : 6;
      const val = (BigInt(amount) * 10n ** BigInt(scale) + BigInt(net.rate) - 1n) / BigInt(net.rate);
      const full = val.toString().padStart(scale + 1, '0');
      qty = full.slice(0, -scale) + '.' + full.slice(-scale);
    }
    return { discount, extra, amount, qty };
  },
  submit(c, d) {
    const u = me(),
      a = db.settings;
    assert(
      u?.status === 'approved' && !a.maintenance && !a.freeze && u.id === c.uid,
      'در حال حاضر ثبت سفارش ممکن نیست.',
    );
    assert(d.terms, 'پذیرش قوانین ضروری است.');
    assert(!c.reading, 'فشرده‌سازی تصویر هنوز تمام نشده است.');
    assert(
      !d.coupon || c.code === d.coupon.toUpperCase(),
      'ابتدا «اعمال کد» را بزنید یا کد تخفیف را پاک کنید.',
    );
    const { discount, extra, amount, qty } = this.quote(c),
      card = by(db.cards, c.card),
      net = by(db.nets, c.net);
    const [type, plan] = planFor(c.m.planId);
    assert(type?.active && plan.price === c.m.price, 'پلن تغییر کرده است. دوباره انتخاب کنید.');
    if (c.m.renew) {
      const srv = service(c.m.renew);
      assert(srv && srv.uid === u.id && srv.status === 'active', 'تمدید این سرویس در دسترس نیست.');
    }
    const m = c.method,
      ref = digits(d.ref || ''),
      last = digits(d.last || '');
    if (m === 'card') {
      assert(card?.active, 'کارت فعالی انتخاب نشده است.');
      assert(
        /^\d{4,30}$/.test(ref) && /^\d{4}$/.test(last),
        'شماره پیگیری و 4 رقم آخر کارت را درست وارد کنید.',
      );
      assert(c.img, 'تصویر رسید واریز الزامی است.');
      assert(
        !extra ||
          !db.tx.some((t) => t.status === 'pending_review' && t.method === 'card' && t.amount === amount),
        'مبلغ قبلاً استفاده شده است. سفارش را دوباره باز کنید.',
      );
    } else if (m === 'crypto') {
      assert(net?.active, 'شبکه فعال انتخاب کنید.');
      assert(/^[a-zA-Z0-9+/_=-]{6,160}$/.test(ref), 'شناسه تراکنش معتبر وارد کنید.');
    } else assert(u.wallet >= amount, 'موجودی کافی نیست.');
    if (ref)
      assert(
        !db.tx.some(
          (t) => t.method === m && t.ref.toLowerCase() === ref.toLowerCase() && t.status !== 'rejected',
        ),
        'این شناسه تراکنش قبلاً ثبت شده است.',
      );
    const paid = m === 'wallet' || (m === 'crypto' && a.crypto);
    const tx = {
      id: id('TX'),
      uid: u.id,
      customer: u.fullName,
      m: c.m,
      amount,
      extra,
      discount,
      qty,
      at: now(),
      paidAt: paid ? now() : 0,
      code: c.code,
      method: m,
      ref,
      last,
      destination:
        m === 'card'
          ? card.name + ' • ' + card.number + ' • ' + card.owner
          : m === 'crypto'
            ? net.name + ' • ' + net.address
            : '',
      chain: m === 'crypto' ? net.chain : '',
      note: '',
      reason: '',
      refunded: false,
      status: paid ? 'approved' : 'pending_review',
      sid: '',
      receipt: c.img ? id('IMG') : '',
    };
    Store.mutate(
      'ثبت سفارش ' + tx.id,
      (s, next) => {
        if (c.img) next.images[tx.receipt] = c.img;
        if (c.code) s.coupons.find((x) => x.code === c.code).used++;
        if (m === 'wallet') by(s.users, u.id).wallet -= amount;
        s.tx.unshift(tx);
        if (paid && a.auto) ApiAdapter.provision(s, tx);
      },
      false,
    );
    return tx.id;
  },
  review(k, action, d) {
    const t = transaction(k),
      approve = action === 'approve',
      reject = action === 'reject',
      revoke = action === 'revoke',
      deliver = action === 'deliver';
    if (reject) assert(d.reason, 'دلیل رد رسید را بنویسید.');
    const name = {
      approve: 'پرداخت تأیید شد',
      reject: 'رسید رد شد',
      deliver: 'سرویس تحویل شد',
      revoke: 'تأیید پرداخت لغو شد',
      save: 'یادداشت ذخیره شد',
    }[action];
    adminChange(name + ' • ' + t.id, (s) => {
      const t = by(s.tx, k);
      t.note = d.note || '';
      if (revoke || deliver) assert(t.status === 'approved', 'وضعیت سفارش تغییر کرده است.');
      if (approve || reject) assert(t.status === 'pending_review', 'سفارش قبلاً بررسی شده است.');
      if (approve) {
        t.status = 'approved';
        t.paidAt = now();
        if (s.settings.auto) ApiAdapter.provision(s, t);
      }
      if (deliver) ApiAdapter.provision(s, t);
      if (reject) {
        t.status = 'rejected';
        t.reason = d.reason;
        const coupon = s.coupons.find((c) => c.code === t.code);
        if (coupon?.used) coupon.used--;
      }
      if (revoke) {
        t.status = 'revoked';
        const srv = by(s.services, t.sid);
        if (srv) srv.status = 'suspended';
        if (d.refund) {
          const user = by(s.users, t.uid);
          assert(user, 'کاربر حذف شده است.');
          user.wallet += t.amount;
          t.refunded = true;
        }
      }
    });
  },
};
