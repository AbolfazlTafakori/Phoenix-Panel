const pvLessons = [
  [
    'شروع کار',
    'عضویت و تأیید حساب',
    'user-round-check',
    [
      'در صفحه ورود، «ثبت‌نام» را انتخاب کنید. نام و حداقل یک راه تماس را بنویسید.',
      'نام کاربری سایت را جدا از نام کاربری تلگرام انتخاب کنید. از رمز اختصاصی استفاده کنید.',
      'اگر ثبت‌نام نیاز به تأیید دارد، وضعیت درخواست را در همان صفحه پیگیری کنید. پس از تأیید، صفحه اصلی خدمات باز می‌شود.',
    ],
  ],
  [
    'خرید',
    'انتخاب پلن و ثبت سفارش',
    'shopping-bag',
    [
      'در صفحه اصلی، «خرید کانفیگ» یا «خرید پنل» را انتخاب کنید.',
      'مدت، حجم و محدودیت هر پلن را بررسی کنید. برای سرویس فعلی از گزینه تمدید استفاده کنید.',
      'در خلاصه سفارش، مبلغ و کد تخفیف را بررسی کنید. وضعیت سفارش در «سفارش‌های من» نمایش داده می‌شود.',
    ],
    'config',
    'مشاهده پلن‌ها',
  ],
  [
    'خرید',
    'پرداخت، رسید و پیگیری',
    'receipt-text',
    [
      'مبلغ نهایی و روش پرداخت را در سفارش بررسی کنید. در نسخه آزمایشی پول واقعی واریز نکنید.',
      'اگر روش کارت‌به‌کارت را انتخاب کرده‌اید، مشخصات پرداخت و تصویر رسید را در همان سفارش ثبت کنید.',
      'در «سفارش‌های من» فاکتور را باز کنید. تا پایان بررسی، دوباره پرداخت نکنید.',
    ],
    'orders',
    'سفارش‌های من',
  ],
  [
    'سرویس‌ها',
    'دریافت کانفیگ و کد QR',
    'qr-code',
    [
      'بعد از تحویل، سرویس را در «سرویس‌های من» انتخاب کنید.',
      'از «اطلاعات و QR» برای نمایش لینک یا کد استفاده کنید. در برنامه سازگار گزینه افزودن از لینک یا اسکن را انتخاب کنید.',
      'لینک و تصویر QR خصوصی هستند. از ارسال آن‌ها در گروه یا برای افراد دیگر خودداری کنید.',
    ],
    'renew-config',
    'کانفیگ‌های من',
  ],
  [
    'سرویس‌ها',
    'دریافت اطلاعات پنل',
    'server',
    [
      'در میز کار، پنل را از فهرست سرویس‌ها انتخاب کنید.',
      'با انتخاب «اطلاعات و QR» نشانی، نام کاربری و رمز پنل در دسترس است.',
      'اگر پنل تحویل نشده است، وضعیت پرداخت و تحویل را در فاکتور همان سفارش بررسی کنید.',
    ],
    'renew-panel',
    'پنل‌های من',
  ],
  [
    'سرویس‌ها',
    'بررسی مصرف و تمدید',
    'calendar-clock',
    [
      'در «سرویس‌های من» حجم مصرف‌شده، سقف ترافیک و روزهای باقی‌مانده را ببینید.',
      'سرویس را با شناسه آن مطابقت دهید و «تمدید سرویس» را بزنید.',
      'پیش از تأیید، نام پلن و مبلغ را دوباره بررسی کنید. سفارش تمدید در فاکتورهای شما ثبت می‌شود.',
    ],
    'hub',
    'میز کار',
  ],
  [
    'اعلان‌ها',
    'اتصال تلگرام و کنترل هشدارها',
    'bell',
    [
      'زنگ بالای صفحه را بزنید و به بخش «ربات تلگرام» بروید.',
      'در این نسخه «شبیه‌سازی شروع ربات» را انتخاب و حساب را بررسی کنید. سپس اتصال را تأیید کنید.',
      'از «تنظیمات» نوع اعلان‌ها را انتخاب کنید. برای توقف هشدار یک سرویس از «سرویس‌های من» در ربات استفاده کنید. اعلان‌های داخل سایت همچنان باقی می‌مانند.',
    ],
    'tgMe',
    'تنظیمات تلگرام',
  ],
];
const lessonDest = [
  ['', 'بدون دکمه'],
  ['hub', 'میز کار'],
  ['config', 'خرید کانفیگ'],
  ['panel', 'خرید پنل'],
  ['renew-config', 'کانفیگ‌های من'],
  ['renew-panel', 'پنل‌های من'],
  ['orders', 'سفارش‌های من'],
  ['tgMe', 'تنظیمات تلگرام'],
];
const guides = () =>
  db.settings.lessons ??
  pvLessons.map(([category, name, iconName, steps, dest], i) => ({
    id: 'guide-' + i,
    category,
    name,
    steps,
    dest: dest || '',
    visible: true,
  }));
