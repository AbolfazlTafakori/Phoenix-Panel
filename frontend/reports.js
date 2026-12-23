import { api, money } from "./api.js";

const deeds = {
  quoted:"ثبت سفارش تازه", approved:"تأیید", rejected:"رد یا مسدودسازی", pending:"بازگشت به انتظار تأیید",
  proof:"ارسال رسید پرداخت", approve:"تأیید پرداخت", reject:"رد پرداخت", revoke:"لغو پرداخت", deliver:"تحویل سرویس", allocate:"تحویل از موجودی",
  grant:"اختصاص سرویس به کاربر", link:"انتقال سرویس از W-UI", retry:"تلاش دوباره برای ساخت", service:"تغییر سرویس", archive:"بایگانی سرویس", transfer:"واگذاری سرویس", compensate:"جبران گروهی", stock:"افزودن سرویس آماده",
  readonly:"مشاهدهٔ پروندهٔ کاربر", password:"تغییر رمز", reauth:"تأیید هویت مدیر", "local-password-reset":"بازنشانی رمز از سرور", contact:"تغییر اطلاعات تماس", "edit-user":"ویرایش کاربر",
  type:"ویرایش نوع سرویس", plan:"ویرایش پلن", card:"ویرایش کارت", crypto:"ویرایش رمزارز", coupon:"ویرایش کد تخفیف", lesson:"ویرایش آموزش", settings:"تغییر تنظیمات", media:"بارگذاری ویدیو",
  backup:"ثبت نقطه بازیابی", schedule:"تغییر زمان‌بندی پشتیبان", "backup-delete":"حذف نسخهٔ پشتیبان", "migration-export":"دریافت بستهٔ انتقال", restore:"بازگردانی نسخهٔ پشتیبان", "receipt-cleanup":"پاک‌سازی رسیدها", configure:"تنظیم ربات", disconnect:"قطع اتصال ربات",
  "wui-connect":"اتصال پنل", "wui-bind":"اتصال پلن به پنل", "wui-bind-bulk":"اتصال گروهی پلن‌ها", "wui-unbind":"قطع پلن از پنل", "wui-reseller-access":"تغییر دسترسی نماینده",
};
export async function renderReport(main, actions, icon, esc, show, snapshot) {
  let period = 7, metric = "amount", data;
  const $ = selector => main.querySelector(selector);
  const n = value => Number(value).toLocaleString("en-US");
  const num = (value, unit = "") => `<bdi dir="ltr">${n(value)}</bdi> ${unit}`;
  const dot = color => `<i class="dot ${color}"></i>`;
  const dayFormat = (at, options) => new Date(at).toLocaleDateString("fa-IR-u-nu-latn", {...options, timeZone:"Asia/Tehran"});
  const navButton = (a,id,title,i,cl,attrs) => `<button data-a="${a}" data-id="${id}" title="${title}" aria-label="${title}" class="${cl}" ${attrs}>${icon(i,19)}</button>`;
  const shortLink = (a,id,title) => `<button class="moreLink" data-a="${a}" data-id="${id}">${title}</button>`;
  const series = () => [...data.previous,...data.current].map(row => ({...row,at:row.day*1000}));
function segmentButtons(a, options, v) {
  return `<div class="switchTabs">${options.map(([k, l]) => `<button data-a="${a}" data-id="${k}" aria-pressed="${k === v}">${l}</button>`).join('')}</div>`;
}
function roundStep(max) {
  if (!max) return 1;
  const step = max / 4,
    scale = 10 ** Math.floor(Math.log10(step));
  return Math.max(
    1,
    Math.ceil(([1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((y) => y * scale >= step) || 10) * scale),
  );
}
function dateShort(at) {
  return dayFormat(at, { day: 'numeric', month: 'short' });
}
let plotStyle = 'curve';
function salesPlot(days) {
  const max = Math.max(...days.map((d) => d[metric])),
    step = roundStep(max);
  const pts = days.map((d, i) => [(1000 * i) / (days.length - 1), 200 - (200 * d[metric]) / (4 * step)]);
  const focus = days.findLastIndex((d) => d[metric] === max);
  let path = 'M' + pts[0].join(' ');
  // Monotone cubic interpolation, bounded by the two actual daily values.
  for (let i = 1; i < pts.length; i++) {
    const [x, y] = pts[i],
      [px, py] = pts[i - 1],
      m = (px + x) / 2;
    path += period === 7 ? ` C${m} ${py},${m} ${y},${x} ${y}` : ` L${x} ${y}`;
  }
  const ticks = Array.from(
    { length: 5 },
    (_, i) => `<div class="yTick" style="top:${i * 25}%"><bdi>${n((4 - i) * step)}</bdi></div>`,
  ).join('');
  const xtick = days
    .map((d, i) => {
      const x = i / (days.length - 1),
        index = Math.round(x * 6);
      if (i !== Math.round((index * (days.length - 1)) / 6)) return '';
      return `<span class="xTick ${index % 2 ? 'secondary' : ''}" style="left:${x * 100}%">${period === 7 ? dayFormat(d.at, { weekday: 'short' }) : dateShort(d.at)}</span>`;
    })
    .join('');
  const bars = plotStyle === 'bar';
  const barSize = Math.min(49, 720 / (period - 1));
  const marks = bars
    ? pts
        .map(
          ([x, y], j) =>
            `<rect class="salesBar" x="${x - barSize / 2}" y="${y}" width="${barSize}" height="${200 - y}" rx="${Math.min(barSize / 8, 5)}" fill="url(#barFill)" style="--delay:${Math.round((250 * j) / days.length)}ms" />`,
        )
        .join('')
    : `<path class="areaFill" d="${path} L1000 200 H0 Z" fill="url(#salesFill)"/>
 <path class="dataLine" d="${path}" pathLength="1" fill="none" stroke="#ff0000" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" stroke-width="3"/>`;
  const [x, y] = pts[focus],
    pin =
      max && period === 7
        ? `<span aria-hidden="true" class="highPin ${y < 12 ? 'lowTag' : ''} ${x > 750 ? 'before' : ''} ${x < 250 ? 'after' : ''}" style="left:${x / 10}%;top:${y / 2}%"><bdi>${n(max)}</bdi></span>`
        : '';
  return `<div class="plotFrame ${bars ? 'barView' : ''}" style="--label:${Math.max(26, n(step * 4).length * 7.8 + 7)}px">
 <div class="plot" role="slider" aria-label="بررسی جزئیات روزانه با کلیدهای جهت‌نما" aria-valuemin="1" aria-valuemax="${days.length}" aria-valuenow="${days.length}" tabindex="0" dir="ltr">
 ${ticks}
 <svg viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
 <defs>
 <linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ff0000" stop-opacity=".33"/><stop offset="100%" stop-color="#fa0000" stop-opacity=".017"/></linearGradient>
 <linearGradient id="barFill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ff0000"/><stop offset="100%" stop-color="#b30000" /></linearGradient>
 </defs>${marks}</svg>
 ${!bars ? pts.map(([x, y], j) => (period === 7 || j === focus ? `<i class="plotPoint ${focus === j && max ? 'maximum' : ''}" style="left:${x / 10}%;top:${y / 2}%"></i>` : '')).join('') : ''}
 ${xtick}${pin}
 <div class="crossHair" hidden><i class="plotPoint"></i></div>
 <div class="plotTip" dir="rtl" hidden></div></div></div>`;
}
function renderChart() {
  const range = series(),
    days = range.slice(period),
    prior = range.slice(0, period),
    total = (arr, m = metric) => arr.reduce((v, d) => v + d[m], 0),
    value = total(days),
    past = total(prior),
    count = total(days, 'count');
  const diff = past ? Math.round(((value - past) * 1000) / past) / 10 : null;
  const change =
    diff === null
      ? value
        ? 'دوره قبل بدون فروش'
        : count
          ? 'سفارش بدون مبلغ'
          : 'بدون فروش'
      : diff === 0
        ? 'بدون تغییر'
        : `<span class="change ${diff < 0 ? 'ruby' : 'mint'}" dir="ltr">${icon(diff < 0 ? 'trending-down' : 'trending-up', 16)} ${n(Math.abs(diff))}%</span> نسبت به دوره قبل`;
  const others = metric === 'amount' ? num(count, 'تراکنش') : num(total(days, 'amount'), 'تومان');
  return `<div class="chartHead"><h2>روند فروش</h2><div class="plotTools">${segmentButtons(
    'range',
    [
      [7, '7 روز'],
      [30, '30 روز'],
      [90, '90 روز'],
    ],
    period,
  )}
 <div class="switchTabs graphStyles">${[
   ['curve', 'نمودار خطی', 'chart-spline'],
   ['bar', 'نمودار ستونی', 'chart-column'],
 ]
   .map(([k, t, i]) => navButton('plotStyle', k, t, i, '', `aria-pressed="${plotStyle === k}"`))
   .join('')}</div></div></div>
 <div class="chartMeta"><div><strong>${num(value, metric === 'amount' ? 'تومان' : 'تراکنش')}</strong>
 <small title="${metric === 'amount' ? money(past) : n(past) + ' تراکنش'}">${change}</small></div>
 <select aria-label="معیار نمودار" id="chartKind"><option value="amount" ${metric === 'amount' ? 'selected' : ''}>مبلغ فروش</option><option value="count" ${metric === 'count' ? 'selected' : ''}>تعداد تراکنش</option></select></div>
 ${count ? salesPlot(days) : `<div class="zeroChart">${icon('chart-no-axes-combined', 33)}<b>هنوز فروشی در این بازه ثبت نشده است.</b><small>فقط پرداخت‌های تأییدشده در نمودار نمایش داده می‌شوند.</small></div>`}
 <div class="chartFoot"><span>${icon('calendar-range', 16)}${dateShort(days[0].at)} تا ${dateShort(days.at(-1).at)}</span><span class="otherStat">${others}</span>${shortLink('reportDays', '', 'جزئیات روزانه')}</div>`;
}
function bindChart() {
  if (!$('#chartKind')) return;
  $('#chartKind').onchange = (e) => {
    metric = e.target.value;
    refreshChart();
    $('#chartKind').focus();
  };
  const chart = $('.plot');
  if (!chart) return;
  const data = series().slice(period),
    cap = 4 * roundStep(Math.max(...data.map((x) => x[metric]))),
    tip = $('.plotTip'),
    hair = $('.crossHair');
  let pos = period - 1;
  chart.setAttribute(
    'aria-valuetext',
    dayFormat(data[pos].at) + '، ' + money(data[pos].amount) + '، ' + n(data[pos].count) + ' تراکنش',
  );
  function point(idx) {
    pos = Math.min(period - 1, Math.max(0, idx));
    const d = data[pos],
      x = pos / (period - 1),
      y = 1 - d[metric] / cap;
    chart.setAttribute('aria-valuenow', pos + 1);
    chart.setAttribute(
      'aria-valuetext',
      dayFormat(d.at) + '، ' + money(d.amount) + '، ' + n(d.count) + ' تراکنش',
    );
    hair.hidden = tip.hidden = false;
    chart.classList.add('pointing');
    hair.style.left = x * 100 + '%';
    hair.firstElementChild.style.top = y * 100 + '%';
    tip.innerHTML = `<small>${dayFormat(d.at)}</small><b>${num(d.amount, 'تومان')}</b><span>${n(d.count)} تراکنش تأییدشده</span>`;
    tip.style.left =
      Math.max(
        -8,
        Math.min(x * chart.clientWidth - tip.offsetWidth / 2, chart.clientWidth - tip.offsetWidth + 10),
      ) + 'px';
    tip.style.top =
      Math.min(
        chart.clientHeight - tip.offsetHeight,
        Math.max(-8, y > 0.48 ? y * chart.clientHeight - tip.offsetHeight - 11 : y * chart.clientHeight + 12),
      ) + 'px';
  }
  function hide() {
    tip.hidden = hair.hidden = true;
  }
  chart.onpointermove = chart.onpointerdown = (e) => {
    const r = chart.getBoundingClientRect();
    point(Math.round(((e.clientX - r.left) * (period - 1)) / r.width));
  };
  chart.onpointerleave = (e) => {
    if (e.pointerType !== 'touch') hide();
  };
  chart.onfocus = (e) => {
    if (e.target.matches(':focus-visible')) point(pos);
  };
  chart.onblur = hide;
  chart.onkeydown = (e) => {
    if (e.key === 'Escape') return hide();
    const next = {
      ArrowLeft: pos - 1,
      ArrowRight: pos + 1,
      ArrowDown: pos - 1,
      ArrowUp: pos + 1,
      Home: 0,
      End: period - 1,
    };
    if (Object.hasOwn(next, e.key)) {
      e.preventDefault();
      point(next[e.key]);
    }
  };
}
function refreshChart() {
  $('#chartCard').innerHTML = renderChart();
  bindChart();
}
function membershipChart() {
  const all = Object.values(data.members).reduce((a,b) => a+b, 0);
  const items = [
    ['approved', 'تأییدشده', 'mint'],
    ['pending', 'در انتظار تأیید', 'gold'],
    ['rejected', 'مسدود', 'ruby'],
  ].map(([key, l, c]) => ({ key, l, c, value: data.members[key] || 0 }));
  let offset = 0;
  const arcs = items
    .map((x) => {
      if (!x.value) return '';
      const count = (x.value * 100) / all,
        cut = count === 100 ? 0 : Math.min(count * 0.1, 1.15);
      const el = `<circle class="${x.c}" cx="60" cy="60" r="48" stroke="currentColor" pathLength="100" stroke-dasharray="${count - cut} 100" stroke-dashoffset="${-offset}" data-key="${x.key}"><title>${x.l}، ${x.value} نفر</title></circle>`;
      offset += count;
      return el;
    })
    .join('');
  const withService = data.services.owners;
  const split = (filter, l, v) =>
    `<button data-a="openList" data-id="users:${filter}"><span>${l}</span>${num(v)}</button>`;
  return `<div class="chartHead"><h2>وضعیت کاربران</h2>${shortLink('openList', 'users:', 'همه کاربران')}</div>
 <div class="donutBody"><div class="dial"><svg viewBox="0 0 120 120" fill="none" stroke-width="13" aria-label="توزیع وضعیت کاربران" role="img"><circle cx="60" cy="60" r="48" stroke="var(--line)"/>${arcs}</svg>
 <div title="حساب مدیر در این عدد محاسبه نشده است.">${num(all)}<small>کل کاربران</small></div></div>
 <div class="legend">${items.map((x) => `<button class="${x.c}" data-a="openList" data-id="users:${x.key}">${dot(x.c)}<span>${x.l}</span>${num(x.value)}<small dir="ltr">${all ? n(Math.round((x.value * 1000) / all) / 10) + '%' : '—'}</small><i class="legendBar"><i style="width:${all ? (x.value * 100) / all : 0}%"></i></i></button>`).join('')}</div></div>
 <div class="memberDetails">${split('hasService', 'دارای سرویس فعال', withService)}${split('noService', 'بدون سرویس فعال', all - withService)}</div>`;
}

  let queueTab = "users", pending;
  // A wallet top-up is counted when it is spent, not twice.
  const paid = snapshot.orders.filter(o => o.state === "approved" && o.invoice.plan.category !== "wallet");
  const receipts = snapshot.orders.filter(o => o.state === "pending_review");
  const deliveries = paid.filter(o => o.delivery !== "delivered");
  const tile = (key,title,value,glyph,color,detail,unit="") =>
    `<button class="summaryBox ${color}" data-a="openList" data-id="${key}">
      <span class="summaryTitle">${title}</span><i class="statIcon">${icon(glyph,23)}</i>
      <strong><span class="fitMoney">${num(value,unit)}</span></strong><span class="subStat">${detail}</span></button>`;
  function summary() {
    const m = data.members;
    return '<div class="summaryRow">'+
      tile("finance:approved","کل فروش تأییدشده",paid.reduce((a,o)=>a+o.amount,0),"wallet","mint",num(paid.length,"پرداخت موفق"),"تومان")+
      tile("users:","کل کاربران",Object.values(m).reduce((a,b)=>a+b,0),"users-round","sky",num(m.approved || 0,"تأیید")+" · "+num(m.pending || 0,"منتظر"))+
      tile("services:active","سرویس‌های فعال",data.services.active,"server","lilac",num(data.services.soon,"نزدیک انقضا"))+
      tile("users:pending","نیازمند بررسی",pending.total+receipts.length+deliveries.length,"clipboard-list","ruby",num(pending.total,"عضویت")+" · "+num(receipts.length,"رسید")+" · "+num(deliveries.length,"تحویل"))+"</div>";
  }
  function queuePanel() {
    const tabs=[["users","عضویت",pending.rows,pending.total],["tx","رسیدها",receipts,receipts.length],["delivery","تحویل",deliveries,deliveries.length]];
    const selected=tabs.find(([key])=>key===queueTab);
    const rows=selected[2].slice(0,4).map(x=>`<div><div class="invoiceBrief"><strong>${esc(x.fullName || x.uid)}</strong><small>${esc(x.username || x.id)}</small></div>
      ${shortLink("openList",queueTab==="users"?"users:pending":"finance:","بررسی")}</div>`).join("");
    return `<div class="chartHead"><h2>صف بررسی <span class="queueCount">${n(pending.total+receipts.length+deliveries.length)}</span></h2>
      ${segmentButtons("queue",tabs.map(([k,t,,v])=>[k,t+" <b>"+n(v)+"</b>"]),queueTab)}</div>
      ${rows?'<div class="queueList">'+rows+'</div>':'<div class="empty">موردی در صف بررسی نیست.</div>'}`;
  }
  actions.queue = key => {queueTab=key;$("#queueCard").innerHTML=queuePanel();};
  pending = await api("admin/people?status=pending");
  actions.range = async value => {
    const days = Number(value);
    const result = await api("admin/report?days=" + days);
    if (!main.closest('[data-section="admin"]')) return;
    data = result;
    period = days;
    const entries = snapshot.audit || [];
    main.innerHTML = `${summary()}<div class="dashboardGrid"><section id="chartCard" class="sheet">${renderChart()}</section>
      <section id="peopleCard" class="sheet">${membershipChart()}</section>
      <section class="sheet" id="queueCard">${queuePanel()}</section><section class="sheet" id="activityCard"><div class="chartHead"><h2>آخرین فعالیت‌ها</h2></div>
      <div class="activityList">${entries.slice(0,4).map(x=>`<div><i class="lilac">${icon("history",17)}</i><span>${esc(deeds[x.action] || x.action)}</span><time>${dayFormat(x.created*1000)}</time></div>`).join("") || '<p class="dim">هنوز فعالیتی ثبت نشده است.</p>'}</div></section></div>`;
    bindChart();
  };
  actions.plotStyle = value => {plotStyle = value; refreshChart();};
  actions.reportDays = () => show("جزئیات روزانه", data.current.map(r=>`<p>${dayFormat(r.day*1000)} · ${money(r.amount)} · ${n(r.count)} تراکنش</p>`).join("") + `<a href="/api/v1/admin/report?download=true&days=${period}">دریافت گزارش روزانه</a>`);
  await actions.range(period);
}
