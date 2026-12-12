const pvPict = (i, tone = 'ruby') => `<i class="pvSymbol ${tone}">${icon(i, 21)}</i>`;
const pvTile = (i, tone, label, val, hint, act, key = '') =>
  `<button class="pvTile ${tone}" data-a="${act}" data-id="${key}"><span>${label}</span>${pvPict(i, tone)}<strong>${val}</strong><small>${hint}</small></button>`;
let pvFilter = 'all',
  pvPage = 0;
function pvServices() {
  const sorted = mine()
    .filter(
      (s) =>
        pvFilter === 'all' ||
        (pvFilter === 'config' && s.kind === 'config') ||
        (pvFilter === 'panel' && s.kind === 'panel') ||
        (pvFilter === 'soon' && closeToEnd(s)) ||
        (pvFilter === 'active' && active(s)),
    )
    .sort((a, b) => a.end - b.end);
  const count = sorted.length;
  pvPage = Math.min(Math.max(0, Math.ceil(count / 5) - 1), pvPage);
  return `<div class="pvBoxHead"><h2>سرویس‌های من <bdi>${n(count)}</bdi></h2>
 ${segmentButtons('pvFilter', [['all', 'همه'], ['config', 'کانفیگ'], ['panel', 'پنل'], ...(pvFilter === 'soon' ? [['soon', 'نزدیک انقضا']] : pvFilter === 'active' ? [['active', 'فعال']] : [])], pvFilter)}</div>
 ${
   count
     ? `<div class="pvItems">${sorted
         .slice(5 * pvPage, 5 * pvPage + 5)
         .map((s) => {
           const used = Math.min(Math.round((100 * s.usedGb) / s.totalGb), 100),
             left = dayLeft(s),
             soon = closeToEnd(s);
           return `<button class="pvItem" data-a="pvService" data-id="${esc(s.id)}">
 <span class="pvItemName">${pvPict(s.kind === 'config' ? 'network' : 'server', s.kind === 'config' ? 'sky' : 'lilac')}<span><b>${esc(tgTitle(s))}</b>${mono(s.id)}</span></span>
 <span class="deskType"><small>نوع سرویس</small><b>${kinds[s.kind]}</b></span>
 <span class="pvUsage ${used >= 80 ? 'gold' : 'sky'}"><small>مصرف <bdi dir="ltr">${n(s.usedGb)} / ${n(s.totalGb)} GB</bdi></small><i><em style="width:${used}%"></em></i></span>
 <span class="deskLeft"><small>حجم باقی‌مانده</small><bdi dir="ltr">${n(Math.max(0, s.totalGb - s.usedGb))} GB</bdi></span>
 <span class="pvExpiry ${!active(s) ? 'expired' : soon ? 'attention' : ''}"><b>${active(s) ? n(left) + ' روز مانده' : tgStatus(s)}</b><small>${dayFormat(s.end, { day: 'numeric', month: 'long', year: 'numeric' })}</small></span>
 <span class="deskDetails">جزئیات ${icon('chevron-left', 16)}</span></button>`;
         })
         .join('')}</div>`
     : `<div class="pvEmpty">${pvPict('server', 'sky')}<b>${!mine().length ? 'هنوز سرویسی ندارید' : 'سرویسی با این فیلتر پیدا نشد'}</b>${!mine().length ? btn('home', 'صفحه اصلی', 'house', 'primary') : btn('pvFilter', 'همه سرویس‌ها', '', 'sm', 'all')}</div>`
 }
 ${count > 5 ? `<div class="pvPages">${btn('pvTurn', 'قبلی', 'chevron-right', 'sm', 'prev', pvPage ? '' : 'disabled')} ${n(pvPage + 1)} از ${n(Math.ceil(count / 5))} ${btn('pvTurn', 'بعدی', 'chevron-left', 'sm', 'next', (pvPage + 1) * 5 < count ? '' : 'disabled')}</div>` : ''}`;
}
actions.pvFilter = (k) => {
  pvPage = 0;
  pvFilter = k;
  $('#pvServiceList').innerHTML = pvServices();
  if (matchMedia('(max-width:760px)').matches) $('#pvServiceList').scrollIntoView({ block: 'nearest' });
};
actions.pvTurn = (k) => {
  pvPage += k === 'prev' ? -1 : 1;
  $('#pvServiceList').innerHTML = pvServices();
};
actions.pvService = (k) => {
  const s = service(k);
  assert(s && s.uid === me().id, 'سرویس پیدا نشد.');
  const [type, p] = planFor(s.planId);
  show(
    'مشخصات سرویس',
    `<div class="pvProfile"><div class="row"><h3>${esc(tgTitle(s))}</h3>${serviceStatus(s)}</div>
 <div class="pvInfo">${profileItem('شناسه', s.id, true)}${profileItem('پلن', s.name)}${profileItem('محل سرویس', s.location)}${profileItem('پایان اعتبار', dayFormat(s.end))}${profileItem('ترافیک باقی‌مانده', n(Math.max(0, s.totalGb - s.usedGb)) + ' گیگابایت')}${profileItem('زمان باقی‌مانده', n(dayLeft(s)) + ' روز')}</div>
 <div class="actions">${btn('renew', 'تمدید سرویس', 'repeat-2', 'primary', k, db.settings.freeze || s.status === 'suspended' || !type?.active || !p ? 'disabled' : '')}${active(s) ? btn('creds', 'اطلاعات و QR', 'qr-code', '', k) : ''}${!impersonated ? btn('tgEditLabel', 'نام دلخواه', 'pencil', 'bare', k) : ''}</div></div>`,
  );
};
Views.hub = () => {
  const u = me(),
    all = mine(),
    live = all.filter(active),
    soon = live.filter(closeToEnd),
    tx = myTx(),
    configs = live.filter((x) => x.kind === 'config').length,
    pending = tx.filter((x) => x.status === 'pending_review').length;
  return `<div class="pvHome">
 <div class="pvWelcome"><div><h1>میز کار <span>${esc(u.fullName)}</span></h1><p>${icon('calendar-days', 16)} ${dayFormat(now())}</p></div>
 <div class="pvWelcomeTools"><span class="pvState">${dot(db.settings.auto ? 'mint' : 'gold')}${db.settings.auto ? 'تحویل خودکار فعال' : 'تحویل دستی'}</span></div></div>
 <div class="pvTiles">
 ${pvTile('server', 'sky', 'سرویس‌های فعال', num(live.length), n(configs) + ' کانفیگ · ' + n(live.length - configs) + ' پنل', 'pvFilter', 'active')}
 ${pvTile('calendar-clock', 'gold', 'نزدیک انقضا', num(soon.length), 'تا ' + n(db.settings.warn) + ' روز آینده', 'pvFilter', 'soon')}
 ${pvTile('wallet', 'mint', 'موجودی کیف پول', num(u.wallet, 'تومان'), 'جزئیات حساب', 'myProfile')}
 ${pvTile('receipt-text', 'lilac', 'کل سفارش‌ها', num(tx.length), n(pending) + ' در انتظار بررسی', 'orders')}
 </div>
 <section class="pvBox pvBoard" id="pvServiceList">${pvServices()}</section>
 </div>`;
};
