let ordersDense = false;
function ordersLedger(items) {
  const dateOf = new Intl.DateTimeFormat('fa-IR-u-ca-persian-nu-latn', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }),
    clock = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  return `<div class="orderSheet" role="table" aria-label="فهرست سفارش‌ها">
  <div class="orderLine orderLabels" role="row">
   <div role="columnheader">سرویس</div><div role="columnheader">شماره سفارش</div><div role="columnheader">زمان ثبت</div>
   <div role="columnheader"><span class="together">مبلغ و وضعیت</span><span class="apart">وضعیت</span><span class="apart">مبلغ</span></div>
   <div role="columnheader">فاکتور</div>
  </div>
  ${items
    .map((t, index) => {
      const panel = t.m.kind === 'panel',
        title = digits(t.m.name);
      return `<div class="orderLine orderEntry" role="row" style="--seq:${Math.min(5, index)}">
   <div class="orderService" role="cell">
    <i class="pvSymbol ${panel ? 'lilac' : 'sky'}">${icon(panel ? 'server' : 'network', 21)}</i>
    <div><strong dir="rtl">${esc(title)}</strong><small>${t.m.renew ? 'تمدید' : 'خرید'} ${kinds[t.m.kind]}</small></div>
   </div>
   <div class="orderNumber" role="cell">${mono(t.id)}${mini('copy', 'کپی شماره سفارش ' + t.id, 'copy', t.id, 'bare')}</div>
   <div class="orderWhen" role="cell"><span>${dateOf.format(t.at)}</span><bdi dir="ltr">${clock.format(t.at)}</bdi></div>
   <div class="orderPayment" role="cell">
    <div class="orderPrice"><bdi dir="ltr">${n(t.amount)}</bdi><small>تومان</small></div>
    <div class="orderStatus ${t.status === 'approved' ? 'paid' : t.status === 'pending_review' ? 'review' : 'denied'}">${esc(txStatus[t.status])}</div>
   </div>
   <div class="orderInvoice" role="cell"><button type="button" class="orderOpen" data-a="invoice" data-id="${esc(t.id)}" aria-label="مشاهده فاکتور ${esc(t.id)}">${icon('receipt-text', 17)}<span><span class="orderVerb">مشاهده </span>فاکتور</span></button></div>
  </div>`;
    })
    .join('')}
 </div>`;
}
Views.orders = () => {
  const items = myTx().sort((a, b) => b.at - a.at);
  return `<div class="ordersWrap${ordersDense ? ' compactOrders' : ''}">
 <div class="orderHeading"><h1>سفارش‌های من <bdi>${n(items.length)}</bdi></h1>
 <div class="orderTools">${items.length ? `<button data-a="orderDensity" type="button" class="orderDensity" aria-pressed="${ordersDense}" title="نمای فشرده">${icon('rows-3', 17)}<span>نمای فشرده</span></button>` : ''}
 <button data-a="home" type="button" class="orderHome" aria-label="بازگشت به صفحه اصلی"><span class="orderVerb">بازگشت به صفحه اصلی</span>${icon('arrow-left', 18)}</button></div></div>
 ${items.length ? ordersLedger(items) : `<div class="orderSheet">${empty('هنوز سفارشی ثبت نکرده‌اید.', btn('home', 'رفتن به صفحه اصلی', 'house', 'primary'), 'receipt-text')}</div>`}
 </div>`;
};
actions.orderDensity = (_, el) => {
  ordersDense = !ordersDense;
  el.setAttribute('aria-pressed', String(ordersDense));
  el.closest('.ordersWrap').classList.toggle('compactOrders', ordersDense);
};
function creds(s) {
  return `<h3>${esc(s.name)} · ${mono(s.id)}</h3>${qr(s.link)}${copyBox(s.link)}${s.kind === 'panel' ? 'نام کاربری' + copyBox(s.login) + 'رمز پنل' + copyBox(s.secret) : ''}${msg('این اطلاعات برای آزمون محلی است و به سرور واقعی متصل نیست.', 'cyan')}`;
}
function invoice(key) {
  const t = transaction(key);
  assert(t?.uid === me().id, 'سفارش پیدا نشد.');
  const s = service(t.sid);
  show(
    'فاکتور سفارش',
    `<div class="row"><h3>${esc(titleOf(t.m))}</h3>${statusTag(t.status)}</div>${row('کد پیگیری', mono(t.id))}${row('تاریخ ثبت', date(t.at))}${row('روش پرداخت', methods[t.method])}
 ${t.ref ? row('شناسه واریز', mono(t.ref)) : ''}${t.qty ? row('مقدار ارز', mono(t.qty)) : ''}${t.discount ? row('تخفیف', money(t.discount)) : ''}${t.extra ? row('مبلغ شناسه', money(t.extra)) : ''}${row('مبلغ نهایی', money(t.amount))}
 ${t.reason ? msg(t.reason, 'crimson') : ''}${t.refunded ? msg('مبلغ به کیف پول برگشت.', 'emerald') : ''}
 ${t.status === 'pending_review' ? msg('سفارش در صف بررسی مالی است. وضعیت را در «سفارش‌های من» پیگیری کنید.') : t.status === 'approved' ? (!t.sid ? msg('پرداخت تأیید شد و سفارش در صف تحویل است.') : s && s.uid === me().id && active(s) ? creds(s) : msg('این سرویس دیگر فعال نیست.')) : ''}`,
  );
}
Object.assign(actions, {
  pick(k) {
    picked[view] = k;
    Router.render();
  },
  creds(k) {
    const s = service(k);
    assert(s && s.uid === me().id && active(s), 'سرویس فعال نیست.');
    show(s.kind === 'panel' ? 'اطلاعات پنل' : 'لینک اتصال', creds(s));
  },
  invoice,
});