const lessonSymbol = (x) => pvLessons.find((item, i) => x.id === 'guide-' + i)?.[2] || 'book-open';
const findGuide = (id) => by(guides(), id);
const lessonContent = (x, admin = false) => {
  const { category, name, steps, dest } = x,
    label = lessonDest.find(([k]) => k === dest)?.[1];
  const allow =
    !admin && !!dest && me()?.status === 'approved' && me()?.role === 'user' && !db.settings.maintenance;
  return `<div class="pvLesson"><div>${pvPict(lessonSymbol(x))} ${esc(category)}</div><ol>${steps.map((s, i) => `<li><b>${i + 1}</b><p>${esc(s)}</p></li>`).join('')}</ol><div class="actions">${allow ? btn(dest === 'tgMe' ? 'tgMe' : 'go', label, 'arrow-left', 'primary', dest) : ''}${admin ? btn('lessonEdit', 'ویرایش آموزش', 'pencil', 'primary', x.id) : btn('lessons', 'همه آموزش‌ها', 'book-open', 'sm')}</div></div>`;
};
function lessonList(filter = '') {
  const ids = guides().filter(
    (x) => x.visible && normalized([x.name, x.category, ...x.steps].join(' ')).includes(normalized(filter)),
  );
  return (
    ids
      .map(
        (x, k) =>
          `<button data-a="lesson" data-id="${esc(x.id)}">${pvPict(lessonSymbol(x), k % 2 ? 'sky' : 'ruby')}<span><b>${esc(x.name)}</b><small>${esc(x.category)} · ${n(x.steps.length)} مرحله</small></span>${icon('chevron-left', 18)}</button>`,
      )
      .join('') ||
    `<p class="pvCaption">${filter ? 'آموزشی با این عبارت پیدا نشد.' : 'هنوز آموزشی منتشر نشده است.'}</p>`
  );
}
const requireLessonAdmin = () =>
  assert(isAdmin() && !impersonated, 'فقط مدیر می‌تواند در آموزش‌ها تغییر ایجاد کند.');
