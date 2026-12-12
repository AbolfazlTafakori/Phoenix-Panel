// The chat is a local, read-only projection of panel data. Payment and delivery are never triggered here.
function simulatedId(u) {
  let value = 710000000 + db.users.indexOf(u);
  while (
    db.users.some((p) => p.tg?.userId === String(value) && p.id !== u.id) ||
    String(value) === tgSettings().owner
  )
    value++;
  return String(value);
}
const tgLinked = (u, d = tgSettings().sale) =>
  u?.role === 'user' && u.status === 'approved' && validOwner(u.tg?.userId) && u.tg.bot === d.bot;
const tgAllowed = (u, d) =>
  !!d?.enabled && !db.settings.maintenance && tgLinked(u, d) && u.tg.userId !== tgSettings().owner;
const tgPreviewUser = () =>
  tgExample === '@unknown'
    ? undefined
    : members().find((u) => u.id === tgExample) ||
      members().find((u) => tgLinked(u)) ||
      members().find((u) => u.status === 'approved') ||
      members()[0];
const tgOwned = (u) => db.services.filter((s) => s.uid === u.id);
const tgLabel = (s) => (s.personal?.owner === s.uid ? digits(s.personal.label) : '');
const tgTitle = (s) => tgLabel(s) || s.name;
function tgStatus(s) {
  return s.status === 'suspended'
    ? 'تعلیق‌شده'
    : !dayLeft(s)
      ? 'منقضی'
      : s.usedGb >= s.totalGb
        ? 'تمام شدن حجم'
        : 'فعال';
}
function tgAlerts(u, d, channel = 'site') {
  if (!u || u.role !== 'user' || u.status !== 'approved' || db.settings.maintenance) return [];
  const site = channel === 'site',
    preview = channel === 'preview',
    rows = [];
  if (!site && !tgAllowed(u, d)) return [];
  const record = (key, title, desc, s) => {
    if (!site && (!d.events.includes(key) || !u.tg.alerts.includes(key) || (s && u.tg.quiet.includes(s.id))))
      return;
    rows.push({ key, title, desc, id: s?.id || '' });
  };
  if (u.status === 'approved') {
    for (const s of tgOwned(u)) {
      const remaining = dayLeft(s),
        used = (s.usedGb * 100) / s.totalGb;
      if (!active(s)) {
        record('service', tgStatus(s), tgTitle(s) + ' · ' + s.id, s);
        continue;
      }
      if (remaining <= (site ? db.settings.warn : d.days))
        record('expire', n(remaining) + ' روز تا پایان اعتبار', tgTitle(s) + ' · ' + s.id, s);
      if (used >= (site ? 80 : d.usage))
        record(
          'volume',
          n(Math.floor(used)) + '% از حجم استفاده شده',
          tgTitle(s) + ' · ' + n(s.totalGb - s.usedGb) + ' گیگابایت باقی مانده',
          s,
        );
    }
    for (const t of db.tx.filter((x) => x.uid === u.id).slice(0, 5)) {
      const desc = t.m.name + ' · ' + t.id;
      record('payment', t.status === 'approved' ? 'پرداخت تأییدشده' : txStatus[t.status], desc);
      if (t.status === 'approved' && t.sid && db.services.some((s) => s.uid === u.id && s.id === t.sid))
        record('ready', t.m.renew ? 'سرویس تمدید شد' : 'سرویس تحویل شد', t.m.name + ' · ' + t.sid);
    }
  }
  if (db.settings.broadcast) record('system', 'اطلاعیه فونیکس', db.settings.message);
  record('member', 'عضویت تأیید شده است', u.fullName);
  return rows;
}
const tgEventLabel = (id, d) =>
  id === 'expire'
    ? n(d.days) + ' روز مانده به پایان اعتبار'
    : id === 'volume'
      ? 'با رسیدن به ' + n(d.usage) + '% از حجم'
      : tgEvents[id][1];
