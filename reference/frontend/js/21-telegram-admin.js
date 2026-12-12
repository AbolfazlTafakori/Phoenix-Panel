// Telegram settings are local drafts. No bot keys or outbound requests in this app.
const tgEvents = {
  member: ['عضویت', 'تأیید عضویت پس از اتصال حساب', 'user-round-check'],
  payment: ['سفارش و پرداخت', 'وضعیت بررسی و نتیجه پرداخت', 'receipt-text'],
  ready: ['تحویل و تمدید', 'آماده شدن پنل یا کانفیگ', 'package-check'],
  expire: ['نزدیک انقضا', 'یادآوری پیش از پایان اعتبار', 'calendar-clock'],
  volume: ['مصرف ترافیک', 'رسیدن به آستانه مصرف', 'gauge'],
  service: ['وضعیت سرویس', 'انقضا، اتمام حجم یا تعلیق', 'server'],
  system: ['اطلاعیه سراسری', 'پیام‌های منتشرشده در سایت', 'megaphone'],
};
const tgDefaults = () => ({
  owner: '',
  archive: {
    enabled: false,
    bot: '',
    group: '',
    topic: '',
    freq: 'day',
    time: '02:00',
    zone: 'Asia/Tehran',
    weekday: '6',
  },
  sale: {
    enabled: true,
    bot: '',
    events: Object.keys(tgEvents),
    usage: 80,
    days: 5,
    plans: true,
    renew: true,
    orders: true,
  },
});
const tgSettings = () => db.settings.telegram || tgDefaults();
const tgSwitch = (key, title, on, info = '', i = '') =>
  `<label class="tgSwitch">${i ? `<span class="icFrame">${icon(i, 18)}</span>` : ''}<span><b>${key === 'enabled' ? (on ? 'روشن' : 'خاموش') : esc(title)}</b>${info ? `<small>${esc(info)}</small>` : ''}</span><input type="checkbox" class="tgToggle" role="switch" name="${esc(key)}" ${on ? 'checked' : ''}></label>`;
const tgHead = (title, i, side = '') =>
  `<div class="tgHead"><h2>${icon(i, 20)}${esc(title)}</h2>${side}</div>`;
const tgNote = (s, i = 'info') => `<div class="tgNote">${icon(i, 17)}<span>${esc(s)}</span></div>`;
const tgSave = () =>
  `<div class="tgSave">${submit('ذخیره تنظیمات', 'check')}${btn('tgRevert', 'بازنشانی فرم', 'rotate-ccw', 'sm')}<small id="dirtyLabel" role="status"></small></div>`;
let pairTicket = null;
let tgPane = 'archive',
  tgDraft = {},
  tgExample = '',
  tgChat = { page: 'home', key: '' },
  tgUserPage = 'home';
function resetTgUI() {
  pairTicket = null;
  tgDraft = {};
  tgDraftOwner = null;
  tgPane = 'archive';
  tgExample = '';
  tgChat = { page: 'home', key: '' };
  tgUserPage = 'home';
}
function requireTgAdmin() {
  assert(isAdmin() && !impersonated, 'این بخش فقط برای مدیر در دسترس است.');
}
let tgDraftOwner = null;
const validOwner = (v) => typeof v === 'string' && /^[1-9]\d{0,15}$/.test(v) && Number(v) <= 2 ** 52 - 1;
const validGroup = (v) => typeof v === 'string' && v.startsWith('-') && validOwner(v.slice(1));
const ownerValue = (f) => digits(f.elements.owner.value).trim();
const sampleKey = (k) =>
  k === 'archive'
    ? '999000101:EXAMPLE_BACKUP_NOT_A_REAL_TOKEN_12345'
    : '999000102:EXAMPLE_SALES_NOT_A_REAL_TOKEN_123456';
