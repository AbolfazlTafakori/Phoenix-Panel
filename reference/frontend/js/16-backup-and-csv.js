// Exports, snapshots and point-in-time recovery.
const eligible = (t) => t.receipt && t.status === 'approved' && t.paidAt < now() - 30 * DAY;
function download(file, str, type) {
  const link = document.createElement('a');
  link.download = file;
  link.href = URL.createObjectURL(new Blob([str], { type }));
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 3000);
}
function csv(k) {
  const users = k === 'users';
  const rows = users
    ? [
        [
          'شناسه',
          'نام',
          'نام کاربری',
          'شماره تماس',
          'نام کاربری تلگرام',
          'شناسه عددی تلگرام (آزمایشی)',
          'وضعیت',
          'موجودی (تومان)',
          'عضویت',
        ],
        ...(view === 'users' ? listItems('users') : members()).map((u) => [
          u.id,
          u.fullName,
          u.username,
          mobileOf(u),
          tgHandleOf(u),
          tgNumberOf(u),
          userStatus[u.status],
          u.wallet,
          u.createdAt,
        ]),
      ]
    : [
        [
          'شناسه',
          'تاریخ',
          'نام',
          'شرح',
          'مبلغ (تومان)',
          'تخفیف',
          'مبلغ یکتا',
          'روش',
          'مرجع',
          'آخر کارت',
          'وضعیت',
          'سرویس',
          'بازگشت به کیف پول',
        ],
        ...(view === 'finance' && financeTab === 'tx' ? listItems('finance') : db.tx).map((t) => [
          t.id,
          date(t.at),
          t.customer,
          titleOf(t.m),
          t.amount,
          t.discount,
          t.extra,
          methods[t.method],
          t.ref,
          t.last,
          txStatus[t.status],
          t.sid,
          t.refunded ? 'بله' : 'خیر',
        ]),
      ];
  const quote = (v) => '"' + (/^\s*[+=@-]/.test(String(v)) ? "'" : '') + digits(v).replace(/"/g, '""') + '"';
  download(
    'Phoenix-' + k + '.csv',
    '\uFEFF' + rows.map((r) => r.map(quote).join(',')).join('\r\n'),
    'text/csv;charset=utf-8',
  );
}
function pointTable(snap) {
  const arr = snap ? state.snapshots : state.history;
  return table(
    [snap ? 'نام نقطه' : 'عملیات', 'زمان ثبت', 'بازیابی'],
    arr.map((x) => [
      esc(x.label),
      date(x.at),
      tools(
        btn(snap ? 'restore' : 'rollback', snap ? 'بازیابی' : 'قبل از عملیات', 'archive-restore', 'sm', x.id),
        snap ? mini('delSnap', 'حذف', 'trash-2', x.id, 'danger') : '',
      ),
    ]),
    'هنوز موردی ثبت نشده است.',
  );
}
adminViews.backup = () => {
  const used = loadSize(),
    snaps = new Blob([JSON.stringify(state.snapshots)]).size;
  return `<div class="two">${widget('سلامت حافظه مرورگر', row('حجم داده‌ها', sizeStr(used)) + row('نقاط ذخیره (تقریبی)', sizeStr(snaps)) + `<progress value="${used}" max="5242880"></progress><small>برآورد نسبت به 5 مگابایت. ظرفیت به مرورگر وابسته است. هنگام کمبود فضا، قدیمی‌ترین عملیات از تاریخچه حذف می‌شود.</small>`)}
 ${widget('انتقال داده‌ها', `<div class="actions">${btn('tgExport', 'بکاپ رمزدار', 'file-lock', 'primary')}${btn('import', 'بازیابی فایل', 'file-up')}${btn('export', 'JSON بدون رمز', 'file-down', 'sm')}</div><input hidden type="file" id="jsonFile" accept=".json,.pvbak,application/json,application/octet-stream"><div class="actions">${csvBtn('users', 'کاربران CSV')}${csvBtn('tx', 'تراکنش‌ها CSV')}</div><small>نسخه پشتیبان حاوی اطلاعات حساب، تصاویر و تاریخچه است. آن را خصوصی نگه دارید.</small>`)}</div>
 ${widget('نقاط بازیابی', pointTable(true), btn('snapshot', 'ساخت نقطه بازیابی', 'plus', 'sm accent'))}
 ${widget('تاریخچه بازگردانی', msg('بازگردانی، کل اطلاعات را به قبل از عملیات انتخابی برمی‌گرداند. حداکثر 35 عملیات اخیر نگهداری می‌شود.', 'cyan') + pointTable(false))}
 ${widget('نگهداری و پاک‌سازی', `<div class="actions">${btn('clean', 'پاک‌سازی رسیدهای قدیمی (' + n(db.tx.filter(eligible).length) + ')', 'trash-2', 'accent', '', db.tx.some(eligible) ? '' : 'disabled')}${btn('reset', 'بازنشانی کارخانه', 'rotate-ccw', 'danger')}</div>`)}`;
};
function snapshot(label) {
  const next = {
    ...state,
    snapshots: [{ id: id(), label, at: now(), data: db }, ...state.snapshots],
    images: { ...state.images },
    history: [...state.history],
  };
  Store.save(next);
  Router.render();
  toast('نقطه بازیابی ذخیره شد.');
}
function restorePoint(k, snap) {
  const h = by(snap ? state.snapshots : state.history, k);
  ask(
    'بازیابی اطلاعات',
    'وضعیت کل سامانه ' + (snap ? 'از نقطه بازیابی «' : 'به قبل از «') + h.label + '» بازگردد؟',
    () => {
      const next = {
        ...state,
        data: clone(h.data),
        history: [{ id: id(), at: now(), label: 'بازیابی ' + h.label, data: db }, ...state.history].slice(
          0,
          35,
        ),
        images: { ...state.images },
      };
      log(next.data, 'بازیابی ' + h.label);
      Store.save(next);
      Router.render();
      toast('وضعیت بازیابی شد.');
    },
    'بازیابی',
  );
}
Object.assign(actions, {
  export: () =>
    download(
      'Phoenix-Verify-' + new Date().toISOString().slice(0, 10) + '.json',
      JSON.stringify(state),
      'application/json',
    ),
  import() {
    const f = $('#jsonFile');
    f.value = '';
    f.onchange = async () => {
      try {
        const file = f.files[0];
        if (!file) return;
        assert(file.size <= 20 * 1024 * 1024, 'حجم بکاپ بیش از حد است.');
        if (/\.pvbak$/i.test(file.name)) return openArchive(file);
        const obj = validate(JSON.parse(await file.text()));
        return askRestore(obj);
      } catch (e) {
        fail(e instanceof SyntaxError ? Error('فایل JSON خوانا نیست.') : e);
      }
    };
    f.click();
  },
  undo() {
    const [h, ...history] = state.history;
    if (!h) return;
    Store.save({ ...state, data: h.data, history, images: { ...state.images } });
    Router.render();
    toast('عملیات لغو شد.');
  },
  quick: () => snapshot('ذخیره سریع • ' + date(now())),
  snapshot: () =>
    edit(
      'ساخت نقطه بازیابی',
      required('label', 'نام نقطه بازیابی'),
      (d) => snapshot(d.label),
      false,
      'ذخیره',
    ),
  restore: (k) => restorePoint(k, true),
  rollback: (k) => restorePoint(k, false),
  delSnap: (k) =>
    ask(
      'حذف نقطه بازیابی',
      'این نقطه بازیابی حذف شود؟',
      () => {
        Store.save({
          ...state,
          snapshots: state.snapshots.filter((h) => h.id !== k),
          history: [...state.history],
          images: { ...state.images },
        });
        Router.render();
        toast('نقطه بازیابی حذف شد.');
      },
      'حذف',
    ),
  clean() {
    assert(db.tx.some(eligible), 'رسید تأییدشده با عمر بیش از 30 روز پیدا نشد.');
    ask(
      'حذف تصاویر قدیمی',
      'تصاویر رسیدهای تأییدشده قدیمی‌تر از 30 روز از داده‌ها و نقاط بازگشت پاک می‌شوند. این عملیات برگشت‌پذیر نیست. ابتدا بکاپ بگیرید.',
      () => {
        const next = clone(state);
        const keys = new Set(db.tx.filter(eligible).map((t) => t.receipt));
        for (const d of [next.data, ...next.history.map((h) => h.data), ...next.snapshots.map((h) => h.data)])
          for (const t of d.tx) if (keys.has(t.receipt)) t.receipt = '';
        log(next.data, 'پاک‌سازی رسیدهای قدیمی');
        Store.save(next);
        Router.render();
        toast('تصاویر پاک شدند.');
      },
      'پاک‌سازی',
    );
  },
  reset: () =>
    edit(
      'بازنشانی کارخانه',
      msg(
        'تمام داده‌های این نسخه، رسیدها، تاریخچه و نقاط بازیابی حذف می‌شوند. این عملیات قابل لغو نیست.',
        'crimson',
      ) + field('word', 'برای تأیید، عبارت RESET را بنویسید.', '', 'required dir="ltr" autocomplete="off"'),
      (d) => {
        assert(d.word === 'RESET', 'عبارت تأیید صحیح نیست.');
        Store.save(seed());
        setUID('');
        isReg = false;
        Router.go('auth');
        toast('داده‌های اولیه بازگردانی شدند.');
      },
      false,
      'پاک‌کردن و بازنشانی',
    ),
});