function salesPanel(d) {
  const people = members(),
    u = tgPreviewUser(),
    linked = people.filter((p) => tgAllowed(p, d)).length;
  return `<div class="tgGrid tgSales">
 <form id="telegramSettings" class="sheet tgSettings">
 ${connectionFields(d, false)}
 <div class="tgPermissions">${[
   ['plans', 'مشاهده پلن‌ها'],
   ['renew', 'تمدید سرویس'],
   ['orders', 'سفارش‌ها'],
 ]
   .map(([k, l]) => tgSwitch(k, l, d[k]))
   .join('')}</div>
 <hr>${tgHead('اعلان‌های تلگرام', 'bell', '<small id="evCount"></small>')}
 <div class="tgEventList">${Object.entries(tgEvents)
   .map(([k, [l, h, i]]) => tgSwitch('ev_' + k, l, d.events.includes(k), h, i))
   .join('')}</div>
 <div class="tgPair">${numField('days', 'هشدار انقضا (روز مانده)', d.days, 1, 90)}${numField('usage', 'هشدار مصرف (درصد)', d.usage, 1, 100)}</div>
 ${tgSave()}</form>
 <div class="tgLeft"><section class="sheet tgPreview">
 ${tgHead('پیش‌نمایش تعاملی', 'smartphone', '<small>گفت‌وگوی خصوصی</small>')}
 <label class="field"><span>نمایش برای کاربر</span><select id="tgExample" aria-label="نمایش برای کاربر"><option value="@unknown" ${!u ? 'selected' : ''}>بدون حساب در سایت</option>${people.map((x) => `<option value="${esc(x.id)}" ${x === u ? 'selected' : ''}>${esc(x.fullName)} · ${x.status === 'approved' ? (tgLinked(x, d) ? 'متصل' : 'بدون اتصال') : userStatus[x.status]}</option>`).join('')}</select></label>
 <div class="tgChat" id="tgExampleChat"></div>
 <div class="pvConnected">${icon('user-round-check', 18)} ${n(linked)} اتصال آزمایشی از ${n(people.length)} حساب مشتری</div></section>
 ${tgNote('فقط اعضای تأییدشده با اتصال معتبر در گفت‌وگوی خصوصی پاسخ می‌گیرند. برای سایر افراد، حتی دستور شروع هم بی‌پاسخ می‌ماند.', 'shield-check')}
 </div></div>`;
}
const tgRows = (rows) =>
  rows.length
    ? rows
        .map(
          (r) =>
            `<div class="tgAlertRow">${icon(tgEvents[r.key][2], 17)}<div><b>${esc(r.title)}</b><small>${esc(r.desc)}</small></div></div>`,
        )
        .join('')
    : '<p>اعلانی برای نمایش وجود ندارد.</p>';
const tgChatButton = (k, l, i = '', id = '') =>
  `<button data-a="tgChatGo" data-id="${k}:${esc(id)}">${icon(i, 16)}<span>${esc(l)}</span></button>`;