const tokenValue = (f) => $('input[data-token]', f).value.trim();
const plausibleToken = (value) => /^[1-9]\d{0,15}:[A-Za-z0-9_-]{20,128}$/.test(value);
async function botReference(v) {
  assert(plausibleToken(v), 'قالب توکن درست نیست. از دکمه «داده نمونه» استفاده کنید.');
  const digest = await crypto.subtle.digest(
    'SHA-256',
    new TextEncoder().encode('preview:' + v.split(':')[0]),
  );
  return 'ref-' + Array.from(new Uint8Array(digest, 0, 16), (x) => x.toString(16).padStart(2, '0')).join('');
}
function canManageBot(update, owner) {
  const cb = update?.callback_query;
  const sender = cb?.from || update?.message?.from;
  const chat = cb?.message?.chat || update?.message?.chat;
  return (
    validOwner(owner) &&
    chat?.type === 'private' &&
    sender?.is_bot === false &&
    String(sender.id) === owner &&
    String(chat.id) === owner
  );
}
function tgRead(f) {
  const d = trimForm(f),
    bot = tgSettings()[tgPane].bot;
  if (tgPane === 'archive')
    return {
      enabled: !!d.enabled,
      bot,
      group: digits(d.group).replace(/^−/, '-'),
      topic: digits(d.topic),
      freq: d.freq,
      time: digits(d.time),
      zone: d.zone,
      weekday: d.weekday,
    };
  return {
    enabled: !!d.enabled,
    bot,
    events: Object.keys(tgEvents).filter((k) => d['ev_' + k]),
    usage: +d.usage,
    days: +d.days,
    plans: !!d.plans,
    renew: !!d.renew,
    orders: !!d.orders,
  };
}
function connectionFields(d, archive) {
  const saved = d.bot.startsWith('ref-');
  return `${tgHead(archive ? 'اتصال ربات بکاپ' : 'اتصال ربات فروش', 'key-round', btn('sampleBot', 'داده نمونه', 'sparkles', 'sm'))}
 <label class="field"><span>توکن ربات ${archive ? 'بکاپ' : 'فروش'}</span><span class="input withIcon">${icon('key-round', 18)}<input data-token type="password" dir="ltr" spellcheck="false" autocomplete="off" autocapitalize="off" placeholder="${saved ? 'توکن جدید (اختیاری)' : '123456789:AA…'}" aria-describedby="tokenHelp" maxlength="160">${mini('eye', 'نمایش توکن', 'eye', '', 'bare')}</span></label>
 <small id="tokenHelp">${saved ? 'پیکربندی آزمایشی ثبت شده است. ' : ''}توکن واقعی وارد نکنید. این نسخه فقط قالب توکن را بررسی می‌کند و آن را ذخیره نمی‌کند.</small>
 <div class="tgPair pvIdentity">${field('owner', 'شناسه عددی مدیر', tgDraftOwner ?? tgSettings().owner ?? '', 'dir="ltr" autocomplete="off" inputmode="numeric"', 'shield-user', '123456789')}
 ${archive ? field('group', 'شناسه عددی گروه', d.group, 'dir="ltr" autocomplete="off"', 'users-round', '-1001234567890') : `<div class="pvEnable">${tgSwitch('enabled', 'فعال', d.enabled, 'دسترسی مشتریان به ربات')}</div>`}</div>
 <div class="pvOwner"><small>یک مدیر مشترک برای هر دو ربات</small>${btn('tryOwner', 'آزمون دسترسی', 'shield-check', 'bare sm')}</div>
 ${archive ? `<details class="pvExtra" ${d.topic ? 'open' : ''}><summary>موضوع گروه (اختیاری)</summary>${field('topic', 'شناسه عددی موضوع', d.topic, 'dir="ltr" inputmode="numeric"', '', 'برای گروه‌های موضوع‌دار')}</details>` : ''}`;
}
Object.assign(actions, {
  sampleBot() {
    requireTgAdmin();
    const f = $('#telegramSettings');
    if (!tokenValue(f)) $('input[data-token]', f).value = sampleKey(tgPane);
    if (!f.elements.owner.value) f.elements.owner.value = '710009999';
    if (tgPane === 'archive' && !f.elements.group.value) f.elements.group.value = '-1000000000101';
    f.elements.enabled.checked = true;
    f.dispatchEvent(new Event('input', { bubbles: true }));
    toast('فیلدهای خالی با داده نمونه پر شدند.');
  },
  tryOwner() {
    requireTgAdmin();
    const f = $('#telegramSettings'),
      owner = ownerValue(f);
    assert(validOwner(owner), 'ابتدا یک شناسه عددی مثبت برای مدیر وارد کنید.');
    show(
      'آزمون دسترسی مدیریت',
      `<form class="stack" id="checkOwner">${row('مدیر تعیین‌شده', mono(owner))}
  ${field('sender', 'شناسه عددی فرستنده', owner, 'dir="ltr" inputmode="numeric" required autocomplete="off"', 'user-round')}
  ${select(
    'scope',
    'محل دریافت دستور',
    [
      ['private', 'گفت‌وگوی خصوصی'],
      ['group', 'گروه'],
    ],
    'private',
  )}
  ${submit('بررسی دسترسی', 'shield-check')}<div id="ownerResult" role="status"></div>
  ${tgNote('این آزمون با مقادیر فرم اجرا می‌شود و به کسی دسترسی نمی‌دهد. سرور باید شناسه فرستنده را مستقیماً از تلگرام بگیرد.')}</form>`,
    );
  },
});
forms.checkOwner = (d) => {
  requireTgAdmin();
  const a = digits(d.sender),
    owner = ownerValue($('#telegramSettings'));
  const ok = canManageBot(
    { message: { chat: { type: d.scope, id: a }, from: { id: a, is_bot: false } } },
    owner,
  );
  $('#ownerResult').innerHTML = ok
    ? msg('مجاز در شبیه‌سازی · شناسه مدیر مطابقت دارد.', 'emerald', 'shield-check')
    : msg('دسترسی رد شد. فقط مدیر تعیین‌شده در گفت‌وگوی خصوصی مجاز است.', 'crimson', 'shield-x');
};
const tgTabs = () =>
  `<div class="tgTabs">${[
    ['archive', 'بکاپ گروه', 'database-backup'],
    ['sale', 'فروش و خدمات', 'bot-message-square'],
  ]
    .map(
      ([k, t, i]) =>
        `<button data-a="tgPane" data-id="${k}" aria-pressed="${tgPane === k}">${icon(i, 19)}${t}${tgDraft[k] ? '<i title="تغییر ذخیره‌نشده"></i>' : ''}</button>`,
    )
    .join('')}<span class="tgMode">${icon('shield-check', 17)} فقط یک مدیر</span></div>`;
