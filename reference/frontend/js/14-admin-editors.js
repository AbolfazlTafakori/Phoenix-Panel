// Resource editors and policy controls
const edit = (title, html, fn, large = false, label = 'ذخیره تغییرات') => {
  forms.editor = fn;
  show(
    title,
    `<form id="editor" class="stack">${html}<div class="actions">${submit(label)}${btn('close', 'انصراف')}</div></form>`,
    large,
  );
};
const required = (k, l, v = '', i = '') => field(k, l, v, 'required', i);
const lines = (s) =>
  s
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean);
const upsert = (a, k, item) => {
  if (k) Object.assign(by(a, k), item);
  else a.push({ id: id(), ...item });
};
function editResource(key) {
  const r = financeTab,
    x = by(db[r], key) || { active: true },
    cards = r === 'cards',
    nets = r === 'nets';
  const html = cards
    ? required('name', 'نام بانک', x.name) +
      required('owner', 'نام صاحب حساب', x.owner) +
      field('number', 'شماره کارت 16 رقمی', x.number, 'required inputmode="numeric" dir="ltr"')
    : nets
      ? required('name', 'نام ارز و شبکه', x.name) +
        select(
          'chain',
          'شبکه بررسی تراکنش',
          [
            ['tron', 'TRON • Tronscan'],
            ['bsc', 'BSC • BscScan'],
            ['ton', 'TON • Tonviewer'],
          ],
          x.chain,
        ) +
        field('address', 'آدرس کیف پول', x.address, 'required dir="ltr"') +
        numField('rate', 'نرخ هر واحد به تومان', x.rate || 1, 1)
      : field('code', 'کد تخفیف', x.code, 'required dir="ltr"') +
        numField('percent', 'درصد تخفیف', x.percent || 10, 1, 100) +
        numField('max', 'سقف استفاده', x.max || 100, Math.max(1, x.used || 0));
  edit((key ? 'ویرایش ' : 'افزودن ') + resources[r], html + check('active', 'فعال باشد', x.active), (d) => {
    let obj = { active: !!d.active };
    if (cards) {
      const number = digits(d.number).replace(/[\s-]/g, '');
      assert(/^\d{16}$/.test(number), 'شماره کارت باید 16 رقم باشد.');
      assert(!db.cards.some((c) => c.id !== key && c.number === number), 'این کارت قبلاً اضافه شده است.');
      Object.assign(obj, { name: d.name, owner: d.owner, number });
    } else if (nets) Object.assign(obj, { name: d.name, address: d.address, chain: d.chain, rate: +d.rate });
    else {
      const code = d.code.toUpperCase();
      assert(!db.coupons.some((c) => c.id !== key && c.code === code), 'این کد قبلاً اضافه شده است.');
      Object.assign(obj, { code, percent: +d.percent, max: +d.max, used: x.used || 0 });
    }
    adminChange('ذخیره ' + resources[r], (s) => upsert(s[r], key, obj));
  });
}
function editUser(k) {
  const u = account(k);
  edit(
    'ویرایش حساب · ' + u.username,
    `<div class="two">${required('fullName', 'نام و نام خانوادگی', u.fullName)}${row('نام کاربری', mono(u.username))}</div>${contactFields(u)}
 ${row('تاریخ عضویت', esc(u.createdAt))}${row('موجودی فعلی', money(u.wallet))}
 <div class="two">${select('mode', 'عملیات کیف پول', [
   ['add', 'افزایش موجودی'],
   ['sub', 'کاهش موجودی'],
 ])}${numField('value', 'مبلغ (تومان)', 0)}</div>
 ${field('password', 'رمز جدید (اختیاری)', '', 'type="password" minlength="6" autocomplete="new-password"', 'key-round')}${area('note', 'یادداشت محرمانه مدیر', u.note)}`,
    async (d) => {
      const wallet = u.wallet + (d.mode === 'add' ? 1 : -1) * Number(d.value);
      assert(Number.isSafeInteger(wallet), 'مبلغ واردشده بزرگ‌تر از حد مجاز است.');
      assert(wallet >= 0, 'کاهش بیش از موجودی امکان‌پذیر نیست.');
      const props = { wallet, fullName: d.fullName, ...contactValues(d), note: d.note };
      if (d.password) {
        props.salt = id();
        props.hash = await hashPassword(d.password, props.salt);
      }
      adminChange('ویرایش حساب ' + u.username, (s) => Object.assign(by(s.users, k), props));
    },
    true,
  );
}
function editService(k) {
  const x = service(k),
    options = db.types
      .filter((t) => t.active)
      .flatMap((t) => t.plans.map((p) => [p.id, kinds[t.kind] + ' • ' + t.title + ' / ' + p.name]));
  const people = db.users
    .filter((u) => u.role === 'user' && u.status === 'approved')
    .map((u) => [u.id, u.fullName + ' • ' + u.username]);
  if (!x) assert(people.length && options.length, 'ابتدا یک کاربر تأییدشده و یک پلن فعال ایجاد کنید.');
  const p = planFor(options[0]?.[0])[1];
  const html =
    (x
      ? required('name', 'نام سرویس', x.name)
      : select('uid', 'مالک سرویس', people) + select('pid', 'نوع و پلن', options)) +
    `<div class="two">${required('location', 'نود یا لوکیشن', x?.location || 'فرانکفورت • DE-01')}${numField('days', 'روز باقی‌مانده', x ? dayLeft(x) : p?.days, 0, 36500)}${numField('total', 'حجم کل (گیگابایت)', x?.totalGb ?? p.totalGb, 1)}${numField('used', 'حجم مصرفی (گیگابایت)', x?.usedGb || 0)}</div>
 ${field('link', 'لینک اتصال یا پنل' + (x ? '' : ' (اختیاری)'), x?.link, (x ? 'required ' : '') + 'dir="ltr"')}
 <div id="panelLogin" class="two">${field('login', 'نام کاربری پنل', x?.login, 'dir="ltr"')}${field('secret', 'رمز پنل', x?.secret, 'dir="ltr"')}</div>`;
  edit(
    x ? 'مشخصات ' + x.id : 'صدور دستی سرویس',
    html,
    (d) => {
      assert(+d.used <= +d.total, 'حجم مصرفی نمی‌تواند بیشتر از حجم کل باشد.');
      const item = x ? { ...x } : makeService(d.uid, order(...planFor(d.pid)));
      Object.assign(item, {
        location: d.location,
        name: d.name || item.name,
        usedGb: +d.used,
        totalGb: +d.total,
        link: d.link || item.link,
        end: x && +d.days === dayLeft(x) ? x.end : now() + Number(d.days) * DAY,
      });
      if (item.kind === 'panel') {
        item.login = d.login || item.login;
        item.secret = d.secret || item.secret;
      }
      adminChange((x ? 'ویرایش ' : 'صدور ') + item.id, (s) => {
        if (x) Object.assign(by(s.services, k), item);
        else s.services.unshift(item);
      });
    },
    true,
    x ? 'ذخیره تغییرات' : 'صدور سرویس',
  );
  const sync = () => {
    const [type, p] = planFor($('#editor [name=pid]')?.value);
    if (p) {
      $('[name=total]', modal).value = p.totalGb;
      $('[name=days]', modal).value = p.days;
    }
    $('#panelLogin').style.display = (x?.kind || type?.kind) === 'panel' ? 'grid' : 'none';
  };
  if (!x) $('#editor [name=pid]').onchange = sync;
  sync();
}
function faqFields(q = '', a = '') {
  return `<div class="qa stack"><div class="row"><strong>پرسش و پاسخ</strong>${mini('removeFAQ', 'حذف پرسش', 'trash-2', '', 'danger')}</div>${required('q', 'پرسش', q)}${area('a', 'پاسخ', a, 2, 'required')}</div>`;
}
function editType(k) {
  const t = by(db.types, k) || {
    kind: catalogTab,
    color: 'crimson',
    features: [],
    rules: [],
    techNotes: [],
    faqs: [],
    plans: [],
    active: true,
  };
  edit(
    (k ? 'ویرایش ' : 'افزودن نوع ') + kinds[t.kind],
    `<div class="two">${required('title', 'عنوان نوع', t.title)}${field('badge', 'برچسب', t.badge)}${select('color', 'رنگ تأکیدی', Object.entries(colors), t.color)}${check('active', 'نمایش در فروشگاه', t.active)}</div>
 ${area('description', 'توضیحات', t.description, 3, 'required')}${area('features', 'ویژگی‌ها • هر مورد در یک سطر', t.features.join('\n'))}${area('rules', 'قوانین • هر مورد در یک سطر', t.rules.join('\n'), 5)}${area('techNotes', 'توضیحات فنی • هر مورد در یک سطر', t.techNotes.join('\n'), 4)}${area('importantNotice', 'هشدار مهم', t.importantNotice, 2)}
 <div class="stack" id="faqs">${t.faqs.map((x) => faqFields(x.q, x.a)).join('')}</div>${btn('addFAQ', 'افزودن پرسش', 'plus', 'accent')}`,
    (d) => {
      const faqs = $$('.qa', modal).map((el) => ({
        q: $('[name=q]', el).value.trim(),
        a: $('[name=a]', el).value.trim(),
      }));
      const obj = {
        kind: t.kind,
        title: d.title,
        badge: d.badge,
        color: d.color,
        active: !!d.active,
        description: d.description,
        features: lines(d.features),
        rules: lines(d.rules),
        techNotes: lines(d.techNotes),
        importantNotice: d.importantNotice,
        faqs,
        plans: t.plans,
      };
      adminChange('ذخیره نوع ' + d.title, (s) => upsert(s.types, k, obj));
    },
    true,
  );
}
function editPlan(k, typeId) {
  const [t, p] = k ? planFor(k) : [by(db.types, typeId), {}];
  edit(
    'پلن • ' + t.title,
    `<div class="two">${required('name', 'نام پلن', p.name)}${field('tag', 'برچسب ویژه (اختیاری)', p.tag)}${numField('days', 'مدت اعتبار (روز)', p.days || 30, 1, 36500)}${numField('totalGb', 'حجم (گیگابایت)', p.totalGb || 50, 1)}${numField('price', 'قیمت (تومان)', p.price || 100000, 1)}${numField('oldPrice', 'قیمت خط‌خورده (صفر برای حذف)', p.oldPrice || 0)}</div>${required('capacity', 'متن ظرفیت', p.capacity)}`,
    (d) => {
      assert(
        !Number(d.oldPrice) || +d.oldPrice > +d.price,
        'قیمت قبلی را بیشتر از قیمت فعلی یا صفر وارد کنید.',
      );
      const obj = {
        name: d.name,
        tag: d.tag,
        days: +d.days,
        totalGb: +d.totalGb,
        price: +d.price,
        oldPrice: +d.oldPrice,
        capacity: d.capacity,
      };
      adminChange('ذخیره پلن ' + obj.name, (s) => upsert(by(s.types, t.id).plans, k, obj));
    },
    true,
  );
}
Object.assign(actions, {
  editResource,
  editUser,
  editService,
  editType,
  editPlan,
  addPlan: (k) => editPlan('', k),
  addFAQ() {
    $('#faqs').insertAdjacentHTML('beforeend', faqFields());
    $('.qa:last-child input', modal).focus();
  },
  removeFAQ: (_, el) => el.closest('.qa').remove(),
  toggleRes: (k) =>
    adminChange('تغییر وضعیت ' + resources[financeTab], (s) => {
      const x = by(s[financeTab], k);
      x.active = !x.active;
    }),
  primaryCard: (k) =>
    adminChange('تغییر کارت اصلی', (s) => {
      s.cards.unshift(
        s.cards.splice(
          s.cards.findIndex((x) => x.id === k),
          1,
        )[0],
      );
    }),
  deleteRes: (k) =>
    ask(
      'حذف ' + resources[financeTab],
      'این مورد از فهرست حذف شود؟',
      () =>
        adminChange(
          'حذف ' + resources[financeTab],
          (s) => (s[financeTab] = s[financeTab].filter((x) => x.id !== k)),
        ),
      'حذف',
    ),
});