function chatPanel(u, d, at, preview = false) {
  const name = 'ربات فروش فونیکس';
  const shell = (
    body,
    buttons = '',
  ) => `<div class="tgChatTop"><i class="tgChatIcon">${icon('bot', 23)}</i><div><bdi>${esc(name)}</bdi><small>شبیه‌ساز تلگرام</small></div></div>
 <div class="tgBackdrop"><div class="tgBubble"><div class="tgMessage">${body}</div></div>${buttons ? `<div class="tgKeys">${buttons}</div>` : ''}</div>`;
  if (!tgAllowed(u, d))
    return preview
      ? '<div class="silentPreview">' +
          icon('bell-off', 24) +
          '<b>بدون پاسخ</b><span>فقط در پنل مدیر دیده می‌شود. هیچ پیامی به این گفت‌وگو ارسال نمی‌شود.</span></div>'
      : '';
  const owned = tgOwned(u),
    act = owned.filter(active),
    b = tgChatButton,
    back = b('home', 'منوی اصلی', 'grid-2x2'),
    cmd = at.page;
  const list = tgAlerts(u, d, preview ? 'preview' : 'tg');
  if (cmd === 'alerts') return shell('<b>اعلان‌های قابل نمایش</b>' + tgRows(list), back);
  if (cmd === 'services')
    return shell(
      `<b>پنل‌ها و کانفیگ‌های من</b><p>${owned.length ? 'برای دیدن مصرف و اعتبار، یک سرویس را انتخاب کنید.' : 'سرویسی به این حساب اختصاص داده نشده است.'}</p>`,
      owned
        .map((s) => b('service', tgTitle(s) + ' · ' + s.id, s.kind === 'panel' ? 'server' : 'network', s.id))
        .join('') + back,
    );
  const s = owned.find((x) => x.id === at.key);
  if (cmd === 'service' && s) {
    const [type, p] = planFor(s.planId);
    const allow = d.renew && !db.settings.freeze && s.status === 'active' && type?.active && p;
    const muted = u.tg?.quiet.includes(s.id);
    return shell(
      `<b>${esc(tgTitle(s))}</b><small>${tgLabel(s) ? esc(s.name) + ' · ' : ''}${esc(s.id)} · ${kinds[s.kind]}</small>
  <div class="tgService">${row('وضعیت', tgStatus(s))}${row('اعتبار', n(dayLeft(s)) + ' روز')}${row('پایان', dayFormat(s.end))}${row('مصرف', mono(n(s.usedGb) + ' / ' + n(s.totalGb) + ' GB'))}<progress max="${s.totalGb}" value="${s.usedGb}"></progress></div>`,
      (!preview && !impersonated ? b('label', 'نام دلخواه', 'pencil', s.id) : '') +
        (allow ? b('renew', 'پیش‌نمایش تمدید', 'repeat-2', s.id) : '') +
        (!preview && !impersonated
          ? b('quiet', muted ? 'فعال‌سازی هشدار' : 'توقف هشدار این سرویس', muted ? 'bell' : 'bell-off', s.id)
          : '') +
        b('services', 'سرویس‌ها', 'server') +
        back,
    );
  }
  if (cmd === 'orders' && d.orders) {
    const orders = db.tx.filter((t) => t.uid === u.id);
    return shell(
      '<b>سفارش‌های من</b>' +
        (orders.length
          ? orders
              .map(
                (t) =>
                  `<div class="tgOrder"><b>${esc(t.m.name)}</b><small>${mono(t.id)} · ${txStatus[t.status]}</small><span>${money(t.amount)}</span></div>`,
              )
              .join('')
          : '<p>هنوز سفارشی ندارید.</p>'),
      back,
    );
  }
  if (cmd === 'plans' && d.plans && !db.settings.freeze) {
    const options = db.types.filter((x) => x.active && x.plans.length);
    return shell(
      options.length ? 'نوع سرویس را انتخاب کنید.' : 'پلنی برای فروش وجود ندارد.',
      options
        .map((x) =>
          b('offers', kinds[x.kind] + ' · ' + x.title, x.kind === 'config' ? 'network' : 'server', x.id),
        )
        .join('') + back,
    );
  }
  if (cmd === 'offers' && d.plans && !db.settings.freeze) {
    const t = db.types.find((t) => t.active && t.id === at.key);
    if (t)
      return shell(
        '<b>' + esc(t.title) + '</b><p>پلن موردنظر را انتخاب کنید.</p>',
        t.plans.map((p) => b('plan', p.name + ' · ' + n(p.days) + ' روز', 'layers', p.id)).join('') +
          b('plans', 'همه پلن‌ها', 'list') +
          back,
      );
  }
  if (
    !db.settings.freeze &&
    ((cmd === 'plan' && d.plans) || (cmd === 'renew' && s && s.status === 'active' && d.renew))
  ) {
    const [t, p] = planFor(cmd === 'renew' ? s.planId : at.key);
    if (t?.active && p)
      return shell(
        `<b>${cmd === 'renew' ? 'تمدید' : 'خرید'} ${esc(p.name)}</b>${row('مدت', n(p.days) + ' روز')}${row('حجم', n(p.totalGb) + ' گیگابایت')}<p>پرداخت خدمات دیجیتال در تلگرام با ستاره انجام می‌شود. در این پیش‌نمایش پرداخت غیرفعال است.</p>`,
        cmd === 'renew'
          ? b('service', 'جزئیات سرویس', 'server', s.id) + back
          : b('offers', 'بازگشت به پلن‌ها', 'layers', t.id) + back,
      );
  }
  return shell(
    `<b>سلام ${esc(u.fullName)}</b><p>حساب شما تأیید شده است.</p><div class="tgService">${row('کانفیگ فعال', n(act.filter((s) => s.kind === 'config').length))}${row('پنل فعال', n(act.filter((s) => s.kind === 'panel').length))}${row('نزدیک انقضا', n(act.filter((s) => dayLeft(s) <= d.days).length))}</div>${db.settings.freeze ? '<small>فروش و تمدید موقتاً بسته است.</small>' : ''}`,
    b('services', 'سرویس‌های من', 'server') +
      (d.plans && !db.settings.freeze ? b('plans', 'خرید سرویس', 'shopping-bag') : '') +
      (d.orders ? b('orders', 'سفارش‌ها', 'receipt-text') : '') +
      b('alerts', 'اعلان‌ها', 'bell'),
  );
}
function requireCustomer() {
  const u = me();
  assert(
    u && u.role === 'user' && u.status === 'approved' && !db.settings.maintenance,
    'این حساب به تلگرام دسترسی ندارد.',
  );
  return u;
}
function tgPrefSave(fn, label) {
  const u = requireCustomer();
  assert(!impersonated, 'در نمای مدیریتی، تنظیمات شخصی قابل تغییر نیست.');
  Store.mutate(label, (s) => fn(by(s.users, u.id)), false);
  Router.render();
}
function tgPersonal(current = 'site') {
  const u = requireCustomer(),
    d = tgSettings().sale,
    linked = tgLinked(u, d);
  tgUserPage = current;
  const menu = segmentButtons(
    'tgPersonal',
    [
      ['site', 'اعلان‌های سایت'],
      ['home', 'ربات تلگرام'],
      ['settings', 'تنظیمات'],
    ],
    current,
  );
  const test = impersonated;
  let body = '';
  if (current === 'site') {
    const items = tgAlerts(u, d);
    body = `<div class="tgInbox">${tgRows(items)}</div>`;
  } else if (current === 'settings' && linked) {
    body = `<form class="stack" id="tgPreferences"><div class="tgPrefs" ${test ? 'inert' : ''}>${Object.keys(
      tgEvents,
    )
      .map((k) =>
        tgSwitch(
          'pref_' + k,
          tgEvents[k][0],
          u.tg.alerts.includes(k),
          d.events.includes(k) ? tgEventLabel(k, d) : 'ارسال توسط مدیر خاموش شده است',
        ),
      )
      .join('')}</div>
  ${!test ? `<div class="actions">${submit('ذخیره انتخاب‌ها')}${btn('tgDisconnect', 'قطع اتصال', 'link', 'danger')}</div>` : ''}</form>`;
  } else if (!d.enabled)
    body = tgNote('ربات فروش فعلاً خاموش است. اعلان‌های سایت را می‌توانید ببینید.', 'bell-off');
  else if (current === 'settings' && !linked) {
    body =
      tgNote('برای انتخاب نوع هشدار ابتدا در بخش «ربات تلگرام» اتصال را تأیید کنید.') +
      btn('tgMe', 'رفتن به ربات', 'send');
  } else if (!linked) {
    body = `<div class="tgStart"><i class="pvSymbol">${icon('message-circle', 24)}</i><h3>اتصال آزمایشی به ربات فروش</h3><p>اتصال از همین حساب شروع می‌شود. تا وقتی شناسه تلگرام را در سایت تأیید نکنید، ربات حتی به دستور شروع هم پاسخی نمی‌دهد.</p>${test ? '' : btn('tgStart', 'شبیه‌سازی شروع ربات', 'send', 'primary')}</div>`;
  } else body = `<div class="tgChat" id="customerChat">${chatPanel(u, d, tgChat)}</div>`;
  show(
    'تلگرام و اعلان‌ها',
    `<div class="tgPersonal">${menu}${test ? tgNote('نمای مدیر فقط خواندنی است. برای اتصال آزمایشی با حساب مشتری وارد شوید.') : ''}${body}<small>محیط آزمایشی است. اطلاعاتی به تلگرام ارسال نمی‌شود.</small></div>`,
  );
}
Object.assign(actions, {
  tgInbox() {
    tgChat = { page: 'home', key: '' };
    tgPersonal('site');
  },
  tgMe() {
    tgChat = { page: 'home', key: '' };
    tgPersonal('home');
  },
  tgPersonal(k) {
    tgChat = { page: 'home', key: '' };
    tgPersonal(k);
  },
  tgStart() {
    const u = requireCustomer(),
      d = tgSettings().sale;
    assert(d.enabled && !impersonated && !tgLinked(u, d), 'اتصال در دسترس نیست.');
    pairTicket = { user: u.id, bot: d.bot, peer: simulatedId(u), expires: now() + 300000 };
    show(
      'تأیید اتصال آزمایشی',
      `<div class="tgGuide">${row('حساب سایت', esc(u.fullName))}${row('کاربر', mono(u.username))}${row('ربات', 'ربات فروش آزمایشی')}${row('شناسه عددی نمونه', mono(simulatedId(u)))}
  <p>فقط در صورتی تأیید کنید که شناسه بالا مربوط به شماست. این درخواست تا 5 دقیقه معتبر است و با بستن پنجره لغو می‌شود.</p></div>
  <div class="actions">${btn('tgPair', 'تأیید اتصال', 'check', 'primary', u.id)}${btn('tgMe', 'انصراف')}</div>`,
    );
  },
  tgPair(k) {
    const u = requireCustomer(),
      d = tgSettings().sale;
    assert(
      k === u.id &&
        d.enabled &&
        !tgLinked(u, d) &&
        pairTicket?.user === u.id &&
        pairTicket.bot === d.bot &&
        pairTicket.expires > now() &&
        pairTicket.peer === simulatedId(u),
      'وضعیت اتصال تغییر کرده است.',
    );
    pairTicket = null;
    tgPrefSave(
      (person) =>
        (person.tg = { userId: simulatedId(u), at: now(), bot: d.bot, alerts: [...d.events], quiet: [] }),
      'تأیید اتصال آزمایشی تلگرام',
    );
    actions.tgMe();
  },
  tgDisconnect() {
    requireCustomer();
    ask(
      'قطع اتصال تلگرام',
      'تنظیمات اتصال آزمایشی حذف شوند؟ اعلان‌های سایت باقی می‌مانند.',
      () => {
        tgPrefSave((person) => delete person.tg, 'قطع اتصال آزمایشی تلگرام');
        toast('اتصال آزمایشی قطع شد.');
      },
      'قطع اتصال',
    );
  },
  tgChatGo(key) {
    const [page, id = ''] = key.split(':'),
      preview = view === 'telegram' && isAdmin() && !impersonated;
    const u = preview ? tgPreviewUser() : requireCustomer(),
      d = preview ? tgRead($('#telegramSettings')) : tgSettings().sale;
    if (!tgAllowed(u, d)) return;
    if (page === 'label') {
      assert(!preview && d.enabled, 'از حساب مشتری وارد شوید.');
      return tgEditLabel(id, true);
    }
    if (page === 'quiet') {
      assert(!preview && u.status === 'approved' && service(id)?.uid === u.id, 'سرویس در دسترس نیست.');
      tgPrefSave((x) => {
        x.tg.quiet = x.tg.quiet.includes(id) ? x.tg.quiet.filter((k) => k !== id) : [...x.tg.quiet, id];
      }, 'تغییر هشدار سرویس ' + id);
      tgChat = { page: 'service', key: id };
      return tgPersonal('home');
    }
    tgChat = { page, key: id };
    const box = $(preview ? '#tgExampleChat' : '#customerChat');
    box.innerHTML = chatPanel(u, d, tgChat, preview);
    const msg = $('.tgMessage', box);
    if (msg) {
      msg.tabIndex = -1;
      msg.focus({ preventScroll: true });
    }
  },
});
forms.tgPreferences = (d) => {
  const u = requireCustomer();
  assert(tgLinked(u), 'حساب متصل نیست.');
  tgPrefSave(
    (x) => (x.tg.alerts = Object.keys(tgEvents).filter((k) => d['pref_' + k])),
    'ذخیره اعلان‌های تلگرام',
  );
  tgPersonal('settings');
  toast('انتخاب‌ها ذخیره شد.');
};

