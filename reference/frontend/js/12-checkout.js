let cart;
function begin(pid, sid = '') {
  const [t, p] = planFor(pid);
  assert(!db.settings.freeze && t?.active && me().status === 'approved', 'ثبت سفارش موقتاً بسته است.');
  cart = {
    m: order(t, p, sid),
    uid: me().id,
    method: 'card',
    card: db.cards.find((x) => x.active)?.id,
    net: db.nets.find((x) => x.active)?.id,
    code: '',
    img: '',
    extra: 0,
  };
  show(
    sid ? 'تمدید سرویس' : 'تکمیل سفارش',
    `<form id="checkout" class="stack">
 <div class="row"><h3>${esc(titleOf(cart.m))}</h3>${pill(n(p.days) + ' روز · ' + n(p.totalGb) + ' گیگ', 'cyan')}</div>
 ${row('قیمت پلن', money(p.price))}
 <div class="actions coupon">${field('coupon', 'کد تخفیف', '', 'dir="ltr"', 'ticket-percent', 'PHOENIX20')}${btn('coupon', 'اعمال کد', 'check')}</div>
 <div class="types payTabs">${Object.entries(methods)
   .map(([v, l], i) => btn('method', l, ['credit-card', 'bitcoin', 'wallet'][i], '', v))
   .join('')}</div>
 <div class="bill stack"></div><div class="method stack"></div>
 <details><summary>قوانین این سرویس ${icon('chevron-down')}</summary>${t.rules.map((r) => '<p>' + esc(r) + '</p>').join('')}</details>
 ${check('terms', 'قوانین و شرایط استفاده را مطالعه کرده و می‌پذیرم.', false, 'required')}
 ${submit('ثبت سفارش آزمایشی', 'check-check')}</form>`,
    true,
  );
  updateMethod();
}
function bill() {
  const q = PaymentAdapter.quote(cart);
  cart.extra = q.extra;
  $('.bill').innerHTML =
    `${q.discount ? row('تخفیف کسرشده', money(q.discount)) : ''}${q.extra ? row('شناسه یکتای واریز', '+ ' + money(q.extra)) : ''}${row('مبلغ نهایی', money(q.amount))}`;
  if ($('#coinAmount')) $('#coinAmount').innerHTML = copyBox(q.qty);
  const b = $('#checkout button[type=submit]');
  b.textContent = cart.method === 'wallet' ? 'پرداخت از اعتبار آزمایشی' : 'ثبت سفارش آزمایشی';
  b.disabled =
    cart.method === 'card' ? !cart.card : cart.method === 'crypto' ? !cart.net : me().wallet < q.amount;
  if ($('#funds'))
    $('#funds').innerHTML =
      me().wallet < q.amount
        ? msg('موجودی کافی نیست. روش دیگری را انتخاب کنید.', 'crimson')
        : msg('مبلغ از موجودی آزمایشی کم می‌شود.', 'emerald');
}
function updateMethod() {
  $$('.payTabs button').forEach((el) => el.classList.toggle('selected', el.dataset.id === cart.method));
  const c = cart,
    card = by(db.cards, c.card),
    net = by(db.nets, c.net),
    isCard = c.method === 'card',
    wallet = c.method === 'wallet';
  const holder = $('.method');
  if (wallet) holder.innerHTML = row('موجودی کیف پول', money(me().wallet)) + '<div id="funds"></div>';
  else if (!(isCard ? card : net)) holder.innerHTML = msg('این روش در حال حاضر در دسترس نیست.');
  else {
    holder.innerHTML =
      msg('فقط برای تست • پول واقعی واریز نکنید و تصویر آزمایشی انتخاب کنید.', 'amber', 'triangle-alert') +
      (isCard
        ? select(
            'card',
            'کارت مقصد',
            db.cards
              .filter((x) => x.active)
              .map((x) => [x.id, x.name + ' • ' + x.owner + ' • ' + x.number.slice(-4)]),
            c.card,
          ) +
          `<div class="paymentBox">${row('بانک ' + card.name, esc(card.owner))}${copyBox(card.number, card.number.replace(/(.{4})(?!$)/g, '$1 '))}</div>
   <div class="two">${field('ref', 'شماره پیگیری واریز', '', 'required dir="ltr" inputmode="numeric" minlength="4"', '', 'مثلاً 12345678')}${field('last', '4 رقم آخر کارت مبدأ', '', 'required dir="ltr" inputmode="numeric" pattern="[0-9\u06F0-\u06F9\u0660-\u0669]{4}"', '', '1234')}</div>`
        : select(
            'net',
            'شبکه و ارز',
            db.nets.filter((x) => x.active).map((x) => [x.id, x.name + ' • ' + money(x.rate)]),
            c.net,
          ) +
          `<div class="paymentBox stack">${qr(net.address)}<small>آدرس دریافت · ${esc(net.name)}</small>${copyBox(net.address)}<small>مقدار قابل پرداخت · ${esc(net.name)}</small><div id="coinAmount"></div></div>${field('ref', 'شناسه تراکنش (TXID)', '', 'required dir="ltr" minlength="6"', '', 'TXID / Hash')}`) +
      `<div><h4>${isCard ? 'تصویر رسید واریز (الزامی)' : 'اسکرین‌شات پرداخت (اختیاری)'}</h4>
   <input type="file" id="fileReceipt" accept="image/*" hidden><div id="uploadArea"></div></div>`;
    $('select', holder).onchange = (e) => {
      c[e.target.name] = e.target.value;
      c.img = '';
      c.ticket = id();
      c.reading = false;
      updateMethod();
    };
    $('#fileReceipt').onchange = (e) => compress(e.target.files[0]);
    preview();
  }
  bill();
}
async function compress(file) {
  if (!file) return;
  const c = cart,
    token = (c.ticket = id());
  c.reading = true;
  c.img = '';
  preview();
  try {
    assert(
      file.type.startsWith('image/') && file.size <= 20 * 1024 * 1024,
      'تصویر معتبر تا 20 مگابایت انتخاب کنید.',
    );
    const pic = await createImageBitmap(file).catch(() => {
      throw Error('تصویر خوانده نشد. یک فایل PNG یا JPEG انتخاب کنید.');
    });
    if (c.ticket !== token) {
      pic.close();
      return;
    }
    const canvas = document.createElement('canvas'),
      scale = Math.min(1, 1440 / Math.max(pic.width, pic.height));
    canvas.width = Math.max(1, Math.round(pic.width * scale));
    canvas.height = Math.max(1, Math.round(pic.height * scale));
    const g = canvas.getContext('2d');
    g.fillStyle = 'white';
    g.fillRect(0, 0, canvas.width, canvas.height);
    g.drawImage(pic, 0, 0, canvas.width, canvas.height);
    pic.close();
    for (let quality of [0.84, 0.73, 0.6, 0.46, 0.32]) {
      c.img = canvas.toDataURL('image/jpeg', quality);
      if (c.img.length < 440000) break;
    }
  } catch (e) {
    fail(e);
  } finally {
    if (c === cart && c.ticket === token) {
      c.reading = false;
      preview();
    }
  }
}
function preview() {
  const box = $('#uploadArea');
  if (!box) return;
  box.innerHTML = cart.reading
    ? msg('در حال فشرده‌سازی تصویر…', 'cyan')
    : cart.img
      ? `<div class="preview"><img alt="پیش‌نمایش رسید" src="${cart.img}"><div class="actions">${btn('upload', 'تغییر تصویر', 'image-up', 'sm')}${btn('removeImage', 'حذف', 'trash-2', 'sm danger')}</div></div>`
      : btn('upload', 'تصویر را انتخاب کنید یا اینجا رها کنید', 'cloud-upload', 'drop');
  box.ondragover = (e) => {
    e.preventDefault();
    box.classList.add('over');
  };
  box.ondragleave = () => box.classList.remove('over');
  box.ondrop = (e) => {
    e.preventDefault();
    box.classList.remove('over');
    compress(e.dataTransfer.files[0]);
  };
}
Object.assign(actions, {
  buy: (k) => begin(k),
  renew(k) {
    const s = service(k);
    assert(s && s.uid === me().id && s.status === 'active', 'دسترسی ندارید.');
    begin(s.planId, k);
  },
  method(k) {
    if (k === cart.method) return;
    Object.assign(cart, { method: k, ticket: id(), reading: false, img: '', extra: 0 });
    updateMethod();
  },
  upload() {
    const f = $('#fileReceipt');
    f.value = '';
    f.click();
  },
  removeImage() {
    cart.img = '';
    $('#fileReceipt').value = '';
    preview();
  },
  coupon(_, el) {
    const f = $('#checkout [name=coupon]'),
      code = cart.code ? '' : f.value.trim().toUpperCase();
    assert(code || cart.code, 'کد تخفیف را وارد کنید.');
    PaymentAdapter.quote({ ...cart, code });
    cart.code = code;
    cart.extra = 0;
    f.value = code;
    f.readOnly = !!code;
    el.textContent = code ? 'حذف کد' : 'اعمال کد';
    bill();
    toast(code ? 'تخفیف اعمال شد.' : 'کد حذف شد.');
  },
});
forms.checkout = (d) => {
  const key = PaymentAdapter.submit(cart, d);
  cart = null;
  Router.render();
  invoice(key);
};

