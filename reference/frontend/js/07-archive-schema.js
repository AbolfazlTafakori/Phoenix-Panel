// Validate both live data and restore points before accepting a backup.
function validate(input) {
  const { z } = Schema,
    S = z.string().max(8000),
    K = z.string().regex(/^[A-Za-z0-9_-]{1,70}$/),
    opt = K.or(z.literal('')),
    B = z.boolean(),
    N = z.number().int().nonnegative().safe(),
    P = N.min(1),
    kind = z.enum(['config', 'panel']),
    at = N.max(8640000000000000);
  const list = (s) =>
    z.array(z.object({ id: K, ...s })).refine((v) => new Set(v.map((x) => x.id)).size === v.length);
  const plan = { name: S, days: P, totalGb: P, capacity: S, price: P, oldPrice: N, tag: S };
  const chain = z.enum(['tron', 'ton', 'bsc']);
  const botName = z
    .string()
    .regex(/^(?:[A-Za-z0-9_]{2,29}bot|ref-[a-f0-9]{32})$/i)
    .or(z.literal(''));
  const listed = z
    .array(z.enum(['member', 'payment', 'ready', 'expire', 'volume', 'service', 'system']))
    .max(7);
  const telegram = z.object({
    owner: z
      .string()
      .refine((v) => v === '' || validOwner(v))
      .optional(),
    archive: z.object({
      enabled: B,
      bot: botName,
      group: z
        .string()
        .regex(/^-[1-9]\d{0,15}$/)
        .or(z.literal('')),
      topic: z
        .string()
        .regex(/^[1-9]\d{0,9}$/)
        .or(z.literal('')),
      freq: z.enum(['1', '3', '6', '12', 'day', 'week']),
      time: z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/),
      zone: z.enum(['Asia/Tehran', 'UTC']),
      weekday: z.enum(['0', '1', '2', '3', '4', '5', '6']),
    }),
    sale: z.object({
      enabled: B,
      bot: botName,
      events: listed,
      days: P.max(90),
      usage: P.max(100),
      plans: B,
      renew: B,
      orders: B,
    }),
  });
  const data = z.object({
    users: list({
      phone: z.string().max(20).optional(),
      handle: z.string().max(33).optional(),
      registered: at.optional(),
      tg: z
        .object({
          userId: z
            .string()
            .regex(/^[1-9]\d{0,15}$/)
            .optional(),
          at: P,
          bot: botName,
          alerts: listed,
          quiet: z.array(K),
        })
        .optional(),
      fullName: S,
      username: S,
      contact: S,
      role: z.enum(['user', 'admin']),
      hash: z.string().regex(/^[a-f0-9]{64}$/),
      salt: K,
      status: z.enum(['pending', 'approved', 'rejected']),
      createdAt: S,
      wallet: N,
      note: S,
    }).refine(
      (a) =>
        a.filter((u) => u.role === 'admin').length === 1 &&
        a.some((u) => u.role === 'admin' && u.status === 'approved') &&
        new Set(a.map((u) => u.username.toLowerCase())).size === a.length,
    ),
    types: list({
      kind,
      title: S,
      badge: S,
      description: S,
      features: z.array(S),
      rules: z.array(S),
      techNotes: z.array(S),
      importantNotice: S,
      faqs: z.array(z.object({ q: S, a: S })),
      color: z.enum(Object.keys(colors)),
      active: B,
      plans: list(plan),
    }),
    services: list({
      personal: z.object({ owner: K, label: z.string().max(32) }).optional(),
      uid: K,
      kind,
      typeTitle: S,
      planId: K,
      name: S,
      totalGb: P,
      usedGb: N,
      end: at,
      status: z.enum(['active', 'suspended']),
      location: S,
      link: S.max(500),
      login: S,
      secret: S,
    }),
    tx: list({
      uid: K,
      customer: S,
      m: z.object({
        kind,
        typeId: K,
        typeTitle: S,
        planId: K,
        name: S,
        price: P,
        days: P,
        totalGb: P,
        renew: opt,
      }),
      amount: N,
      discount: N,
      extra: N,
      code: S,
      at,
      paidAt: at,
      method: z.enum(Object.keys(methods)),
      ref: S,
      last: S,
      destination: S,
      chain: chain.or(z.literal('')),
      qty: S,
      note: S,
      reason: S,
      refunded: B,
      status: z.enum(Object.keys(txStatus)),
      sid: opt,
      receipt: opt,
    }),
    logs: z.array(z.object({ at, txt: S })),
    cards: list({ name: S, owner: S, number: z.string().regex(/^\d{16}$/), active: B }),
    nets: list({ name: S, rate: P, chain, address: S.max(240), active: B }),
    coupons: list({ code: S, percent: P.max(100), used: N, max: P, active: B }),
    settings: z.object({
      lessons: list({
        name: z.string().min(1).max(85),
        category: z.string().min(1).max(32),
        steps: z.array(z.string().min(1).max(1400)).min(1).max(24),
        visible: B,
        dest: z.enum(['', 'config', 'panel', 'orders', 'hub', 'tgMe', 'renew-config', 'renew-panel']),
      }).optional(),
      telegram: telegram.optional(),
      auto: B,
      unique: B,
      crypto: B,
      policy: z.enum(['manual', 'invite', 'all']),
      invite: S,
      warn: N,
      webhook: S,
      maintenance: B,
      notice: S,
      freeze: B,
      lock: B,
      broadcast: B,
      message: S,
      level: z.enum(['cyan', 'amber', 'crimson']),
    }),
  });
  const point = list({ at, label: S, data });
  const result = z
    .object({
      version: z.literal(1),
      rev: K,
      data,
      history: point,
      snapshots: point,
      images: z.record(K, z.string().regex(/^data:image\/jpeg;base64,[A-Za-z0-9+/]+=*$/)),
    })
    .safeParse(input);
  assert(result.success, 'ساختار یا نسخه فایل پشتیبان معتبر نیست.');
  const obj = result.data;
  for (const d of [obj.data, ...obj.history.map((h) => h.data), ...obj.snapshots.map((h) => h.data)]) {
    d.settings.policy = 'manual';
    d.settings.invite = '';
    for (const u of d.users) if (u.status !== 'approved') delete u.tg;
    if (d.settings.telegram) {
      const { archive: a, sale: b, owner } = d.settings.telegram;
      assert(!a.group || validGroup(a.group), 'شناسه گروه نامعتبر است.');
      assert(!a.topic || (a.group && Number(a.topic) <= 2147483647), 'شناسه موضوع نامعتبر است.');
      assert(!a.bot || a.bot.toLowerCase() !== b.bot.toLowerCase(), 'ربات‌ها باید مستقل باشند.');
      assert(
        !(a.enabled && a.bot.startsWith('ref-')) || (validOwner(owner) && validGroup(a.group)),
        'مقصد بکاپ نامعتبر است.',
      );
    }
    const linked = d.users.filter((u) => u.tg?.userId).map((u) => u.tg.userId);
    assert(
      linked.every(validOwner) && new Set(linked).size === linked.length,
      'شناسه عددی تکراری یا نامعتبر است.',
    );
    assert(
      d.tx.every((t) => !t.receipt || Object.hasOwn(obj.images, t.receipt)),
      'یکی از تصاویر رسید در فایل موجود نیست.',
    );
    const plans = d.types.flatMap((x) => x.plans.map((p) => p.id));
    assert(plans.length === new Set(plans).size, 'شناسه‌های تکراری در کاتالوگ پیدا شد.');
  }
  return obj;
}

