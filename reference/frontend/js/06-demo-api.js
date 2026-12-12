const ApiAdapter = {
  async login(username, password) {
    const u = db.users.find((x) => x.username.toLowerCase() === username.toLowerCase());
    const check = await hashPassword(password, u?.salt || 'PV-placeholder');
    assert(u && check === u.hash && u === account(u.id), 'نام کاربری یا رمز عبور درست نیست.');
    this.enter(u);
  },
  enter(u) {
    assert(u, 'این حساب دیگر وجود ندارد.');
    assert(u.status !== 'rejected', 'حساب شما مسدود یا درخواست عضویت رد شده است.');
    setUID(u.id);
    Router.go(u.role === 'admin' ? 'admin' : 'home');
  },
  async register(d) {
    assert(!db.settings.lock, 'ثبت‌نام موقتاً بسته است.');
    const contact = contactValues(d);
    assert(
      d.username.length >= 3 && d.fullName.length >= 3 && d.password.length >= 6,
      'نام، نام کاربری، راه تماس یا رمز عبور خیلی کوتاه است.',
    );
    const salt = id(),
      hash = await hashPassword(d.password, salt),
      key = id('REG');
    Store.mutate(
      'درخواست عضویت ' + d.fullName,
      (s) => {
        const a = s.settings;
        assert(!a.lock, 'ثبت‌نام بسته است.');
        assert(
          !s.users.some((u) => u.username.toLowerCase() === d.username.toLowerCase()),
          'این نام کاربری قبلاً ثبت شده است.',
        );
        s.users.push({
          id: key,
          fullName: d.fullName,
          username: d.username,
          ...contact,
          registered: now(),
          hash,
          salt,
          role: 'user',
          status: 'pending',
          createdAt: new Date().toLocaleDateString('fa-IR-u-nu-latn', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
          }),
          wallet: 0,
          note: '',
        });
      },
      false,
    );
    this.enter(account(key));
  },
  approve(k, status) {
    assert(account(k)?.role === 'user' && account(k).status !== status, 'وضعیت این حساب تغییر کرده است.');
    adminChange((status === 'approved' ? 'تأیید عضویت ' : 'مسدودسازی حساب ') + account(k).fullName, (s) => {
      const u = by(s.users, k);
      assert(u.role === 'user', 'تغییر حساب مدیر مجاز نیست.');
      u.status = status;
      if (status !== 'approved') delete u.tg;
    });
  },
  provision(s, tx) {
    assert(tx.status === 'approved' && !tx.sid, 'این سفارش قابل تحویل نیست.');
    assert(by(s.users, tx.uid)?.status === 'approved', 'ابتدا حساب کاربر را فعال کنید.');
    const m = tx.m;
    if (m.renew) {
      const service = by(s.services, m.renew);
      assert(service && service.uid === tx.uid && service.status === 'active', 'سرویس حذف یا تعلیق شده است.');
      service.end = Math.max(now(), service.end) + m.days * DAY;
      service.totalGb += m.totalGb;
      tx.sid = service.id;
    } else {
      const item = makeService(tx.uid, m);
      s.services.unshift(item);
      tx.sid = item.id;
    }
  },
  async sync() {
    const nodes = new Map();
    for (const item of db.services) {
      if (!nodes.has(item.location))
        nodes.set(item.location, { location: item.location, count: 0, active: 0, used: 0, total: 0 });
      const node = nodes.get(item.location);
      node.count++;
      node.active += Number(active(item));
      node.used += item.usedGb;
      node.total += item.totalGb;
    }
    return [...nodes.values()];
  },
};