// A nickname belongs only to the current owner. It never replaces the plan or its invoice name.
function tgEditLabel(id, fromChat = false) {
  const u = requireCustomer(),
    s = service(id);
  assert(!impersonated && u.status === 'approved' && s?.uid === u.id, 'سرویس در دسترس نیست.');
  show(
    'نام دلخواه سرویس',
    `<form id="personalService" class="stack" data-key="${esc(s.id)}" data-source="${fromChat ? 'chat' : 'site'}">
 ${row(esc(s.name), mono(s.id))}
 ${field('nickname', 'نام دلخواه (تا 32 نویسه)', tgLabel(s), 'autocomplete="off" maxlength="32" dir="auto"', 'pencil', 'مثلاً دفتر کار')}
 ${tgNote('این نام در حساب و ربات شما نمایش داده می‌شود. برای برگشت به نام اصلی، کادر را خالی بگذارید.')}
 <div class="actions">${submit('ذخیره نام')}${btn(fromChat ? 'tgMe' : 'close', 'انصراف')}</div></form>`,
  );
  $('[name=nickname]', modal).focus();
}
actions.tgEditLabel = (id) => tgEditLabel(id);
forms.personalService = (data, f) => {
  const u = requireCustomer(),
    k = f.dataset.key,
    s = service(k),
    chat = f.dataset.source === 'chat',
    label = digits(data.nickname)
      .replace(/[\u202A-\u202E\u2066-\u2069\u200E\u200F]/g, '')
      .trim();
  assert(!impersonated && u.status === 'approved' && s?.uid === u.id, 'سرویس در دسترس نیست.');
  assert(!chat || (tgSettings().sale.enabled && tgLinked(u)), 'اتصال ربات تغییر کرده است.');
  assert(label.length <= 32, 'نام نباید بیشتر از 32 نویسه باشد.');
  Store.mutate(
    'تغییر نام شخصی سرویس ' + k,
    (d) => {
      const item = by(d.services, k);
      if (label) item.personal = { owner: u.id, label };
      else delete item.personal;
    },
    false,
  );
  Router.render();
  if (chat) {
    tgChat = { page: 'service', key: k };
    tgPersonal('home');
  }
  toast(label ? 'نام سرویس ذخیره شد.' : 'نام اصلی سرویس بازگردانی شد.');
};

