// All schedule previews use wall-clock time in the selected zone, independent of the browser's locale.
const archiveDays = [
  ['6', 'شنبه'],
  ['0', 'یکشنبه'],
  ['1', 'دوشنبه'],
  ['2', 'سه‌شنبه'],
  ['3', 'چهارشنبه'],
  ['4', 'پنجشنبه'],
  ['5', 'جمعه'],
];
const archiveFreq = [
  ['1', 'هر ساعت'],
  ['3', 'هر 3 ساعت'],
  ['6', 'هر 6 ساعت'],
  ['12', 'هر 12 ساعت'],
  ['day', 'روزانه'],
  ['week', 'هفتگی'],
];
function nextSchedule(d, from = Date.now(), count = 3) {
  if (
    !/^([01]\d|2[0-3]):[0-5]\d$/.test(d.time) ||
    !archiveFreq.some((x) => x[0] === d.freq) ||
    !['Asia/Tehran', 'UTC'].includes(d.zone)
  )
    return [];
  const clock = new Intl.DateTimeFormat('en-CA-u-ca-gregory-nu-latn', {
    timeZone: d.zone,
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: 'numeric',
    hourCycle: 'h23',
    minute: 'numeric',
    second: 'numeric',
  });
  const wall = (ms) => {
    const p = Object.fromEntries(clock.formatToParts(ms).map((c) => [c.type, Number(c.value)]));
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
  };
  const localNow = wall(from),
    date = new Date(localNow),
    [h, m] = d.time.split(':').map(Number);
  date.setUTCHours(h, m, 0, 0);
  const weekly = d.freq === 'week';
  if (weekly) date.setUTCDate(date.getUTCDate() + ((Number(d.weekday) + 7 - date.getUTCDay()) % 7));
  const step = weekly ? 7 * DAY : d.freq === 'day' ? DAY : Number(d.freq) * 3600000;
  let tick = +date + (Math.floor((localNow - +date) / step) + 1) * step;
  const runs = [];
  for (let i = 0; i < count + 4 && runs.length < count; i++, tick += step) {
    let at = tick;
    for (let pass = 0; pass < 3; pass++) at += tick - wall(at);
    if (wall(at) === tick && at > from) runs.push(at);
  }
  return runs;
}
const archiveClock = (at, zone) =>
  new Intl.DateTimeFormat('en-GB', {
    timeZone: zone,
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).format(at);
function archiveTimes(d) {
  const slots = nextSchedule(d);
  const fmt = new Intl.DateTimeFormat(locale, {
    timeZone: d.zone,
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  });
  return (
    `<div class="nextTitle"><b>3 نوبت بعدی</b><small>${d.enabled ? 'برنامه پیشنهادی' : 'پیش‌نمایش با زمان‌بندی خاموش'}</small></div>` +
    (slots.length
      ? `<div class="slots">${slots.map((at) => `<div><span>${fmt.format(at)}</span><bdi dir="ltr">${archiveClock(at, d.zone)}</bdi></div>`).join('')}</div>`
      : tgNote('زمان را به شکل 02:00 وارد کنید.'))
  );
}
function archiveChat(d) {
  const next = nextSchedule(d)[0],
    name = 'ربات بکاپ فونیکس';
  return `<div class="tgChatTop"><i class="tgChatIcon">${icon('database-backup', 22)}</i><div><b>گروه خصوصی بکاپ</b><small>${validGroup(d.group) ? mono(d.group) : 'شناسه گروه وارد نشده'}${d.topic ? ' · موضوع ' + esc(d.topic) : ''}</small></div></div>
 <div class="tgBackdrop"><div class="tgBubble"><bdi class="tgSender">${esc(name)}</bdi><div class="tgFile"><i>${icon('file-lock', 24)}</i><div><bdi dir="ltr">Phoenix-Verify.pvbak</bdi><small>پشتیبان کامل پنل · رمزگذاری‌شده</small></div></div><div class="tgStamp">نمونه فایل گروه <time dir="ltr">${next ? archiveClock(next, d.zone) : '--:--'}</time></div></div></div>`;
}
function archivePanel(d) {
  return `<div class="tgGrid">
 <form id="telegramSettings" class="sheet tgSettings" novalidate>
 ${connectionFields(d, true)}
 <hr>${tgHead('زمان‌بندی', 'calendar-clock', tgSwitch('enabled', 'فعال', d.enabled))}
 <div class="tgPair">${select('freq', 'تکرار', archiveFreq, d.freq)}${select(
   'zone',
   'منطقه زمانی',
   [
     ['Asia/Tehran', 'تهران'],
     ['UTC', 'زمان جهانی (UTC)'],
   ],
   d.zone,
 )}
 <label class="field"><span id="timeLabel">ساعت اجرا</span><span class="input">${icon('clock-3', 18)}<input name="time" type="text" autocomplete="off" dir="ltr" value="${esc(d.time)}" placeholder="02:00" maxlength="5"></span></label>
 <div id="weekRow" ${d.freq === 'week' ? '' : 'hidden'}>${select('weekday', 'روز هفته', archiveDays, d.weekday)}</div></div>
 <div id="nextRuns" aria-live="polite"></div>
 ${tgSave()}</form>
 <div class="tgLeft">
 <section class="sheet tgPreview">${tgHead('پیش‌نمایش گروه', 'send', '<small>بدون ارسال</small>')}<div class="tgChat" id="groupPreview"></div></section>
 <section class="sheet tgLocal">${tgHead('نسخه رمزدار محلی', 'file-lock')}<div class="tgMetric"><div><small>حجم داده فعلی</small><bdi dir="ltr">${n(Math.ceil(loadSize() / 1024))} KB</bdi></div><div><small>رمزگذاری فایل</small><bdi dir="ltr">AES-256-GCM</bdi></div></div>
 <p>شامل حساب‌ها، سرویس‌ها، پرداخت‌ها، تصاویر و تاریخچه همین مرورگر است. رمز بازیابی را جدا از فایل نگه دارید.</p>
 <div class="actions">${btn('tgExport', 'دریافت بکاپ رمزدار', 'download', 'sm')}${btn('go', 'بازیابی فایل', 'archive-restore', 'sm', 'backup')}</div>
 </section></div></div>`;
}
Object.assign(actions, {
  tgExport() {
    requireTgAdmin();
    assert(crypto.subtle, 'رمزگذاری در این مرورگر در دسترس نیست.');
    show(
      'دریافت بکاپ رمزدار',
      `<form class="stack" id="encryptPanel">${tgNote('یک عبارت عبور اختصاصی بسازید. این رمز ذخیره نمی‌شود و بدون آن بازیابی ممکن نیست.', 'lock-keyhole')}
  ${secretField('phrase', 'عبارت عبور (حداقل 12 نویسه)')}${secretField('repeatPhrase', 'تکرار عبارت عبور')}${submit('رمزگذاری و دانلود', 'file-lock')}</form>`,
    );
  },
});
const secretField = (key, l) =>
  field(
    key,
    l,
    '',
    'type="password" dir="auto" required autocomplete="new-password" minlength="12"',
    'lock-keyhole',
  );
const pvUtf8 = new TextEncoder(),
  pvMagic = pvUtf8.encode('PVBAK001');
async function archiveKey(phrase, salt) {
  const base = await crypto.subtle.importKey('raw', pvUtf8.encode(phrase), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', hash: 'SHA-256', salt, iterations: 600000 },
    base,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt'],
  );
}
async function sealArchive(data, phrase) {
  const salt = crypto.getRandomValues(new Uint8Array(16)),
    iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await archiveKey(phrase, salt);
  const encrypted = await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv, additionalData: pvMagic },
    key,
    pvUtf8.encode(JSON.stringify(data)),
  );
  return new Blob([pvMagic, salt, iv, encrypted], { type: 'application/octet-stream' });
}
async function readArchive(bytes, phrase) {
  assert(
    bytes.length > 52 && pvMagic.every((v, i) => bytes[i] === v),
    'این فایل پشتیبان رمزدار فونیکس نیست.',
  );
  try {
    const key = await archiveKey(phrase, bytes.slice(8, 24));
    const raw = await crypto.subtle.decrypt(
      { name: 'AES-GCM', iv: bytes.slice(24, 36), additionalData: pvMagic },
      key,
      bytes.slice(36),
    );
    return JSON.parse(new TextDecoder().decode(raw));
  } catch {
    throw Error('رمز نادرست است یا فایل تغییر کرده است.');
  }
}
async function whileProcessing(form, fn) {
  const b = $('button[type=submit]', form);
  b.disabled = true;
  b.textContent = 'در حال پردازش…';
  try {
    await fn();
  } finally {
    if (b.isConnected) {
      b.disabled = false;
      b.textContent = form.id === 'encryptPanel' ? 'رمزگذاری و دانلود' : 'بررسی فایل';
    }
  }
}
forms.encryptPanel = async (d, f) => {
  requireTgAdmin();
  assert(d.phrase.trim().length >= 12, 'عبارت عبور باید حداقل 12 نویسه باشد.');
  assert(d.phrase === d.repeatPhrase, 'تکرار عبارت عبور مطابقت ندارد.');
  const pass = f.elements.phrase.value,
    source = state;
  await whileProcessing(f, async () => {
    validate(source);
    const file = await sealArchive(source, pass);
    if (!f.isConnected || !modal.open || source !== state) return;
    requireTgAdmin();
    download(
      'Phoenix-Verify-' + new Date().toISOString().slice(0, 10) + '.pvbak',
      file,
      'application/octet-stream',
    );
    closeDlg();
    toast('فایل رمزدار آماده شد.');
  });
};
let tgPendingFile = null;
function openArchive(file) {
  requireTgAdmin();
  assert(crypto.subtle, 'مرورگر از رمزگشایی پشتیبانی نمی‌کند.');
  tgPendingFile = file;
  show(
    'بررسی فایل رمزدار',
    `<form class="stack" id="unlockPanel">${tgNote(file.name, 'file-lock')}${secretField('phrase', 'عبارت عبور بکاپ')}${submit('بررسی فایل', 'lock-keyhole')}</form>`,
  );
}
forms.unlockPanel = async (_, f) => {
  requireTgAdmin();
  const file = tgPendingFile,
    rev = state.rev;
  await whileProcessing(f, async () => {
    const obj = validate(
      await readArchive(new Uint8Array(await file.arrayBuffer()), f.elements.phrase.value),
    );
    if (!f.isConnected || !modal.open || state.rev !== rev) return;
    requireTgAdmin();
    tgPendingFile = null;
    askRestore(obj);
  });
};
function askRestore(obj) {
  requireTgAdmin();
  const current = state.rev;
  ask(
    'بازیابی بکاپ کامل',
    'تمام داده‌ها، تاریخچه و تصاویر فعلی جایگزین می‌شوند. فایل شامل ' +
      n(obj.data.users.filter((u) => u.role === 'user').length) +
      ' کاربر و ' +
      n(obj.data.tx.length) +
      ' تراکنش است. ادامه می‌دهید؟',
    () => {
      requireTgAdmin();
      assert(state.rev === current, 'داده‌ها تغییر کرده‌اند. فایل را دوباره بررسی کنید.');
      Store.save(obj);
      resetTgUI();
      setUID(db.users.find((u) => u.role === 'admin').id);
      Router.go('backup');
      toast('نسخه پشتیبان بازیابی شد.');
    },
    'بازیابی کامل',
  );
}

