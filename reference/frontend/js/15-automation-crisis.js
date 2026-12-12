function toggle(key, l, sub) {
  return `<label class="switchRow"><div><strong>${l}</strong><p>${sub}</p></div><input name="${key}" type="checkbox" role="switch" ${db.settings[key] ? 'checked' : ''}></label>`;
}
adminViews.automation = () => {
  const a = db.settings;
  return `<form id="automation" class="stack">${widget(
    'پرداخت و تحویل',
    toggle('auto', 'تحویل خودکار', 'با خاموش شدن، مدیر سرویس را از بخش مالی تحویل می‌دهد.') +
      toggle('unique', 'مبلغ یکتای واریز', 'افزودن 1 تا 999 تومان به مبلغ کارت‌به‌کارت.') +
      toggle('crypto', 'تأیید خودکار رمزارز', 'فقط شبیه‌سازی محلی است. تراکنش واقعی بلاک‌چین بررسی نمی‌شود.'),
  )}
 ${widget(
   'عضویت و اتصال',
   `${msg('هر عضویت جدید نیاز به تأیید مدیر دارد. پیش از تأیید، فقط وضعیت درخواست قابل مشاهده است.', 'cyan', 'lock-keyhole')}<div class="two">${numField('warn', 'آستانه هشدار انقضا (روز)', a.warn, 0, 365)}${field('webhook', 'نشانی وب‌هوک (اختیاری)', a.webhook, 'type="url" dir="ltr"', '', 'https://…')}</div>
 ${msg('وب‌هوک در این نسخه غیرفعال است. گزارش نودها از داده‌های همین مرورگر محاسبه می‌شود.', 'cyan')}<div class="actions">${submit('ذخیره تنظیمات')}</div>`,
 )}
 </form>`;
};
adminViews.crisis = () => {
  const a = db.settings;
  return `<form class="stack" id="crisis">${widget('کنترل اضطراری', toggle('maintenance', 'تعمیرات سامانه', 'دسترسی همه کاربران به‌جز مدیر بسته می‌شود.') + area('notice', 'پیام صفحه تعمیرات', a.notice, 2, 'required') + toggle('freeze', 'توقف فروش و تمدید', 'دسترسی به سرویس‌های قبلی باز می‌ماند.') + toggle('lock', 'توقف ثبت‌نام', 'ثبت درخواست عضویت جدید متوقف می‌شود.'))}
 ${widget(
   'اطلاعیه سراسری',
   toggle('broadcast', 'نمایش اطلاعیه', 'این پیام فقط به اعضای تأییدشده نمایش داده می‌شود.') +
     select(
       'level',
       'سطح پیام',
       [
         ['cyan', 'اطلاع‌رسانی'],
         ['amber', 'هشدار'],
         ['crimson', 'بحران فوری'],
       ],
       a.level,
     ) +
     area('message', 'متن اطلاعیه', a.message, 2) +
     '<div id="broadcastPreview" hidden></div>' +
     submit('اعمال تنظیمات بحران', 'shield-alert'),
 )}</form>
 ${widget('جبران خسارت همگانی', `<form id="compensate" class="stack"><div class="two">${numField('days', 'روز اضافه', 1, 0, 3650)}${numField('gb', 'حجم اضافه (گیگابایت)', 0)}</div>${submit('جبران برای ' + n(db.services.filter(active).length) + ' سرویس فعال', 'gift', 'accent')}</form>`)}`;
};
forms.automation = (d) => {
  assert(!d.webhook || /^https?:\/\//i.test(d.webhook), 'آدرس HTTP یا HTTPS وارد کنید.');
  adminChange('ذخیره تنظیمات اتوماسیون', (s) =>
    Object.assign(s.settings, {
      auto: !!d.auto,
      crypto: !!d.crypto,
      unique: !!d.unique,
      policy: 'manual',
      invite: '',
      warn: +d.warn,
      webhook: d.webhook,
    }),
  );
};
actions.testSync = async () => {
  const nodes = await ApiAdapter.sync();
  show(
    'گزارش همگام‌سازی محلی',
    msg(
      'اطلاعات نودها از سرویس‌های ثبت‌شده در این مرورگر محاسبه شد. اتصال زنده به سرور در این نسخه انجام نمی‌شود.',
      'cyan',
    ) +
      table(
        ['نود', 'سرویس فعال', 'کل سرویس‌ها', 'مصرف / ظرفیت'],
        nodes.map((x) => [esc(x.location), n(x.active), n(x.count), mono(x.used + ' / ' + x.total + ' GB')]),
      ),
    true,
  );
};
forms.crisis = (d) => {
  assert(!d.broadcast || d.message, 'متن اطلاعیه را وارد کنید.');
  adminChange('اعمال تنظیمات بحران', (s) =>
    Object.assign(s.settings, {
      maintenance: !!d.maintenance,
      freeze: !!d.freeze,
      lock: !!d.lock,
      notice: d.notice,
      broadcast: !!d.broadcast,
      message: d.message,
      level: d.level,
    }),
  );
};
forms.compensate = (d) => {
  assert(+d.days || +d.gb, 'مقدار جبران را مشخص کنید.');
  assert(db.services.some(active), 'سرویس فعالی وجود ندارد.');
  ask(
    'تأیید جبران خسارت',
    'به هر سرویس فعال ' + n(d.days) + ' روز و ' + n(d.gb) + ' گیگابایت اضافه شود؟',
    () =>
      adminChange('جبران خسارت همگانی', (s) =>
        s.services.filter(active).forEach((x) => {
          x.end += d.days * DAY;
          x.totalGb += +d.gb;
        }),
      ),
    'اعمال برای همه',
    false,
  );
};