adminViews.telegram = () => {
  const local = tgDraft[tgPane] || tgSettings()[tgPane];
  return `<div class="tgRoot">${tgTabs()}${tgPane === 'archive' ? archivePanel(local) : salesPanel(local)}</div>`;
};
forms.telegramSettings = async (_, f) => {
  requireTgAdmin();
  const k = tgPane,
    d = tgRead(f),
    prev = tgSettings(),
    other = k === 'archive' ? prev.sale : prev.archive,
    owner = ownerValue(f),
    rev = state.rev;
  assert(!members().some((m) => m.tg?.userId === owner), 'این شناسه به یک مشتری متصل است.');
  assert(validOwner(owner), 'فقط یک شناسه عددی مثبت برای مدیر مجاز است.');
  if (tokenValue(f)) d.bot = await botReference(tokenValue(f));
  if (!f.isConnected || tgPane !== k) return;
  assert(!d.enabled || d.bot.startsWith('ref-'), 'برای راه‌اندازی آزمایشی از «داده نمونه» استفاده کنید.');
  assert(!d.bot || other.bot !== d.bot, 'برای بکاپ و فروش دو ربات متفاوت لازم است.');
  if (k === 'archive') {
    assert((!d.group && !d.enabled) || validGroup(d.group), 'شناسه گروه باید یک عدد منفی با علامت - باشد.');
    assert(
      !d.topic || (d.group && /^[1-9]\d{0,9}$/.test(d.topic) && Number(d.topic) <= 2147483647),
      'شناسه موضوع باید عدد مثبت و همراه شناسه گروه باشد.',
    );
    assert(/^([01]\d|2[0-3]):[0-5]\d$/.test(d.time), 'زمان را به شکل 02:00 وارد کنید.');
  } else {
    assert(
      Number.isInteger(d.usage) &&
        d.usage >= 1 &&
        d.usage <= 100 &&
        Number.isInteger(d.days) &&
        d.days >= 1 &&
        d.days <= 90,
      'آستانه‌های هشدار را اصلاح کنید.',
    );
  }
  const changed = k === 'sale' && prev.sale.bot !== d.bot;
  const commit = () => {
    requireTgAdmin();
    assert(state.rev === rev && tgPane === k, 'اطلاعات تغییر کرده است. دوباره بررسی کنید.');
    Store.mutate(k === 'archive' ? 'تنظیم بکاپ تلگرام' : 'تنظیم ربات فروش', (s) => {
      s.settings.telegram = { ...prev, owner, [k]: d };
      if (changed) for (const u of s.users) delete u.tg;
    });
    $('input[data-token]', f).value = '';
    delete tgDraft[k];
    tgDraftOwner = null;
    tgChat = { page: 'home', key: '' };
    Router.render();
    toast('تنظیمات آزمایشی ذخیره شد. توکن نگهداری نشد.');
  };
  const notices = [];
  if (prev.owner && prev.owner !== owner)
    notices.push(
      'مدیر هر دو ربات از ' + prev.owner + ' به ' + owner + ' تغییر می‌کند و مدیر قبلی دسترسی نخواهد داشت.',
    );
  if (changed && members().some((u) => u.tg))
    notices.push('اتصال‌های آزمایشی قبلی حذف می‌شوند و کاربران باید ربات جدید را دوباره تأیید کنند.');
  if (notices.length) ask('تأیید تغییر دسترسی', notices.join(' '), commit, 'تأیید تغییر');
  else commit();
};
function bindTelegram() {
  const f = $('#telegramSettings');
  if (!f) return;
  const sync = () => {
    const d = tgRead(f),
      saved = tgSettings()[tgPane];
    const owner = ownerValue(f);
    tgDraftOwner = owner === (tgSettings().owner || '') ? null : owner;
    $('input[data-token]', f).setCustomValidity('');
    if (JSON.stringify({ ...saved, ...d }) === JSON.stringify(saved)) delete tgDraft[tgPane];
    else tgDraft[tgPane] = d;
    $('input[name=enabled]', f).closest('label').querySelector('b').textContent = d.enabled
      ? 'روشن'
      : 'خاموش';
    $('#dirtyLabel').textContent =
      tgDraft[tgPane] || tgDraftOwner !== null || tokenValue(f) ? 'ذخیره نشده' : '';
    $('.tgTabs').outerHTML = tgTabs();
    if (tgPane === 'archive') {
      $('#weekRow').hidden = d.freq !== 'week';
      $('#timeLabel').textContent = ['week', 'day'].includes(d.freq) ? 'ساعت اجرا' : 'ساعت مبنا';
      $('#nextRuns').innerHTML = archiveTimes(d);
      $('#groupPreview').innerHTML = archiveChat(d);
    } else {
      $('#tgExampleChat').innerHTML = chatPanel(tgPreviewUser(), d, tgChat, true);
      const nums = $$('.tgEventList input:checked', f).length;
      $('#evCount').textContent = n(nums) + ' از 7';
    }
  };
  f.addEventListener('input', (e) => {
    if (['group', 'topic', 'time', 'owner'].includes(e.target.name))
      e.target.value = digits(e.target.value).replace(/^−/, '-');
    sync();
  });
  sync();
  if ($('#tgExample'))
    $('#tgExample').onchange = (e) => {
      tgExample = e.target.value;
      tgChat = { page: 'home', key: '' };
      sync();
    };
}
Object.assign(actions, {
  tgPane(k) {
    if (k === tgPane) return;
    tgPane = k;
    tgChat = { page: 'home', key: '' };
    Router.render();
    $('.tgTabs [aria-pressed=true]').focus({ preventScroll: true });
  },
  tgRevert() {
    tgDraftOwner = null;
    delete tgDraft[tgPane];
    tgChat = { page: 'home', key: '' };
    Router.render();
  },
  tgGuide() {
    show(
      'راه‌اندازی ربات‌های تلگرام',
      `<div class="tgGuide">
  ${tgHead('بکاپ گروه', 'database-backup')}<ol><li>در BotFather یک ربات اختصاصی بسازید. توکن را تنها در پنل متصل به سرور وارد کنید. در پیش‌نمایش از «داده نمونه» استفاده کنید.</li><li>ربات را به گروه خصوصی بکاپ اضافه کنید و اجازه ارسال فایل بدهید. شناسه گروه و در صورت نیاز شناسه موضوع را ثبت کنید.</li><li>پس از اتصال سرور، مقصد باید تأیید شود. تنها فایل رمزدار به همان مقصد می‌رود. کلید بازیابی را جدا نگه دارید.</li></ol>
  ${tgHead('فروش و خدمات', 'bot-message-square')}<ol><li>یک ربات مستقل برای مشتریان بسازید. شناسه عددی مدیر را یک بار ثبت کنید. فقط فرستنده‌ای با همین شناسه در گفت‌وگوی خصوصی مجاز به مدیریت است. کاربر از حساب سایت وارد گفت‌وگوی خصوصی می‌شود و شروع را می‌زند.</li><li>اتصال به تأیید صاحب حساب نیاز دارد. نام کاربری تلگرام به‌تنهایی معتبر نیست.</li><li>اعلان‌های سایت مستقل‌اند. فقط هشدارهای مجاز برای کاربر متصل در تلگرام نمایش داده می‌شوند.</li><li>برای خرید خدمات دیجیتال داخل تلگرام، قیمت و پرداخت با ستاره تلگرام تعیین می‌شود.</li></ol></div>${tgNote('در این فایل، اتصال و پیام‌ها شبیه‌سازی می‌شوند. زمان‌بندی دائمی و ارسال به اجرای سرور نیاز دارند.')}`,
      true,
    );
  },
});