function mutateGuides(title, apply) {
  requireLessonAdmin();
  const source = clone(guides());
  apply(source);
  adminChange(title, (s) => (s.settings.lessons = source));
}
adminViews.lessons = () => {
  const items = guides();
  return `<section class="sheet pvManager"><div class="pvBoxHead"><h2>راهنماهای سایت</h2><small>${n(items.filter((x) => x.visible).length)} منتشرشده از ${n(items.length)} آموزش</small></div>
 ${
   items
     .map(
       (
         x,
         i,
       ) => `<div class="pvGuideRow">${pvPict(lessonSymbol(x), i % 2 ? 'sky' : 'ruby')}<div><b>${esc(x.name)}</b><small>${esc(x.category)} · ${n(x.steps.length)} مرحله</small></div>
 <button class="guideStatus ${x.visible ? 'on' : ''}" data-a="lessonToggle" data-id="${x.id}" title="${x.visible ? 'توقف نمایش' : 'انتشار در سایت'}">${icon(x.visible ? 'eye' : 'eye-off', 17)}${x.visible ? 'منتشرشده' : 'پیش‌نویس'}</button>
 <div class="actions">${btn('lessonView', 'مشاهده', 'book-open', 'sm', x.id)}${mini('lessonEdit', 'ویرایش آموزش', 'pencil', x.id)}${mini('lessonShift', 'جابه‌جایی به بالا', 'arrow-up', x.id, '', i === 0 ? 'disabled' : '')}${mini('lessonShift', 'جابه‌جایی به پایین', 'arrow-down', 'down:' + x.id, '', i === items.length - 1 ? 'disabled' : '')}${mini('lessonDelete', 'حذف آموزش', 'trash-2', x.id, 'danger')}</div></div>`,
     )
     .join('') || empty('هنوز آموزشی وجود ندارد.')
 }
 </section>`;
};
Object.assign(actions, {
  lessons() {
    requireCustomer();
    show(
      'آموزش‌ها',
      `<div class="pvLessons">${field('findLesson', 'جستجو در آموزش‌ها', '', 'autocomplete="off" type="search"', 'search', 'خرید، تمدید، تلگرام…')}<div id="pvLessonsList">${lessonList()}</div></div>`,
      true,
    );
    $('[name=findLesson]', modal).oninput = (e) =>
      ($('#pvLessonsList').innerHTML = lessonList(e.target.value));
  },
  lesson(k) {
    requireCustomer();
    const x = findGuide(k);
    assert(x?.visible, 'آموزش در دسترس نیست.');
    show(x.name, lessonContent(x));
  },
  lessonView(k) {
    requireLessonAdmin();
    const x = findGuide(k);
    show(x.name, lessonContent(x, true));
  },
  lessonEdit(k) {
    requireLessonAdmin();
    const x = findGuide(k);
    edit(
      x ? 'ویرایش آموزش' : 'آموزش جدید',
      `<div class="pvFields">${field('name', 'عنوان', x?.name, 'required maxlength="85"')}${field('category', 'دسته‌بندی', x?.category, 'required maxlength="32"')}</div>
  ${area('steps', 'مراحل آموزش (هر مرحله در یک خط)', x?.steps.join('\n'), 7)}
  ${select('dest', 'دکمه پایان آموزش برای مشتری', lessonDest, x?.dest || '')}${check('visible', 'نمایش در سایت', x?.visible || false)}`,
      (d) => {
        const steps = lines(d.steps);
        assert(
          steps.length && steps.length <= 24 && steps.every((t) => t.length <= 1400),
          'بین 1 تا 24 مرحله وارد کنید. هر مرحله تا 1,400 نویسه می‌پذیرد.',
        );
        assert(
          d.name.length <= 85 && d.category.length <= 32 && lessonDest.some(([v]) => v === d.dest),
          'اطلاعات را بررسی کنید.',
        );
        const item = {
          id: x?.id || id('guide'),
          category: d.category,
          name: d.name,
          steps,
          dest: d.dest,
          visible: !!d.visible,
        };
        mutateGuides('ذخیره آموزش', (a) => upsert(a, x?.id, item));
      },
      true,
    );
  },
  lessonToggle(k) {
    const x = findGuide(k);
    mutateGuides(
      x.visible ? 'انتقال آموزش به پیش‌نویس' : 'انتشار آموزش در نسخه محلی',
      (a) => (by(a, k).visible = !x.visible),
    );
  },
  lessonShift(key) {
    const down = key.startsWith('down:'),
      k = down ? key.slice(5) : key;
    mutateGuides('تغییر ترتیب آموزش‌ها', (a) => {
      const i = a.findIndex((x) => x.id === k),
        to = i + (down ? 1 : -1);
      assert(a[i] && a[to], 'جابه‌جایی ممکن نیست.');
      [a[to], a[i]] = [a[i], a[to]];
    });
  },
  lessonDelete(k) {
    requireLessonAdmin();
    const x = findGuide(k);
    ask(
      'حذف آموزش',
      'آموزش «' + x.name + '» حذف شود؟',
      () =>
        mutateGuides('حذف آموزش', (a) => {
          const index = a.findIndex((x) => x.id === k);
          assert(index >= 0, 'آموزش پیدا نشد.');
          a.splice(index, 1);
        }),
      'حذف',
    );
  },
});

